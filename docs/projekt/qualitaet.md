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

## Robustheit des Roboterprogramms (2026-11-16, Vorgabe Projektinhaber nach der Durchsicht)

- **Unlesbare `data/colors.json`** (kaputtes JSON, fehlende Schlüssel): `hardware/color_sensor.load_calibration` gibt wie beim
  Ultraschall eine Warnung zurück („Farbkalibrierung unlesbar …, Boden gilt als weiß“) statt eine Ausnahme zu werfen. Vorher kam
  `ColorSensor()` nie zustande und der Roboter startete nie. Ohne Kalibrierung gilt jeder Boden als weiß (`read_tile` → NORMAL).
- **Sensorfehler im Stand** (`main.RobotProgram.wait_for`): wirft `poll_sensors()` eine Ausnahme, stirbt der Arbeits-Thread nicht
  mehr; der Fehlertext steht in `error` (Webseite), wird einmal geloggt, und beim nächsten erfolgreichen Lesen wieder gelöscht.
  Die Taster funktionieren weiter.
- **Akku und Motorleistung nur Anzeige** (`main.RobotProgram.state_msg`): ein Lesefehler am BrickPi3 bricht den Lauf nicht mehr ab;
  die letzten Werte bleiben, Warnung „BrickPi3 antwortet nicht (…), Akku und Motorleistung veraltet“. Vor der ersten Messung ist der
  Akku `null` (Webseite zeigt „–“), `battery_low` dann False.
- **Beenden während Lack of Progress** (`main.RobotProgram.shutdown`): `wait_for` gibt beim Beenden „stop“ zurück, wenn „stop“ erlaubt
  ist (Warten auf K3 bzw. auf K1/K2 nach „Fertig“); der Lauf endet wie mit K2, die Aufzeichnung bekommt ihren `end`-Eintrag
  (`flow lop_wait = stop`). Beim Warten auf K1 kehrt der Arbeits-Thread nicht zurück bzw. beendet sich (`worker` prüft `closing`).
- **Aufzeichnung** (`hardware/run_log.Recorder._wrap`): Schlüsselwortargumente werden durchgereicht und als Feld `kw` mitgeschrieben
  (nur wenn vorhanden; alte Aufzeichnungen und das Nachrechnen bleiben gleich, `tools/replay_run.py` prüft `kw` nicht).
- Tests: `tests/test_robot.py` (`ProgramTest`), `tests/test_hardware.py`, `tests/test_run_log.py`.

## Durchsicht 2026-12-02 (Fehler, doppelter Code, Vereinfachungen; Branch `claude/funny-brown-kabn1j`, Grundlage `c60dda2`)

Vom Projektinhaber beauftragt („Fehler suchen, doppelten Code und Vereinfachungen, beheben“; danach „den gesamten Code, dazu Effizienz und ob eine andere Sprache
lohnt, alles in CLAUDE.md festhalten“). Zwei Durchgänge: zuerst Fahrcode, Navigation, Simulation, Python-Teil der Webseite, `main.py`, `call.py`, `config.py`, Aufzeichnung und
Nachrechnen; im zweiten Durchgang auch alle JavaScript-Dateien, `vision/` und alle Werkzeuge in `tools/`. Behoben (damals 348 Tests grün, pyflakes nur die gewollten Re-Exporte; Stand danach siehe „Funde behoben, Ausfallsicherheit“):
- **Gyro-Sollrichtung bei 90°-Drehung ohne Gyro-Wert** (`RealRobot._rotate`): lieferte das Gyro gerade `None` (eine Lesung ohne Antwort), drehte die Drehung nach
  Encoder, `heading_ref` blieb aber stehen. Sobald das Gyro wieder Werte lieferte, lag die Sollrichtung 90° daneben, und die Lenkung nach Gyro sowie das Geradedrehen am Kachelende
  zogen bis zu `GYRO_FIX_MAX_DEG` je Kachel in die alte Richtung. Jetzt dreht `heading_ref` bei `snap` auch ohne Gyro-Wert mit (nur wenn sie schon gesetzt ist).
  Test `test_snap_turn_without_gyro_value_still_turns_heading_ref`.
