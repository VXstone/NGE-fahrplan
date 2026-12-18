"""Güterzüge der Publikation (grafische Fahrpläne) -> je eine NGE-Netzgrafik für Mo, Di–Fr, Sa, So.

    python -m nge_fahrplan gueter --pub publikation.json.gz [--gz gueterzuege.json] --out nge_gueter/

Eingaben (Release ``daten`` von VXstone/fahrplan-verstehen)
  publikation.json.gz  aus build_pub.py: {meta, st_n, st_add, st_ref, tr:[[zug, kat, felder, vp, flat]]},
                       flat = [station, an, ab, merkmal, …], merkmal 0 = Halt, 1 = Durchfahrt, 2 = ergänzt
  gueterzuege.json     optional, Achse je Zugnummer (wie die Ansicht «Güterverkehr» der Seite)

Regeln
  - Güterzug wie gz_list/Seite: Kategorie G, Nummer 4xxxx–6xxxx (± Buchstabe, «mod» = zeitweise), dazu jede
    G-Linie in RhB- und MGB-Feldern. Autoverlad Vereina gehört nicht dazu.
  - Wochentag wie die Seite (``pubMatchW``): VP-Tage, «+» = Folgetag; eine VP mit «*» heisst zeitweise.
    Datei Di–Fr: ein Zug gehört dazu, wenn er an einem dieser Tage fährt; regelmässig nur, wenn an allen vier
    ohne «*», sonst zeitweise. Zeitweise Züge bekommen die Zeitkategorie «zeitweise» und eigene Linien.
  - Knoten: Betriebspunkte werden zusammengefasst – Rangierbahnhöfe nach Namen (Basel RB, RBL, Lausanne-Triage,
    Chiasso Smistamento …), feste Knoten (Hauptknoten der Güterzug-Liste, Knoten der Handskizze Güter West,
    Bergstrecken neben Basistunneln),
    dazu jeder Punkt, an dem viele Güterzüge beginnen/enden oder sich der Güterverkehr in ≥ 3 Richtungen
    verzweigt; alles im Umkreis ``radius`` km gehört zum nächsten Knoten (an Basistunnel-Portalen nur, wenn ein Lauf
    den Punkt innerhalb des Umkreises mit dem Knoten verbindet: Lalden ≠ Visp). Dazwischen liegende Punkte fallen weg,
    Halte dort zählen als ``numberOfStops``.
  - Systemtrassen (``trassen``): je Abschnitt Lagen (Abfahrt ±2′, Fahrzeit ±3′, über alle Stunden), verkettet
    wo die meisten Züge weiterfahren. Takt aus den Stunden (0–23 Uhr): ≥ 16 → 60′, ≥ 8 nur gerade/ungerade →
    120/120+, sonst Zeitkategorie «einzeln» (zeitweise: «zeitweise» bzw. «zeitweise einzeln»). Jede Richtung
    eine eigene Linie (one_way); Name = erste Zugnummer (+ Anzahl weiterer).
  - Zwei Dateien je Tag: ``gueter_<J>_<Tag>.json`` nur Lagen in ≥ 2 Stunden, ``…_alle.json`` alle.
  - Farbe = Achse (Kategorie je Achse, Farben wie die Ansicht «Güterverkehr» der Seite); Labels «Achse» und
    «Status», Filter-Vorlagen «regelmässig (ohne *)» und «nur <Achse>».
  - ``abgleich``: Skizze (Spec, privat) gegen die Publikation, je Skizzenabschnitt auf Betriebspunkte genau.
  - Ausdünnen (Schritt N): reine Durchgangsknoten (nicht fest, ≥ 90 % über zwei Nachbarn, wenig Enden) fallen weg.
  - Layout (Schritt N): Hauptknoten aus ``examples/gueter_schema.json`` auf einem Raster (waagrecht/senkrecht),
    Durchgangsknoten als Perlschnur, Abstände nach Knotengrösse (``schema_raster``, ``schema_px``).
Quelle: Systemaufgabe Kundeninformation (SKI), oev-info.ch – Lizenz ungeklärt.
"""
from __future__ import annotations

import collections
import copy
import gzip
import json
import math
import re
import sys
from pathlib import Path

from .nge import Builder, default_metadata
from . import validate

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
from grafapla_vp import decode  # noqa: E402

TAGE = {"Mo": [1], "Di-Fr": [2, 3, 4, 5], "Sa": [6], "So": [7]}

# Achse -> Kategorie (shortName), Farbe hell/dunkel wie web/style.css von fahrplan-verstehen (--s1 … --s7)
ACHSEN = [
    ("Gotthard", "G-Gott", "#eb6834", "#d95926"),
    ("Lötschberg", "G-Lötb", "#1baf7a", "#199e70"),
    ("Simplon", "G-Simp", "#6250d6", "#9085e9"),
    ("Luino / Chiasso", "G-LuCh", "#eda100", "#c98500"),
    ("ohne Alpenachse", "G-CH", "#2a78d6", "#3987e5"),
    ("RhB", "G-RhB", "#e87ba4", "#d55181"),
    ("MGB", "G-MGB", "#008300", "#0ca30c"),
]

# Rangierbahnhöfe/Anlagen, deren Teile (Gruppen, Köpfe) nach Namen zu einem Knoten gehören
NAMENSKNOTEN = [
    (r"^Basel SBB RB", "Basel RB", "RB"),
    (r"^Lausanne-Triage", "Lausanne-Triage", "LT"),
    (r"^RBL\b", "Zürich RB Limmattal", "RBL"),
    (r"^Chiasso (SM|Smistamento)", "Chiasso Smistamento", "CHSM"),
    (r"^Biel Produktionsanlage|^Biel/Bienne$", "Biel/Bienne", "BI"),
    (r"^Buchs SG", "Buchs SG", "BS"),
    (r"^Däniken RB", "Däniken RB", "DKRB"),
]
# feste Knoten: Hauptknoten der Güterzug-Liste (gz_list.HUBS) und Knoten der Handskizze Güter West
FESTE_KNOTEN = [
    "Basel Bad Bf", "Pratteln", "Muttenz", "Olten", "Aarau", "Brugg AG", "Lenzburg", "Othmarsingen", "Killwangen-Spreitenbach",
    "Zürich HB", "Winterthur", "Schaffhausen", "Romanshorn", "St. Margrethen SG", "Sargans", "Chur", "Rotkreuz",
    "Arth-Goldau", "Immensee", "Erstfeld", "Biasca", "Bellinzona", "Cadenazzo", "Luino (I)", "Lugano", "Chiasso",
    "Bern", "Thun", "Spiez", "Frutigen", "Visp", "Brig", "Domodossola", "Biel/Bienne", "Solothurn", "Langenthal",
    "Neuchâtel", "Yverdon-les-Bains", "Daillens", "Lausanne", "Vallorbe", "Genève-La-Praille", "Fribourg/Freiburg",
    "Delémont", "Rothrist", "Moutier", "Sonceboz-Sombeval", "Chavornay", "Cornaux NE", "Härkingen Post", "Kerzers",
    "Aarberg", "Lyss", "Puidoux", "Palézieux", "Romont FR", "Zofingen", "Burgdorf",
    # Bergstrecken neben Basistunneln (Schritt Q): eigene Knoten, sonst fallen sie mit dem Tunnel zusammen
    "Goppenstein", "Kandersteg", "Ausserberg", "Göschenen", "Airolo", "Rivera-Bironico",
]
# Knoten an Basistunnel-Portalen: Punkte im Umkreis gehören nur dazu, wenn ein Lauf sie innerhalb des Umkreises mit
# dem Knoten verbindet oder ihr Name mit dem des Knotens beginnt (Visp MGB-bvz, Lugano Vedeggio). Schritt Q:
# Lalden/Eggerberg liegen 2 km von Visp, aber auf der Bergstrecke
PORTALKNOTEN = {"Visp", "Brig", "Frutigen", "Erstfeld", "Biasca", "Giubiasco Ovest", "Lugano", "Bellinzona"}
# Rampen von Bergstrecken, die wenige km über der Tallinie liegen: ihre Punkte kommen nur in Knoten derselben Rampe,
# Punkte der Tallinie nie in einen Rampenknoten (Ausserberg liegt 0,7 km neben St. German, aber 400 m höher)
RAMPEN = {
    "Lötschberg Süd": {"Mundbach (Spw)", "Lalden", "Eggerberg", "Viktoria (Spw)", "Ausserberg", "Rarnerkumme (Spw)",
                       "Hohtenn"},
}
_RAMPE = {n: r for r, ns in RAMPEN.items() for n in ns}


