# RoboCup Junior Rescue Maze – Projektregeln

## Arbeitsregeln (vom Projektinhaber festgelegt, gelten immer)

1. **Vor jeder Änderung an Code wird der aktuelle Stand ins lokale Git committet.**
   Erst committen, dann ändern. (Lokales Repo, Branch `main`.)
   **Zusätzlich ab und zu pushen** (Vorgabe Projektinhaber 2026-11-10) nach GitHub: Remote `origin` =
   https://github.com/Immofocken2009/robocup_maze.git (öffentlich, `gh` ist als Immofocken2009 angemeldet). Gepusht wird nach
   abgeschlossenen Aufgaben (nicht nach jedem Commit), nie mit `--force`. Nicht ins Repo: `logs/` im Klartext, Passwörter, Tokens, die Schlüsseldatei.
   **Aufzeichnungen verschlüsselt ins Repo** (Vorgabe Projektinhaber 2026-12-01, siehe „Aufzeichnungen verschlüsselt ins Repo“).
2. **Alle grundlegenden Regeln und Umsetzungsentscheidungen kommen in diese `CLAUDE.md`.**
   Wird etwas Neues festgelegt, wird es hier eingetragen.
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
   ausgeführt werden (`model: "haiku"`), je Agent eine Datei bzw. ein Modul, siehe „Parallel arbeiten mit mehreren Agenten“.

7. **Tests, Simulationen und Auswertungen mit 5 Haiku-Agenten gleichzeitig** (Vorgabe Projektinhaber 2026-11-17, damit es schneller geht): Wo es möglich ist, laufen
   Testsuite, Simulationsmatrizen (Seeds, Labyrinthe, Varianten) und Aufzeichnungsauswertungen nicht nacheinander von der Hauptsitzung, sondern aufgeteilt auf bis zu **5
   Haiku-Agenten (`model: "haiku"`) parallel** (die Testsuite verteilt `python3 -m tests.parallel` seit 2026-12-02 selbst auf alle Kerne), je Agent ein klar abgegrenzter Teil (z.B. ein Labyrinth oder eine Seed-Gruppe, ein Test-Modul). Sie führen nur aus und melden die
   Zahlen, sie ändern keinen Code (Regel 6: Agenten committen nie, ändern nur ihre Dateiliste, hier keine). Die Hauptsitzung wertet aus. Hinweis: der Pi hat 4 Kerne; laufen
   mehrere rechenintensive Läufe gleichzeitig, werden sie langsamer (die Sim-Zeit und die Ergebnisse bleiben gleich). Aufteilen lohnt sich, wenn ein Teil länger als ca. 1 Minute dauert.

