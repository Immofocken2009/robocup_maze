# Qualität: Robustheit, Durchsichten, Effizienz

Modulaufteilung, Ausfallsicherheit, Durchsichten und Funde, Messung der Effizienz und Sprachwahl. Gehört zu [CLAUDE.md](../../CLAUDE.md) (dort Regeln, Hardware, Struktur, Befehle).

## Aufteilung in kleinere Module (2026-11-16, Vorgabe Projektinhaber)

Damit mehrere Agenten parallel ändern können, wurden die großen Dateien ohne Verhaltensänderung aufgeteilt (Code nur verschoben,
Namen am alten Ort weiter importierbar): `hardware/robot.py` (991 → 695 Zeilen) → `hardware/steering.py`, `hardware/drive_math.py`;
`web/server.py` (1039 → 161) → `web/api.py`, `web/sim_session.py`, `web/recordings.py`, `web/network.py`, `web/settings.py`;
`web/app.js` (1493 → 43) → `common.js` + je Ansicht eine `view_*.js` (alle gewöhnliche Skripte mit `"use strict"`, Reihenfolge in
`index.html`; `server.py` liefert sie über `STATIC_FILES`); `tests/test_robot.py` und `tests/test_run_log.py` → je Modul eine Datei,
gemeinsame Nachbauten in `tests/fakes.py`. Geprüft: 180 Tests unverändert grün, Seite im Browser mit allen Reitern fehlerfrei,
Simulationslauf über den WebSocket. Außerdem: `main.py` beendet sich nicht mehr bei einer ungültigen Nachricht der Webseite
(vorher unbehandelte Ausnahme im Verbindungs-Task, jetzt Warnung im Log) und berechnet die Grenzkacheln je Zustand nur einmal.

## Durchsicht und behobene Funde (2026-12-02, Vorgabe Projektinhaber)

Auftrag: „Fehler suchen, doppelten Code und Vereinfachungen, beheben“, danach den gesamten Code, die offenen Funde, Ausfallsicherheit, Kamera als eigener Prozess und
schnellere Tests. Durchgesehen: Fahrcode, Navigation, Simulation, Webseite (Python und JavaScript), `main.py`, `call.py`, `config.py`, Aufzeichnung, Nachrechnen, `vision/`,
`tools/`. Branch `claude/funny-brown-kabn1j`, Commits `4b7090d` bis `01dda92`. Noch offene Funde stehen in offen.md („Fehlerfunde aus der Durchsicht am 2026-12-02“).

**Fehler behoben (je mit Test):**
- **Gyro-Sollrichtung bei 90°-Drehung ohne Gyro-Wert** (`RealRobot._rotate`): `heading_ref` blieb stehen, danach lag die Sollrichtung 90° daneben. Jetzt dreht sie bei `snap` mit.
- **Alte Ankunftsmessung nach Rückzug** (`RealRobot.forward`): `arrived` wird beim Rückzug gelöscht, `_settle` misst neu. Betroffene Aufzeichnungen rechnen sich nur mit dem Git-Stand im Kopf nach.
- **Generator** (`maze_generator.generate`): mehr als 3 schwarze Kacheln bei Schwierigkeit 1/2 werden nicht mehr gekürzt.
- **Positionskorrektur** (`Explorer._arrived`): auch nach einer Korrektur per Wandmuster Blau-Warten und Checkpoint.
- **Ultraschall** kalibriert nie negativ (`max(0, …)`); **Kachelmessung** `TILE_SAMPLES` 3 → 10, Median.
- **Webseite:** `framePose` rechnet mit dem gemessenen `sensors.tile_cm` (nur Anzeige); gespeicherte Ansicht per `Object.hasOwn` geprüft; Warteschlange je Browser höchstens
  `QUEUE_MAX` (500), danach wird der Browser abgemeldet.
- **Werkzeuge:** `tools/test_motors.py drehen` rein nach Encoder; `cam_review.py sheet --events` ohne Ereignisse; `media_crypt.py upload` ohne `logs/`; `test_ultrasonic.py` nutzt `NAMES`.
- **Kameratest** `test_rate_is_limited`: `FakeSource` liefert im Takt `CAM_FPS` (vorher auf schnellen Rechnern Fehlschlag ohne Codefehler).

