# Übergabe NGE-fahrplan + fahrplan-verstehen – Stand 17.12.2026 (nach Q: Bergstrecken im Güter-NGE, Korrektur Rampe 18.12.)

Kurz halten. Gelesen wird Abschnitt 0, 1 und der eigene Schritt in Abschnitt 4. Nachträge am Ende eines Schritts
**höchstens 10 Zeilen** in Abschnitt 5; wird er länger als ~60 Zeilen, die ältesten in `UEBERGABE_ARCHIV.md` verschieben.
Gilt für beide Repos: **VXstone/NGE-fahrplan** (dieses) und **VXstone/fahrplan-verstehen** (dort nur Verweis hierher).

## 0. Arbeitsweise
- **Abmachung (10.12.): Daniel merged nur noch, alles andere stösst Claude an oder läuft von selbst.** Keine «Run
  workflow»-Anweisungen mehr an Daniel. Daniel legt nur neue Releases an, wenn eins fehlt. Aus der Sitzung: Branch pushen, PR per `gh api …/pulls` (REST);
  `gh pr create`, `gh release download/upload` gehen über GraphQL und sind gesperrt → `gh api` bzw. `curl` mit Token.
- **Netz aus der Sitzung gesperrt:** tp-info.ch, oev-info.ch, data.sbb.ch, opentransportdata.swiss. Alles Holen läuft
  über **GitHub Actions**; Ergebnisse liegen in Releases. GitHub selbst ist erreichbar.
- **Workflows anstossen** (Claude, wenn nötig): `gh api repos/VXstone/<repo>/actions/workflows/<datei>/dispatches -X POST
  -f ref=main -f 'inputs[year]=2025'`. Leeres `year` = 2026, 2025, 2024 nacheinander. grafapla läuft nie parallel
  (`concurrency`, `max-parallel: 1`; 10.12. fünf parallele Läufe → PDF-Server langsam, alle am Zeitlimit abgebrochen). Läufe ansehen:
  `gh api repos/VXstone/<repo>/actions/runs`; Secrets sind über den Proxy nicht lesbar. Vorher prüfen, ob schon ein Lauf
  fürs selbe Jahr läuft (zwei schreiben ins selbe Release). Ein Dispatch-Lauf kann kein *neues* Release anlegen.
- **Von selbst:** `grafapla.yml` läuft bei Merge nach main, wenn sich `tools/grafapla*.py` oder der Workflow ändert
  (2026, 2025, 2024). fahrplan-verstehen: «Daten und Seite» bei jedem Merge nach main und Mi/Sa;
  `nachziehen.yml` stündlich: neuere `grafapla_*_zuege` als die Publikation und kein grafapla-Lauf aktiv → «Daten und Seite».
  **GitHub verzögert Zeitpläne hier um Stunden** (daten.yml früh geplant, läuft 13–18 Uhr; nachziehen lief bis 11.12.
  morgens nie von selbst) → nach jedem grafapla-Lauf prüft Claude selbst und startet «Daten und Seite» bei Bedarf.
- **Zuerst ansehen, dann behaupten.** Was nur angenommen ist, so benennen. Vor «fehlt» in den Feldlisten nachschauen
  (BLS/SOB stecken in SBB-Feldern, siehe 3).
- Jede Änderung am Leser mit der **Gegenprobe Reisezüge vs. HRDF** prüfen (`tools/qa.py`, Abschnitt 2): Trefferquote
  darf nicht sinken (Stand 2026: 98,7 %; 2027: 98,6 % auf ±1,5′ gegen HRDF 2027).
- Topologie/Gleiszahlen gehören nach **VXstone/topo-daten** (eigene Übergabe dort), hier nichts Paralleles bauen.
- **Am Ende jedes Schritts** in der Antwort an Daniel: die PR-Links zum Mergen (in der Reihenfolge) und was danach von
  selbst läuft, dazu den **Prompt für den nächsten Schritt** zum Kopieren.

### Links zum Ausführen
| Was | Link |
|---|---|
| PRs mergen | https://github.com/VXstone/NGE-fahrplan/pulls · https://github.com/VXstone/fahrplan-verstehen/pulls |
| grafapla (Run workflow, `year` 2026 bzw. 2025) | https://github.com/VXstone/NGE-fahrplan/actions/workflows/grafapla.yml |
| Fahrplandaten (HRDF, Zugzahlen) | https://github.com/VXstone/NGE-fahrplan/actions/workflows/fahrplandaten.yml |
| Erkundung Verzeichnis/PDFs | https://github.com/VXstone/NGE-fahrplan/actions/workflows/grafapla-verzeichnis.yml |
| daten (fahrplan-verstehen: Seite, Tabelle) | https://github.com/VXstone/fahrplan-verstehen/actions/workflows/daten.yml |
| Releases | https://github.com/VXstone/NGE-fahrplan/releases · https://github.com/VXstone/fahrplan-verstehen/releases/tag/daten |
| Güterzug-Tabelle | https://claude.ai/artifact/HDh3QJrCLZqzQP5QNYoGXu |

## 1. Was wo ist