6. **Parallel arbeiten mit mehreren Agenten** (Vorgabe Projektinhaber 2026-11-16, Code dafür am 2026-11-16 aufgeteilt):
   - **Eine Datei gehört zu einem Zeitpunkt genau einem Agenten.** Die Hauptsitzung (Chef) verteilt die Aufgaben so, dass sich die
     Dateilisten nicht überschneiden, und schreibt in jeden Auftrag die erlaubten Dateien hinein („touch ONLY …“). Was ein Agent
     außerhalb seiner Liste ändert, wird verworfen (`git checkout -- Datei`).
   - **Nur die Hauptsitzung** ändert `CLAUDE.md`, `config.py`, committet und pusht. Agenten committen nie.
   - **Schnittstellen sind die Modulgrenzen** (siehe Projektstruktur): Lenkung in `hardware/steering.py`, Haltepunkt/Zentrieren in
     `hardware/drive_math.py`, `RealRobot` in `hardware/robot.py`; Webseite je Reiter eine JS-Datei und je API-Bereich ein
     Python-Modul in `web/`; Tests je Modul eine Datei, gemeinsame Nachbauten in `tests/fakes.py`. Wer eine Funktion in ein anderes
     Modul verschiebt, lässt den Namen am alten Ort importierbar (Re-Export mit `# noqa: F401`), damit andere Agenten nichts anpassen müssen.
   - **Jeder Agent prüft selbst:** `python3 -m pyflakes <seine Dateien>` und die Tests seines Moduls (`python3 -m unittest tests.test_xyz`);
     die Hauptsitzung lässt danach die ganze Suite laufen (`python3 -m tests.parallel`, 434 Tests, ca. 21 s auf 4 Kernen; nacheinander `python3 -m unittest discover -s tests` ca. 70 s) und bei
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
    **eingeplant statt des PmodGYRO** (entschieden 2026-11-03). **Noch nicht angeschlossen, Code noch nicht
    umgesetzt** (siehe „Gyro MPU-6050 – NOCH UMZUSETZEN“).
    Anschluss geplant an I2C-Bus 1, parallel zum Farbsensor: VCC → Pin 1 (3,3 V), GND → Pin 6 oder 9,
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
    Versorgung **3,3 V** (Echo dann 3,3 V, kein Spannungsteiler). Pins in `config.py` (`US_PINS`):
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
├── config.py              # alle Einstellungen: Pins, Maße, Schwellwerte, Zeiten
├── main.py                # Roboterprogramm: wartet auf K1, fährt den Wettkampflauf
├── call.py                # Programme aufrufen: --ultrasonicL/R/V = Ultraschall links/rechts/vorne kalibrieren,
│                          #   --rgb [farbe ...] = Farbsensor einmessen; später auch Gyro (GEPLANT)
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
│   ├── drive_math.py      #   Haltepunkt im Kachelraster (stop_distance*, stop_median), Nachsetzen (arrival_fix/arrival_target), Stillstandswächter, centering_plan, ohne Hardware
│   └── robot.py           #   echter Roboter (RealRobot): setzt navigation/robot_interface.py um; Ausnahmen RunStopped, TimeUp, ...
│                          #   (Namen aus steering.py und drive_math.py bleiben über hardware.robot importierbar)
├── navigation/            # reine Logik, kennt keine Hardware
│   ├── maze_map.py        #   die Karte
│   ├── pathfinding.py     #   Wegplanung
│   ├── explorer.py        #   Erkundungslogik
│   └── robot_interface.py #   Schnittstelle Explorer <-> Roboter (Simulation und echter Roboter)
├── vision/                # Kamera vorne (Orientierung), seit 2026-11-18
│   ├── camera.py          #   Kamera in eigenem Prozess (picamera2), CameraFeed = Aufpasser-Thread im Roboterprogramm: Nachricht „cam“, Aufzeichnung, Neustart
│   ├── recording.py       #   CamRecorder: Rohbilder eines Laufs nach logs/<Lauf>.cam, Index als Zeilen „cam“ im Lauf-Log
│   └── analysis.py        #   Bildauswertung mit numpy (senkrechte Kanten, Linien Boden/Wand, Bodenausschnitt, Bewegung), ohne Hardware
├── simulation/            # Erkundung ohne echten Roboter testen
│   ├── sim_robot.py       #   Labyrinth, Steuerung, kachelweiser Roboter (nur für die Tests)
│   ├── sim_hardware.py    #   Fahrphysik: nachgebildete Ketten, Ultraschall, Farbsensor, Sim-Uhr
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
│   ├── index.html         #   lädt die Skripte in dieser Reihenfolge (gewöhnliche Skripte, kein Modulsystem):
│   ├── common.js          #   Hilfsfunktionen, Verbindung, Farben, MapCanvas, PoseAnim, setRows
│   ├── view_robot.js      #   Ansicht „Roboter“
│   ├── view_sim.js        #   Ansicht „Simulation“ (+ Tempo-Schieber)
│   ├── view_log.js        #   Ansicht „Aufzeichnung“ (Chart, logView)
│   ├── view_net.js        #   Reiter „Netzwerk“ (netApi, net)
│   ├── view_settings.js   #   Reiter „Einstellungen“ (benutzt netApi aus view_net.js)
│   ├── app.js             #   nur noch Verdrahtung: VIEWS, showView, Start
│   └── style.css
├── tools/                 # Testprogramme (Motoren, Sensoren, Farbkalibrierung), calibrate_ultrasonic.py
│                          #   (Ultraschall kalibrieren), replay_run.py (Lauf nachrechnen),
│                          #   test_gyro.py (Einbaulage, Achse, Vorzeichen, Skalierung einmessen; auch `call.py --gyro`)
├── tests/                 # automatische Tests (unittest), je Modul eine Datei:
│                          #   fakes.py (nachgebaute Hardware und SimClock, kein Testmodul), parallel.py (alle Tests parallel starten,
│                          #   kein Testmodul), test_robot.py (RealRobot: vorwärts, Taster,
│                          #   Einstellungen, blind), test_steering.py, test_centering.py, test_hardware.py (Motors.float,
│                          #   Kalibrierprogramme, call.py), test_run_log.py, test_recordings.py, test_network.py,
│                          #   test_vision.py, test_gyro.py, test_sim_hardware.py, test_explorer.py, test_pathfinding.py, test_maze_map.py, test_maze_generator.py, test_fan.py
├── media/                 # verschlüsselte Aufzeichnungen (tools/media_crypt.py), im öffentlichen Repo, nur mit dem lokalen Schlüssel lesbar
├── docs/                  # dauerhafte Dokumentation (Regelwerk 2027, Regelprüfung der Simulation, Verbote, perfekter Lauf mit Stand, historische Labyrinthe, Recherche), Einstieg docs/README.md
├── data/                  # Kalibrierwerte (colors.json, ultrasonic.json), Einstellungen der Webseite (settings.json)
└── logs/                  # Aufzeichnungen der echten Läufe (ein Lauf = eine .jsonl.gz-Datei, nicht in Git)
```

Grundsatz: `navigation/` importiert nie etwas aus `hardware/`, damit die Logik im Simulator läuft.
Kamera später in einem eigenen Ordner (z.B. `vision/`); dafür ist noch eine Vorgabe nötig.

## Aktuelle Phase

Nur der **Erkundungsalgorithmus** wird programmiert, mit normalem Fahren:
**keine Rampen, keine Opfer**. Getestet wird in der Simulation mit Webseiten-Ansicht.

## Umsetzungsentscheidungen

### Erkundungsalgorithmus (freigegeben)

Karte und Grenzkacheln (Frontier) statt Wandfolgen.

- **Karte:** Gitter, Start = (0, 0), Startblickrichtung = „Norden“ (roboterintern).
  Pro Kachel: besucht ja/nein, Bodentyp (normal/schwarz/blau/silber).
  Pro Wand zwischen zwei Kacheln: Wand / offen / unbekannt, einmal pro Kante gespeichert.
- **Start:** Boden und Wände messen, 90° drehen, nochmal messen (kein Sensor hinten).
- **Hauptschleife:**
  1. Grenzkacheln suchen (unbesucht, über offene Wand von besuchter Kachel erreichbar)
  2. keine mehr → zurück zum Start → Ende
  3. günstigsten Weg zur nächsten Grenzkachel planen
  4. Weg abfahren
  5. auf neuer Kachel Boden und Wände messen, eintragen
- **Wegplanung:** Dijkstra über (Kachel, Blickrichtung). Kosten: geradeaus 1,
  90°-Drehung 1, blaue Kachel mit Aufschlag. Wege nur über besuchte Kacheln.
- **Rückwärtsfahren statt Wenden** (entschieden 2026-11-11, Vorgabe Projektinhaber): Zusätzliche Kante „eine Kachel rückwärts“
  (Aktion **"B"**; Blickrichtung bleibt, Position geht entgegen der Blickrichtung) mit Kosten `PLAN_COST_BACKWARD` (1,5; Wenden + vorwärts
  = 3). **Nur auf bereits besuchte Kacheln** (der Farbsensor sitzt vorne: Schwarz/Rot hinter dem Roboter würde nicht erkannt; Sackgassen-
  Rückwege sind immer besucht) und nur über eine bekannt offene Wand. Keine Obergrenze an Kacheln. Blaue Kachel rückwärts: derselbe
  Aufschlag und dieselbe Wartezeit wie vorwärts. Grund: beim Wenden auf der Stelle streifen die Ecken die Wände (nur 1,2 cm Luft), das
  kostete Orientierung; rückwärts spart außerdem ca. 4 s je Sackgasse. Schnittstelle: `RobotInterface.backward()` (gleiches Ergebnis
  wie `forward`; BLOCKED = Wand hinten, der Explorer trägt sie hinten ein und plant neu). Zeitschätzung `MOVE_BACK_TIME_S` (= `MOVE_TIME_S`,
  MESSEN). Kachelweiser `SimRobot.backward()` für die Tests. Die Sackgassen-Zentrierung beim Ankommen
  wurde am 2026-11-11 entfernt (siehe „Sackgasse“ im Abschnitt Echter Roboter).
- **Sonderfälle:**
  - Schwarz: beim Fahren Boden prüfen → stoppen, zurück, als schwarz markieren, nie wieder einplanen
  - Blau: bei jedem Befahren warten (Wartezeit laut aktuellem Regelwerk)
  - Silber: Checkpoint, Kartenstand speichern
  - Widerspruch zur Karte (z.B. Wand, wo „offen“ eingetragen): Karte korrigieren, neu planen
  - Messrauschen: Wände sind Stimmen (siehe „Wände mit Stimmen“), ein einzelner Messfehler kippt nichts
  - Zeitlimit: Heimweg-Zeit laufend schätzen, bei knapper Restzeit zum Start (Exit-Bonus)
  - Position: Kacheln per Encoder zählen, an Wänden korrigieren (Abstand vorne, mittig zwischen Seitenwänden)
- **Lack of Progress:** Der Roboter behält die **ganze Karte** (kein Zurückspringen auf den Checkpoint-Stand).
- **Modus „abgebrochen: …“ statt „fertig“** (2026-11-11): Endet die Erkundung, ohne dass der Start erreicht wurde, oder weil keine Grenzkachel
  erreichbar ist, setzt der Explorer `mode` = „abgebrochen: Start nicht erreicht (Grund)“ bzw. „abgebrochen: keine Grenzkachel erreichbar (n Ziele)“;
  Grund in `explorer.stop_reason` („Zeit knapp“ zählt nicht als Abbruch). Sonst wie bisher „fertig“. Der Text läuft über das normale Feld `mode`
  (Webseite, Aufzeichnung), nichts fragt auf „fertig“ ab.
- **Bodentyp besuchter Kacheln wird nicht überschrieben** (2026-11-11): `MazeMap.mark_detected` ändert besuchte Kacheln und Kacheln mit anderem
  bekanntem Typ nicht mehr (gibt False zurück). Der Explorer loggt „Widerspruch: ...“ und zählt `explorer.contradictions` (auch bei „Unerwartete Wand“
  an einer als offen bekannten Kante). **Folge seit 2026-11-11:** beide Nachbarkacheln des Widerspruchs kommen in `explorer.resense`
  und werden beim Wiederbesuch neu gemessen (siehe „Wände mit Stimmen“); sonst kein Abbruch, der Projektinhaber entscheidet später über mehr.
- **„Blockiert“ auf bekannt offener Kante nicht sofort Wand** (2026-11-11, Vorgabe Projektinhaber): Meldet `forward`/`backward` BLOCKED auf einer Kante,
  die als offen bekannt ist und deren Zielkachel besucht ist (er ist dort schon durchgefahren: Verkeilen, zweimal Schleifen), trägt der Explorer
  nicht gleich eine Wand ein, das könnte den einzigen Heimweg abschneiden. `MazeMap.mark_blocked(pos, d)` zählt je Kante (`blocked(pos, d)`);
  erst beim `WALL_AFTER_BLOCKED`-ten (2) Mal wird die Wand eingetragen (Log „Blockiert bei (x,y) nach N, Kante gemieden (1/2)“, beim zweiten
  Mal „Unerwartete Wand“). Bis dahin kostet die Kante in der Planung `PLAN_COST_SUSPECT` (30 s) zusätzlich für „F“, und „B“ darüber ist nicht
  erlaubt. Ein sicheres Befahren löscht den Zähler (`clear_blocked`, Ergänzung von Claude). Unbekannte Kante oder unbesuchte Zielkachel: sofort Wand
  wie bisher. Der Widerspruchszähler steigt bei jedem Mal. Nicht auf dem echten Roboter geprüft.
- **Planungskosten in Sekunden** (2026-11-11, Vorgabe Projektinhaber): Dijkstra rechnet jetzt mit geschätzten Sekunden plus Aufschlag statt mit
  dimensionslosen Zahlen: `PLAN_COST_FORWARD` = `MOVE_TIME_S` (3,5), `PLAN_COST_TURN` = `TURN_TIME_S` + `PLAN_TURN_PENALTY_S` (1,0) = 3,0,
  `PLAN_COST_BACKWARD` = `MOVE_BACK_TIME_S` + `PLAN_BACK_PENALTY_S` (1,5) = 5,0 (Wenden + vorwärts = 9,5, B bleibt deutlich billiger),
  `PLAN_COST_BLUE_REVISIT` 150 s (stark meiden), `PLAN_COST_SUSPECT` 30 s. `estimate_time` bleibt reine Zeit ohne Aufschläge. Der Block „Wegplanung“
  steht in `config.py` jetzt nach „Geschätzte Dauer der Aktionen“. Nicht auf dem echten Roboter geprüft.
- **Zeitschätzung aus dem Lauf lernen, Heimweg-Rechnung** (2026-11-11 Vorgabe Projektinhaber, **überarbeitet 2026-12-02** auf Auftrag „so genau wie möglich, keine Zeit verschwenden“; Konzept und Messung in `plan.md`):
  - **Aktionsarten** (`navigation/pathfinding.action_kinds`): `N` vorwärts auf eine neue Kachel (misst Boden und Wände), `F` auf eine besuchte, `K` auf eine besuchte im schnellen Tempo
    (`Explorer._known_fast`, dieselbe Bedingung wie beim Fahren), `B` rückwärts, `T` 90°-Drehung (mit Zentrieren), blau = `BLUE_WAIT_S` getrennt. `estimate_time(maze, pos, heading, actions, times, is_fast)` nimmt je Art die Zeit.
  - **Lernen** (`TimeModel` in `navigation/pathfinding.py`, `explorer.times`): je Art Anzahl, Mittel, Streuung (Welford) der erfolgreichen Aktionen; Erwartung = `(n · Mittel + TIME_PRIOR_N · Startwert) / (n + TIME_PRIOR_N)`
    (`TIME_PRIOR_N` 2), **kann unter `config` liegen** (vorher `max(config, Mittel)`, nie optimistischer). Startwerte: `N`/`F` = `MOVE_TIME_S`, `K` = `MOVE_TIME_S` minus Fahranteil · (1 − 1/`KNOWN_SPEED_FACTOR`) (`MOVE_MEASURE_S` 0,6 bleibt),
    `B` = `MOVE_BACK_TIME_S`, `T` = `TURN_TIME_S`. Streuung ebenso geschrumpft (`TIME_PRIOR_SIGMA_FRAC` 0,25 · Startwert). **Verlustzeit:** Aktionen ohne Erfolg (blockiert, schwarz erkannt) zählen als Zuschlag je erfolgreicher Fahrt.
  - **Test „reicht die Zeit“** (`Explorer._time_check`/`_enough_time_for`): `jetzt + hin + heim + EXIT_SIGNAL_S + Puffer <= Limit`, **Puffer = `TIME_MARGIN_S` (8 s, Mindestpuffer) + `TIME_SAFETY_Z` (1,64) · σ**, σ² = Summe der Einzelstreuungen² + je Art (Anzahl · σ/√(n + k0))²
    (zufälliger und systematischer Anteil): viele Messungen und kurze Wege geben einen kleinen Puffer. Vorher pauschal 20 s. `EXIT_SIGNAL_S` = `EXIT_LIGHT_S` + 0,5 (6,5 s, vorher 7).
  - **Entscheidungen:** (1) passt das nächste Ziel nicht, prüft `_alternative` die übrigen Grenzkacheln (nach Entfernung, höchstens `TIME_ALT_MAX` 12) und nimmt die passende mit kleinster Summe hin + heim; erst wenn keine passt „Zeit knapp“, heim.
    (2) Nachprüfung unterwegs: im Modus „erkunden“ prüft `_execute` nach jeder Aktion den Rest des Plans (log=False), passt er nicht mehr, bricht der Plan ab („Zeit wird knapp, Plan abgebrochen“), `_explore` entscheidet neu.
    (3) Kein Heimweg vom Ziel bekannt: Hinweg zurück plus Heimweg von jetzt statt „reicht“ (ist auch der unbekannt, „reicht“). Trace `zeit` hat `puffer`, `sigma`, `zuschlag`, `arten`, `gemessen` ({N,F,K,B,T}); neuer Trace `alternative`.
  - **Messung** (Fahrphysik mit Drift, Rauschen, Schlupf, Gyro, 8-Minuten-Limit, erzeugte Labyrinthe 8×7 Seeds 100–123 und 9×8 Seeds 200–211, 36 Läufe, vorher gegen nachher): ungenutzte Zeit am Ende **Median 42 → 23 s** (Mittel 54 → 39 s; der Rest sind Läufe, in denen nichts Erreichbares mehr offen ist, z.B. nur noch die Gefahrenzone),
    besuchte Kacheln 44,7 → 46,6; mit zufälligen Störungen (8 % der Fahrten +6 s) Median 41 → 31 s, 42,6 → 43,5 Kacheln. **Zu spät kommen:** 0 → 1 von 36 (ohne Störungen), 1 → 1 (mit); beide neuen Fälle sind Ereignisse auf dem Heimweg, nicht die Zeitrechnung:
    (a) eine als „normal, besucht“ geführte Kachel ist schwarz (Positionsfehler), der Roboter wiederholt denselben Plan 17-mal bis zum Zeitende (`Widerspruch: black erkannt … besucht: True`; gab es vorher auch, nur anderer Seed), (b) eine Wand auf dem Heimweg wird als blockiert gemeldet (Umweg fehlt). Mindestpuffer 12 s statt 8 s brachte keinen klaren Gewinn
    (zu spät 0 / 2 statt 1 / 1, ungenutzt +1,6 / +2,7 s), darum 8 s. Gespeichert wird nichts über Läufe hinweg. Tests: `TimeModelTest`, `ActionKindsTest` (`tests/test_pathfinding.py`), `TimeLearningTest`, `TimeDecisionTest` (`tests/test_explorer.py`). **Nicht auf dem echten Roboter geprüft** (Startwerte `MOVE_TIME_S`, `TURN_TIME_S` sind weiter nicht eingemessen).
- **Wände mit Stimmen statt einmal für immer** (2026-11-11, Vorgabe Projektinhaber, ersetzt „Wände nur beim ersten Besuch eintragen“): `MazeMap` führt je
  Kante einen Zähler (`vote_wall(pos, d, present)`: Wand +1, offen −1, begrenzt auf ±`WALL_VOTE_HARD` (3)); `wall()` = True bei > 0, False bei < 0; bei Gleichstand (0) bleibt der bisher bekannte Wert (Abweichung von der Vorgabe „None bei 0“: eine Kante, die von beiden
  Seiten widersprüchlich gemessen wird, würde sonst unbekannt und den Weg versperren; unbekannt bleibt nur, was nie gemessen wurde).
  `set_wall` ist die harte Setzung (Zähler ±3: BLOCKED-Wände, Tests). Der Explorer trägt in `_sense_walls` immer alle drei Messungen als Stimmen ein
  (auch bei bekannten Kanten); ein befahrenes `forward`/`backward` OK ist sicher offen (harte Setzung −3 statt nur einer Stimme, Abweichung von der
  Vorgabe: er ist physisch durchgefahren). Eine Gegenstimme gegen eine bekannte Kante zählt als Widerspruch, die zweite kippt sie (Log „Wand bei (x,y) nach N korrigiert: jetzt offen/Wand“).
  **Seit 2026-11-18 misst jeder Wiederbesuch bei der Ankunft die Wände und gleicht sie mit der Karte ab (siehe „Wandmuster-Abgleich“);** vorher nur Kacheln in `explorer.resense` (Menge, kostet ca. 0,7 s je Messung; Widerspruch = Gegenstimme gegen eine bekannte Kante, „Blockiert“
  auf bekannt offener Kante oder Bodentyp-Widerspruch: beide Nachbarkacheln bzw. Kachel und Ziel kommen hinein; `_sense_walls` entfernt die gemessene Kachel);
  nach Lack of Progress kommt die Checkpoint-Kachel hinein und `resume` misst sie neu. Frontier und Planung folgen automatisch. Nicht auf dem echten Roboter geprüft.
- **Später:** Rampen/Etagen (dritte Koordinate), Opfererkennung
  (pro Wand merken, ob schon abgesucht).

### Simulation

- Die Simulation wird auf einer **Webseite** angezeigt: Kacheln, Wände, Roboter usw.
- Webserver: **aiohttp** (apt: `python3-aiohttp`), liefert Seite und **WebSocket (live)** auf einem Port.
- Erreichbar **auch von anderen Geräten** im Netz (Server lauscht auf `0.0.0.0`).
- Funktionen der Seite: Start / Pause / Schritt, Geschwindigkeit, Labyrinth auswählen,
  Karte vs. Wirklichkeit (Unbekanntes ausgegraut, Grenzkacheln und geplanter Weg markiert),
  Sensorwerte.
- Bodentypen: normal, schwarz, blau, silber, rot (Eingang Gefahrenzone). Keine Rampen, keine Opfer.
- **Fahrphysik mit dem echten Fahrcode** (seit 2026-11-03): Der simulierte Roboter hat eine stufenlose
  Position und Blickrichtung und fährt mit `hardware/robot.py` (PD-Lenkung, Breiten-Wächter, Halt nach
  Abstand, Schwarz/Rot erkennen). Nur Motoren, Ultraschall, Farbsensor und Uhr sind in
  `simulation/sim_hardware.py` nachgebildet. Änderungen am Fahrcode wirken so automatisch in der Simulation.
  - Ketten: Differentialantrieb, Wandkontakt pro Kette (Ketten blockieren an Wänden).
  - Ultraschall: Schallkegel (nächster Wandpunkt im Kegel), dadurch kriecht der Wert an Wandkanten hoch wie echt.
  - **Messrauschen** (Ultraschall) und **Kettenschlupf** auf der Webseite an/aus schaltbar.
  - Sim-Uhr: `RealRobot` bekommt eine austauschbare Uhr; die Simulation läuft in Sim-Zeit (Tempo einstellbar).
  - „Schritt“ = eine Aktion des Roboters (Kachel fahren, drehen, messen, warten).
  - Die Webseite zeigt **nur noch die Fahrphysik**. Der kachelweise `SimRobot` bleibt nur für die
    automatischen Tests (schnell, viele Zufallsläufe).
- **8-Minuten-Zeitlimit mit Sim-Zeit:** Jede Aktion kostet eine geschätzte Zeit (Werte in `config.py`),
  der Roboter fährt rechtzeitig heim.
- Testlabyrinthe als **JSON**: `width`, `height`, `start`, `tiles` mit `x`, `y`, `walls`, `floor`
  (Format siehe unten).
- Tests mit **unittest** (Standardbibliothek).
- Kachelweiser `SimRobot` (Tests): eine Aktion = eine Kachel bzw. eine 90°-Drehung, Ultraschall =
  Abstand von der Sensorposition (Robotermaße in `config.py`) bis zur nächsten Wand.
- **Fahrphysik an die Wirklichkeit angepasst** (2026-11-10, Vorgabe Projektinhaber, nach den Aufzeichnungen 15:04, 15:06, 15:08;
  Werte in `simulation/sim_hardware.py`, Messung jeweils im Kommentar). Alle Schlupf-Werte gelten nur mit „Kettenschlupf“ an:
  - **Ausrollen** nach „stromlos“: `MOTOR_TAU_FLOAT_S` = 0,012 s (echt 2–4 Encodergrad, vorher 9 = Simulation übertrieb);
    Hochlaufen `MOTOR_TAU_S` 0,05 s passt (gemessen ca. 0,055).
  - **Ultraschall:** Rauschen beim Fahren 0,4 cm (gemessen 0,42), im Stand `US_NOISE_STILL_CM` 0,03 (gemessen 0,01–0,03),
    Ausfälle `US_DROPOUT` 0,3 % (gemessen 0–0,7 %, vorher 3 %).
  - **Weg:** `DRIVE_SLIP` 12 %: beim Fahren mit normalem Tempo sinkt der Abstand vorne nur um das 0,87-fache der Encoderstrecke
    (in 4 Aufzeichnungen je 0,855–0,88). `MOTOR_DEG_PER_CM` wurde mit halbem Tempo eingemessen. **Echt wohl ca. 20,8 statt
    18,29 Encodergrad/cm bei normalem Tempo** (Nachmessen, dann alle dps-Werte umrechnen, siehe Regel oben). Wirkt nur bei
    Halt nach Encoder (ohne Wand in Reichweite), sonst gilt der Abstand vorne.
  - **Drift:** `DRIFT_BIAS` 4,3 % (rechte Kette macht weniger Weg; 10° auf 98,5 cm bei gleichen Encodern). Die Lenkung hält in
    den Aufzeichnungen im Mittel 6,4° je Kachel dagegen (Streuung 4,5), in der Simulation 4–6°.
  - **Ecke streift beim Drehen:** dreht er auf der Stelle und eine Ecke drückt in die Wand, rutschen die Ketten durch
    (Encoder zählen, er dreht nicht), `CORNER_SOFT_CM` 0,03; nur grob abgestimmt (siehe Kommentar), nicht gemessen.
  - **Folge:** mit diesen Werten erkundet er in der Simulation nur 3 von 6 (Labyrinth „einfach“) bzw. 1 von 6 („sonderboeden“)
    Läufen komplett und endet am Start; er verliert die Orientierung („Unerwartete Wand“, kein Weg zum Start). Ohne
    `DRIFT_BIAS` klappt alles. `test_noise_and_slip` läuft deshalb ohne Drift. Siehe Offene Fragen.
- Alle Browser sehen dieselbe Simulation (gemeinsamer Zustand auf dem Server).
- **Kappenprüfung am Wandende** (2026-11-11): `SimBody._collides` prüft das Wandende nicht mehr als Punkt im Roboterrechteck, sondern als runde Kappe
  (Radius `WALL_HALF`): Abstand Wandspitze–Rechteck kleiner als `WALL_HALF` (minus `soft`) = Kollision. Test `CollisionTest`.
- **Anzeige springt bei großen Sprüngen** (2026-11-11): `PoseAnim.set` in `web/app.js` interpoliert nicht, wenn sich die Pose um mehr als 3 cm oder 15°
  ändert, sondern springt direkt (sonst schneidet das Bild bei hohem Tempo durch Wände).

### Echter Roboter (freigegeben 2026-11-03)

- **Bibliotheken:** `brickpi3` (Motoren), `smbus2` (Farbsensor), `lgpio` (Ultraschall), `gpiozero` (Taster).
- **Drehzahlen beim Einmessen umrechnen** (entschieden 2026-11-04): Ändert sich `MOTOR_DEG_PER_CM`, werden alle
  Werte in `config.py`, die in Drehzahl (dps) oder Encodergrad angegeben sind, mit demselben Faktor umgerechnet
  (Fahr-/Drehtempo, `STALL_DEG`, `STEER_KP/KD/MAX/SLEW`, Schätzung `MOTOR_DEG_PER_90`;
  `STEER_ENC_K` bleibt). So fährt der Roboter körperlich wie in der Simulation eingestellt (ca. 13 cm/s).
- **Kein Langsamwerden vor dem Ziel** (entschieden 2026-11-04, Vorgabe Projektinhaber): Fahren und Drehen immer mit
  normalem Tempo (`DRIVE_SPEED_DPS`, `TURN_SPEED_DPS`) bis zum Ziel, dann Motoren stromlos (ausrollen).
  (Vorher: letzte 5 cm bzw. letzte Encodergrad einer Drehung langsam.) Nach jeder Aktion hält er weiterhin an.
- **Nirgends bremsen, außer der Projektinhaber sagt es** (entschieden 2026-11-04): statt `motors.stop()` (aktive
  Bremse) immer `motors.float()` (stromlos, rollt aus), auch bei K2/K3, Zeitende, schwarz/rot erkannt, blockiert,
  Warten und in `tools/test_motors.py`. `Motors.stop()` bleibt nur für den Fall, dass er es anordnet.
- **Abschalten sicher machen** (entschieden 2026-11-04): `Motors.float()` schickt „stromlos“ für beide Ports in
  **einer** Nachricht an den BrickPi3, liest danach den Status nach (`MOTOR_FLOAT_CHECK_S`) und wiederholt den
  Befehl, bis beide stromlos melden (höchstens `MOTOR_FLOAT_TRIES`, sonst Warnung im Log). Grund: einzelne
  Schreibbefehle an den BrickPi3 gehen verloren (siehe Bekannte Stolpersteine); einmal lief dadurch nach einer
  Drehung die linke Kette mit vollem Tempo weiter.
- **Geradeaus:** PD-Regler (geändert 2026-11-03, Vorgabe Projektinhaber):
  - **Grundregel: links und rechts gleich** (Abweichung = (links − rechts) / 2). Keine feste
    Wandgrenze (z.B. 20 cm) beim Lenken. Die 20-cm-Grenze gilt nur für die Karte (Messung in Kachelmitte).
  - **Gangbreite B = links + rechts** wird mitgeführt; sie ändert sich beim seitlichen Wandern nicht,
    nur wenn sich eine Wand ändert.
  - **Breite Räume** (B deutlich größer als ein Gang einer Kachel): Abstand zur **näheren** Wand
    = halbe zuletzt gemessene Gangbreite (bei weiter entfernter Wand plus ganze Kacheln), damit er
    mittig auf seiner Kachel bleibt.
  - **Gegen Ausscheren, wenn eine Wand wegbricht:**
    1. Breiten-Wächter: weicht links + rechts um mehr als ca. 1 cm von B ab, wird die Seite, die sich
       gerade geändert hat, ignoriert (seitliches Wandern löst das nie aus).
    2. Eine Seite fehlt: Abstand zur verbliebenen Wand = B / 2 (fährt in derselben Spur weiter).
    3. Beide fehlen: Ketten über die Encoder gleich halten.
    4. Zurückkehrende Wand zählt erst nach 2 zusammenpassenden Messungen, dann neue Breite B.
    5. Lenkänderung begrenzt (pro gefahrenem cm), damit Fehlmessungen nie einen Ruck geben.
    6. D-Anteil beginnt nach jedem Wechsel neu.
  - Der D-Anteil nutzt die Änderung der Abweichung pro gefahrenem cm (erkennt Schrägstand).
    **D-Anteil nur, wenn beide Seiten zählen.** Zählt nur eine Wand, lenkt er nur mit P
    (sonst hält er das langsame Hochkriechen einer wegbrechenden, v.a. weit entfernten Wand für
    Schrägstand und schert aus; Nachteil: an einer einzelnen Wand pendelt er eher).
  - **D nur im Gang, Raster begrenzt** (2026-11-11, Vorgabe Projektinhaber nach Auswertung der Läufe 15:42–15:46): D-Anteil nur im
    Modus `both` und nur bei B ≤ `CORRIDOR_MAX_CM` (zwei nahe Wände); sonst D = 0 und das D-Fenster beginnt neu. Die Abweichung aus dem
    Kachelraster (Wand weiter als ca. 20 cm) ist auf ±`STEER_GRID_MAX_CM` (2 cm) begrenzt, nahe Wände nicht. Grund: eine ferne Gegenwand
    galt als „vertraut“, D lief bis 80 dps und gab Stöße beim Wandwechsel; das Raster lenkte mit bis zu 7 cm Abweichung (Extremfall:
    25° Drehung in einer Fahrt, Ankunft mit 2,6 cm vorne).
- **Kachelende nach Abstand:** Ist vorne eine Wand in Reichweite (auch mehrere Kacheln entfernt),
  wird angehalten, wenn der Abstand vorne zur Kachelmitte passt (zwischen zwei Messungen mit Encoder
  weitergerechnet). Ohne Wand in Reichweite: nach Encoder-Strecke. Encoder begrenzt Ausreißer.
  Der Haltepunkt wird **bei jeder Messung vorne neu** ins Kachelraster gelegt (die Kachelmitte, die am
  nächsten an 30 cm liegt). Grund (aus der Fahrphysik-Simulation): der Sensor hört oft erst ein Wandende
  schräg voraus und später die eigentliche Wand; ein einmal am Start festgelegtes Ziel passte dann nicht.
- **Ketten blockiert:** Drehen sich die Ketten trotz Fahrbefehl `STALL_S` lang nicht (z.B. schräg an einer
  Wand), bricht die Fahrt ab: zurück und als Wand melden (Explorer plant neu). Drehen und Zurückfahren
  brechen ebenso ab, statt bis zum Zeitende zu drücken.
- **Drehen:** über die Encoder. **Kein Ausrichten an Wänden** (geändert 2026-11-03, Vorgabe Projektinhaber):
  weder vorne andrücken noch rückwärts an die Wand hinten fahren. Grund: an der Wand drehen die Ketten
  durch, die Encoder laufen weiter, der Stillstand wird nicht erkannt und er hängt sich auf.
  Schrägstand korrigiert die Lenkung beim nächsten Fahren an den Seitenwänden.
  (Verworfen: Andrücken vorne/hinten; umdrehen und vorne andrücken; Minimum des Abstands vorne
  suchen, weil der breite Schallkegel immer den senkrechten Abstand liefert.)
- **Schrägstand aus den Seitenwänden** (entschieden 2026-11-03, statt Ausrichten): Beim Fahren mit zwei
  Wänden (Gang) ändert sich (links − rechts) / 2 pro gefahrenem cm um den Schrägwinkel. Daraus wird per
  Ausgleichsgerade geschätzt, wie schräg er am Kachelende steht (was die Lenkung selbst gedreht hat,
  rechnen die Encoder heraus). Am Kachelende dreht er sich um diesen Winkel auf der Stelle gerade
  (ab `HEADING_FIX_MIN_DEG`, höchstens `HEADING_FIX_MAX_DEG`). Eine oder keine Wand: keine Korrektur.
  Kein Wandkontakt. **Hebel herausgerechnet** (entschieden 2026-11-04): die Seitensensoren sitzen vor der
  Drehmitte, dreht die Lenkung, verschiebt das die Messung sofort um `US_SIDE_AHEAD_CM` · sin(Drehung laut
  Encoder); das wird vor der Ausgleichsgeraden abgezogen. **Wird durch das Gyro ersetzt, sobald es umgesetzt ist** (dann nur noch Rückfall ohne Gyro).
- **Gyro MPU-6050 – eingebaut 2026-12-01** (Art und Weise entschieden 2026-11-03, umgesetzt 2026-12-01 mit den Entscheidungen des Projektinhabers: Simulation
  bildet das Gyro nach, Webseite zeigt es an, Ausfall = keine Antwort am I2C oder FIFO-Überlauf (**nicht** „passt nicht zu den Encodern“), Drehen voll bis kurz
  vor dem Ziel dann stromlos; **seit 2026-12-02 startet es sich nach Ausfall selbst neu**, siehe „Funde behoben, Ausfallsicherheit“). **Eingemessen 2026-12-01** (`python3 call.py --gyro`): Achse Z, `GYRO_SIGN` = −1, `GYRO_SCALE` = 0,997 (von Hand 360,4° und 361,9° je Umdrehung). **Noch nicht im Lauf auf dem echten Roboter geprüft.**
  Das Board lag am 2026-12-01 schräg (Z-Achse ca. 46° von der Senkrechten), vor dem Einmessen waagerecht und fest verschrauben.
  **Umsetzung (Stand 2026-12-01):**
  - `hardware/gyro.py`: `GyroIntegrator` (Rate -> Winkel, ohne Hardware; Nullpunkt laufend nachgeführt: Motoren aus, nach `GYRO_SETTLE_SAMPLES`, ein Fenster
    `GYRO_STILL_SAMPLES` lang mit Spannweite <= `GYRO_STILL_BAND_DPS` = Stand; Fenster-Mittel wird Nullpunkt, die Drift des Fensters wird aus dem Winkel genommen)
    und `Gyro` (I2C, FIFO, nur die Hochachse, 200 Hz, ±500 °/s). `Gyro.poll(powered)` -> Winkel in Grad (positiv = rechts) oder None (keine Antwort, FIFO
    übergelaufen bis `restart()`, Nullpunkt noch nicht gemessen oder unplausibel). Einstellungen `GYRO_*` in `config.py`.
  - `RealRobot(..., gyro=None)`: fragt das Gyro in jedem `_check()` und in `poll_sensors()` ab; `robot.yaw` (None = Rückfall auf Encoder/Seitenwände, Trace
    `gyro_ausfall`/`gyro_zurück`). **Sollrichtung** `heading_ref` (Richtung beim Start = 0, jede 90°-Drehung des Explorers addiert 90) plus `heading_trim`
    (Schätzung aus den Seitenwänden führt ihn mit `GYRO_TRIM_GAIN` nach, begrenzt auf `GYRO_TRIM_MAX_DEG`: der Start stand nicht ganz gerade). Neustart der
    Sollrichtung bei `start_clock` und `relocated` (nach Lack of Progress gilt die jetzige Richtung als genau ausgerichtet).
  - **Drehen** (`_rotate_gyro`): normales Tempo bis `turn_lead` Grad vor dem Ziel, dann stromlos, `GYRO_TURN_SETTLE_S` ausrollen, Nachkorrektur bis
    `GYRO_TURN_RETRIES` bei Abweichung über `GYRO_TURN_TOL_DEG`; `turn_lead` lernt aus dem Überschwingen (nur Drehungen ab 45°). Sicherung über die Encoder
    (1,6-fache erwartete Strecke), Ausfall mitten in der Drehung = Rest nach Encoder (`_rotate_encoder`). 90°-Drehungen zielen auf die volle Sollrichtung
    (`_rotate(..., snap=True)`), kleine Korrekturen (Rückzüge, Zentrieren) sind relativ.
  - **Geradeaus:** ohne Seitenwand (Modus „encoder“) hält die Lenkung die Sollrichtung (`GYRO_HOLD_K` dps je Grad); im Gang (Modus „both“) ersetzt der Winkel
    zur Sollrichtung (`sin`, höchstens `GYRO_STEER_MAX_DEG`) die aus den Wänden geschätzte Schräge im D-Anteil (`STEER_KD` bleibt); einzelne Wand wie vorher.
    Nur `forward` (rückwärts unverändert, dort nur das Geradedrehen am Ende nach Gyro). **Am Kachelende** dreht er um die Abweichung zur Sollrichtung
    (`_gyro_skew`, ab `GYRO_FIX_MIN_DEG`, höchstens `GYRO_FIX_MAX_DEG`), ersetzt die Schätzung aus den Seitenwänden (`HeadingEstimate` läuft weiter und liefert den Trimm).
  - Trace-Namen neu: `drehen_gyro`, `gedreht_gyro`, `gyro_schräglage`, `gyro_ausfall`, `gyro_zurück`, `gyro_rest_encoder`; Lenkwerte haben `gyro` nur mit Gyro.
    Hardware-Eingang für Aufzeichnung/Nachrechnen: `gyro.poll(powered)`.
  - **Simulation:** `SimGyro` (`simulation/sim_hardware.py`) füttert den echten `GyroIntegrator` (Nullpunkt 0,8 °/s, Drift, Rauschen 0,15 °/s, Skalierungsfehler 0,5 % nur mit
    „Messrauschen“); `SimHardware.gyro_enabled` (Standard `config.GYRO_ENABLED`) schaltet es ab (Vergleichsläufe, Tests des Rückfalls). **Webseite:** Roboter-Ansicht zeigt Richtung
    zur Sollrichtung, Drehrate, Nullpunkt, Warnung; Aufzeichnung hat das Diagramm „Gyro“. **Aufzeichnung:** `gyro.poll` ist Hardware-Eingang, Kopf hat `gyro`; ältere
    Aufzeichnungen ohne Gyro rechnen sich weiter nach. `main.py` legt das Gyro an (fehlt es: Warnung, Lauf ohne Gyro, K1 startet trotzdem).
  - **Simulationsvergleich 2026-12-01** (Fahrphysik mit Drift, Rauschen, Schlupf, Kettenfaktor, 12 Seeds, Skript `logs/gyro_vergleich.py <Labyrinth> <gyro 0|1> <von> <bis>`,
    Varianten per `CFG='{"GYRO_STEER": false}'`): **ohne Gyro** einfach 12/12 (99 s), sonderboeden 12/12 (219 s), offener_raum 12/12 (105 s), gross 8/12 (ca. 380 s, 16-22 Widersprüche);
    **mit Gyro** alle vier 12/12 ohne Kartenwidersprüche (einfach 102 s, sonderboeden 224 s, offener_raum 104 s, gross 373 s). Erste Fassung war deutlich schlechter (sonderboeden 2/12,
    Widersprüche 96): **Ursache** war der Nullpunkt: die Stillstandsfenster (0,7 s) waren länger als die Pausen am Kachelende (ca. 0,6 s), der Nullpunkt wurde im Lauf nie nachgeführt,
    der Winkel wanderte um bis zu 9° weg (Simulation: Start-Nullpunktfehler 0,2 °/s). Jetzt `GYRO_STILL_SAMPLES` 40 (0,2 s) und `GYRO_SETTLE_SAMPLES` 20 (0,1 s).
  - **Lenkung nach Gyro** (`GYRO_STEER`, Standard True): mit Gyro dämpft `sin(Winkel zur Sollrichtung)` den D-Anteil in **jedem** Wandmodus (nicht nur im Gang; schleift die Kante, bleibt D aus),
    ohne Seitenwand hält `GYRO_HOLD_K` die Richtung. `GYRO_STEER = False` lässt nur Drehen und Kachelende nach Gyro, die Lenkung läuft wie vorher.
  - **Erste Wandschätzung des Laufs setzt den Trimm ganz** (`_trim_set`), danach `GYRO_TRIM_GAIN`: der Start steht nie exakt gerade, sonst bliebe der Fehler stehen.
  - **Einbaulage 2026-12-01:** Hochachse = Z, Board 6,5° schräg (bleibt so, Projektinhaber); das kostet 0,6 % Skalierung (cos 6,5°), die der Faktor `GYRO_SCALE` ausgleicht,
    wenn er im fertig montierten Zustand eingemessen wird. Z-Nullpunkt ca. 1,2 °/s (X ca. 12 °/s, unbenutzt).
  - **Auswertung der echten Läufe 2026-12-01 15:06 (132 s) und 15:10 (157 s)** (je 18 Kacheln, „fertig“, beide rechnen sich mit Git 50d972a 1:1 nach, auch der Gyro-Eingang;
    Labyrinthe als `simulation/mazes/real_a.json` und `real_b.json` aus der Karte rekonstruiert, die beiden Läufe hatten verschiedene Wände): **Drehungen** sehr genau (Encoder je Gyrograd
    entspricht 346-350 statt 345 je 90°, Fehler nach 90° im Mittel 0,1°, p90 1-2,4°), **Drehdauer 2,15 s**. **Gefunden und behoben:** (1) 27 von 31 Kachelende-Korrekturen fuhren nie los
    (Vorhalt 2,5-2,9° ist Latenz und Ausrollen, größer als die 1-2° Korrektur; drei Versuche ohne Bewegung = 0,43 s je Kachel, ca. 6-7 s je Lauf): jetzt korrigiert er nur Winkel über
    `max(GYRO_FIX_MIN_DEG, turn_lead + GYRO_FIX_LEAD_MARGIN_DEG)`, und `_rotate_gyro` versucht nichts mehr, wenn der Vorhalt den Rest deckt. (2) Er hielt im Mittel 0,6 cm zu weit vorne (Streuung
    0,7 cm, 21 von 39 Ankünften unter `TURN_FRONT_MIN_CM` = ein Zentrieren vor der Drehung, 9-11 je Lauf): `FORWARD_STOP_LEAD_CM` (0,7) schaltet früher ab (Test `RetreatLadderTest` setzt ihn 0).
    Schrägstand am Kachelende im Mittel 1,3-1,6° (max 5,3°), der Trimm bleibt unter 1,5°, die Wandschätzung weicht vom Gyro um 0,3-0,5° ± 1-1,5° ab.
  - **Simulation an die echten Läufe angepasst (2026-12-01):** `MOTOR_LATENCY_S` 0,03 (Befehle wirken verzögert), `MOTOR_TAU_FLOAT_TURN_S` 0,022 (Ausrollen beim Drehen; echt: 32 °/s in den ersten
    50 ms, 5,5 °/s danach, nach 0,1 s null; Weg nach dem letzten Gyro-Wert echt 2,9°, Sim 2,5°), `GYRO_LAG_S` 0,012, `GYRO_SCALE_ERR` 0,3 %. **Wichtig:** ein zuerst gewähltes langes Ausrollen (0,067 s) ließ den Gyro-Winkel
    systematisch hinterherhinken (das Stillstandsfenster erwischte den Auslauf und zog ihn als Nullpunkt ab, bis 18° nach einem Lauf, Sim-Läufe brachen ab): `GYRO_STILL_BAND_DPS` und
    `GYRO_SETTLE_SAMPLES` sind auf das kurze echte Ausrollen abgestimmt, ein längeres Ausrollen würde den Nullpunkt verfälschen. Standzeit je Kachel stimmt jetzt mit echt überein (ank→Boden 0,08 s,
    Boden→Wände 0,25 s), Fahrt und Drehung ebenso; Sim-Gesamtzeit auf den echten Labyrinthen 110/116 s gegen echt 132/157 s (der Rest: echte Rückzüge, 9-11 Zentrierungen, die Sim kaum hat).
  - **Simulation mit dem neuen Modell (Fahrphysik, Drift, Rauschen, Schlupf, Kettenfaktor, Gyro an, 12 Seeds):** einfach 12/12 (100 s), sonderboeden 12/12 (218 s), offener_raum 12/12 (103 s),
    **gross 12/12 (361 s, ohne Gyro 8/12)**, real_a 12/12 (110 s), real_b 12/12 (116 s), überall 0 Kartenwidersprüche. Relevante Tests alle grün (Fahrcode 135, Simulation/Aufzeichnung 69, Rest 118).
  - **Kamera in diesen Läufen:** Helligkeit ca. 180 (gut), Kanten fast nie (0 von ca. 400 Bildern), Linien in ca. 25 % der Bilder; die Bildbewegung unterscheidet Fahren (Mittel 2,0, p10 0,3-0,8)
    von Stehen (0,3-0,5), aber Fahren und Drehen liegen zu dicht beisammen für eine Fortschrittsprüfung allein. Die Kamera wird im Lauf nicht zum Fahren benutzt (Stufe 0).
  - **Vorschläge, die ich nicht umgesetzt habe (Entscheidung Projektinhaber, Regel 4):** (a) Drehtempo `TURN_SPEED_DPS` 183 → ca. 250: Drehung mit Gyro und gelerntem Vorhalt wäre genau genug, spart ca. 0,5 s je Drehung (ca. 8 s je Lauf);
    (b) Fahrtempo `DRIVE_SPEED_DPS` 244 höher (Kachel 3,0 s); (c) echte Messung der Kettendrift (`MOTOR_TRIM_RIGHT` steht noch auf 1,0, die Lenkung gleicht im Mittel 0,3-0,6 cm Versatz aus).
  - Aufzeichnungen vor 2026-12-02 rechnen sich nur mit dem im Kopf genannten Git-Stand nach (Verhalten des Fahrcodes geändert).
  - Ursprüngliche Planung (Details):
  - **Dateien:** `hardware/gyro.py` (Treiber) und `tools/test_gyro.py` (Live-Anzeige; findet Achse und Vorzeichen,
    wenn man den Roboter von Hand dreht; misst den Skalierungsfaktor). Ergebnisse als Werte in `config.py`
    (Einbaulage = Achse + Vorzeichen, Skalierungsfaktor).
    **Auch über `call.py` aufrufbar** (Vorgabe Projektinhaber 2026-11-04), wie Ultraschall und Farbsensor;
    Name des Schalters noch festlegen (z.B. `--gyro`).
  - **Bibliothek:** `smbus2` direkt (Register selbst lesen, wie beim Farbsensor), keine pip-Bibliothek.
  - **Auslesen über den FIFO des Sensors:** Der MPU-6050 misst selbst im festen Takt (vorgesehen 200 Hz, nur die
    Drehrate der Hochachse, Messbereich ±500 °/s = 65,5 pro °/s) und puffert (1024 Byte, bei 2 Byte je Messung
    ca. 2,5 s). Der Fahrcode holt bei jeder Abfrage alle neuen Messungen ab und summiert mit exakt bekanntem
    Zeitabstand zum Winkel. Kein eigener Thread. Muss also mindestens alle ca. 2 s abgefragt werden (auch beim
    Warten und im Stand); Pufferüberlauf erkennen und melden.
  - **Skalierung:** mit `tools/test_gyro.py` einmessen: Roboter von Hand genau eine volle Umdrehung drehen (z.B. an
    einer Kante ausgerichtet), das Programm berechnet den Faktor für `config.py` (Gyros weichen bis ca. ±3 % ab).
  - **Nullpunkt** (Drehrate im Stillstand): laufend beim Warten auf K1 messen und im Lauf bei jedem Stillstand
    nachführen (Wände messen, blau warten, ...), wenn die Encoder stehen. Kostet keine Laufzeit, gleicht
    Temperaturdrift aus.
  - **Nutzung:**
    1. **Drehungen auf 90° nach Gyro** statt nach Encoder (behebt den Kettenschlupf beim Drehen).
    2. **Blickrichtung über den ganzen Lauf** mitführen: jede Drehung zielt auf die nächste volle 90°-Richtung,
       Fehler summieren sich nicht. Am Kachelende auf die volle Richtung geradedrehen; **ersetzt die Schätzung
       aus den Seitenwänden** (die bleibt nur als Rückfall ohne Gyro).
    3. **Geradeaus ohne Seitenwände:** Richtung per Gyro halten statt beide Ketten per Encoder gleich.
    4. **Später (Rampen):** Neigung über den Beschleunigungssensor erkennen. Nur vorgemerkt.
  - **Ohne Gyro oder bei Ausfall:** weiterfahren wie bisher (Drehen nach Encoder, Schrägstand aus den
    Seitenwänden, geradeaus nach Encoder) und Warnung auf der Webseite. K1 startet auch ohne Gyro.
  - **Nach Lack of Progress:** beim zweiten K3 gilt die aktuelle Gyro-Richtung als genau ausgerichtet (der Roboter
    wurde von Hand gerade hingestellt). Die Karte bekommt wie bisher die Richtung vom Checkpoint.
  - **Aufzeichnung:** die FIFO-Abfragen gehören zur Hardware-Grenze; in `hardware/run_log.py` (`Recorder.attach`)
    mitschreiben und in `tools/replay_run.py` nachbilden, damit das Nachrechnen 1:1 bleibt.
- **Ultraschall-Kalibrierung** (entschieden 2026-11-04): je Sensor **Faktor und Versatz**, richtig = Faktor ×
  gemessen + Versatz (Abstand von der Vorderseite des Sensors). Einmessen mit `tools/calibrate_ultrasonic.py`:
  ebenes Brett nacheinander in 5, 10, 20, 40 cm (`US_CALIBRATION_CM`) vor jeden Sensor, je 15 Messungen (Median),
  Ausgleichsgerade; Hinweis bei mehr als 1 cm Abweichung. Gespeichert in `data/ultrasonic.json` (mit den
  Messpunkten). Einzelne Sensoren neu kalibrierbar, die anderen bleiben. `hardware/ultrasonic.py` korrigiert jede
  Messung. Ohne Kalibrierung (oder für einen fehlenden Sensor): Rohwerte und Warnung auf der Webseite.
  Die Kalibrierung steht im Kopf jeder Aufzeichnung. Die Simulation misst ohne Fehler und braucht keine.
- **Sackgasse: seit 2026-11-11 Rückwärtsfahren, kein Zentrieren mehr** (Vorgabe Projektinhaber): Der Explorer plant aus einer Sackgasse
  immer „B“ (Kosten 1,5 statt zwei Drehungen = 3, die Kachel dahinter ist immer besucht). Das Zentrieren in `read_walls` bei drei Wänden
  (`dead_end`, kostete ca. 2 s je Sackgasse) diente nur dem Wenden und ist entfernt (`centering_plan` und `_center_before_turn` ohne
  `dead_end`, Trace `sackgasse` und Aktion „setzt in der Sackgasse zurück“ gibt es nicht mehr). `read_walls` misst nur noch. Sicherheitsnetz:
  wendet er trotzdem in einer Sackgasse (z.B. „B“ wegen Blau/Zeit teurer), greift das normale Zentrieren vor der Drehung mit dem Rückraum.
  Frühere Lösung (2026-11-10): beim Wenden stießen die hinteren Ecken an (Drehkreis 12,8 cm, Wände 14 cm von der Mitte, nur 1,2 cm Luft; er
  stand mit ca. 4 cm statt 5,75 cm vorne und bis 2,7 cm außermittig), darum setzte er vorher auf Kachelmitte zurück (schräg um
  `DEAD_END_ANGLE_DEG` = 8°, höchstens `DEAD_END_MAX_BACK_CM`, ab `DEAD_END_SIDE_MIN_CM`; größerer Winkel stößt vorne an). Tests
  `DeadEndTest`: kein Zentrieren beim Ankommen, rückwärts heraus (steht auf der Kachel davor ±3 cm, Richtung ±4°), Wenden mit dem normalen
  Zentrieren. Simulation (12 Seeds, 4 Labyrinthe, mit B): Läufe komplett einfach 12, sonderboeden 12, gross 9 (vorher 8), offener_raum 12;
  Sim-Zeit unverändert (die Simulation zentrierte in Sackgassen kaum, der Gewinn von ca. 2 s je Sackgasse zeigt sich nur am echten
  Roboter). Nicht auf dem echten Roboter geprüft.
- **Wandkontakt beim Fahren** (entschieden 2026-11-11, Vorgabe Projektinhaber nach Auswertung der Läufe 15:42–15:46): In 12 von 47
  Fahrten schleifte die Kante an einer Seitenwand (Seitenwert 1,9 cm, Sensor sitzt 2 cm von der Kante nach innen), teils 20 cm lang,
  meist nach einer 90°-Drehung; die Encoder zeigen das nicht (Ketten rutschen durch), und die Lenkung wartete auf zwei passende
  Messungen und lenkte solange auch zur Wand hin. Jetzt zwei Teile: **(a)** Seitenwert <= `STEER_CONTACT_CM` (2,5 cm): diese Seite zählt
  sofort, nur sie bestimmt die Abweichung (Abstand B / 2 wie bei „eine Seite fehlt“, kein D-Anteil), die Lenkänderungs-Begrenzung
  entfällt für diese Messung, und B (`corridor`) wird mit der schleifenden Seite nicht nachgeführt; in der Aufzeichnung steht
  `kontakt` (links/rechts) in den Lenkwerten. **(b)** Bleibt eine Seite über mehr als `STEER_CONTACT_DIST_CM` (10 cm Fahrt nach
  Encoder) ununterbrochen im Kontakt, setzt `forward` um `CONTACT_BACK_CM` (5 cm) zurück, dreht um `CONTACT_ANGLE_DEG` (8°) von der Wand
  weg und **fährt zur Kachelmitte weiter** (nicht als Wand melden); Lenkung, Schrägstand-Schätzung und Stillstandswächter beginnen neu,
  die Strecke läuft weiter (`base`), der Haltepunkt nach Abstand vorne bleibt. Ereignis: Aktion „Schleift links/rechts“ und Rechenwert
  `schleift` in der Aufzeichnung. Höchstens `CONTACT_MAX_TRIES` (2) Versuche je Fahrt, danach wie „Ketten blockiert“ (zurück,
  als Wand melden). **Seit 2026-11-17 mit Stufen, siehe „Rückzug in Stufen“.** Nicht auf dem echten Roboter geprüft; in der Simulation selten ausgelöst (Sensor misst dort kaum unter 2,5 cm).
- **Vor der Drehung zentrieren** (entschieden 2026-11-11, Vorgabe Projektinhaber nach Auswertung der Läufe 15:42–15:46): Vor 15 von 22
  90°-Drehungen hatte eine Ecke höchstens 0,3 cm Luft, danach hatte die nächste Fahrt in 7 von 15 Fällen Wandkontakt. Jetzt prüft
  `RealRobot._turn` vor jeder 90°-Drehung (`_center_before_turn`, Entscheidung in `centering_plan`; Messwerte aus `read_walls`, sonst, z.B.
  bei der 2. Drehung eines Wendens, frisch gemessen): vorne < `TURN_FRONT_MIN_CM` (5,0 = 4,52 + 0,5 Reserve) → gerade zurück auf
  `FRONT_CENTER_CM` (höchstens `DEAD_END_MAX_BACK_CM`); eine Seite < `TURN_SIDE_MIN_CM` (5,5 = 5,02 + 0,5) → schräg
  (`DEAD_END_ANGLE_DEG`) von der Wand weg, nur bis mittig (B/2 bzw. `SIDE_CENTER_CM`, wenn die Gegenseite keine Wand hat). Beide: erst vorne,
  dann seitlich. Nichts, wenn keine Wand unter 20 cm oder kein Echo. **Wichtig:** reicht nur seitlich, fährt er danach den schrägen
  Rückweg wieder vor (sonst steht er bis 11 cm zu weit hinten und nach dem Drehen versetzt: in der Simulation 0/12 Läufe fertig statt 12/12).
  **Vorfahrt sparen geprüft, verworfen** (2026-11-11, Vorgabe Projektinhaber: Rest-Längsversatz merken und in der nächsten Fahrt einrechnen
  bzw. als seitlichen Startversatz der Lenkung): Der schräge Rückweg beträgt 8–12 cm (fast immer über 7), also liegt jeder Versatz weit über
  einer Schwelle von 3 cm: „Vorfahrt nur ab 3 cm“ ändert nichts (Ergebnis identisch zu heute, auch Schwellen 4/5/7 cm). „Nie vorfahren“ mit
  Versatz-Merken (nach der Drehung steht er `Versatz` cm seitlich der Spur, Startversatz in der Lenkung nur ohne Wand wirksam, mit Wand
  misst der Ultraschall ihn ohnehin selbst): Läufe komplett einfach 1/12 (heute 12), sonderboeden 3/12 (12), gross 1/12 (9), offener_raum
  6/12 (12); Seitenfehler am Kachelende 1,5–2,7 cm statt 0,8–1,1, Winkelfehler 3–4° statt 1,1–2,1° (bis 11 cm seitlich neben der Spur
  streift er in Gängen mit nur ca. 4 cm Luft an der Wand). Die Vorfahrt bleibt deshalb wie sie ist.
  Aufzeichnung: Trace `zentriert_vor_drehung`, keine neuen Hardware-Eingänge. Simulation (Drift, Rauschen, Schlupf, Kettenfaktor, 12 Seeds):
  „einfach“ 12/12 (vorher 8), „sonderboeden“ 12/12 (vorher 9), Zentrieren 2–7 mal je Lauf, im Mittel ca. 7 s Sim-Zeit je Lauf. Nicht auf dem echten Roboter geprüft.
- **Rückraum beim Zentrieren, Festfahren vorne, `sticking`-Anteil** (entschieden 2026-11-11, Vorgabe Projektinhaber nach Auswertung der
  Läufe 16:41/16:42): Das Zentrieren vor der zweiten Drehung eines Wendens setzte 12 cm schräg zurück, obwohl hinten die alte Seitenwand
  mit ca. 5 cm Luft stand; die Wand bremst, die Ketten rutschen, die Encoder zählen trotzdem 12 cm, und die Vorfahrt setzte ihn netto
  6–9 cm zu weit vor und schräg (kein Sensor hinten). **(a) Nie blind zurücksetzen:** `RealRobot.rear_free_cm` = freier Raum hinten:
  nach einer Vorwärtsfahrt die gefahrene Strecke (höchstens `TILE_SIZE_CM`, er kam von dort), nach jeder Drehung >= 45° `None`
  (unbekannt), nach Rückwärtsfahren um x cm um x weniger (nicht unter 0). Beim Zentrieren (vor Drehung, `_rear_room`) gilt
  dieser Wert, sonst `TILE_SIZE_CM − WALL_THICKNESS_CM − ROBOT_LENGTH_CM − vorne − REAR_MARGIN_CM` (0,5; z.B. vorne 8,9 → 2,1 cm; vorne
  unbekannt → 0). Die Rückfahrstrecke (gerade und schräg) wird darauf begrenzt, die seitliche Korrektur wird kleiner (Strecke · sin 8°) und
  entfällt unter `DEAD_END_SIDE_MIN_CM`. Trace-Feld `rueckraum` in `zentriert_vor_drehung`. Die Vorfahrt danach ist unverändert.
  **(b) Festfahren vorne:** am Ende von Lauf 2 meldete er die Kachel erreicht, obwohl die Ketten rutschten (Encoder 22 cm, Abstand vorne
  sank nur 9,5 cm). In `forward` werden die Vorne-Messungen mit Wand in Reichweite (dieselben wie für den Haltepunkt) als (Encoderstrecke,
  Abstand) gesammelt; sinkt der Abstand über die letzten `FRONT_STUCK_DIST_CM` (8 cm) um weniger als `FRONT_STUCK_RATIO` (0,5) · Strecke
  (echt ca. 0,87), setzt er um `CONTACT_BACK_CM` zurück (damals ohne Wegdrehen, seit 2026-11-17 dreht er dabei weg, siehe „Rückzug in Stufen“) und fährt weiter. Steigt ein Wert um mehr als
  `STEER_STEADY_CM` (anderes Echo), beginnt das Fenster neu, ebenso nach jedem Zurücksetzen. Zählt mit `sticking` zusammen zu
  `CONTACT_MAX_TRIES`, danach wie „Ketten blockiert“. Aktion „Rutscht vorne“, Trace `rutscht` (erwartet = Encoderstrecke, gemessen =
  Abnahme). **(c) `sticking` robuster:** statt „ununterbrochen <= 2,5 cm“ gilt: seit mehr als `STEER_CONTACT_DIST_CM` beobachtet, und in den
  letzten 10 cm waren mindestens `STEER_CONTACT_SHARE` (0,8) der Messungen der Seite im Kontakt, mindestens 3 (ein Ausreißer setzte
  zweimal bei 8,9 von 10 cm alles zurück). Simulation (Drift, Rauschen, Schlupf, Kettenfaktor, 12 Seeds): „einfach“ 12/12,
  „sonderboeden“ 12/12 (vorher ebenso). Nicht auf dem echten Roboter geprüft.
- **Rückwärtsfahren (`RealRobot.backward`)** (entschieden 2026-11-11, Vorgabe Projektinhaber, Planung/Schnittstelle siehe Erkundungsalgorithmus):
  - **Halt:** Encoder-Strecke `TILE_SIZE_CM`; ist vorne eine Wand in Reichweite, über den **wachsenden Abstand vorne** ins Kachelraster
    (`stop_distance_back`: Mitte bei `FRONT_CENTER_CM` + n · 30, die ca. eine Kachel weiter weg liegt als am Start, bei jeder Messung neu,
    Encoder begrenzt Ausreißer wie vorwärts). Mit Kettenfaktor wie vorwärts (`_straight`, `_eff`). **Kein Farbsensor-Stopp**, kein Zentrieren davor.
  - **Lenkung, Vorzeichen:** Die Ketten bekommen das Vorwärts-Kommando mal −1, `Steering` bekommt Strecke positiv und die Encoder mal −1
    (Modus „encoder“ regelt wie vorwärts); P und D bleiben unverändert (Abweichung nach rechts → Uhrzeigersinn → rückwärts wandert er nach
    links; D dämpft den Winkel). `HeadingEstimate(direction = −1)`: die Seitenabweichung wandert rückwärts um −sin(Schrägwinkel) je cm
    (Drift und Ausgleichsgerade drehen das Vorzeichen), Drehwinkel aus den echten Encodern.
    **Hebel gedreht:** Die Seitensensoren sitzen `US_SIDE_AHEAD_CM` vor der Drehmitte. Vorwärts dämpft das die Lenkung (wirkt wie ein
    D-Anteil), rückwärts wäre es eine Mitkopplung (Eindrehen schiebt den Sensor in die falsche Richtung; Simulation: bis 16° Schrägstand
    am Ende in der offenen Fläche). Darum rechnet `RealRobot._back_side` die Seitenwerte so um, als säßen die Sensoren um dasselbe Stück
    hinter der Drehmitte (−2 · Hebel); `HeadingEstimate.sample` rechnet das für die Schrägstandschätzung zurück.
  - **Schrägstand am Ende:** wie vorwärts aus den Seitenwänden; ohne Schätzung (eine Wand/Raum) dreht er seine eigene Lenkdrehung
    (Encoder) zurück.
  - **Blockiert:** Stillstand (`StallWatch`) → stromlos, zurück zur Startlage (`drive_cm` vorwärts), `MoveStatus.BLOCKED`
    (Wand hinten), `rear_free_cm` = 0. **Festfahren** (`_front_slips` mit Richtung −1: der Abstand vorne wächst um weniger als
    `FRONT_STUCK_RATIO` · Encoderstrecke über `FRONT_STUCK_DIST_CM`): `CONTACT_BACK_CM` vorsetzen, weiter, höchstens `CONTACT_MAX_TRIES`, dann
    BLOCKED. Kein Seitenschleifen-Erkennen (die Sensoren sehen die hinteren Ecken nicht): nur Stillstand.
  - **Rückraum / Zentrieren:** Nach dem Rückwärtsfahren ist `rear_free_cm` unbekannt (None), dafür gibt es `front_free_cm` (= gefahrene
    Strecke, er kam von dort; Drehung ≥ 45°, Vorwärtsfahren löschen es). `_center_before_turn` zentriert damit seitlich auch schräg
    nach VORNE (Trace `zentriert_vor_drehung` mit `vorwärts`), wenn hinten nichts bekannt ist, und fährt danach gerade zurück auf die
    Kachelmitte. Ohne das streifte er in der Simulation nach Rückwärtsfahren an Wänden entlang öfter beim Drehen (offener Raum 12 → 8 von 12).
  - **Aufzeichnung:** Trace `rückwärts` (Start) und `fahrt`/`seite`/`vorne`/`angekommen`/`schräglage` mit `richtung` = −1; die Anzeige
    (`motion.forward_cm` negativ, Aktionstext „fährt rückwärts“) und `tools/replay_run.py` brauchen nichts Neues (keine neuen Hardware-Eingänge).
  - **Nicht auf dem echten Roboter geprüft.** Bekannte Grenze: mit mehr als ca. 6° Schrägstand und über 2 cm Versatz zur nahen Wand
    schwenkt die hintere Ecke an die Wand (ohne Sensor hinten nicht sichtbar), er kann sich dann verkeilen (Stillstand → BLOCKED).
- **Haltepunkt vorne per Median** (entschieden 2026-11-11, Vorgabe Projektinhaber): In `forward`/`backward` setzte jede einzelne Messung vorne den Haltepunkt
  neu; ein Störimpuls (z.B. 3 cm bei 25 cm Fahrt, am 2026-11-10 gab es Impulse mit 2,6-8 cm reihenweise) ergab Halt bei 22 cm, die Fahrt endete sofort
  5 cm zu kurz. Jetzt ist `stop_at` = Median (`stop_median`) der Rasterwerte der letzten `FRONT_STOP_MEDIAN` (3) Vorne-Messungen mit Wand in Reichweite
  (bei 1 oder 2 Werten der Median dieser; Ergänzung von Claude: der Rasterwert aus der Messung vor der Fahrt ist der erste Wert). Die Liste wird nach jedem
  Zurücksetzen (Kontakt/Rutschen) geleert. Trace „vorne“ hat zusätzlich `median`. `_front_slips` bekommt weiter jede Messung. Test `StopMedianTest`.
- **Nach Lack of Progress alte Werte löschen** (entschieden 2026-11-11): `RealRobot.relocated()` setzt `_wall_values`, `rear_free_cm`, `front_free_cm` und
  `_front_fresh` auf None (`blind_streak` bleibt); `main.competition` ruft es nach `robot.clear_interrupt()` im LoP-Zweig auf (`tools/replay_run.py`
  nutzt dieselbe Funktion). Grund: der Roboter wird von Hand umgesetzt, Zentrieren vor der Drehung nutzte sonst Messwerte der alten Kachel. Test `RelocatedTest`.
- **Nachsetzen am Kachelende** (entschieden 2026-11-11): Die Seitensensoren sitzen 7,25 cm vor der Drehmitte, die Halte-Toleranz erlaubt bis 8 cm Überschuss,
  dann messen sie schon die Nachbarkachel. Nach dem Anhalten und Geradedrehen misst `_settle` (nur wenn die letzte Vorne-Messung der Fahrt eine Wand in
  Reichweite hatte, vorwärts und rückwärts) den Abstand vorne; Soll = `FRONT_CENTER_CM` + n · `TILE_SIZE_CM` (`arrival_target`, n >= 0); liegt die Abweichung
  zwischen `ARRIVE_FIX_MIN_CM` (3,0) und `ARRIVE_FIX_MAX_CM` (10,0), fährt er `drive_cm(delta)` (`arrival_fix`) und misst nochmal. Trace `nachgesetzt` (vorne, soll,
  strecke, danach), Aktion „Setzt nach“. Abweichung von der Vorgabe: gemessen wird mit `median_fast` statt `median` (spart eine Messung). Der Wert bleibt in
  `_front_fresh`. Tests `ArrivalFixTest`.
- **Stillstandszeit je Kachel sparen** (entschieden 2026-11-11): **(a)** `_front_fresh` (Abstand vorne vom Kachelende, ungültig sobald sich der Roboter bewegt:
  `_rotate`, `drive_cm`, Beginn von `forward`/`backward`, `reset`, `relocated`) und `_wall_values` (von `read_walls`) werden am Beginn von `forward`/`backward`
  (`_start_values`) statt einer neuen Messung benutzt: vorne aus den Wandwerten bzw. dem frischen Wert, die erste Seitenmessung der Lenkung aus den Wandwerten.
  Trace „vorwärts“/„rückwärts“ hat `vorne_quelle` („wände“/„frisch“/„gemessen“). **(b)** `Ultrasonic.median_fast(side, n)` (auch in `SimUltrasonic` und
  `ReplayUltrasonic`): nach 2 Messungen fertig, wenn beide ein Echo haben und höchstens `STEER_STEADY_CM` auseinanderliegen (Mittel), sonst wie `median`;
  `read_all(n)` nutzt es; `read_walls` misst bei vorhandenem `_front_fresh` nur die Seiten. Nur bestehende Hardware-Eingänge (`measure`), Nachrechnen bleibt 1:1.
  Test `StillTimeTest`, `MedianFastTest`. Sim-Zeit je Lauf: einfach 109 -> 100 s, sonderboeden 232 -> 217 s, offener_raum 116 -> 104 s.
- **D-Anteil per Ausgleichsgerade** (entschieden 2026-11-11): In `Steering._control` ist `slope` jetzt die Steigung der Ausgleichsgeraden (`fit_slope`, kleinste Quadrate)
  über alle Proben im D-Fenster, sobald mindestens 3 Proben da sind und die Spanne >= `STEER_D_WINDOW_CM` / 2 ist, sonst 0 (vorher Differenz erste/letzte Probe,
  bei 0,4 cm Rauschen über 2-4 cm Lenkrauschen bis ca. 35 dps). Fenster, Modusregeln, Slew unverändert. Test `FitSlopeTest`. In der Simulation keine messbare Änderung
  (Läufe und Zeit gleich).
- **Simulation dieser fünf Punkte** (Drift, Rauschen, Schlupf, Kettenfaktor, 12 Seeds, vorher -> nachher): einfach 12/12 -> 12/12, sonderboeden 12/12 -> 12/12,
  offener_raum 12/12 -> 12/12, **gross 9/12 -> 4/12**; Nachsetzungen je Lauf: einfach 0,0, sonderboeden 0,1, offener_raum 0,0, gross 1,2 (von ca. 61-71 Fahrten).
  Mit 60 Seeds gross: 36/60 (vorher) -> 30/60, mit 120 Seeds ca. 61 % -> 47 %; Einzeln abgeschaltet (60 Seeds): ohne Median 32, ohne Nachsetzen 32, ohne beide 33,
  ohne Ausgleichsgerade 30, ohne `median_fast` 27, ohne Wiederverwenden 29: keine einzelne Ursache erkennbar, im Rauschen (Streuung ca. ±4); gross ist ein chaotisches
  Labyrinth (andere Messfolge = anderer Zufall). Nicht auf dem echten Roboter geprüft.
- **Encoder gegen Lesefehler absichern** (entschieden 2026-11-17, Vorgabe Projektinhaber nach dem Lauf 14:12): Der BrickPi3 lieferte bei 106,16 s für die
  rechte Kette einmal 65323 statt ca. 10966; der Fahrcode hielt das für 1486 cm Strecke und meldete „angekommen“ nach 0,05 s, die Position war danach
  eine Kachel falsch. Solche Einzelwerte gab es in 3 von 15 aufgezeichneten Läufen (immer rechts, eine Lesung). `RealRobot._positions()` liest die Encoder
  für den Fahrcode (`forward`, `backward`, `_travelled`, `_rotate`, `drive_cm`) und verwirft einen Sprung über `ENC_JUMP_DEG` (400°) zwischen zwei
  Lesungen: der letzte gute Wert bleibt (Trace `encoder_ausreisser`). Passen `ENC_RESYNC_AFTER` (3) verworfene Lesungen hintereinander zusammen
  (untereinander höchstens `ENC_RESYNC_TOL_DEG` auseinander, z.B. Ketten von Hand bewegt), gilt der neue Wert mit angepasstem Versatz, die gezählte Strecke
  springt nicht. Der Filter selbst macht keine zusätzlichen Uhr-Aufrufe. `poll_sensors` (Anzeige im Stand, nicht aufgezeichnet) liest
  weiter roh und ändert den Zustand des Filters nicht; `reset()` und `relocated()` setzen ihn zurück. Aufzeichnungen mit so einem Lesefehler
  (15:04 am 2026-11-10, 15:44 und 14:12) rechnen sich nicht mehr 1:1 nach, weil der Filter ihn jetzt verwirft. **Alle Aufzeichnungen vor dem 2026-11-17 rechnen sich
  mit dem jetzigen Code nicht mehr nach** (die Fortschrittsprüfung am Fahrtende hält an und misst vor dem Verlassen der Schleife; die Abweichung beginnt in der ersten Fahrt
  mit Wand in Reichweite, geprüft an 14:12): ältere Aufzeichnungen nur mit dem im Kopf genannten Git-Stand nachrechnen. Drei Verteidigungslinien in dieser
  Reihenfolge: Filter, Rutsch-Erkennung in der Fahrschleife, Fortschrittsprüfung am Fahrtende.
- **Fortschrittsprüfung am Fahrtende** (entschieden 2026-11-17): Beim Erreichen des Haltepunkts (Wand vorne in Reichweite, mindestens
  `PROGRESS_MIN_CM` (15) Encoderstrecke) hält er an, misst den Abstand vorne und prüft ihn mit `_front_slips` gegen die Reihe der Messungen der Fahrt (der
  Abstand vor der Fahrt gehört mit in die Reihe): sinkt er um weniger als `FRONT_STUCK_RATIO` mal die Strecke und steigt nicht um mehr als `STEER_STEADY_CM`,
  zählt das wie „Rutscht vorne“ (Trace `kein_fortschritt`), sonst „angekommen“. Ein Anstieg setzt das Fenster zurück (Echo gewechselt), so gibt ein
  Wandende im Schallkegel am Anfang keinen Fehlalarm. Der Messwert wird in `_settle` wiederverwendet, wenn danach nicht gedreht wird (keine
  zusätzliche Messung im Normalfall). Nur `forward`; `backward` bekam nur den Encoder-Filter.
- **Seitenwerte gegen das Kachelraster prüfen** (entschieden 2026-11-17): Ein Seitenwert, der mehr als `STEER_PLAUSIBLE_CM` (6) von jedem Rasterabstand
  (Wand 5,25 + n · 30 cm) abweicht, ist keine Rasterwand (Wandende, freistehende Wand, oder er steht in einem offenen Raum weit neben der Mitte).
  Die Abweichung zum Lenken ist dann auf `STEER_GRID_MAX_CM` (2 cm) begrenzt, also nur schwache Lenkung (vorher bis 14 cm Abweichung und 71 dps in die
  Wand, Lauf 14:12). `Steering.unexpected` zählt solche Messungen, `unerwartet_links/rechts` stehen in den Lenkwerten. **Verwerfen** statt Begrenzen wurde
  getestet und ist **schlechter**: die Simulation hat lange gleichmäßige Wände in 49 cm Abstand (Roboter 14 cm neben der Mitte in einem offenen Raum), mit
  Verwerfen stiegen die Kartenwidersprüche (erzeugte Labyrinthe 1,9 auf 7,3 je Lauf). Im Modus „both“ (zwei nahe Wände) gilt die Begrenzung nicht.
- **Rückzug in Stufen** (entschieden 2026-11-17, Vorgabe Projektinhaber: leichtes Wegdrehen und neu anfahren, nach dem 2. Fehlschlag nochmal probieren):
  Schleift er an einer Seitenwand, rutscht er vorne oder fehlt der Fortschritt am Fahrtende, gibt es bis zu `CONTACT_MAX_TRIES` (2) Rückzüge, also bis zu
  drei Versuche je Fahrt, danach wie bisher „Ketten blockiert“ (zurück, `BLOCKED`; der Explorer trägt eine Wand erst beim 2. `BLOCKED` auf einer bekannt
  offenen Kante ein). **1. Rückzug:** `CONTACT_BACK_CM` (5) zurück und `CONTACT_ANGLE_DEG` (8°) wegdrehen. **2. Rückzug:** erst geradedrehen (zurück in die Richtung vom Fahrtbeginn, sonst fährt er schräg blind zurück), dann ganz zurück zur sicheren Stelle
  (Fahrtbeginn: der Weg ist frei befahren), dort Abstand vorne neu messen (Trace `neu_gemessen`), die Fahrt beginnt von vorn (`base` = 0, die Encodersumme stimmt
  nach rutschenden Ketten nicht mehr), anders wegdrehen. Wie weit zurück, bestimmt `_way_back`: der echte Weg aus der Abnahme des Abstands vorne, wenn eine
  Wand in Reichweite ist und der Wert zur Encoderstrecke passt (sonst Encoderstrecke, höchstens eine Kachel); rutschende Ketten zählen mehr Strecke, als er
  fährt, hinten ist kein Sensor. Dieselbe Berechnung gilt für das endgültige „Blockiert“ (vorher fuhr er die ganze Encoderstrecke zurück, auch hinter den
  Start). **Wegdrehen:** schleift eine Seite, dreht jeder Versuch von dieser Wand weg; ist die Seite unbekannt (Rutschen, kein Fortschritt), zuerst nach
  links (`RETRY_FIRST_TURN` = −1, die rechte Kette driftet nach rechts, solange `MOTOR_TRIM_RIGHT` nicht eingemessen ist; rechts vorne hing er), im 2. Rückzug
  nach rechts. Die Winkel gelten gegen die Richtung beim Fahrtbeginn (`retry_angle`, im 2. Rückzug aus der Linksstellung 16°). **Am Fahrtende** dreht er die
  Rückzugsdrehung zurück, wenn kein Wandbezug den Schrägstand schätzen kann (sonst gilt die Schätzung); ebenso vor dem Zurückfahren bei „Ketten blockiert“ und bei
  Schwarz/Rot erkannt (nach einem Rückzug dieser Fahrt), damit der Explorer nie von einer verdrehten Richtung ausgeht. Trace `schräglage` hat `rueckzug_winkel`. Trace
  `rueckzug` (versuch, grund, zurück, drehung, winkel, voll). Das Rutschen vorne drehte vorher nicht weg, es setzte 5 cm gerade zurück und fuhr dieselbe Linie
  nochmal (im Lauf 14:12 dreimal in drei Sekunden). Nur `forward`.
- **Simulation dieser Änderungen** (2026-11-17, Drift, Rauschen, Schlupf, Kettenfaktor; gespeicherte Labyrinthe 12 Seeds, „gross“ 60 Seeds, dazu 24 erzeugte 8×7-Labyrinthe
  mit freistehenden Wänden, Seed 100-123): einfach, sonderboeden, offener_raum unverändert 12/12 (Zeit +0,2 bis +1,2 s); „gross“ fertig 30/60 → 32/60, erkundet 88,1 →
  90,9 %, Abbrüche 22 → 18, Kartenwidersprüche 12,2 → 15,6 (streut stark: gleich viele Läufe besser wie schlechter, die Labyrinthe sind chaotisch; Zwischenstände 12,7 bis 16,8);
  erzeugte Labyrinthe erkundet 76,9 → 83,6 % (sie werden in 8 Minuten nie fertig), Abbrüche 7 → 4, Widersprüche 5,5 → 1,5, „Rutscht“ 35 → 27. Gemessen nach der letzten Korrektur
  (Zurückdrehen bei allen Ausgängen, Geradedrehen vor dem 2. Rückzug). Der Gewinn kommt aus den Rückzugsstufen (alle Varianten mit ihnen um 83 %), die
  Seitenwert-Begrenzung hält die Widersprüche niedrig. Der Encoder-Filter spielt in der Simulation keine Rolle (kein Lesefehler nachgebildet). **Nicht auf dem echten
  Roboter geprüft.**
- **Wandmuster-Abgleich, BLOCKED ohne Fahrt, Freigabe, Haltepunkt-Sprung** (entschieden 2026-11-18, Vorgabe Projektinhaber: „bau den Rest ein“, nach dem Befund des Laufs 15:13, siehe „Offene Fragen“):
  - **Abgleich bei jeder Ankunft auf einer besuchten Kachel** (`Explorer._check_tile`): die Wände werden gemessen (`read_walls`, vorne meist gratis aus `_front_fresh`) und mit den bekannten Kanten der
    Karte verglichen. Widersprechen mindestens `LOCATE_MISMATCH` (2) Kanten, sucht `_locate` unter den besuchten Kacheln bis `LOCATE_RADIUS` (2, Manhattan) eine, deren bekannte Kanten (mindestens
    `LOCATE_MIN_EDGES` 2) alle zur Messung passen. **Genau eine** passende Kachel: Position wird dorthin korrigiert („Position korrigiert: A -> B (Wandmuster passt dort)“, `explorer.relocations`, Trace `abgleich`, die
    Kacheln kommen in die Widerspruchsliste), `_forward` gibt False zurück (neu planen). Keine oder mehrere (z.B. gleiche Gänge): Position bleibt, die Messung zählt nur als Stimmen (wie bisher).
    Grund: Fehler der Wegstrecke (Fahrten endeten zu kurz/zu weit) verschieben die angenommene Position um eine Kachel, die Karte passt dann nicht mehr zu den Sensoren. Die Blickrichtung wird als richtig angenommen
    (Drehungen sind genau; mit Gyro später ohnehin). Der Abgleich kostet bei jedem Wiederbesuch eine Seitenmessung.
  - **BLOCKED vor der Fahrt** (`MoveResult.measured` = True: `RealRobot.forward` meldet Wand vorne unter `WALL_THRESHOLD_CM` schon vor dem Losfahren, auch `SimRobot`): zählt **nicht** in `mark_blocked`
    (zwei gleiche Messungen ohne Fahrt sind keine zwei Belege; im Lauf 15:13 trugen sie in 0,24 s die einzige Verbindung als Wand ein). Stattdessen `_check_tile` (frisch messen, Abgleich, ggf. Position
    korrigieren); bleibt die Position, gilt die frische Messung: Kante wird Wand (hart), Eintrag in `explorer.block_walls`. Das Festfahren (Stillstand, BLOCKED ohne `measured`) behält die Regel „erst beim 2. Mal Wand“.
  - **Freigabe statt Abbruch** (`Explorer._relax_map`): findet der Explorer keinen Weg (zu einer Grenzkachel oder zum Start), werden durch BLOCKED gesetzte Wände auf Kanten, über die er schon gefahren ist (`explorer.traversed`),
    einmal je Kante wieder als offen angenommen (`explorer.relaxed`), die Kacheln kommen in `resense`, dann wird neu geplant. Erst wenn das nichts bringt, endet der Lauf wie bisher mit „abgebrochen“.
  - **Haltepunkt-Sprung** (`RealRobot.forward`): wächst der Abstand vorne um mehr als `FRONT_JUMP_CM` (15) gegen die Fahrt (anderes, fernes Echo durch eine Lücke, liegt nicht im Kachelraster), zählen danach Messungen
    über `FRONT_FAR_CM` (45) nicht mehr für den Haltepunkt (`stop_at` bleibt); Messungen darunter (Wand wirklich nah) zählen wie immer. Vorher fiel `stop_at` auf die Toleranzgrenze (22 cm): Fahrten endeten
    8-11 cm zu kurz, die nächste ebenso zu weit. Nur `forward` (nicht `backward`); zurückgesetzt nach jedem Rückzug. Tests `FarEchoTest`.
  - **Simulation** (Kachelweiser `SimRobot`, heimlich zwei Kacheln statt einer bei der n-ten Fahrt): „einfach“ mit Abgleich 5 von 5 Läufen fertig, ohne Abgleich 0 von 5 (abgebrochen), „offener_raum“ und „sonderboeden“ unverändert
    (offener Raum: gleiche Muster, nicht eindeutig). Fahrphysik-Matrix siehe unten. **Nicht auf dem echten Roboter geprüft.** Tests `PositionCheckTest`, `FarEchoTest`.
- **Reiter „Einstellungen“ (Lenkung)** (entschieden 2026-11-10, Vorgabe Projektinhaber): fünfter Reiter, stellt die Stärke der
  Lenkung beim Geradeausfahren ein: `STEER_KP` (Lenkstärke), `STEER_KD` (Dämpfung), `STEER_MAX_DPS` (größte Lenkung),
  `STEER_SLEW_DPS_PER_CM` (Lenkänderung); Liste, Bereiche und Hilfetexte in `config.STEER_SETTINGS`. Regler + Zahlenfeld,
  „Speichern“, „Auf Standard zurücksetzen“. Gespeichert werden nur Abweichungen von `config.py` in **`data/settings.json`**
  (neue Datei, freigegeben); fehlt der Eintrag oder die Datei, gilt `config.py`. `config.read_settings/write_settings`
  prüfen Namen und Bereich (Webseite lehnt Werte außerhalb mit Meldung ab, Datei wird ganz oder gar nicht ersetzt).
  Der Roboter liest die Datei **vor jeder Fahrt** (`RealRobot.apply_settings`, nur wenn `settings_file` gesetzt ist, also
  nur in `main.py`; die Simulation und die Tests nutzen `config.py`), neue Werte gelten also ab der nächsten Kachel, auch im
  Lauf, kein Neustart nötig. Aufzeichnung: das Lesen (`robot.load_settings`) ist ein aufgezeichneter Eingang, beim Nachrechnen
  werden dieselben Werte wieder eingesetzt. Weitere `STEER_*`-Werte (D-Fenster, Encoder-Faktor, Breiten-Wächter) sind
  bewusst nicht einstellbar; bei Bedarf in `STEER_SETTINGS` ergänzen.
- **Drift-Ausgleich Kettenfaktor** (entschieden 2026-11-11, Vorgabe Projektinhaber): Die rechte Kette legt pro Encodergrad weniger Weg
  zurück als die linke (ca. 10° nach rechts auf 98,5 cm bei gleichen Encodern). `config.MOTOR_TRIM_RIGHT` (Standard 1,0) ist der
  Faktor für die Drehzahl der rechten Kette (> 1 = rechts schneller). Wirkt **nur beim Geradeausfahren** (`RealRobot.forward` und
  `drive_cm`, über `_straight`), nicht beim Drehen (`_rotate`, `MOTOR_DEG_PER_90` ist so eingemessen). Lenkung: links = Tempo − Korrektur,
  rechts = (Tempo + Korrektur) · Faktor. **Encoder-Umrechnung:** überall beim Geradeausfahren, wo links und rechts verglichen oder gemittelt
  werden, zählt rechts als (r − r0) / Faktor (`_eff`, `_travelled`: Gleichlauf, Lenkung im Modus „encoder“, Strecke, `HeadingEstimate.track`).
  Der Faktor wird zur Laufzeit aus `config` gelesen, steht im Kopf der Aufzeichnung; keine neuen Hardware-Eingänge, Nachrechnen bleibt 1:1.
  **Einmessen:** `python3 -m tools.test_motors drift` (Roboter fährt `DRIFT_TEST_CM` = 100 cm nach Encoder, danach Winkel oder seitlichen
  Versatz s eingeben, θ ≈ atan(2·s/D) bei Versatz): neuer Faktor = alter · (1 + θ_rad · `TRACK_WIDTH_CM` / D) (`TRACK_WIDTH_CM` = 15 cm
  Kettenmitten), Ausgabe als Zeile für `config.py`; Lauf wiederholen, bis er gerade fährt. **Wert noch nicht eingemessen** (Standard 1,0,
  erwartet ca. 1,03–1,045). Die Simulation bildet die Drift mit `DRIFT_BIAS` (4,3 %) nach; Faktor 1/(1 − 0,043) gleicht sie aus
  (Richtungsfehler je Kachel ohne Lenkung 4,98° statt 1,38°). **Messergebnisse aus der Simulation** (ermittelt 2026-11-11, Erkundung
  mit Drift, Rauschen und Schlupf): Läufe komplett „einfach“ 15/24 mit Faktor statt 9/24 ohne, „sonderboeden“ 11/16 statt 1/16;
  ohne Drehfehler (Auslaufen/Schlupf beim Drehen) 21/24 bzw. 16/16. `ExploreTest.test_noise_and_slip` läuft jetzt mit Drift und Faktor.
- **Ultraschall komplett ausgefallen erkennen** (entschieden 2026-11-10, Vorgabe Projektinhaber): Am 2026-11-10 lieferten
  alle drei Sensoren gleichzeitig fast nur „kein Echo“ (Aufzeichnung 14:23: vorne 162 von 170 ohne Echo, die übrigen
  Werte nur 2,6–8 cm = Störimpulse; derselbe Code lief nach dem Neustart normal) und der Roboter fuhr blind acht Kacheln
  geradeaus, weil „kein Echo“ = „keine Wand“ gilt. Ursache vermutlich Wackelkontakt an der gemeinsamen Versorgung.
  Jetzt: Melden alle drei Sensoren in einer Wandmessung kein Echo, zeigt die Webseite die Warnung `US_BLIND_WARN`
  (im Stand sofort, im Lauf ab der ersten solchen Messung). Bei `US_BLIND_STOP` (2) solchen Messungen hintereinander
  hält der Roboter an, **seit 2026-12-02 ohne den Lauf zu beenden**: Motoren stromlos, Aktion „Ultraschall ausgefallen“, er misst alle
  `US_BLIND_RETRY_S`, bis ein Sensor wieder antwortet, und fährt dann weiter (Taster und Zeitlimit wirken; vorher `SensorsBlind`, Lauf beendet).
  Ein Sensor mit Echo genügt, damit nichts passiert.
- **Einzelner Ultraschallsensor ausgefallen** (entschieden 2026-12-02, Vorgabe Projektinhaber: seine Seite darf nicht als „offen“ in die Karte; Erkennung **beides**
  (lange kein Echo + Widerspruch zur Karte), Folge **unbekannt + nachmessen**): „kein Echo“ hieße sonst „keine Wand“.
  - **Lange kein Echo** (`hardware/drive_math.EchoWatch`, im `RealRobot` als `echo_watch`): ausgefallen, wenn seit dem letzten Echo des Sensors mindestens `US_SILENT_MOVES` (2)
    Fahrten, `US_SILENT_TURNS` (1) 90°-Drehungen und `US_SILENT_MIN` (10) Messungen ohne Echo vergangen sind (ein funktionierender Sensor sieht im Labyrinth fast immer eine Wand);
    wieder da nach 2 Echos hintereinander mit höchstens `US_BACK_TOL_CM` (5) Unterschied. Jede Messung (`us.measure`, auch in `median`/`read_all`) wird gemeldet, die Messungen von
    `poll_sensors` (nicht aufgezeichnet) nicht; Zurücksetzen bei `start_clock`/`reset`. `read_walls` liefert für den ausgefallenen Sensor `None` (unbekannt) statt `False`.
    Traces `us_ausfall`, `us_zurück`; `RealRobot.us_warning()` = Warntext.
  - **Widerspruch zur Karte** (`Explorer._trusted`): meldet ein Sensor „offen“ an einer sicheren Wand (Stimmen >= `WALL_VOTE_HARD` − 1, nicht durch „Blockiert“ gesetzt), während alle anderen
    Sensoren mit bekannter Kante zur Karte passen (sonst ist eher die Position falsch), zählt das; nach `US_MAP_MISSES` (2) hintereinander wird er ignoriert (`explorer.ignored`), bis er
    wieder eine Wand an einer sicheren Wand meldet. Traces `sensor_widerspruch`, `sensor_zurück`.
  - **Unbekannt statt offen:** `None` gibt keine Stimme (`_sense_walls`) und zählt nicht im Wandmuster-Abgleich (`_mismatches`, `_locate`). `RobotInterface.read_walls` darf `None` liefern.
  - **Nachmessen** (`Explorer._fill_unknown`, vor jeder Planung): hat die Kachel wegen eines ausgefallenen Sensors unbekannte Kanten, dreht er (R, L oder RR, die Drehung mit den meisten
    nachgemessenen Kanten) und misst mit einem funktionierenden Sensor, höchstens 3 Mal, nur wenn die Zeit für Drehung und Heimweg reicht. Trace `nachmessen`.
  - **Webseite:** `main.state_msg` zeigt `us_warning()` (nur wenn nicht „alle blind“) und für `explorer.ignored` eine eigene Warnung.
  - **Simulation:** `SimUltrasonic.dead` (Menge von Seiten ohne Echo). **Messung** (Fahrphysik, Drift, Rauschen, Schlupf, Kettenfaktor, Gyro, 12 Seeds, Skript im Scratchpad, ohne/mit Erkennung):
    alle Sensoren heil: einfach, sonderboeden, offener_raum unverändert 12/12, 0 Widersprüche, gleiche Zeit (**kein Fehlalarm**). **Linker Sensor tot:** einfach 12/12 beide, Widersprüche 324 → 60,
    Zeit 212 → 154 s; offener_raum 12/12 beide, 349 → 91, 260 → 237 s; **sonderboeden 0/12 → 9/12, falsche Wände in der Karte 84 → 6**, Widersprüche 324 → 46.
    **Grenze: vorderer Sensor tot** (4 Seeds): weiter 0/4 fertig (einfach 0/4 in beiden Fällen, mit Erkennung bricht er mit vielen falschen Wänden ab, statt nach 4 Kacheln festzuhängen).
    Ursache nicht die Karte: ohne Sensor vorne fährt `forward` nur nach Encoder (kein Halt im Kachelraster, kein Wanderkennen vor der Fahrt, `DRIVE_SLIP` 12 %), die Position läuft weg,
    und `_fill_unknown` dreht an fast jeder Kachel (ca. 8 s). Behebung (z.B. Halt nach Seitenwänden/Gyro, Encoder-Faktor lernen) wäre eine eigene Entscheidung des Projektinhabers (Regel 4).
  - Tests: `EchoWatchTest`, `DeadSensorRobotTest`, `ProgramTest.test_state_has_warnings_…` (`tests/test_robot.py`), `DeadSensorTest` (`tests/test_explorer.py`, `tests/test_sim_hardware.py`),
    Nachrechnen eines Laufs mit Ausfall 1:1 (`RunLogTest.test_replay_with_dead_ultrasonic_is_identical`). Ganze Suite 416 Tests grün. **Nicht auf dem echten Roboter geprüft.**
- **Farbsensor einmessen** (entschieden 2026-11-04): `call.py --rgb` misst alle fünf Bodenfarben (Weiß, Schwarz, Blau,
  Silber, Rot; Blau/Silber/Rot überspringbar), einzelne Farben können neu eingemessen werden, danach Live-Erkennung. Seit 2026-11-11 mit Streuung (siehe unten).
- **Farbsensor: Erkennung mit Streuung** (entschieden 2026-11-11, Vorgabe Projektinhaber): Vorher ein Rohwert je Farbe und „nächste Farbe
  ohne Grenze“; ein helleres Weiß wurde so zu Silber (unterscheiden sich nur in der Helligkeit), nie „unsicher“.
  - **Einmessen** (`tools/calibrate_color.py`, `call.py --rgb`): je Farbe `COLOR_CAL_SAMPLES` (20) Messungen im Abstand der Integrationszeit,
    daraus Mittel und Standardabweichung der vier Merkmale (`features`: 2r/c, 2g/c, 2b/c, c/Weiß-c). `data/colors.json` hat weiter
    `settings` und `colors` (Rohmittel, für Anzeige/Kompatibilität) und neu `"stats": {Farbe: {"mean": [4], "std": [4]}}`. Einzelne Farben neu
    einmessen: die Statistik der anderen bleibt; wird Weiß neu gemessen, wird die Helligkeit der anderen auf das neue Weiß umgerechnet.
    Hinweis nach dem Einmessen (`warn_close`), wenn zwei Farben weniger als `COLOR_MIN_SEPARATION_SIGMA` (4) Sigma auseinanderliegen
    (Streuung je Merkmal: die größere der beiden, nicht unter `COLOR_STD_MIN`).
  - **Erkennen** (`hardware/color_sensor.py`, `classify`): normierter Abstand d = √Σ((f − Mittel) / max(Streuung, `COLOR_STD_MIN`))² je Farbe,
    `COLOR_STD_MIN` = (0,02; 0,02; 0,02; 0,05) (Anteile R, G, B; Helligkeit). Die nächste Farbe gewinnt; ist ihr Abstand größer als
    `COLOR_REJECT_SIGMA` (6), ergibt `classify` None („unsicher“): `read_tile` liefert dann NORMAL, `last_color` ist None.
  - **Datenstruktur:** `ColorSensor.calibration` bleibt ein Dict Farbe → Rohmittel; die Streuung steht darin unter dem Schlüssel `_stats`
    (nur wenn sie für alle Farben da ist). So steht sie auch im Kopf der Aufzeichnung und beim Nachrechnen zur Verfügung, ohne `run_log.py`
    oder `replay_run.py` zu ändern. Alte Aufzeichnungen (ohne `_stats`) rechnen mit dem alten Verfahren.
  - **Alte Kalibrierung ohne `stats`:** altes Verfahren (nächste Farbe, nie None) und Warnung „Farbkalibrierung ohne Streuung, bitte neu
    einmessen“ (`load_calibration`, steht auf der Webseite). **Die neuen Werte gelten erst nach dem nächsten Einmessen** (alle Farben, `python3 call.py --rgb`).
  - Simulation: `SimColorSensor` erzeugt synthetische Streuung (3 % der Merkmale). Tests `ColorClassifyTest` (nachgebauter Sensor).
  - **Nicht auf dem echten Roboter geprüft.** Schwellen (`COLOR_STD_MIN`, 6 Sigma verwerfen, 4 Sigma Mindestabstand) sind Schätzwerte; mit
    den ersten echten Streuungen prüfen. Beachten: Weiß und Silber liegen bei der Mindeststreuung 0,05 nur ca. 10 Sigma auseinander, ein
    Weiß mit +20 % Helligkeit zählt noch als Weiß, +40 % ist Silber.
- **Kamera vorne** (entschieden 2026-11-18, Vorgabe Projektinhaber: zweite Kamera für die Orientierung, später kommt eine Pi AI Cam zur Wand
  für Opfer): **Camera Module v1 (OV5647)**, CSI, festes Fokus, ca. 54° x 41° (kein Weitwinkel; für den Toten Winkel an den Ecken wäre ein
  Weitwinkelmodell, z.B. Module 3 Wide, besser). Montage (Angabe Projektinhaber 2026-11-18): **4,5 cm hoch**, an der **vorderen Kante, 5 cm von der rechten Ecke nach links versetzt** (also ca. 4,75 cm rechts
  von der Mittellinie des 19,5 cm breiten Roboters), zurzeit geradeaus gerichtet (Neigung nach unten noch offen), **kopfüber eingebaut: `CAM_ROTATE_180`**. Der seitliche Versatz
  verschiebt alle Bildwinkel (Wand links wirkt weiter weg als rechts); bei der späteren Auswertung (Schrägstand, Kanten) einrechnen. Ursprünglicher Vorschlag: mittig 8-12 cm hoch, 15-25° nach unten geneigt.
  Bibliothek `picamera2` (apt `python3-picamera2`, bringt numpy und PIL mit). **Stufe 0: nur Anzeige, die Fahrsteuerung nutzt die Kamera nicht.**
  - `main.py` hält die Kamera offen (`CameraFeed`, eigener Thread, 320x240, `CAM_FPS` 15) und wertet jedes Bild aus (`vision/analysis.py`: senkrechte Kanten =
    Wandende/Ecke mit Winkel, Linien Boden/Wand per RANSAC, Bodenausschnitt vor dem Roboter, Bildbewegung, zu dunkel). Bild (JPEG, base64) und Auswertung
    gehen als **Binärnachricht** (JSON) `{"type": "cam", ...}` über `/robot` an die Webseite (Binär = flüchtig, wird nicht als „letzter Zustand“ in `RobotRelay.last` gemerkt) und
    **nur wenn ein Browser zuschaut** (`CAM_PUBLISH_S`): `web/server.py` meldet dem Roboterprogramm bei jedem Zu-/Abgang eines Browsers `{"cmd": "viewers", "count": n}`
    (`RobotRelay.sync_viewers`), ohne Zuschauer wird nicht kodiert. Langsame Browser überspringen Bilder (`send_cam`, Warteschlange unter 4). Ansicht „Roboter“: Abschnitt „Kamera vorne“ in der Seitenleiste
    mit Live-Bild, Einzeichnung (gelb Boden/Wand-Linien, blau senkrechte Kanten, weißer Kasten = Boden vor dem Roboter) und Zahlen.
  - Fehlt die Kamera oder `picamera2`: Warnung auf der Webseite, der Roboter läuft normal (alle 2 s neuer Versuch). `CAM_ENABLED = False` schaltet sie ab.
  - Die Kamera gehört dem Roboterdienst: andere Programme (`rpicam-*`, Tests) erst nach `sudo systemctl stop robocup-robot`.
  - **Aufzeichnung ab Laufstart** (entschieden 2026-11-18, Vorgabe Projektinhaber: Debug-Modus mit maximaler Auflösung für die ersten Läufe, danach prüfen, ob es mit
    weniger geht): `main._run` startet sie direkt nach `rec.start_run` (`CameraFeed.start_recording`) und beendet sie vor `rec.stop`; vor dem Lauf und danach wird nichts
    aufgezeichnet. `config.CAM_RECORD_MODE`: **„debug“** = Rohbilder in voller Sensorgröße (`CAM_DEBUG_SIZE` 2592x1944, `CAM_DEBUG_FPS` 1,0 = ca. 480 Bilder je Lauf,
    JPEG `CAM_DEBUG_QUALITY` 92; gemessen ca. 390-470 KB je Bild im dunklen Raum, also ca. 200-250 MB je Lauf), „normal“ = `CAM_SIZE` mit `CAM_REC_FPS` (5), „aus“.
    Die Kamera läuft dafür mit zwei Strömen (groß für die Aufzeichnung, klein 320x240 vom ISP für die Auswertung): 15 Bilder/s Auswertung laufen unverändert
    weiter (gemessen 15,2 bei 1 Vollbild/s). Dateien: `logs/<Datum>_<Uhrzeit>.cam` (JPEGs hintereinander, Rohbilder ohne Einzeichnung) und je Bild eine Zeile `cam` im
    Lauf-Log: `t` (Schreibzeit), `ct` (Aufnahmezeit, Uhr wie alle Einträge), `off`/`len` (Lage in der .cam-Datei), `w`/`h`, `det` (Auswertung des kleinen Bilds, Koordinaten
    dort). Kodieren und Schreiben in einem eigenen Thread (`CamRecorder`), wartende Bilder über 3 werden verworfen und gezählt (die Fahrt hat Vorrang). Unter
    `CAM_REC_MIN_FREE_MB` (2000) freiem Platz (beim Start und alle 50 Bilder) wird nicht (mehr) aufgezeichnet, Warnung auf der Webseite. Nichts wird automatisch gelöscht.
    Das Nachrechnen (`tools/replay_run.py`) ignoriert die Zeilen `cam`; sobald die Auswertung die Fahrt steuert, kommen ihre Werte als aufgezeichneter Eingang dazu.
  - **Auswerten ohne das Session-Limit zu sprengen** (Vorgabe Projektinhaber: ca. 500 Bilder je Lauf): Bilder nie einzeln ansehen. `python3 -m tools.cam_review stats` (Tabelle als
    Text), `sheet` (Kontaktbogen: viele Bilder verkleinert mit Zeit, Aktion und Einzeichnung in EINEM Bild; `--events` = Bilder um Rutscht/Schleift/Kein Fortschritt/
    Rückzug/Blockiert), `frame <Zeit>` (ein Bild voll). Neue Auswertung/Schwellen offline mit Skripten über alle Bilder rechnen und nur Zahlen ansehen; Bildansicht an Haiku-Agenten
    geben (Regel 7), die nur Text zurückmelden. Ausgaben in `logs/review/`.
  - Die Erkennung sind Kandidaten (weiße Wände auf weißem Boden, kontrastarm, Licht), Schwellen `CAM_*` in `config.py` mit echten Bildern abstimmen.
    Farbreihenfolge (`BGR888` = Bytes [R, G, B]) und Kantenwerte noch nicht an echten Labyrinthbildern geprüft. Tests `tests/test_vision.py` (künstliche Bilder).
  - **Ziel der Kamera (Vorgabe Projektinhaber 2026-12-01):** Sie soll **Bodenwellen („Bumper“) und Brücken** (und ähnliche Hindernisse/Höhenänderungen im Feld) erkennen. Noch nicht umgesetzt; heute nur Anzeige und Aufzeichnung (Stufe 0). Zu klären, wenn es angegangen wird: Einbauhöhe/Neigung (bei 4,5 cm Höhe geradeaus sieht sie fast nur Wände, für den Boden vor dem Roboter müsste sie nach unten geneigt oder höher sitzen), Zusammenspiel mit Gyro (Neigung über den Beschleunigungssensor, vorgemerkt) und der Rampen-/Bodenwellen-Regeln 2027 (`docs/regelwerk_2027.md`, `docs/perfekter_lauf.md`).
  - Geplante Stufen: (1) Bildbewegung als Fortschrittsprüfung, (2) Wandende-Warnung im Toten Winkel, (3) Schrägstand/Versatz aus den Wandlinien, (4) Bodenfarben-Vorausschau.
- **Exit-Signal:** wird ignoriert (keine Blinkhardware), der Roboter bleibt am Start einfach stehen.
- **Ablauf:**
  - Beim Booten startet `main.py` (systemd) und wartet auf **K1** (Start).
  - **Kalibrierzeit nur bei Doppeldruck** (entschieden 2026-11-10, Vorgabe Projektinhaber): **einmal K1 = Start ohne die 40 s**
    (Uhr startet bei 0:00), **zweimal K1 schnell hintereinander = mit 40 s** (Uhr startet bei 0:40, wie vorher immer).
    Nach dem ersten K1 wartet er `START_DOUBLE_S` (1 s) auf ein zweites K1 und startet erst danach (Start verzögert sich
    um diese Sekunde, Entscheidung Projektinhaber). Gilt auch für den Neustart nach „Fertig“. Die Entscheidung steht in der
    Aufzeichnung (`flow` „calibrate“), alte Aufzeichnungen ohne den Eintrag rechnen mit 40 s. Die Simulation rechnet weiter
    immer mit 40 s.
  - **K2** (Stopp): Lauf abbrechen, Motoren aus, zurück in den Zustand wie nach dem Booten
    (Karte leer, wartet auf K1). Das Programm selbst läuft weiter.
  - **K3** (Lack of Progress): Roboter hält an und wartet. Nach dem Umsetzen nochmal **K3** → weiter.
    Er nimmt an, dass er auf dem letzten besuchten Checkpoint steht, mit der Blickrichtung, mit der er
    dort zuletzt angekommen ist. Ohne Checkpoint: am Start, Blickrichtung wie zu Beginn des Laufs.
    Die Karte bleibt.
- **Zwei Programme**, beide per systemd beim Booten gestartet:
  `robocup-web.service` (Webseite, `python3 -m web.server`) und `robocup-robot.service` (`main.py`).
  `main.py` verbindet sich per **WebSocket** mit `ws://localhost:8000/robot` und schickt jede Änderung.
  Der Roboter fährt auch, wenn die Webseite nicht läuft, und verbindet sich später neu.