**Doppelter Code zusammengefasst / entfernt (Verhalten gleich):** `maze_map.wall_follow_tiles`, `hardware.gyro.status_of`, `HeadingEstimate.degrees` über `fit_slope`, `Explorer._execute`
(L/R ein Zweig), `estimate_time`, `SimSession.load`; entfernt `RealRobot._float_state` und vier ungenutzte `l, r = self.encoders` in `forward` (reines Attribut, Nachrechnen bleibt 1:1).
`ColorSensor.read_floor` ist unbenutzt, **bleibt aber auf Wunsch des Projektinhabers** (samt `FakeColor.read_floor`).

### Ausfallsicherheit (Grundsatz: keine Kaskade, alles wird einzeln neu eingerichtet)

Jedes Teil behandelt seine Fehler selbst, liefert einen sicheren Ersatzwert (meist None) statt einer Ausnahme und richtet sich gedrosselt und ohne zu warten neu ein; der Konstruktor
wirft nur, wenn eine Bibliothek fehlt oder die Einstellungen ungültig sind. Fehlertexte stehen in `fault` und als Warnung auf der Webseite. Wo der Fahrcode ohne den Wert nicht weiter
kann, wartet er auf der Stelle (Taster und Zeitlimit wirken weiter, die Wartezeit zählt nicht für den Stillstandswächter: `_HoldClock`).
- **Motoren (BrickPi3):** ein Wiederholversuch je Zugriff, nach `MOTOR_FAIL_RECONNECT` (3) Fehlern neu verbinden (höchstens alle `MOTOR_RETRY_S`). `positions()` liefert None,
  `RealRobot._wait_for_motors` hält an (Trace `motoren_weg`/`motoren_zurück`). Akku None: letzter Wert bleibt.
- **Farbsensor:** I2C-Fehler oder lauter Nullen → None (Boden gilt als normal), neu einrichten nach `COLOR_RETRY_S`; klare Meldung, wenn smbus2 fehlt; `tools/calibrate_color.py` überspringt fehlende Messungen.
  Unlesbare `data/colors.json`: Warnung, Boden gilt als weiß (`load_calibration`).
- **Ultraschall:** lgpio-Fehler → None (wie kein Echo), Pins nach `US_RETRY_S` neu belegt. Alle drei blind: er wartet (Trace `ultraschall_blind`/`ultraschall_zurück`, siehe fahrcode.md).
- **Gyro:** FIFO-Überlauf oder keine Messungen mehr (`GYRO_STALL_S`) → einmal `GAP`, sofortiger FIFO-Neustart. Fehlt der Sensor oder antwortet er `GYRO_FAIL_SETUP` (20) Abfragen lang
  nicht, richtet `poll` ihn schrittweise neu ein (Versuch alle `GYRO_RETRY_S`, Reset `GYRO_RESET_S`), danach `GAP`. `RealRobot` legt nach `GAP` die Sollrichtung neu fest, wenn die
  Motoren in der Lücke liefen (Trace `gyro_neustart`).
- **Taster:** lassen sie sich nicht anlegen, läuft alles andere, `wait_for` versucht es alle `HARDWARE_RETRY_S` wieder.
- **`main.py`:** Teile einzeln anlegen, nur fehlende neu versuchen; der Arbeits-Thread fängt jede Ausnahme; ein unerwarteter Fehler im Lauf führt bis `RUN_ERROR_RETRIES` (2) mal
  zu `robot.recover()` (Motoren aus, Werte der Aktion verwerfen, Gyro-Sollrichtung bleibt) und `explorer.recover()` (Plan verwerfen, Kachel neu messen), danach „Fehler, …“.
  Sensorfehler im Stand (`wait_for`) beenden den Thread nicht (Text in `error`, Taster laufen weiter). Akku/Motorleistung nur Anzeige (Warnung statt Abbruch, vor der ersten Messung `null`).
  Beenden während Lack of Progress oder „Fertig“ beendet den Lauf wie K2 (`flow lop_wait = stop`).
- **Aufzeichnung:** lässt sich die Datei nicht anlegen, läuft der Lauf ohne; ein Schreibfehler beendet nur die Aufzeichnung (`RunLog.failed`, Warnung über `Recorder.problem()`).
  `Recorder._wrap` reicht Schlüsselwortargumente durch und schreibt sie als `kw` mit (nur wenn vorhanden; `replay_run` prüft `kw` nicht).