# Knotenkürzel einer Skizze (--skizze, privat) -> Betriebspunkt der Publikation
SKIZZE_PUNKTE = {
    "RB": "Basel SBB RB", "LT": "Lausanne-Triage", "DMT": "Delémont", "MOU": "Moutier", "BI": "Biel/Bienne",
    "SCB": "Sonceboz-Sombeval", "VAL": "Vallorbe", "DAIL": "Daillens", "CHV": "Chavornay", "YV": "Yverdon-les-Bains",
    "NE": "Neuchâtel", "CORN": "Cornaux NE", "SO": "Solothurn", "HRK": "Härkingen Post", "KZ": "Kerzers",
    "ABE": "Aarberg", "LY": "Lyss", "PUI": "Puidoux", "PAL": "Palézieux", "ROM": "Romont FR",
    "FRI": "Fribourg/Freiburg", "BN": "Bern",
}


def km(a, b) -> float:
    (la1, lo1), (la2, lo2) = a, b
    return math.hypot((lo2 - lo1) * 111.32 * math.cos(math.radians((la1 + la2) / 2)), (la2 - la1) * 111.32)


def nummer(zug: str) -> str:
    return zug[:-3] if zug.endswith("mod") else zug


def ist_gueterzug(zug: str, kat: str, felder: list) -> bool:
    return kat == "G" and bool(re.fullmatch(r"[4-6]\d{4}[A-Z]?", nummer(zug))
                               or any(f.startswith("RhB") or f == "MGB" for f in felder))


def tag_status(vp: str, zug: str, tag: int) -> int:
    """Wie pubMatchW der Seite: 1 = fährt, 2 = nur zeitweise (*), 0 = nicht."""
    r = 0
    for v in vp.split("|"):
        d = decode(v)
        if not d["tage"] or ((tag - 1 - d["folgetag"]) % 7) + 1 in d["tage"]:
            if not d["begrenzt"] and not zug.endswith("mod"):
                return 1
            r = 2
    return r


def achse_gruppe(achse: str, felder) -> str:
    """Wie gvGruppe der Seite."""
    f = set(felder)
    if "Gotthard" in achse or f & {"540", "541", "531"}:
        return "Gotthard"
    if "Lötschberg" in achse or f & {"351", "352", "391"}:
        return "Lötschberg"
    if "Simplon" in achse or f & {"222", "223"}:
        return "Simplon"
    if "Luino" in achse or "Chiasso" in achse:
        return "Luino / Chiasso"
    if "Vereina" in achse:
        return "Autoverlad Vereina"
    if "MGB" in achse or "MGB" in f:
        return "MGB"
    if "RhB" in achse or any(x.startswith("RhB") for x in f):
        return "RhB"
    return "ohne Alpenachse"


def achse_aus_punkten(namen: list[str], felder) -> str:
    """Ersatz, wenn keine gueterzuege.json da ist (wie gz_list.achse, vereinfacht)."""
    t = " ".join(namen)
    a = []
    if any(k in t for k in ("Pollegio", "Biasca", "Erstfeld", "Rynächt", "Göschenen", "Airolo")):
        a.append("Gotthard")
    if any(k in t for k in ("Frutigen", "Kandersteg", "Goppenstein", "Ferden")):
        a.append("Lötschberg")
    if any(k in t for k in ("Iselle", "Domodossola")):
        a.append("Simplon")
    if "Luino" in t:
        a.append("Luino")
    if "Chiasso" in t or "Balerna" in t:
        a.append("Chiasso")
    if "Pischahorn" in t and "Piz Fless" in t:
        a.append("Autoverlad Vereina")
    return " / ".join(a)


class Publikation:
    def __init__(self, pub: dict, gz: dict | None = None):
        self.meta = pub["meta"]
        n0 = pub["st_n"]
        self.st = {r[0]: tuple(r[1:6]) for r in pub["st_ref"]}          # idx -> (uic, name, lat, lon, kürzel)
        for i, r in enumerate(pub["st_add"]):
            self.st[n0 + i] = tuple(r[:5])
        self.runs = []
        for zug, kat, felder, vp, flat in pub["tr"]:
            if not ist_gueterzug(zug, kat, felder):
                continue
            pts = [tuple(flat[k:k + 4]) for k in range(0, len(flat), 4)]
            pts = [p for p in pts if self.st.get(p[0]) and self.st[p[0]][2] is not None]
            if len(pts) >= 2:
                self.runs.append(dict(zug=zug, nr=nummer(zug), felder=felder, vp=vp, pts=pts))
        # Achse je Zugnummer: aus der Güterzug-Liste, sonst aus allen Stücken der Nummer
        achsen = collections.defaultdict(set)
        if gz:
            iz, ia = gz["spalten"].index("zug"), gz["spalten"].index("achse")
            for z in gz["zeilen"]:
                if z[ia]:
                    achsen[z[iz]].add(z[ia])
        else:
            namen = collections.defaultdict(list)
            for r in self.runs:
                namen[r["nr"]] += [self.st[p[0]][1] for p in r["pts"]]
            for nr, nm in namen.items():
                a = achse_aus_punkten(nm, [])
                if a:
                    achsen[nr].add(a)
        for r in self.runs:
            r["gruppe"] = achse_gruppe(" / ".join(sorted(achsen.get(r["nr"], ()))), r["felder"])
        self.runs = [r for r in self.runs if r["gruppe"] != "Autoverlad Vereina"]

    def pos(self, i):
        s = self.st[i]
        return s[2], s[3]


