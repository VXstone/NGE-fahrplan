"""Güterzüge der Publikation -> NGE (Schritt K): kleine künstliche Publikation, ohne Downloads."""
import gzip
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from nge_fahrplan import gueter, validate  # noqa: E402
from nge_fahrplan.cli import main  # noqa: E402

# Betriebspunkte (Index, UIC, Name, lat, lon, Kürzel) – Lage grob wie in echt
ST = [
    (0, 8500300, "Basel SBB RB Gr D", 47.535, 7.640, "RBD"),
    (1, 8500301, "Basel SBB RB Gr F", 47.533, 7.655, "RBF"),
    (2, 8500218, "Olten", 47.352, 7.908, "OL"),
    (3, 8502204, "Aarburg-Oftringen", 47.320, 7.904, "AO"),
    (4, 8500023, "Zofingen", 47.288, 7.946, "ZF"),
    (5, 8505000, "Luzern", 47.050, 8.310, "LZ"),
    (6, 8508000, "Härkingen Post", 47.305, 7.820, "HRK"),
    (7, 8500010, "Basel SBB", 47.547, 7.590, "BS"),
]


def lauf(*pts):
    flat = []
    for i, an, ab, mk in pts:
        flat += [i, an, ab, mk]
    return flat


def publikation():
    tr = []
    # Systemtrasse RB -> Olten -> Zofingen -> Luzern, stündlich :10, Mo–Fr (VP 15), 18 Stunden
    for h in range(4, 22):
        t = h * 60 + 10
        tr.append([f"{50000 + h}", "G", ["101"], "15", lauf((0, t - 5, t, 0), (1, t + 2, t + 2, 1), (2, t + 30, t + 30, 1),
                                                           (3, t + 33, t + 33, 1), (4, t + 37, t + 37, 1),
                                                           (5, t + 80, t + 80, 0))])
    # zeitweise (*) RB -> Härkingen, dreimal
    for h in (2, 9, 15):
        t = h * 60 + 40
        tr.append([f"{60000 + h}", "G", ["101"], "15*", lauf((0, t, t, 0), (2, t + 28, t + 28, 1), (6, t + 40, t + 40, 0))])
    # nur Sonntag, Olten -> Basel SBB (Gegenrichtung)
    tr.append(["40001", "G", ["101"], "07", lauf((2, 600, 600, 0), (7, 630, 630, 0))])
    # kein Güterzug: Reisezug und Lokfahrt
    tr.append(["2001", "R", ["101"], "17", lauf((7, 0, 0, 0), (2, 25, 25, 0))])
    tr.append(["28001L", "L", ["101"], "17", lauf((7, 0, 0, 0), (2, 25, 25, 0))])
    return {"meta": {"jahr": 2026, "quelle": "Test", "erzeugt": "heute"}, "st_n": len(ST), "st_add": [],
            "st_ref": [list(s) for s in ST], "tr": tr}


