"""Grafische Fahrpläne (Bildfahrpläne) von tp-info.ch holen.

  python tools/grafapla.py <ausgabeordner> [--year 2026]

Die SBB publiziert pro Fahrplanfeld einen grafischen Fahrplan als PDF
(tp-info.ch/sites/default/files/grafapla/<Jahr>/G<Feld>.pdf). Darin stehen auch
Güterzüge (5-stellige Zugnummern, Suffix F = fakultativ). Es gibt kein
Verzeichnis-Listing; darum: Verzeichnis GZVJ (xlsx/pdf) auswerten und zusätzlich
alle Feldnummern 100–999 (plus 00d/00f Zeichenerklärung) durchprobieren.
Seit Schritt E: GZVJ gibt es nur 2020–2023 (BAV-Archivliste, seit 2024 404). Massgebend ist die
Listenseite mit Jahresfilter (?year=<id>&items_per_page=1000); dort stehen auch Namen, die das
Durchprobieren nicht trifft (2025: GMGBS/GMGBW Sommer/Winter, GDB1–3 DB Basel Bad).
Ergebnis: grafapla_<Jahr>.zip + grafapla_<Jahr>.json (Liste, Titel, Grösse).
"""
import argparse, io, json, re, sys, time, urllib.request, zipfile, concurrent.futures as cf
from pathlib import Path

UA = {"User-Agent": "nge-fahrplan/0.1 (+https://github.com/VXstone/NGE-fahrplan)"}
BASES = ["https://www.oev-info.ch/sites/default/files/grafapla/{y}/",
         "https://www.tp-info.ch/sites/default/files/grafapla/{y}/",
         "https://tp-info.ch/sites/default/files/grafapla/{y}/"]
# Liste aller Bahnen (SBB und übrige, z. B. Blonay–Chamby): Seitenweise, 25 Einträge je Seite
LISTE = "https://www.oev-info.ch/de/fahrplan-aktuell/grafische-fahrplaene?page={p}"

# Ab Fahrplan 2027 (Schritt P): oev-info.ch führt das Jahr nicht, die SKI verweist offiziell auf den Verein
# Rollmaterialverzeichnis Schweiz (VRS). Gleiches SKI-Layout, gleiche Feldnummern, Dateien «<Jahr>_G<feld>.pdf».
VRS_AB = 2027
VRS_LISTE = "https://www.rollmaterial.ch/download/grafik.php?jahr={y}"
VRS_PDF = "https://www.rollmaterial.ch/grafik/{y}_{n}.pdf"
QUELLE = {"ski": "Systemaufgabe Kundeninformation (SKI), oev-info.ch, erstellt von SBB Infrastruktur bzw. den Bahnen",
          "vrs": "Verein Rollmaterialverzeichnis Schweiz (VRS), rollmaterial.ch; Daten oev-info.ch / BAV"}

ap = argparse.ArgumentParser(); ap.add_argument("out"); ap.add_argument("--year", type=int, default=2026)
ap.add_argument("--quelle", choices=["auto", "ski", "vrs"], default="auto",
                help=f"auto = VRS ab {VRS_AB}, sonst SKI (oev-info.ch)")
a = ap.parse_args(); out = Path(a.out); out.mkdir(parents=True, exist_ok=True); y = a.year
quelle = a.quelle if a.quelle != "auto" else ("vrs" if y >= VRS_AB else "ski")


def get(url, timeout=60):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def vrs_name(n):
    """VRS-Dateiname → Name wie bei der SKI: «G101», «GAB1_GAW» → «GAB1», «GAB2_TSA_AG» → «GAB2»."""
    return n.split("_")[0] + ".pdf"


