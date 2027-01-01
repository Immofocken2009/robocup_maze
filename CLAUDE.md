# RoboCup Junior Rescue Maze – Projektregeln

## Arbeitsregeln (vom Projektinhaber festgelegt, gelten immer)

1. **Vor jeder Änderung an Code wird der aktuelle Stand ins lokale Git committet.**
   Erst committen, dann ändern. (Lokales Repo, Branch `main`.)
   **Zusätzlich ab und zu pushen** (Vorgabe Projektinhaber 2026-11-10) nach GitHub: Remote `origin` =
   https://github.com/Immofocken2009/robocup_maze.git (öffentlich, `gh` ist als Immofocken2009 angemeldet). Gepusht wird nach
   abgeschlossenen Aufgaben (nicht nach jedem Commit), nie mit `--force`. Nicht ins Repo: `logs/` im Klartext, Passwörter, Tokens, die Schlüsseldatei.
   **Aufzeichnungen verschlüsselt ins Repo** (Vorgabe Projektinhaber 2026-12-01, siehe „Aufzeichnungen verschlüsselt ins Repo“ (programm.md)).
2. **Alle grundlegenden Regeln kommen in diese `CLAUDE.md`, die Umsetzungsentscheidungen in die passende Datei unter `docs/projekt/`** (Index unten,
   Aufteilung seit 2026-12-02). Wird etwas Neues festgelegt, wird es dort eingetragen, nicht hier; entsteht dabei ein neuer Bereich, kommt eine Zeile in den Index.
   Diese Datei bleibt klein: nur, was in jeder Sitzung gebraucht wird (Regeln, Hardware, Struktur, Befehle).
3. **Alle Strukturvorgaben kommen vom Projektinhaber.** Claude legt keine eigene
   Ordner-/Datei-/Modulstruktur fest, sondern fragt nach oder setzt die Vorgabe um.
4. **Bei umsetzungstechnischen Fragen wird immer der Projektinhaber gefragt.**
   Claude entscheidet keine technischen Ansätze (Algorithmen, Bibliotheken,
   Regelungen, Pins, ...) eigenmächtig.

5. **Modellaufteilung** (Vorgabe Projektinhaber 2026-11-11): **Fable 5.1 = Chef/Denker** (Planung, Analyse, Entscheidungen,
   Auswertung), **Sonnet 4.6 = Ausführung** (Code schreiben und ausführen, Tests, Simulationsläufe, Routine). Sub-Agenten für
   Ausführung mit `model: "sonnet"`, für Denkaufgaben mit `model: "fable"`. Das Modell der Hauptsitzung stellt der Projektinhaber
   in der App ein (Claude kann es für die eigene Sitzung nicht umstellen). Das Agent-Tool kennt nur den Namen „sonnet“, nicht die
   Version: ob dahinter genau 4.6 steckt, ist nicht prüfbar.
   **Ergänzung 2026-11-16 (Projektinhaber):** Kleine, klar abgegrenzte Änderungen dürfen von **mehreren Haiku-Agenten parallel**
   ausgeführt werden (`model: "haiku"`), je Agent eine Datei bzw. ein Modul, siehe Regel 6.

7. **Tests, Simulationen und Auswertungen mit 5 Haiku-Agenten gleichzeitig** (Vorgabe Projektinhaber 2026-11-17, damit es schneller geht): Wo es möglich ist, laufen
   Testsuite, Simulationsmatrizen (Seeds, Labyrinthe, Varianten) und Aufzeichnungsauswertungen nicht nacheinander von der Hauptsitzung, sondern aufgeteilt auf bis zu **5
   Haiku-Agenten (`model: "haiku"`) parallel** (die Testsuite verteilt `python3 -m tests.parallel` seit 2026-12-02 selbst auf alle Kerne), je Agent ein klar abgegrenzter Teil (z.B. ein Labyrinth oder eine Seed-Gruppe, ein Test-Modul). Sie führen nur aus und melden die
   Zahlen, sie ändern keinen Code (Regel 6: Agenten committen nie, ändern nur ihre Dateiliste, hier keine). Die Hauptsitzung wertet aus. Hinweis: der Pi hat 4 Kerne; laufen
   mehrere rechenintensive Läufe gleichzeitig, werden sie langsamer (die Sim-Zeit und die Ergebnisse bleiben gleich). Aufteilen lohnt sich, wenn ein Teil länger als ca. 1 Minute dauert.