- **Kamera als eigener Prozess** (`vision/camera.py`, per spawn, erbt keine Threads/Sperren): der Kindprozess nimmt auf, wertet aus, kodiert und schreibt die `.cam`-Datei; der Aufpasser
  `CameraFeed` reicht Bilder an die Webseite, schreibt die Indexzeilen ins Lauf-Log und startet den Prozess neu, wenn er abstürzt oder `CAM_HANG_S` (10 s) schweigt (Start darf
  `CAM_START_S` = 20 s dauern, Wiederholung nach `CAM_RETRY_S`). Die Aufzeichnung hängt dann an dieselbe Datei an, jedes Bild steht vor seiner Indexzeile auf der Platte.
  Das Kind ignoriert Strg+C, schließt bei SIGTERM sauber ab und endet mit dem Roboterprogramm. **OpenCV nicht eingebaut** (numpy 1,45 ms je Bild; neue Bibliothek ohne Gewinn).
- **Nachrechnen:** None-Ergebnisse und `GAP` sind normale Rückgabewerte (aufgezeichnet, beim Nachrechnen wieder geliefert). Neue Traces: `motoren_weg`, `motoren_zurück`,
  `ultraschall_blind`, `ultraschall_zurück`, `gyro_neustart`. Ältere Aufzeichnungen rechnen sich nur mit dem Git-Stand im Kopf nach (anderes Verhalten: Kachelmedian, Blau/Checkpoint nach Korrektur, Warten statt Abbruch).

**Tests:** `tests/fakes.SimClock` (gehört zum `Body`): Fahrcode-Tests warten nicht mehr in echter Zeit (`test_robot` 36 → 1,4 s); `python3 -m tests.parallel` verteilt die Methoden auf alle Kerne
(434 Tests ca. 17–21 s, nacheinander ca. 60–70 s; die Kameratests starten echte Prozesse). **Nicht auf dem echten Roboter geprüft:** Neueinrichten des Gyros, Neuverbindung des BrickPi3,
Kamera-Prozess mit picamera2 (Startdauer, Speicher).

## Effizienz und Programmiersprache (Messung 2026-12-02, Vorgabe Projektinhaber: „wo gibt es Gewinne, lohnt eine effizientere Sprache?“)

Gemessen im Cloud-Container (x86, 4 Kerne, Xeon 2,1 GHz); der Pi 5 ist grob 2–3-mal langsamer (Schätzung, nicht auf dem Pi gemessen).
- **Wofür der Roboter im Lauf Rechenzeit braucht** (je Sekunde Lauf, Fahrphysik-Simulation mit dem echten Fahrcode, cProfile): Fahrcode + Planung ca. 2–3 ms (unter
  0,3 % eines Kerns), Aufzeichnung ca. 6 ms (vorher 8), Kamera-Auswertung 15 Bilder/s × 1,45 ms = ca. 22 ms (vorher 4,5 ms je Bild = 67 ms, der größte Posten). Alles
  zusammen auf dem Pi geschätzt unter 10 % eines Kerns.
- **Die Laufzeit bestimmt nicht die Rechenleistung**, sondern Mechanik und Sensoren: Fahrt je Kachel ca. 3,0–3,5 s, Drehung 2,15 s, Ultraschall ca. 70 ms je Messung
  (Schallweg und Sensorzyklus), Stand je Kachel ca. 0,33 s. Schneller wird ein Lauf nur über Tempo und weniger Anhalten (Vorschläge (a)/(b) beim Gyro, „Durchfahren
  mehrerer bekannter Kacheln“), nicht über schnelleren Code. Der Ultraschall ist schon gut gebaut (Kernel-Zeitstempel über lgpio, Warten ohne Rechenlast).
- **Andere Sprache (C++, Rust, Go): lohnt sich nicht.** (1) Es gibt keinen Rechenengpass (siehe oben), der Roboter wartet fast nur auf Sensoren und Motoren.
  (2) Die Grundfunktion hängt an Python: dieselbe Fahrlogik läuft auf dem Roboter, in der Fahrphysik-Simulation, in den Tests und beim 1:1-Nachrechnen der Aufzeichnungen;
  die Bibliotheken für BrickPi3, lgpio und picamera2 sind für Python gemacht. Ein Wechsel hieße alles doppelt pflegen oder neu bauen. (3) Regelwerk 2027 §1.4.6: der
  Projektinhaber muss jede Funktion erklären können, ein zweiter Sprachstapel erschwert das. Falls je nötig, dann nur einzelne Rechenkerne über fertige Bibliotheken (z.B.
  Bildverarbeitung mit OpenCV, C++ unter der Haube), nicht das Programm. Freier-Thread-Python (3.13t/3.14t ohne GIL) würde Kamera und Fahrschleife echt parallel laufen
  lassen, ist aber experimentell (numpy/picamera2 auf dem Pi ungeprüft).
