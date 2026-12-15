"""Einstellungen: Roboter (Maße, Sensoren, Motoren, Lenkung, Gyro, Kachelgröße).

"""
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent.parent

# --- Spielfeld ---
TILE_SIZE_CM = 30.0

# --- Roboter-Maße (cm) ---
# außen komplett mit allem was übersteht, gemessen 2026-11-04. Ketten sitzen mittig (Drehmitte = Mitte),
# Kettenmitten 15 cm auseinander
ROBOT_LENGTH_CM = 16.5
ROBOT_WIDTH_CM = 19.5

# wo die Sensoren sitzen (Vorderkante = vorderster Punkt = Front vom vorderen Ultraschall)
US_FRONT_INSET_CM = 0.0   # vorne mittig, steht 1 cm übers Gehäuse
US_SIDE_INSET_CM = 2.0    # seitlich 2 cm von der Kante nach innen ...
US_SIDE_BACK_CM = 1.0     # ... und 1 cm hinter der Vorderkante
US_SIDE_AHEAD_CM = ROBOT_LENGTH_CM / 2 - US_SIDE_BACK_CM   # Abstand vor der Drehmitte
COLOR_INSET_CM = 1.5      # Farbsensor vorne mittig, 1,5 cm hinter der Vorderkante

# Abstand Sensor zur Wand wenn er mittig auf der Kachel steht
WALL_THICKNESS_CM = 2.0   # Regel 3.1: Gang 28 cm bei 30er Kacheln, die Wand ragt 1 cm in jede Kachel
FRONT_CENTER_CM = (TILE_SIZE_CM - WALL_THICKNESS_CM) / 2 - (ROBOT_LENGTH_CM / 2 - US_FRONT_INSET_CM)
SIDE_CENTER_CM = (TILE_SIZE_CM - WALL_THICKNESS_CM) / 2 - (ROBOT_WIDTH_CM / 2 - US_SIDE_INSET_CM)

# --- Taster (BCM-Nummern) ---
# 4er Modul (GND, K1-K4), Taster zieht den Pin auf GND, also interne Pull-ups
BUTTON_PINS = {"K1": 17, "K2": 27, "K3": 22, "K4": 23}
BUTTON_FUNCTIONS = {"start": "K1", "stop": "K2", "lop": "K3"}   # K4 ist frei

# --- Ultraschall ---
# 3x RCWL-9610A im GPIO-Modus (Trig/Echo wie beim HC-SR04), 3,3 V, BCM-Nummern
US_PINS = {
    "front": {"trigger": 5, "echo": 6},
    "left": {"trigger": 26, "echo": 20},
    "right": {"trigger": 19, "echo": 16},
}
US_MAX_DISTANCE_CM = 150.0  # weiter = nichts gemessen
US_ECHO_TIMEOUT_S = 0.05    # so lange aufs Echo warten
US_CYCLE_S = 0.08           # Pause zwischen Messungen, der Sensor braucht ~70 ms
SPEED_OF_SOUND_M_S = 343.0  # bei ca. 20 °C
GPIO_CHIP = 0               # gpiochip0 ist beim Pi 5 die GPIO-Leiste (pinctrl-rp1)
WALL_THRESHOLD_CM = 20.0    # Karte: in Kachelmitte gemessen und kleiner als das = Wand
US_READINGS = 3             # Messungen pro Sensor wenn im Stand Wände gemessen werden (Median)
US_BLIND_WARN = "Alle drei Ultraschallsensoren ohne Echo: Versorgung (3,3 V, GND) und Kabel prüfen"
US_BLIND_STOP = 2           # so oft hintereinander alle drei ohne Echo, dann stehen bleiben bis einer wieder antwortet
# Ein einzelner Sensor ist ausgefallen (Kabel, defekt). "Kein Echo" hieße sonst "keine Wand". Gilt, wenn seit seinem
# letzten Echo mindestens so viele Fahrten, 90°-Drehungen und Messungen ohne Echo waren (ein heiler Sensor sieht im
# Labyrinth fast immer eine Wand, Reichweite US_MAX_DISTANCE_CM). Dann ist die Seite unbekannt und der Explorer
# misst sie mit einem anderen Sensor nach.
US_SILENT_MOVES = 2
US_SILENT_TURNS = 1
US_SILENT_MIN = 10
US_BACK_TOL_CM = 5.0        # Sensor wieder da: 2 Echos hintereinander höchstens so weit auseinander (Störimpulse kommen einzeln)
US_MAP_MISSES = 2           # Explorer: so oft hintereinander "offen" an einer sicheren Kartenwand, obwohl die anderen Sensoren passen = Sensor ignorieren
US_CALIBRATION_FILE = PROJECT_DIR / "data" / "ultrasonic.json"   # tools/calibrate_ultrasonic.py
US_CALIBRATION_CM = (5.0, 10.0, 20.0, 40.0)  # Brett in diesen Abständen vor den Sensor halten
US_CALIBRATION_READINGS = 15                 # Messungen pro Abstand (Median)