- **Webseite, Ansicht „Roboter“:** Live-Karte des echten Roboters, aktuelle Aktion, erkannte Dinge
  (Wände, Boden, Checkpoints), Sensorwerte, Ereignisse. Daneben bleibt die Ansicht „Simulation“.
- **Gefahrenzone beim echten Roboter:** auf der Webseite vor dem Lauf wählbar, sonst `config.RED_MODE`.
- **Lüfter (entschieden 2026-11-03):** **eigene Regelung in Python** (`hardware/fan.py`, eigener Thread in
  `main.py`, alle `FAN_INTERVAL_S`). Stufen ab **45 / 52 / 60 / 68 °C** (Leistung 75 / 125 / 175 / 250 von 255,
  wie die Kernel-Stufen), 5 °C Hysterese. Lesefehler oder ab 75 °C: volle Leistung.
  Der Kernel kann auf diesem Pi nicht auf Fremdsteuerung umgestellt werden (nur `step_wise`). Darum schaltet
  `robocup-robot.service` beim Start die Kernel-Regelung ab (`thermal_zone0/mode = disabled`) und gibt
  Schreibrechte auf den Lüfter; beim Beenden oder Absturz schaltet systemd sie wieder ein, dann regelt der
  Kernel normal. `main.py` von Hand gestartet: nur Anzeige, der Kernel regelt.
  Webseite (Roboter-Ansicht): CPU-Temperatur oben, Abschnitt „System“ mit Drehzahl, Stufe, wer regelt.
