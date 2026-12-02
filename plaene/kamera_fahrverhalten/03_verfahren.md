# 3. Verfahren und Umsetzungsmöglichkeiten

Stand 2026-12-02. Jedes Verfahren: **Prinzip**, **Rechnung**, **Aufwand**, **Stärken/Schwächen**, **Abnahmekriterium** (messbar) und **welches Experiment** (Anleitung 05) es prüft. Prototypen liegen in
[prototypen/](prototypen/) und sind mit synthetischen Bildern getestet (`python3 plaene/kamera_fahrverhalten/prototypen/test_prototypen.py`, 22 Tests). **Kein Verfahren ist an echten Bildern geprüft.**
`[ENTSCHEIDUNG]` markiert, was der Projektinhaber entscheidet (Regel 3/4).

Reihenfolge nach Nutzen und Risiko: **V2 → V1 → V6 → V3 → V5 → V4 → V7 → V8**; Hardwareoptionen **H1–H6**; Alternativen ohne Kamera **A1–A3**.

---

## V1 Eigenbewegung: Verschiebung, Ausdehnung, Stillstand (Kern des Plans)

**Prinzip.** Aus zwei aufeinanderfolgenden Graubildern die Bewegung der Szene schätzen: Verschiebung (dx, dy), Ausdehnung (zoom).
* dx: Drehung (und Querbewegung), 5,5 px je Grad;
* zoom > 0: Fahrt auf die Wand zu, zoom < 0: rückwärts; Ausdehnung × Wandabstand = Geschwindigkeit in cm/s;
* dy: Nicken (Bodenwelle, Rampe), 5,5 px je Grad;
* alles ≈ 0 bei laufenden Ketten: Festfahren.

**Rechnung (Prototyp `egomotion.py`).**
1. 320×240 → 160×120 (Mittel über 2×2), Graustufen.
2. **Phasenkorrelation** (FFT mit Hann-Fenster, Teilpixel per Parabel): grobe globale Verschiebung, auch bei 15 px je Bild; Schärfe `peak`.
3. Bild b um die ganzen Pixel zurückschieben, dann **Lucas-Kanade über das ganze Bild** mit dem Modell `u = tx + e·x`, `v = ty + e·y` (`affine_flow`): Rest-Verschiebung und Ausdehnung `e` je Bild; Strukturmaß `energy` (mittlere Gradientenstärke).
4. Raten je Sekunde = Wert / Bildabstand (Zeitstempel `ct`).
Aufwand 1,2 ms je Paar (x86), geschätzt 3 ms auf dem Pi 5.

**Varianten (nach der ersten Auswertung echter Bilder wählen).**
* *Zonen:* drei Streifen (links/Mitte/rechts × unten) getrennt auswerten: Querwand in der Mitte, Seitenwände außen. Parallaxe (Tiefe) wird sichtbar: Seitenwand (näher) verschiebt sich anders als die ferne Querwand → **Tiefenhinweis** ohne zusätzlichen Sensor.
* *Nur Bodenstreifen* (untere Bildhälfte, ab 11,8 cm vor der Kamera): Boden hat bekannte Geometrie, Ausdehnung ↔ Geschwindigkeit ist dort direkt (v = zoom_boden · z_boden), unabhängig von der Wand.
* *OpenCV* (`calcOpticalFlowPyrLK`, `phaseCorrelate`): schneller zu schreiben, bessere Robustheit; neue Bibliothek auf dem Pi (`python3-opencv`), `[ENTSCHEIDUNG]` D3. Die numpy-Fassung braucht keine neue Bibliothek.
* *Merkmalspunkte statt Gesamtbild* (FAST/Shi-Tomasi + LK): robuster bei wenigen Strukturen, aber mehr Code; erst probieren, wenn die Ganzbild-Variante an echter Struktur scheitert.

**Stärken.** Unabhängig von Encodern, Gyro und Ultraschall; trennt Fahren/Drehen/Stehen; liefert die einzige Information über **Rückwärtsfahrt** (F4).
**Schwächen.** Braucht Bildstruktur (1.5); Parallaxe beim Drehen (1.4); Rolling Shutter und Unschärfe bei langer Belichtung; Gleichmäßigkeit der Beleuchtung (Brücken, Blitz).

