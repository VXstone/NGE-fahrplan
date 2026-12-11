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
    Chiasso Smistamento …), feste Knoten (Hauptknoten der Güterzug-Liste und der Handskizze Güter West),
    dazu jeder Punkt, an dem viele Güterzüge beginnen/enden oder sich der Güterverkehr in ≥ 3 Richtungen
    verzweigt; alles im Umkreis ``radius`` km gehört zum nächsten Knoten. Dazwischen liegende Punkte fallen weg,
    Halte dort zählen als ``numberOfStops``.
  - Systemtrassen (``trassen``): je Abschnitt Lagen (Abfahrt ±2′, Fahrzeit ±3′, über alle Stunden), verkettet
    wo die meisten Züge weiterfahren. Takt aus den Stunden (0–23 Uhr): ≥ 16 → 60′, ≥ 8 nur gerade/ungerade →
    120/120+, sonst Zeitkategorie «einzeln» (zeitweise: «zeitweise» bzw. «zeitweise einzeln»). Jede Richtung
    eine eigene Linie (one_way); Name = erste Zugnummer (+ Anzahl weiterer).
  - Zwei Dateien je Tag: ``gueter_<J>_<Tag>.json`` nur Lagen in ≥ 2 Stunden, ``…_alle.json`` alle.
  - Farbe = Achse (Kategorie je Achse, Farben wie die Ansicht «Güterverkehr» der Seite); Labels «Achse» und
    «Status», Filter-Vorlagen «regelmässig (ohne *)» und «nur <Achse>».
  - ``abgleich``: Handskizze (Spec) gegen die Publikation, je Skizzenabschnitt.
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
]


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

    def __init__(self, pub: Publikation, radius: float = 3.0, min_enden: int = 10):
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
            if any(km(pub.pos(i), pub.pos(j)) <= radius for j in self.zu):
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

    def _zuordnen(self, durch, radius):
        kpos = [(k, v["latlon"]) for k, v in self.knoten.items()]
        for i in durch:
            if i in self.zu:
                continue
            k, d = min(((k, km(self.pub.pos(i), ll)) for k, ll in kpos), key=lambda x: x[1])
            if d <= radius:
                self.zu[i] = k
                self.knoten[k]["pts"].add(i)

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


# Knoten der Handskizze Güter West (examples/gueter_west_skizze.json) -> Betriebspunkt der Publikation
SKIZZE_PUNKTE = {
    "RB": "Basel SBB RB", "LT": "Lausanne-Triage", "DMT": "Delémont", "MOU": "Moutier", "BI": "Biel/Bienne",
    "SCB": "Sonceboz-Sombeval", "VAL": "Vallorbe", "DAIL": "Daillens", "CHV": "Chavornay", "YV": "Yverdon-les-Bains",
    "NE": "Neuchâtel", "CORN": "Cornaux NE", "SO": "Solothurn", "HRK": "Härkingen Post", "KZ": "Kerzers",
    "ABE": "Aarberg", "LY": "Lyss", "PUI": "Puidoux", "PAL": "Palézieux", "ROM": "Romont FR",
    "FRI": "Fribourg/Freiburg", "BN": "Bern",
}


