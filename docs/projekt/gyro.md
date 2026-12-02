# Gyro MPU-6050

Einbau, Umsetzung, Messungen und Entscheidungen zum Gyro. Gehört zu [CLAUDE.md](../../CLAUDE.md) (dort Regeln, Hardware, Struktur, Befehle).

- **Gyro MPU-6050 – eingebaut 2026-12-01** (Art und Weise entschieden 2026-11-03, umgesetzt 2026-12-01 mit den Entscheidungen des Projektinhabers: Simulation
  bildet das Gyro nach, Webseite zeigt es an, Ausfall = keine Antwort am I2C oder FIFO-Überlauf (**nicht** „passt nicht zu den Encodern“), Drehen voll bis kurz
  vor dem Ziel dann stromlos; **seit 2026-12-02 startet es sich nach Ausfall selbst neu**, siehe „Funde behoben, Ausfallsicherheit“ (qualitaet.md)). **Eingemessen 2026-12-01** (`python3 call.py --gyro`): Achse Z, `GYRO_SIGN` = −1, `GYRO_SCALE` = 0,997 (von Hand 360,4° und 361,9° je Umdrehung). **Noch nicht im Lauf auf dem echten Roboter geprüft.**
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
