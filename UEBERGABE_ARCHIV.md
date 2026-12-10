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
