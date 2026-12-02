# Regelwerk 2027 und 2026

Wirkung der Regeln auf den Roboter: Kachelmaß, Licht, Exit, Floating Tiles, Punkte 2026. Gehört zu [CLAUDE.md](../../CLAUDE.md) (dort Regeln, Hardware, Struktur, Befehle).

## Regelwerk 2027 (gilt für den Projektinhaber, Vorgabe 2026-12-01) und Dokumentation in `docs/`

**Maßgeblich ist die Final-Fassung vom 2026-11-25** (https://junior.robocup.org/wp-content/uploads/2026/11/RCJRescueMaze2027-final.pdf), nicht der zuerst genannte Draft vom 2026-09-08. Volltext: `docs/quellen/`.
Wichtigste Folgen (Details und Stand in `docs/regelwerk_2027.md`, `docs/nicht_erlaubt_aktuell.md`, `docs/perfekter_lauf.md`, `docs/simulation_regelcheck.md`):
- **Kachel 26–32 cm je Feld** (4.1.2, 0 % Toleranz), Wände ≥ 12,5 cm, lichte Höhe 25 cm. **Der Roboter misst die Kachelgröße am Start** (entschieden 2026-12-01, Vorgabe Projektinhaber): `RealRobot._tile_sample` in `read_walls`: Gang = links + rechts + Sensorabstand
  (Roboterbreite − 2 · `US_SIDE_INSET_CM`), Raster = Gang + `WALL_THICKNESS_CM`, Median der ersten `TILE_SAMPLES` (10, seit 2026-12-02; vorher 3) Messungen zwischen zwei Wänden (`statistics.median`, bei gerader Anzahl das Mittel der beiden mittleren), begrenzt auf `TILE_RANGE_CM` (28–34 = Gang 26–32 + Wand), Übernahme ab `TILE_APPLY_MIN_DELTA_CM` (0,4);
  `config.apply_tile_size()` stellt `TILE_SIZE_CM`, `FRONT_CENTER_CM`, `SIDE_CENTER_CM`, `CORRIDOR_CM`, `CORRIDOR_MAX_CM` um (Halteraster, Lenkraster, Zentrieren lesen `config.*` beim Aufruf). Jeder Lauf beginnt wieder mit `DEFAULT_TILE_SIZE_CM` (30) (`start_clock`, `reset`, neuer Roboter),
  `TILE_AUTO = False` schaltet ab; Webseite zeigt „Kachelgröße (gemessen)“, Aufzeichnung `kachel`. Simulation (Feld mit Maß T, Roboter beginnt mit 30): **ohne Messung** 30 cm 4/4, 32 cm 4/4, 28 cm 0/4, 26 cm 2/4; **mit Messung** 27–34 cm je 4/4, 28 cm 4/4, 26 cm 2/4
  (**Forum geklärt 2026-12-01, Komitee Wiktor_L: „The tile is defined as the navigable area for the robot so the wall structures should not be considered for the width“** = 26–32 cm sind der Gang, Raster 28–34; der Drehkreis passt immer, Raster 26 gibt es nicht; Zitat nur aus Zusammenfassung der Forenseite, im Original gegenlesen, siehe `docs/drehstrategien.md`). Skript `logs/kachelmass_test.py`, Test `tests/test_tile_size.py`. **Nicht echt geprüft, Wanddicke 2 cm angenommen.**
- **Der „ein Taster“-Paragraph des Drafts ist in der Final-Fassung gestrichen**; es zählt das einfache, vorgeführte LoP-Verfahren (6.1.2, 6.4). Spannungsschalter (1.3.2), Griff (5.2.5) und die Roboterhöhe sind zu prüfen.
- **§1.4.6: generative KI muss offengelegt werden** (System nennen, kurz erklären, wie genutzt). Der Code entstand mit Claude (Commits `Co-Authored-By`): in TDP/Quellcode offenlegen; der Projektinhaber muss jede Funktion erklären können.
- **Einstellungen der Webseite dürfen im Lauf nicht mehr wirken** (nach Beginn keine Änderung an Code/Codeauswahl, 6.1.4; nur der Roboterdienst liest `data/settings.json` vor jeder Fahrt): **noch nicht geändert**, Vorschlag: bei K1 einfrieren.
- **Echte Felder und schwere Labyrinthe** (2026-12-01, siehe `docs/historische_labyrinthe.md`): 32 offizielle Wettkampffelder 2023–2026 (rescue.rcj.cloud, 38 umgewandelte Einzelebenen-Dateien in `docs/recherche/rohdaten/converted/`, 32 spielbare in
  `simulation/mazes/real/`, Webseite: Auswahl „Echte Wettkampffelder“, `SimWorld.load("real/<Name>")`, `list_real_mazes()`); Rampen/Treppen/Bodenwellen/Opfer sind in der Umwandlung nicht darstellbar (Feld `features`). Generator `generate(..., difficulty=0|1|2)`
  (`DIFFICULTY` in `simulation/maze_generator.py`, Formularfeld „Schwierigkeit“): längere Gänge, mehr Sackgassen, größere Räume mit freistehenden Wänden, schwarz/blau in Gängen, Silber weit vom Start, extrem: spiegelsymmetrisch und zwei Gefahrenzonen,
  alles regelkonform (Tests `DifficultyTest`, `RealFieldsTest`). **Die schwereren Stufen haben weniger Floating Tiles als „normal“ und die Erkundungszeit steigt nicht klar** (ehrliche Grenze, siehe Dokument).
  Fahrphysik (Gyro an, 2 Seeds je echtes Feld): 2023 18/18, 2024 14/14, 2025 15/16, 2026 15/16 fertig; erzeugte Labyrinthe 8×7 (12 Seeds): normal 10/12, schwer 11/12, extrem 10/12. Gescheitert: Positionsverlust auf großen offenen Flächen
  (`real/2025_RM2025D1_3` und `real/2026_RM2026D1_4_z0`, Seed 0), nicht der Gyro. Skripte: `logs/gyro_vergleich.py` (Ziele `real:<Jahr>`, `gen:<Stufe>`), `logs/kachelmass_test.py`. Die Felddaten haben keine ausdrückliche Lizenz (öffentlich ausgelieferte Wettkampffelder).
- Recherche mit dem Skill `deep-research` (2026-12-01): Bericht `docs/recherche/reports/Historische Rescue Maze Felder.md`; Felder 2016–2022 und nationale Wettbewerbe nicht gefunden; Regeln 2016–2026: 30 cm Kachel und Wände ≥ 15 cm, 2027 Final 26–32 cm und ≥ 12,5 cm.

- **Floating Tiles:** `MazeMap.linear_tiles()/floating_tiles()` (aus der gemessenen Karte), Strategie in `docs/floating_tiles_strategie.md` (Entwurf: Anker, wandgestützt zuerst, Opferpriorität später; nicht eingebaut).

## Regelwerk 2026: relevante Fakten (Stand vor 2027, die Zahlen der Punkte gelten 2027 unverändert)

Quelle: [RCJ Rescue Maze Rules 2026](https://junior.robocup.org/wp-content/uploads/2026/02/RCJRescueMaze2026-final.pdf)
(Stand 2026-03-29), Wettkampffelder: [rescue.rcj.cloud 2026](https://rescue.rcj.cloud/events/2026/RoboCup2026/maze/practice)

- Kachel 30 × 30 cm, Wände ≥ 15 cm hoch, 30 cm lang, auf Kachelkanten; Durchgang 28 cm (3.1, 3.3)
  → in `config.py` Wanddicke 2 cm (`WALL_THICKNESS_CM`), Sollabstände Sensor–Wand rechnen damit.
- Schwarz = Loch; „besucht“ (mehr als halber Roboter drauf) = Lack of Progress (3.2.3, 5.4.4, 5.5)
- Blau: 5 s am Stück stehen, bevor die nächste Kachel besucht wird; sonst LoP (3.2.5, 5.5)
- Silber = Checkpoint, 10 Punkte (3.2.4, 5.6.11)
- Rot = Eingang Gefahrenzone; ummauert, blockiert nichts, Start nicht darin (3.5)
- Start beliebig im Feld (3.3.5); 8 Minuten pro Spiel inkl. Kalibrieren (5.3.1)
- Punkte (ohne Opfer/Rampen/Treppen/Bodenwellen):
  - Checkpoint 10 je Kachel
  - Blaue Kachel: 30 beim ersten Besuch, −10 je weiterem Besuch derselben Kachel, min. 0 (5.6.6)
  - Zuverlässigkeitsbonus = SVI×10 + SRD×10 + SBV×10 − LoP×15, nicht negativ (5.6.7)
  - Exit-Bonus = SVI×10 + SBV×10 + SSN×5 + SRN×5, wenn am Start 10 s geblinkt (5.6.12)
  - Auslegung: SBV = Anzahl blauer Kacheln, die genau einmal besucht wurden
- Offizielle Felder 2026: 4×12 bis 9×8, ca. 44 Kacheln auf 2–3 Ebenen,
  1–4 Checkpoints, 1–3 schwarz, 2–6 blau, 1–2 rot