8. **`CLAUDE.md` und alle dazugehörigen Dateien sind immer aktuell** (Vorgabe Projektinhaber 2026-12-02): Zu jeder Änderung an Code, Verhalten, Einstellungen, Struktur oder Messwerten gehört im
   selben Arbeitsgang die Nachführung von `CLAUDE.md` (Hardware, Projektstruktur, Befehle, Index), der passenden Datei unter `docs/projekt/`, von `docs/`, `plaene/` (Status der Arbeitspakete) und der
   Tests-/Befehlsangaben (z.B. Testzahl). Überholte Angaben werden korrigiert oder gelöscht, nicht daneben geschrieben; neue Dateien und Ordner kommen in Projektstruktur und Index; Querverweise und Links
   werden geprüft. Ein Commit mit Änderungen, die in der Doku noch nicht stehen, gilt als unfertig. Wird dabei eine Datei sehr lang, wird sie verdichtet (Wiederholungen und Messprotokolle kürzen,
   Entscheidungen, Werte und Gründe behalten).

9. **Keine temporären Dateien im Home-Verzeichnis** (Vorgabe Projektinhaber 2026-12-07): Hilfsskripte, Messergebnisse, Logs und Versuchs-Arbeitsbäume gehören nach `/tmp` (bzw. in den Scratchpad-Ordner der Sitzung), nicht nach `~` und nicht ins Projekt. Was dauerhaft gebraucht wird, kommt als richtige Datei ins Repo. Nach der Aufgabe wird aufgeräumt.

6. **Parallel arbeiten mit mehreren Agenten** (Vorgabe Projektinhaber 2026-11-16, Code dafür am 2026-11-16 aufgeteilt):
   - **Eine Datei gehört zu einem Zeitpunkt genau einem Agenten.** Die Hauptsitzung (Chef) verteilt die Aufgaben so, dass sich die
     Dateilisten nicht überschneiden, und schreibt in jeden Auftrag die erlaubten Dateien hinein („touch ONLY …“). Was ein Agent
     außerhalb seiner Liste ändert, wird verworfen (`git checkout -- Datei`).
   - **Nur die Hauptsitzung** ändert `CLAUDE.md`, `config/`, committet und pusht. Agenten committen nie.
     (Eine eigene Sitzung mit Kamera darf für ihre Versuche `config/` vorübergehend ändern, wenn `plaene/kamera_fahrverhalten/05_anleitung_kamerasession.md` es vorsieht; sie setzt es zurück und nennt es im Bericht.)
   - **Schnittstellen sind die Modulgrenzen** (siehe Projektstruktur): Lenkung in `hardware/steering.py`, Haltepunkt/Zentrieren in
     `hardware/drive_math.py`, `RealRobot` in `hardware/robot.py`; Webseite je Reiter eine JS-Datei und je API-Bereich ein
     Python-Modul in `web/`; Tests je Modul eine Datei, gemeinsame Nachbauten in `tests/fakes.py`. Wer eine Funktion in ein anderes
     Modul verschiebt, lässt den Namen am alten Ort importierbar (Re-Export mit `# noqa: F401`), damit andere Agenten nichts anpassen müssen.
   - **Jeder Agent prüft selbst:** `python3 -m pyflakes <seine Dateien>` und die Tests seines Moduls (`python3 -m unittest tests.test_xyz`);
     die Hauptsitzung lässt danach die ganze Suite laufen (`python3 -m tests.parallel`, 574 Tests, ca. 30 s auf 4 Kernen; nacheinander `python3 -m unittest discover -s tests` ca. 110 s) und bei
     Änderungen an `web/` den Browser-Test (siehe Befehle). Die Tests laufen auch ohne Pi: `brickpi3`, `lgpio`, `smbus2` werden
     optional importiert (fehlen sie, schlägt erst das Anlegen der Hardware-Objekte fehl, auf dem Pi ändert sich nichts).
   - **Nachrechnen bleibt 1:1:** Reihenfolge und Inhalt der Hardware-Aufrufe (`clock`, `motors`, `us`, `color`) und der `trace`-Aufrufe
     im Fahrcode dürfen Agenten nicht ändern, sonst lassen sich alte Aufzeichnungen nicht mehr nachrechnen (`tools/replay_run.py`).
   - **Agenten nur mit Aufträgen, die ohne Entscheidung auskommen** (Regel 4): Verschieben, Umbenennen, Tests ergänzen, einen klar
     beschriebenen Fehler beheben. Alles mit Entscheidungsbedarf bleibt bei der Hauptsitzung bzw. beim Projektinhaber.

## Hardware (Stand 2026-11-03)