def abgleich(spec: dict, pub: Publikation, kn: Knoten, tage: list[int] = (2, 3, 4, 5), tol: int = 3) -> dict:
    """Skizze (Spec mit Minuten) gegen die Güterzüge der Publikation, je Skizzenabschnitt A→B.

    Gezählt werden Fahrten (Di–Fr: an mindestens einem Tag, auch zeitweise), die Knoten A und danach B berühren.
    «passt» = Abfahrt in A ±tol Minuten (mod 60) und Fahrzeit A→B ±max(tol, 15 %) wie in der Skizze.
    """
    def knoten_von(ab):
        name = SKIZZE_PUNKTE.get(ab)
        if not name:
            return None
        for i, k in kn.zu.items():
            if pub.st[i][1] == name or (name in ("Basel SBB RB", "Lausanne-Triage") and pub.st[i][1].startswith(name)):
                return k
        return None

    fahrten = []                      # (knotenfolge, minuten, nr, zeitweise)
    for r in pub.runs:
        st = [tag_status(r["vp"], r["zug"], t) for t in tage]
        if not any(st):
            continue
        for f in kn.lauf(r):
            fahrten.append(([s["at"] for s in f], minuten(f), r["nr"], not all(x == 1 for x in st)))
    zeilen = []
    for tr in spec["trainruns"]:
        richtungen = [("hin", tr["stops"])] + ([("zurück", tr["back"])] if tr.get("back") else [])
        for ri, stops in richtungen:
            for a, b in zip(stops, stops[1:]):
                ka, kb = knoten_von(a["at"]), knoten_von(b["at"])
                dep = a.get("dep", a.get("arr"))
                fz = b.get("arr", b.get("dep")) - dep
                z = dict(linie=tr["name"], richtung=ri, von=a["at"], nach=b["at"], skizze_ab=dep % 60,
                         skizze_fz=fz, takt=tr.get("frequency"), kategorie=tr.get("category"))
                if not ka or not kb or ka == kb:
                    z.update(ergebnis="kein Güterzug" if not (ka and kb) else "ein Knoten",
                             fahrten=0, passend=0, stunden=[], lagen=[])
                    zeilen.append(z)
                    continue
                lst = []
                for seq, mz, nr, zw in fahrten:
                    if ka in seq and kb in seq[seq.index(ka) + 1:]:
                        i, j = seq.index(ka), seq.index(kb, seq.index(ka) + 1)
                        lst.append((mz[i][1], mz[j][0] - mz[i][1], nr, zw))
                ok = [x for x in lst if _cdist(x[0], dep) <= tol and abs(x[1] - fz) <= max(tol, 0.15 * fz)]
                lagen = collections.defaultdict(set)
                for t, d, nr, zw in lst:
                    lagen[(t % 60, d)].add(t // 60 % 24)
                top = sorted(lagen.items(), key=lambda kv: -len(kv[1]))[:3]
                stunden = sorted({x[0] // 60 % 24 for x in ok})
                soll = 6 if tr.get("frequency") in ("120", "120+") else 12
                z.update(fahrten=len(lst), passend=len(ok), stunden=stunden,
                         zuege=sorted({x[2] for x in ok})[:12], davon_zeitweise=sum(1 for x in ok if x[3]),
                         lagen=[dict(ab=m, fz=d, stunden=len(h)) for (m, d), h in top],
                         ergebnis=("kein Güterzug" if not lst else "trifft" if len(stunden) >= soll / 2
                                   else "teilweise" if stunden else "andere Lage"))
                zeilen.append(z)
    return dict(tage=list(tage), toleranz_min=tol, zeilen=zeilen,
                ergebnis=dict(collections.Counter(z["ergebnis"] for z in zeilen)))


def abgleich_md(ab: dict, jahr) -> str:
    L = [f"# Abgleich Handskizze Güter West ↔ Publikation {jahr} (Di–Fr)", "",
         "Je Abschnitt der Skizze: Güterzug-Fahrten der Publikation zwischen den beiden Knoten (Di–Fr, auch zeitweise), "
         f"davon passend (Abfahrt ±{ab['toleranz_min']}′, Fahrzeit ±15 %), Stunden mit passender Fahrt, "
         "und die drei häufigsten Lagen der Publikation (Abfahrt/Fahrzeit, Anzahl Stunden).", "",
         "Ergebnis: " + ", ".join(f"{k} {v}" for k, v in sorted(ab["ergebnis"].items())), "",
         "| Linie (Skizze) | Abschnitt | Skizze ab/Fahrzeit | Fahrten | passend | Stunden | Lagen Publikation | Ergebnis |",
         "|---|---|---|---|---|---|---|---|"]
    for z in ab["zeilen"]:
        lag = ", ".join(f":{x['ab']:02d}/{x['fz']}′ ({x['stunden']} h)" for x in z["lagen"])
        L.append(f"| {z['linie']} ({z['richtung']}) | {z['von']}→{z['nach']} | :{z['skizze_ab']:02d}/{z['skizze_fz']}′ "
                 f"| {z['fahrten']} | {z['passend']} | {len(z['stunden'])} | {lag} | {z['ergebnis']} |")
    return "\n".join(L) + "\n"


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
          positions: dict | None = None, skizze: Path | None = None, min_stunden: int = 2) -> dict:
    pubd = json.load(gzip.open(pub_path, "rt", encoding="utf-8"))
    gz = json.load(open(gz_path, encoding="utf-8")) if gz_path else None
    pub = Publikation(pubd, gz)
    kn = Knoten(pub, radius)
    meta = metadaten()
    out.mkdir(parents=True, exist_ok=True)
    jahr = pubd["meta"].get("jahr", "")
    stand = dict(quelle=pubd["meta"].get("quelle"), publikation_erzeugt=pubd["meta"].get("erzeugt"), jahr=jahr,
                 lizenz="Systemaufgabe Kundeninformation (SKI), oev-info.ch – Lizenz ungeklärt",
                 knoten=len(kn.knoten), radius_km=radius, dateien={})
    for tag, tage in TAGE.items():
        alle, z = trassen(pub, kn, tage)
        z["dateien"] = {}
        # Hauptdatei: Systemtrassen (Lage in ≥ min_stunden Stunden); «_alle»: auch Einzellagen
        for art, linien in (("", [l for l in alle if len(l["gueter"]["stunden"]) >= min_stunden]), ("_alle", alle)):
            b = Builder(None, meta, upk, positions)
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
                je_achse=dict(collections.Counter(next(t for g, t in l["labels"] if g == "Achse") for l in linien)),
                je_takt=dict(collections.Counter(f"{l['frequency']} {l['timeCategory']}" for l in linien)))
        linien = alle
        z["datei"] = f"gueter_{jahr}_{tag}.json"
        stand["dateien"][tag] = z
        (out / f"gueter_{jahr}_{tag}_linien.json").write_text(json.dumps(
            [{k: l[k] for k in ("name", "category", "frequency", "timeCategory", "gueter")}
             | {"halte": [[s["at"], s.get("arr"), s.get("dep")] for s in l["stops"]]} for l in linien],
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
