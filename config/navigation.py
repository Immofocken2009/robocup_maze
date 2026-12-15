"""Einstellungen: Regeln, Zeiten, Wegplanung, Kartenabgleich, Zufallslabyrinth."""

# --- Regeln (Regelwerk 2026) ---
BLUE_WAIT_S = 5.0           # auf Blau 5 s am Stück stehen (3.2.5)
TIME_LIMIT_S = 8 * 60       # 8 Minuten pro Spiel inkl. Kalibrieren (5.3.1)
CALIBRATION_TIME_S = 40.0   # so viel der 8 Minuten ist beim Start schon weg (Kalibrieren), wenn K1 zweimal gedrückt wird
START_DOUBLE_S = 1.0        # zweiter K1 höchstens so lange nach dem ersten = Start mit Kalibrierzeit (einmal K1 = ohne)
EXIT_LIGHT_S = 6.0          # am Start still stehen und Identification Light so lange an (2027 Final 5.6.12: mindestens 5 s)
EXIT_LIGHT_MODE = "dauer"   # "dauer" = Dauerlicht (so steht's im Final-Regelwerk), "blink" = 500 ms an / 500 ms aus
EXIT_SIGNAL_S = EXIT_LIGHT_S + 0.5   # Zeit, die der Heimweg fürs Exit-Licht einplant (Licht + Einschalten)
LIGHT_PERCENT = 100         # Helligkeit der BrickPi3-LED (Identification Light), 0 = aus, -1 gibt sie an die Firmware zurück
# Schneller auf bekannten Strecken: Ziel-Kachel schon besucht (Weg frei, Wände bekannt) = höheres Tempo
KNOWN_SPEED_FACTOR = 1.3    # Faktor auf DRIVE_SPEED_DPS (1.0 = aus), der Abschalt-Vorhalt wächst mit. Nur bei Gang >= STEP_TURN_GANG_CM (bei kleinem Gang hat er in der Simulation die Position verloren)
KNOWN_SPEED_AFTER_S = 0.0   # (frei) frühestens ab dieser Spielzeit
# Stufendrehung bei kleinem Gang: 90° in zwei Hälften zu 45° mit kurzem Versatz dazwischen (siehe docs/drehstrategien.md)
STEP_TURN = True                # False = immer in einem Zug drehen
STEP_TURN_GANG_CM = 27.0        # nur wenn der befahrbare Gang (Raster - Wanddicke) kleiner ist (Kachel 26-32 cm, Forum: Gang)
STEP_TURN_NUDGE_CM = 1.5        # so weit vor oder zurück zwischen den beiden Hälften (bei 45° ca. 1 cm seitlich)

# Punkte (5.6)
POINTS_CHECKPOINT = 10
POINTS_BLUE = 30            # blaue Kachel beim ersten Besuch
POINTS_BLUE_REVISIT = 10    # Abzug für jeden weiteren Besuch derselben blauen Kachel
BONUS_PER_SBV = 10          # Zuverlässigkeits- und Exit-Bonus pro blauer Kachel, die genau einmal besucht wurde
PENALTY_PER_LOP = 15        # Abzug im Zuverlässigkeitsbonus pro Lack of Progress

# --- Gefahrenzone ---
RED_MODES = ("zuletzt", "meiden", "normal")
RED_MODE = "zuletzt"        # Standard, auf der Webseite vor jedem Lauf wählbar

# --- Geschätzte Dauer der Aktionen (Sim-Zeit und Heimweg) ---
MOVE_TIME_S = 3.5           # eine Kachel vorwärts inkl. Messen (Fahrphysik: 3,2 s + Wände 0,6 s). MESSEN!
MOVE_BACK_TIME_S = MOVE_TIME_S   # eine Kachel rückwärts, wie vorwärts geschätzt (danach kein Wände-Messen, dafür kein
                            # Vorhalt am Ziel, gleiche Strecke und Tempo). MESSEN!
TURN_TIME_S = 2.0           # eine 90°-Drehung (Fahrphysik: 1,9 s). MESSEN!
BACKOFF_TIME_S = 2.0        # schwarze/rote Kachel erkannt, anhalten und zurück. MESSEN!
MOVE_MEASURE_S = 0.6        # davon Boden- und Wändemessen am Kachelende (wird bei schnellerer Fahrt nicht kürzer, Startwert für "K")
# Heimweg-Rechnung (Konzept in plan.md): Zeiten pro Aktionsart (N neue Kachel, F bekannte, K bekannte schnell, B rückwärts, T Drehung) aus dem Lauf lernen
# (Mittel und Streuung, zum Startwert geschrumpft), dazu ein Puffer der mit der Unsicherheit wächst statt pauschal 20 s
TIME_PRIOR_N = 2.0          # Gewicht vom Startwert (config) in Messungen: Erwartung = (n * Mittel + TIME_PRIOR_N * Startwert) / (n + TIME_PRIOR_N)
TIME_PRIOR_SIGMA_FRAC = 0.25    # Startstreuung einer Aktion als Anteil vom Startwert (bis genug gemessen ist)
TIME_SAFETY_Z = 1.64        # Puffer = TIME_MARGIN_S + TIME_SAFETY_Z * Streuung vom Weg (1,64 = 95 % einseitig)
TIME_MARGIN_S = 8.0         # Mindestpuffer für Unvorhergesehenes (ein Rückzug, ein Umweg), auch bei sicherer Schätzung
TIME_ALT_MAX = 12           # nächstes Ziel passt nicht mehr: so viele andere Grenzkacheln (nach Entfernung) werden noch auf "passt noch" geprüft