class Knoten:
    """Betriebspunkte -> Knoten der Netzgrafik."""

    def __init__(self, pub: Publikation, radius: float = 3.0, min_enden: int = 10, duennen: bool = True):
        self.pub = pub
        nb = collections.defaultdict(collections.Counter)
        enden, durch = collections.Counter(), collections.Counter()
        for r in pub.runs:
            ids = [p[0] for p in r["pts"]]
            enden[ids[0]] += 1
            enden[ids[-1]] += 1
            for a, b in zip(ids, ids[1:]):
                if a != b:
                    nb[a][b] += 1
                    nb[b][a] += 1
            for i in set(ids):
                durch[i] += 1

        def aeste(v):
            c = nb[v]
            tot = sum(c.values())
            return sum(1 for n in c.values() if n >= max(4, 0.08 * tot))

        self._nbp = {i: set(c) for i, c in nb.items()}   # Betriebspunkt -> Nachbarn in den Läufen
        self.knoten: dict[str, dict] = {}     # kürzel -> {name, pts:set, latlon, rep}
        self._abst: dict[int, float] = {}
        self.zu: dict[int, str] = {}          # Betriebspunkt -> Kürzel
        name = {i: pub.st[i][1] for i in durch}

        # 1. Rangierbahnhöfe nach Namen
        for rx, kname, ab in NAMENSKNOTEN:
            mem = [i for i in durch if re.search(rx, name[i]) and i not in self.zu]
            if mem:
                self._neu(ab, kname, mem, durch)
        # 2. feste Knoten (nur wenn Güterzüge dort fahren), 3. Verzweigungen und Endpunkte
        by_name = collections.defaultdict(list)
        for i in durch:
            by_name[name[i]].append(i)
        seeds = [max(by_name[n], key=lambda i: durch[i]) for n in FESTE_KNOTEN if n in by_name]
        auto = sorted((i for i in durch if (enden[i] >= min_enden or aeste(i) >= 3)),
                      key=lambda i: -(enden[i] + (durch[i] if aeste(i) >= 3 else 0)))
        for i in seeds + auto:
            if i in self.zu:
                continue
            if any(km(pub.pos(i), pub.pos(j)) <= radius and self._rampe(j) == self._rampe(i) for j in self.zu):
                continue
            self._neu(None, None, [i], durch)
        # 4. übrige Punkte im Umkreis zum nächsten Knoten
        self._zuordnen(durch, radius)
        # 5. Läufe, die sonst keine zwei Knoten berühren (Visp–Zermatt, Thun–Gwatt …): Anfang und Ende als eigene
        #    Knoten, Nachbarpunkte im halben Umkreis dazu
        for r in sorted(pub.runs, key=lambda r: -len(r["pts"])):
            if len({self.zu.get(p[0]) for p in r["pts"]} - {None}) >= 2:
                continue
            for i in (r["pts"][0][0], r["pts"][-1][0]):
                if i not in self.zu and all(km(pub.pos(i), v["latlon"]) > radius / 2 for v in self.knoten.values()):
                    self._neu(None, None, [i], durch)
        self._zuordnen(durch, radius / 2)
        self.ausgeduennt: list[str] = []
        self.kurzstuecke_weg = 0
        if duennen:
            self.ausduennen(set(FESTE_KNOTEN) | set(SKIZZE_PUNKTE.values()))

    def graph(self) -> tuple[dict, collections.Counter]:
        """Knotengraph aus allen Läufen: {Knoten: {Nachbar: Fahrten}}, Anfänge/Enden je Knoten."""
        nb = collections.defaultdict(collections.Counter)
        enden = collections.Counter()
        for r in self.pub.runs:
            for f in self.lauf(r):
                s = [x["at"] for x in f]
                enden[s[0]] += 1
                enden[s[-1]] += 1
                for a, b in zip(s, s[1:]):
                    nb[a][b] += 1
                    nb[b][a] += 1
        return nb, enden

    def ausduennen(self, geschuetzt: set[str], anteil: float = 0.9, enden_max: float = 0.1):
        """Reine Durchgangsknoten an den Achsen weglassen (Schritt N): kein Rangierbahnhof, kein fester Knoten,
        ≥ ``anteil`` der Fahrten über genau zwei Nachbarn und höchstens ``enden_max`` davon beginnen/enden hier.
        Die Betriebspunkte fallen weg (Halte zählen als numberOfStops); Läufe, die danach keine zwei Knoten
        mehr berühren (Kurzstücke, ~6 %), fallen weg und werden gezählt."""
        nb, enden = self.graph()
        namen = {ab.upper() for _, _, ab in NAMENSKNOTEN}
        weg = set()
        for k, v in self.knoten.items():
            if k in namen or v["name"] in geschuetzt:
                continue
            c = nb.get(k)
            if not c or len(c) < 2:
                continue
            tot = sum(c.values())
            (a, na), (b, nb2) = c.most_common(2)
            durch = tot / 2
            if (na + nb2) >= anteil * tot and enden[k] <= max(3, enden_max * durch):
                weg.add(k)
        alt = dict(self.zu)
        for k in weg:
            for i in self.knoten[k]["pts"]:
                self.zu.pop(i, None)
            del self.knoten[k]
        # Kurzstücke nur zwischen weggelassenen Knoten fallen weg (gezählt in stand.json)
        self.kurzstuecke_weg = sum(1 for r in self.pub.runs
                                   if len({alt.get(p[0]) for p in r["pts"]} - {None}) >= 2 and not self.lauf(r))
        self._abst.clear()
        self.ausgeduennt = sorted(weg)

    def _rampe(self, i):
        return _RAMPE.get(self.pub.st[i][1])

    def _verbunden(self, i, k, radius) -> bool:
        """Ist Betriebspunkt i über Läufe mit Knoten k verbunden, ohne den Umkreis zu verlassen? (Schritt Q:
        Lalden liegt 2 km von Visp, aber auf der Bergstrecke – kein Zug fährt von Lalden direkt nach Visp.)"""
        ll, pts = self.knoten[k]["latlon"], self.knoten[k]["pts"]
        seen, todo = {i}, [i]
        while todo:
            v = todo.pop()
            for n in self._nbp.get(v, ()):
                if n in pts:
                    return True
                if n not in seen and (self.zu.get(n) in (None, k)) and km(self.pub.pos(n), ll) <= radius:
                    seen.add(n)
                    todo.append(n)
        return False

    def _zuordnen(self, durch, radius):
        kpos = [(k, v["latlon"]) for k, v in self.knoten.items()]
        for i in durch:
            if i in self.zu:
                continue
            for k, d in sorted(((k, km(self.pub.pos(i), ll)) for k, ll in kpos), key=lambda x: x[1]):
                if d > radius:
                    break
                kn_name = self.knoten[k]["name"]
                if self._rampe(i) != self._rampe(self.knoten[k]["rep"]):
                    continue
                if (kn_name not in PORTALKNOTEN or self.pub.st[i][1].startswith(kn_name)
                        or self._verbunden(i, k, radius)):
                    self.zu[i] = k
                    self.knoten[k]["pts"].add(i)
                    break

    def _neu(self, ab, kname, mem, durch):
        st = self.pub.st
        rep = max(mem, key=lambda i: ("(" not in st[i][1], durch[i]))
        kname = kname or st[rep][1]
        ab = ab or st[rep][4] or re.sub(r"[^A-ZÄÖÜ]", "", kname.upper())[:4] or str(st[rep][0])
        base, n = ab, 2
        while ab.upper() in self.knoten:
            ab, n = f"{base}{n}", n + 1
        w = sum(durch[i] for i in mem)
        lat = sum(st[i][2] * durch[i] for i in mem) / w
        lon = sum(st[i][3] * durch[i] for i in mem) / w
        self.knoten[ab.upper()] = dict(abbr=ab, name=kname, pts=set(mem), latlon=(lat, lon), rep=rep)
        for i in mem:
            self.zu[i] = ab.upper()

    def abstand(self, i: int) -> float:
        """km vom Betriebspunkt zum Hauptpunkt seines Knotens (dort gilt die Zeit des Knotens)."""
        if i not in self._abst:
            k = self.knoten[self.zu[i]]
            self._abst[i] = km(self.pub.pos(i), self.pub.pos(k["rep"]))
        return self._abst[i]

    def lauf(self, r: dict) -> list[list[dict]]:
        """Zuglauf -> Knotenfolge(n) [{at, arr, dep, halt, skipped}]; bei Wiederkehr eines Knotens geteilt.
        Zeit eines Knotens = Zeit am Punkt, der seinem Hauptpunkt am nächsten liegt (bei einem Rangierbahnhof
        mit Halt in einer Gruppe: Ankunft am ersten, Abfahrt am letzten Punkt)."""
        out, cur, skipped = [], None, 0
        for k, (i, an, ab, mk) in enumerate(r["pts"]):
            kn = self.zu.get(i)
            halt = mk == 0
            if kn is None:
                skipped += 1 if halt else 0
                continue
            if cur and cur[-1]["at"] == kn:
                c = cur[-1]
                if c["halt"] or halt:          # Halt im Knoten: von der ersten Ankunft bis zur letzten Abfahrt
                    c["dep"], c["halt"] = ab, True
                elif self.abstand(i) < c["_d"]:
                    c.update(arr=an, dep=ab, _d=self.abstand(i))
                continue
            if cur and any(s["at"] == kn for s in cur):      # Schlaufe: neue Folge ab dem letzten Knoten
                out.append(cur)
                last = dict(cur[-1], arr=cur[-1]["dep"], skipped=0)
                cur = [last]
            cur = cur or []
            cur.append(dict(at=kn, arr=an, dep=ab, halt=halt, skipped=skipped, _d=self.abstand(i)))
            skipped = 0
        if cur:
            out.append(cur)
        return [f for f in out if len(f) >= 2]


