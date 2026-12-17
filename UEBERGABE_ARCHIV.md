# Übergabe – Archiv der Nachträge

Aus UEBERGABE.md Abschnitt 5 verschoben (älteste zuerst).

- 21.11. Violett als G (PR #5), RhB- und 636xx-Güterzüge in der Tabelle, Vereina als Autoverlad, «mod» aufgenommen;
  Tabelle 2104 Fahrten (Mo 1156, Di–Fr 1405–1442, Sa 645, So 386). Label-Korrektur Bergstrecken als PR #6 offen.
- 22.11. PR #6 drin, grafapla 2026/2025 neu, Tabelle 2156 Fahrten (Mo 1178, Di–Fr 1445–1474, Sa 667, So 402);
  Kandersteg–Brig 18, SOB 791 25 Güterzug-Fahrten, Lötschberg-Achse 58.
- 22.11. B: `gz_list.py` aus dem Chat nachgebaut (fahrplan-verstehen PR #9), Ausgabe = Tabelle (2156 Zeilen, Tage,
  Klassen, Achsen gleich). Regel ergänzt: RhB-G 5xxx über Pischahorn nicht als Vereina-Autoverlad.
- 22.11. D (PR «grafapla-felder-d»): Ursachen am PDF – gestapelte Nummern gleicher Trasse (nur 1 Zug erkannt), Nummer
  in Verlängerung von Ausfahrstummeln (Lausanne-Triage), zufällige Wahl an Verzweigungen, Sprung über Rangierbahnhof
  (Dänken). Leser nutzt jetzt Strich-Vielfachheit + Zeichenreihenfolge (Abschnitt 3). Alle 161 Felder: Gegenprobe
  98,3 → 98,6 %, G-Stücke mit Nummer 15 624 → 16 699, ohne 5 075 → 4 424, R ohne 38 673 → 31 218. G ohne: 115 61→35 %,
  152 48→38 %, 451 33→21 %, 412 +124 Züge. Rest in 113–117 = Kurzstücke im Bahnhof, 531 = Striche ausserhalb des
  Zeitfensters (stehen auf Nachbarseite). Lausanne-Triage 114–117 R bleibt ~95 % («abweichend»). `tools/qa.py` neu.
  Nach Merge: grafapla 2026+2025 und `daten.yml` gelaufen, Tabelle neu: 2179 Fahrten (Mo 1187, Di–Fr 1453–1482,
  Sa 671, So 407), Gotthard 247, Lötschberg 61; Muster-Liste A14:C38 von Hand neu (feste Werte!), Legende 98,6 %.
- 22.11. Leere Abschnitte 2026 (Blätter ab 01.06. während Totalsperren): Payerne–Murten (252), Iselle–Domodossola
  (222/223). 2025 war Payerne–Murten gezeichnet → Idee: Rückgriff auf 2025 für gesperrte Abschnitte (wie MOB in C).
- 23.11. E: **GZVJ gibt es nur 2020–2023** (BAV-Archivliste alter fahrplanfelder.ch-Links seit 2009), 2024–2027 404.
  Massgebend ist die Listenseite oev-info.ch mit Filtern Jahr (IDs 2026=2184746, 2025=1753514) und EVU. **MGB** =
  `GMGBS`/`GMGBW` 2019–2025, **2026 nicht publiziert**; fehlte bisher (Suffix S/W nicht geprobt), ebenso `GDB1–3`
  2025. **zb**: nicht unter den EVU-Filtern, keine Datei 2018–2026 → keine grafischen Fahrpläne (GZVJ nur S. 1 gelesen).
  2026 Liste = unsere 161 Dateien (vollständig). `grafapla.py` nutzt jetzt die Jahresliste; Leser überspringt GMGB*/GDB*.
  Güterzug-Tabelle unverändert (keine neuen Züge). Nach Merge: `grafapla.yml` für 2025 starten (nur Dateiliste neu).
- 23.11. F (fahrplan-verstehen PR #10): Überlappung wird in `build_pub` aufgelöst, nicht im Leser. Je Punkt: gleiche
  Zeit → eins; Stückende-Ankunft + Stückanfang-Abfahrt → ein Halt; Widerspruch → Mehrheit der Felder, dann Stück weiter
  innen (40002: 531 statt 540 bei RYUE–FL). Läufe mit Doppelpunkt R/G/L 800/129/41 → 141/54/25, Rest nur innerhalb eines
  Felds. Publikation vs. HRDF An-oder-Ab 98,99 → 99,05 %, An-und-Ab 77,5 → 78,4 %. Güterzug-Liste 2179 Zeilen, nur «via»
  bei 13 Zügen sauberer. Leser unverändert → grafapla nicht neu; nach Merge `daten.yml` starten, Tabelle (nur «via») in C mit neu.
- 24.11. C: `grafapla_quer.py` (Zeit waagrecht, Bänder, Stunden aus Zahlen oder Stundenlinien, gedrehte Seite MOB).
  MGB/MOB/BOB nur 2025, CJ 2026 ohne Textebene → `grafapla.py` holt das Vorjahr ins ZIP `vorjahr/`, Feld `stand`
  «Fahrplan 2025», `qa.py` zählt es nicht zur Gesamtquote. Gegen HRDF 2026 (nur Anhalt): CJ 98 %, MGB 82 % (Oberalp
  ±3′, Fahrplan geändert?), BOB 76 %, MOB 54 % (≈ +1,3′ systematisch, ungeklärt) – build_pub verwirft unpassende R.
  Güterzüge neu: MGB 9 (Visp–Zermatt 42xx, Oberalp 6831); MOB/BOB/CJ ohne Güterzüge. MGB «A 24xx» = Autoverlad
  Furka → L mit `art`. **DB Basel Bad GDB1–3 und CJ 2026: Zugnummern als Kurven, keine Schrift** → nur mit
  Texterkennung (eigener Schritt, falls gewünscht). Ast `grafapla-c-pdf` (einmalig PDFs 2025 geholt) kann weg.
- 24.11. G gemerged (fahrplan-verstehen PR #12: `build_gleise.py`, `gleise.json`, `gueterabschnitte.csv`, Quelle
  topo-daten, ODbL). PR #11 (`gz_list` Achse «MGB») gemerged, `daten.yml` gelaufen. Güterzug-Tabelle: 9 MGB-Zeilen
  von Hand an der Sortierstelle eingefügt (Zeilen 64–71, 151), statt neu importiert → 2188 Fahrten (Mo 1196, Di–Fr
  1463–1492, Sa 680, So 412) = Release. Muster-Liste nachgezogen (Mo–Fr 675, täglich 170, Mo–Sa 69), Legende «Nicht
  enthalten» angepasst. Achse «MGB» hat keine Zeile in der Alpenachsen-Tabelle der Übersicht.

## Aus UEBERGABE.md verschoben 17.12.2026
- 08.12. HRDF in `daten` ist seit 05.12. **Fahrplan 2027**; grafapla-2027 gibt es nicht (oev-info.ch hat 2027 noch nicht,
  kein Jahresfilter, alle ~1700 Namen 404) → Publikation fehlte auf der Seite (404). fahrplan-verstehen PR #15: Rückfall
  aufs neueste vorhandene Jahr, `meta.jahr`. PR #16 (I): Jahreswahl «Fahrplan 2026/2025», `publikation_<J>.json.gz`,
  `publikation_jahre.json`; anderes Jahr als HRDF → `build_pub --nur-ort` (Laufweg, keine Zeiten). Release
  `grafapla-2027` existiert leer (nur Dateiliste) – stört nicht. 2027 erneut prüfen, sobald oev-info.ch es führt (17.12.: VRS hat 2027, siehe P).
- 08.12. Fahrplanjahr nach dem Wechsel (`nge_fahrplan/jahr.py`, Sonntag nach 2. Sa im Dez.) statt «im Dezember das
  nächste» (PR «Fahrplanjahr nach dem Fahrplanwechsel»). fahrplan-verstehen PR #17: Seite führt mehrere Fahrplanjahre
  (`fahrplan_<J>.json.gz`, `fahrplan_jahre.json`), Datum wählt das Jahr, Vorjahr bleibt aus dem Release, Publikation per
  UIC (`st_ref`) jedem Jahr zugeordnet. Rückblick also ab Fahrplan 2026 (2025 nicht mehr geholt).
- 09.12. H: Vermengung entstand schon im **Leser** (`parse_pdf`, Zusammenführen je Nummer: 6147 endet in beiden Lagen in
  Brig). Neu dort `_ende_passt`/`_widerspruch`, in `build_pub` Varianten-Läufe (PR «leser-varianten-h» + fahrplan-verstehen
  PR «build-pub-varianten-h»). Lokal 2026, SBB-Layout neu gelesen: Einträge R/G/L 87 030/16 706/10 349 → 87 986/17 172/10 547,
  ohne Nummer R/G 33 665/4 430 → 32 772/3 854, mehrere VP + doppelte Station R/G/L 464/103/94 → 189/40/47. Gegenprobe
  98,62 → 98,73 %. Publikation (gegen HRDF 2026): Läufe R/G/L 12 869/2 493/2 387 → 12 689/2 481/2 430, Doppelpunkt
  150/54/88 → 127/65/87 (G: vermengte Stücke jetzt in beiden Varianten), An-oder-Ab 98,69 → 98,78 %. `join_clusters`
  wählt die kleinste Lücke statt der ersten → Bruchstücke (Basel RB Nordkopf–Hagnau) hängen am Zug. Güterzug-Liste
  2188 → 2125 Zeilen (~100 Bruchstücke weg, ~40 echte Varianten neu, z. B. 62449 Mo 11 / Di–Fr 25).
  Nach Merge: grafapla `year=2026`, `year=2025` → `daten.yml` → Güterzug-Tabelle neu importieren (Zeilenzahl ändert sich).
- 10.12. Tabelle nach H neu: 2124 Fahrten (Mo 1167, Di–Fr 1417–1447, Sa 665, So 403) = Release; Muster-Liste neu (Mo–Fr 666,
  täglich 171, Di–Sa 156), Legende 98,7 %. Neue Achse «Gotthard / Luino / Chiasso» (1 Zug) hat wie «MGB» keine Zeile in der
  Übersicht. J (fahrplan-verstehen PR #19): «Publikation für» wie Datum / Mo…So / Werktag typisch (= verkehrt Di, Mi *und*
  Do); zeitweise = an diesem Tag nur über VP mit «*» → normal / abgesetzt (Standard, blass, Kursbuch «*») / aus. Im Vergleich
  gilt das Datum. Basel–Olten Fr: 594 Fahrten, davon 339 zeitweise (Anteil R/G nicht ausgezählt).
  Tabelle Spalte B schon auf `&wtag=MATCH("x",I:O,0)` umgestellt (wirkt nach dem Merge). Nach Merge: nichts weiter starten
  (Push auf main baut die Seite).
- 10.12. L (fahrplan-verstehen PR #20): CSV zählt alle VP zusammen → Seite rechnet dieselben Abschnitte aus der Publikation
  (Gegenprobe alle G/alle VP: 2098/2098 gleich wie `gueterabschnitte.csv`). Je Tag zählen **Zugnummern**, nicht Teilstücke:
  H-Varianten tragen gemeinsame Stücke doppelt (41014 Bellinzona). Alle Achsen Mo 1103, Di 1391, Sa 597, So 344 Nummern
  (Tabelle Zeilen 1167/1447/665/403). Achse je Nummer aus `gueterzuege.json` (Pages), Gruppen Gotthard > Lötschberg >
  Simplon > Luino/Chiasso > Vereina > MGB > RhB > ohne Alpenachse. Bildfahrplan: Abschnitt auf dem Laufweg verlängert
  (≥ ½ der Züge gleich weiter, ≤ 30 km je Seite) als feste Strecke. **Fund:** RhB «Klus» → Klus SO (Klus–Seewis-Pardisla 151 km
  Luftlinie, 5207/5305/5307) → Schritt M. Lange Luftlinien sind sonst echt (60001/60005 Lausanne-Triage–RBL ohne Zwischenpunkte,
  Basistunnel). Nach Merge: nichts starten (Push auf main baut die Seite).
