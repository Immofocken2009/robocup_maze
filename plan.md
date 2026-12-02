# Plan: Ausfall eines einzelnen Ultraschallsensors (Stand 2026-12-02, **erledigt**, nicht auf dem echten Roboter geprüft)

Auftrag Projektinhaber: Fällt ein einzelner Ultraschall aus, darf seine Seite nicht als „offen“ in die Karte gehen.
Entscheidungen Projektinhaber: Erkennung **beides** (lange kein Echo + Widerspruch zur Karte), Folge **unbekannt + nachmessen**.
Beschreibung der Umsetzung, Messwerte und Grenze: `CLAUDE.md`, Abschnitt „Einzelner Ultraschallsensor ausgefallen“.

## Umgesetzt

1. **Lange kein Echo** (`hardware/drive_math.py`, `EchoWatch`; `hardware/robot.py`): `read_walls` liefert für einen ausgefallenen Sensor `None`. Traces `us_ausfall`, `us_zurück`.
2. **Widerspruch zur Karte** (`navigation/explorer.py`, `_trusted`): Sensor ignorieren, der nach `US_MAP_MISSES` Mal „offen“ an sicheren Wänden meldet.
3. **Unbekannt statt offen:** `None` gibt keine Stimme und zählt nicht im Wandmuster-Abgleich.
4. **Nachmessen** (`Explorer._fill_unknown`): Drehen und mit einem funktionierenden Sensor messen, wenn die Zeit reicht.
5. **Webseite:** `main.state_msg` zeigt die Warnungen (ausgefallener Sensor, ignorierter Sensor).
6. **Simulation:** `SimUltrasonic.dead` (Seiten ohne Echo).
7. **Tests:** `EchoWatch`, `read_walls` mit totem Sensor, Warnungen, Explorer (`_trusted`, keine Stimme bei None, `_fill_unknown`), Fahrphysik mit totem Sensor, kein Fehlalarm, Nachrechnen 1:1. Ganze Suite 416 Tests grün.
8. **Simulationsvergleich** (12 Seeds, ohne/mit): keine Fehlalarme bei heilen Sensoren; linker Sensor tot: Widersprüche 324 → 60 (einfach), 349 → 91 (offener_raum), sonderboeden fertig 0/12 → 9/12.

## Offen (Entscheidung Projektinhaber)

- **Vorderer Sensor tot** bleibt ungelöst (0/4 fertig): ohne Sensor vorne fährt `forward` nur nach Encoder, die Position läuft weg. Das ist kein Kartenproblem
  (Karte bekommt keine falschen Offen-Stimmen mehr), sondern ein Fahrproblem. Ideen: Halt nach Seitenwand-Mustern/Gyro, Encoder-Faktor aus dem Lauf lernen,
  weniger Nachmessen-Drehungen (ca. 8 s je Kachel). Nur anfangen, wenn gewünscht.
- Prüfung am echten Roboter: Sensor abziehen, Schwellen `US_SILENT_*` und `US_MAP_MISSES` mit echten Läufen prüfen (Fehlalarm in langen offenen Räumen?).