- **Aufzeichnung jedes Laufs (entschieden 2026-11-03):** damit ein Lauf ohne Verbindung danach 1:1
  nachvollzogen werden kann.
  - Automatisch von K1 bis Ende/K2 nach `logs/<Datum>_<Uhrzeit>.jsonl.gz` (JSON-Zeilen, gzip). Wird laufend
    auf die Karte geschrieben, bei Stromausfall ist alles bis kurz davor lesbar. **Nichts wird automatisch gelöscht.**
  - **Eingänge an der Hardware-Grenze:** jeder Aufruf von Uhr (`monotonic`/`sleep`), Encoder, Motorbefehle,
    Ultraschall (mit Echo-Pulsbreite), Farbsensor-Rohwerte, Taster (Unterbrechung, Antwort im Lack of Progress).
    Kopf: Datum, Git-Stand, alle `config`-Werte, Farbkalibrierung, gemessene Gangbreite, Gefahrenzonen-Modus.
    Aufrufe für die Webseite (Akku, Motorleistung, Anzeige im Stand) zählen nicht dazu.
  - **Zusätzlich alle Rechenwerte:** Lenkung (Messung, welche Seite zählt, B, Abweichung, Schräg, P/D, Korrektur),
    Haltepunkt, Strecke, Farbprüfung, Drehen, Schrägstand-Schätzung, Wände, Planung (Ziele, Aktionen,
    Zeitschätzung), der Zustand wie auf der Webseite (alle `ROBOT_PUBLISH_S`), Ereignisse, Fehler mit Traceback.
  - **Nachrechnen:** `python3 -m tools.replay_run [Datei]` lässt den echten Code mit den aufgezeichneten
    Eingängen nochmal laufen und vergleicht jeden Motorbefehl und Rechenwert (meldet die erste Abweichung).
    Dafür laufen alle Zeiten des Fahrcodes über die austauschbare Uhr (auch das Bodenmessen im Stand).
  - **Anschauen:** Webseite, dritter Reiter „Aufzeichnung“: Lauf auswählen, Zeitleiste (abspielen, spulen,
    Aktion vor/zurück), Karte, Werte und Rechnung zum Zeitpunkt, Diagramme, Rohdaten um den Zeitpunkt, Download.