# --- Wegplanung (Kosten für Dijkstra, geschätzte Sekunden plus Aufschlag; Vorgabe Projektinhaber 2026-11-11) ---
PLAN_TURN_PENALTY_S = 1.0       # Drehung kostet extra Genauigkeit (Ecken streifen, Kettenschlupf)
PLAN_BACK_PENALTY_S = 1.5       # Rückwärts kostet extra, hinten ist kein Sensor
PLAN_COST_FORWARD = MOVE_TIME_S
PLAN_COST_TURN = TURN_TIME_S + PLAN_TURN_PENALTY_S      # pro 90°-Drehung
PLAN_COST_BACKWARD = MOVE_BACK_TIME_S + PLAN_BACK_PENALTY_S   # eine Kachel rückwärts (nur auf besuchte Kacheln, der Farbsensor
                                # sitzt vorne). Deutlich billiger als Wenden (2 Drehungen + vorwärts = 9,5 s), teurer als vorwärts
PLAN_COST_BLUE_REVISIT = 150.0  # bereits besuchte blaue Kachel nochmal befahren: stark meiden (in Sekunden wie die anderen Kosten)
PLAN_COST_SUSPECT = 30.0        # vorwärts über eine Kante, auf der er schon mal blockiert war: Umweg bis 30 s lohnt sich
WALL_AFTER_BLOCKED = 2          # so oft "blockiert" auf einer bekannt offenen Kante (Zielkachel besucht), dann gilt sie als Wand
LOCATE_MISMATCH = 2          # so viele bekannte Kanten einer besuchten Kachel widersprechen der Messung: Position ist verdächtig (Wandmuster-Abgleich)
LOCATE_RADIUS = 2            # nur besuchte Kacheln bis so viele Kacheln (Manhattan) von der angenommenen Position kommen in Frage
LOCATE_MIN_EDGES = 2         # die passende Kachel braucht mindestens so viele bekannte Kanten (sonst zu wenig Beleg)
RELAX_MEASURED_MAX = 3          # kein Weg mehr: eine Wand auf einer Kante, über die er gefahren ist, wird so oft (je Kante) als Messfehler wieder freigegeben
WALL_VOTE_HARD = 3              # Stimmen pro Kante: Messung Wand +1, offen -1, begrenzt auf +-3, harte Setzung (blockiert) = +-3

# --- Hindernisse (Dosen u.ä., Regel 4.4.2), Plan plaene/hindernisse_dosen.md ---
OBSTACLE_ASSIST = True              # erkennen, ausmessen, meiden, hängende Drehung melden. False = Verhalten wie vorher
OBSTACLE_DIAMETER_CM = 6.6          # angenommener Durchmesser (0,5-l-Dose); der Ultraschall kann ihn nicht messen
OBSTACLE_BAND_NEAR_CM = 7.0         # Echo vorne verdächtig ab FRONT_CENTER_CM + das (kleiner wäre auch „zu kurz gehalten“) ...
OBSTACLE_BAND_FAR_CM = 8.0          # ... bis FRONT_CENTER_CM + Kachel - das: dort kann keine Wand stehen (30 cm: 12,75 bis 27,75 cm)
OBSTACLE_SCAN_DEG = (0.0, -15.0, -30.0, 15.0, 30.0)   # Ausmessen: in diesen Richtungen vorne messen (rechts positiv)
OBSTACLE_WALL_MARGIN_CM = 4.0       # ein Echopunkt so nah an einer Wandebene kann auch die Wand sein
OBSTACLE_SAME_CM = 3.0              # Echos höchstens so viel länger als das kürzeste gehören zum selben Hindernis
OBSTACLE_SIDE_DEG = 5.0             # Richtung ab diesem Winkel: es steht an der Seitenwand dieser Seite
OBSTACLE_FLAT_CM = 2.0              # Echos benachbarter Winkel, deren Punkte höchstens so weit voraus auseinanderliegen, liegen auf einer Ebene ...
OBSTACLE_FLAT_SPAN_DEG = 30.0       # ... und über mindestens so viele Grad: eine Wand, keine Dose (der Roboter stand nur nicht mittig davor)
OBSTACLE_BACK_DEG = 1.5             # nach dem Ausmessen und Ansehen: mehr Abweichung zur Ausgangsrichtung (Gyro) wird zurückgedreht
OBSTACLE_LOOK_S = 1.2               # so lange zum Hindernis gedreht stehen (Kamerabild in der Aufzeichnung, 1 Bild/s)
OBSTACLE_LOOK_MAX_DEG = 30.0
OBSTACLE_TURN_FAIL_DEG = 20.0       # fehlt nach einer 90°-Drehung mehr als das, hing er fest (echte Läufe: nie über 2,7°)
OBSTACLE_REALIGN_DEG = 6.0          # nach dem Anstoßen: ab dieser Abweichung wieder gerade drehen, bevor gemessen wird
OBSTACLE_FREE_BACK_CM = 4.0         # so weit erst zurück, damit das Gerade-Drehen Platz hat
OBSTACLE_ECHO_OFFGRID_CM = 0.0      # >0 (erprobt: 11): Echo so weit neben dem Kachelraster nicht zum Halten nehmen, solange voraus unbekannt ist.
                                    # Aus: es ändert auch ohne Dose das Anhalten (plaene/hindernisse_dosen.md)

# --- Zufallslabyrinth ---
FIELD_SIZES_2026 = [(8, 7), (8, 8), (9, 8), (7, 8), (4, 12)]   # offizielle Felder 2026
GENERATOR_DEFAULTS = {"width": 8, "height": 7, "black": 2, "blue": 2, "silver": 3, "zones": 1, "difficulty": 0}
GENERATOR_MAX_SIZE = 16
