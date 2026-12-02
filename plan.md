# Plan: Ausfall eines einzelnen Ultraschallsensors (Stand 2026-12-02, in Arbeit)

Auftrag Projektinhaber: Fällt ein einzelner Ultraschall aus, darf seine Seite nicht als „offen“ in die Karte gehen.
Entscheidungen Projektinhaber: Erkennung **beides** (lange kein Echo + Widerspruch zur Karte), Folge **unbekannt + nachmessen**.

## Umgesetzt (Zwischenstand-Commit, noch nicht fertig geprüft)

1. **Lange kein Echo** (`hardware/drive_math.py`, `EchoWatch`): Sensor gilt als ausgefallen, wenn seit seinem letzten Echo
   mindestens `US_SILENT_MOVES` (2) Fahrten, `US_SILENT_TURNS` (1) 90°-Drehungen und `US_SILENT_MIN` (10) Messungen ohne Echo
   vergangen sind. Wieder da: 2 Echos hintereinander, höchstens `US_BACK_TOL_CM` (5) auseinander.
   - `hardware/robot.py`: jede Messung (`us.measure`, auch in median/read_all) wird gemeldet (Messungen von `poll_sensors` nicht,
     die sind nicht aufgezeichnet); `forward`/`backward` zählen Fahrten (Fahrcode jetzt in `_drive_forward`/`_drive_backward`),
     `turn_left`/`turn_right` Drehungen; Zurücksetzen bei `start_clock`/`reset`.
   - `read_walls` liefert für einen ausgefallenen Sensor `None` (unbekannt) statt False. Traces `us_ausfall`, `us_zurück`.
   - `RealRobot.us_warning()` liefert den Warntext für die Webseite.
2. **Widerspruch zur Karte** (`navigation/explorer.py`, `_trusted`): meldet ein Sensor „offen“ an einer sicheren Wand (Stimmen ≥ 2,
   nicht durch „Blockiert“ gesetzt), während die anderen Sensoren zur Karte passen, zählt das; nach `US_MAP_MISSES` (2) in Folge wird
   er ignoriert, bis er wieder eine Wand an einer sicheren Wand meldet. Traces `sensor_widerspruch`, `sensor_zurück`.
3. **Unbekannt statt offen:** `None` gibt keine Stimme und zählt nicht im Wandmuster-Abgleich (`_mismatches`, `_locate`).
4. **Nachmessen** (`Explorer._fill_unknown`, vor jeder Planung): ist ein Sensor ausgefallen und hat die Kachel unbekannte Kanten, dreht
   er (R, L oder RR, die Drehung mit den meisten nachgemessenen Kanten) und misst mit einem funktionierenden Sensor, nur wenn die Zeit reicht.
   Trace `nachmessen`.
5. `MazeMap.votes()`, `RobotInterface.read_walls` darf `None` liefern, neue Werte in `config.py`.

Geprüft bisher: Fahrcode-Tests (213) und Explorer/Karte/Planung (92) grün, pyflakes ohne neue Meldungen.

## Noch offen

- [ ] Warnungen auf der Webseite: `main.state_msg` um `robot.us_warning()` und ignorierte Sensoren (`explorer.ignored`) ergänzen.
- [ ] Tests: `EchoWatch` (Ausfall, Rückkehr, Störimpuls), `read_walls` mit totem Sensor, Explorer (`_trusted`, keine Stimme bei None,
      `_fill_unknown` dreht und misst), Fahrphysik mit totem Sensor (Simulation: Option für ausgefallenen Sensor in `SimUltrasonic`),
      Nachrechnen einer Aufzeichnung mit Ausfall 1:1.
- [ ] Simulationsvergleich vorher/nachher (keine Fehlalarme in normalen Läufen, z.B. „offener_raum“), mit totem linken/vorderen Sensor.
- [ ] Ganze Testsuite, CLAUDE.md eintragen, Push auf `claude/funny-brown-kabn1j`.
- Nicht auf dem echten Roboter geprüft.
