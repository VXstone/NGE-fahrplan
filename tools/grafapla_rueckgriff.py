"""Rückgriff aufs Vorjahr für Felder ohne Blatt im laufenden Jahr (Schritt P).

  python tools/grafapla_rueckgriff.py grafapla_2027_zuege.json.gz grafapla_2026_zuege.json.gz

VRS (rollmaterial.ch) hat 2027 nur SBB/BLS-Felder, AB, ASM, SZU. Felder des Vorjahrs, die im laufenden Jahr fehlen
oder leer sind (RhB, und MGB/MOB/BOB/CJ, die schon im Vorjahr aus dem Vorvorjahr kamen), werden übernommen und mit
«stand» markiert (wie Schritt C). Die Datei wird an Ort und Stelle ergänzt.
"""
import gzip, json, sys


def lies(p):
    op = gzip.open if p.endswith(".gz") else open
    with op(p, "rt", encoding="utf-8") as f:
        return json.load(f)


def leer(f):
    return not any(v.get("zuege") for v in f.get("kat", {}).values())


ziel, vorjahr = sys.argv[1], sys.argv[2]
jetzt, vj = lies(ziel), lies(vorjahr)
jahr_vj = vorjahr.split("grafapla_")[-1][:4]
da = {f["feld"]: f for f in jetzt["felder"]}
neu = []
for f in vj["felder"]:
    alt = da.get(f["feld"])
    if leer(f) or (alt is not None and not leer(alt)):
        continue
    f = dict(f)
    f.setdefault("stand", f"Fahrplan {jahr_vj}")
    if alt is not None:
        jetzt["felder"].remove(alt)
    jetzt["felder"].append(f)
    neu.append(f"{f['feld']} ({f['stand']})")
jetzt["rueckgriff"] = neu
op = gzip.open if ziel.endswith(".gz") else open
with op(ziel, "wt", encoding="utf-8") as f:
    json.dump(jetzt, f, ensure_ascii=False)
print("Rückgriff:", ", ".join(neu) or "keiner", file=sys.stderr)