# --- Farbsensor (TCS34725) ---
COLOR_I2C_BUS = 1
COLOR_I2C_ADDRESS = 0x29
COLOR_INTEGRATION_MS = 24.0     # Messdauer, in 2,4 ms Schritten
COLOR_RETRY_S = 1.0             # Sensor antwortet nicht: so oft neu einrichten (beim ersten Fehler gleich)
COLOR_GAIN = 60                 # 1, 4, 16 oder 60
COLOR_CALIBRATION_FILE = PROJECT_DIR / "data" / "colors.json"   # tools/calibrate_color.py
COLOR_NAMES = ("white", "black", "blue", "silver", "red")
COLOR_STOP_COUNT = 2            # so oft hintereinander schwarz/rot, dann anhalten
COLOR_CAL_SAMPLES = 20          # Messungen pro Farbe beim Einmessen
COLOR_STD_MIN = (0.02, 0.02, 0.02, 0.05)   # kleinste Streuung pro Merkmal (R, G, B, Helligkeit) beim Erkennen,
                                # sonst werden die Grenzen nach einer ruhigen Kalibrierung zu scharf
COLOR_REJECT_SIGMA = 6.0        # kleinster Abstand größer als das = Farbe unsicher (None, zählt als normaler Boden)
COLOR_MIN_SEPARATION_SIGMA = 4.0   # beim Einmessen warnen, wenn zwei Farben näher als so viele Sigma liegen

# --- Motoren (BrickPi3) ---
MOTOR_PORTS = {"left": "B", "right": "C"}   # geprüft 2026-11-04
MOTOR_DIRECTION = {"left": -1, "right": -1}  # -1 wenn die Kette bei positiver Drehzahl rückwärts läuft, geprüft 2026-11-04
MOTOR_FLOAT_CHECK_S = 0.01  # Motoren stromlos: so lange warten, dann lesen ob beide es melden
MOTOR_FLOAT_TRIES = 5       # höchstens so oft senden, einzelne Nachrichten an den BrickPi3 gehen verloren
MOTOR_RETRY_S = 1.0         # BrickPi3 antwortet nicht: Verbindung so oft neu aufbauen (bei jedem Zugriff probiert, ohne Wartezeit)
MOTOR_FAIL_RECONNECT = 3    # so viele Zugriffe hintereinander gescheitert (je mit Wiederholung) = neu verbinden
MOTOR_DEG_PER_CM = 18.29    # Encodergrad pro cm, eingemessen 2026-11-04 (1802 Grad = 98,5 cm)
MOTOR_DEG_PER_90 = 345.0    # Encodergrad pro Kette für 90° auf der Stelle, eingemessen und bestätigt 2026-11-04 (360° am Stück)
# Kettenfaktor gegen Drift, nur beim Geradeausfahren: Drehzahl rechts mal dieser Wert
# (> 1 = rechts schneller, gegen Drift nach rechts). Einmessen: python3 -m tools.test_motors drift
MOTOR_TRIM_RIGHT = 1.0
TRACK_WIDTH_CM = 15.0       # Abstand der Kettenmitten (gemessen 2026-11-04), nur fürs Einmessen vom Kettenfaktor,
                            # der Drehkreis steckt in MOTOR_DEG_PER_90
