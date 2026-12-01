# Historische (echte) Labyrinthe und schwere Labyrinthe in der Simulation

Stand 2026-12-01. Ausführlicher Recherchebericht mit Quellen: [recherche/reports/Historische Rescue Maze Felder.md](recherche/reports/Historische%20Rescue%20Maze%20Felder.md),
Notizen der Rechercheure: [recherche/research_notes/Historische Rescue Maze Felder/](recherche/research_notes/Historische%20Rescue%20Maze%20Felder/).

## 1. Echte Wettkampffelder in der Simulation

**32 echte, offizielle Felder der Weltmeisterschaften 2023 bis 2026** (Bordeaux, Eindhoven, Salvador, Incheon) liegen in `simulation/mazes/real/` und sind auf der Webseite unter „Simulation → Labyrinth →
**Echte Wettkampffelder (2023–2026)**“ wählbar (neueste Jahre zuerst, Beschriftung „Jahr Ort Feld (Breite×Höhe)“).

| Jahr | Felder (offizielle Seite) | davon in der Simulation | Kacheln je Feld | Ebenen |
|---|---|---|---|---|
| 2023 | 9 | 9 | 48 | 2 |
| 2024 | 8 | 7 | 60–68 | 2–3 |
| 2025 | 8 | 8 | 48 | 2 |
| 2026 | 8 | 8 | 44 (eins 50) | 2 (eins 3) |

Quelle: `https://rescue.rcj.cloud/events/<Jahr>/RoboCup<Jahr>/maze/practice` (Seite „Competition Fields“; dort steht: „the official competition fields/worlds that were used in RoboCupJunior Rescue Maze <Jahr>“),
je Feld ein JPEG und eine JSON-Datei (z. B. `/events/2026/Maze/Fields/RM2026D1_1.json`). Rohdaten: `docs/recherche/rohdaten/raw/`, Umwandlung: `docs/recherche/rohdaten/convert_rescue_rcj_cloud.py`,
umgewandelte Felder im Format des Projekts: `docs/recherche/rohdaten/converted/` (38 Dateien) und davon die 32 spielbaren in `simulation/mazes/real/`.
**Rechte:** auf den Seiten steht keine Lizenz für die Felddaten (der Code der Wertungsplattform `rcj-rescue-cms` ist MIT). Die Dateien liegen im öffentlichen Repo, weil sie öffentlich ausgelieferte Wettkampffelder sind;
bei Bedenken `simulation/mazes/real/` und `docs/recherche/rohdaten/` aus dem Repo nehmen.

**Nicht vorhanden:** Felder 2016–2022 (keine Felddaten veröffentlicht gefunden; 2020 virtuell, 2021 online mit 5 Webots-Welten, die nicht umgewandelt wurden), nationale Wettbewerbe (German Open usw.: keine öffentlichen Karten),
2027 (noch kein Wettbewerb). Die Rechercheure haben die Teamunterlagen (TDPs) und das Forum nur teilweise durchsucht.

### Grenzen der Umwandlung (wichtig beim Lesen der Ergebnisse)

- **Eine Ebene je Datei.** Felder mit zwei Ebenen sind je Ebene getrennt (`_z0`, `_z1`). Spielbar sind nur Dateien mit mindestens 20 erreichbaren Kacheln: alle `_z0` bis auf `2024_Day_2-4_z0` (der Start liegt dort in Ebene 1),
  Obergeschosse (`_z1`) enthalten nur Reste. **Rampen, Treppen und Bodenwellen sind nicht darstellbar**: die Kachel steht als „normal“, das Merkmal steht im Feld `features` der Datei, Verbindungen zwischen Ebenen in `level_links`.
  Die Simulation spielt also nur den Teil des Feldes, der in der Ebene mit der Startkachel liegt.
- **Opfer** stehen im Feld `victims` der Dateien, die Simulation benutzt sie nicht.
- **Startrichtung**: steht nicht in den Quelldaten, `N` ist ein Platzhalter (`start_dir_note`); der Roboter startet in jeder Richtung (Final 6.3.2).
- **Spiegelung**: die Quelle zeichnet y nach unten, die Umwandlung dreht auf „oben = Norden“ (Entscheidung der Umwandlung, nicht der Quelle). Spiegeln ändert die Schwierigkeit nicht.
- **Prüfung**: nur `RM2026D1_1` wurde mit dem Foto und der Übersicht der Seite verglichen (3 schwarz, 3 silber, 2 rot, 2 blau: stimmt). Die Zahlen der anderen Felder (schwarz/blau/silber/rot) habe ich **nicht systematisch** mit den Seitenangaben verglichen, die Wände wurden nicht mit Fotos geprüft.
- **Ortsnamen** der Veranstaltungen (Bordeaux, Eindhoven, Salvador, Incheon) stammen aus dem Wissen des Rechercheurs, nicht aus den Seiten.
- **Größenangaben** der Seite („8x7“) nennen nicht, was Breite und was Höhe ist, die Dateien haben `width` und `height` (x und y).