class Gueter(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp())
        cls.pub = cls.tmp / "publikation.json.gz"
        with gzip.open(cls.pub, "wt", encoding="utf-8") as f:
            json.dump(publikation(), f)
        cls.stand = gueter.bauen(cls.pub, cls.tmp / "out")

    def lade(self, tag):
        return json.loads((self.tmp / "out" / f"gueter_2026_{tag}.json").read_text())

    def test_vier_dateien_gueltig(self):
        for tag in ("Mo", "Di-Fr", "Sa", "So", "Mo_alle", "Di-Fr_alle", "Sa_alle", "So_alle"):
            d = self.lade(tag)
            self.assertEqual(validate.validate(d), [], tag)

    def test_rangierbahnhof_ein_knoten(self):
        namen = {n["betriebspunktName"]: n["fullName"] for n in self.lade("Mo")["nodes"]}
        self.assertEqual(namen.get("RB"), "Basel RB")
        self.assertNotIn("RBF", namen)

    def test_systemtrasse_stuendlich(self):
        d = self.lade("Di-Fr")
        cat = {c["id"]: c["shortName"] for c in d["metadata"]["trainrunCategories"]}
        freq = {f["id"]: f["shortName"] for f in d["metadata"]["trainrunFrequencies"]}
        tc = {t["id"]: t["shortName"] for t in d["metadata"]["trainrunTimeCategories"]}
        takt = [t for t in d["trainruns"] if tc[t["trainrunTimeCategoryId"]] == "7/24"]
        self.assertEqual(len(takt), 1)
        self.assertEqual(freq[takt[0]["frequencyId"]], "60")
        self.assertEqual(cat[takt[0]["categoryId"]], "G-CH")
        # Abfahrt aus dem Knoten Basel RB am letzten Punkt der Anlage (Gr F, :12), Ankunft Luzern :30
        self.assertEqual(takt[0]["name"], "50004 +17")
        sec = [s for s in d["trainrunSections"] if s["trainrunId"] == takt[0]["id"]]
        self.assertEqual(sec[0]["sourceDeparture"]["time"], 12)
        self.assertEqual(sum(s["travelTime"]["time"] for s in sec), 78)
        # Olten ist Durchfahrt (Transition ohne Halt)
        ol = next(n for n in d["nodes"] if n["betriebspunktName"] == "OL")
        self.assertTrue(all(t["isNonStopTransit"] for t in ol["transitions"]))

    def test_zeitweise_getrennt(self):
        d = self.lade("Di-Fr")
        tc = {t["id"]: t["shortName"] for t in d["metadata"]["trainrunTimeCategories"]}
        zw = [t for t in d["trainruns"] if tc[t["trainrunTimeCategoryId"]].startswith("zeitweise")]
        self.assertEqual(len(zw), 1)
        self.assertEqual(tc[zw[0]["trainrunTimeCategoryId"]], "zeitweise einzeln")
        lab = {l["id"]: l["label"] for l in d["labels"]}
        self.assertIn("zeitweise (*)", [lab[i] for i in zw[0]["labelIds"]])

    def test_tage(self):
        self.assertEqual(self.stand["dateien"]["Sa"]["linien"], 0)
        self.assertEqual(len(self.lade("So")["trainruns"]), 0)        # Einzelzug: nur in «_alle»
        so = self.lade("So_alle")
        self.assertEqual(len(so["trainruns"]), 1)
        self.assertEqual(so["trainruns"][0]["name"], "40001")

    def test_filtervorlagen(self):
        fs = self.lade("Di-Fr")["filterData"]["filterSettings"]
        self.assertEqual(fs[0]["name"], "regelmässig (ohne *)")
        self.assertEqual({t["shortName"] for t in fs[0]["filterTrainrunTimeCategory"]}, {"zeitweise", "zeitweise einzeln"})

    def test_farbe_je_achse(self):
        m = self.lade("Mo")["metadata"]
        refs = {c["colorRef"] for c in m["netzgrafikColors"]}
        for c in m["trainrunCategories"]:
            if c["shortName"].startswith("G-"):
                self.assertIn(c["colorRef"], refs)

    def test_cli_mit_skizze(self):
        # künstliche Skizze (die echte Handskizze ist privat und liegt nicht im Repo)
        skizze = self.tmp / "skizze.json"
        skizze.write_text(json.dumps({"trainruns": [{"name": "G Test", "category": "G", "frequency": "60",
                                                     "stops": [{"at": "RB", "dep": 12}, {"at": "SO", "arr": 40}]}]}))
        out = self.tmp / "cli"
        main(["gueter", "--pub", str(self.pub), "--out", str(out), "--skizze", str(skizze)])
        ab = json.loads((out / "gueter_2026_abgleich_skizze.json").read_text())
        self.assertTrue(ab["zeilen"])
        self.assertTrue((out / "gueter_2026_abgleich_skizze.md").read_text().startswith("# Abgleich"))

    def test_abgleich_punkte_reserve(self):
        """Abgleich auf Betriebspunkte genau: eigene Kürzel (punkte), «belegt», Reserve-Linien nicht abgeglichen."""
        pub = gueter.Publikation(json.load(gzip.open(self.pub, "rt", encoding="utf-8")))
        spec = {"punkte": {"OLT": ["Olten", "Olten Hammer"]}, "trainruns": [
            {"name": "G passt", "stops": [{"at": "RB", "dep": 10}, {"at": "OLT", "arr": 40}]},
            {"name": "G falsch", "stops": [{"at": "RB", "dep": 40}, {"at": "OLT", "arr": 90}]},
            {"name": "G Reserve", "reserve": True, "stops": [{"at": "RB", "dep": 10}, {"at": "OLT", "arr": 40}]}]}
        ab = gueter.abgleich(spec, pub)
        erg = [z["ergebnis"] for z in ab["zeilen"]]
        self.assertEqual(erg, ["belegt", "andere Fahrzeit", "Reserve"])
        self.assertGreater(ab["zeilen"][0]["passend"], 0)

    def test_bergstrecke_nicht_im_portalknoten(self):
        """Schritt Q: Punkt 2 km neben einem Portalknoten, aber nur über die Bergstrecke erreichbar (Lalden bei
        Visp), gehört nicht zum Knoten; ein Punkt gleichen Namens (Visp MGB-bvz) schon; Goppenstein wird Knoten."""
        st = [(0, 1, "Brig", 46.319, 7.988, "BR"), (1, 2, "Visp", 46.294, 7.882, "VI"),
              (2, 3, "Lalden", 46.300, 7.906, "LAL"), (3, 4, "Goppenstein", 46.368, 7.755, "GO"),
              (4, 5, "Frutigen", 46.588, 7.648, "FR"), (5, 6, "Visp MGB-bvz", 46.293, 7.880, "VIM"),
              (6, 7, "Zermatt", 46.024, 7.748, "ZE")]
        tr = []
        for h in range(4, 20):
            t = h * 60
            tr.append([f"{40000 + h}", "G", ["352"], "17", lauf((0, t, t, 0), (2, t + 6, t + 6, 1), (3, t + 30, t + 30, 1),
                                                              (4, t + 60, t + 60, 0))])
            tr.append([f"{43000 + h}", "G", ["391"], "17", lauf((0, t + 20, t + 20, 0), (1, t + 28, t + 28, 1),
                                                              (4, t + 55, t + 55, 0))])
        tr.append(["4207", "G", ["MGB"], "17", lauf((5, 300, 300, 0), (6, 400, 400, 0))])
        pub = gueter.Publikation({"meta": {"jahr": 2027}, "st_n": len(st), "st_add": [],
                                  "st_ref": [list(x) for x in st], "tr": tr})
        kn = gueter.Knoten(pub, duennen=False)
        self.assertNotEqual(kn.zu.get(2), kn.zu.get(1))        # Lalden nicht bei Visp
        self.assertEqual(kn.zu.get(5), kn.zu.get(1))           # Visp MGB-bvz bei Visp
        self.assertIn("Goppenstein", {v["name"] for v in kn.knoten.values()})

    def test_rampe_getrennt_von_tallinie(self):
        """Ausserberg (Rampe) liegt 0,7 km neben St. German (Tallinie): zwei Knoten, Rampenpunkte nicht im Talknoten."""
        st = [(0, 1, "Brig", 46.319, 7.988, "BR"), (1, 2, "St. German (Abzw)", 46.306, 7.828, "STGE"),
              (2, 3, "Ausserberg", 46.312, 7.833, "AB"), (3, 4, "Eggerberg", 46.307, 7.875, "EGG"),
              (4, 5, "Sierre/Siders", 46.292, 7.532, "SIE"), (5, 6, "Goppenstein", 46.368, 7.755, "GO"),
              (6, 7, "Viktoria (Spw)", 46.305, 7.850, "VIK")]
        tr = []
        for h in range(4, 20):
            t = h * 60
            tr.append([f"{40000 + h}", "G", ["352"], "17", lauf((0, t, t, 0), (3, t + 8, t + 8, 1), (6, t + 11, t + 11, 1),
                                                              (2, t + 14, t + 14, 1), (5, t + 30, t + 30, 0))])
            tr.append([f"{43000 + h}", "G", ["100"], "17", lauf((0, t + 20, t + 20, 0), (1, t + 32, t + 32, 1),
                                                              (6, t + 33, t + 33, 1) if h == 5 else (1, t + 32, t + 32, 1),
                                                              (4, t + 50, t + 50, 0))])
        pub = gueter.Publikation({"meta": {"jahr": 2027}, "st_n": len(st), "st_add": [],
                                  "st_ref": [list(x) for x in st], "tr": tr})
        kn = gueter.Knoten(pub, duennen=False)
        self.assertNotEqual(kn.zu.get(1), kn.zu.get(2))
        self.assertNotEqual(kn.zu.get(6), kn.zu.get(1))

    def test_ausduennen(self):
        """Reiner Durchgangsknoten fällt weg, wenn er nicht geschützt ist; Halte/Zeiten bleiben."""
        pub = gueter.Publikation(json.load(gzip.open(self.pub, "rt", encoding="utf-8")))
        kn = gueter.Knoten(pub, duennen=False)
        self.assertIn("ZF", kn.knoten)
        kn.ausduennen(set())
        self.assertNotIn("ZF", kn.knoten)
        self.assertIn("ZF", kn.ausgeduennt)
        r = next(r for r in pub.runs if r["zug"] == "50004")
        self.assertEqual([s["at"] for s in kn.lauf(r)[0]][0], "RB")
        self.assertNotIn("ZF", [s["at"] for s in kn.lauf(r)[0]])

    def test_schema_layout(self):
        """Hauptknoten senkrecht übereinander, Durchgangsknoten dazwischen als Perle auf derselben Linie."""
        schema = self.tmp / "schema.json"
        schema.write_text(json.dumps({"raster": {"RB": [0, 0], "OL": [0, 4], "LZ": [0, 8]}}))
        out = self.tmp / "schema"
        st = gueter.bauen(self.pub, out, schema=schema, duennen=False)
        pos = json.loads((out / "gueter_2026_positionen.json").read_text())
        self.assertEqual(st["layout"]["hauptknoten"], 3)
        self.assertEqual(len({pos[k][0] for k in ("RB", "OL", "ZF", "LZ")}), 1)        # eine senkrechte Linie
        self.assertTrue(pos["RB"][1] < pos["OL"][1] < pos["ZF"][1] < pos["LZ"][1])
        d = json.loads((out / "gueter_2026_Di-Fr.json").read_text())
        n = {x["betriebspunktName"]: x for x in d["nodes"]}
        self.assertEqual([n["OL"]["positionX"], n["OL"]["positionY"]], pos["OL"])
        # Abstand nach Knotengrösse: OL tiefer als RB samt seiner Höhe
        self.assertGreater(pos["OL"][1] - pos["RB"][1], 64)


if __name__ == "__main__":
    unittest.main()
