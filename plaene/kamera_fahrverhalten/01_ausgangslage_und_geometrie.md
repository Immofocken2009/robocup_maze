# 1. Ausgangslage und Geometrie: was die Kamera sehen kann

Stand 2026-12-02. Diese Datei hält fest, **was heute da ist** und **was die Optik physikalisch hergibt**. Die Zahlen der Tabellen kommen aus
[prototypen/geometry.py](prototypen/geometry.py) (`python3 plaene/kamera_fahrverhalten/prototypen/geometry.py`), die Rechnung ist dort nachvollziehbar und mit Tests belegt.
Alles hier ist **Rechnung, nicht Messung**; die Messung der echten Werte ist Aufgabe der Kamera-Session (Anleitung 05, Experimente E0–E2).

## 1.1 Bestand

| Teil | Stand |
|---|---|
| Kamera | Camera Module v1 (OV5647), CSI, festes Fokus, ca. 54° × 41° (Auswertungsbild 320×240: ca. 54° × 41,8°), **4,5 cm hoch, an der Vorderkante, 5 cm von der rechten Ecke nach links** (also ca. 4,75 cm rechts der Mittellinie), geradeaus, Neigung nicht gemessen, **kopfüber eingebaut** (`CAM_ROTATE_180`) |
| Software | `vision/camera.py` (Kamera als eigener Prozess, Aufpasser-Thread `CameraFeed`, Neustart), `vision/recording.py` (`.cam`-Datei + Zeilen `cam` im Lauf-Log), `vision/analysis.py` (senkrechte Kanten, Boden/Wand-Linien per RANSAC, Bodenausschnitt, Bildbewegung als Betrag), `tools/cam_review.py` (Auswertung als Text/Kontaktbogen) |
| Betrieb | 15 Bilder/s Auswertung in 320×240, Aufzeichnung im Lauf: Modus „debug“ = Vollbild 2592×1944 mit **1 Bild/s** (ca. 480 je Lauf), „normal“ = 320×240 mit `CAM_REC_FPS` (5). **Die Fahrsteuerung benutzt die Kamera nicht** (Stufe 0: nur Anzeige und Aufzeichnung) |
| Rechenzeit | numpy-Auswertung 1,45 ms je Bild (x86; der Pi 5 grob 2–3-mal langsamer), Kamera läuft im Kindprozess, belastet die Fahrschleife nicht |
| Befunde aus echten Läufen (2026-12-01, ca. 400 Bilder) | Helligkeit ca. 180 (gut); senkrechte Kanten fast nie (0 von ca. 400); Linien Boden/Wand in ca. 25 % der Bilder; „Bildbewegung“ trennt Fahren (Mittel 2,0, p10 0,3–0,8) von Stehen (0,3–0,5), aber **Fahren und Drehen liegen zu dicht beisammen** |

**Warum das Bewegungsmaß heute nicht trennt:** es ist der Betrag der mittleren Bildänderung (`|Bild − voriges Bild|`). Der sagt nur „es ändert sich etwas“, nicht **wie** (Verschiebung = Drehung,
Ausdehnung = Fahrt, nichts = Stillstand). Ein Verfahren, das **Verschiebung (dx, dy) und Ausdehnung getrennt schätzt**, trennt die Fälle sauber, wenn Bildstruktur da ist
(Prototyp `egomotion.py`, Plan 03 Verfahren V1). Die große offene Frage ist die Struktur (1.5).

## 1.2 Abbildungsrechnung (Lochkamera)

Brennweite `f = (320/2) / tan(27°) = 314 px`. Ein Bildpunkt entspricht horizontal 0,18° (5,48 px je Grad).

| Größe | Wert | Folgerung |
|---|---|---|
| Gierwinkel | **5,5 px je Grad** | 1° Drehung = 5,5 px Verschiebung; die Drehung auf der Stelle (42°/s) ist 230 px/s = **15 px je Bild bei 15 fps**, das ist mit Phasenkorrelation zu messen |
| Fahrt auf eine Wand zu | Ausdehnung je Sekunde = v / Wandabstand z | bei 13 cm/s: z=15 cm → 0,87/s, 20 cm → 0,65/s, 30 cm → 0,43/s, 60 cm → 0,22/s (bei 15 fps 1,4–5,8 % je Bild) |
| Bewegungsunschärfe | Rate (px/s) × Belichtungszeit | bei 325 px/s (Drehung inkl. Parallaxe): 8 ms → 2,6 px, 16 ms → 5,2 px, 32 ms → 10 px. Die automatische Belichtung wählt in Innenräumen leicht 20–40 ms: **Belichtung und Verstärkung festlegen** (Experiment E3) |
| Bodenpunkt in 20 / 30 cm | 0,28 / 0,64 cm je Pixel (Einbau 4,5 cm, waagerecht) | Bodendetails unter ca. 3 mm sind in 20 cm Abstand nicht mehr einzelne Pixel; Nähte (≈ 1 mm) sieht man nur im Nahbereich |