- Raspberry Pi 5, Debian 13 (trixie), Python 3.13
- BrickPi3 (SPI, `/dev/spidev0.1`, belegt GPIO 7–11), Bibliothek `brickpi3` ist installiert
- Antrieb: große LEGO-Motoren am BrickPi3, **2 Ketten**, angetrieben am **vorderen Kettenende**
  (dort sitzt der Motor). Ports (geändert 2026-11-04): **B = links, C = rechts**.
  Beide am 2026-11-04 geprüft: laufen bei positiver Drehzahl rückwärts, daher `MOTOR_DIRECTION` = −1 für beide
  (danach je Kette über `hardware/motors.py` vorwärts bestätigt).
  **Strecke eingemessen 2026-11-04:** `MOTOR_DEG_PER_CM` = **18,29** (Fahrt nach Encoder mit halbem Tempo:
  1802 Encodergrad = 98,5 cm; vorher geschätzt 30). Dabei ca. **10° nach rechts gedriftet**, obwohl beide
  Encoder gleich liefen (1802 / 1801), siehe Offene Fragen.
  **Drehen eingemessen 2026-11-04:** `MOTOR_DEG_PER_90` = **345** (360° am Stück, normales Tempo, ohne Bremse:
  1430 Encodergrad, ca. 10–15° zu weit, also ca. 372°). Danach nur 2 Encodergrad ausgerollt (ca. 0,5°).
  Frühere Messungen: 297 (4 × 90° mit Langsamwerden: 1090 Grad = ca. 330°), 357 (360° am Stück mit Bremse:
  1250 Grad = ca. 315°; dabei lief links 1311, rechts 1188). Die Ketten rutschen beim Drehen also je nach
  Fahrweise sehr unterschiedlich. **Bestätigt 2026-11-04:** 360° am Stück mit 345 (1381 Encodergrad) endet genau in
  Startrichtung. Mit 4 × 90° wie im Lauf noch nicht geprüft.
  Die Strecke (`MOTOR_DEG_PER_CM`) wurde noch mit Langsamwerden vor dem Ziel eingemessen. Nachmessen.
- **Maße (gemessen 2026-11-04):** außen über alles mit überstehenden Teilen **16,5 cm lang, 19,5 cm breit**.
  Ketten mittig unter dem Roboter (Drehmitte = Mitte), **Kettenmitten 15 cm auseinander**,
  **Ketten von Achse zu Achse 10,5 cm lang** (beide gleich). Wird im Code nicht gebraucht: wie weit die Ketten
  beim Drehen rutschen, steckt im eingemessenen `MOTOR_DEG_PER_90` (ohne Rutschen wären es π/4 · 15 cm ·
  `MOTOR_DEG_PER_CM`, mit Rutschen mehr).
  „Vorderkante“ = vorderster Punkt = Vorderseite des vorderen Ultraschalls (ragt 1 cm über das Gehäuse).
  Beim Drehen auf der Stelle beschreiben die Ecken einen Kreis mit 12,8 cm Radius; bis zur Wand sind es von der
  Kachelmitte 14 cm, es bleiben also nur ca. 1,2 cm Luft (steht er nicht mittig, streift er).
