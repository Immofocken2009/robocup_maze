# Prüfung: Hält die Simulation das Regelwerk 2027 beim Aufbau der Felder ein?

Geprüft am 2026-12-01 gegen [regelwerk_2027.md](regelwerk_2027.md) (**Final-Fassung 2026-11-25 maßgeblich**, Abschnittsnummern der ersten beiden Tabellen sind die des Drafts) an `simulation/maze_generator.py`, `simulation/sim_robot.py` (`SimWorld`, `score_2026`),
`simulation/sim_hardware.py` und den gespeicherten Labyrinthen in `simulation/mazes/`. Abschnittsnummern wie im PDF.

Status: **OK** = entspricht der Regel · **TEIL** = vereinfacht oder nur zum Teil · **FEHLT** = Regelinhalt kommt in der Simulation nicht vor · **N/A** = für die Simulation ohne Bedeutung.

## 1. Aufbau des Feldes (Generator und Labyrinth-Format)

| Regel | Simulation | Status |
|---|---|---|
| Kacheln mit Wänden auf den Kanten, Randwand (3.1.1) | Gitter, Wände auf Kanten, Rand ist immer Wand | OK |
| Wand ≥ 12,5 cm hoch, Länge einer Kachel (3.1.3) | Wände sind unendlich hoch, ein Segment je Kante; Höhe nur für Sensoren irrelevant | OK (Höhe N/A) |
| Kachelmaß (Final 4.1.2: **Quadrate zwischen 26 und 32 cm, 0 % Toleranz**; Draft: 28 cm) | **fest 30 cm**, Wanddicke 2 cm (`WALL_THICKNESS_CM`), Gang 28 cm. Die Kachelgröße ist nicht einstellbar | TEIL: 30 cm liegt in der Spanne, andere Maße fehlen, siehe Abschnitt 4 |
| Foyers: Gänge münden in größere Räume (3.3.4) | `_carve_foyers`: alle Innenwände eines Rechtecks entfernt (erster Raum 3×3, weitere 2×2/3×2/2×3), je 28 Kacheln ein Raum | OK |
| Freistehende Wände / Floating Tiles (3.3.1) | `_add_island`: nur in einem 3×3-Foyer 1–2 Wände an der Mittelkachel; außerdem entstehen durch `_add_loops` (12 % der Wände entfernt) lose Wandstücke | TEIL |
| Linear/Floating-Einstufung der Kacheln (3.3.1) | `SimWorld.linear_tiles()`: Links-/Rechtsfolgen vom Start aus, alles andere Erreichbare ist „floating“; Anzahl steht in `floating` der Weltnachricht (Webseite). Keine Punkte daran gekoppelt (es gibt keine Opfer) | OK (Rechnung), Opferpunkte FEHLEN |
| Schwarze Kacheln zählen als virtuelle Wände für die Einstufung (3.3.2) | ja, `linear_tiles()` behandelt schwarze Kacheln wie Wände | OK |
| Genau eine Startkachel, beliebig im Feld (3.3.5) | `start` zufällig aus allen Kacheln außerhalb der Gefahrenzone, Startrichtung zufällig (Zusatz) | OK |
| Wände, Feldelemente **und Kacheln** vor dem Lauf ändern (Final 4.1.6, Draft 3.3.6) | Labyrinth ist während des Laufs und zwischen Läufen fest | FEHLT |
| Feldgröße | frei einstellbar, Vorschläge 8×7, 8×8, 9×8, 7×8, 4×12; das Regelwerk 2027 nennt keine Größe (offizielle Felder 2026: 4×12 bis 9×8, ca. 44 Kacheln) | OK |
| Mehrere Ebenen, Rampen (≤ 25°), Treppen (≤ 2 cm, Platte < 25°), Brücken (lichte Höhe ≥ 25 cm) (3.1.5, 3.2.7, 3.4.6–9) | **nicht vorhanden** (eine Ebene, Karte ohne dritte Koordinate) | FEHLT |
| Bodenwellen ≤ 1 cm, Hindernisse ≥ 15 cm mit Platzierungsregel, bewegliche Hindernisse (3.4.1–5) | Hindernisse: runde Dosen von Hand im JSON (`obstacles`), Platzierungsregel nicht geprüft, Generator setzt keine; Bodenwellen, bewegliche Hindernisse nicht vorhanden | TEILWEISE |
| Boden: Höhenversatz bis 3 mm, Löcher ca. 5 mm, glatt oder rau (3.2.1) | nicht vorhanden | FEHLT |
| Farbkacheln schwarz/blau/silber/rot (3.2) | alle vier, Farben als Messwerte im Farbsensor-Nachbau | OK |
| Schwarze Kacheln nur so, dass die Lösung möglich bleibt (5.3.7) | `_place_black`: alle übrigen Kacheln bleiben erreichbar, Start nie schwarz | OK |
| Anzahl der Farbkacheln | einstellbar 0–20; Standard 2 schwarz, 3 silber, 2 blau, 1 Gefahrenzone (offiziell 2026: 1–3 schwarz, 1–4 Checkpoints, 2–6 blau, 1–2 rot) | OK |
| Gefahrenzone: rote Eingangskachel, ganz von Wänden umgeben, blockiert nichts, Start nicht darin (3.5.2, 3.5.3, 3.5.8) | `_place_zones`: Rechteck 2–3 × 2–3, ein Durchgang mit roter Kachel, Rest des Feldes bleibt zusammenhängend, Start außerhalb | OK |
| Inhalt der Gefahrenzone: Geröll ≤ 1 cm, Bodenwellen ≤ 2 cm, Treppen < 30° (3.5.4–7) | nicht vorhanden | FEHLT |
| Opfer (Smileys, Cognitive Targets, ca. 7 cm hoch, nicht an Wänden zu Sonderkacheln) (3.6) | nicht vorhanden | FEHLT |
| Rettungspakete (3.7) | nicht vorhanden | FEHLT |
| Alle Maße ±10 % (Final 4.1.1), Licht, Magnetfelder, Blitze (4.1.7) | alle Maße exakt, Sensorrauschen nur beim Ultraschall und Gyro | FEHLT |