### NGE-fahrplan
| Teil | Zweck |
|---|---|
| `nge_fahrplan/` | HRDF + atlas/DIDOK + topo-daten-Betriebspunkte → NGE-JSON (Netzgrafik-Editor). Details README |
| `nge_fahrplan/gueter.py`, `gueter` | Güterzüge der Publikation → NGE je Mo/Di–Fr/Sa/So (Systemtrassen), Abgleich mit einer Skizze (`--skizze`, nur lokal; Handskizze Güter West ist privat, seit 17.12. nicht mehr im Repo) |
| `tools/fahrplandaten.py`, `fahrplandaten.yml` | samstags: HRDF, Stationen, **Zugzahlen** (data.sbb.ch `zugzahlen`, `zugzahlen_pro_monat`) → Release, `stand.json` |
| `tools/grafapla.py` | grafische Fahrpläne holen: bis 2026 `oev-info.ch`/`tp-info.ch …/grafapla/{Jahr}/G{feld}.pdf`, Listenseite mit Jahresfilter `?year=<id>&items_per_page=1000` (massgebend), `?page=N` + Proben G100–999 und Bahnkürzel × Suffix; **ab 2027 VRS** `rollmaterial.ch/grafik/<J>_G<feld>.pdf` (Liste + Feldnummern Vorjahr), nur einmal geholt, ZIP im Release |
| `tools/grafapla_rueckgriff.py` | ab 2027: Felder ohne VRS-Blatt (RhB, MGB/MOB/BOB/CJ) aus `grafapla_<J-1>_zuege` übernehmen, Feld `stand` |
| `tools/grafapla_verzeichnis.py`, `grafapla-verzeichnis.yml` | Erkundung (Dispatch): Listenseiten, Filter (Jahr, EVU), einzelne PDFs (Seiten, Farben, Text) → `erkundung_verzeichnis.json` im Release grafapla-2026 |
| `tools/grafapla_parse.py` | SBB-Layout lesen (Zeit senkrecht, Stationen waagrecht); auch SZU, BLS-/SOB-Felder |
| `tools/grafapla_rhb.py` | RhB-Layout (Zeit waagrecht) |
| `tools/grafapla_quer.py` | Zeit waagrecht, ein Blatt: MGB (S+W → Feld MGB), MOB, BOB, CJ; Vorjahr aus ZIP `vorjahr/` → Feld `stand` |
| `tools/grafapla_vp.py` | Verkehrsperioden entschlüsseln |
| `grafapla.yml` | Matrix 2027/2026/2025/2024 → Release `grafapla-<Jahr>`: `grafapla_<J>.json` (Dateiliste), `grafapla_<J>_zuege.json.gz`; 2027 zusätzlich `grafapla_<J>.zip` (öffentlich, beim ersten Holen) |

### fahrplan-verstehen (GitHub Pages: https://vxstone.github.io/fahrplan-verstehen/)
| Teil | Zweck |
|---|---|
| `tools/build_data.py` | HRDF-Bahnfahrten des Jahres → `web/data/fahrplan.json.gz` (Format im README) |
| `tools/build_pub.py` | grafapla-Züge → `web/data/publikation.json.gz` `{meta, st_add, tr:[[zug,kat,felder,vp,flat]]}` |
| `daten.yml` | Mi+Sa 04:41 UTC, Dispatch, Push main: beide Dateien bauen → Release `daten` + Pages; ruft `nge_fahrplan gueter` → `gueter_nge.zip` + Tagesdateien im Release `daten` |
| `web/app.js` | Seite: Strecke A–B (via) + Datum → Bildfahrplan, Knotenlupe, Kursbuch, Kreuzungen, Anschlüsse |

Seite, Funktionen:
- **Quelle** Tag / Publikation / Vergleich (`setQuelle`): Publikation = Wochentag des Datums aus den grafischen
  Fahrplänen (mit G und L); Vergleich legt HRDF darüber (wie publiziert / abweichend > 3′ / nur publiziert / nur heute).
- **Zuglauf** `?zug=<nr>&zugquelle=…` (`showZug`): ganzer Lauf eines Zugs auf der Karte; Absprung aus Panel und
  aus der Güterzug-Tabelle (Spalte «Zuglauf»).
- **Güterverkehr-Netz** (`openGV`/`drawGV`, URL `gv=1&gvab=&gvachse=&gvw=1`): Karte aller Güterzüge, Breite = Zugnummern
  am Tag aus «Publikation für» oder Ø Mo–So, Farbe = Achse; Abschnitt → Züge + Bildfahrplan auf **fester Strecke**
  (`state.fix`, URL `pfad=<uic>,…`), auch über reine Güterstrecken, die `buildCorridor` (nur HRDF) nicht findet.