- **Alte Ankunftsmessung nach einem Rückzug** (`RealRobot.forward`): schlug die Fortschrittsprüfung fehl und folgte ein Rückzug, blieb deren Messung `arrived` stehen. Lag
  die nächste Ankunft unter `PROGRESS_MIN_CM` (z.B. nach dem 2. Rückzug, die Strecke beginnt bei 0), übernahm `_settle` diesen veralteten Abstand. Jetzt wird `arrived` beim
  Rückzug gelöscht und `_settle` misst neu. Aufzeichnungen, in denen genau das vorkam, rechnen sich nur noch mit dem im Kopf genannten Git-Stand nach.
- **Generator, schwarze Kacheln** (`simulation/maze_generator.generate`): bei Schwierigkeit 1/2 wurde eine Anzahl über 3 (z.B. 4) auf 3 gekürzt. Jetzt kommen die Zusatzkacheln
  nur unter 3 dazu, mehr bleibt unverändert. Test `test_more_black_than_official_is_kept`.
- **Kameratest** `test_rate_is_limited`: die nachgebaute Kamera lieferte ohne Takt, 200 Bilder waren auf schnellen Rechnern vor Ende der Wartezeit aufgebraucht (Fehlschlag
  ohne Codefehler). `FakeSource` liefert jetzt im Takt `CAM_FPS`.
- **Doppelter Code zusammengefasst** (Verhalten gleich): `maze_map.wall_follow_tiles` (Wandfolgen links/rechts für `MazeMap.linear_tiles` und `SimWorld.linear_tiles`),
  `hardware.gyro.status_of` (Statusmeldung für `Gyro` und `SimGyro`), `HeadingEstimate.degrees` nutzt `fit_slope` (bitgleich), `Explorer._execute` L/R in einem Zweig, Ende von
  `Explorer._explore` ohne doppelte Abfrage, `estimate_time` vereinfacht, `SimSession.load` rechnet die erreichbaren Kacheln nur einmal.
- **Entfernt (unbenutzt):** `RealRobot._float_state`, vier ungenutzte `l, r = self.encoders` in `forward` (reines Attribut, keine Hardware-Lesung: das Nachrechnen
  bleibt 1:1). `ColorSensor.read_floor` ist ebenfalls unbenutzt (der Fahrcode misst über `RealRobot._measure_floor`), **bleibt aber auf Wunsch des Projektinhabers**
  (kurz entfernt, am 2026-12-02 wiederhergestellt, samt `FakeColor.read_floor`).

- **Zweiter Durchgang, behoben:** Webseite `framePose` (`web/common.js`) rechnete die Bewegung während einer Fahrt mit fest 30 cm je Kachel, jetzt mit dem gemessenen
  Kachelraster aus dem Zustand (`sensors.tile_cm`, ältere Aufzeichnungen ohne den Wert: 30; nur Anzeige). `web/app.js` prüft die gespeicherte Ansicht mit `Object.hasOwn`
  (ein manipulierter Wert wie „toString“ brach den Start der Seite ab). `tools/cam_review.py sheet --events` ohne Ereignisse meldete fälschlich „Keine Kamerabilder“, die
  unbenutzte Variable `rest` ist weg. `tools/media_crypt.py upload` brach ohne `logs/` (frischer Klon) mit Traceback ab. `tools/test_ultrasonic.py` nutzt `NAMES` aus
  `hardware/ultrasonic.py` statt einer Kopie. Browser-Test (alle fünf Reiter, Simulation gestartet): keine JS-Fehler, nur die üblichen 503 von `/api/network` ohne nmcli.

Gefunden, **nicht behoben** (Entscheidung Projektinhaber, Regel 4), siehe „Offene Fragen“ (offen.md): „Fehlerfunde aus der Durchsicht am 2026-12-02“.

## Funde behoben, Ausfallsicherheit, Kamera-Prozess, Tests (2026-12-02, Vorgabe Projektinhaber)

Auftrag: die offenen Funde der Durchsicht beheben; „alles, was ausfallen kann, darf keine Kaskade auslösen und wird einzeln neu gestartet“ (für alle Sensoren, Motoren usw.);
die Kamera als eigenen Prozess; die Tests mit Simulationsuhr und parallel startbar. Commits `4b7090d` bis `01dda92` auf `claude/funny-brown-kabn1j`.
- **Positionskorrektur und Blau/Checkpoint** (`Explorer._arrived`): auch nach einer Korrektur per Wandmuster wartet er auf einer blauen Kachel und merkt sich einen
  Checkpoint (vorher übersprungen, weil `_forward` sofort neu plante). Tests `corrected_onto…` in `test_explorer`.