**Abnahme.** (a) Auf echten Daten: bei Referenzfahrten (E5) liegt die geschätzte Geschwindigkeit (zoom × Wandabstand aus dem Ultraschall) im Median **innerhalb 20 %** der Encoder-Geschwindigkeit bei mindestens 80 % der Bildpaare mit Struktur; Drehung: Steigung dx gegen Gyro-Rate mit Korrelation ≥ 0,9. (b) Stillstand (E4): Betrag von dx < 2 px/s, zoom < 0,05/s in 99 % der Bildpaare. (c) **Struktur verfügbar**: in mindestens 80 % der Fahrzeit `energy ≥ 1` (E1).

---

## V2 Bild-Selbstprüfung (Voraussetzung für alles)

**Prinzip.** Die Kamera muss ehrlich sagen können: „ich sehe gerade nichts Brauchbares“.
* **Eingefroren:** Bildzähler läuft, Bildinhalt bit-identisch oder Differenz zum vorigen unter dem **Sensorrauschen** (ein lebender Sensor hat immer ≥ 0,3–1 Graustufe Rauschen) über 0,5 s → `eingefroren`.
* **Dunkel/zu hell/geblendet:** Mittel < `CAM_DARK_LEVEL` (25), Mittel > 240 oder > 5 % der Pixel gesättigt, plötzlicher Helligkeitssprung > 50 in einem Bild (Blitz).
* **Verdeckt:** Struktur null und sehr gleichmäßige Helligkeit über das ganze Bild (Hand, Dreck).
* **Keine Struktur:** `energy < 1` oder `peak < 0,06` → „weiß nicht“ (nicht Alarm).
**Ergebnis:** ein Gesundheitsfeld je Bild (`ok`, `dunkel`, `geblendet`, `verdeckt`, `eingefroren`, `kein_gefüge`). Schwächste Garantie: der Prüfer (04) behauptet bei „nicht ok“ **nichts**.
**Abnahme.** Fehlalarmrate: in 10 Läufen höchstens 1 Fehlmeldung `eingefroren/verdeckt`; E13: abgedeckt, dunkel, geblendet werden in < 1 s erkannt (je 10 Versuche).

---

## V3 Wandfuß-Linien: zweiter Abstand vorne, Seitenabstand, absoluter Gierwinkel

**Prinzip.** Der Wandfuß ist die Grenze Boden/Wand. Bei bekannter Kamerahöhe `h`, Neigung `p` und Horizontzeile liefert seine Bildzeile den Abstand (Prototyp `geometry.py`):
`d = h / tan(atan(v / f) + p)` für eine Querwand; für eine Seitenwand parallel zur Fahrtrichtung liegt der Wandfuß auf einer Geraden durch den Fluchtpunkt mit Steigung `u/v = s/h` (s = seitlicher Abstand). Der Gierwinkel zur Wand verschiebt den Fluchtpunkt um `f · tan ψ` (5,5 px je Grad).
* **Vorne:** Zeile der Boden/Wand-Kante in der Bildmitte (Streifen um die Mitte, RANSAC-Linie wie in `vision/analysis.py` vorhanden) → Abstand zweiter Sensor.
* **Seite rechts:** Linie im rechten Bilddrittel → s = Steigung · h; mit dem Ultraschall-Seitenwert (s_us) als Vorwissen lässt sich ψ aus der Verschiebung der Linie schätzen (eine Gerade genügt, Steigung ist durch s_us festgelegt).
* **Eichung:** `h`, `p` und Horizontzeile aus einer **Eichfahrt** (E0): Roboter vor einer Wand in bekannten Abständen, Fit der Zeilen → Parameter (kleinste Quadrate). Ergebnis als Datei `data/camera.json` `[ENTSCHEIDUNG]` D2 (neue Kalibrierdatei wie `ultrasonic.json`).
**Stärken.** Absolut (kein Drift), anderer Fehlermodus als der Ultraschall, nutzt vorhandene Linienerkennung. **Schwächen.** Kontrast Wandfuß/Boden (weiß auf weiß; Schatten und Sockel helfen); nur ab 11,8 cm sichtbar; Linksseite kaum sichtbar (1.3); Neigungsfehler `p` geht direkt in `d` ein (1° = 5,5 px = ca. 3,5 cm bei 30 cm!). Darum muss `p` pro Montage geeicht werden und darf sich nicht lockern.
**Abnahme.** E15: Abstandsfehler gegen Lineal ≤ 1,0 cm (Median) und ≤ 2,0 cm (p95) für 12–40 cm bei mindestens 70 % der Bilder; Gierwinkel (rechte Linie + Ultraschall) gegen Gyro-Referenz ≤ 2° (p90).