### Prüfung gegen die damals geltenden Regeln und gegen 2027

Ergebnis der Regelrecherche (Details im Bericht): Alle Regelwerke 2016–2026 geben Kacheln von 30 × 30 cm und Wände von mindestens 15 cm an; 2027 (Final) erlaubt Kacheln von 26–32 cm und Wände ab 12,5 cm. **30-cm-Felder mit 15-cm-Wänden bleiben 2027 legal.**
Nicht mehr vorkommen können Opfer in Buchstabenform (H/S/U, Φ/Ψ/Ω), farbige Opfer (rot/gelb/grün), Geröll außerhalb der Hazard Zone und Bodenwellen über 1 cm außerhalb der Hazard Zone. Das ändert nichts an den Wänden und Bodenfarben,
die die Simulation benutzt. Kacheln mit unterschiedlicher Größe je Feld kommen vor, siehe [simulation_regelcheck.md](simulation_regelcheck.md) Abschnitt 4.

### Kennzahlen der echten Felder (nur die 32 spielbaren, gemessen mit dem kachelweisen Roboter)

| | Sackgassen | Kreuzungen | längster gerader Gang | Floating Tiles | erreichbare Kacheln |
|---|---|---|---|---|---|
| alle 32 | Mittel 6,0 (max 13) | 13,7 | 6,3 (max 11) | **8,9 (max 52)** | 46 |
| 2023 (9) | 5,8 | 12,9 | 6,1 | 7,6 | 46 |
| 2024 (7) | 5,7 | 17,6 | 6,9 | 11,6 | 54 |
| 2025 (8) | 8,8 | 11,9 | 5,6 | 10,2 | 46 |
| 2026 (8) | 3,9 | 12,9 | 6,8 | 6,6 | 42 |

Der **Zufallsgenerator „normal“** (8×7) liegt bei 8,3 Sackgassen, 14,5 Kreuzungen, 5,7 längstem Gang, **5,2 Floating Tiles**: **mehr Sackgassen, aber weniger offene Räume/Floating Tiles als die echten Felder.**

## 2. Schwere Labyrinthe (Generator)

Auf der Webseite im Erzeugen-Formular **„Schwierigkeit“** (normal / schwer / extrem), im Code `generate(..., difficulty=0|1|2)` in `simulation/maze_generator.py` (Werte in `DIFFICULTY`). Alle Stufen bleiben regelkonform:
lösbar (alle nicht schwarzen Kacheln erreichbar), Gefahrenzone ummauert mit genau einem roten Eingang, Start nicht darin, höchstens 3 schwarze Kacheln bei Standardwerten (wie die offiziellen Felder). Getestet in `tests/test_maze_generator.py`.

| Stufe | was sich ändert |
|---|---|
| 1 schwer | längere gerade Gänge (65 %), weniger Abkürzungen, größere Räume (4×3, 3×4, 4×4) und mehr freistehende Wände (bis 3 an der Mittelkachel, 4 zusätzliche Stücke), eine schwarze Kachel mehr (insgesamt höchstens 3), schwarz/blau bevorzugt in Gängen, Silber weit vom Start, mindestens eine Gefahrenzone |
| 2 extrem | zusätzlich 90 % geradeaus, noch weniger Abkürzungen, noch größere Räume (bis 5×3), 7 freistehende Wandstücke, **spiegelsymmetrische Anlage** (die linke Hälfte wird auf die rechte gespiegelt: mehrdeutige Orientierung, wie der Befund aus dem echten Lauf 15:13), mindestens zwei Gefahrenzonen |