def minuten(folge: list[dict]) -> list[tuple[int | None, int | None]]:
    """Ganze Minuten (an, ab) je Knoten; mindestens 1′ Fahrzeit zwischen zwei Knoten (NGE braucht > 0)."""
    out, prev = [], None
    for i, s in enumerate(folge):
        an = None if i == 0 else max(round(s["arr"]), prev + 1)
        ab = None if i == len(folge) - 1 else max(round(s["dep"]), an if an is not None else -10**6)
        out.append((an, ab))
        prev = ab
    return out


def takt(stunden: set[int]) -> tuple[str, str]:
    """(frequency, timeCategory) für regelmässige Lagen; Stunden 0–23."""
    if len(stunden) >= 16:
        return "60", "7/24"
    if len(stunden) >= 8 and all(h % 2 == 0 for h in stunden):
        return "120", "7/24"
    if len(stunden) >= 8 and all(h % 2 == 1 for h in stunden):
        return "120+", "7/24"
    return "60", "einzeln"


def metadaten() -> dict:
    m = copy.deepcopy(default_metadata())
    cats = m["trainrunCategories"]
    nid = max(c["id"] for c in cats) + 1
    cid = max(c["id"] for c in m["netzgrafikColors"]) + 1
    g = next(c for c in cats if c["shortName"] == "G")
    for k, (name, short, hell, dunkel) in enumerate(ACHSEN):
        ref = "GA_" + re.sub(r"\W", "", short)
        cats.append(dict(g, id=nid + k, order=g["order"] + 1 + k, shortName=short, name=f"Güter {name}", colorRef=ref))
        m["netzgrafikColors"].append({
            "id": cid + k, "colorRef": ref, "color": hell, "colorFocus": dunkel, "colorMuted": hell + "55",
            "colorRelated": hell, "colorDarkMode": dunkel, "colorDarkModeFocus": hell,
            "colorDarkModeMuted": dunkel + "55", "colorDarkModeRelated": dunkel})
    tc = m["trainrunTimeCategories"]
    tc.append({"id": max(t["id"] for t in tc) + 1, "order": 0, "shortName": "einzeln",
               "name": "einzelne Lagen (Güterzüge, nicht stündlich)", "dayTimeInterval": [],
               "weekday": [1, 2, 3, 4, 5, 6, 7], "linePatternRef": "HVZ"})
    tc.append({"id": max(t["id"] for t in tc) + 1, "order": 0, "shortName": "zeitweise einzeln",
               "name": "zeitweise (*), einzelne Lagen", "dayTimeInterval": [], "weekday": [],
               "linePatternRef": "ZEITWEISE"})
    return m


def _cdist(a: int, b: int) -> int:
    d = (a - b) % 60
    return min(d, 60 - d)