---

## V4 Senkrechte Kanten (Wandenden, Pfosten, Ecken)

**Prinzip.** Vorhanden (`vision/analysis.py`: `vertical_edges`, Peilwinkel). Neu: nicht als Orientierung, sondern als **Ereigniszeitpunkt**: ein Wandende, das am Bildrand erscheint, zeigt die Tür zu einer offenen Nachbarkachel; der Moment, in dem es mittig oder am Rand passiert, ergibt einen Längenbezug (Wandende ist an einer Kachelgrenze, 30 cm Raster).
**Befund:** 0 von ca. 400 Bildern → vermutlich wegen weißer Wände ohne Kante bei 4,5 cm Höhe. **Nur** verfolgen, wenn E1 zeigt, dass es Kanten gibt (andere Beleuchtung, Schattenwurf).
**Abnahme.** Trefferquote ≥ 80 % an echten Wandenden (E16b) bei ≤ 0,2 Fehlmeldungen je Kachel.

---

## V5 Bodennähte zählen (Längenbezug je Kachel)

**Prinzip.** Im unteren Bildstreifen (Boden 11,8–20 cm vor der Kamera: ca. 0,1–0,3 cm je Pixel, eine Naht von 1 mm ist 1 px) quer verlaufende dunkle/helle Linien erkennen, deren Position mit der Fahrt nach unten wandert. **Jede Naht, die eine feste Zeile `v0` quert, ist eine Kachelgrenze**; der Zeitpunkt wird gegen den erwarteten Encoder-Stand (30 cm) verglichen → Positionsfehler je Kachel. Beim Drehen/Anhalten Zählung einfrieren.
**Voraussetzung.** Nähte sind im echten Feld sichtbar (Kacheln aus Platten? Folien? Klebeband?) und in 4,5 cm Höhe auflösbar. Ungeklärt, E16.
**Stärken.** Absolute Längenmarke je Kachel, löst Z4 an der Wurzel. **Schwächen.** Nähte fehlen oder sehen je nach Feld (Teppich/PVC/Holz) ganz anders aus; Schmutz und Klebeband täuschen.
**Abnahme.** E16: Zählgenauigkeit ≥ 95 % der Kachelgrenzen auf mindestens 3 verschiedenen Feldbelägen, Fehlzählungen ≤ 1 je 50 Kacheln.

---

## V6 Boden-Vorausschau: Schwarz, Blau, Silber, Rot (zweite Meinung zum Farbsensor)

**Prinzip.** Boden-Region (untere Bildhälfte, ab 11,8 cm vor der Kamera) in Farbmerkmalen wie der Farbsensor (`2r/c`, `2g/c`, `2b/c`, Helligkeit relativ zum Weiß), **Referenz Weiß aus demselben Bild** (Boden im Nahbereich, Weißabgleich fest). Klassifikator wie `hardware/color_sensor.classify` (normierter Abstand je Farbe, Verwerfen ab 6 Sigma), eingemessen mit `call.py`-ähnlichem Ablauf. Schwarz (L < 25 % des Weiß) ist eindeutig; Silber/Weiß nur über Helligkeit (schwierig), Blau/Rot über Farbe.
Ergebnis: `boden_voraus` {farbe, abstand_cm, sicherheit} in Bildzeilen → Abstand über Geometrie (V3). Warnung bei schwarz **vor** dem Farbsensor (ca. 0,9 s früher bei 13 cm/s) – Reaktion nur: Tempo raus, **am Farbsensor bestätigen** (nicht allein anhalten und Karte schreiben).
**Abnahme.** E14: Schwarz in ≥ 98 % der Anfahrten ab ≥ 10 cm erkannt, **0 Fehlalarme in 200 Kachelfahrten auf weißem Boden**; Blau/Rot ≥ 90 % bei ≤ 2 % Fehlalarmen.