DRIFT_TEST_CM = 100.0       # Fahrstrecke beim Einmessen vom Kettenfaktor (tools.test_motors drift)

# Drehzahlen, Encodergrad und Lenkwerte am 2026-11-04 auf MOTOR_DEG_PER_CM = 18,29 umgerechnet (vorher 30 geschätzt,
# alles x 0,61). Der Roboter fährt jetzt so wie in der Simulation (ca. 13 cm/s).
# Fahren und Drehen immer mit dem Tempo bis zum Ziel, erst dort bremsen
DRIVE_SPEED_DPS = 244       # geradeaus, Grad pro Sekunde am Motor
TURN_SPEED_DPS = 183

FRONT_TRUST_CM = 100.0      # Wand vorne weiter weg als das: nur nach Encoder fahren
STALL_S = 1.0               # Ketten drehen trotz Fahrbefehl so lange nicht = blockiert
STALL_DEG = 6.0             # weniger Encoderbewegung (beide Ketten zusammen) = Stillstand
FORWARD_TOLERANCE_CM = 8.0  # Abstand vorne darf von der Kachelstrecke um höchstens so viel abweichen
FRONT_JUMP_CM = 15.0        # Abstand vorne wächst gegen die Fahrt um mehr als das: anderes Echo (Lücke), danach zählen für den Halt nur noch Werte unter FRONT_FAR_CM
FRONT_FAR_CM = 45.0         # nach einem Sprung zählen Messungen vorne darüber nicht mehr für den Haltepunkt

# PD-Regler fürs Geradeausfahren. In der Simulation mit Rauschen und Schlupf vorab eingestellt,
# auf dem echten Feld nachstellen (die Simulation kennt die Maße, nicht das echte Fahrverhalten)
STEER_KP = 6.1              # Lenkkorrektur (dps) pro cm Abweichung von der Sollposition
STEER_KD = 183.0            # Lenkkorrektur (dps) pro cm Abweichung pro cm Fahrt (Schrägstand)
STEER_D_WINDOW_CM = 4.0     # Schrägstand über so viele cm Fahrt bestimmen
STEER_ENC_K = 2.0           # ohne Seitenwand: Lenkkorrektur (dps) pro Encodergrad Unterschied (bleibt beim Umrechnen)
STEER_MAX_DPS = 73.0
STEER_SLEW_DPS_PER_CM = 24.0    # Lenkkorrektur darf sich pro cm Fahrt höchstens so viel ändern
# Einstellbar auf der Webseite (Reiter Einstellungen): Name -> (Bezeichnung, Einheit, min, max, Hilfetext).
# Die Webseite schreibt Abweichungen nach SETTINGS_FILE, der Roboter liest sie vor jeder Fahrt.
SETTINGS_FILE = PROJECT_DIR / "data" / "settings.json"
STEER_SETTINGS = {
    "STEER_KP": ("Lenkstärke (Kp)", "dps pro cm", 0.0, 40.0,
                 "Wie stark er gegenlenkt, wenn er von der Mitte zwischen den Wänden abweicht."),
    "STEER_KD": ("Dämpfung (Kd)", "dps pro cm/cm", 0.0, 800.0,
                 "Wie stark er auf Schrägstand reagiert. Zu klein: pendelt. Zu groß: zittert."),
    "STEER_MAX_DPS": ("Größte Lenkung", "dps", 5.0, 150.0,
                      "So viel schneller darf eine Kette höchstens werden, wenn er lenkt."),
    "STEER_SLEW_DPS_PER_CM": ("Lenkänderung", "dps pro cm Fahrt", 1.0, 150.0,
                              "Wie schnell sich die Lenkung ändern darf. Klein: weich, aber träge."),
}

STEER_WIDTH_JUMP_CM = 1.0       # Breiten-Check: links + rechts weicht um mehr von B ab -> Seite ignorieren
                                # (Fehlalarm macht nix, dann kurz nur an einer Wand)
STEER_STEADY_CM = 1.5           # Wand kommt zurück: 2 Messungen hintereinander höchstens so weit auseinander
STEER_GRID_MAX_CM = 2.0         # Lenken nach Kachelraster (Wand weiter als ca. 20 cm): Abweichung höchstens so viel.
                                # Ferne Wände messen ungenau (Schallkegel, Wandkanten). Läufe 2026-11-11: bis 7 cm
                                # Abweichung, einmal 25° Drehung in einer Fahrt