## 2. Lauf und Regeln in der Fahrphysik

| Regel | Simulation | Status |
|---|---|---|
| 8 Minuten inklusive Kalibrierung (5.3.1) | Zeitlimit 480 s, Uhr startet bei 0:40 (die Simulation rechnet immer mit Kalibrierzeit, pessimistisch) | OK |
| Besuchte Kachel = mehr als die Hälfte des Roboters darauf (5.4.4) | Robotermitte auf der Kachel (gleichwertig bei geraden Kanten) | OK |
| LoP: schwarze Kachel betreten (5.5.1b) | gezählt (`body.lop`), der Lauf geht weiter | OK |
| LoP: blaue Kachel vor 5 s verlassen (5.5.1c) | gezählt | OK |
| LoP: Kapitän erklärt, Feld beschädigt, Berührung durch Teammitglied (5.5.1a, d, e) | nicht nachgebildet; Rückkehr zum Checkpoint nach LoP nicht nachgebildet (Roboter bleibt stehen, wo er ist) | TEIL |
| Zufallsplatzierung der Farbkacheln, erst nach Fahrtbeginn (5.3.7, 5.3.11) | Kacheln fest durch den Seed, dem Roboter unbekannt | OK |
| Punkte: Checkpoint 10, blau 30/−10, Zuverlässigkeit `SBV × 10 − LoP × 15` (5.6) | `score_2026` (dieselben Zahlen, SVI/SRD = 0) | OK |
| Punkte: Opfer, Pakete, Floating-Faktor 3, Bodenwellen, Rampen, Treppen, Fehlidentifikation (5.6) | nicht vorhanden | FEHLT |
| Exit-Bonus: Startkachel, 5 s still, Identification Light an (5.6.12) | In der Fahrphysik bewusst kein Exit-Bonus; keine Light-Nachbildung | TEIL |
| Roboter ≤ 25 cm hoch, Brücken (4.2.9, 3.2.7) | Roboterhöhe nicht modelliert | FEHLT |

## 3. Befund und Reihenfolge der Nachbesserung

Die **Grundstruktur des Feldes** (Gänge, Sackgassen, Schleifen, Foyers, Inseln, schwarz/blau/silber/rot, Gefahrenzone, Start) entspricht dem Regelwerk. Es **fehlt alles Räumliche und alles Opferbezogene**:
Rampen, Treppen, Brücken, Bodenwellen, Hindernisse, Geröll, Ebenen, Opfer, Pakete, Wandänderung vor dem Lauf, Toleranzen. Das ist auch der Grund,
warum die Simulation „alle Läufe perfekt“ lösen kann: die schwersten Teile des echten Wettkampfs sind nicht darin.

Vorschlag zur Reihenfolge (jeweils mit Test im Generator, Entscheidung beim Projektinhaber):

1. ~~Linear/Floating-Einstufung~~ ist schon da (`linear_tiles`); fehlt: die Opferpunkte daran zu koppeln (15/30 statt 5/10).
2. **Wandänderung vor dem Lauf** (`mutate`): aus einem gespeicherten Labyrinth wird je Lauf eine leicht geänderte Fassung (3.3.6), prüft die Karten- und Positionslogik.
3. **Toleranzen ±10 %** auf Wanddicke/Gangbreite/Kachelmaß je Lauf und Sensorstörungen (Lichtblitz, Boden-Höhenversatz 3 mm).
4. **Opfer** (Smileys 4 cm, Cognitive Targets 5 cm) an Wänden nach den Platzierungsregeln, mit Punkten und Fehlidentifikation, zuerst nur als Kartendaten, später mit Kamerabild.
5. **Rampen, Treppen, Bodenwellen, Brücken, Ebenen**: braucht die dritte Koordinate in Karte, Explorer und Fahrphysik (Neigung über den Beschleunigungssensor des Gyro-Boards).
6. **Exit-Bonus mit Light**: Simulation der Identification Light und der 5-s-Standzeit auf der Startkachel.