## 1.3 Was sieht eine Kamera in 4,5 cm Höhe, waagerecht?

Aus `geometry.py` (Wandfuß einer **Querwand** vor dem Roboter, Zeile v in px unter Bildmitte, in Klammern cm je Pixel):

| Abstand zur Wand | 4,5 cm / 0° (heute) | 4,5 cm / 10° | 4,5 cm / 20° | 8 cm / 15° | 12 cm / 25° |
|---|---|---|---|---|---|
| 10 cm | nicht sichtbar | 80 (0,08) | 23 (0,08) | nicht sichtbar | nicht sichtbar |
| 15 cm | 94 (0,16) | 37 (0,17) | −18 (0,17) | 73 (0,11) | 76 (0,09) |
| 20 cm | 71 (0,28) | 15 (0,30) | −40 (0,29) | 37 (0,18) | 33 (0,14) |
| 30 cm | 47 (0,64) | −8 (0,65) | −64 (0,63) | 0 (0,38) | −18 (0,28) |
| 40 cm | 35 (1,13) | −20 (1,14) | −76 (1,08) | −20 (0,66) | −46 (0,45) |
| 60 cm | 24 (2,55) | −31 (2,54) | −88 (2,37) | −41 (1,43) | −76 (0,94) |

Folgerungen:

1. **Wandfuß als zweiter Abstandssensor vorne:** Er ist ab 11,8 cm Abstand sichtbar (heute) und löst bei 30 cm ca. 0,6 cm je Pixel auf (mit Teilpixel-Genauigkeit 0,2–0,3 cm), bei 20 cm 0,3 cm. Das ist **vergleichbar mit dem Ultraschall** (stabil ±0,5 cm), hat aber einen ganz anderen Fehlermodus (kein Schallkegel, keine Wandenden-Echos, keine Ausreißer durch Lücken).
   Er hilft **nicht** auf den letzten 12 cm vor der Wand (Haltepunkt bei 5,75 cm). Voraussetzung: der Wandfuß hebt sich im Bild ab (Kontrast Boden/Wand, Schatten, Sockelleiste), siehe 1.5.
2. **Boden vor dem Roboter:** der Boden beginnt ab **11,8 cm** vor der Kamera (der Farbsensor sitzt 1,5 cm hinter der Vorderkante). Bei 13 cm/s sind das **ca. 0,9 s Vorwarnung** für Boden, der anders aussieht (schwarz = hoher Kontrast, robust). Mit 10° Neigung reicht der Boden ab 7,5 cm.
3. **Seitenwände:** die Wandfüße der Seitenwände laufen auf den Fluchtpunkt in Bildmitte zu, Steigung u/v = seitlicher Abstand / Höhe. Bei Einbau rechts (Kamera 4,75 cm von der Mitte) im 28-cm-Gang: rechts 9,25 cm (Steigung 2,06, Linie von (145, 71) bei 20 cm Tiefe zum Horizont), **links 18,75 cm (Steigung 4,2)**: der linke Wandfuß ist erst ab ca. 37 cm Tiefe im Bild (am Bildrand) und läuft dann in einem schmalen Streifen nahe dem Horizont aus. Eine **Auswertung von zwei Wandfuß-Linien mit Schnittpunkt (Fluchtpunkt) funktioniert mit dieser Einbaulage daher nicht**; die rechte Linie allein plus Seitenabstand vom Ultraschall kann den Gierwinkel liefern (Verfahren V3).
4. **Gierwinkel aus der Querwand-Linie ist schwach:** eine Querwand im Abstand d, Gierwinkel ψ zur Wand: Zeilenneigung ≈ h·tan ψ / d. Bei d=20 cm und ψ=5° sind das 1,1° Neigung = 3 px Höhenunterschied über die halbe Bildbreite (bei 10° 6 px). Das Gyro (0,1° im Mittel) ist hier viel besser; die Kamera taugt für den Gierwinkel nur als **absoluter Bezug zur Wand** (Gyro driftet, Wand nicht), nicht als Konkurrenz.
5. **Höhere Einbaulage hilft der Geometrie** (8 cm / 15° Neigung: Wandfuß ab 11 cm sichtbar, Auflösung bei 30 cm 0,38 cm/px statt 0,64, Linienneigung knapp doppelt), ist aber eine **Hardwareentscheidung** (`[ENTSCHEIDUNG]` D1 in README) und ändert das, was die Kamera von der Wand sieht (weniger Wandfläche, mehr Boden).

