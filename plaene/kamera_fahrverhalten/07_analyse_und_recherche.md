# Kamera: Code-Analyse und Recherche (2026-12-07)

Zusammenfassung dreier Subagenten (Code nur gelesen; zwei Internetrecherchen). Nichts davon ist umgesetzt.
Quellenmarken: **[Q]** Original gelesen, **[S]** nur Suchauszug (vor Verwendung prüfen), **[E]** Einschätzung.

## 0. Sieht die Kamera über die Wände? (entschieden)
- Regel 5.2.6 (Final) verbietet Sensoren, die über Wände sehen. Rechnerisch reicht das waagerechte Bild (4,5 cm hoch, 41°) ab ca. 21 cm Abstand über eine 12,5-cm-Wand.
- **Entscheidung Projektinhaber 2026-12-07: die Kamera bleibt unverändert, sie ist zulässig.**

## 1. Stand des Codes
- `CAM_ASSIST = 0`: die Kamera trägt heute **nichts zum Fahren** bei (Anzeige und Aufzeichnung).
- Datenfluss: Kindprozess `vision/camera.py` → `Analyzer` → Webseite / `logs/*.cam`; Bewegungsprobe → `hardware/vision_link.py` → `motion_judge.py` → Rückzug in `robot.py` (nur Stufe 2).

**Wirkt heute**
- `analyse` braucht auf dem Pi ca. 21 ms je Bild (ca. 30 % eines Kerns bei 15 Bildern/s), davon ca. 18 ms die schräge Kantensuche vom 2026-12-06. Der Fahrcode nutzt das Ergebnis nicht. **Behoben 2026-12-07:** gleiche Ergebnisse (153 Bilder identisch), Median 4,3 statt 20,7 ms.
- `program/robot_program.py` `shutdown()`: Kamera wird vor dem Anhalten des Roboters geschlossen; wartet die Aufzeichnung (bis 20 s), läuft der Fahr-Thread weiter (systemd beendet nach 5 s hart). **Behoben 2026-12-07:** zuerst anhalten.
- Zeitstempel der Bilder werden nach der Auswertung genommen, nicht bei der Aufnahme.
- **Eichung 57/66 und 102/121 ist optimistisch:** ein Lauf, ein Licht, geeicht und bewertet auf denselben Bildern; die Zahlen hängen am Verkleinerungsfilter (bilinear aus Vollbildern). Live kommt das Bild aus dem ISP-Strom, `CAM_BLUR_LAPVAR` ist dort ungeprüft. Ein Bewertungsskript liegt nicht im Repo.

**Wird erst mit `CAM_ASSIST` > 0 wichtig**
- Fehlalarm „festgefahren“ bei ferner Szene ohne Echo (nachgestellt mit dem Prüfer).
- Zwischen zwei Fehlerzuständen wechselt der Prüfer ohne Bestätigungszeit.
- Encoder von „jetzt“ werden mit älteren Bildern gepaart; die Warteschlange wird beim Zurücksetzen nicht geleert.
- Direkt vor der Wand ist das Bild oft strukturlos (14–25 % „kein Gefüge“ in einer Stichprobe).
- Kein Versuch E0–E18 ist gelaufen; die Simulationsabnahme sagt nichts über echte Bilder.

**Nebenbei:** `data/colors.json` fehlt auf dem Pi. Ist der Farbsensor damit uneingemessen, bringt `call.py --rgb` mehr als jede Kameraarbeit.

## 2. Was andere tun (Recherche)
- Maze-Teams nutzen die Kamera vor allem für **Opfer** (OpenCV + KNN/kleines Netz), Navigation per Abstandssensoren oder LiDAR. [Q] https://github.com/neha-vard/maze , https://github.com/alexio2705-io/AZcrab
- Ein Maze-Team mit Kamera-Wanderkennung oder Kamera-Schlupferkennung wurde **nicht gefunden**.
- Regeln 2027: Smiley-Opfer und kognitive Ringziele (keine Buchstaben mehr); Kamerabeleuchtung getrennt vom Identifikationslicht. [Q] https://junior.robocup.org/wp-content/uploads/2026/11/RCJRescueMaze2027-final.pdf
- In der Entry-Liga (Entwurf 2026) sind Kameras verboten [Q]; Liga prüfen.

## 3. Methoden
| Methode | Kurz | Eignung für uns [E] |
|---|---|---|
| Optischer Fluss / Phasenkorrelation auf dem entzerrten Boden | Bewegung gegen Encoder prüfen; metrisch nur über die Bodenebene. Distanzfehler 3–7 % auf Teppich/Eis/Beton [Q] https://www.cs.cmu.edu/~personalrover/PER/ResearchersPapers/CampbellSukthankarNourbakhshPahwa_VisualOdometryCR.pdf | gut, wenn der Boden Textur hat; sonst „unbekannt“ |
| Maus-Sensor PAA5100JE nach unten [S] https://shop.pimoroni.com/products/paa5100je-optical-tracking-spi-breakout | misst Bewegung unabhängig von den Ketten | robusteste Zusatzhardware gegen Schlupf; Boden vorher testen, Bauteilregel prüfen |
| Wandfuß je Spalte, in Bodenkoordinaten [S] | Abstand und Winkel zur Wand | Zusatzsensor, nie allein |
| Kleines Segmentierungsnetz [S] https://arxiv.org/html/2603.00119v1 | BiSeNet 256² ca. 30 Bilder/s auf Pi 5 laut Quelle | erst wenn klassisch scheitert; Start 100–200 verschiedene Bilder, Ziel 300–800 |
| ORB-SLAM/VINS [Q] https://arxiv.org/pdf/2611.16472 | versagt ohne Textur | nicht versuchen |
| Feste kurze Belichtung (2–5 ms), `AeEnable=False` [Q] Picamera2-Handbuch | weniger Verwischen beim Drehen | billigster Gewinn, Stunden |

## 4. Empfohlene Reihenfolge [E]
1. (erledigt: Kamera bleibt wie sie ist.)
2. Farbsensor einmessen.
3. Feste Belichtung, dann Messsitzung E1/E2/E4/E5/E7 mit 15 Bildern/s und `CAM_ASSIST = 1`.
4. Analyse billiger machen (seltener rechnen), beim Beenden zuerst den Roboter anhalten.
5. Prüfer härten, bevor Stufe 2 eingeschaltet wird.
6. Bewertungsskript ins Repo, an ISP-Bildern und zweitem Lauf prüfen; erst dann eigenes Netz.