def vrs_holen():
    """Liste von rollmaterial.ch lesen, PDFs holen (seriell, kleiner Vereinsserver). Die Liste hat Tippfehler
    (17.12.2026: Zeile 661 zeigt auf 2027_G561.pdf, 404) → zusätzlich die Feldnummern des Vorjahrs probieren."""
    log = {"jahr": y, "quelle": QUELLE["vrs"], "quellen": [VRS_LISTE.format(y=y)], "dateien": {}, "fehler": [], "fehlt": []}
    html = get(VRS_LISTE.format(y=y)).decode("utf-8", "ignore")
    namen = set(re.findall(rf"/grafik/{y}_(G[0-9A-Za-z_-]+)\.pdf", html))
    log["aus_liste"] = len(namen)
    try:   # Felder des Vorjahrs (Dateiliste im Release), nur Nummern-Felder
        vj = json.loads(get(f"https://github.com/VXstone/NGE-fahrplan/releases/download/grafapla-{y - 1}/grafapla_{y - 1}.json"))
        namen |= {n[:-4] for n in vj.get("dateien", {}) if re.fullmatch(r"G\d{3}\.pdf", n)}
    except Exception as e:  # noqa
        log["fehler"].append(f"Vorjahresliste: {type(e).__name__}")
    zbuf = out / f"grafapla_{y}.zip"
    with zipfile.ZipFile(zbuf, "w", zipfile.ZIP_STORED) as z:
        for n in sorted(namen):
            ziel = vrs_name(n)
            if ziel in log["dateien"]:
                continue
            url = VRS_PDF.format(y=y, n=n)
            data = None
            for versuch in range(3):
                try:
                    data = get(url, timeout=120)
                    break
                except urllib.error.HTTPError as e:
                    if e.code == 404:
                        break
                    time.sleep(5)
                except Exception:  # noqa
                    time.sleep(5)
            if not data or data[:4] != b"%PDF":
                log["fehlt"].append(n)
                continue
            z.writestr(ziel, data)
            log["dateien"][ziel] = {"url": url, "kb": len(data) // 1024}
            time.sleep(0.3)
        z.writestr("vorjahr/jahr.txt", str(y - 1))   # Bahnen ohne VRS-Blatt: Rückgriff im Workflow (grafapla_rueckgriff)
    log["vorjahr"] = {}
    print(f"VRS: {len(log['dateien'])} PDFs, fehlen {log['fehlt']}", file=sys.stderr)
    (out / f"grafapla_{y}.json").write_text(json.dumps(log, ensure_ascii=False, indent=1))
    sys.exit(0 if log["dateien"] else 1)


if quelle == "vrs":
    import urllib.error
    vrs_holen()


def first_ok(name, jahr=None):
    for b in BASES:
        try:
            data = get(b.format(y=jahr or y) + name)
            if data[:4] == b"%PDF" or name.endswith(".xlsx"):
                return b.format(y=jahr or y) + name, data
        except Exception:
            pass
    return None, None


log = {"jahr": y, "quelle": QUELLE["ski"], "quellen": [], "dateien": {}, "fehler": []}
names = set()
# 1) Verzeichnis
for vz in ("GZVJ.xlsx", "GZVJ.pdf"):
    url, data = first_ok(vz)
    if not data:
        continue
    log["quellen"].append(url)
    txt = ""
    if vz.endswith(".xlsx"):
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            txt = " ".join(z.read(n).decode("utf-8", "ignore") for n in z.namelist() if n.endswith(".xml"))
    else:
        txt = data.decode("latin-1", "ignore")
    for m in re.finditer(rf"/{y}/(G[0-9A-Za-z_]+)\.pdf", txt):
        names.add(m.group(1) + ".pdf")
log["aus_verzeichnis"] = len(names)
# 1b) Listenseiten von oev-info.ch durchblättern (enthält auch die Nicht-SBB-Strecken)
titel = {}
leer = 0
for pg in range(0, 200):
    try:
        html = get(LISTE.format(p=pg)).decode("utf-8", "ignore")
    except Exception as e:  # noqa
        log["fehler"].append(f"Liste Seite {pg}: {type(e).__name__}")
        break
    neu = 0
    for m in re.finditer(rf"/grafapla/{y}/([^\"'/?#]+\.pdf)", html):
        n = m.group(1)
        neu += 1          # Links auf der Seite (auch schon bekannte)
        names.add(n)
    for m in re.finditer(r">\s*(G[0-9A-Za-z_-]+)\s*<.*?>\s*([^<>]{3,120}?)\s*<", html, re.S):
        titel.setdefault(m.group(1), m.group(2).strip())
    leer = leer + 1 if neu == 0 else 0
    if leer >= 3:
        break
# 1c) Liste mit Jahresfilter: Jahres-ID aus dem Auswahlfeld «year» der ersten Listenseite
try:
    html = get(LISTE.format(p=0)).decode("utf-8", "ignore")
    sel = re.search(r'<select[^>]*name="year"[^>]*>(.*?)</select>', html, re.S)
    jid = dict((t.strip(), v) for v, t in re.findall(r'<option[^>]*value="([^"]*)"[^>]*>([^<]*)<', sel.group(1))).get(str(y))
    if jid:
        html = get(f"https://www.oev-info.ch/de/fahrplan-aktuell/grafische-fahrplaene?year={jid}&items_per_page=1000").decode("utf-8", "ignore")
        jl = set(re.findall(rf"/grafapla/{y}/([^\"'/?#]+\.pdf)", html))
        log["aus_jahresliste"] = len(jl)
        names |= jl
    else:
        log["fehler"].append(f"Jahresfilter: keine ID für {y}")
except Exception as e:  # noqa
    log["fehler"].append(f"Jahresliste: {type(e).__name__}")
log["aus_liste"] = len(names)
log["listenseiten"] = pg + 1
# 2) Durchprobieren
names |= {f"G{n}.pdf" for n in range(100, 1000)} | {"G00d.pdf", "G00f.pdf", "G00i.pdf"}
# Bahnen, deren Fahrpläne unter ihrem Kürzel liegen (z. B. GBOB.pdf, GRhB1.pdf)
BAHNEN = ["AB", "AOMC", "ASD", "ASM", "AVA", "BAM", "BC", "BDWM", "BLM", "BLS", "BLT", "BOB", "BRB", "CJ", "DFB", "FART",
          "FB", "FLP", "FW", "GGB", "JB", "LEB", "MBC", "MGB", "MIB", "MOB", "MVR", "NStCM", "NSTCM", "OeBB", "PB", "RB",
          "RBS", "RhB", "RHB", "SBB", "SOB", "STB", "SZU", "TB", "TMR", "TPC", "TPF", "TRAVYS", "TRN", "TRA", "WAB",
          "WB", "WSB", "zb", "ZB", "ZSG", "TL", "SGV", "VZO", "SMC", "SNB", "UeBB", "GoldenPass", "BLSN"]
names |= {f"G{b}{n}.pdf" for b in BAHNEN for n in ["", "1", "2", "3", "4", "5", "6", "7", "8", "9", "10", "11", "12"]}


VORJAHR = ["GMGBS.pdf", "GMGBW.pdf", "GMOB.pdf", "GBOB.pdf", "GCJ.pdf"]


def fetch(name):
    url, data = first_ok(name)
    return name, url, data


zbuf = out / f"grafapla_{y}.zip"
with zipfile.ZipFile(zbuf, "w", zipfile.ZIP_STORED) as z, cf.ThreadPoolExecutor(8) as ex:
    for name, url, data in ex.map(fetch, sorted(names)):
        if not data or data[:4] != b"%PDF":
            continue
        z.writestr(name, data)
        head = data[:200000].decode("latin-1", "ignore")
        log["dateien"][name] = {"url": url, "kb": len(data) // 1024}
    # Vorjahr (Schritt C): Blätter mit eigenem Leser, die dieses Jahr fehlen oder nicht lesbar sind (MGB, MOB, BOB
    # nur bis 2025; CJ 2026 ohne Textebene). Liegen im ZIP unter vorjahr/, grafapla_parse nimmt sie nur als Ersatz.
    log["vorjahr"] = {}
    z.writestr("vorjahr/jahr.txt", str(y - 1))
    for name in VORJAHR:
        if name in log["dateien"] and not name.startswith("GCJ"):
            continue
        url, data = first_ok(name, y - 1)
        if data and data[:4] == b"%PDF":
            z.writestr("vorjahr/" + name, data)
            log["vorjahr"][name] = {"url": url, "kb": len(data) // 1024}
print(f"{len(log['dateien'])} PDFs, Vorjahr {len(log['vorjahr'])}", file=sys.stderr)
(out / f"grafapla_{y}.json").write_text(json.dumps(log, ensure_ascii=False, indent=1))
sys.exit(0 if log["dateien"] else 1)
