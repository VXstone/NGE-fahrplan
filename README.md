# nge-fahrplan

DIDOK-/atlas-Dienststellen und den offiziellen Schweizer Fahrplan (HRDF) abfragen
und daraus Netzgrafik-Editor-Dateien zeichnen
([OpenRailAssociation/netzgrafik-editor-frontend](https://github.com/OpenRailAssociation/netzgrafik-editor-frontend)).

Reines Python ≥ 3.10, **keine Abhängigkeiten**. Fasst den Workflow aus dem
`NGE_JSON_Cookbook.md` (Projekt „NGE Files") in ein wiederverwendbares Werkzeug.

```
 opentransportdata.swiss                       dieses Repo                         NGE
 ┌────────────────────────┐   fetch   ┌────────────┐ stations ┌──────────────┐
 │ atlas Service Points   │ ────────► │ data/      │ ───────► │ stations.csv │──┐
 │ (Nachfolger DIDOK)     │           │  didok.csv │          └──────────────┘  │
 │ Fahrplan HRDF 5.40 ZIP │ ────────► │  hrdf.zip  │──┐                         │
 └────────────────────────┘           └────────────┘  │ extract                 │ build
                                                      ▼                         ▼
                                    trips.json ─suggest─► spec.json ──────► netzgrafik.json
                                    (Einzelfahrten)       (Taktlinien,       (Import in NGE)
                                                           von Hand prüfbar)
```

## Am schnellsten: vorbereitete Daten

Der Workflow `.github/workflows/fahrplandaten.yml` holt jeden Samstag (und auf
Knopfdruck unter *Actions → Fahrplandaten → Run workflow*) atlas, HRDF und die
Betriebspunkte aus topo-daten und legt ins Release **`fahrplandaten`**:

| Datei | Inhalt |
|---|---|
| `stations.csv` | Stationsdatenbank (atlas + topo-daten + HRDF) |
| `trips_bahn.json.gz` | alle Bahnfahrten des Referenztags (Dienstag Mitte Fahrplanjahr), Halte an allen Stationen |
| `stand.json` | Zeitpunkt, Quellen, Ergebnis jedes Schritts, Zahlen und Stichproben |
| `zugzahlen.csv.gz` | data.sbb.ch «Züge pro Streckenabschnitt» (Jahreswerte, Personen + Güter), `;`-getrennt |
| `zugzahlen_monat.csv.gz` | data.sbb.ch «Züge pro Streckenabschnitt und Monat», Güterzüge separat (`DTV_G_*`) |

Die Zugzahlen sind ein Zusatz: schlägt ihr Download fehl, werden die Fahrplandaten
trotzdem aktualisiert (Ergebnis unter `zusatz` in `stand.json`). Einzeln holen:
`python -m nge_fahrplan fetch --zugzahlen` (braucht Zugang zu data.sbb.ch).

Damit braucht niemand mehr das 450-MB-ZIP:

```bash
python -m nge_fahrplan fetch --release          # ein paar MB nach data/
python -m nge_fahrplan run --stations BN,KZ,INS,NE,CF --from-trips data/trips_bahn.json.gz --out ne.json
```

## Schnellstart mit Rohdaten

```bash
git clone <repo> && cd nge-fahrplan
python -m nge_fahrplan fetch                 # neueste atlas-CSV + HRDF-ZIP nach data/ (~500 MB)
python -m nge_fahrplan stations              # data/stations.csv (Kürzel, Name, Nummer, WGS84)

# Region per Liste (Reihenfolge = Linienrichtung) ...
python -m nge_fahrplan run --stations BN,KZ,INS,NE,CF,LL --out neuenburg.json
# ... oder per Umkreis
python -m nge_fahrplan run --around OL --radius 12 --out olten.json
```

`run` macht `extract` → `suggest` → `build` → `validate` und legt die
Zwischenstände in `work/` ab. Für Qualitätsarbeit die Schritte einzeln:

```bash
python -m nge_fahrplan find "Chaux"                          # Kürzel nachschlagen
python -m nge_fahrplan extract --stations BN,KZ,INS,NE --out trips.json
python -m nge_fahrplan lines   --trips trips.json            # QA-Tabelle: Linie, Lagen, Takt
python -m nge_fahrplan suggest --trips trips.json --out spec.json
#   spec.json von Hand bereinigen (Namen, "skip": true, Takt, Zeiten ...)
python -m nge_fahrplan build   --spec spec.json --out netzgrafik.json
python -m nge_fahrplan departures netzgrafik.json NE         # Minuten vs. SMA-Netzgrafik
```

Knoten in NGE verschoben? Positionen übernehmen und neu bauen:

```bash
python -m nge_fahrplan positions netzgrafik_aus_nge.json --out positions.json
python -m nge_fahrplan build --spec spec.json --positions positions.json
```

Optional installieren (`pip install -e .`), dann heisst der Befehl `nge-fahrplan`.

## Datenquellen

| Was | Datensatz | Befehl |
|---|---|---|
| Dienststellen (DIDOK → atlas v2): Nummer, Kürzel, Name, Koordinaten | opendata.swiss `service-point-v2` (`actual-date-swiss-service-point.csv`) | `fetch --didok` |
| Fahrplan | opendata.swiss `fahrplan-JJJJ-hrdf-format-5-4` (HRDF 5.40, 2× pro Woche neu) | `fetch --hrdf --year 2026` |
| Betriebspunkte inkl. Abzweigstellen («Olten Ost (Abzw)») | Release `vorbereitung` von [VXstone/topo-daten](https://github.com/VXstone/topo-daten) (`betriebspunkte.json`, dort monatlich aus data.sbb.ch «Linie mit Betriebspunkten» + OSM gebaut) | `fetch --topo` |
| Alternativ | `haltestelle-haltekante.csv` / alter DIDOK-Export von data.sbb.ch (manuell herunterladen, data.sbb.ch sperrt Skripte) | `stations --didok datei.csv` |

`fetch` sucht die jeweils neueste Ressource über die CKAN-API von opendata.swiss;
mit `--url` geht auch ein direkter Link. `stations` nimmt alle vorhandenen
Quellen zusammen: atlas zuerst, topo-daten ergänzt Abzweigstellen und
Betriebspunkte ohne Publikumsverkehr (topo-daten allein reicht nicht: es deckt
nur SBB-Linien ab, z.B. fehlt Gampelen an der BLS-Strecke). Stationen ohne Eintrag in der
DIDOK-Datei (v.a. Ausland) werden aus HRDF `BAHNHOF`/`BFKOORD_WGS` ergänzt.

## Was automatisch passiert (Cookbook-Regeln)

- **Metadaten** (Kategorien, Takte, Zeitkategorien, Farben) 1:1 aus
  `netzgrafik_default.json` des NGE-Repos – nie selbst erfunden. Mit
  `build --metadata eigener_export.json` andere Quelle nehmen.
- **PortAlignment** Top=0/Bottom=1/Left=2/Right=3 aus der Geometrie,
  `positionIndex` nach Lage des Nachbarknotens sortiert.
- **Transitions** an jedem Zwischenhalt; Durchfahrten (HRDF: negative Zeit)
  als `isNonStopTransit`.
- **Echte Rückfahrzeiten** aus der Gegenrichtung (asymmetrisch möglich),
  `backwardTravelTime` separat, `sourceSymmetry/targetSymmetry` aus den Zeiten
  abgeleitet. Ohne Gegenrichtung → `one_way`.
- `consecutiveTime` = absolute Minuten → Fahrzeiten > 60' korrekt.
- **Taktschätzung** am Referenztag (Standard: Dienstag in der Mitte der
  Fahrplanperiode, `--day` ändert): ≥ 12 Stunden zwischen 6 und 21 Uhr → 60',
  nur gerade/ungerade Stunden → 120 / 120+, gehäuft in HVZ → HVZ, sonst
  „zeitweise". Gleiche Fahrzeit um 30/20/15' versetzt → 30'/20'/15'-Takt.
- `numberOfStops` = Halte zwischen zwei Knoten, die nicht in der Region sind.
- **Taktfahrten** (`*Z` mit Anzahl/Taktzeit) werden expandiert.
- **Validierung** vor dem Schreiben: verwaiste Ports/Transitions, falsche
  Port-Referenzen, doppelte IDs/Kürzel, Metadaten-Referenzen, Zeitbereiche.

## Spec-Format (`spec.json`)

```json
{"name": "Neuenburg",
 "positions": {"NE": [0, 0]},
 "trainruns": [
  {"name": "66 BN-CF", "category": "IR", "frequency": "60", "timeCategory": "7/24",
   "direction": "round_trip",
   "stops": [{"at": "BN", "dep": 793}, {"at": "KZ", "arr": 810, "dep": 811},
             {"at": "NE", "arr": 828, "dep": 829, "skipped": 1}, {"at": "CF", "arr": 857}],
   "back":  [{"at": "CF", "dep": 843}, {"at": "NE", "arr": 871, "dep": 872},
             {"at": "KZ", "arr": 889, "dep": 890}, {"at": "BN", "arr": 907}]},
  {"name": "Variante", "skip": true, "stops": []}
 ]}
```

Zeiten in Minuten ab Mitternacht (Werte > 59 erlaubt, nur die Differenzen und
`mod 60` zählen). `back` ist optional (sonst Spiegelung an Minute 0), `pass: true`
markiert eine Durchfahrt, `skip: true` lässt eine Linie weg.
Kategorien: `EC IC IR RE S GEX G`; Takte: `15 20 30 60 120 120+`;
Zeitkategorien: `7/24 HVZ zeitweise`. `examples/spec_example.json` läuft ohne Downloads.

## Grenzen (ehrlich)

- `suggest` liefert einen **Entwurf**. Linienvarianten, Abschnitte am
  Regionsrand und Sonderzüge brauchen weiterhin den Quercheck gegen die
  SMA-Netzgrafik.
- Linien werden an der Region abgeschnitten; Knoten ohne Halt (Abzweigungen)
  kommen nur vor, wenn sie in HRDF als Halt/Durchfahrt stehen.
- Die Spaltennamen der atlas-CSV werden über Aliase erkannt (`didok.py`); ändert
  das BAV/SBB das Format, bricht `stations` mit der Liste der vorhandenen Spalten
  ab → Alias ergänzen.
- Verkehrstage: Im echten HRDF 2026 ist das Bitfeld gegenüber `ECKDATEN` um
  **2 Tage verschoben** (Bit 2 = erster Fahrplantag). Der Workflow ermittelt das
  jedes Mal neu am Sonntagsminimum und schreibt es nach `stand.json`
  (`verkehrstage.bit_offset`); der Code nimmt 2 als Standard, auch beim
  direkten `extract` aus dem ZIP.
- Flügel-/Durchbindungszüge (z.B. S5/S52 Bern–Kerzers–Neuchâtel/Murten) stehen in
  HRDF als getrennte Fahrten je Abschnitt und erscheinen darum als Teilstücke.
- `suggest` erzeugt pro Linie auch HVZ- und «zeitweise»-Lagen. Mit
  `--grundtakt` (bei `suggest` und `run`) bleiben nur Mittagslagen (mind. 4 der
  Stunden 9–16 Uhr) – auch wenn eine Linie morgens andere Minuten fährt (z.B.
  R 42 Moutier ab :45 vormittags, :19 ab Mittag).
- `--split-gaps` trennt Fahrten, wo sie die Region verlassen und wieder
  hereinkommen (sonst entstünde z.B. ein Abschnitt Kerzers–Neuchâtel ohne Ins).
- Port-Reihenfolge bei parallelen Linien: NGE ordnet beim Laden selbst neu
  (Greedy-Heuristik), Kreuzungen sind kein Datenfehler.

## Tests

```bash
python -m unittest discover -s tests -v
```

Die Tests erzeugen ein kleines, formatgetreues HRDF-ZIP und eine atlas-CSV
(`tests/make_fixtures.py`) und prüfen den ganzen Weg bis zur validen NGE-Datei,
inkl. Taktfahrten, Bitfeldern, LINIE-Verweisen, Durchfahrten und asymmetrischer
Rückfahrt.

### Gegenprobe im echten Netzgrafik-Editor

```bash
tools/check_in_nge.sh netzgrafik.json      # klont NGE, laedt die Datei mit DataService.loadNetzgrafikDto
```

Prueft, dass NGE die Datei ohne Fehler laedt, alle Ports/Transitions aufloest
und die Minuten nach dem Laden unveraendert bleiben (Node 20+, Chrome noetig).

## Lizenzen

Code: MIT. `nge_fahrplan/metadata_default.json` stammt aus netzgrafik-editor-frontend
(Apache-2.0, © SBB / OpenRail Association). Daten: opendata.swiss, Nutzungsbedingung
„Quellenangabe" (opentransportdata.swiss).

## Grafische Fahrpläne (Güterzüge mit Minutenlage)

Workflow `Grafische Fahrplaene` holt die grafischen Fahrpläne eines Fahrplanjahres und liest die Züge aus
(`tools/grafapla_parse.py`: blau Güterzüge 4xxxx–6xxxx, rot Reisezüge, grün Lok/Leer) → Release `grafapla-<Jahr>`,
Datei `grafapla_<Jahr>_zuege.json.gz`. Quelle: grafische Fahrpläne, veröffentlicht von der Systemaufgabe
Kundeninformation (SKI) auf [oev-info.ch](https://www.oev-info.ch/de/fahrplan-aktuell/grafische-fahrplaene), erstellt
von SBB Infrastruktur (Fahrplan & Netzdesign) bzw. den jeweiligen Bahnen. **Lizenz bzw. Nutzungsbedingungen ungeklärt**:
die Original-PDFs werden darum nicht im Release weitergegeben (nur kurz als Lauf-Artefakt), die ausgelesenen Daten
sind ohne Gewähr. Zeichenerklärung (Verkehrsperioden): `tools/grafapla_vp.py`.

Eigene Leser für andere Layouts: `tools/grafapla_rhb.py` (RhB), `tools/grafapla_quer.py` (Zeit waagrecht, ein Blatt:
MGB Sommer/Winter → Feld `MGB`, MOB, BOB, CJ). Blätter, die im Jahr fehlen oder nicht lesbar sind (MGB/MOB/BOB nur bis
2025, CJ 2026 ohne Textebene), holt `grafapla.py` aus dem Vorjahr (ZIP-Ordner `vorjahr/`); das Feld trägt dann
`"stand": "Fahrplan 2025"` und zählt in `tools/qa.py` nicht zur Gesamtquote. DB Basel Bad (`GDB1–3`) wird übersprungen:
die Zugnummern sind dort Kurven, keine Schrift.

## Güterzüge als Netzgrafik (`gueter`)

Macht aus den Güterzügen der Publikation (grafische Fahrpläne, aufbereitet in
[fahrplan-verstehen](https://github.com/VXstone/fahrplan-verstehen), Release `daten`) je eine NGE-Datei für
**Mo, Di–Fr, Sa, So**. Der Workflow «Daten und Seite» dort ruft es bei jedem Lauf auf und legt das Ergebnis ins
Release `daten` (`gueter_nge.zip`, dazu die vier Tagesdateien und der Abgleich mit der Handskizze).

```bash
python -m nge_fahrplan gueter --pub publikation.json.gz --gz gueterzuege.json \
       --out nge_gueter   # optional: --skizze <eigene Skizze>.json
```

- **Knoten:** Betriebspunkte im Umkreis von 3 km (`--radius`) werden ein Knoten; Rangierbahnhöfe nach Namen
  (Basel RB, RBL, Lausanne-Triage, Chiasso Smistamento, Biel). Feste Knoten sind die Hauptknoten der Güterzug-Liste
  und der Handskizze, die Bergstrecken neben den Basistunneln (Goppenstein, Kandersteg, Göschenen, Airolo,
  Rivera-Bironico), dazu Verzweigungen (≥ 3 Richtungen mit Güterverkehr) und häufige Start-/Zielpunkte. An
  Basistunnel-Portalen (Visp, Brig, Frutigen, Erstfeld, Biasca …) gehört ein Punkt im Umkreis nur dazu, wenn ein Lauf
  ihn innerhalb des Umkreises mit dem Knoten verbindet (Lalden liegt 2 km von Visp, aber auf der Bergstrecke).
  Die Zeit eines Knotens ist die am Punkt, der ihm am nächsten liegt; Halte dazwischen zählen als `numberOfStops`.
- **Systemtrassen:** Güterzüge fahren kaum mit derselben Minute über den ganzen Lauf, wohl aber abschnittsweise.
  Je Abschnitt bilden Fahrten mit Abfahrt ±2′ und Fahrzeit ±3′ eine Lage (über alle Stunden); Lagen werden zu
  Trassen verkettet, wo die meisten Züge weiterfahren. Takt aus den Stunden: ≥ 16 → 60′, ≥ 8 nur gerade/ungerade
  → 120/120+, sonst Zeitkategorie «einzeln». Jede Richtung eine eigene Linie (one_way). Name = erste Zugnummer
  (+ Anzahl weiterer); Relation, Stunden und alle Nummern in `*_linien.json`.
- **Zeitweise (*)** wie die Seite: Di–Fr regelmässig nur, wenn an allen vier Tagen ohne «*». Zeitweise Fahrten
  bilden eigene Trassen (Zeitkategorie «zeitweise» bzw. «zeitweise einzeln», Label «Status»).
- **Farbe = Achse** (eigene Kategorien G-Gott, G-Lötb, G-Simp, G-LuCh, G-CH, G-RhB, G-MGB mit den Farben der
  Ansicht «Güterverkehr»). Filter-Vorlagen in der Datei: «regelmässig (ohne *)», «nur <Achse>».
- **Zwei Dateien je Tag:** `gueter_<J>_<Tag>.json` nur Systemtrassen (Lage in ≥ 2 Stunden), `…_alle.json` mit
  allen Lagen (auf den Hauptachsen sehr dicht: jeder Zug eine eigene Lage).
- **Ausdünnen:** reine Durchgangsknoten an den Achsen fallen weg (kein Rangierbahnhof, kein fester Knoten, ≥ 90 %
  der Fahrten über genau zwei Nachbarn, ≤ 10 % beginnen/enden dort; Halte zählen als `numberOfStops`). 2026:
  239 → 169 Knoten, Di–Fr 3633 → 2456 Abschnitte. Kurzstücke nur zwischen weggelassenen Knoten (~6 % der Läufe,
  meist Bruchstücke) fallen weg und stehen als `kurzstuecke_weg` in `stand.json`. Ausschalten: `--alle-knoten`.
- **Layout** nach Schema (`examples/gueter_schema.json`, Standard): Hauptknoten auf einem Raster, Achsen waagrecht
  bzw. senkrecht (Basel–Olten–Zürich, Jurasüdfuss, Gotthard, Lötschberg, Rhone, Genf). Durchgangsknoten zwischen
  zwei Rasterknoten als **Perlschnur** (gleich verteilt, bei Versatz mit einer Ecke), übrige Knoten geografisch ans
  Raster angelehnt. Das Raster gibt nur die Reihenfolge; die Abstände richten sich nach der Knotengrösse (Ports je
  Seite, grösste Datei), damit sich in NGE nichts überdeckt. Ergebnis zusätzlich als `gueter_<J>_positionen.json`.
  Eigene Verschiebungen aus NGE mit `positions` sichern und mit `--positions` darüberlegen; geografisch wie bisher
  mit `--schema keins` (`--upk`, Standard 100).
- **Abgleich mit einer Skizze** (`--skizze`, Spec mit Minuten): je Abschnitt der Skizze, auf Betriebspunkte genau, die
  Fahrten der Publikation (Di–Fr), wie viele die Minute ±3′ und die Fahrzeit treffen («belegt» ab einer Fahrt, denn
  Systemtrassen sind nicht zwingend stündlich), Fahrten gleicher Fahrzeit mit ihren Halten unterwegs (Überholungen)
  und die häufigsten Lagen → `gueter_<J>_abgleich_skizze.md/.json`. In der Spec ergänzt `punkte` (Kürzel →
  Betriebspunkt oder Liste von Betriebspunkten) die eingebauten Kürzel; Linien mit `"reserve": true` werden nicht abgeglichen.
  Die Handskizze Güter West ist privat und liegt **nicht** im Repo; der Abgleich läuft nur lokal.