STEER_CONTACT_CM = 2.5          # Seitenwert so nah oder näher: Kante schleift an der Wand (Sensor sitzt 2 cm von der
                                # Kante innen). Zählt sofort ohne zweite Messung, und die Slew-Begrenzung
                                # gilt dafür nicht. Läufe 2026-11-11: 12 von 47 Fahrten
STEER_CONTACT_DIST_CM = 10.0    # Seitenwert bleibt so viele cm Fahrt durchgehend im Kontakt: hängt, zurücksetzen
STEER_CONTACT_SHARE = 0.8       # ... und in den letzten STEER_CONTACT_DIST_CM cm waren mindestens so viele Messungen der Seite (mind. 3)
                                # im Kontakt (ein Ausreißer setzt nichts zurück; Läufe 2026-11-11: zweimal bei 8,9 von 10 cm)
FRONT_STUCK_DIST_CM = 8.0       # Festfahren vorne: Abstand vorne sinkt über so viele cm Encoderstrecke ...
FRONT_STUCK_RATIO = 0.5         # ... um weniger als das Vielfache der Encoderstrecke = Ketten rutschen (echt 0,87, Lauf 2026-11-11 16:42: 9,5 von
                                # 22 cm). Zurücksetzen ohne Wegdrehen (Seite unbekannt), weiterfahren, zählt zu CONTACT_MAX_TRIES
FRONT_STOP_MEDIAN = 3           # Haltepunkt vorne = Median der Rasterwerte der letzten so vielen Messungen (ein Störimpuls, z.B. 3 cm
                                # bei 25 cm Fahrt, hat den Halt sonst gleich 5 cm zu kurz gesetzt; am 2026-11-10 gab es reihenweise Impulse mit 2,6-8 cm)
ARRIVE_FIX_MIN_CM = 3.0         # Nachsetzen am Kachelende: Abweichung vorne vom Raster mindestens so groß ...
ARRIVE_FIX_MAX_CM = 10.0        # ... und höchstens so groß (größer: wohl anderes Echo, nichts tun). Seitensensoren sitzen
                                # 7,25 cm vor der Drehmitte, bei bis zu 8 cm Überschuss messen sie sonst schon die Nachbarkachel
CONTACT_BACK_CM = 5.0           # so weit zurücksetzen wenn er schleift
CONTACT_ANGLE_DEG = 8.0         # danach so weit von der Wand wegdrehen (wie DEAD_END_ANGLE_DEG)
CONTACT_MAX_TRIES = 2           # so oft pro Fahrt zurücksetzen (2 Rückzüge = bis zu 3 Versuche), danach wie "Ketten blockiert" (zurück,
                                # als Wand melden). 1. Rückzug: CONTACT_BACK_CM zurück und CONTACT_ANGLE_DEG wegdrehen. 2. Rückzug: ganz zurück
                                # zur sicheren Stelle (Fahrtbeginn), neu messen, anders wegdrehen (Läufe 2026-11-17: dreimal gleich zurück und
                                # dieselbe Linie nochmal)
SIDESTEP_ASSIST = True          # Rutscht vorne beim 2. Rückzug, obwohl das Echo vorne weit ist (dünne Kante/Wandende, die der Ultraschall nicht sieht, Lauf 2026-12-15):
                                # nicht wieder dieselbe Linie, sondern seitlich versetzt anfahren. False = Verhalten wie vorher
SIDESTEP_FAR_ECHO_CM = 40.0     # "Echo weit": Abstand vorne an der sicheren Stelle mindestens so groß (oder kein Echo): vor ihm steht keine sichtbare Wand
SIDESTEP_CM = 3.5               # so weit seitlich versetzen (90° zur freieren Seite drehen, so weit fahren, zurückdrehen)
SIDESTEP_MIN_SIDE_CM = 12.0     # Seitenwert dieser Seite mindestens so groß (sonst kein Platz, oder Sensor ohne Echo: nicht versetzen)
RETRY_FIRST_TURN = -1           # Seite unbekannt (Rutschen vorne, kein Fortschritt): 1. Versuch dreht nach links (-1), 2. nach rechts.
                                # Die rechte Kette driftet nach rechts (MOTOR_TRIM_RIGHT noch nicht eingemessen), rechts vorne ist er hängen geblieben