**Stand:** Die Punkte 1 bis 6 sind nicht umgesetzt. **Umgesetzt am 2026-12-01** (Auftrag des Projektinhabers): schwere und extreme Labyrinthe im Generator und **32 echte Wettkampffelder 2023–2026** als Auswahl
in der Simulation, siehe [historische_labyrinthe.md](historische_labyrinthe.md). Dort stehen auch die Ergebnisse der Fahrphysik auf diesen Feldern.

## 4. Kachelmaß 26–32 cm (Final 4.1.2): Test und Messung am Start

Skript `logs/kachelmass_test.py <Labyrinth> <Kachel> <Seed von> <bis> [Messung 0|1]`: die Simulation baut das Feld mit der Kachelgröße T, der Roboter beginnt mit 30 cm (Labyrinth „einfach“, mit Gyro, Rauschen, Schlupf, Drift, vier Seeds).

**Ohne Messung** (Stand bis 2026-12-01, der Roboter rechnet fest mit 30 cm): 32 cm 4/4, 30 cm 4/4, **28 cm 0/4**, **26 cm 2/4** Läufe fertig.

**Mit Messung am Start** (eingebaut am 2026-12-01 auf Wunsch des Projektinhabers, siehe unten): 

| Kachelgröße | fertig | Widersprüche je Lauf | Sim-Zeit | gemessenes Maß |
|---|---|---|---|---|
| 26 cm | **2 von 4** | 7,0 | 88 s | 26,0–30,0 (in zwei Läufen kam es nicht mehr zur Messung) |
| 27 cm | 4 von 4 | 0,0 | 102 s | 27,0 |
| 28 cm | **4 von 4** (vorher 0/4) | 0,0 | 101 s | 28,0 |
| 29 cm | 4 von 4 | 0,0 | 102 s | 29,0 |
| 30 cm | 4 von 4 | 0,0 | 100 s | 30,0 |
| 32 cm | 4 von 4 | 0,0 | 104 s | 32,0 |
| 34 cm | 4 von 4 | 0,8 | 112 s | 34,0 |

**Grenze bei 26 cm Raster** (Wand 2 cm → Gang 24 cm): der Drehkreis der Ecken (12,8 cm Radius, Durchmesser 25,6 cm) passt nicht in den Gang. Der Roboter streift beim Drehen auf der Stelle, auch mit richtig gemessenem Maß.
**Mehrdeutigkeit der Regel:** das Glossar der Final-Fassung nennt „Tile: ... The tile's area is the navigable space by the robot“. Meint die Regel mit 26–32 cm den **befahrbaren Gang**, ist das Raster 28–34 cm und der Gang immer mindestens 26 cm:
dann passt der Drehkreis immer (alle Werte von 27 bis 34 cm oben funktionieren). Meint sie das **Raster**, ist 26–27,6 cm nicht fahrbar. Der Roboter misst den Gang und rechnet das Raster daraus (Gang + Wanddicke 2 cm), er deckt beide Lesarten ab.

**Wie die Messung arbeitet** (`RealRobot._tile_sample`, `config.apply_tile_size`): bei jeder Wandmessung (`read_walls`) mit Wand links **und** rechts: Gang = links + rechts + (Roboterbreite − 2 · seitlicher Einbau der Sensoren),
Raster = Gang + `WALL_THICKNESS_CM`. Unabhängig davon, ob der Roboter mittig steht. Der Median der ersten drei solchen Messungen (`TILE_SAMPLES`) wird auf 26–34 cm begrenzt (`TILE_RANGE_CM`) und gilt dann für den ganzen Lauf; kleinere Abweichungen als 0,4 cm vom Startwert 30 werden nicht übernommen (Rauschen).
Dabei werden Sollabstände vorne und seitlich (`FRONT_CENTER_CM`, `SIDE_CENTER_CM`), Gangbreite und Halteraster mit umgestellt. Steht der Roboter am Start nicht zwischen zwei Wänden (offener Start, Ecke), wird bei der nächsten Wandmessung zwischen zwei Wänden gemessen (bis dahin gilt 30 cm).
Jeder neue Lauf beginnt wieder mit 30 cm (`start_clock`, `reset`, neuer Roboter). Die Webseite zeigt das gemessene Maß („Kachelgröße (gemessen)“), die Aufzeichnung hat den Rechenwert `kachel`. Aus: `TILE_AUTO = False`. Test: `tests/test_tile_size.py`.
**Ungeprüft:** Wanddicke (2 cm angenommen: eine andere Dicke verschiebt das Raster um deren Differenz), echte Sensoren (der Ultraschall hat 0,4 cm Rauschen, der Median glättet), echte Läufe.
