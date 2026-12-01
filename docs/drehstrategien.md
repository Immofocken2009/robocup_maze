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
