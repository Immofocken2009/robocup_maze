# Hindernisse (Dosen): Analyse und Strategien

Stand 2026-12-07 (Analyse und Umsetzung). Regelstellen: `docs/quellen/RCJRescueMaze2027-final.txt`.

## 0. Umsetzungsstand (2026-12-07)
Gebaut (Details und Messwerte: `docs/projekt/fahrcode.md`, `docs/projekt/explorer.md`): **S0** (Drehen absichern: erkennen, zurückdrehen, Kachel sperren), **S1** (Dose erkennen, ausmessen, ansehen, in die Karte eintragen und die Kachel meiden), Anzeige in Karte, Simulation und Aufzeichnung,
Hindernisse in der Simulation (`obstacles` im Labyrinth-JSON), Messprogramm `tools/test_obstacle.py`. **S2 (Vorbeifahren) bewusst nicht gebaut und wieder entfernt:** in der Simulation endete jeder Versuch im wiederholten Anstoßen (21,4 cm Lücke für 19,5 cm Roboter, Spurtreue ±1,5 cm). S3/S4 nicht gebaut.
Ergebnis in der Simulation (24 Szenarien × 5 Seeds, gegen „ohne Funktion“): kein Lack of Progress, weniger Anstöße (125 → 103), weniger falsche Wände (137 → 76), öfter wieder daheim (104 → 113 von 120), aber weniger Kacheln je Lauf (6,8 → 5,6) und „fertig“ 106 → 99.
Ursache: Das Dosen-Echo setzt den Haltepunkt beim Anfahren eine halbe Kachel daneben. Der Schalter `OBSTACLE_ECHO_OFFGRID_CM = 11` behebt das (118/117, 6,1 Kacheln), ändert aber auch ohne Dose das Anhalten in ca. 4 % der echten Fahrten, darum aus (Entscheidung Projektinhaber offen).
**Offen:** Kamera-Erkennung (Abschnitt 5), Messung mit der echten Dose (`python3 -m tools.test_obstacle`, Abschnitt 7 Punkt 1), umgestoßene Dosen (P7), Wirkung am echten Roboter überhaupt.

Ursprünglicher Stand der Analyse (vor der Umsetzung): Regelstellen: `docs/quellen/RCJRescueMaze2027-final.txt`.

## 1. Was die Regeln sagen
- 4.4.2: mindestens **15 cm** hoch, darf **am Boden befestigt** sein, Form beliebig. Entweder **≥ 20 cm von jeder Wand** oder **an einer Wand** und ≥ 20 cm zur gegenüberliegenden Kachelkante und zu anderen Hindernissen.
- Kachel = befahrbare Fläche (Begriffsliste), 26 bis 32 cm. Ein Hindernis an der Wand ist also höchstens `Gang − 20` dick: **6 bis 12 cm**. Eine 0,5-l-Dose (Ø 6,6 cm, 16,8 cm hoch) ist im 26-cm-Gang nicht erlaubt; eine 0,33-l-Dose ist zu niedrig.
- Verschobene Elemente bleiben bis zum Ende des Laufs liegen (6.3.4, „may not be reset“).
- **Keine Punkte** für Hindernisse und für normale Kacheln. Opfer hängen nie an Wänden, die zu einer Hinderniskachel zeigen (4.4.6.1). Eine Hinderniskachel zählt nur als **Durchgang** zu Punkten dahinter oder zum Heimweg (Exit-Bonus). Lack of Progress kostet 15 Zuverlässigkeitspunkte.

## 2. Maße
Roboter 19,5 × 16,5 cm, Drehkreisradius der Ecken 12,77 cm. 0,5-l-Dose an der Seitenwand:

| Gang | Lücke | Spiel gesamt | mittig fahrend Überlappung | größte erlaubte Schräge in der Lücke |
|---|---|---|---|---|
| 28 cm | 21,4 | 1,9 | 2,3 cm | 7° |
| 30 cm | 23,4 | 3,9 | 1,3 cm | 16° |
| 32 cm | 25,4 | 5,9 | 0,3 cm | 34° |

Im schlimmsten erlaubten Fall (Lücke genau 20 cm) bleiben 0,5 cm Spiel.