- Sensoren an den GPIOs des Pi:
  - 1× RGB-Farbsensor nach unten, **vorne mittig, 1,5 cm hinter der Vorderkante, 1,5 cm über dem Boden**.
    **Bestätigt:** erkennt die Farbe einer Kachel, bevor der Roboter zur Hälfte drauf ist
    (also bevor sie als „befahren“ zählt, Regel 5.4.4). Schwarz/Rot: erkennen, anhalten, zurück.
    **TCS34725** bestätigt (I2C-Bus 1, Adresse 0x29, ID 0x44). Liefert Werte (Stand 2026-11-03).
    LED auf dem Board ist an.
  - **Gyro: MPU-6050** auf dem Board **DEBO SENS 3AXISH** (reichelt, 3-Achsen-Gyro + 3-Achsen-Beschleunigung),
    **statt des PmodGYRO** (entschieden 2026-11-03), **eingebaut und im Code umgesetzt seit 2026-12-01**
    (Umsetzung und Stand: [docs/projekt/gyro.md](docs/projekt/gyro.md)). Anschluss an I2C-Bus 1, parallel zum Farbsensor: VCC → Pin 1 (3,3 V), GND → Pin 6 oder 9,
    SCL → Pin 5 (GPIO 3), SDA → Pin 3 (GPIO 2); AD0, XDA, XCL, INT frei lassen.
    Erwartet: Adresse **0x68**, WHO_AM_I (Register 0x75) = 0x68 (Nachbau-Chips melden evtl. anderes).
    Prüfen: `i2cdetect -y -r 1` muss 0x29 (Farbsensor) und 0x68 zeigen.
  - Früher: **PmodGYRO** (Digilent) an J2, Adresse 0x69, **defekt**. Wird nicht mehr verwendet.
  - 4er-Tastermodul (GND, K1–K4): K1 = GPIO 17, K2 = GPIO 27, K3 = GPIO 22, K4 = GPIO 23.
    Schaltet gegen GND, interne Pull-ups (gedrückt = LOW). Test: `python3 -m tools.test_buttons`
    **Belegung am 2026-11-03 geprüft** (K1–K4 nacheinander gedrückt, korrekt erkannt, kein Prellen).
    **Funktion (vom Projektinhaber entschieden):** K1 = Start, K2 = Stopp, K3 = Lack of Progress, K4 = frei.
    (Hinweis auf Regel 4.2.8 – ein Taster für Start und LoP – wurde gegeben; Projektinhaber bleibt bei dieser Belegung.)
  - 3× Ultraschall **RCWL-9610A**: vorne, links, rechts. **GPIO-Modus** (Trig/Echo, wie HC-SR04),
    Versorgung **3,3 V** (Echo dann 3,3 V, kein Spannungsteiler). Pins in `config/roboter.py` (`US_PINS`):
    vorne Trig 5 / Echo 6, links Trig 26 / Echo 20, rechts Trig 19 / Echo 16.
    Datenblatt: 2,8–5,5 V, blinder Bereich ~2 cm, Messzyklus ~70 ms (GPIO), I2C-Adresse fest 0x57 (daher kein I2C).
    **Messung mit `lgpio`** (nicht `gpiozero.DistanceSensor`, das hängt ohne Echo): Sensoren nacheinander,
    Echo-Flanken mit Kernel-Zeitstempel, Timeout 50 ms = kein Echo. Test: `python3 -m tools.test_ultrasonic`
    Stand 2026-11-03: **vorne** misst (stabil ±0,5 cm), **links** geprüft (3–68 cm, folgt der Hand,
    ~2 % ohne Echo, vereinzelte Ausreißer), **rechts** geprüft (14–66 cm, ~4 % ohne Echo;
    Nahbereich < 14 cm noch nicht getestet).
    **Einbau (gemessen 2026-11-04):** vorne mittig an der Vorderkante, 7 cm hoch; links und rechts vorne,
    1 cm hinter der Vorderkante, je 2 cm von der Seitenkante nach innen, 10 cm hoch (rechts gespiegelt zu links).
    Die Seitensensoren sitzen damit 7,25 cm vor der Drehmitte (`US_SIDE_AHEAD_CM`).
    **Zuordnung am 2026-11-04 geprüft** (Hand nacheinander vor vorne, links, rechts: jeweils nur der richtige
    Sensor reagiert, über die Werte des laufenden Dienstes auf der Webseite).
- Lüfter am **Fan-Anschluss des Pi 5** (Kernel-Gerät `pwmfan`, Drehzahl lesbar in U/min).
- Kamera vorhanden, Nutzung noch offen
- Sprache: Python

## Projektstruktur (vom Projektinhaber freigegeben)