def _median(v):
    v = sorted(v)
    return v[len(v) // 2]


def _modus_minute(ts):
    """häufigste Minute (mod 60); bei Gleichstand die mittlere."""
    c = collections.Counter(t % 60 for t in ts)
    top = max(c.values())
    return _median([m for m, n in c.items() if n == top])


def trassen(pub: Publikation, kn: Knoten, tage: list[int], tol_min: int = 2, tol_fz: int = 3,
            anteil: float = 0.5) -> tuple[list[dict], dict]:
    """Systemtrassen einer Datei (Tage) + Zahlen.

    1. Je gerichteter Knotenabschnitt und Status (regelmässig/zeitweise): Fahrten mit Abfahrt ±tol_min (mod 60)
       und Fahrzeit ±tol_fz bilden eine Lage.
    2. Lagen werden zu Trassen verkettet, nach der Zahl der Züge, die von einer Lage in die nächste übergehen
       (meiste zuerst; nur wenn ≥ anteil der kleineren Lage weiterfährt; jede Lage einmal).
    3. Trasse -> Linie: Minuten aus den Lagen (häufigste Abfahrt, mittlere Fahrzeit), Takt aus den Stunden
       aller Fahrten (auf den Trassenanfang umgerechnet), Farbe = Achse der meisten Züge.
    """
    lagen: list[dict] = []
    je_ab = collections.defaultdict(list)
    folgen = []
    zaehl = collections.Counter()
    nrs_tag = set()
    for r in pub.runs:
        st = [tag_status(r["vp"], r["zug"], t) for t in tage]
        if not any(st):
            continue
        zeitw = not all(s == 1 for s in st)
        zaehl["zeitweise" if zeitw else "regelmaessig"] += 1
        nrs_tag.add(r["nr"])
        for f in kn.lauf(r):
            mz = minuten(f)
            ids = []
            for i in range(len(f) - 1):
                ab, t, fz = (f[i]["at"], f[i + 1]["at"]), mz[i][1], mz[i + 1][0] - mz[i][1]
                hier = next((L for L in je_ab[(ab, zeitw)]
                             if _cdist(t, L["t"]) <= tol_min and abs(fz - L["fz"]) <= tol_fz), None)
                if hier is None:
                    hier = dict(id=len(lagen), ab=ab, zeitw=zeitw, t=t, fz=fz, fahrten=[])
                    lagen.append(hier)
                    je_ab[(ab, zeitw)].append(hier)
                ziel = f[i + 1]
                hier["fahrten"].append(dict(n=len(folgen), nr=r["nr"], gruppe=r["gruppe"], ab=t, fz=fz,
                                            halt_ziel=ziel["halt"], skipped=ziel["skipped"],
                                            weiter=(mz[i + 1][1] - mz[i + 1][0]) if i + 1 < len(f) - 1 else None))
                ids.append(hier["id"])
            folgen.append(ids)
            zaehl["laeufe"] += 1
    for L in lagen:
        L["t"] = _modus_minute([x["ab"] for x in L["fahrten"]])
        L["fz"] = max(1, _median([x["fz"] for x in L["fahrten"]]))
        L["n"] = len({x["n"] for x in L["fahrten"]})
    uebergang = collections.Counter((a, b) for ids in folgen for a, b in zip(ids, ids[1:]))
    nach, vor = {}, {}
    for (a, b), c in sorted(uebergang.items(), key=lambda kv: (-kv[1], kv[0])):
        if a in nach or b in vor or c < anteil * min(lagen[a]["n"], lagen[b]["n"]):
            continue
        x = b
        while x in nach and x != a:
            x = nach[x]
        if x == a:
            continue
        nach[a], vor[b] = b, a
    kat = {g[0]: g[1] for g in ACHSEN}
    linien = []
    for L in lagen:
        if L["id"] in vor:
            continue
        kette = [L["id"]]
        while kette[-1] in nach:
            kette.append(nach[kette[-1]])
        ls = [lagen[i] for i in kette]
        # Minuten der Trasse: Abfahrt je Lage auf die Ankunft davor ausrichten
        zeiten, t = [], ls[0]["t"]
        for k, x in enumerate(ls):
            if k:
                warte = (x["t"] - zeiten[-1][1]) % 60
                t = zeiten[-1][1] + warte if warte <= 45 else max(zeiten[-1][0] + 1, zeiten[-1][1] + warte - 60)
                zeiten[-1] = (zeiten[-1][0], min(zeiten[-1][1], t))
            zeiten.append((t, t + x["fz"]))
        # Fahrten: Stunde auf den Trassenanfang umgerechnet, je Zuglauf einmal
        start, zuege, gruppen = {}, set(), collections.Counter()
        for k, x in enumerate(ls):
            for fa in x["fahrten"]:
                if fa["n"] not in start:
                    start[fa["n"]] = fa["ab"] - (zeiten[k][0] - zeiten[0][0])
                    zuege.add(fa["nr"])
                    gruppen[fa["gruppe"]] += 1
        stunden = {math.floor(t0 / 60) % 24 for t0 in start.values()}
        freq, tcat = takt(stunden)
        zeitw = ls[0]["zeitw"]
        if zeitw:
            tcat = "zeitweise" if tcat == "7/24" else "zeitweise einzeln"
        gr = max(gruppen, key=lambda g: (gruppen[g], -[a[0] for a in ACHSEN].index(g)))
        stops = []
        for k in range(len(ls) + 1):
            at = ls[k]["ab"][0] if k < len(ls) else ls[-1]["ab"][1]
            kd = kn.knoten[at]
            d = {"at": kd["abbr"], "name": kd["name"], "latlon": kd["latlon"]}
            if k:
                d["arr"] = zeiten[k - 1][1]
                sk = _median([fa["skipped"] for fa in ls[k - 1]["fahrten"]])
                if sk:
                    d["skipped"] = sk
            if k < len(ls):
                d["dep"] = zeiten[k][0]
            if 0 < k < len(ls):
                fa = ls[k - 1]["fahrten"]
                if sum(1 for x in fa if not x["halt_ziel"]) * 2 > len(fa) and d["dep"] == d["arr"]:
                    d["pass"] = True
            stops.append(d)
        nrs = sorted(zuege, key=lambda z: (len(z), z))
        a, b = stops[0]["name"], stops[-1]["name"]
        # kurz, weil NGE den Namen an jeden Abschnitt schreibt; Relation, Fahrten und Nummern stehen in *_linien.json
        name = nrs[0] + (f" +{len(nrs) - 1}" if len(nrs) > 1 else "")
        linien.append({
            "name": name, "category": kat[gr], "frequency": freq, "timeCategory": tcat, "direction": "one_way",
            "stops": stops,
            "labels": [("Achse", gr), ("Status", "zeitweise (*)" if zeitw else "regelmässig")],
            "gueter": {"relation": f"{a} – {b}", "minute": zeiten[0][0] % 60, "fahrten": len(start), "zuege": nrs,
                       "stunden": sorted(stunden),
                       "achsen": dict(gruppen.most_common())},
        })
    reihe = [a[0] for a in ACHSEN]
    linien.sort(key=lambda l: (reihe.index(l["labels"][0][1]), l["labels"][1][1], -l["gueter"]["fahrten"],
                               l["stops"][0]["at"]))
    zaehl.update(lagen=len(lagen), linien=len(linien), zuege=len(nrs_tag))
    return linien, dict(zaehl)




def abgleich(spec: dict, pub: Publikation, kn: Knoten | None = None, tage: list[int] = (2, 3, 4, 5),
             tol: int = 3) -> dict:
    """Skizze (Spec mit Minuten) gegen die Güterzüge der Publikation, je Skizzenabschnitt A→B (Schritt O).

    Gemessen auf Betriebspunkte genau (nicht am Knoten): Abfahrt im Betriebspunkt A, Ankunft in B. Die Skizze
    enthält Systemtrassen, die nicht stündlich belegt sein müssen: «belegt» heisst, mindestens eine Fahrt
    (Di–Fr, auch zeitweise) hat Abfahrt in A ±tol (mod 60) und Fahrzeit A→B ±max(tol, 15 %).
    Halte unterwegs ≥ 3′ (meist Überholungen) werden je Abschnitt gezählt. Kürzel → Betriebspunkt aus
    ``SKIZZE_PUNKTE``, ergänzt/überschrieben durch ``spec["punkte"]`` (Wert: ein Betriebspunkt oder eine Liste). Linien mit ``"reserve": true`` werden
    nicht abgeglichen (Ergebnis «Reserve»).
    """
    punkte = {**SKIZZE_PUNKTE, **spec.get("punkte", {})}
    praefix = ("Basel SBB RB", "Lausanne-Triage")

    def idx(ab):
        namen = punkte.get(ab)
        if not namen:
            return set()
        namen = [namen] if isinstance(namen, str) else namen      # ein Name oder eine Liste (alle Punkte eines Knotens)
        return {i for i, s in pub.st.items()
                if any(s[1] == n or (n in praefix and s[1].startswith(n)) for n in namen)}

    def zeit(p, ab):
        v = p[2] if ab else p[1]
        return v if v is not None else (p[1] if ab else p[2])

    laeufe = []                       # (pts, nr, zeitweise)
    for r in pub.runs:
        st = [tag_status(r["vp"], r["zug"], t) for t in tage]
        if any(st):
            laeufe.append((r["pts"], r["nr"], not all(x == 1 for x in st)))
    zeilen = []
    for tr in spec["trainruns"]:
        richtungen = [("hin", tr["stops"])] + ([("zurück", tr["back"])] if tr.get("back") else [])
        for ri, stops in richtungen:
            for a, b in zip(stops, stops[1:]):
                A, B = idx(a["at"]), idx(b["at"])
                dep = a.get("dep", a.get("arr"))
                fz = b.get("arr", b.get("dep")) - dep
                z = dict(linie=tr["name"], richtung=ri, von=a["at"], nach=b["at"], skizze_ab=dep % 60,
                         skizze_fz=fz, takt=tr.get("frequency"), kategorie=tr.get("category"))
                lst = []
                if A and B:
                    for pts, nr, zw in laeufe:
                        ia = next((k for k, p in enumerate(pts) if p[0] in A), None)
                        if ia is None:
                            continue
                        ib = next((k for k in range(ia + 1, len(pts)) if pts[k][0] in B), None)
                        if ib is None:
                            continue
                        t0, t1 = zeit(pts[ia], True), zeit(pts[ib], False)
                        if t0 is None or t1 is None:
                            continue
                        halte = [pub.st[p[0]][1] for p in pts[ia + 1:ib]
                                 if p[1] is not None and p[2] is not None and p[2] - p[1] >= 3]
                        lst.append((round(t0), round(t1 - t0), nr, zw, halte))
                ok = [x for x in lst if _cdist(x[0], dep) <= tol and abs(x[1] - fz) <= max(tol, 0.15 * fz)]
                fz_ok = [x for x in lst if abs(x[1] - fz) <= max(tol, 0.15 * fz)]
                lagen = collections.Counter((x[0] % 60, x[1]) for x in lst)
                halte = collections.Counter(h for x in fz_ok for h in x[4])
                if tr.get("reserve"):
                    erg = "Reserve"
                elif not (A and B):
                    erg = "Knoten unbekannt"
                elif not lst:
                    erg = "kein Güterzug"
                elif ok:
                    erg = "belegt"
                elif fz_ok:
                    erg = "andere Minute"
                else:
                    erg = "andere Fahrzeit"
                z.update(fahrten=len(lst), passend=len(ok), stunden=sorted({x[0] // 60 % 24 for x in ok}),
                         zuege=sorted({x[2] for x in ok})[:12], davon_zeitweise=sum(1 for x in ok if x[3]),
                         fahrzeit_median=(sorted(x[1] for x in lst)[len(lst) // 2] if lst else None),
                         fahrzeit_gleich=len(fz_ok), halte_unterwegs=dict(halte.most_common(3)),
                         lagen=[dict(ab=m, fz=d, fahrten=n) for (m, d), n in lagen.most_common(3)], ergebnis=erg)
                zeilen.append(z)
    return dict(tage=list(tage), toleranz_min=tol, zeilen=zeilen,
                ergebnis=dict(collections.Counter(z["ergebnis"] for z in zeilen)))


def abgleich_md(ab: dict, jahr) -> str:
    L = [f"# Abgleich Skizze ↔ Publikation {jahr} (Di–Fr)", "",
         "Je Abschnitt der Skizze, auf Betriebspunkte genau: Güterzug-Fahrten der Publikation von A nach B (Di–Fr, "
         f"auch zeitweise), davon passend (Abfahrt ±{ab['toleranz_min']}′, Fahrzeit ±15 %; eine Fahrt genügt, "
         "Systemtrassen müssen nicht stündlich belegt sein), Fahrten mit gleicher Fahrzeit und deren Halte unterwegs "
         "(≥ 3′, meist Überholungen), häufigste Lagen (Abfahrt/Fahrzeit, Anzahl Fahrten).", "",
         "Ergebnis: " + ", ".join(f"{k} {v}" for k, v in sorted(ab["ergebnis"].items())), "",
         "| Linie (Skizze) | Abschnitt | Skizze ab/Fahrzeit | Fahrten | passend | Stunden | Median | gleiche Fz | Halte unterwegs "
         "| Lagen Publikation | Ergebnis |",
         "|---|---|---|---|---|---|---|---|---|---|---|"]
    for z in ab["zeilen"]:
        lag = ", ".join(f":{x['ab']:02d}/{x['fz']}′ ({x['fahrten']}×)" for x in z["lagen"])
        ha = ", ".join(f"{k} {v}×" for k, v in z["halte_unterwegs"].items())
        med = "" if z["fahrzeit_median"] is None else f"{z['fahrzeit_median']}′"
        L.append(f"| {z['linie']} ({z['richtung']}) | {z['von']}→{z['nach']} | :{z['skizze_ab']:02d}/{z['skizze_fz']}′ "
                 f"| {z['fahrten']} | {z['passend']} | {len(z['stunden'])} | {med} | {z['fahrzeit_gleich']} | {ha} | {lag} "
                 f"| {z['ergebnis']} |")
    return "\n".join(L) + "\n"


# ---------- Schema-Layout (Schritt N): Hauptachsen waagrecht/senkrecht, Perlschnur ----------
SCHEMA = Path(__file__).resolve().parent.parent / "examples" / "gueter_schema.json"
GRID = 32


def _geo(latlon):
    lat, lon = latlon
    return lon * 111.32 * math.cos(math.radians(46.8)), -lat * 111.32


def schema_raster(kn: Knoten, nb: dict, raster: dict) -> dict[str, tuple[float, float]]:
    """Rasterlage aller Knoten mit Güterverkehr.

    1. Hauptknoten aus dem Schema (``raster``: Kürzel -> [x, y, …]).
    2. Übrige Knoten, die nicht reine Durchgänge sind (≠ 2 Nachbarn): geografisch, an die nächsten vier
       Hauptknoten angelehnt (Versatz Raster − Geografie, nach Abstand gewichtet), auf ganze Raster gerundet.
    3. Ketten aus Durchgangsknoten (2 Nachbarn) zwischen zwei gesetzten Knoten: Perlschnur, gleich verteilt auf
       einem waagrecht/senkrechten Weg (mit einer Ecke; ein Perlenknoten sitzt in der Ecke).
    """
    keys = [k for k in kn.knoten if nb.get(k)]
    geo = {k: _geo(kn.knoten[k]["latlon"]) for k in keys}
    pos = {k: (float(v[0]), float(v[1])) for k, v in raster.items() if k in geo}
    fix = list(pos)
    if len(fix) < 2:
        return {}
    # Massstab Raster pro km (Median über Paare von Hauptknoten)
    q = sorted(math.dist(pos[a], pos[b]) / max(1e-6, math.dist(geo[a], geo[b]))
               for i, a in enumerate(fix) for b in fix[i + 1:])
    s = q[len(q) // 2]
    belegt = {(round(x), round(y)) for x, y in pos.values()}

    def frei(x, y):
        x, y = round(x), round(y)
        for r in range(0, 8):
            for dx in range(-r, r + 1):
                for dy in range(-r, r + 1):
                    if max(abs(dx), abs(dy)) == r and (x + dx, y + dy) not in belegt:
                        belegt.add((x + dx, y + dy))
                        return float(x + dx), float(y + dy)
        return float(x), float(y)

    def angelehnt(k):
        g = geo[k]
        nah = sorted(fix, key=lambda f: math.dist(g, geo[f]))[:4]
        w = [1 / max(0.5, math.dist(g, geo[f])) ** 2 for f in nah]
        x = sum(wi * (pos[f][0] + s * (g[0] - geo[f][0])) for wi, f in zip(w, nah)) / sum(w)
        y = sum(wi * (pos[f][1] + s * (g[1] - geo[f][1])) for wi, f in zip(w, nah)) / sum(w)
        return x, y

    perlen = {k for k in keys if k not in pos and len(nb[k]) == 2}
    for k in sorted((k for k in keys if k not in pos and k not in perlen),
                    key=lambda k: min(math.dist(geo[k], geo[f]) for f in fix)):
        pos[k] = frei(*angelehnt(k))
    # Ketten
    gesehen = set()
    for k0 in sorted(perlen):
        if k0 in gesehen:
            continue
        seiten = []
        for start in nb[k0]:                         # genau zwei Nachbarn
            prev, cur, teil = k0, start, []
            while cur in perlen and cur != k0:
                teil.append(cur)
                nxt = [n for n in nb[cur] if n != prev]
                prev, cur = cur, (nxt[0] if nxt else None)
            seiten.append((teil, cur))
        (t1, a), (t2, b) = seiten
        kette = list(reversed(t1)) + [k0] + t2
        gesehen.update(kette)
        if a not in pos or b not in pos or a == b or len(set(kette)) < len(kette):
            for k in kette:
                pos[k] = frei(*angelehnt(k))
            continue
        (ax, ay), (bx, by) = pos[a], pos[b]
        ecken = [(bx, ay), (ax, by)] if abs(bx - ax) >= abs(by - ay) else [(ax, by), (bx, ay)]

        def weg(e):
            return [(ax, ay), e, (bx, by)]

        def stoert(e):
            pts = weg(e)
            return sum(1 for (x, y) in belegt
                       for (p1, p2) in zip(pts, pts[1:])
                       if (min(p1[0], p2[0]) < x < max(p1[0], p2[0]) and abs(y - p1[1]) < 0.5)
                       or (min(p1[1], p2[1]) < y < max(p1[1], p2[1]) and abs(x - p1[0]) < 0.5))
        e = min(ecken, key=lambda e: stoert(e) + (10 if (round(e[0]), round(e[1])) in belegt
                                                  and e not in ((ax, ay), (bx, by)) else 0))
        pts = weg(e)
        l1, l2 = math.dist(pts[0], pts[1]), math.dist(pts[1], pts[2])
        n = len(kette)
        ts = [(i + 1) * (l1 + l2) / (n + 1) for i in range(n)]
        if l1 > 0 and l2 > 0 and n:                     # Perle in die Ecke
            j = min(range(n), key=lambda i: abs(ts[i] - l1))
            ts[j] = l1
        for k, t in zip(kette, ts):
            if t <= l1 and l1 > 0:
                f = t / l1
                p = (pts[0][0] + f * (pts[1][0] - pts[0][0]), pts[0][1] + f * (pts[1][1] - pts[0][1]))
            else:
                f = (t - l1) / l2 if l2 else 0
                p = (pts[1][0] + f * (pts[2][0] - pts[1][0]), pts[1][1] + f * (pts[2][1] - pts[1][1]))
            if (round(p[0]), round(p[1])) in belegt and abs(p[0] - round(p[0])) < 0.3 and abs(p[1] - round(p[1])) < 0.3:
                p = frei(*p)                            # Zelle schon besetzt: nächste freie
            pos[k] = (round(p[0], 2), round(p[1], 2))
            belegt.add((round(p[0]), round(p[1])))
    return pos


def schema_px(raster: dict, linien_listen: list[list[dict]], gap: int = 5 * GRID) -> dict[str, list[int]]:
    """Raster -> NGE-Koordinaten. Gleiche Rasterspalte/-zeile bleibt gleiches x/y (Linien bleiben waagrecht bzw.
    senkrecht); Abstände nach der Knotengrösse: Ports je Seite aus allen Dateien (Maximum), Knoten breit wie
    Ports oben/unten, hoch wie Ports links/rechts. Zeilen zuerst zusammengeschoben, dann Spalten."""
    from .nge import TOP, BOTTOM, LEFT, RIGHT, align
    kanten = []
    for linien in linien_listen:
        je = collections.Counter()
        for l in linien:
            at = [s["at"].upper() for s in l["stops"]]
            for a, b in zip(at, at[1:]):
                if a in raster and b in raster:
                    je[(a, b)] += 1
        kanten.append(je)

    def groessen(lage):
        """Ports je Seite (Seite wie NGE aus der Lage), Maximum über die Dateien -> Breite, Höhe."""
        ports = collections.defaultdict(collections.Counter)
        for je in kanten:
            c = collections.defaultdict(collections.Counter)
            for (a, b), n in je.items():
                (ax, ay), (bx, by) = lage[a], lage[b]
                c[a][align(bx - ax, by - ay)] += n
                c[b][align(ax - bx, ay - by)] += n
            for k, cc in c.items():
                for side, n in cc.items():
                    ports[k][side] = max(ports[k][side], n)
        w = {k: (max(2, ports[k][TOP], ports[k][BOTTOM]) + 1) * GRID for k in raster}
        h = {k: (max(2, ports[k][LEFT], ports[k][RIGHT]) + 2) * GRID for k in raster}
        return w, h

    def schieben(achse, groesse, ueberlappt):
        werte = sorted({raster[k][achse] for k in raster})
        glied = collections.defaultdict(list)
        for k in raster:
            glied[raster[k][achse]].append(k)
        px = {}
        for i, v in enumerate(werte):
            p = (px[werte[i - 1]] + GRID) if i else 0
            for u in werte[:i]:
                for m in glied[u]:
                    for k in glied[v]:
                        if ueberlappt(m, k):
                            p = max(p, px[u] + groesse[m] + gap)
            px[v] = -(-p // GRID) * GRID
        return {k: px[raster[k][achse]] for k in raster}

    # Schräge Abschnitte können nach dem Skalieren die Seite wechseln -> Grössen neu, bis es stabil ist
    lage = {k: tuple(v) for k, v in raster.items()}
    for _ in range(4):
        w, h = groessen(lage)
        ypx = schieben(1, h, lambda m, k: abs(raster[m][0] - raster[k][0]) < 1.5)
        xpx = schieben(0, w, lambda m, k: ypx[m] < ypx[k] + h[k] + gap and ypx[k] < ypx[m] + h[m] + gap)
        neu = {k: (xpx[k], ypx[k]) for k in raster}          # wie NGE: Seite aus den Ecken oben links
        if neu == lage:
            break
        lage = neu
    return {k: [xpx[k], ypx[k]] for k in raster}


def filtervorlagen(meta: dict, b: Builder) -> list[dict]:
    """Gespeicherte Filter (in NGE unter Filter wählbar): nur regelmässig, nur je eine Achse."""
    leer = dict(description="", filterNodeLabels=[], filterNoteLabels=[], filterTrainrunLabels=[],
                filterDirectionArrows=True, filterAsymmetryArrows=False, filterArrivalDepartureTime=True,
                filterTravelTime=True, filterBackwardTravelTime=True, filterTrainrunName=True, filterConnections=True,
                filterShowNonStopTime=True, filterTrainrunCategory=[], filterTrainrunFrequency=[],
                filterTrainrunTimeCategory=[], filterDirection=[], filterSymmetry=[], filterAllEmptyNodes=True,
                filterAllNonStopNodes=False, displayNodesFullName=False, filterNotes=False, timeDisplayPrecision=2,
                isTemporaryDisableFilteringOfItemsInView=False, temporaryEmptyAndNonStopFilteringSwitchedOff=False)
    out = []
    zeitw = [t for t in meta["trainrunTimeCategories"] if t["shortName"].startswith("zeitweise")]
    out.append(dict(leer, id=len(out), name="regelmässig (ohne *)", filterTrainrunTimeCategory=zeitw))
    for name, short, _, _ in ACHSEN:
        andere = [c for c in meta["trainrunCategories"] if c["shortName"] != short]
        out.append(dict(leer, id=len(out), name=f"nur {name}", filterTrainrunCategory=andere))
    return out


def bauen(pub_path: Path, out: Path, gz_path: Path | None = None, radius: float = 3.0, upk: float = 100,
          positions: dict | None = None, skizze: Path | None = None, min_stunden: int = 2,
          schema: Path | None = SCHEMA, duennen: bool = True) -> dict:
    pubd = json.load(gzip.open(pub_path, "rt", encoding="utf-8"))
    gz = json.load(open(gz_path, encoding="utf-8")) if gz_path else None
    pub = Publikation(pubd, gz)
    kn = Knoten(pub, radius, duennen=duennen)
    meta = metadaten()
    out.mkdir(parents=True, exist_ok=True)
    jahr = pubd["meta"].get("jahr", "")
    stand = dict(quelle=pubd["meta"].get("quelle"), publikation_erzeugt=pubd["meta"].get("erzeugt"), jahr=jahr,
                 lizenz=("Verein Rollmaterialverzeichnis Schweiz (VRS), rollmaterial.ch; Daten oev-info.ch / BAV"
                        if "VRS" in str(pubd["meta"].get("quelle")) else
                        "Systemaufgabe Kundeninformation (SKI), oev-info.ch – Lizenz ungeklärt"),
                 knoten=len(kn.knoten), radius_km=radius, ausgeduennt=kn.ausgeduennt,
                 kurzstuecke_weg=kn.kurzstuecke_weg, dateien={})
    # Trassen aller Tage zuerst (das Layout richtet sich nach der grössten Datei)
    dateien = {}
    for tag, tage in TAGE.items():
        alle, z = trassen(pub, kn, tage)
        dateien[tag] = (alle, [l for l in alle if len(l["gueter"]["stunden"]) >= min_stunden], z)
    lage = {}
    if schema and Path(schema).exists():
        sd = json.loads(Path(schema).read_text(encoding="utf-8"))
        nb, _ = kn.graph()
        r = schema_raster(kn, nb, {k.upper(): v for k, v in sd["raster"].items()})
        lage = schema_px(r, [d[0] for d in dateien.values()])
        stand["layout"] = dict(schema=Path(schema).name, hauptknoten=sum(1 for k in sd["raster"] if k.upper() in r),
                               knoten=len(lage))
        (out / f"gueter_{jahr}_positionen.json").write_text(json.dumps(lage, indent=0))
    lage.update({k.upper(): v for k, v in (positions or {}).items()})
    for tag, (alle, haupt, z) in dateien.items():
        z["dateien"] = {}
        # Hauptdatei: Systemtrassen (Lage in ≥ min_stunden Stunden); «_alle»: auch Einzellagen
        for art, linien in (("", haupt), ("_alle", alle)):
            b = Builder(None, meta, upk, lage or None)
            for l in linien:
                b.trainrun(l)
            d = b.to_json()
            d["filterData"] = {"filterSettings": filtervorlagen(meta, b)}
            err = validate.validate(d)
            if err:
                raise SystemExit(f"{tag}{art}: " + "; ".join(err[:5]))
            f = out / f"gueter_{jahr}_{tag}{art}.json"
            f.write_text(json.dumps(d, ensure_ascii=False, separators=(",", ":")))
            z["dateien"][f.name] = dict(
                linien=len(linien), knoten=len(d["nodes"]), abschnitte=len(d["trainrunSections"]),
                fahrten=sum(l["gueter"]["fahrten"] for l in linien),
                max_ports=max(((len(n["ports"]), n["betriebspunktName"]) for n in d["nodes"]), default=None),
                je_achse=dict(collections.Counter(next(t for g, t in l["labels"] if g == "Achse") for l in linien)),
                je_takt=dict(collections.Counter(f"{l['frequency']} {l['timeCategory']}" for l in linien)))
        z["datei"] = f"gueter_{jahr}_{tag}.json"
        stand["dateien"][tag] = z
        (out / f"gueter_{jahr}_{tag}_linien.json").write_text(json.dumps(
            [{k: l[k] for k in ("name", "category", "frequency", "timeCategory", "gueter")}
             | {"halte": [[s["at"], s.get("arr"), s.get("dep")] for s in l["stops"]]} for l in alle],
            ensure_ascii=False, indent=0))
    stand["knotenliste"] = {k: dict(name=v["name"], betriebspunkte=sorted(pub.st[i][1] for i in v["pts"]))
                            for k, v in sorted(kn.knoten.items())}
    if skizze:
        ab = abgleich(json.loads(Path(skizze).read_text(encoding="utf-8")), pub, kn)
        (out / f"gueter_{jahr}_abgleich_skizze.json").write_text(json.dumps(ab, ensure_ascii=False, indent=1))
        (out / f"gueter_{jahr}_abgleich_skizze.md").write_text(abgleich_md(ab, jahr), encoding="utf-8")
        stand["abgleich_skizze"] = ab["ergebnis"]
    (out / f"gueter_{jahr}_stand.json").write_text(json.dumps(stand, ensure_ascii=False, indent=1))
    return stand