FORWARD_STOP_LEAD_CM = 0.7      # Vorwärts: so viele cm vor dem Haltepunkt abschalten (Nachlauf durch Latenz + Ausrollen). Echte Läufe 2026-12-01: Ankunft im Mittel 0,6 cm zu weit vorne
                                # (Streuung 0,7), bei 21 von 39 Ankünften unter TURN_FRONT_MIN_CM, also Zentrieren vor der Drehung
PROGRESS_MIN_CM = 15.0          # Fortschrittsprüfung am Fahrtende (Abstand vorne muss sinken) erst ab so viel Encoderstrecke
STEER_PLAUSIBLE_CM = 6.0        # Seitenwert weicht mehr als das vom Kachelraster ab (Wand 5,25 + n * 30 cm): keine Rasterwand, sondern Wandende,
                                # freistehende Wand oder er steht weit neben der Mitte. Abweichung höchstens STEER_GRID_MAX_CM, also nur schwach
                                # lenken (Lauf 2026-11-17: hat eine Wand in 19 cm für die eigene gehalten und mit 71 dps reingelenkt). Nach Drehungen
                                # streut der Seitenwert 3-4 cm (sonst ca. 2). Simulation: Verwerfen statt Begrenzen gab mehr Kartenwidersprüche
ENC_JUMP_DEG = 400.0            # Encoder: Sprung zwischen zwei Lesungen größer als das = Lesefehler vom BrickPi3 (3 von 15 Läufen: 65323 statt
                                # 10966, rechts, eine Lesung). Verwerfen, der letzte gute Wert bleibt (sonst fuhr er "angekommen" nach 1486 cm)
ENC_RESYNC_AFTER = 3            # so viele passende verworfene Lesungen hintereinander: dann gilt der neue Wert (von Hand bewegt), mit
ENC_RESYNC_TOL_DEG = 20.0       # ... "passend" = untereinander höchstens so weit auseinander
STEER_SIDE_MAX_CM = 55.0        # Seitenwand weiter weg: zum Lenken zu ungenau
CORRIDOR_CM = 2 * SIDE_CENTER_CM                    # Startwert Gangbreite B = links + rechts (wird gemessen)
CORRIDOR_MAX_CM = CORRIDOR_CM + TILE_SIZE_CM / 2    # links + rechts größer = breiter Raum, die nähere Wand zählt

# Kachelgröße am Start ausmessen (Regelwerk 2027 Final 4.1.2: Kacheln 26-32 cm). Am Start steht er zwischen zwei Wänden: Gang = links + rechts + Abstand der
# Seitensensoren (Roboterbreite - 2 * Einbau nach innen), Raster = Gang + Wanddicke. Alles was vom Raster abhängt (Halteraster, Sollabstände, Gangbreite) stellt
# `apply_tile_size` um. Geklärt im Forum 2026-11 (siehe docs/regelwerk_2027.md): die 26-32 cm sind der befahrbare Gang, das Raster ist also 28-34 cm. Der Drehkreis (25,6 cm) passt immer.
TILE_AUTO = True                # Kachelgröße am Start messen, False = fest TILE_SIZE_CM
DEFAULT_TILE_SIZE_CM = 30.0     # Startwert pro Lauf (Regelwerke 2016-2026)
TILE_RANGE_CM = (28.0, 34.0)    # erlaubtes Raster = Gang 26-32 cm + Wanddicke (Komitee im Forum, Wiktor_L: "The tile is defined as the navigable area for the robot so the wall structures should not be considered for the width"), das Messergebnis wird darauf begrenzt
TILE_MEASURE_MARGIN_CM = 1.0    # eine Messung darf so weit außerhalb liegen (Rauschen), weiter weg ist es kein Gang (offener Raum, Ecke) und zählt nicht
TILE_SAMPLES = 10               # Messungen zwischen zwei Wänden (eine pro Kachel, Median), danach bleibt das Maß für den Lauf fest (vorher 3, Vorgabe Projektinhaber 2026-12-02: ca. 10)
TILE_APPLY_MIN_DELTA_CM = 0.4   # kleinere Abweichung vom jetzigen Maß wird nicht übernommen (Messrauschen)
TILE_AUTO_APPLIED = False       # intern: Roboter hat das Maß gemessen und gesetzt, der nächste fängt wieder mit DEFAULT_TILE_SIZE_CM an