---

## V7 Hindernisse, Bodenwellen, Brücken, Rampen (Z7)

**Prinzip (Hypothesen, zu messen).**
* **Hindernis (≥ 15 cm hoch):** zwischen Roboter und Wand ein Objekt, das den Wandfuß verdeckt und mehr als 15 cm hoch ist, im Bild also **über** Kamerahöhe (4,5 cm) steht: Wandfuß liegt **tiefer im Bild** als die Wandlinie (Boden/Objekt-Kontaktlinie), Silhouette mit senkrechten Kanten.
* **Bodenwelle (≤ 1 cm):** quer verlaufende Schattenlinie auf dem Boden (im Boden-Streifen), Zeile → Abstand (V3); beim Überfahren Nickimpuls `dy` (Phasenkorrelation, 5,5 px je Grad: 1 cm Höhe auf 10 cm Strecke = 6°).
* **Brücke/Decke:** plötzlicher Helligkeitsabfall + Beleuchtung von oben fehlt; die Fahrstrecke darunter ist wie normal.
* **Rampe:** Neigung → Horizont wandert (dy), Gyro/Beschleunigung für die Neigung.
**Zusammenspiel:** Neigung am sichersten über den **Beschleunigungssensor** (A1), die Kamera ist die Vorausschau.
**Abnahme.** E17: Bodenwelle (Regelmaß, 1 cm) in ≥ 90 % der Anfahrten ab 15 cm erkannt, Fehlalarme ≤ 1 je 100 Kacheln.

---

## V8 Vibration / Ruckeln (Schleifen, Rattern)

**Prinzip.** Hochpass über die dx/dy-Reihe (Zeitfenster 0,5 s): Schleifen und Rattern erzeugen Ruckeln im Bild (Rolling-Shutter-„Wackeln“, Zickzack in dx). Merkmal: Effektivwert des Hochpass-Anteils / mittlere Bildrate. Kombination mit `Kontakt` (Seitenwert ≤ 2,5 cm) als Beleg. Braucht ≥ 15 Bilder/s.
**Abnahme.** E10/E11: Trennt Schleifen von normaler Fahrt (Fläche unter der ROC ≥ 0,9).

---

## V9 Lernen statt Schwellen (nur falls Schwellen nicht reichen)

**Prinzip.** Kleine Entscheidungsregeln (Baum mit 3–4 Ebenen, logistische Regression) auf den Merkmalen (zoom, dx, dy, peak, energy, Encoder, Gyro, Ultraschall) aus **beschrifteten** Aufzeichnungen (E7–E12 mit Beobachter-Beschriftung). Ergebnis nur als **Koeffizienten in `config.py`**, kein Laufzeit-Lernen, keine neue Bibliothek (Training offline mit numpy). Voraussetzung: mindestens 30 Ereignisse je Fehlerklasse und 300 Normalstücke, sonst bleiben es Schwellen aus `consistency.Params`.

---

## Hardwareoptionen `[ENTSCHEIDUNG]` (Regel 3/4, Entscheidung Projektinhaber)