- **Netzwerk / WLAN über die Webseite** (entschieden 2026-11-04, Vorgabe Projektinhaber: WLAN-Verbindungen anlegen,
  damit nicht immer ein Kabel nötig ist; **ist LAN da, wird LAN genutzt**):
  - **Vierter Reiter „Netzwerk“** (`web/index.html`, `web/app.js`, Code in `web/server.py`, Pfade `/api/network`,
    `/api/network/scan`, `/connect`, `/forget`): Status (LAN/WLAN, Netzname, IP, was genutzt wird), Netze in der Nähe
    suchen und verbinden, verstecktes Netz von Hand eintragen, gespeicherte Netze anzeigen und löschen.
  - **Technik:** NetworkManager über `nmcli` (ohne Shell, Argumentliste), nicht blockierend (`asyncio`, Zeitlimits).
    Das Passwort steht nur während des Aufrufs in der Befehlszeile, nie in Meldungen oder im Log; die Seite schickt
    gespeicherte Passwörter nie zurück. Unterstützt: offen, WPA/WPA2, WPA3 (SAE); nicht: Unternehmens-WLAN (802.1X), WEP.
  - **LAN hat Vorrang:** NetworkManager gibt LAN die Routenmetrik 100; Verbindungen, die die Seite anlegt, bekommen
    `ipv4/ipv6.route-metric` = `NET_WIFI_METRIC` (600) ausdrücklich. Beide gleichzeitig verbunden: der Pi nutzt LAN
    und ist trotzdem über beide Adressen erreichbar. Die Seite zeigt, was gerade genutzt wird.
    **WLAN-Energiesparen aus** (Vorgabe Projektinhaber 2026-11-04): Verbindungen der Seite bekommen
    `802-11-wireless.powersave` = `NET_WIFI_POWERSAVE` (2 = aus), damit die Live-Seite über WLAN nicht verzögert.
    Gilt nur für diese Verbindungen: das netplan-Profil „Immoh“ und die Schnittstelle selbst bleiben im Standard.
  - **Eigene Verbindungen:** heißen `robocup-<Netzname>` (`NET_WIFI_PREFIX`), laufen mit Autoverbinden und systemweit
    gespeichertem Passwort (`psk-flags 0`, geht auch ohne angemeldeten Benutzer). Nur diese kann die Seite löschen,
    und nur wenn sie gerade nicht verbunden sind (serverseitig geprüft, nicht nur im Browser). Schlägt das Verbinden
    fehl (z.B. falsches Passwort), wird die neu angelegte Verbindung wieder gelöscht. Gibt es für den Namen schon eine
    Verbindung, wird sie gestartet statt eine doppelte anzulegen. Verbindungen von netplan (z.B. „Immoh“) werden nur
    angezeigt und gestartet: netplan baut sie beim Neustart aus `/etc/netplan` neu.
  - **Rechte:** Der Dienst läuft ohne angemeldete Sitzung, die Systemregel von NetworkManager (polkit) erlaubt Änderungen
    aber nur lokal angemeldeten Sitzungen. Darum `robocup-network.rules` (nur `settings.modify.system`, `network-control`,
    `wifi.scan`, nur für `immo`). Einmal einrichten, siehe Befehle. Ohne die Regel zeigt der Reiter einen Hinweis mit dem
    Befehl (`can_change` aus `nmcli general permissions`).
  - **Kein Schutz** (Entscheidung Projektinhaber, wie der Rest der Seite): jeder im selben Netz kann Netze hinzufügen oder
    löschen, das Passwort geht unverschlüsselt (http) durchs lokale Netz. Im fremden Netz (Wettkampf) bewusst bedenken.
  - Tests: `tests/test_run_log.py` (`NetworkTest`, mit nachgebautem nmcli, nie das echte Netzwerk).