## 1.4 Die Kamera ist nicht auf der Drehachse: Parallaxe beim Drehen

Die Kamera sitzt 8,25 cm vor und 4,75 cm rechts der Drehmitte (Abstand 9,5 cm). Beim Drehen auf der Stelle (42°/s, nach rechts) bewegt sie sich selbst mit **6,0 cm/s nach rechts und 3,5 cm/s nach hinten**:

| Wand vor der Kamera in | Drehung allein | Querverschiebung durch Parallaxe | gesamt | Anteil Parallaxe | Ausdehnung |
|---|---|---|---|---|---|
| 10 cm | −230 px/s | −190 | −420 | 82 % | −0,35/s |
| 15 cm | −230 | −127 | −357 | 55 % | −0,23/s |
| 20 cm | −230 | −95 | −325 | 41 % | −0,17/s |
| 30 cm | −230 | −63 | −293 | 27 % | −0,12/s |
| 60 cm | −230 | −32 | −262 | 14 % | −0,06/s |

Folgerungen: (a) die Kamera misst beim Drehen **mehr als nur die Drehung**; ohne Gyro lässt sich Drehrate und Abstand nicht trennen. (b) Mit Gyro ist der Rest (**Residuum = Kameraverschiebung − Gyro-Anteil**) ein
**Abstandssignal** (∝ 1/z) und zugleich ein Fingerabdruck für die Drehung um die Roboterachse: dreht er stattdessen um eine verhakte Ecke, ändern sich Residuum und Ausdehnung (Verfahren V1, Fehlerbild F2).
(c) Die Eichung „px je Grad“ muss darum **bei mehreren Wandabständen** gemessen werden (E5).

## 1.5 Das größte Risiko: Struktur

Wände und Boden sind weiß. Optischer Fluss und Phasenkorrelation brauchen **Bildstruktur** (Kanten, Fugen, Schatten, Flecken, Aufkleber). Befund: Linien nur in 25 % der Bilder, Kanten nie. Die Synthetik-Rechnung
(Prototyp `egomotion.py`, zufällige glatte Struktur, 160×120) zeigt, wo die Grenze liegt:

| Struktur (mittlere Gradientenenergie `energy`) | Rauschen 1 | Rauschen 3 | Ergebnis |
|---|---|---|---|
| 80 (kontraststark) | Fehler dx 0,17 px, Ausdehnung 0,005 | 0,13 px, 0,005 | sehr gut |
| 7–8 (30 % Kontrast) | 0,12 px, 0,004 | 0,14 px, 0,002 | gut |
| ca. 1–2 (10 % Kontrast) | 0,14 px, 0,002 | **0,66 px, 0,019** | Grenze: Rauschen entscheidet |
| unter 0,3 (4 % Kontrast) | 0,56 px, 0,016 | 1,4 px, 0,028 | nicht brauchbar (Stillstand „sieht“ dx = 1,2 px) |

Daraus der **Qualitätswert** `energy ≥ 1` (und `peak ≥ 0,06`) im Prüfer: darunter sagt die Kamera „weiß nicht“ und zählt nicht. **Ob die echten Labyrinthbilder darüber liegen, ist die erste Frage an die Kamera-Session (E1).**
Fällt sie negativ aus, bleibt der Plan sinnvoll in verkleinerter Form (siehe README „Rückfallplan“): Boden-Vorausschau (Kontrast schwarz/weiß ist stark), Selbstüberwachung, und die Hardwareoptionen aus Plan 03 (Beleuchtung, Neigung, Bodensensor).

## 1.6 Zeit und Rechenzeit

* Eine Auswertung `motion()` braucht 1,2 ms (x86, 160×120), auf dem Pi 5 geschätzt 3 ms → bei 15 Bildern/s rund 5 % eines Kerns, im Kamera-Kindprozess.
* Der Zeitbezug zum Rest muss **gemessen** werden (E2): Aufnahmezeit `ct` gegen Gyro (Kreuzkorrelation der Drehrate), Verzögerung bis zur Meldung, Bildabstand und Ausfälle. Die Verzögerung zwischen Belichtung und Meldung ist unbekannt (bei libcamera typisch zwei bis drei Bildabstände, also 130–200 ms bei 15 fps, nicht gemessen); der Fahrcode arbeitet im 10-ms-Takt: der Prüfer arbeitet mit **0,4 s Bestätigungszeit** (`confirm_s`), die Latenz spielt dafür keine Rolle, für Rückzug-Zeitpunkte schon.