| Nr | Option | Nutzen | Kosten/Risiko |
|---|---|---|---|
| H1 | **Kamera 10–15° nach unten neigen** (Halter) | Boden ab 7,5 cm, Wandfuß ab 7,5 cm, etwa gleiche Auflösung; mehr Boden-Information (Nähte, Farbe) | ändert das Bild, Eichung neu, weniger Wandfläche |
| H2 | **Höher montieren (8 cm) mit 15° Neigung** | Auflösung bei 30 cm 0,38 statt 0,64 cm/px, Linienneigung knapp doppelt | mehr Höhe/Mechanik; Roboterhöhe ≤ 25 cm bleibt kein Problem |
| H3 | **Beleuchtung** (zwei kleine weiße LEDs neben dem Objektiv, **dauernd an, gleichmäßig**) | kürzere Belichtungszeit (weniger Unschärfe), mehr Schatten/Struktur, unabhängig von Raumlicht | **Regelrisiko:** Identification Light ist dediziert, jede andere Benutzung zählt als Fehlidentifikation (6.5), zusätzliche Lichter nur mit Klärung durch die Regeln/Schiedsrichter; Blendung durch Spiegelung |
| H4 | **Weitwinkelobjektiv** (Camera Module 3 Wide ca. 102°, oder M12-Objektiv) | sieht beide Seitenwände und die Ecken (Toter Winkel) | Verzerrung entzerren, Eichung, Auflösung je Grad sinkt, Neubeschaffung |
| H5 | **Optischer Bodenflusssensor** (PMW3901/PAA5100-Klasse, Abstand ca. 15–80 mm, SPI/I2C) nach unten | misst die **wahre Bewegung über dem Boden** (x, y) unabhängig von Ketten, Wänden und Struktur der Wände; löst Festfahren, Rutschen, Weg je Kachel direkt | neue Hardware; Datenblatt (Mindestabstand, Betriebshöhe 1,5 cm über Boden, Feldboden-Oberfläche) prüfen; ersetzt die Kamera für F1/F4/F5 weitgehend |
| H6 | **Zweite Kamera nach unten** (oder Spiegel) | wie H5 mit eigener Auswertung (Nähte, Farbe, Bodenwellen) | Platz, Rechenzeit, Eichung |

Empfehlung der Kamera-Session erst **nach E1/E5** (ob die Struktur reicht), nicht vorher kaufen oder bauen. H1 (Neigen) ist die billigste Änderung mit dem größten Effekt auf V3/V5/V6/V7.

## Alternativen ohne Kamera (zum Vergleich und als Rückfall)

* **A1 Beschleunigungssensor des MPU-6050 (vorhanden, unbenutzt).** Misst Beschleunigung in 3 Achsen. Nutzbar für: Ruck/Anschlag (F1, F2, F4), Nick/Neigung (Bodenwelle, Rampe: F9), Vibrationsmuster beim Schleifen (F3), Anheben (F6). Braucht keine Bildstruktur. Der Treiber liest heute nur Gyro-Z aus dem FIFO (200 Hz, 2 Byte je Messung); Beschleunigung im FIFO würde die Datenmenge verdreifachen (oder gelegentliches Lesen der Register `ACCEL_*_OUT`). `[ENTSCHEIDUNG]` D4. Experiment E-A (Anleitung) nimmt sie nebenbei mit auf.
* **A2 Ultraschall-Auswertung verbessern** (Mehrfachmessung, Plausibilität): schon umfangreich; Erweiterung ist ein anderer Plan.
* **A3 Motorleistung als Lastsignal:** der BrickPi3 meldet Leistung in %, keinen Strom; als Hinweis auf Blockieren nur grob.

## Kostenüberblick der Verfahren

| Verfahren | Rechenzeit (Pi 5, geschätzt) | neue Bibliothek | neue Hardware | Abhängig von Struktur |
|---|---|---|---|---|
| V1 Eigenbewegung | 3 ms je Paar | nein (OpenCV optional) | nein | **ja** |
| V2 Selbstprüfung | < 1 ms | nein | nein | nein |
| V3 Wandfuß | 2 ms | nein | nein (H1 hilft) | Kontrast Wandfuß |
| V4 Kanten | < 1 ms (vorhanden) | nein | nein | ja (Kanten) |
| V5 Nähte | 1 ms | nein | nein (H1 hilft) | Nähte sichtbar |
| V6 Boden | 1 ms | nein | nein | nein (Farbe) |
| V7 Hindernis/Welle | 2 ms | nein | nein (H1/H2 helfen) | Kanten/Schatten |
| V8 Ruckeln | < 1 ms | nein | nein | wie V1 |