- **Kalibrierter Ultraschall nie negativ:** `max(0, Faktor · gemessen + Versatz)`.
- **Kachelmessung:** `TILE_SAMPLES` 3 → 10 Messungen, Median (`statistics.median`).
- **Webseite:** die Warteschlange je Browser fasst höchstens `QUEUE_MAX` (500) Nachrichten; ist sie voll oder scheitert das Senden, wird der Browser abgemeldet (Warnung
  im Log, Verbindung zu), statt dass die Schlange ohne Grenze wächst. Test `BrowserQueueTest`.
- **`tools/test_motors.py drehen`** dreht rein nach Encoder (`_rotate_encoder(90)`): kein Zentrieren, keine Stufendrehung, kein Gyro.
- **Ausfallsicherheit, Grundsatz:** Jedes Teil behandelt seine Fehler selbst, liefert einen sicheren Ersatzwert (meist None) statt einer Ausnahme und richtet sich
  gedrosselt und ohne zu warten neu ein; der Konstruktor wirft nur, wenn eine Bibliothek fehlt (oder die Einstellungen ungültig sind). Fehlertexte stehen in `fault` und
  als Warnung auf der Webseite. Wo der Fahrcode ohne den Wert nicht weiter kann, wartet er auf der Stelle (Taster und Zeitlimit wirken weiter, die Wartezeit zählt nicht
  für den Stillstandswächter: `_HoldClock`).
  - **Motoren (BrickPi3):** ein Wiederholversuch je Zugriff, nach `MOTOR_FAIL_RECONNECT` (3) Fehlern hintereinander neu verbinden (höchstens alle `MOTOR_RETRY_S`).
    `positions()` liefert dann None, `RealRobot._wait_for_motors` hält an (Trace `motoren_weg`/`motoren_zurück`, Aktion „BrickPi3 antwortet nicht, wartet“).
    Akku None: der letzte Wert bleibt.
  - **Farbsensor:** Fehler am I2C oder lauter Nullen (Sensor zurückgesetzt) → None (Boden gilt als normal), neu einrichten nach `COLOR_RETRY_S`, die erste Messung danach
    kommt erst nach der Integrationszeit (kein Warten); klare Meldung, wenn smbus2 fehlt; `tools/calibrate_color.py` überspringt fehlende Messungen.
  - **Ultraschall:** lgpio-Fehler → None (wie kein Echo), die Pins werden nach `US_RETRY_S` neu belegt, der Messtakt bleibt. Alle drei blind: er wartet (siehe
    „Ultraschall komplett ausgefallen erkennen“, Trace `ultraschall_blind`/`ultraschall_zurück`).
  - **Gyro:** FIFO-Überlauf oder keine Messungen mehr (Sensor zurückgesetzt, `GYRO_STALL_S`) → einmal `GAP`, sofortiger Neustart des FIFO (nach dem Neueinrichten erst
    nach `GYRO_WAKE_S`). Fehlt der Sensor beim Start oder antwortet er `GYRO_FAIL_SETUP` (20) Abfragen lang nicht, richtet `poll` ihn schrittweise neu ein (Kennung, Reset
    `GYRO_RESET_S`, Einstellen; Versuch alle `GYRO_RETRY_S`), danach `GAP`. `RealRobot` legt nach `GAP` die Sollrichtung neu fest, wenn die Motoren in der Lücke liefen
    (wie nach Lack of Progress, Trace `gyro_neustart`), sonst gilt sie weiter. Vorher blieb das Gyro nach einem Überlauf bis zum nächsten Lauf aus.
  - **Taster:** lassen sie sich nicht anlegen, läuft alles andere, `wait_for` versucht es alle `HARDWARE_RETRY_S` wieder (Warnung).
  - **`main.py`:** Teile einzeln anlegen, nur fehlende werden neu versucht; der Arbeits-Thread fängt jede Ausnahme (stirbt nie mehr); ein unerwarteter Fehler im Lauf
    führt bis `RUN_ERROR_RETRIES` (2) mal zu `robot.recover()` (Motoren aus, Werte der abgebrochenen Aktion verwerfen, Gyro-Sollrichtung bleibt) und `explorer.recover()`
    (Plan verwerfen, Kachel neu messen), dann geht der Lauf mit der Karte weiter; danach endet er wie vorher mit „Fehler, …“.
  - **Aufzeichnung:** lässt sich die Datei nicht anlegen, läuft der Lauf ohne Aufzeichnung (vorher starb der Arbeits-Thread); ein Schreibfehler beendet nur die
    Aufzeichnung (`RunLog.failed`, nimmt danach nichts mehr an, kein Speicher läuft voll); Warnung über `Recorder.problem()`.
  - **Kamera als eigener Prozess** (`vision/camera.py`, Start per spawn, erbt keine Threads und Sperren des Roboterprogramms): der Kindprozess nimmt auf, wertet aus, kodiert
    und schreibt die `.cam`-Datei; der Aufpasser-Thread `CameraFeed` reicht Bilder an die Webseite weiter, schreibt die Indexzeilen ins Lauf-Log und startet den Prozess neu,
    wenn er abstürzt oder `CAM_HANG_S` (10 s) schweigt (Start darf `CAM_START_S` = 20 s dauern), nach `CAM_RETRY_S`. Die Aufzeichnung hängt dann an dieselbe Datei an
    (`off` stimmt weiter), jedes Bild steht auf der Platte, bevor seine Indexzeile geschickt wird. Die `CAM_*`-Einstellungen gehen beim Start mit. Der Kindprozess ignoriert
    Strg+C, schließt bei SIGTERM sauber ab und endet, wenn das Roboterprogramm weg ist. Schnittstelle für `main.py` unverändert. **OpenCV nicht eingebaut:** die
    numpy-Auswertung braucht 1,45 ms je Bild; OpenCV wäre eine neue Bibliothek auf dem Pi ohne Gewinn, sinnvoll erst bei schwererer Bildverarbeitung (Kamera fährt mit).