```
robocup/
├── CLAUDE.md
├── config/                # alle Einstellungen, überall als `config.NAME` benutzt (seit 2026-12-06 ein Paket statt config.py; ältere Dokus meinen mit `config.py` dieses Paket):
│   ├── __init__.py        #   fasst alles zusammen; read_settings/write_settings (Webseite), apply_tile_size (Kachelmaß); zur Laufzeit geänderte Werte (Replay, Tests) werden HIER gesetzt
│   ├── roboter.py         #   Maße, Taster, Ultraschall, Farbsensor, Motoren, Lenkung, Rückzug, Gyro, Kachelgröße (PROJECT_DIR, SETTINGS_FILE, STEER_SETTINGS)
│   ├── navigation.py      #   Regeln und Punkte, Gefahrenzone, Zeiten und Heimweg, Wegplanung, Wandmuster-Abgleich, Zufallslabyrinth
│   ├── kamera.py          #   Kamera vorne, Aufzeichnung, CAM_ASSIST
│   └── programm.py        #   Webseite, Netzwerk, Lüfter, Roboterprogramm, verschlüsselte Aufzeichnungen
├── LICENSE                # MIT-Lizenz für den eigenen Code; gilt nicht für fremde Inhalte (docs/quellen/: CC BY-NC-SA 4.0, docs/recherche/rohdaten/: fremde Felddaten)
├── main.py                # Einstieg des Roboterprogramms (systemd): RobotProgram mit Hardware-Anlegen (_init_hardware/_init_buttons bleiben hier, die Tests patchen `main.Motors` u.a.), main()
├── program/               # Roboterprogramm in Teilen (seit 2026-12-06):
│   ├── competition.py     #   competition(): der Wettkampflauf bis zum Ende, STATUS_TEXT (auch für tools/replay_run.py)
│   ├── robot_program.py   #   RobotProgram: Taster, Arbeits-Thread, Lauf, Lüfter, Gyro, Kamera starten, Beenden
│   ├── state.py           #   StateMixin: publish und state_msg (Zustand für die Webseite)
│   └── link.py            #   LinkMixin: WebSocket zur Webseite, Befehle von dort
├── call.py                # Programme aufrufen: --ultrasonicL/R/V = Ultraschall links/rechts/vorne kalibrieren,
│                          #   --rgb [farbe ...] = Farbsensor einmessen, --gyro = Gyro einmessen
├── robocup-web.service    # systemd: Webseite beim Booten starten
├── robocup-robot.service  # systemd: main.py beim Booten starten
├── robocup-network.rules  # polkit: erlaubt dem Webserver (User immo) WLAN-Verbindungen anzulegen (einmal installieren)
├── hardware/              # spricht direkt mit der Hardware
│   ├── motors.py          #   BrickPi3: fahren, drehen
│   ├── ultrasonic.py      #   3× Ultraschall
│   ├── color_sensor.py    #   Farbsensor unten
│   ├── buttons.py         #   Taster K1–K4
│   ├── fan.py             #   Lüfter am Fan-Anschluss, CPU-Temperatur
│   ├── run_log.py         #   Aufzeichnung eines Laufs (Hardware-Grenze + Rechenwerte), Lesen
│   ├── gyro.py            #   MPU-6050: Drehrate aus dem FIFO, Nullpunkt, Winkel (GyroIntegrator ohne Hardware, Gyro mit I2C)
│   ├── steering.py        #   Lenkung geradeaus (Steering, PD-Regler, fit_slope = Ausgleichsgerade fürs D) und Schrägstand-Schätzung (HeadingEstimate), ohne Hardware
│   ├── drive_math.py      #   Haltepunkt im Kachelraster (stop_distance*, stop_median, off_grid), Nachsetzen (arrival_fix/arrival_target), Stillstandswächter, centering_plan, ohne Hardware
│   ├── obstacle.py        #   Hindernisse (Dosen): Echo verdächtig?, Ausmessen durch Drehen (measure/classify), Ansehen (look_at), ohne Anlass kein Hardware-Aufruf
│   ├── motion_judge.py    #   Konsistenzprüfer MotionJudge (Befehl, Encoder, Gyro, Kamera, Ultraschall: festgefahren, dreht_nicht, ...), ohne Hardware, ohne Uhr
│   ├── vision_link.py     #   Kamera -> Prüfer: VisionLink (Abfrage `poll`, aufgezeichneter Eingang `vision.poll`), JudgeFeed (Raten und Sample für den Prüfer), nur mit CAM_ASSIST >= 1
│   └── robot.py           #   echter Roboter (RealRobot): setzt navigation/robot_interface.py um; Ausnahmen RunStopped, TimeUp, ...
│                          #   (Namen aus steering.py und drive_math.py bleiben über hardware.robot importierbar)
├── navigation/            # reine Logik, kennt keine Hardware
│   ├── maze_map.py        #   die Karte
│   ├── pathfinding.py     #   Wegplanung
│   ├── explorer.py        #   Erkundungslogik
│   ├── obstacles.py       #   Hindernisse in der Karte (Obstacle, to_map), reine Rechnung
│   └── robot_interface.py #   Schnittstelle Explorer <-> Roboter (Simulation und echter Roboter)
├── vision/                # Kamera vorne (Orientierung), seit 2026-11-18
│   ├── camera.py          #   Kamera in eigenem Prozess (picamera2), CameraFeed = Aufpasser-Thread im Roboterprogramm: Nachricht „cam“, Aufzeichnung, Neustart, `poll()` (Bewegungsproben bei CAM_ASSIST >= 1)
│   ├── egomotion.py       #   Eigenbewegung aus zwei Bildern (Verschiebung, Ausdehnung), `probe()` für den Fahrcode, nur numpy
│   ├── health.py          #   Bild-Selbstprüfung (ok, dunkel, ueberbelichtet, kein_gefuege)
│   ├── recording.py       #   CamRecorder: Rohbilder eines Laufs nach logs/<Lauf>.cam, Index als Zeilen „cam“ im Lauf-Log
│   └── analysis.py        #   Bildauswertung mit numpy (senkrechte Kanten, Linien Boden/Wand, Bodenausschnitt, Bewegung), ohne Hardware
├── simulation/            # Erkundung ohne echten Roboter testen
│   ├── sim_robot.py       #   Labyrinth (auch Hindernisse „obstacles“), Steuerung, kachelweiser Roboter (nur für die Tests)
│   ├── sim_hardware.py    #   Fahrphysik: nachgebildete Ketten, Ultraschall, Farbsensor, Sim-Uhr, SimCamera (Bewegungsproben ohne Bilder) und Fehlerinjektion (stuck, snag_on_turn, slip_back, blind)
│   ├── maze_generator.py  #   Zufallslabyrinthe nach Regelwerk 2026
│   └── mazes/             #   Testlabyrinthe als JSON
├── web/                   # Webseite (flach; seit 2026-11-16 je Reiter/Bereich eine Datei)
│   ├── server.py          #   aiohttp: Seite ausliefern, WebSocket /ws (Browser) und /robot (main.py), Start; re-exportiert die
│   │                      #   Namen der Module darunter (bestehende Importe aus web.server funktionieren weiter)
│   ├── api.py             #   gemeinsame JSON-Helfer (_json, _finite, _body)
│   ├── sim_session.py     #   SimSession (Fahrphysik-Simulation, Zustand für alle Browser), RobotRelay (Verbindung zu main.py)
│   ├── recordings.py      #   Ansicht „Aufzeichnung“: Läufe aus logs/ aufbereiten, /api/runs
│   ├── network.py         #   Reiter „Netzwerk“: WLAN über nmcli, /api/network
│   ├── settings.py        #   Reiter „Einstellungen“: Lenkwerte, /api/settings
│   ├── annotations.py     #   Reiter „Einzeichnen“: Kamerabilder aus logs/ ausliefern, Einzeichnungen speichern (data/annotationen.json), /api/annot/*
│   ├── index.html         #   lädt die Skripte in dieser Reihenfolge (gewöhnliche Skripte, kein Modulsystem):
│   ├── common.js          #   Hilfsfunktionen, Verbindung, Farben, MapCanvas, PoseAnim, setRows
│   ├── view_robot.js      #   Ansicht „Roboter“
│   ├── view_sim.js        #   Ansicht „Simulation“ (+ Tempo-Schieber)
│   ├── view_log.js        #   Ansicht „Aufzeichnung“ (Chart, logView)
│   ├── view_net.js        #   Reiter „Netzwerk“ (netApi, net)
│   ├── view_settings.js   #   Reiter „Einstellungen“ (benutzt netApi aus view_net.js)
│   ├── view_annotate.js   #   Reiter „Einzeichnen“ (Wandfuß, senkrechte Kanten, Nähte auf Kamerabilder zeichnen; benutzt netApi)
│   ├── app.js             #   nur noch Verdrahtung: VIEWS, showView, Start
│   └── style.css
├── tools/                 # Testprogramme (Motoren, Sensoren, Farbkalibrierung), calibrate_ultrasonic.py
│                          #   (Ultraschall kalibrieren), replay_run.py (Lauf nachrechnen),
│                          #   test_gyro.py (Einbaulage, Achse, Vorzeichen, Skalierung einmessen; auch `call.py --gyro`),
│                          #   dosen_sim.py (Dosen-Szenarien in der Simulation, mit/ohne Funktion vergleichen: python3 -m tools.dosen_sim),
│                          #   test_obstacle.py (echte Dose ausmessen: dreht auf der Stelle und schreibt logs/dosen_messung.txt),
│                          #   cam_experiment.py + cam_scenarios/ (Versuchswerkzeug für die Kamera-Session, Plan plaene/kamera_fahrverhalten; nie am Roboter gelaufen)
├── tests/                 # automatische Tests (unittest), je Modul eine Datei:
│                          #   fakes.py (nachgebaute Hardware und SimClock, kein Testmodul), parallel.py (alle Tests parallel starten,
│                          #   kein Testmodul), test_robot.py (RealRobot: vorwärts, Taster, test_sidestep.py = Seitenversatz,
│                          #   Einstellungen, blind), test_steering.py, test_centering.py, test_hardware.py (Motors.float,
│                          #   Kalibrierprogramme, call.py), test_run_log.py, test_recordings.py, test_network.py, test_annotations.py,
│                          #   test_vision.py, test_vision_ego.py, test_motion_judge.py, test_vision_link.py, test_sim_camera.py, test_cam_experiment.py, test_gyro.py, test_sim_hardware.py, test_explorer.py, test_pathfinding.py, test_maze_map.py, test_maze_generator.py, test_obstacles.py, test_fan.py
├── media/                 # verschlüsselte Aufzeichnungen (tools/media_crypt.py), im öffentlichen Repo, nur mit dem lokalen Schlüssel lesbar
├── plaene/                # Pläne und Ziele (Index plaene/README.md, Ziele plaene/ziele.md); je Vorhaben ein Ordner, z. B. kamera_fahrverhalten/ (Plan für die Session mit Kamera, prototypen/ = getesteter Code, nicht Teil von tests/, ergebnisse/ = Berichte)
├── docs/                  # dauerhafte Dokumentation (Regelwerk 2027, Regelprüfung der Simulation, Verbote, perfekter Lauf mit Stand, historische Labyrinthe, Recherche), Einstieg docs/README.md
│   └── projekt/           #   Umsetzungsentscheidungen nach Bereich (Index in CLAUDE.md): explorer, simulation, fahrcode, gyro, sensoren, programm, regelwerk, qualitaet, offen
├── data/                  # Kalibrierwerte (colors.json, ultrasonic.json), Einstellungen der Webseite (settings.json), Einzeichnungen (annotationen.json)
└── logs/                  # Aufzeichnungen der echten Läufe (ein Lauf = eine .jsonl.gz-Datei, nicht in Git)
```