# Schrägstand aus den Seitenwänden, am Kachelende geradedrehen
HEADING_MIN_SAMPLES = 4         # so viele Seitenmessungen mit zwei Wänden braucht die Schätzung mindestens
HEADING_MIN_SPAN_CM = 10.0      # verteilt über so viele cm Fahrt
# Sackgasse (Wand vorne und beide Seiten): vor dem Wenden zurücksetzen, sonst stoßen die Ecken beim Drehen an
# (Drehkreis der Ecken 12,8 cm, Wandabstand von der Kachelmitte 14 cm, also nur 1,2 cm Luft)
DEAD_END_SIDE_MIN_CM = 1.0      # seitlicher Versatz zur Mitte, ab dem er schräg zurücksetzt
DEAD_END_ANGLE_DEG = 8.0        # so weit schräg (größer: vordere Ecke stößt beim Eindrehen an die nähere Wand)
DEAD_END_MAX_BACK_CM = 12.0     # höchstens so weit schräg zurück
# Vor jeder 90°-Drehung zentrieren wenn eine Ecke anstoßen würde (Läufe 2026-11-11: vor 15 von 22 Drehungen hatte eine
# Ecke <= 0,3 cm Luft). Die Ecken schwenken auf 12,77 cm, frei ist vorne f - 4,52 cm und seitlich s - 5,02 cm
# (f/s = gemessener Sensorabstand). Dazu je 0,5 cm Reserve.
REAR_MARGIN_CM = 0.5            # Zentrieren: so viel vom (geschätzten) freien Platz hinten bleibt ungenutzt (hinten ist kein Sensor)
TURN_FRONT_MIN_CM = 5.0         # vorne näher: gerade zurück bis FRONT_CENTER_CM (höchstens DEAD_END_MAX_BACK_CM)
TURN_SIDE_MIN_CM = 5.5          # seitlich näher: schräg zurück wie in der Sackgasse, bis mittig
HEADING_FIX_MIN_DEG = 1.0       # kleinerer Schrägstand: nicht drehen
HEADING_FIX_MAX_DEG = 15.0      # höchstens so weit drehen