- **Nachrechnen:** None-Ergebnisse (Motoren, Farbsensor) und `GAP` sind normale Rückgabewerte, werden aufgezeichnet und beim Nachrechnen wieder geliefert
  (`tools/replay_run.py`). Neue Traces: `motoren_weg`, `motoren_zurück`, `ultraschall_blind`, `ultraschall_zurück`, `gyro_neustart`. Aufzeichnungen vor diesen
  Änderungen rechnen sich nur mit dem im Kopf genannten Git-Stand nach (anderes Verhalten: Kachelmedian, Blau/Checkpoint nach Korrektur, Warten statt Abbruch).
- **Tests:** `tests/fakes.SimClock` (gehört zum `Body`; `make_robot`/`robot_for` geben sie dem Roboter): die Fahrcode-Tests warten nicht mehr in echter Zeit (`test_robot`
  36 → 1,4 s, `test_gyro` 6 → 0,01 s); Rechenzeit zählt nicht mehr als Fahrzeit, Tastendrücke kommen mit `clock.at` zur Simulationszeit. `python3 -m tests.parallel`
  verteilt die Testmethoden auf alle Kerne (langsame Module zuerst): 393 Tests in ca. 21 s, nacheinander ca. 70 s (die Kameratests starten echte Prozesse).
  Die gzip-Stufe der Aufzeichnung bleibt 6 (gemessen, lohnt nicht, siehe „Effizienz“).
- Geprüft: alle Tests grün, pyflakes ohne neue Meldungen, Browser-Test (alle fünf Reiter, Simulation gestartet) ohne JS-Fehler, `main.py` startet ohne Hardware und
  beendet sich mit Strg+C sauber (kein Kamera-Prozess bleibt übrig). **Nicht auf dem echten Roboter geprüft**, besonders: Neueinrichten des Gyros, Neuverbindung des
  BrickPi3, Kamera-Prozess mit picamera2 auf dem Pi (Startdauer, Speicher).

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
  - ~~Kamera als eigener Prozess~~ und ~~Tests mit simulierter Uhr~~: **umgesetzt** am 2026-12-02 (Vorgabe Projektinhaber), siehe „Funde behoben, Ausfallsicherheit“.
    Für aufwendigere Bildverarbeitung später OpenCV (`python3-opencv`) statt eigener numpy-Schleifen.
  - Simulationsmatrizen: schon heute auf die 4 Kerne verteilbar; PyPy könnte die reine Python-Simulation weiter beschleunigen (nicht geprüft).
  - Gemessen und **nicht lohnend:** gzip-Stufe der Aufzeichnung 6 → 1 spart ca. 0,13 s Rechenzeit je Lauf bei 22 % größeren Dateien; `orjson` statt `json` wäre eine
    neue Bibliothek für ca. 1–2 % eines Kerns; `tools/replay_run._same` per `==` zu beschleunigen würde den Vergleich lockerer machen (`1 == 1.0 == True`).