Grundsatz: `navigation/` importiert nie etwas aus `hardware/`, damit die Logik im Simulator läuft.

## Aktuelle Phase

Nur der **Erkundungsalgorithmus** wird programmiert, mit normalem Fahren:
**keine Rampen, keine Opfer**. Getestet wird in der Simulation mit Webseiten-Ansicht.

## Umsetzungsentscheidungen (aufgeteilt in `docs/projekt/`)

Die Entscheidungen, Messungen und der Stand je Bereich stehen in eigenen Dateien. **Vor der Arbeit an einem Bereich die Datei lesen**, die Spalte „wann lesen“ sagt welche.
Änderungen am Verhalten werden dort nachgeführt (Regel 2). Querverweise („siehe …“) nennen die Datei.

| Datei | Inhalt | Wann lesen |
|---|---|---|
| [explorer.md](docs/projekt/explorer.md) | Erkundungsalgorithmus, Karte, Wegplanung, Kosten in Sekunden, Zeitschätzung und Heimweg, Wände mit Stimmen, Lack of Progress | Änderungen an `navigation/`, Zeit-/Heimwegfragen |
| [simulation.md](docs/projekt/simulation.md) | Webseiten-Simulation, Fahrphysik mit dem echten Fahrcode, Anpassung an die Wirklichkeit, Zufallslabyrinthe, Lauf-Regeln, JSON-Format | Änderungen an `simulation/`, Simulationsläufe, neue Labyrinthe |
| [fahrcode.md](docs/projekt/fahrcode.md) | `RealRobot`: Lenkung, Haltepunkt, Drehen, Zentrieren, Rückwärts, Rückzug, Wandkontakt, Encoder-Filter, Drift, Ultraschall-Ausfall | Änderungen an `hardware/robot.py`, `steering.py`, `drive_math.py` |
| [gyro.md](docs/projekt/gyro.md) | MPU-6050: Einbau, Einmessen, Nutzung beim Drehen und Geradeausfahren, Simulationsvergleich | Gyro, Drehgenauigkeit, Richtung halten |
| [sensoren.md](docs/projekt/sensoren.md) | Ultraschall- und Farbsensor-Kalibrierung und -Erkennung, Kamera vorne, ihre Aufzeichnung und die Kamera als Bewegungssinn (`CAM_ASSIST`) | Sensoren, Kalibrieren, `vision/`, `hardware/vision_link.py` |
| [programm.md](docs/projekt/programm.md) | `main.py`-Ablauf, Dienste, Taster, Lüfter, Aufzeichnung und Nachrechnen, WLAN, Akku, Webseite (Gestaltung), verschlüsselte Aufzeichnungen | `main.py`, `web/`, `hardware/run_log.py`, `tools/`, Betrieb |
| [regelwerk.md](docs/projekt/regelwerk.md) | Regelwerk 2027 (Final) und 2026: Kachelmaß, Licht, Exit, Punkte, Felder, Floating Tiles | Regelfragen, Punkte, Feldgröße |
| [qualitaet.md](docs/projekt/qualitaet.md) | Aufteilung in Module, Robustheit/Ausfallsicherheit, Durchsichten und behobene Funde, Effizienz und Sprachwahl | vor größeren Umbauten, Fehlersuche, „war das schon mal“ |
| [offen.md](docs/projekt/offen.md) | Offene Fragen und Befunde, noch umzusetzen, bekannte Stolpersteine der Hardware | vor neuen Aufgaben, bei Hardwareproblemen |

