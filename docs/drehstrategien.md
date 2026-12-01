# Drehstrategien bei knappem Platz (Entwurf, Stand 2026-12-01)

**Klärung durch das Komitee** (Forum, Wiktor_L, 2027-Final-Thread, https://junior.forum.robocup.org/t/2027-rcj-rescue-maze-final-rules-published/5600): *„The tile is defined as the navigable area for the robot so the wall structures should not be considered for the width.“* Die 26–32 cm sind also der **Gang**, das Raster ist Gang + Wanddicke = 28–34 cm. Der Drehkreis des Roboters (Ecken 12,77 cm Radius, 25,6 cm) **passt immer** (Gang ≥ 26 cm, Luft 0,2 cm je Seite bei Gang 26 und genau mittiger Lage). Ein Nutzer widersprach im Thread, eine Antwort ist nicht sichtbar; das Zitat stammt aus einer Zusammenfassung der Forenseite und ist im Original gegenzulesen. Roboter-Größenlimit: kein festes (Forum 2026-11-11: „The limit on the robot size are those that are implied by the rules.“).

Folge: Bei Gang 26 (Raster 28) bleibt die Luft beim Drehen minimal. Die Simulation (Raster 28) fährt 4/4 fertig; das vorhandene Zentrieren vor der Drehung (`_center_before_turn`) hält die Mitte.

## Falls es doch eng wird (Entwürfe, nicht eingebaut)
| Strategie | Idee | Zeit je 90°-Wende | Platz |
|---|---|---|---|
| Drehen auf der Stelle (heute) | Gyro, 1 Schwung | ca. 2,15 s | Kreis 25,6 cm |
| Stufendrehung | 2 × 45° mit je 1–2 cm Vor-/Zurücksetzen zur offenen Seite | ca. 3,5–4,5 s | Ecken bleiben ca. 1 cm weiter von der Gegenwand |
| Kurvenfahrt (Bogen mit Radius = Raster durch die Kreuzung, ersetzt „vorwärts + drehen + vorwärts“) | Außenkette 1,67-fach schneller, Gyro regelt den Bogen; nur über besuchte Kacheln mit bekannten Wänden | ca. 3,6 s statt 5,65 s (**spart ca. 2 s je Kurve**) | Innenseite 1–2 cm Luft an der Wandecke, braucht Raster ≥ 28 |
| Rückwärts statt Wenden | gibt es schon (`B`) | ca. 5 s je Kachel | keine Drehung |

Die Kurvenfahrt wäre auch ohne Platzproblem ein Zeitgewinn auf bekannten Strecken. Offen: Planer-Kante „Kurve“, Verhalten bei Stillstand im Bogen (Position unbekannt), Test in der Simulation. Entscheidung beim Projektinhaber.


## Umgesetzt am 2026-12-01
**Stufendrehung** (`STEP_TURN`, `STEP_TURN_GANG_CM` = 27, `STEP_TURN_NUDGE_CM` = 1,5): Ist der Gang (Raster − Wanddicke) kleiner als 27 cm, dreht `RealRobot._turn` die 90° in zwei Hälften zu 45° (beide mit Gyro auf die Sollrichtung, `snap`) und setzt dazwischen 1,5 cm vor oder zurück (`_step_nudge`): **vor**, wenn die Wand auf der Gegenseite der Drehrichtung steht und vorne frei ist (fährt von der Seitenwand weg), **zurück**, wenn vorne eine Wand steht, die Gegenseite offen ist und hinten Platz bekannt ist (`rear_free_cm`). Wand vorne **und** Gegenseite (Ecke) oder keine Wand: eine Drehung in einem Zug (ein Versatz hilft nicht, weil ein Roboter nicht seitlich rutschen kann). Bei 45° bringt 1,5 cm Versatz ca. 1 cm Luft zur Ecke. Kosten in der Simulation: 0–3 s je Lauf; **kein messbarer Unterschied bei der Erfolgsquote** (Raster 28 und 28,8, `einfach` und `sonderboeden`, 4 Seeds: mit und ohne 4/4, ohne Kartenwidersprüche), weil die Simulation mit Zentrieren schon 0,2 cm Luft einhält. Trace `stufendrehung`. Nicht echt geprüft.

**Kurvenfahrt: gebaut, geprüft und wieder entfernt** (Code im Git-Verlauf, Commit `a35e1e1`). Der Bogen mit Radius = Raster passt nicht durch die Kreuzung: Die innere vordere Ecke des Roboters (16,5 × 19,5 cm) schwenkt auf einem Radius von √((R − 9,75)² + 8,25²) und streift den Wandpfosten an der Innenseite (Abstand Bogenmitte–Pfosten 0,71 · Raster). Nachgerechnet für Raster 28–34 cm: Luft −1,0 bis −0,8 cm (also Berührung), erst ab ca. 37 cm Raster frei. Mit seitlichem Anfahren (3 cm nach außen, Radius 33) ergäbe sich ca. 1 cm Luft innen und 0,5 cm außen, das ist zu knapp. In der Fahrphysik bestätigt: Bogen von (45, 15) endet bei Radius 30 mit Wandberührung, danach Kartenwidersprüche (`sonderboeden` Raster 28: 2 von 4 fertig, 70 Widersprüche statt 4/4 ohne). Die wirksame Spur beim Bogen ist 24 cm (aus `MOTOR_DEG_PER_90`), nicht 15 cm. Der Code ist entfernt (Vorgabe Projektinhaber); wieder einbauen nur bei größeren Feldern oder kürzerem Roboter. Ersatz mit Zeitgewinn gibt es nicht.