- **Akku und Verbrauch:** Der BrickPi3 misst nur Spannungen, keinen Strom. Die Webseite zeigt die
  **Akkuspannung in V** (oben in der Leiste, Warnung unter `config.BATTERY_LOW_V`) und statt des Stroms
  die **Motorleistung in % pro Kette** (vom BrickPi3, kein echter Stromwert). Ein Strommodul
  (z.B. INA226) wurde angeboten, ist aber vorerst nicht gewünscht.

### Aufzeichnungen verschlüsselt ins Repo (2026-12-01, Vorgabe Projektinhaber)

- Bei **jedem Commit** legt der lokale Git-Hook `.git/hooks/pre-commit` (liegt nicht im Repo, bei Neuklon neu einrichten: er ruft `python3 -m tools.media_crypt upload`
  auf und macht `git add media`; blockiert den Commit nie) alle neuen `logs/*.cam` und `logs/*.jsonl.gz` verschlüsselt nach `media/`. Dateien, die jünger als 120 s sind
  (laufende Aufzeichnung), bleiben für den nächsten Commit liegen.
- **Verfahren:** AES-256-GCM, 256-Bit-Zufallsschlüssel in `~/.robocup_media.key` (Rechte 600, **nur lokal, nie im Repo; ohne ihn sind die Daten unwiederbringlich verloren, Backup
  selbst anlegen, nicht ins Repo**). Teilschlüssel per HKDF-SHA256, Teile zu `MEDIA_CHUNK_MB` (64, GitHub-Grenze 100 MB je Datei), eigener Nonce je Teil, Dateikennung/Teilnummer/Anzahl
  als authentifizierte Zusatzdaten. Dateinamen im Repo = HMAC-Kennungen, Klartextnamen und SHA-256 stehen im verschlüsselten `media/manifest.enc`. **Sichtbar bleiben Anzahl und Größe der Teile
  und der Zeitpunkt der Commits.** Das Repo ist öffentlich und ein Push ist dauerhaft (Git-Verlauf): ein späteres Schlüsselleck öffnet alles, was je hochgeladen wurde.