Weitere Dokumente: [docs/README.md](docs/README.md) (Regelwerk-Analyse, perfekter Lauf, Recherche), `plan.md` (Konzept der Heimweg-Rechnung). **Pläne und Ziele** (offene Vorhaben, Anleitungen für andere Sitzungen): [plaene/README.md](plaene/README.md), aktuell [Kamera für Fahrverhalten](plaene/kamera_fahrverhalten/README.md).

## Befehle (im Projektordner ausführen)

- Taster testen: `python3 -m tools.test_buttons`
- Ultraschall testen: `python3 -m tools.test_ultrasonic`
- Ultraschall kalibrieren: `python3 -m tools.calibrate_ultrasonic` (nur einer: `... links`) → `data/ultrasonic.json`,
  oder einzeln über `python3 call.py --ultrasonicL` / `--ultrasonicR` / `--ultrasonicV` (links/rechts/vorne, auch mehrere).
  **Ohne sudo starten**, sonst gehören `data/` und die Datei root und spätere Läufe können nicht speichern.
- Farbsensor kalibrieren: `python3 -m tools.calibrate_color` (nur Live-Anzeige: `--test`) → `data/colors.json`,
  oder `python3 call.py --rgb` (alle fünf Farben), `python3 call.py --rgb silber rot` (nur diese neu, die anderen bleiben).
  Ohne passende gespeicherte Kalibrierung (fehlt oder mit anderen `COLOR_*`-Einstellungen gemessen) erst `python3 call.py --rgb weiß`
  (Bezug der Helligkeit), danach jede Farbe einzeln.
  `call.py` bricht ab, solange `robocup-robot` läuft (benutzt dieselben Sensoren).
