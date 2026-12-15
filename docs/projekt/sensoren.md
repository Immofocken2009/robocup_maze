# Sensoren: Ultraschall, Farbe, Kamera

Kalibrierung und Erkennung von Ultraschall und Farbsensor, Kamera vorne. Gehört zu [CLAUDE.md](../../CLAUDE.md) (dort Regeln, Hardware, Struktur, Befehle).

- **Ultraschall-Kalibrierung** (entschieden 2026-11-04): je Sensor **Faktor und Versatz**, richtig = Faktor ×
  gemessen + Versatz (Abstand von der Vorderseite des Sensors). Einmessen mit `tools/calibrate_ultrasonic.py`:
  ebenes Brett nacheinander in 5, 10, 20, 40 cm (`US_CALIBRATION_CM`) vor jeden Sensor, je 15 Messungen (Median),
  Ausgleichsgerade; Hinweis bei mehr als 1 cm Abweichung. Gespeichert in `data/ultrasonic.json` (mit den
  Messpunkten). Einzelne Sensoren neu kalibrierbar, die anderen bleiben. `hardware/ultrasonic.py` korrigiert jede
  Messung. Ohne Kalibrierung (oder für einen fehlenden Sensor): Rohwerte und Warnung auf der Webseite.
  Die Kalibrierung steht im Kopf jeder Aufzeichnung. Die Simulation misst ohne Fehler und braucht keine.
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
    Das Nachrechnen (`tools/replay_run.py`) ignoriert die Zeilen `cam`; die Bewegungsproben der Auswertung kommen als aufgezeichneter Eingang `vision.poll` dazu (siehe „Kamera als Bewegungssinn“).
  - **Auswerten ohne das Session-Limit zu sprengen** (Vorgabe Projektinhaber: ca. 500 Bilder je Lauf): Bilder nie einzeln ansehen. `python3 -m tools.cam_review stats` (Tabelle als
    Text), `sheet` (Kontaktbogen: viele Bilder verkleinert mit Zeit, Aktion und Einzeichnung in EINEM Bild; `--events` = Bilder um Rutscht/Schleift/Kein Fortschritt/
    Rückzug/Blockiert), `frame <Zeit>` (ein Bild voll). Neue Auswertung/Schwellen offline mit Skripten über alle Bilder rechnen und nur Zahlen ansehen; Bildansicht an Haiku-Agenten
    geben (Regel 7), die nur Text zurückmelden. Ausgaben in `logs/review/`.
  - Die Erkennung sind Kandidaten (weiße Wände auf weißem Boden, kontrastarm, Licht), Schwellen `CAM_*` in `config.py` mit echten Bildern abstimmen.
    Farbreihenfolge (`BGR888` = Bytes [R, G, B]) und Kantenwerte noch nicht an echten Labyrinthbildern geprüft. Tests `tests/test_vision.py` (künstliche Bilder).
  - **Ziel der Kamera (Vorgabe Projektinhaber 2026-12-01):** Sie soll **Bodenwellen („Bumper“) und Brücken** (und ähnliche Hindernisse/Höhenänderungen im Feld) erkennen. Noch nicht umgesetzt; heute nur Anzeige und Aufzeichnung (Stufe 0). Zu klären, wenn es angegangen wird: Einbauhöhe/Neigung (bei 4,5 cm Höhe geradeaus sieht sie fast nur Wände, für den Boden vor dem Roboter müsste sie nach unten geneigt oder höher sitzen), Zusammenspiel mit Gyro (Neigung über den Beschleunigungssensor, vorgemerkt) und der Rampen-/Bodenwellen-Regeln 2027 (`docs/regelwerk_2027.md`, `docs/perfekter_lauf.md`).
  - **Kamera als Bewegungssinn (`CAM_ASSIST`, seit 2026-12-03, Plan `plaene/kamera_fahrverhalten/`, Stufen S1/S2; Standard war 0 = aus; **seit 2026-12-15 für die Datensammlung `CAM_ASSIST` = 1** (Prüfer läuft nur mit, fährt nichts anders) und Aufzeichnung „normal“ mit 15 Bildern/s, Qualität 90, statt „debug“ mit 1 Vollbild/s; danach wieder zurück, wenn die Daten da sind):** Die Kamera
    ersetzt Gyro und Ultraschall nicht, sie ist ein unabhängiger Beleg für „bewegt sich“/„steht“. Ablauf: Der Kamera-Prozess rechnet je Bildpaar (nur bei `CAM_ASSIST` ≥ 1) eine Probe
    (`vision/egomotion.py` `probe`: `ct`, `dx`, `dy`, `zoom`, `peak`, `energy`, `health`; Raten je Sekunde, 160x120 aus 320x240) und schickt sie in der Statusnachricht; `CameraFeed.poll()`
    gibt jede genau einmal zurück (älter als `CAM_PROBE_MAX_AGE_S` verworfen). `hardware/vision_link.py`: `VisionLink.poll(n)` ist der aufgezeichnete Eingang `vision.poll` (nur Treffer,
    `n` = Nummer des Aufrufs für die eindeutige Zuordnung beim Nachrechnen); `JudgeFeed` bildet daraus mit den schon gelesenen Werten (Encoder, Gyro-Winkel, letzter Motorbefehl, Abstand
    vorne) ein `Sample` für den `MotionJudge` (`hardware/motion_judge.py`): Raten über `CAM_RATE_WINDOW_S` (0,2 s), Kamerawerte als **Median** im Fenster, Zeit = Aufnahmezeit der Probe
    (keine eigenen Uhr- oder Hardware-Aufrufe). Proben ohne Bild („dunkel“ …) oder ohne Gefüge zählen nicht; kommen `CAM_STALE_POLLS` (200) Abfragen lang keine Proben, beginnt der Prüfer
    neu und behauptet nichts. Der Prüfer beginnt außerdem mit jeder Aktion und nach jedem Rückzug neu (`RealRobot._judge_reset`), sonst löste ein noch gültiges Urteil sofort wieder aus.
    **Stufe 1** (`CAM_ASSIST` 1): Urteil nur melden (Spur `bewegung_urteil`: Zustand, seit, Beleg; bei jeder Änderung). **Stufe 2** (`CAM_ASSIST` 2): meldet er „festgefahren“ während der
    Vorwärtsfahrt, löst das denselben Rückzug aus wie „Rutscht vorne“, nur früher (Spur `kamera_festgefahren`, siehe „Rückzug in Stufen“ in `fahrcode.md`). Stufe 3 (neue Rückzugsarten R2–R5,
    Positionsunsicherheit im Explorer) ist **nicht gebaut**. `main.py` reicht `VisionLink(lambda: self.camera)` nur bei `CAM_ASSIST` ≥ 1 und `CAM_ENABLED` an `RealRobot`; die Simulation legt dann
    selbst eine `SimCamera` an (`SimDrivingRobot`).
    **Nachrechnen:** Kopf der Aufzeichnung hat `vision` (wahr nur mit Kamera als Bewegungssinn); `ReplayVision` (`tools/replay_run.py`) liefert die Proben nach Nummer; ältere Aufzeichnungen ohne
    `vision` rechnen sich ohne Prüfer nach, auch wenn `CAM_ASSIST` inzwischen an ist (Tests `RecordReplayTest`).
    **Abnahme in der Simulation** (Fahrphysik mit Rauschen und Schlupf, `SimCamera` mit den Platzhalterwerten, also **Obergrenze**, nicht das Verhalten echter Bilder): Fehlalarme 0 in 4 Labyrinthen × 12 Seeds
    (einfach, sonderboeden, offener_raum, gross), Stufe 1 fährt **bitgleich** wie Stufe 0 (48/48 gleiche Zeit, Karte und Rechenschritte). Fehlerinjektion `stuck` (Ketten laufen 1,5 s, Roboter steht), Stufe 0 gegen 2:
    4 Labyrinthe × 2 Seeds × 8 Zeitpunkte (6–48 s) = 64 Läufe: Stufe 0 fertig 62/64, Stufe 2 fertig 63/64 (ein Lauf, der ohne Kamera „Start nicht erreicht“ endete, wurde fertig); 13 Meldungen
    „festgefahren“, davon 7 Mal während der Vorwärtsfahrt und damit mit Reaktion (die übrigen im Stand oder beim Drehen); Summe der Laufzeit 12981 s → 12950 s. Verzug von Beginn der Störung bis zur Meldung
    0,58–1,65 s (meist 0,6–0,8 s: Fenster 0,2 s + Bestätigung 0,4 s + Bildabstand); das Ziel „≤ 0,6 s“ aus 04 §4.6 ist damit **nicht in jedem Fall** erreicht. Der Gewinn von Stufe 2 ist in der Simulation klein,
    weil dort vor einer Wand der Ultraschall (`_front_slips`) ähnlich früh anschlägt; er läge dort, wo keine Wand in Reichweite ist (Simulation zeigt das nicht). Skripte: nicht im Repo (Wegwerf, `/tmp`).
    **Offen (nur mit dem Roboter): Experimente E0–E18, Messvertrag M1–M13, echte Schwellen; erst dann `CAM_ASSIST` über 0.**
  - Geplante Stufen: (1) Bildbewegung als Fortschrittsprüfung, (2) Wandende-Warnung im Toten Winkel, (3) Schrägstand/Versatz aus den Wandlinien, (4) Bodenfarben-Vorausschau.