# Gyro MPU-6050 (I2C-Bus 1, Adresse 0x68, parallel zum Farbsensor). Misst nur die Drehrate der Hochachse, über den FIFO vom Sensor.
GYRO_ENABLED = True             # False = ohne Gyro fahren (Drehen und Schrägstand wie früher nach Encodern und Seitenwänden)
GYRO_I2C_BUS = 1
GYRO_ADDRESS = 0x68
GYRO_WHO_AM_I = (0x68, 0x70, 0x98)  # erlaubte Kennungen (Register 0x75), Nachbau-Chips melden evtl. was anderes
GYRO_AXIS = "z"                 # Hochachse (x, y, z), je nach Einbau, einmessen mit `python3 call.py --gyro`
GYRO_SIGN = -1                  # eingemessen 2026-12-01 (Drehung nach rechts gab -360,4° auf Z). Drehung nach RECHTS (Uhrzeigersinn von oben) soll positiven Winkel geben, also +1 oder -1
GYRO_SCALE = 0.997              # eingemessen 2026-12-01 (1 Umdrehung von Hand: 360,4° und 361,9°, Mittel). Faktor Soll-Winkel / Messwinkel, einmessen mit `python3 call.py --gyro` (bis ca. ±3 %)
GYRO_RATE_HZ = 200              # Abtastrate im FIFO (1000 / (1 + Teiler), ganzzahliger Teiler)
GYRO_DLPF = 3                   # Tiefpass im Sensor (0-6, 3 = 44 Hz)
GYRO_RANGE_DPS = 500            # Messbereich 250, 500, 1000 oder 2000 (500 = 65,5 pro °/s)
GYRO_STILL_SAMPLES = 40         # so viele Messungen am Stück (0,2 s) ohne Bewegung = Nullpunkt nachführen
GYRO_STILL_BAND_DPS = 2.0       # im Stand liegen die Messungen im Fenster höchstens so weit auseinander (größte - kleinste)
GYRO_BIAS_MAX_DPS = 25.0        # Nullpunkt darüber (Datenblatt: bis ±20 °/s) gilt als Fehler
GYRO_BIAS_ALPHA = 0.3           # Nullpunkt wird mit diesem Anteil zum neuen Fenster-Mittel nachgeführt
GYRO_SETTLE_SAMPLES = 20        # nach Motor aus so viele Messungen (0,2 s) abwarten, bevor Stand gilt
GYRO_STALL_S = 0.1              # so lange keine Messung im FIFO (sonst 200 pro Sekunde) = Sensor neu einrichten (z.B. nach Spannungseinbruch zurückgesetzt)
GYRO_WAKE_S = 0.05              # nach dem Neueinrichten so lange warten bis der FIFO startet (Datenblatt: Gyro braucht ca. 30 ms zum Anlaufen)
GYRO_RETRY_S = 1.0              # Gyro antwortet nicht (fehlt, Wackelkontakt): so oft neu einrichten (je Versuch 3 kurze Zugriffe, kein Warten)
GYRO_FAIL_SETUP = 20            # so viele Abfragen hintereinander ohne Antwort: ganz neu einrichten statt nur weiter abfragen
GYRO_TURN_LEAD_DEG = 1.0        # Drehen: so früh vor dem Ziel stromlos schalten (Ausrollen), wird aus den letzten Drehungen gelernt
GYRO_TURN_LEAD_MAX_DEG = 4.0
GYRO_TURN_TOL_DEG = 1.0         # Drehung darf höchstens so weit neben dem Ziel enden, sonst Nachkorrektur
GYRO_TURN_SETTLE_S = 0.12       # nach dem Abschalten so lange ausrollen lassen, dann Winkel nehmen
GYRO_TURN_RETRIES = 2           # höchstens so viele Nachkorrekturen pro Drehung
GYRO_STEER = True               # Lenkung nutzt den Gyro-Winkel (Richtung halten ohne Wand, Dämpfung in jedem Wandmodus). Simulation 2026-12-01: etwas schneller als ohne
                                # (12 Seeds, 4 Labyrinthe, alle 12/12 fertig). False = nur Drehen und Kachelende nach Gyro, Lenkung wie früher
GYRO_HOLD_K = 6.0               # Geradeaus ohne Seitenwand: Lenkkorrektur (dps) pro Grad Abweichung von der Sollrichtung
GYRO_STEER_MAX_DEG = 10.0       # Geradeaus im Gang: Winkel zur Sollrichtung ersetzt im D-Anteil (STEER_KD) die Wandsteigung, höchstens so viel
GYRO_TRIM_GAIN = 0.3            # Sollrichtung wird mit diesem Anteil zur Schätzung aus den Seitenwänden nachgezogen (Start nicht ganz gerade)
GYRO_TRIM_FIRST_GAIN = 1.0      # erste Schätzung im Lauf: Anteil, mit dem der Trimm sie übernimmt (Start stand nicht ganz gerade)
GYRO_TRIM_MAX_DEG = 8.0         # so weit darf die Sollrichtung höchstens von der Startrichtung abweichen
GYRO_FIX_MIN_DEG = 1.0          # Schrägstand am Kachelende nach Gyro: kleinerer Winkel wird nicht gedreht
GYRO_FIX_LEAD_MARGIN_DEG = 0.7  # Schrägstand am Kachelende wird erst ab Vorhalt (turn_lead) + so viel Grad korrigiert, sonst fährt die Drehung nicht los
GYRO_FIX_MAX_DEG = 15.0         # höchstens so weit drehen
GYRO_WARN_NO_DEVICE = "Gyro nicht gefunden: Drehen und Schrägstand nach Encodern und Seitenwänden (Kabel und Adresse 0x68 prüfen)"