- **Limit** `MEDIA_LIMIT_GB` (5): ist `media/` so groß, lädt das Werkzeug nichts mehr dazu und meldet es (die Dateien bleiben lokal in `logs/`). GitHub empfiehlt Repos unter 1 GB;
  Klonen wird mit der Zeit langsam. Ein Lauf im Debug-Modus sind ca. 10-70 MB (frühere Schätzung 200-250 MB gilt nur bei dunklem Raum und langen Läufen).
- Befehle: `python3 -m tools.media_crypt upload|list|verify|decrypt [Name ...] [--out Ordner]` (Standard `logs/restored/`). `verify` prüft alle Teile (Tags, Größe, SHA-256).
  Test mit manipuliertem Teil: wird erkannt.

### Aufteilung in kleinere Module (2026-11-16, Vorgabe Projektinhaber)

Damit mehrere Agenten parallel ändern können, wurden die großen Dateien ohne Verhaltensänderung aufgeteilt (Code nur verschoben,
Namen am alten Ort weiter importierbar): `hardware/robot.py` (991 → 695 Zeilen) → `hardware/steering.py`, `hardware/drive_math.py`;
`web/server.py` (1039 → 161) → `web/api.py`, `web/sim_session.py`, `web/recordings.py`, `web/network.py`, `web/settings.py`;
`web/app.js` (1493 → 43) → `common.js` + je Ansicht eine `view_*.js` (alle gewöhnliche Skripte mit `"use strict"`, Reihenfolge in
`index.html`; `server.py` liefert sie über `STATIC_FILES`); `tests/test_robot.py` und `tests/test_run_log.py` → je Modul eine Datei,
gemeinsame Nachbauten in `tests/fakes.py`. Geprüft: 180 Tests unverändert grün, Seite im Browser mit allen Reitern fehlerfrei,
Simulationslauf über den WebSocket. Außerdem: `main.py` beendet sich nicht mehr bei einer ungültigen Nachricht der Webseite
(vorher unbehandelte Ausnahme im Verbindungs-Task, jetzt Warnung im Log) und berechnet die Grenzkacheln je Zustand nur einmal.

### Robustheit des Roboterprogramms (2026-11-16, Vorgabe Projektinhaber nach der Durchsicht)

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

### Durchsicht 2026-12-02 (Fehler, doppelter Code, Vereinfachungen; Branch `claude/funny-brown-kabn1j`, Grundlage `c60dda2`)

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

Gefunden, **nicht behoben** (Entscheidung Projektinhaber, Regel 4), siehe „Offene Fragen“: „Fehlerfunde aus der Durchsicht am 2026-12-02“.

### Funde behoben, Ausfallsicherheit, Kamera-Prozess, Tests (2026-12-02, Vorgabe Projektinhaber)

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

### Effizienz und Programmiersprache (Messung 2026-12-02, Vorgabe Projektinhaber: „wo gibt es Gewinne, lohnt eine effizientere Sprache?“)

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

### Gestaltung der Webseite

- **Schlicht**, soll nicht nach typischer KI-Seite aussehen.
- Farben aus dem echten Feld: weiße Kacheln, erkannte Wände in **Holzton**, Roboter **LEGO-gelb**
  mit dunklem Pfeil, Bodenfarben schwarz/blau/silber/rot. Oberfläche kühles Grau, Schiefer-Dunkel als Text-/Knopffarbe.
- Keine Web-Schriften (Pi evtl. ohne Internet), Systemschrift, Zahlen mit fester Breite.
- Keine Karten mit Schatten, keine Großbuchstaben-Überschriften, keine Monospace-Labels, keine Verläufe.
- Hell- und Dunkelmodus, auf dem Handy einspaltig, reduzierte Bewegung wird respektiert.
- **Aufgeräumt am 2026-11-04** (Vorgabe Projektinhaber: „schicker, ohne unnötige Infos“), gleicher Stil, saubere Gruppierung:
  - **Entfernt:** die Labyrinth-Infozeile in der Simulation (Name, Seed, Größe, erreichbare Kacheln, davon floating,
    „nicht gespeichert“). Seed und Größe stehen weiter im Erzeugen-Formular und in der gespeicherten JSON-Datei, der
    Server schickt sie weiter mit; der Speichern-Knopf ist ausgegraut, wenn das Labyrinth schon gespeichert ist.
    Alles andere (Rohwerte, Abschnitt „System“, Hilfetexte) bleibt, bis der Projektinhaber etwas Weiteres benennt.
  - **Aufbau:** Ansichten als Reiter mit gelber Linie unter dem aktiven; Seitenspalte durch eine senkrechte Linie
    abgesetzt, ihre Abschnitte durch Linien getrennt (keine Kartenkästen); „Jetzt“-Zeile mit gelbem Balken wie der
    Roboter; Uhr mit großer Zeit; Akku und CPU als kleine Beschriftung über dem Wert; Ereignisse mit Trennlinien.
  - **Technik:** `color-scheme: light dark` (dunkle Eingabefelder im Dunkelmodus); auf Touchgeräten größere
    Tippflächen; auf schmalen Bildschirmen stehen die Reiter über die ganze Breite unter dem Titel.
  - **Achtung:** `.stage` bekommt kein Padding, die Karte (`MapCanvas.resize`) misst die Breite ihres Elternelements.
    Jede ID, die `app.js` mit `$("...")` anspricht, muss in `index.html` stehen, sonst bricht die Ansicht still ab.

### Zufallslabyrinthe (`simulation/maze_generator.py`)

- Erzeugt nach dem **Regelwerk 2026** (eine Ebene): Gänge mit Sackgassen und Schleifen,
  Foyers (offene Räume), freistehende Wände (Inseln/Floating Tiles), Gefahrenzone
  (komplett ummauert, rote Eingangskachel, blockiert nichts, Start nicht darin), Start beliebig.
- **Größe frei einstellbar** auf der Webseite; offizielle 2026-Feldgrößen als Vorschlag
  (8×7, 8×8, 9×8, 7×8, 4×12).
- **Anzahl** schwarz/blau/silber/Gefahrenzonen auf der Webseite einstellbar.
  Schwarze Kacheln werden nur so gesetzt, dass alle anderen Kacheln erreichbar bleiben („lösbar“).
- **Nicht** erzeugt (spätere Phase): Bodenwellen, Hindernisse, Treppen, Brücken, Rampen, Opfer.
- **Seed** für jedes Labyrinth (wiederholbar) + **Speichern-Knopf** (JSON in `simulation/mazes/`).

### Lauf-Regeln in der Simulation

- **Gefahrenzone:** Verhalten **vor jedem Lauf auf der Webseite wählbar**: zuletzt erkunden / meiden / normal.
- **Exit:** Der Heimweg plant 10 s Exit-Signal ein (Regel 5.6.12). Da der echte Roboter nicht blinkt,
  gibt es in der Fahrphysik **keinen Exit-Bonus** (der kachelweise Test-`SimRobot` zählt ihn noch).
- **Schiedsrichter in der Fahrphysik:** Kachel besucht, wenn die Robotermitte darauf ist. Schwarz befahren
  oder blaue Kachel vor 5 s verlassen = Lack of Progress (wird gezählt, der Lauf geht weiter).
- **Blau:** Bereits besuchte blaue Kacheln werden bei der Wegplanung **stark gemieden** (2026: −10 Punkte je Wiederholung).
- **Kalibrieren:** **40 s** der 8 Minuten gelten als verbraucht (Uhr startet bei 0:40).
- **Punkte nach Regelwerk 2026** werden live angezeigt.

### Regelwerk 2027 (gilt für den Projektinhaber, Vorgabe 2026-12-01) und Dokumentation in `docs/`