- **Umgesetzt (Ergebnis jeweils bitgleich, alt gegen neu geprüft):**
  - `vision/analysis.py`: `fit_lines` prüft alle Punktpaare des RANSAC auf einmal mit numpy (gleiche Paare, gleiche float32-Rechnung, bei Gleichstand gewinnt wie vorher das
    erste Paar), `boundary_points` alle Spalten auf einmal: 4,5 → 1,45 ms je Bild (−68 %), 3.504 Vergleiche (Szenen, Rauschen, dunkel, 6 Bildgrößen, zufällige
    Punktmengen) exakt gleich. Die Kamera läuft als Thread im selben Prozess wie die Fahrschleife, hält das GIL jetzt also viel kürzer.
  - `hardware/run_log.py`: `jsonable` mit schnellem Weg für einfache Werte (genau `float`/`int`/`str`/`bool`/`None`, keine Unterklassen wie IntEnum oder numpy-Zahlen), ein
    einmal angelegter `json.JSONEncoder` (`_ENCODER`) statt `json.dumps` je Zeile (das legte bei eigenen Einstellungen jedes Mal einen neuen Encoder an): Aufschlag der
    Aufzeichnung −24 % (2,08 → 1,59 s Rechenzeit je aufgezeichneter Fahrt „sonderboeden“), 712.587 Umwandlungen und 153.164 Zeilen einer ganzen Fahrt alt/neu identisch.
    Aufzeichnungen und Nachrechnen unverändert.
  - `simulation/sim_hardware.py`: `_dist` rechnet `_closest` eingesetzt (gleiche Reihenfolge der Rechnung), `_collides` überspringt Wände, deren Abstand zur Robotermitte
    größer ist als halbe Roboterdiagonale + `WALL_HALF` + 1 cm (`_REACH`: können keinen Umrisspunkt und mit keinem Wandende den Roboter treffen): 8 Fahrphysik-Läufe
    (4 Labyrinthe × 2 Seeds, Rauschen und Schlupf) 7,2 → 4,1 s, Endposition, Richtung, Encoder und Sim-Zeit bitgleich. Die Simulation läuft jetzt ca. 90-mal schneller als Echtzeit.
  - Testsuite seriell ca. 71 → 55 s Rechenzeit (Nachrechnen-Tests 55 → 42 s, Fahrphysik-Tests 3,7 → 2,1 s).
- **Vorschläge (nicht umgesetzt, Entscheidung Projektinhaber, Regel 4):**
  - Kamera nur auswerten, wenn das Ergebnis gebraucht wird (Zuschauer auf der Webseite oder Bild für die Aufzeichnung): heute 15 Auswertungen je Sekunde, ohne Zuschauer
    genutzt 1 (Debug) bzw. 5 (normal), `CameraFeed.detections` liest niemand. Spart auf dem Pi ca. 2 % eines Kerns. Ändert den Bewegungswert (Vergleich mit dem vorigen
    ausgewerteten statt dem vorigen Bild). Hinfällig, sobald die Kamera mitfährt (Stufe 1–4).
  - ~~Kamera als eigener Prozess~~ und ~~Tests mit simulierter Uhr~~: **umgesetzt** am 2026-12-02 (Vorgabe Projektinhaber), siehe „Ausfallsicherheit“.
    Für aufwendigere Bildverarbeitung später OpenCV (`python3-opencv`) statt eigener numpy-Schleifen.
  - Simulationsmatrizen: schon heute auf die 4 Kerne verteilbar; PyPy könnte die reine Python-Simulation weiter beschleunigen (nicht geprüft).
  - Gemessen und **nicht lohnend:** gzip-Stufe der Aufzeichnung 6 → 1 spart ca. 0,13 s Rechenzeit je Lauf bei 22 % größeren Dateien; `orjson` statt `json` wäre eine
    neue Bibliothek für ca. 1–2 % eines Kerns; `tools/replay_run._same` per `==` zu beschleunigen würde den Vergleich lockerer machen (`1 == 1.0 == True`).