Gemessen (8×7, je 20 Seeds): Sackgassen normal 8,3 · schwer 9,2 · extrem 11,8; Floating Tiles 5,2 · 1,9 · 2,2 (**die schweren Stufen haben weniger Floating Tiles als „normal“** und weniger als die echten Felder;
das zu ändern heißt: weniger Wände statt mehr, was dem Ziel „schwer durch viele Sackgassen“ widerspricht); Erkundungszeit des kachelweisen Roboters 625 · 577 · 621 s.
**Ehrliche Einschätzung:** Die Stufen sind messbar anders (mehr Sackgassen, Symmetrie, Sonderkacheln in Gängen), die **Erkundungszeit steigt aber nicht klar**; „schwer“ ist vor allem eine andere Art von Schwierigkeit
(Orientierung, Sackgassen) und keine nachgewiesen größere. Die Recherche fand **keine veröffentlichte Schwierigkeitsmetrik** für Rescue-Maze-Felder; die Stufen sind unsere Annahmen, abgeleitet aus den Regeln und den echten Feldern.

## 3. Ergebnisse der Fahrphysik (Roboter mit Gyro, Drift, Rauschen, Schlupf, Kettenfaktor)

Skript `logs/gyro_vergleich.py <Ziel> <gyro 0|1> <Seed von> <bis>`; Ziel = Labyrinthname, `real:2024` (alle echten Felder eines Jahres) oder `gen:1` (erzeugte, Stufe 0/1/2).

| Menge | Läufe | fertig | Kartenwidersprüche je Lauf | Sim-Zeit |
|---|---|---|---|---|
| echte Felder 2023 | 18 | **18** | 0,6 | 373 s |
| echte Felder 2024 | 14 | **14** | 1,1 | 388 s |
| echte Felder 2025 | 16 | 15 | 3,1 | 392 s |
| echte Felder 2026 | 16 | 15 | 5,6 | 360 s |
| erzeugt normal (8×7, Seeds 0–11) | 12 | 10 | 8,2 | 389 s |
| erzeugt schwer | 12 | 11 | 9,5 | 386 s |
| erzeugt extrem | 12 | 10 | 3,8 | 380 s |

Gescheiterte Läufe: `real/2025_RM2025D1_3` Seed 0 und `real/2026_RM2026D1_4_z0` Seed 0 (Zeit abgelaufen, über 30 Kartenwidersprüche; spät im Lauf verliert er die Position auf großen offenen Flächen, der Gyro-Winkel stimmt dabei,
Fehler −0,3°); bei den erzeugten Labyrinthen scheiterten 2 (normal), 1 (schwer) und 2 (extrem) von je 12. **Die Gyro-Orientierung ist nicht das Problem, sondern die Position auf großen offenen Flächen** (Wandmuster mehrdeutig).
Die echten Felder sind also in 62 von 64 Läufen (97 %) bestanden; die zwei Fehlschläge sind der Punkt, an dem der Roboter verbessert werden kann. Die Stichprobe (zwei Seeds) ist klein.

## 4. Benutzung

```bash
# Webseite: python3 -m web.server, dann „Simulation“, Auswahl „Echte Wettkampffelder“ oder Erzeugen mit „Schwierigkeit“
python3 logs/gyro_vergleich.py real:2026 1 0 1      # alle echten Felder 2026, Seeds 0 und 1, Gyro an
python3 logs/gyro_vergleich.py gen:2 1 0 11         # erzeugte extreme Labyrinthe, Seeds 0 bis 11
python3 logs/kachelmass_test.py einfach 28 0 3      # Kachelgröße 28 cm, der Roboter rechnet mit 30 cm
python3 -m unittest tests.test_maze_generator       # Regelkonformität der Stufen, alle echten Felder laden
```

Neue Felder hinzufügen: JSON im Projektformat (`width`, `height`, `start`, `start_dir`, `tiles`, optional `name`, `year`, `event`, `source`) nach `simulation/mazes/real/` legen; die Auswahl liest die Datei beim nächsten Start.
Eigene Testfelder der echten Läufe vom 2026-12-01 (`real_a`, `real_b`, aus der Karte des Roboters rekonstruiert) liegen weiter in `simulation/mazes/`.

## 5. Was noch fehlt

- **Ebenen, Rampen, Treppen, Bodenwellen** in Karte, Explorer und Fahrphysik (siehe [perfekter_lauf.md](perfekter_lauf.md)), danach die zweiten Ebenen der echten Felder.
- **Felder 2016–2022 und nationale Wettbewerbe** (Team-TDPs, Forum, GitHub-Repos von Teams durchsuchen).
- **Wände vor dem Lauf ändern** (Final 4.1.6) als Simulationsoption.
- **Schwierigkeitsstufen mit mehr Floating Tiles**, damit „schwer“ auch den dreifachen Opferpunkten entspricht.