**Gemessene Spurtreue** (30 echte Läufe, 128 Wandmessungen im Stand zwischen zwei Wänden): Versatz zur Mitte Median 1,05 cm, 90 % unter 2,6 cm, Standardabweichung 1,5 cm, nur 49 % innerhalb ±1 cm. Bei 28 cm Gang (±0,95 cm Toleranz) wäre Vorbeifahren heute Glückssache.

## 3. Alle Lagen
| Nr. | Lage | Folge |
|---|---|---|
| P1 | Gang, an einer Seitenwand | Mittig fahren stößt an. Ausweichen um ca. 3,3 cm zur Gegenwand. **Drehen neben der Dose geht fast nie:** im 28-cm-Gang nirgends in der Kachel (nötig 12 cm längs von der Mitte, möglich höchstens 10,7), im 30er nur ganz am Rand (nötig 11,0, möglich 11,7), im 32er ab 9,8 cm. |
| P2 | Sackgasse: an der Stirnwand, Seitenwand oder in der Ecke | Rein geht, wenden nicht, nur rückwärts raus. An der Stirnwand kommt er nicht bis zur Mitte (5,75 cm Platz, Dose 6,6). Ohne Wert: wie Wand behandeln. |
| P3 | Eckkachel, Dose berührt beide Wände | 28 cm: Drehen stößt um ca. 0,9 cm an, versetztes Drehen (1,5 bis 2 cm zur offenen Seite) möglich. Ab 30 cm frei. |
| P4 | T-Kreuzung / Kreuzung, an der Wand oder am Wandende | Er dreht dort: wie P1 und P3. |
| P5 | Raumkachel an der Außenwand, Gegenseite offen | Mittig fahren stößt an, Ausweichen in die Nachbarkachel möglich. |
| P6 | Frei stehend (≥ 20 cm von allen Wänden) | Nur in Räumen ab 2×2. In 2×2 ragt die Dose bis ca. 3,75 cm in eine Spur. In 3×3 kann sie eine Kachelmitte ganz belegen. |
| P7 | Umgestoßen (von uns oder liegend verschoben) | Zylinder 6,6 cm hoch, 16,8 lang, beliebiger Winkel; Platzregel gilt nicht mehr. Kann den Gang sperren. |
| P8 | Mehrere Hindernisse | ≥ 20 cm Abstand zueinander, sonst wie oben je einzeln. |

Andere Formen (Quader, Kugel, Pyramide) sind erlaubt: Erkennung darf nicht auf das Dosen-Echo setzen.

## 4. Was der Code heute tut
- **Fahren gegen die Dose:** Stillstands- oder Rutscherkennung, Rückzug mit 8° Drehung (höchstens 2-mal), dann `BLOCKED`. Der Explorer trägt eine **Wand auf der Kante** ein, obwohl das Hindernis in der Zielkachel steht. Später kann er die Kachel von einer anderen Seite befahren. Dass der 8°-Versuch zufällig vorbeikommt, ist möglich, aber nicht geprüft.
- **Drehen mit Dose im Drehkreis (größtes Risiko):** `_rotate_gyro` und `_rotate_encoder` brechen bei Stillstand still ab und melden nichts (`hardware/robot.py`, `_rotate_gyro` / `_rotate_encoder`). Die Sollrichtung wird trotzdem um 90° weitergezählt. Karte und echte Richtung passen dann nicht mehr zusammen.
- **Ultraschall:** Ein Echo < 20 cm gilt als Wand (`read_walls`). Eine frei stehende Dose erzeugt Phantomwände, die auch den Wandmuster-Abgleich (Positionskorrektur) in die Irre führen können. Vorne setzt `stop_distance` einen Haltepunkt, als wäre die Dose die nächste Wand.