- Motoren einmessen (Roboter fährt!): `python3 -m tools.test_motors richtung|strecke|drehen`
  → Werte für `MOTOR_DIRECTION`, `MOTOR_DEG_PER_CM`, `MOTOR_DEG_PER_90` in `config/roboter.py`

- Webseite von Hand starten: `python3 -m web.server`, dann im Browser `http://<Pi-IP>:8000`
- Roboterprogramm von Hand starten: `python3 main.py` (wartet auf K1)
- Autostart einrichten (einmalig, braucht sudo):
  `sudo systemctl enable --now /home/immo/robocup/robocup-web.service /home/immo/robocup/robocup-robot.service`
- Dienste: `systemctl status robocup-robot`, Ausgaben `journalctl -u robocup-robot -f`,
  nach Codeänderungen `sudo systemctl restart robocup-robot robocup-web`
  (Läuft der Dienst, belegt er GPIO/BrickPi: vor `tools.*` oder `python3 main.py` erst `sudo systemctl stop robocup-robot`.)
- WLAN über die Webseite einrichten (einmalig, braucht sudo; danach `sudo systemctl restart robocup-web`):
  `sudo install -m 644 /home/immo/robocup/robocup-network.rules /etc/polkit-1/rules.d/50-robocup-network.rules`
  prüfen: `nmcli general permissions | grep -i "modify.system\|network-control\|wifi.scan"` muss `yes` zeigen
  rückgängig: `sudo rm /etc/polkit-1/rules.d/50-robocup-network.rules`
- Tests: `python3 -m tests.parallel` (alle Kerne, ca. 21 s; nur bestimmte Module: `python3 -m tests.parallel robot gyro`), nacheinander
  `python3 -m unittest discover -s tests` (auch ohne Pi; ein Modul: `python3 -m unittest tests.test_steering`)
- Stil/Importe prüfen: `python3 -m pyflakes *.py hardware navigation simulation web tools tests` (meldet nur die beabsichtigten
  Re-Exporte in `web/server.py`)
- Webseite nach Änderungen an `web/` prüfen: `python3 -m web.server --port 8790` starten, Seite im Browser laden, alle sechs
  Reiter anklicken, Browser-Konsole ohne `ReferenceError`/`TypeError` (ohne nmcli sind 503 von `/api/network` normal).
- Echte Dose ausmessen (Roboter dreht auf der Stelle, Dienst vorher stoppen): `python3 -m tools.test_obstacle "links an der wand, mitte"`
- Lauf nachrechnen: `python3 -m tools.replay_run` (neueste Aufzeichnung) oder `python3 -m tools.replay_run logs/<Datei>`,
  alles als Text: `--text`