- **Umweg-Prüfung** (`segKm`): Stück zwischen zwei Streckenstationen wird geteilt, wenn ein Zwischenpunkt > 3 km
  vom Korridor liegt (RE1 via Goppenstein, PR #7).
- **Geschätzt:** km als Luftlinie, Ein-/Zweigleisigkeit aus Begegnungen, Durchfahrtszeiten linear, Wenden ↺ vermutet.

### Güterzug-Tabelle (Claude Sheet)
«Güterzüge Schweiz – publizierter Fahrplan 2027 (Mo–So)» (seit 17.12. Stand 2027, 1922 Zeilen), https://claude.ai/artifact/HDh3QJrCLZqzQP5QNYoGXu
Blätter Übersicht (COUNTIFS je Klasse/Achse × Wochentag), Güterzüge (Spalten A Zug, B Zuglauf-Link, C Verkehrstage,
D Klasse, E Achse, F–H Von/Ab/Nach, I–O Mo–So, P–X Rest), Legende. Erzeugt mit `fahrplan-verstehen/tools/gz_list.py`;
`daten.yml` legt `gueterzuege.json/.csv/.xlsx` ins Release `daten` (xlsx = Blatt «Güterzüge»).
Neue Zeilen: `gueterzuege.xlsx` aus dem Release → als Asset hochladen → `importFile` als Blatt «neu» → `insertRows` vor der letzten Zeile
(damit die COUNTIFS-Bereiche mitwachsen) → `copyCells` in Stücken à 200 Zeilen → «neu» löschen.
Weniger Zeilen als vorher: überschreiben, dann überzählige Zeilen am Ende löschen (Bereiche schrumpfen mit). Muster-Liste
A14:C38 (feste Werte) aus `gueterzuege.json` neu zählen. Spalte B: Formel in B2, dann `copyCells` verdoppelnd.

## 2. Datenkette und Prüfung
HRDF (opentransportdata) ─┬→ fahrplan.json.gz ─────────────┐
grafische Fahrpläne (SKI) ─→ grafapla_<J>_zuege.json.gz ─→ build_pub (Plausibilität gegen HRDF) → publikation.json.gz → Seite, Tabelle
Zugzahlen (data.sbb.ch) → Mengenabgleich (NNP-Vergleich, `abgleich_nnp_zugzahlen_2026`)

- `build_pub`: Reisezug-Nummern nur, wenn Stationen ≥ 80 % innerhalb 1,5 km vom HRDF-Laufweg und Zeiten ≥ 60 % ±3′;
  Stücke je Nummer nach Zusammenhang gruppiert, Lücken ≤ 60′ verbunden, VP mit «|» vereinigt.
- **Gegenprobe:** `python tools/qa.py grafapla_2026_zuege.json.gz fahrplan.json.gz [--felder …]` (fahrplan.json.gz aus
  Release `daten` von fahrplan-verstehen). Reisezüge gegen HRDF gleicher Nummer, je Betriebspunkt Ankunft *oder*
  Abfahrt ±1,5′; je Feld Anteil ohne Nummer und `ok` (≥ 95 %)/`abweichend`. Güterzüge sind nicht prüfbar.
- Lokaler Volllauf aller 161 PDFs: ~15 min mit `xargs -P 8` je Feld, im Hintergrund oder im Workflow.

## 3. Fallstricke
- **Farben** (Linien leicht anders als Text, Toleranz 0.01): Blau 3b65a3 = G 4xxxx–6xxxx; Rot af3734 = Reisezug;
  Grün 2b7b73 = Lok/Leer; **Violett 7a4db2 = 636xx, als G geführt** (Thun–LBT–Brig, Fribourg–Bern; vermutlich Transit,
  evtl. Lichtraum). Grau 8b8b8b = Betriebspunkte ohne Halt. RhB: Blau (0,0,1) = G 5xxx, Schwarz = R, Grau = L.
- **Beschriftung** «Nummer VP», gedreht; Zuordnung über Winkel und Abstand zur Grundlinie. Auf kurzen steilen Segmenten
  (352 Bergstrecke, 791 SOB) steht die Nummer in der Verlängerung → zweiter Durchgang (PR #6).
- **«mod»** hinter der Nummer = Variante für einen Teil des Jahres → Nummer ohne «mod», als zeitweise.
- **VP:** 2-stellig xy = Tage x..y; 3-stellig x0y/xyz/xy9 = Werktage (xy8 unklar); «+» Folgetag, «*» zeitweise;
  eidg. Feiertage wie Sonntag. Zeichenerklärung: alptransit-portal, Zeichenerklaerung-graphische-Fahrplaene-dt.pdf.
- **Vereina-Autoverlad** (Pischahorn–Piz Fless) ist blau gezeichnet → Achse «Autoverlad Vereina», nicht Güterzug.
- **BLS/SOB sind enthalten**, als SBB-Felder: 351 Thun–Kandersteg, 352 Kandersteg–Brig, 361, 362, 391 Spiez–Visp–Brig,
  791 SOB. Lötschberg-Autoverlad ist in 352 nicht gezeichnet.
- **Simplon 222/223** enthalten keine Güterzüge (laut Zugzahlen ~32/Tag).
- **Achse** nach Feldnummer: 540/541/531 Gotthard, 351/352/391 Lötschberg, 222/223 Simplon (nicht nach Stationsnamen).
- **Senkrechter Strich = Halt, auch über Stunden**: der Leser hängt an Stückenden oft einen fremden an (61095 LTF an 10:05,
  42014 Basel RB an 00:46). `build_pub.ende_kuerzen` (nur G/L): Halt > 90′ an einem Stückende → die Zeit, die zum Nachbarn
  passt. `zeit_ort`: unmögliche Sprünge (> 150 km/h Luftlinie, verschränkte Lagen 50332/61091) → längste mögliche Folge,
  aber nur wenn ≥ die Hälfte bleibt (Vereina: Zeiten im RhB-Blatt zu knapp, bleibt wie gelesen).
- **Lücken** (Linie im Feld ohne Nummer gelesen, z. B. Bözberg): `build_pub` füllt u→v mit dem häufigsten Weg der anderen
  G/L, wenn mehr Züge mit Zwischenpunkten fahren als springen, ≤ 120 km/h; Merkmal 2 = «Durchfahrt (ergänzt)».
  Wo alle springen, ist es echt (Gotthard/Ceneri-Basistunnel, Eppenberg, NBS Rothrist–Wanzwil).
- Seiten sind teils doppelt gedruckt (gleiche Zeitspanne) → übersprungen. Stationskopf zweizeilig.
- **Doppelte Stationen** wo Felder überlappen: in `build_pub.merge` bereinigt (F). Doppelungen *innerhalb* eines Felds
  bleiben (gleiche Nummer, andere VP/Lage, nächster Punkt).
- **Zeichnung** (seit D genutzt): jeder Strich ist 2× gezeichnet, Züge gleicher Trasse vervielfachen ihn (Nummern dann
  übereinander); Züge sind im Strom der Reihe nach gezeichnet (Strich, Punkt, Strich), teils gegen die Zeit, und
  springen über nicht gezeichnete Stücke (Rangierbahnhof Dänken DKW→DK). Standzeit im Rangierbahnhof = senkrechter
  Strich (LTF Lausanne-Triage), Nummer oft nur am kurzen Ausfahrstummel, in dessen Verlängerung.
- **Gleiche Nummer, andere VP und Lage** (z. B. 6147 VP 669/759, 5′ versetzt): seit H getrennt. Leser: Linienzug kommt
  nur zur Gruppe, wenn ein Ende passt (Halt als Intervall) *und* kein gemeinsamer Punkt > 1′ widerspricht; eigene
  Gruppe = eigener Eintrag, wenn VP anders *und* Lage widersprüchlich (VP-Lesungen schwanken: 15*/159*). `build_pub`:
  Varianten über Felder verbinden, gemeinsame Stücke (nur einmal gezeichnet) jeder Variante mitgeben. Rest offen:
  Linien ohne zeitliche Überlappung bleiben vermengt (50332: zwei Lagen 60′ auseinander), VP-Beschriftung an der
  falschen Linie (42671 in 540/541) gibt Halbläufe.
- **Lizenz:** bis 2026 Quelle «Systemaufgabe Kundeninformation (SKI), oev-info.ch, erstellt von SBB Infrastruktur bzw. den Bahnen»,
  **Lizenz ungeklärt**, überall so vermerkt. Ab 2027 «Verein Rollmaterialverzeichnis Schweiz (VRS), rollmaterial.ch; Daten
  oev-info.ch / BAV» (Entscheid Daniel 17.12.: öffentlich, PDFs dürfen ins Release); Seite/Tabelle/Güter-NGE wählen den Text nach `meta.quelle`. Zugzahlen: «Open use. Must provide the source» (SBB).
- Die Original-PDF-ZIPs liegen noch in den öffentlichen Releases grafapla-2026/-2025; löschen kann nur Daniel.

## 4. Offene Schritte
**Reihenfolge:** B → D → E → F → C → G → … → K → N → O → P → Q (alle erledigt). Ein Chat je Schritt, nacheinander (gleicher Code).
Einstieg (Daniel kopiert): «Weiter mit UEBERGABE.md in VXstone/NGE-fahrplan – Schritt X» = Freigabe für Branch + PR,
Workflows anstossen, Güterzug-Tabelle schreiben. Am Ende: Schritt abhaken, Nachtrag in 5, PR für die Übergabe.
Begründung: B zuerst (klein, macht die Tabelle reproduzierbar, Grundlage für alles Weitere); D bringt beim Güterverkehr
am meisten (RB Lausanne-Triage, Genève, Gotthard 531); E ist nur Nachsehen; F Schönheitsfehler; C grösserer Aufwand
mit wenig Güterverkehr; G nimmt Gleiszahlen aus topo-daten und braucht die saubere Liste aus B/D/F.

**Nächster Einstieg:** kein Schritt mehr geplant (A–Q erledigt). Neue Schritte hier anfügen, Einstieg wie oben.
Nach dem Merge eines Leser-Schritts (C, D) ausführen: grafapla `year=2026`, dann `year=2025` → daten → Claude schreibt
die Güterzug-Tabelle neu (Links oben).

- [x] **A** PR #6 mergen → `grafapla.yml` für 2026 und 2025 starten → `daten.yml` starten → Güterzug-Tabelle neu.
- [x] **B** `gz_list.py` (Güterzug-Liste mit Mustern Mo–So, Verkettung, Achse) ins Repo fahrplan-verstehen `tools/`.
- [x] **C** Leser CJ (2026 publiziert, eigenes Layout, liefert heute nichts), BOB, MOB (nur 2025 → «Stand Fahrplan 2025»);
      seit E auch **MGB** `GMGBS`/`GMGBW` (Sommer/Winter, nur bis 2025, 1 Blatt, Zermatt–Brig + Brig–Göschenen/Disentis,
      Farben 0000ff/000000/ff0000/008000/ff8000/808000, VP «Güter» im Winterblatt) und **DB Basel Bad** `GDB1–3`
      (bis 2025, 45 S., DB-InfraGO-Layout, Farben f5ae0c/0080ff, Basel Bad Rbf → Güterverkehr). Beide überspringt der Leser.
      Danach: «Weiter mit UEBERGABE.md in VXstone/NGE-fahrplan – Schritt G»
- [x] **D** Schwache SBB-Felder: Lausanne-Triage 114–117, Genève 111–113, 151/152, 412, 451, 461, 531, 331.
      Je Feld Anteil Linien ohne Nummer messen (Gegenprobe Abschnitt 2), Ursache am PDF ansehen, nicht raten.
- [x] **E** MGB, zb: im Jahresverzeichnis `grafapla/<J>/GZVJ.pdf` bzw. `.xlsx` nachsehen (über Actions holen).
- [x] **F** Doppelte Stationen bei überlappenden Feldern entfernen (fahrplan-verstehen `build_pub.merge`, PR #10).
      Danach: «Weiter mit UEBERGABE.md in VXstone/NGE-fahrplan – Schritt C»
- [x] **G** Gleiszahlen **aus topo-daten** in fahrplan-verstehen übernehmen (Richtung topo-daten → hier) statt aus
      Begegnungen schätzen; Abschnitte ohne topo-daten bleiben «geschätzt». Topologie nur lesen, nichts dort bauen.
      Nebenprodukt: Liste der von Güterzügen befahrenen Abschnitte als Prüfliste für topo-daten (fehlende Verbindung,
      reine Güterabschnitte nach REGELN 1.21) – dort Eingabe für Hinweise, kein eigener Schritt.
      Danach: offene Punkte aus Abschnitt 3 (gleiche Nummer/andere VP, Rückgriff 2025 bei Totalsperren).
- [x] **H** Gleiche Nummer, andere VP und Lage (Abschnitt 3, ~0,4 %): in `build_pub` getrennt halten statt vermengen.
      → Leser (dieses Repo) und `build_pub` (fahrplan-verstehen), siehe Nachtrag 09.12.
- [x] **I** Rückgriff 2025 für Abschnitte, die 2026 wegen Totalsperre leer sind (Payerne–Murten 252, Iselle–Domodossola
      222/223), wie Feld `stand` in C. → gelöst als Jahreswahl auf der Seite (fahrplan-verstehen PR #16).
- [x] **J** fahrplan-verstehen, Quelle «Publikation»: heute gilt der Wochentag des Datums (`app.js` ~Z. 140, Feiertag =
      So), VP mit «*» erscheinen an jedem passenden Tag (~½ der G-Züge). Neu: Wochentag-Wähler (Mo…So, «Werktag
      typisch») statt Datum, Schalter «zeitweise (*) ausblenden / abgesetzt zeigen». Gilt auch für Güterzug-Tabelle-Links.
      → fahrplan-verstehen PR #19, URL `wtag=1…7|wt`, `zw=normal|aus`; Tabelle verlinkt `&wtag=<erster Verkehrstag>`.
- [x] **K** Güterzüge als NGE-JSON (hier, `nge_fahrplan/`): Quelle `publikation.json.gz` statt HRDF, je eine Datei
      Mo / Di–Fr / Sa / So, Linien nach Achse gefärbt, zeitweise getrennt. Abgleich mit der Handskizze Güter West.
      → `nge_fahrplan/gueter.py` (Systemtrassen statt Zugläufe), Aufruf in fahrplan-verstehen `daten.yml`, Nachtrag 11.12.
- [x] **N** NGE Güter lesbar machen: Schema-Layout `examples/gueter_schema.json` (Raster der Hauptknoten, statt
      fester Pixel-`positions`, damit neue Knoten mitkommen), Perlschnur, Abstände nach Knotengrösse, Ausdünnen.
      → PR «gueter-nge-n», Nachtrag 16.12. Befunde des Abgleichs an Daniel gestellt (Fragen im Chat 16.12.).
- [x] **O** Skizze Güter West (privat, **nicht ins Repo**, nur lokal mit `--skizze`): nach Daniels Antworten
      korrigieren und erweitern (Lötschberg, Genf, Bern–Thun). Entscheide und offene Fragen stehen im Chat, nicht hier.
      → Skizze und Abgleich nur im Claude-Projekt «NGE Files»; hier nur der allgemeine Abgleich (PR «gueter-skizze-o»), Nachtrag 17.12.
- [x] **P** Grafische Fahrpläne **2027** von VRS (Hinweis Daniel 17.12.): `https://www.rollmaterial.ch/download/grafik.php?jahr=2027`,
      PDFs `https://www.rollmaterial.ch/grafik/2027_G<feld>.pdf` (141 Felder: SBB/BLS 101–791, AB, ASM, SZU; gleiche
      Feldnummern wie SKI). Ohne PDF: AVA, BLT, BOB, BRB, CJ, MBC, MGB, MOB, RBS, RhB, TPF, TRAVYS, TRN u. a. → dort
      Rückgriff 2026 (wie I). Fehler der Seite: Zeile 661 zeigt auf `2027_G561.pdf`. Erst prüfen, ob die PDFs dem
      SKI-Layout entsprechen (Leser unverändert?), dann `grafapla.py` um Quelle VRS ergänzen (nur im Workflow, Sitzung
      erreicht rollmaterial.ch nicht), einmal holen, nicht bei jedem Lauf. **Entscheid Daniel 17.12.:** öffentliche
      Daten, von oev-info.ch offiziell auf VRS verwiesen und zur Publikation bei rollmaterial.ch freigegeben → PDFs
      dürfen wie 2026 als ZIP ins Release `grafapla-2027`. Quelle überall: «Verein Rollmaterialverzeichnis Schweiz
      (VRS), rollmaterial.ch; Daten oev-info.ch / BAV». Danach `publikation` auf 2027 (passt zu HRDF 2027), Güter-NGE neu.
      → PR «grafapla-vrs-p» + fahrplan-verstehen PR «quelle-vrs-p», Nachtrag 17.12. Nacharbeit (Gegenprobe, Tabelle 2027) erledigt 17.12., Nachtrag.
- [x] **Q** Güter-NGE (`nge_fahrplan/gueter.py`, `Knoten`): Lötschberg-Bergstrecke vom Basistunnel trennen. Heute fasst
      der 3-km-Knoten «Visp» auch Lalden (Bergstrecke) zusammen, Züge Brig–Lalden–Goppenstein–Kandersteg erscheinen als
      «über Visp» (Nachtrag 17.12. O: Richtung Nord Di–Fr etwa die Hälfte über die Bergstrecke). Vorgehen: zuerst
      ansehen, welche Betriebspunkte heute in VI/BR/FR landen; Goppenstein und Kandersteg als feste Knoten, Lalden nicht
      zu Visp (Zuordnung nach Strecke, nicht nur Umkreis; gleiches Muster prüfen bei Gotthard Basistunnel/Bergstrecke,
      Ceneri). Dann Systemtrassen Lötschberg je Weg zählen, Layout (`examples/gueter_schema.json`) um die Bergstrecke
      ergänzen, Tests, im echten NGE laden (`tools/check_in_nge.sh`). Reisezüge/Seite nicht betroffen.
      → PR «gueter-q», Nachtrag 17.12.
- [x] **L** fahrplan-verstehen, Ansicht «Güterverkehr»: Netzplan auf der Karte, Abschnittsbreite = G-Züge/Tag aus
      `gueterabschnitte.csv`, Filter Wochentag/Achse/zeitweise, Klick → Züge des Abschnitts → Bildfahrplan.
      → fahrplan-verstehen PR #20, Breite im Browser gerechnet (CSV ohne Wochentag), siehe Nachtrag 10.12.
- [x] **M** Stationszuordnung RhB «Klus» (Prättigau) → fälschlich Klus SO. → Leser `grafapla_rhb.name_matcher` sucht
      zuerst den vollen Name («Klus (B)» = KLUB, auch «Rank (Spw)», «Büel (Spw)»); wirkt nach dem Lauf «Grafische Fahrplaene».

## 5. Nachträge
- 10.12. abends, Fund Daniel in der Ansicht L (61095 nach Brig wieder Lausanne, Klus, 42014 Basel springt, 67608
  Huttwil→Rothrist, Webmuster Pratteln→Brugg/Hendschiken). Drei Ursachen, siehe Fallstricke: Halte-Striche an Stückenden
  (1125 gekürzt), verschränkte Lagen (721 Punkte weg, 19 Läufe belassen), Lücken (834 gefüllt, 7325 ergänzte G-Punkte;
  1759 offen, v. a. Basistunnel). Sprünge > 8 km: Lücken 1941 → 1242, unmöglich schnell 313 → 48 (Rest 110–150 km/h).
  Reisezüge unverändert (Punkt für Punkt gleich), alle G/L-Nummern bleiben. fahrplan-verstehen PR #21, NGE-fahrplan PR #25.
- 11.12. Fund Daniel: 40341 Pratteln→Immensee (Punkt der anderen Variante 779* in Feld 501 → Lücke zu schnell, nicht
  gefüllt), 50581 Brugg (Leser springt in Othmarsingen auf Heitersberg-Linie eines anderen Zugs), Handy: Beschriftung lief
  nicht mit. → fahrplan-verstehen PR #23: G ≤ 110 km/h, Zeit nicht rückwärts, Läufe ≤ 3 km/20′ verbinden, Ast mit Sprung
  > 6 km kostet 5 Punkte (ausser Sprünge, die ≥ 3 Nummern machen = Tunnel). Rest: Mägenwil bleibt bei 50581 (1 km neben).
- 11.12. K (PR «gueter-nge-k» + fahrplan-verstehen PR «gueter-nge»): ganze Zugläufe bündeln sich nicht (Di–Fr 1665 Läufe →
  1638 Linien, ±3′ nur −7 %), abschnittsweise gibt es Systemtrassen (Basel RB–Möhlin :18 in 17 h, Erstfeld–Flüelen :14 in
  22 h) → Lagen je Abschnitt, verkettet. Knoten 3 km (239), Zeit am Hauptpunkt. Di–Fr 1724 Läufe → 576 Systemtrassen
  (≥ 2 h) / 1360 alle; ~¾ der G-Läufe sind zeitweise (*). Lädt im echten NGE (`tools/check_in_nge.sh`, Standalone-Bild
  geprüft), aber Hauptachsen dicht (→ N). Abgleich Skizze (79 Abschnitte): trifft 11, teilweise 35, andere Lage 25,
  kein Güterzug 8. In der Publikation 2026 keine G 4xxxx–6xxxx über Moutier, Sonceboz, Vallorbe (Felder 201–204,
  281/282, 291–312 gelesen, nur R/L).
- 16.12. N (PR «gueter-nge-n»): **Ausdünnen** 239 → 169 Knoten (70 reine Durchgänge: Möhlin, Lupfig, Sins, Schwyz …),
  Di–Fr 576 → 476 Trassen, 3633 → 2456 Abschnitte; 124 Kurzstücke nur zwischen weggelassenen Knoten fallen weg
  (`kurzstuecke_weg`). Othmarsingen bleibt ~160 Ports (Di–Fr): das sind ~80 Trassen durch eine echte Verzweigung,
  weniger nur mit weniger Linien. **Layout** aus `examples/gueter_schema.json` (80 Hauptknoten im Raster; Achse
  Neuchâtel–Olten–Zürich eine Zeile, Gotthard, Lötschberg, Jurasüdfuss–Lausanne, Rhone je eine Gerade), Rest Perlschnur
  bzw. angelehnt; Abstände nach Ports je Seite (NGE: Breite = Ports oben/unten × 32), keine Überdeckung in den 8 Dateien.
  Ausgabe `gueter_<J>_positionen.json`. Schräg bleiben u. a. BG–WE, WUER–RBL, OPS–ZAS, Ostschweiz/RhB (angelehnt).
  Wirkt nach Merge mit dem nächsten «Daten und Seite» (Claude stösst an).
- 17.12. P: VRS-Stichprobe (Erkundung, 11 PDFs) = **SKI-Layout unverändert**: Kopf «Fahrplanperiode 2027 (13.12.2026 –
  11.12.2027)», A3 hoch, 6 S., Farben 3b65a3/af3734/2b7b73/7a4db2, Nummern 3–5-stellig wie 2026; AB/ASM wie 2026 (kein
  Leser). Striche nur noch ~½ so oft gezeichnet (G501 blau 6312 statt 12 092) – Leser braucht die Doppelung nicht.
  VRS-Liste 141 Felder; Zeile 661 zeigt auf `2027_G561.pdf` (404), `2027_G661.pdf` gibt es → grafapla probiert zusätzlich
  die Feldnummern des Vorjahrs. Dateinamen auf SKI-Namen (`GAB1_GAW` → `GAB1`). Ohne VRS-Blatt: AVA, BLT, FART, FLP, LEB,
  MBC, RBS, TPC, TPF (2026 ohnehin leer) und RhB1–6 → Rückgriff 2026; MGB/MOB/BOB/CJ bleiben «Fahrplan 2025».
  `daten.yml` nimmt grafapla-2027 von selbst (HRDF 2027), Vorjahr 2026 als Jahreswahl.
- 17.12. P-Nacharbeit: grafapla-2027 gelesen (149 Felder, Rückgriff RhB1–6 und **282** auf 2026, BOB/CJ/MGB/MOB 2025).
  Gegenprobe gegen HRDF 2027 **98,6 %** (2026: 98,7 %). Unter 95 % neu 222/223, 352, 372, 491, 492, 761, 771, 772 (dazu
  114–117, 361 wie 2026): fast immer Publikation **+2′** an Zwischenpunkten, gleiche Lesung wie 2026 wo das Blatt gleich
  blieb (772 11118: Lesung gleich, HRDF −1′) → vermutlich älterer Stand der VRS-Blätter, kein Leserfehler; nicht am PDF geprüft.
  Publikation 2027: R/G/L 12 429/2 210/2 406 (2026: 12 826/2 463/2 413); 222/223 enthalten jetzt G (Achsen «Simplon»,
  «Lötschberg / Simplon»). Tabelle 2027: 1922 Zeilen (Mo 1055, Di 1311, Sa 594, So 374), Gotthard 265 → 194 (nicht geprüft),
  Übersicht +2 Achsenzeilen, Legende/Titel 2027. Fund Daniel: Durchbindung nur nach Nummer hängte PE 64 (Centovalli) an
  EC 64 → fahrplan-verstehen PR #29 (gleiche Spurweite nötig). Fund Daniel: Strecke Brig–Kandersteg–Frutigen zeigte EC/IC
  durch den LBT (Daten richtig, Seite: Visp 2 km von Lalden, Tunnelpunkt 2 km von Goppenstein → 3-km-Umweg griff nicht) →
  PR #30: anderer virtueller HRDF-Punkt als die Strecke (Basistunnel/Bergstrecke, Gotthard) = Umweg.
- 17.12. O (PR «gueter-skizze-o»): `abgleich` misst jetzt **auf Betriebspunkte genau** statt am 3-km-Knoten (Knotenzeit
  Lausanne-Triage gab LT→Daillens 8–10′, ab Rangierbahnhof sind es im Median 16′). «belegt» ab **einer** passenden Fahrt,
  denn Systemtrassen müssen nicht stündlich belegt sein; je Abschnitt Fahrten gleicher Fahrzeit mit ihren **Halten
  unterwegs ≥ 3′** (meist Überholungen, z. B. Colombier, Gorgier-St-Aubin, Onnens-Bonvillars, Luterbach-Attisholz).
  Spec: `punkte` (eigene Kürzel) und `"reserve": true`. **Fund:** Lötschberg Richtung Nord fährt Di–Fr etwa zur Hälfte
  über die Bergstrecke (Brig–Goppenstein–Kandersteg); der Knoten «Visp» (3 km, schliesst Lalden ein) verwischt das in
  den Güter-NGE-Linien. Skizze, Ergänzungen und Abgleich liegen nur im Projekt «NGE Files», nicht im Repo.
- 17.12. Q (PR «gueter-q»): feste Knoten Goppenstein, Kandersteg, Göschenen, Airolo, Rivera-Bironico; an
  `PORTALKNOTEN` (Visp, Brig, Frutigen, Erstfeld, Biasca, Bellinzona, Giubiasco Ovest, Lugano) kommt ein Punkt im 3-km-Umkreis
  nur dazu, wenn ein Lauf ihn im Umkreis mit dem Knoten verbindet oder sein Name so beginnt (Visp MGB-bvz). Regel überall
  angewandt kostete 12–15 Züge je Datei (dichte Gebiete) → nur an Portalen. 2027: kein Zug verloren (Di–Fr 1239 → 1240
  Nummern), Knoten 175 → 183 (+AI, GO, GOE, KA, RIB, St. German, Gamsensand, Giustizia). Di–Fr in Linien: Lötschberg
  Basistunnel via Visp 155 / via St. German 31 / Bergstrecke 52 Fahrten, Gotthard 220 / 17, Ceneri-Bergstrecke 15.
  Schema-Raster: Bergstrecken als Bogen neben dem Tunnel. Lädt im echten NGE (Di–Fr 161 Knoten). Wirkt mit «Daten und Seite».
- 18.12. Q korrigiert (PR «gueter-q2»): Knoten «St. German» enthielt Ausserberg/Eggerberg (Rampe, 0,7 km daneben,
  400 m höher), «Gamsensand» Mundbach → Bergstrecke lief dort wieder mit der Rhonelinie zusammen. Neu `RAMPEN`
  (Lötschberg Süd: Mundbach, Lalden, Eggerberg, Viktoria, Ausserberg, Rarnerkumme, Hohtenn): Rampenpunkte nur in
  Rampenknoten, Talpunkte nie; fester Knoten Ausserberg. Di–Fr: Bergstrecke Brig–Ausserberg–Goppenstein, Rhone
  Brig–Visp–St. German–Sierre getrennt; kein Zug verloren. Schema: St. German zurück auf die Rhone-Zeile, Ausserberg im Bogen.
- 23.12. RhB-Leser (PR «rhb-raster-mitternacht», Fund Daniel an 68331/68332): (1) Züge knicken 1,5 px neben der
  Rasterlinie, Toleranz war < 1,5 → in RhB1–4 und 6 fehlten die meisten Punkte (u. a. 68332 Ems–Felsberg); (2) Seite
  18:00–24:00 endet mit «0» = 24 Uhr, die Zeitachse kippte → Abendzüge um Stunden falsch; (3) fremde Zahl «85» in der
  Kopfzeile RhB1. Gegenprobe RhB 2026: **75,8 % → 99,3 %**, Betriebspunkte verglichen 2896 → 6443. Workflow: 2026 vor 2027,
  weil 2027 die RhB aus 2026 übernimmt. Dazu fahrplan-verstehen PR «lauf-enden-rhb-tage»: Laufenden nicht mehr gekappt
  (68331 ab Stein-Säckingen), RhB-Platzhalter 17/17* zählt nicht, wenn ein anderes Feld die Tage nennt (→ Mo, Mi, Fr).
  Güterzug-Tabelle (Sheet) danach neu einlesen (1922 → rund 1980 Zeilen).