**Maßgeblich ist die Final-Fassung vom 2026-11-25** (https://junior.robocup.org/wp-content/uploads/2026/11/RCJRescueMaze2027-final.pdf), nicht der zuerst genannte Draft vom 2026-09-08. Volltext: `docs/quellen/`.
Wichtigste Folgen (Details und Stand in `docs/regelwerk_2027.md`, `docs/nicht_erlaubt_aktuell.md`, `docs/perfekter_lauf.md`, `docs/simulation_regelcheck.md`):
- **Kachel 26–32 cm je Feld** (4.1.2, 0 % Toleranz), Wände ≥ 12,5 cm, lichte Höhe 25 cm. **Der Roboter misst die Kachelgröße am Start** (entschieden 2026-12-01, Vorgabe Projektinhaber): `RealRobot._tile_sample` in `read_walls`: Gang = links + rechts + Sensorabstand
  (Roboterbreite − 2 · `US_SIDE_INSET_CM`), Raster = Gang + `WALL_THICKNESS_CM`, Median der ersten `TILE_SAMPLES` (10, seit 2026-12-02; vorher 3) Messungen zwischen zwei Wänden (`statistics.median`, bei gerader Anzahl das Mittel der beiden mittleren), begrenzt auf `TILE_RANGE_CM` (28–34 = Gang 26–32 + Wand), Übernahme ab `TILE_APPLY_MIN_DELTA_CM` (0,4);
  `config.apply_tile_size()` stellt `TILE_SIZE_CM`, `FRONT_CENTER_CM`, `SIDE_CENTER_CM`, `CORRIDOR_CM`, `CORRIDOR_MAX_CM` um (Halteraster, Lenkraster, Zentrieren lesen `config.*` beim Aufruf). Jeder Lauf beginnt wieder mit `DEFAULT_TILE_SIZE_CM` (30) (`start_clock`, `reset`, neuer Roboter),
  `TILE_AUTO = False` schaltet ab; Webseite zeigt „Kachelgröße (gemessen)“, Aufzeichnung `kachel`. Simulation (Feld mit Maß T, Roboter beginnt mit 30): **ohne Messung** 30 cm 4/4, 32 cm 4/4, 28 cm 0/4, 26 cm 2/4; **mit Messung** 27–34 cm je 4/4, 28 cm 4/4, 26 cm 2/4
  (**Forum geklärt 2026-12-01, Komitee Wiktor_L: „The tile is defined as the navigable area for the robot so the wall structures should not be considered for the width“** = 26–32 cm sind der Gang, Raster 28–34; der Drehkreis passt immer, Raster 26 gibt es nicht; Zitat nur aus Zusammenfassung der Forenseite, im Original gegenlesen, siehe `docs/drehstrategien.md`). Skript `logs/kachelmass_test.py`, Test `tests/test_tile_size.py`. **Nicht echt geprüft, Wanddicke 2 cm angenommen.**
- **Identification Light = Onboard-LED des BrickPi3** (entschieden 2026-12-01, Vorgabe Projektinhaber): `Motors.led(percent)` (`bp.set_led`, -1 = Firmware). **Im Lauf aus** (`start_clock` setzt 0, `reset` gibt an die Firmware zurück), `signal_exit` schaltet sie am Start `EXIT_LIGHT_S` (6 s, Regel: mindestens 5 s) als **Dauerlicht** an (`EXIT_LIGHT_MODE` = "dauer" wie im Final-Text; "blink" = 500 ms an/aus), danach wieder aus; der Heimweg plant `EXIT_SIGNAL_S` (6,5 s) dafür ein. Nur Ausgabe, kein neuer Hardware-Eingang für die Aufzeichnung (`led` ist nicht eingehängt). Sichtbarkeit für den Field Judge und Dauerlicht-vs-Blinken am echten Roboter prüfen. Nicht echt geprüft. Frühere Aussage: Light fehlt (kein Exit-Bonus, keine Opferpunkte) gilt nur noch für Opfer; jede andere Benutzung ist Fehlidentifikation (−5). **Exit-Bonus: 5 s still auf der Startkachel mit Dauerlicht.**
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

- **Schneller auf bekannten Strecken** (entschieden 2026-12-01, Vorgabe Projektinhaber): `Explorer._forward` setzt `robot.speed_factor` = `KNOWN_SPEED_FACTOR` (1,3), wenn die Zielkachel schon besucht ist, nicht in `resense` liegt, die Kante nicht verdächtig (`blocked`) ist und es vorwärts geht; sonst 1,0. `RealRobot.forward` fährt mit `DRIVE_SPEED_DPS · Faktor`, der Abschalt-Vorhalt `FORWARD_STOP_LEAD_CM` wächst mit; Rückwärts, Drehen, `drive_cm` bleiben beim normalen Tempo. `KNOWN_SPEED_FACTOR = 1.0` schaltet ab. Planungskosten und Zeitschätzung unverändert (konservativ). Nur bei Gang >= `STEP_TURN_GANG_CM` (27 cm): bei kleinem Gang (Raster 28) verlor die Simulation mit 1,3 die Orientierung (`sonderboeden` 3/4, 30 Widersprüche). Offen: Durchfahren mehrerer bekannter Kacheln ohne Halt. Nicht echt geprüft (Haltegenauigkeit bei höherem Tempo am echten Ultraschall beobachten).
- **Stufendrehung bei kleinem Gang** (entschieden 2026-12-01, Vorgabe Projektinhaber: bei Platten < 27 cm): `STEP_TURN`/`STEP_TURN_GANG_CM` (27, Gang = Raster − Wanddicke)/`STEP_TURN_NUDGE_CM` (1,5). `RealRobot._turn` dreht dann 2 × 45° (Gyro, `snap`) mit 1,5 cm Versatz dazwischen (`_step_nudge`: vor, wenn Wand auf der Gegenseite und vorne frei; zurück, wenn Wand vorne, Gegenseite offen und `rear_free_cm` bekannt; Ecke oder keine Wand: normal). Trace `stufendrehung`, keine neuen Hardware-Eingänge. Simulation: kein messbarer Unterschied, +0–3 s je Lauf. Nicht echt geprüft. Details `docs/drehstrategien.md`.
- **Kurvenfahrt: gebaut, geprüft, wieder entfernt** (2026-12-01, Vorgabe Projektinhaber): Der Bogen mit Radius = Raster passt nicht, die innere vordere Ecke streift den Wandpfosten (Luft −1 cm bei Raster 28–34); Rechnung und Simulationsbefund in `docs/drehstrategien.md`. Der Code steht nur noch im Git-Verlauf (Commit `a35e1e1`).
- **Floating Tiles:** `MazeMap.linear_tiles()/floating_tiles()` (aus der gemessenen Karte), Strategie in `docs/floating_tiles_strategie.md` (Entwurf: Anker, wandgestützt zuerst, Opferpriorität später; nicht eingebaut).

### Regelwerk 2026: relevante Fakten (Stand vor 2027, die Zahlen der Punkte gelten 2027 unverändert)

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

### JSON-Format der Testlabyrinthe

```json
{
  "width": 4, "height": 3,
  "start": [0, 0],
  "start_dir": "N",
  "tiles": [
    {"x": 0, "y": 0, "walls": "SW", "floor": "normal"},
    {"x": 1, "y": 1, "walls": "",   "floor": "black"}
  ]
}
```

- `x` nach rechts (Osten), `y` nach oben (Norden), (0, 0) = unten links. Wie in der Roboterkarte.
- `walls`: Buchstaben N/E/S/W. Eine Wand gilt, wenn **eine** der beiden Nachbarkacheln sie einträgt.
- Ränder des Labyrinths sind immer Wand.
- `floor`: `normal`, `black`, `blue`, `silver`, `red`. `start_dir` (optional, Standard `N`): Startblickrichtung.
- Optional bei Zufallslabyrinthen: `seed` und `params` (Einstellungen des Generators).

## Befehle (im Projektordner ausführen)

- Taster testen: `python3 -m tools.test_buttons`
- Ultraschall testen: `python3 -m tools.test_ultrasonic`
- Ultraschall kalibrieren: `python3 -m tools.calibrate_ultrasonic` (nur einer: `... links`) → `data/ultrasonic.json`,
  oder einzeln über `python3 call.py --ultrasonicL` / `--ultrasonicR` / `--ultrasonicV` (links/rechts/vorne, auch mehrere).
  **Ohne sudo starten**, sonst gehören `data/` und die Datei root und spätere Läufe können nicht speichern.
- Farbsensor kalibrieren: `python3 -m tools.calibrate_color` (nur Live-Anzeige: `--test`) → `data/colors.json`,
  oder `python3 call.py --rgb` (alle fünf Farben), `python3 call.py --rgb silber rot` (nur diese neu, die anderen bleiben;
  geht nur, wenn die gespeicherte Kalibrierung mit den jetzigen `COLOR_*`-Einstellungen gemessen wurde).
  `call.py` bricht ab, solange `robocup-robot` läuft (benutzt dieselben Sensoren).
- Motoren einmessen (Roboter fährt!): `python3 -m tools.test_motors richtung|strecke|drehen`
  → Werte für `MOTOR_DIRECTION`, `MOTOR_DEG_PER_CM`, `MOTOR_DEG_PER_90` in `config.py`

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
- Webseite nach Änderungen an `web/` prüfen: `python3 -m web.server --port 8790` starten, Seite im Browser laden, alle fünf
  Reiter anklicken, Browser-Konsole ohne `ReferenceError`/`TypeError` (ohne nmcli sind 503 von `/api/network` normal).
- Lauf nachrechnen: `python3 -m tools.replay_run` (neueste Aufzeichnung) oder `python3 -m tools.replay_run logs/<Datei>`,
  alles als Text: `--text`

## Offene Fragen an den Projektinhaber

**Befund Debug-Lauf 2026-11-18 15:13 (Kamera, 106,7 s, 16 Kacheln)**, ausgewertet mit 5 Haiku-Agenten (Entscheidung über die Behebung beim Projektinhaber): Er blieb nicht hängen, der Explorer
brach selbst ab („Start nicht erreicht (keine Grenzkachel erreichbar)“, 374 s Restzeit ungenutzt). Ablauf: Rückkehr nach Norden in der linken Spalte, beim Ankommen auf „(-2,1)“ zeigten die Sensoren
Wand vorne 4,6 cm, links 8 cm, rechts 33 cm, die Karte kannte diese Kachel aber vom ersten Besuch (t=44, Blick Süden) mit Wand rechts/Osten, offen links/Westen und Norden offen: **spiegelbildliche Muster**,
also stimmen Position oder Karte nicht (passt zu Kachel (-2,2): Nordwand, Westwand, Osten offen). Wiederbesuche messen die Wände nicht (nur `explorer.resense`), er merkte es nicht, drehte nach Westen (BLOCKED, sofort Wand), zurück nach Norden:
`forward()` meldet bei Wand unter `WALL_THRESHOLD_CM` vorne **ohne Fahrt** BLOCKED; zwei solche BLOCKED im Abstand von 0,24 s (gleiche Messung, keine neue Information) setzten die bekannt offene Kante (-2,1)-(-2,2) hart auf Wand und
schnitten damit den einzigen Heimweg ab. Dazu: der Haltepunkt fällt auf 22 cm, sobald vorne plötzlich 71-78 cm gemessen werden (Wand weit weg durch eine Lücke): Fahrten endeten um 11 cm zu kurz und um 7,6 cm zu weit (t=42-50),
Positionsfehler summieren sich. Kamera: 103 Bilder, 44 MB, nichts verworfen; Einzeichnung stimmt am Wandfuß/Profil, Fehlalarme an Aufklebern, Spiegelungen, dunklen Flecken; in 4,5 cm Höhe sieht sie fast nur Wandflächen.
Farbsensor weiterhin nicht kalibriert (alle Böden „normal“).

**Fehlerfunde aus der Durchsicht am 2026-11-16**, noch offen (Behebung ändert Verhalten; Entscheidung Projektinhaber):
- ~~`RealRobot.drive_cm`: Vorzeichen von `front_free_cm`~~: **erledigt** seit 2026-11-17 (`- cm`, Test `FrontFreeTest`).
- ~~`tools/test_motors.py drehen` zentriert vor der Drehung~~: **erledigt** 2026-12-02 (dreht mit `_rotate_encoder(90)`, Test `MotorToolTest`).

**Fehlerfunde aus der Durchsicht am 2026-12-02**, noch offen (Behebung ändert Verhalten oder ist Geschmackssache; Entscheidung Projektinhaber):
- **BLOCKED vor der Fahrt setzt die Wand hart** (`block_walls`, ±3 Stimmen): eine einzige frische Messung unter `WALL_THRESHOLD_CM` (z.B. Störimpuls 2,6–8 cm) braucht drei
  Gegenstimmen, um wieder zu kippen. Nur `_relax_map` gibt sie frei, wenn sonst kein Weg bleibt.
- **`main.py` schaltet die Motoren mit `robot.motors.float()`** statt `robot._float()` ab (nur Stil: alle Ausnahmen aus dem Fahrcode rufen vorher schon
  `_float()` auf, `_powered` stimmt also; nur nach einem unerwarteten Fehler bliebe es True, dann ist der Lauf aber ohnehin zu Ende).
- **Simulation: `robot_size` der Webseite** rechnet mit dem globalen `config.TILE_SIZE_CM`, das der Sim-Roboter mit der Kachelmessung verstellt. Die Anzeige der
  Robotergröße ist dann auf Feldern ≠ 30 cm leicht falsch.
- `tools/calibrate_ultrasonic.py`: misst ein Sensor an allen vier Abständen denselben Wert (defekt), bricht `fit_line` mit Division durch 0 ab (wie reagieren:
  wiederholen oder abbrechen?).
- `Recordings.list` kann bei einer gerade gelöschten Datei an `stat()` scheitern. `web/settings.py` hat uneinheitliche Leerzeilen (PEP 8).
- Erledigt am 2026-12-02 (siehe „Funde behoben, Ausfallsicherheit“): Blau/Checkpoint nach Positionskorrektur, Gyro nach FIFO-Überlauf, Ultraschall negativ,
  Kachelmedian, Warteschlange der Webseite, Meldung ohne smbus2.

- **Erkundung bricht mit der echten Drift/Schlupf in der Simulation teils ein** (2026-11-10): ohne Ausgleich nur 3 von 6 bzw. 1 von 6
  Läufen komplett; mit Kettenfaktor besser (siehe „Drift-Ausgleich Kettenfaktor“), aber noch nicht immer. Weiter: Orientierung nach
  Fehlfahrten wiederfinden, Strecke neu einmessen (`MOTOR_DEG_PER_CM` bei normalem Tempo ca. 20,8?). Das Gyro würde die Drift auffangen.
- **Simulation übernimmt die Einstellungen des Reiters „Einstellungen“ nicht** (nur `main.py` liest `data/settings.json`).
  Soll die Simulation sie nutzen, damit man Lenkwerte dort ausprobieren kann?

- Drift beim Geradeausfahren: ca. 10° nach rechts auf 98,5 cm, obwohl beide Encoder gleich liefen. Ausgleich per Kettenfaktor ist
  eingebaut (2026-11-11); **Einmessen steht aus** (`python3 -m tools.test_motors drift`). Wiederholbar? Mechanik prüfen
  (Kettenspannung, etwas schleift)?
- Schrägstand-Schätzung aus den Seitenwänden unterschätzt in der Fahrphysik (ohne Rauschen) um ca. 40 %
  (aus 10° Startschräge: geschätzt −0,66°, wirklich −1,10°), der Fehler wächst mit der Lenkbewegung.
  Vermutete Ursache: links/rechts werden abwechselnd gemessen, die Abweichung nutzt eine ältere Seite, die
  herausgerechnete Encoder-Drehung passt dann zeitlich nicht. Untersuchen/beheben?
  (Bestätigt: ohne Lenkbewegung trifft die Schätzung genau, 2,98° statt 3,0°.)
- Auslaufen nach jeder Drehung (kein Langsamwerden, keine Bremse): in der Fahrphysik dreht er jedes Mal ca. 2° zu
  weit, unabhängig vom Winkel. Bei 90° fängt das Einmessen es auf, bei der kleinen Korrektur am Kachelende nicht
  (1° befohlen → ca. 3°). Am echten Roboter gemessen (2026-11-04): nur 2 Encodergrad (ca. 0,5°), die Simulation
  übertreibt also. Simulation anpassen? Ausgleich (Vorhalt) nötig?

Zum Gyro (vor dem Umsetzen klären):
- Simulation: Gyro in `simulation/sim_hardware.py` nachbilden (Rauschen, Nullpunktdrift, Skalierungsfehler)?
- Anzeige auf der Webseite (Richtung, Drehrate, Nullpunkt; Roboter-Ansicht und Aufzeichnung)?
- Woran gilt das Gyro als ausgefallen (keine Antwort, Pufferüberlauf, passt nicht zu den Encodern)?
- Regelwerte für Drehen und Richtung halten (Abbremsen vor dem Ziel, Toleranz, Verstärkung) in der Fahrphysik einstellen?

## Noch umzusetzen

- [ ] **Schlupf lernen (Punkt 6) und Seiten öfter messen (Punkt 8)**, vom Projektinhaber am 2026-11-11 beschlossen, **unfertig**: der Agent brach
  durch das Nutzungslimit ab. Der Zwischenstand (ungetestet, auf dem Stand vor dem Zusammenführen mit GitHub) liegt auf dem Branch
  `wip-schlupf-seiten`; er enthält `drive_ratio` (gelernter Wegfaktor für den Halt nach Encoder), `US_FRONT_SKIP`, `Ultrasonic.measure_pair` mit
  Schalter `US_SIDES_TOGETHER` (Standard aus, Übersprechen noch ungeprüft) (die Korrektur des Vorzeichens von
  `front_free_cm` in `drive_cm` ist seit 2026-11-17 im Hauptstand, Test `FrontFreeTest`). Beim Übernehmen
  ist `hardware/robot.py` inzwischen aufgeteilt (siehe „Aufteilung in kleinere Module“), die Änderungen müssen von Hand dorthin übertragen werden.
- [ ] **Gyro MPU-6050: Code ist fertig (2026-12-01), es fehlt das Einmessen und die Prüfung am echten Roboter** (`python3 call.py --gyro`: Achse, Vorzeichen, Skalierung in `config.py` eintragen, Roboterdienst neu starten, Drehungen und Geradeausfahrt prüfen). Ursprüngliche Aufgabe: anschließen und umsetzen wie unter „Gyro MPU-6050 – NOCH UMZUSETZEN“ beschrieben:
  `hardware/gyro.py`, `tools/test_gyro.py` (Achse, Vorzeichen, Skalierung einmessen; auch über `call.py`), Nutzung im Fahrcode
  (Drehen, Blickrichtung, geradeaus ohne Wände), Nullpunkt nachführen, Rückfall ohne Gyro, Aufzeichnung/Nachrechnen,
  Tests. Vorher die offenen Fragen oben klären.


## Bekannte Stolpersteine

- **netplan-Profile** (`netplan-eth0`, `netplan-wlan0-<Name>`) sind aus `/etc/netplan` erzeugt: Löschen oder Ändern mit
  `nmcli` hält nur bis zum Neustart. Darum fasst die Webseite sie nicht an.
- `nmcli device wifi list --rescan yes` meldet auch ohne Berechtigung Erfolg und zeigt dann die alte Liste.
- WLAN-Energiesparen ist auf `wlan0` an (`iw dev wlan0 get power_save`), kann die Live-Seite über WLAN verzögern.
  Verbindungen der Seite schalten es ab (`NET_WIFI_POWERSAVE`); für das netplan-Profil „Immoh“ ginge das nur
  für alle Verbindungen zusammen über eine NetworkManager-Datei in `/etc/NetworkManager/conf.d/` (`wifi.powersave = 2`).

- **BrickPi3 verliert einzelne Schreibbefehle** (gemessen 2026-11-04, ohne zweites Programm): von zwei Nachrichten
  direkt hintereinander ging die zweite in ca. 5 % verloren; auch eine einzelne Nachricht direkt nach anderen
  manchmal (14 von 500). Lesebefehle prüft die Bibliothek (Antwort 0xA5), Schreibbefehle nicht. Drehzahlen beim
  Fahren schickt der Code alle 10 ms neu (harmlos), das Abschalten wird nachgeprüft. Der gemeldete Status kann
  bis ca. 50 ms hinterherhinken. Greifen zwei Programme gleichzeitig zu (Dienst + Testprogramm), gehen mehr
  verloren: vor Motortests immer `sudo systemctl stop robocup-robot`.

- I2C ist eingeschaltet (`dtparam=i2c_arm=on`), Bus 1 = GPIO 2 (SDA) / GPIO 3 (SCL).
- Gyro-Reihe an J2 verdreht gesteckt → SDA hängt auf LOW, der ganze I2C-Bus (auch Farbsensor) ist blockiert.
  Prüfen mit `pinctrl get 2,3`: im Ruhezustand müssen beide `hi` sein.

- `lgpio` (Backend von `gpiozero` auf dem Pi 5) legt Dateien im aktuellen
  Arbeitsverzeichnis an. Programme müssen aus einem beschreibbaren Ordner gestartet werden.
- RCWL-9610A nur an 3,3 V betreiben: an 5 V wäre auch das Echo-Signal 5 V → würde einen Spannungsteiler brauchen.
