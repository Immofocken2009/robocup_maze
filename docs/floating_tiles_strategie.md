# Strategie für Floating Tiles (Entwurf, Stand 2026-12-01)

**Regel (2027 Final 3.3):** „Linear“ = vom Start aus mit Links- oder Rechtsfolgen erreichbar, schwarze Kacheln zählen als Wand; alles andere Erreichbare ist „floating“ (freistehende Wände, Inseln, Kacheln hinter schwarzen Kacheln). Opfer dort zählen **das Dreifache** (15/30 statt 5/10). Ohne Opfererkennung bringen Floating Tiles heute **keine Punkte**; sie sind nur ein Navigationsrisiko.

## Was heute da ist
- `MazeMap.linear_tiles()` / `floating_tiles()` (`navigation/maze_map.py`): rechnet die Einstufung aus der **gemessenen** Karte (unbekannte Kante = Wand; Floating nur, wenn alle vier Kanten der Kachel gemessen sind). Auf vollständig bekannten Feldern identisch mit `SimWorld.linear_tiles()` (geprüft an `einfach` und `real/2025_RM2025D1_3`).
- Die Frontier-Erkundung besucht Floating Tiles wie alle anderen Kacheln.

## Das eigentliche Problem: Orientierung in offenen Flächen
Echte Felder 2025/2026 verlieren in großen offenen Flächen mit freistehenden Wänden die Position (`real/2025_RM2025D1_3`, `real/2026_RM2026D1_4_z0`, Seed 0). Ursache: Es fehlen die beiden Seitenwände, die Lenkung und Wandabgleich brauchen; das Gyro hält nur die Richtung, nicht die Strecke.

## Strategie in Stufen
1. **Wandgestützt zuerst (Anker-Prinzip):** Frontier-Ziele mit Wand in Reichweite bevorzugen; offene Flächen erst, wenn die umgebenden Gänge fertig sind. Wirkung: Die Karte steht, bevor der Roboter in die Fläche fährt, und der Wandmuster-Abgleich (`_locate`) hat Bekanntes zum Vergleichen. *Umsetzung:* Aufschlag `PLAN_COST_OPEN_S` auf Ziele, deren Nachbarkanten überwiegend unbekannt sind (Planer: Kosten je Kante, kein Eingriff in Dijkstra nötig). Noch nicht eingebaut.
2. **Wandanker in der Fläche:** Alle `OPEN_ANCHOR_TILES` (z. B. 4) Kacheln in der offenen Fläche eine Kachel zur nächsten bekannten Wand fahren, Abstand vorne/seitlich messen, Position per Abgleich korrigieren. Kosten ca. 4–7 s je Anker. Noch nicht eingebaut.
3. **Fahrten in der Fläche kurz halten:** keine schnelle Fahrt (`KNOWN_SPEED_FACTOR` gilt nur auf besuchten Zielen, das bleibt so), Gyro-Richtung halten (`GYRO_HOLD_K`), nach jeder Kachel vorne messen, wenn Wand in Reichweite.
4. **Punkte priorisieren (erst mit Opfererkennung):** Ziele auf `floating_tiles()` bzw. Kacheln, die als Floating gelten werden (alle Nachbarn gemessen, nicht linear), bekommen einen **Abschlag** auf die Wegkosten (Faktor 3 der Opferpunkte gegen Zeit: ca. 1 Opfer ≈ 15–30 Punkte ≈ 20–40 s Fahrzeit). Vorher abstellen: kein Bonus ohne Opfer, sonst nur Risiko.
5. **Schwarze Kacheln:** Eine schwarze Kachel macht ihre Umgebung zu Floating Tiles. Wird eine entdeckt, die Kacheln dahinter neu einstufen (macht `floating_tiles()` von selbst, weil schwarz als Wand zählt).

## Warum nicht mehr gebaut wurde
Stufe 1–2 ändern das Verhalten der Erkundung und gehören geprüft (Simulation auf den echten Feldern, dann echter Roboter); Stufe 4 braucht Opfererkennung. Reihenfolge der Umsetzung: 2 → 1 → 4. Entscheidung beim Projektinhaber.