## 5. Erkennen
- Die Dose muss **von der vorigen Kachel aus** gesehen werden. Seitensensoren (1 cm hinter der Front) und Kontakt melden erst, wenn es zu spät ist.
- **Ultraschall vorne:** Eine Dose an der Seitenwand liegt 20 bis 25° neben der Achse, die runde Fläche spiegelt weg. Vermutlich übersieht er sie. **Messen**, nicht annehmen.
- **Kamera** (4,5 cm hoch, 54°): der beste Kandidat. Eine Dose gibt zwei enge senkrechte Kanten und einen Fußpunkt **tiefer im Bild** als der Wandfuß dahinter; Fußzeile → Abstand, Spalte → seitliche Lage (Plan `kamera_fahrverhalten/03_verfahren.md`, V7). Unter etwa 12 cm Abstand verlässt der Fuß das Bild. Die neue schräge Kantensuche ist eine Grundlage; eine weiße Dose vor weißer Wand bleibt schwer.
- **Aus Widerspruch:** Abstand vorne oder seitlich passt nicht ins Kachelraster (Abweichung > Toleranz) = „Hindernis oder unbekannt“, nicht „Wand“.

## 6. Strategien
**S0 Drehen absichern** (zuerst, unabhängig von Dosen nützlich): Drehung, die den Winkel nicht erreicht, melden; Sollrichtung nur um den wirklich gedrehten Winkel weiterzählen; zurückdrehen, ein paar cm versetzen, erneut. Deckt P1, P3, P4, P6, P7.

**S1 Vorsichtig meiden** (alle Lagen): Verdacht (Kontakt, Stillstand, Echo neben dem Raster, später Kamera) → die **Zielkachel** als belegt merken (alle Zugänge teuer oder gesperrt), nicht darin drehen, diese Messungen nicht zur Positionskorrektur nutzen. Nur wenn sonst Punkte oder der Heimweg unerreichbar sind, Sperre aufheben und S2 versuchen. Damit sind alle Lagen ohne Anstoßen abgedeckt, ausgenommen die erste Annäherung.

**S2 Vorbeifahren** (P1, P5): Sollabstand zur Gegenwand (statt Mitte) für diese Fahrt, **vor** der Dose ausweichen (etwa 15 cm Anlauf bei 15°), gerade durch, danach zurück zur Mitte. Nicht drehen, solange die Dose neben dem Roboter ist. Nur wenn Gang − Dosentiefe ≥ 19,5 + 3 cm (in der Praxis ab ca. 30 cm Gang), solange die Spurtreue nicht besser als ±1 cm ist. Der Gang wird ohnehin am Start gemessen (`TILE_AUTO`).

**S3 Versetzt drehen** (P3, P4): `centering_plan` um einen Versatz weg vom Hindernis erweitern, dann Stufendrehung.

**S4 Räume** (P6): Spur in der Kachel seitlich verschieben oder Nachbarkachel nehmen. Erst sinnvoll, wenn Erkennung zuverlässig ist.

| Lage | jetzt am wichtigsten | später |
|---|---|---|
| P1, P5 | S0 + S1 | S2 |
| P2 | S1 (rückwärts raus) | – |
| P3, P4 | S0 + S1 | S3 |
| P6 | S1 (keine Phantomwand) | S4 |
| P7 | S0 + S1 | – |
| P8 | wie die einzelne Lage | – |

**Nicht tun:** Dose wegschieben (kann befestigt sein, liegt dann quer), auf das Dosen-Echo bauen, in 28-cm-Gängen mit der heutigen Spurtreue vorbeifahren.

## 7. Reihenfolge und Abnahme
1. **Messen** (am Roboter, 1 Stunde): 0,5-l-Dose in P1, P2 und mittig; Front- und Seitenultraschall bei 40/30/20/10 cm; Höhe der Ultraschallsensoren (liegende Dose sichtbar?); dabei einen Lauf aufzeichnen (Kamerabilder zum Einzeichnen).
2. **Simulation:** Hindernisse als Kreise (Ultraschall-Strahl, Kollision → Stillstand), Generator nach 4.4.2. *(Kreise gebaut 2026-12-07; der Generator setzt keine.)*
3. **S0**, dann **S1**, jeweils mit Replay- und Sim-Tests; danach am Roboter.
4. Kamera-Erkennung (V7), dann S2/S3.

Offen für den Projektinhaber: Welche Gegenstände nutzt euer Veranstalter wirklich, und wie breit sind seine Gänge?
