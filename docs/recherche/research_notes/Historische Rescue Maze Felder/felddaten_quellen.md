# Historische Rescue-Maze-Felder als Daten: Quellen

## Welche maschinenlesbaren Felder bietet rescue.rcj.cloud, und von welchen Jahren und Veranstaltungen?

### Takeaway
Die Seite bietet für 2023, 2024, 2025 und 2026 je eine Seite "Competition Fields" mit JPEG und JSON je Feld, zusammen 33 Felder (9 + 8 + 8 + 8). Laut Seitentext sind es die offiziellen Wettkampffelder des jeweiligen RoboCup. Für 2016–2022 und 2027 gibt es dort keine Felddaten.

### Cited Findings
- Die Seitentexte 2023, 2024, 2025 und 2026 sagen wörtlich, hier stünden "the official competition worlds/fields that were used in RoboCupJunior Rescue Maze <Jahr>", als "little inspiration for test cases"; die JSON-Dateien lassen sich in den Map Editor des Jahres laden — [2026](https://rescue.rcj.cloud/events/2026/RoboCup2026/maze/practice), [2025](https://rescue.rcj.cloud/events/2025/RoboCup2025/maze/practice), [2024](https://rescue.rcj.cloud/events/2024/RoboCup2024/maze/practice), [2023](https://rescue.rcj.cloud/events/2023/RoboCup2023/maze/practice)
- 2026: 8 Felder RM2026D1_1..4 und RM2026D2_1..4 (JSON + JPEG), z.B. https://rescue.rcj.cloud/events/2026/Maze/Fields/RM2026D1_1.json (D1 = Tag 1, D2 = Tag 2, so der Namensaufbau; nicht ausdrücklich bestätigt). Übersicht der Seite: Größen 8x7, 8x8, 9x8, 7x8, 4x12, 44 Kacheln je Feld (#06 laut Seite 50), 1–4 Checkpoints, 1–3 Löcher, bis zu 3 Ebenen — [2026-Seite](https://rescue.rcj.cloud/events/2026/RoboCup2026/maze/practice)
- 2025: 8 Felder https://rescue.rcj.cloud/events/2025/Maze/Fields/RM2025D{1,2}_{1..4}.json — [2025-Seite](https://rescue.rcj.cloud/events/2025/RoboCup2025/maze/practice)
- 2024: 8 Felder https://rescue.rcj.cloud/events/2024/Maze%20Fields/Day_{1,2}-{1..4}.json — [2024-Seite](https://rescue.rcj.cloud/events/2024/RoboCup2024/maze/practice)
- 2023: 9 Felder (Day1-1..4, Day2-1..4, Day3-1) https://rescue.rcj.cloud/events/2023/Maze%20Fields/Day{d}-{n}.json — [2023-Seite](https://rescue.rcj.cloud/events/2023/RoboCup2023/maze/practice)
- 2022: Maze-Seite ohne Felddaten (nur Zeitplan, Superteam-PDFs, Ergebnis-PDF); `.../2022/RoboCup2022/maze/practice` enthält keine Karten — [2022 Maze](https://rescue.rcj.cloud/events/2022/RoboCup2022/maze/index.html)
- 2027: `.../2027/RoboCup2027/maze/practice` ist nur ein Verweis, keine Felder — [2027 Maze](https://rescue.rcj.cloud/events/2027/RoboCup2027/maze/practice)
- 2021: Seite "Practice Worlds" der **Simulation** (Webots/Erebus): 5 Dateien Maze01..05.wbt + PNG, die Welten sind klein (z.B. 24 Kacheln); dazu `maze_video_fields.pdf` (nicht ausgewertet). Das sind Übungswelten der Simulation, keine echten Felder — [2021 practice](https://rescue.rcj.cloud/events/2021/RoboCup2021/maze/practice), [PDF](https://rescue.rcj.cloud/events/2021/RoboCup2021/maze/maze_video_fields.pdf)
- Keine Datei für 2016–2020 gefunden (die Eventliste der Seite beginnt mit 2020 "simulation/virtual" und 2021).
- Die JPEGs sind Fotos der aufgebauten Felder. Ein Abgleich von RM2026D1_1 (JSON: 3 Schwarz, 3 Silber, 2 Rot, 2 Blau) mit dem Foto und der Seitenübersicht (#01: 3 Checkpoints, 3 Löcher) stimmt in den Zählungen überein.
- Die Seite nennt weder Lizenz noch Nutzungsbedingungen für die Felddaten.

### Inferences
- Die Zuordnung der Veranstaltungsorte (2023 Bordeaux, 2024 Eindhoven, 2025 Salvador, 2026 Incheon) stammt aus eigenem Wissen, nicht aus den abgerufenen Seiten, und steht deshalb nur als Hinweis in den konvertierten JSON-Dateien.
- Es sind Felder der Weltmeisterschaft (Vorrunden Tag 1/2/3), keine Regionalturniere.

### Gaps
- Die 2026-Übersicht nennt für #06 drei Ebenen; die JSON-Datei RM2026D2_2 hat nur zwei Ebenen mit Kacheln (Ebene 2 ohne Kacheln). Nicht geklärt, welche Datei #06 ist, und ob die Übersicht oder die Datei abweicht.
- Eine Datei je Feld ist die Endfassung ("finished": true); ob die Felder beim Wettkampf noch verändert wurden, ist nicht belegt.
- Opfer-Details (Buchstaben/Cognitive) stehen im JSON, wurden aber nur grob als Liste übernommen.

## Wie ist das Kartenformat des Scoring-Systems, und was enthält das GitHub-Repository?

### Takeaway
Das Scoring-System heißt auf GitHub `robocup-junior/rcj-rescue-cms` (MIT). Es enthält Schema, Editor und Kartenroutinen, aber **keine** Beispiel- oder echten Karten. Die echten Karten gibt es nur über rescue.rcj.cloud.

### Cited Findings
- Repository `robocup-junior/rcj-rescue-cms`, Beschreibung "RoboCupJunior Rescue Scoring System", Lizenz MIT, letzter Push 2026-11-10 — [GitHub API](https://api.github.com/repos/robocup-junior/rcj-rescue-cms). Die Namen `rcj-rescue-scoring-system` unter `rcj-rescue-scoring` oder `robocup-junior` gibt es nicht (404); ein altes Repo `rcj-rescue-scoring` (zuletzt 2019) taucht in der API-Antwort ebenfalls auf.
- Dateibaum (1037 Einträge) durchsucht: keine Karten-JSON/YAML/CSV. Relevant: `models/mazeMap.js` (Schema), `routes/api/mazeMaps.js`, `public/javascripts/admin/mapEditor/maze_2024.js`, `maze_2025.js`, `maze_2025E.js`, `views/admin/mapEditor/maze_2025.pug`, `public/images/mazeEditor.png` (Screenshot), `templates/documentForm/Maze.json` (Dokumentformular, keine Karte) — [Schema](https://raw.githubusercontent.com/robocup-junior/rcj-rescue-cms/master/models/mazeMap.js), [Editor-Skript](https://raw.githubusercontent.com/robocup-junior/rcj-rescue-cms/master/public/javascripts/admin/mapEditor/maze_2025.js)
- Format: Objekt mit `name`, `width` (Kacheln in x), `length` (Kacheln in y), `height` (Ebenen), `duration` (480), `leagueType`, `startTile` {x,y,z} (x, y ungerade) und `cells`. Zellen auf einem verdoppelten Raster, Schlüssel "x,y,z": ungerade/ungerade = Kachel, ungerade/gerade bzw. gerade/ungerade = Wandplatz, gerade/gerade = Ecke. Zelle: `isTile`, `isWall`, `isLinear` (False = freistehend), `virtualWall`, `ignoreWall`, `halfWall`, `tile` {reachable, checkpoint, speedbump, black, ramp, steps, blue, red, victims{top,right,bottom,left,floor}, cognitiveTargets, changeFloorTo} — [Schema](https://raw.githubusercontent.com/robocup-junior/rcj-rescue-cms/master/models/mazeMap.js), gegen die heruntergeladenen Dateien geprüft
- Bodentypen: Silber = `checkpoint`, außerdem black, blue, red; Schwarz-Kacheln haben `reachable` = True, nicht erreichbare Kacheln (außerhalb des Felds) `reachable` False/fehlend.
- y wächst im Editor nach unten (Zeile r=0 oben, `tr(ng-repeat='r in range(2*length + 1)')`) — [Editor-Pug](https://raw.githubusercontent.com/robocup-junior/rcj-rescue-cms/master/views/admin/mapEditor/maze_2025.pug)
- Online-Editor je Jahr: https://cms.rcj.mytech.zone/service/editor/maze/2023 (…/2024, …/2025, …/2026), auf den Seiten verlinkt.

### Inferences
- Die Startblickrichtung steht nicht im Format; die Konvertierung setzt "N" als Platzhalter.
- Dass oben = Norden ist, ist eine Festlegung der Konvertierung (Editor-Ansicht), keine Angabe der Quelle. Für die Erkundung ist das gleichgültig (Spiegelung/Drehung ändert die Aufgabe nicht).

### Gaps
- Das Repo wurde nur über Dateibaum und einzelne Dateien geprüft, nicht geklont; Eintrag `robocup-junior/rcj-rescue-docs-site` und `guidelines-rcj-rescue-field-designer` nicht angesehen (könnten Feldbau-Richtlinien enthalten, keine Karten erwartet).

## Gibt es andere öffentliche Quellen mit echten Wettkampflabyrinthen?

### Takeaway
Keine gefunden. Teamrepositories enthalten Löser-Code, keine nachgewiesenen echten Labyrinthe als Daten.

### Cited Findings
- Die Suche ergab Teamrepos (u.a. janblumenkamp/rcj2015, neha-vard/maze, AhmWael/Laberinto-Maze-Solving-Robot, Rory-Wade/Robocup-Maze-Australia) — Inhalt nicht auf Kartendaten geprüft — [janblumenkamp/rcj2015](https://github.com/janblumenkamp/rcj2015), [Rory-Wade](https://github.com/Rory-Wade/Robocup-Maze-Australia)
- `c64guyy/rcj-maze-configurator`: inoffizieller Feldentwurf/Schiedsrichter-Browserprogramm (Regeln 2027, JSON-Speichern); nicht von RoboCup, keine echten Felder — [GitHub](https://github.com/c64guyy/rcj-maze-configurator)
- `robocup-junior/erebus` und `erebus-world-editor`: Simulator und Welteditor (Webots), Quelle der 2021er .wbt-Dateien — [erebus](https://github.com/robocup-junior/erebus)

### Inferences
- Die Rohdaten reichen für die Projektziele: 33 reale Felder 2023–2026.

### Gaps
- junior.forum.robocup.org, Team-TDPs und 2016–2022 (Regelheft-Beispiele, Fotos) nicht durchsucht; die Websuche lieferte nichts Belegbares. Es wurde nichts aus Bildern abgeschrieben.

## Welche Dateien liegen im Projekt, und wie vollständig ist die Konvertierung?

### Takeaway
Roh-JSON und Konvertierung sind gespeichert; 33 Felder ergeben 38 Einzelebenen-Dateien.

### Cited Findings
- Rohdaten unverändert: `/home/immo/robocup/docs/recherche/rohdaten/raw/rescue_rcj_cloud/{2023,2024,2025,2026}/*.json` (33 Dateien) und `.../2021/Maze01..05.wbt` plus `maze_video_fields.pdf` (nicht konvertiert).
- Konvertiert: `/home/immo/robocup/docs/recherche/rohdaten/converted/<Jahr>_<Feld>[_z<Ebene>].json`, Skript `/home/immo/robocup/docs/recherche/rohdaten/convert_rescue_rcj_cloud.py` (reproduzierbar mit `python3 -I`).
- Zusatzfelder je Datei: `name, source, year, event, license` (Hinweis: Lizenz der Felddaten nicht angegeben), außerdem `level`, `levels_in_source`, `void_tiles` (Kacheln außerhalb des Felds, im Projektformat als Vollwandkachel NESW), `features` (Rampen, Treppen, Bodenwellen mit Kachel), `level_links` (changeFloorTo), `victims`, `virtual_walls` (Anzahl, NICHT als Wand übernommen), `start_is_placeholder`.
- Tabelle (Breite x Höhe, erreichbare Kacheln, Schwarz/Blau/Rot/Silber, Rampen/Treppen/Wellen):
  - 2023 Day1-1 9x7 48 | 3/3/0/3 | Ramp 2, Stufen 1, Wellen 3; Day1-2 8x6 | 2/2/0/3; Day1-3 8x9 | 3/3/0/3; Day1-4 9x8 | 2/3/0/4; Day2-1 9x7 | 2/3/0/4; Day2-2 8x6 | 2/3/0/3; Day2-3 8x9 | 3/3/0/3; Day2-4 9x8 | 2/2/0/3; Day3-1 9x8 | 2/3/0/3 (alle 48 Kacheln, einebenig)
  - 2024 Day_1-1 6x15 60 | 3/3/0/3; Day_1-2 9x10 61 | 2/3/0/3; Day_1-3 7x11 zwei Ebenen (47 + 13) ; Day_1-4 11x7 zwei Ebenen (59 + 5); Day_2-1 8x11 60 | 2/3/0/4; Day_2-2 9x12 64 | 3/3/0/3; Day_2-3 12x12 zwei Ebenen (47 + 21); Day_2-4 11x7 zwei Ebenen (61 + 5)
  - 2025 alle 48 Kacheln, einebenig mit Kacheln: RM2025D1_1 7x7, D1_2 10x7, D1_3 8x7, D1_4 8x6, D2_1 8x7, D2_2 8x6, D2_3 7x7, D2_4 8x7 (je 0–3 Schwarz, 1–4 Blau, 1–2 Rot)
  - 2026 alle 44 Kacheln: D1_1 7x8, D1_2 7x8, D1_3 7x8, D1_4 8x8, D2_1 8x9, D2_2 8x7 (zwei Ebenen 44 + 6), D2_3 8x7, D2_4 12x4 (Breite x Länge laut Datei; die Seite schreibt 8x7 usw. in umgekehrter Reihenfolge)
- Die Dateien 2025 D1_1, D1_2, D1_4, D2_1, D2_4 und 2026 D1_4, D2_3 enthalten Zellen auf Ebene 1 oder 2, aber ohne erreichbare Kachel; sie wurden nicht als eigene Datei ausgegeben.
- Rampen und Treppen sind im Projektformat nicht darstellbar: die Kachel steht als normal, das Merkmal in `features`; Rampen- und Ebenenverbindungen stehen in `level_links` bzw. `features`.

### Inferences
- Die Zählung der Kacheln (48 bei 2023/2025, 44 bei 2026) passt zur Seitenangabe 2026 (44) und zu den Regeln; sie stützt die Korrektheit der Wand-/Kachelauswertung.

### Gaps
- Wandkodierung nur stichprobenhaft gegen Fotos geprüft (RM2026D1_1: Anzahl der Böden stimmt), nicht Wand für Wand.
- Spiegelung/Drehung des Feldes gegenüber der echten Aufstellung nicht prüfbar.
- Die 2021er .wbt-Wandwerte (0–5 je Seite) sind nicht dokumentiert gefunden; nicht konvertiert (Simulation, kein echtes Feld).
