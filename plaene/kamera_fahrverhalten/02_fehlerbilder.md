# 2. Fehlerbilder: was schiefgehen kann, wie es heute erkannt wird, was die Kamera beitragen kann

Stand 2026-12-02. Für jedes Fehlerbild: **was passiert**, **wie der Fahrcode es heute bemerkt** (Namen aus `docs/projekt/fahrcode.md`), **Lücke**, **Beitrag der Kamera**, **Alternativen ohne Kamera**, **Priorität**
(Nutzen für Ziel Z3/Z4/Z5/Z7 mal Machbarkeit; A hoch, C niedrig). Die ehrliche Regel dabei: wo ein anderer Sensor besser ist (z. B. das Gyro für Drehwinkel), steht das hier und die Kamera soll
nur **bestätigen oder die Lücke füllen**, nicht konkurrieren.

## Übersicht

| Nr | Fehlerbild | heute erkannt durch | Kamera füllt | Prio |
|---|---|---|---|---|
| F1 | Festfahren vorwärts (Ketten rutschen, Roboter steht) | Stillstandswächter (nur wenn auch die Encoder stehen), Abstand vorne sinkt zu wenig (`_front_slips`, erst nach 8 cm Encoderweg), Fortschrittsprüfung am Fahrtende (ab 15 cm) | schnell (ca. 0,4 s statt 0,6–1 s) und **auch ohne Wand in Reichweite** | **A** |
| F2 | Verhaken beim Abbiegen (Ecke an der Wand, dreht nicht oder um die falsche Achse) | Gyro-Abweichung → Nachkorrektur, Encoder-Sicherung (1,6-fache Strecke), Stillstandswächter; Zentrieren vor der Drehung verhindert vieles | Verschiebung/Ausdehnung beim Drehen (Drehpunkt-Test), Bestätigung ohne Gyro | **A** |
| F3 | Komisches Drehen beim Fahren (schleift schräg, taumelt, Lenkung kämpft) | Seitenwert ≤ 2,5 cm = Kontakt, `sticking`-Anteil, Gyro-Schrägstand | Drehrate und Ruckeln unabhängig vom Gyro, Wandfuß seitlich | B |
| F4 | Rückwärts verkeilt oder rutscht (hinten kein Sensor) | nur Stillstandswächter; Rutschen unbemerkt, Rückweg `_way_back` geschätzt | **belegt echte Rückwärtsfahrt** (Ausdehnung negativ), erkennt Rutschen | **A** |
| F5 | Positionsfehler durch Schlupf (Kachel verfehlt) | Wandmuster-Abgleich (`_check_tile`), Haltepunkt per Median | Naht-/Wandfuß-Zähler als unabhängige Strecke | B |
| F6 | Vom Schiedsrichter versetzt/hochgehoben (Lack of Progress) | Taster K3 | „geschoben“-Erkennung als Diagnose/Gegenprobe | C |
| F7 | Kamera selbst blind, dunkel, geblendet, eingefroren | Aufpasser-Thread: Prozess weg, 10 s kein Bild | Selbstprüfung des Bildinhalts (V2) | A (Voraussetzung für alles) |
| F8 | Boden-Erkennung verpasst oder falsch (Schwarz/Rot/Blau/Silber) | Farbsensor, **noch nicht kalibriert** (alles „normal“) | Boden-Vorausschau als zweite Meinung (V6), schwarz ist robust | **A** (solange Farbsensor nicht kalibriert) |
| F9 | Bodenwellen, Brücken, Hindernisse (Regelwerk 2027), später Rampen | nichts | Boden-/Konturauswertung (V7) | B (Z7) |
| F10 | Ultraschall vorne irreführend (Wandende im Schallkegel, ferne Echos, Ausfall) | Haltepunkt-Sprung (`FRONT_JUMP_CM`), EchoWatch (lange kein Echo), Median | zweiter Abstand aus dem Wandfuß (V3), Querprüfung | B |
| F11 | Gyro driftet oder fällt aus | Neustart, Rückfall auf Encoder + Seitenwände | absoluter Wandbezug (V3/V4), Drehratenvergleich | C |

## F1 Festfahren vorwärts

* **Was passiert:** eine Kette hängt an einer Kante/Fuge/Wandende, oder beide Ketten rutschen auf dem Boden (echt: Lauf 14:12 „drei Rückzüge in drei Sekunden“; Encoder meldeten 22 cm, der Abstand vorne sank nur 9,5 cm).
* **Heute:** `StallWatch` schlägt nur an, wenn sich **die Encoder** nicht bewegen (`STALL_S` 1 s, `STALL_DEG` 6°); rutschende Ketten bewegen die Encoder aber. Dafür gibt es `_front_slips` (Abstand vorne sinkt über 8 cm Encoderweg um weniger als 0,5 × Strecke, nur mit Wand in Reichweite) und die Fortschrittsprüfung am Fahrtende. Beides braucht **eine Wand vorne** und mindestens 8–15 cm Weg.
* **Lücke:** (1) Zeit: bis 8 cm Encoderweg dauert ca. 0,6 s (bei Tempo ×1,3 weniger), danach erst der Rückzug. (2) **Offener Raum / Strecke ohne Wand vorne in Reichweite** („kein Echo“ heißt „offen“): keine Erkennung, die Position läuft weg (Halt nur nach Encoder, `DRIVE_SLIP` 12 %). (3) Rückzug-Entscheidungen beruhen auf dem Abstand, nicht auf „bewegt er sich?“.
* **Kamera:** Ausdehnung/Verschiebung ≈ 0 bei laufenden Ketten (Encoder-Geschwindigkeit ≥ 4 cm/s) über 0,4 s, **und** der Ultraschall steht oder hat nichts → `festgefahren`. Zusätzliche Information: Ausdehnung × Wandabstand ergibt die tatsächliche Geschwindigkeit in cm/s (Eichung E5) und damit den **wirklichen Weg** (für `_way_back` und den Haltepunkt).
* **Alternativen:** Beschleunigungssensor des MPU-6050 (ungenutzt): beim Anfahren und Festfahren gibt es Beschleunigung und Ruck, Dauerfahrt ist glatt, rutschende Ketten vibrieren stark; **billig, braucht keine Bildstruktur** (siehe 03, A1). Optischer Bodenflusssensor (PMW3901/PAA5100-Klasse) an der Unterseite misst die wahre Bewegung über Grund direkt (03, H5). Strom der Motoren (BrickPi3 liefert keinen Strom, nur Leistung %).

## F2 Verhaken beim Abbiegen

* **Was passiert:** beim Drehen auf der Stelle streifen die Ecken die Wand (Drehkreis 12,8 cm, Wand 14 cm von der Mitte, nur 1,2 cm Luft). Dreht eine Ecke in die Wand, rutschen die Ketten (Encoder zählen), der Roboter dreht nicht oder **schwenkt um die verhakte Ecke**: er dreht und verschiebt sich zugleich, oft schräg nach hinten oder zur Seite. Danach stimmt Richtung oder Position nicht.
* **Heute:** (a) vorbeugend: Zentrieren vor der Drehung (`TURN_FRONT_MIN_CM`, `TURN_SIDE_MIN_CM`), früheres Abschalten, Stufendrehung bei kleinem Gang. (b) erkennend: Gyro-Winkel gegen Sollrichtung, bis `GYRO_TURN_RETRIES` Nachkorrekturen, Sicherung `limit` (1,6 × erwartete Encoderstrecke + 40), `StallWatch`. Ohne Gyro nur Encoder + Stillstandswächter.
* **Lücke:** Das **Gyro erkennt, dass er nicht dreht**, nicht dass er dabei **wandert** (Verschiebung, Schwenken um eine Ecke). Fällt das Gyro aus, ist das Erkennen blind. Die Position wird nach der Drehung nicht geprüft (erst das Wandmuster an der nächsten Kachel).
* **Kamera:** Drehpunkttest: beim Drehen um die Roboterachse sind Verschiebung (dx) und Ausdehnung (zoom) **vorhersagbar** (Tabelle 1.4: bei 20 cm Wandabstand −325 px/s und −0,17/s für 42°/s); weicht das Verhältnis stark ab oder kommt eine vertikale Bildverschiebung/Nick dazu (Ecke steigt auf die Wand), meldet der Prüfer `schwenkt`; bleibt die Verschiebung bei laufenden Ketten aus, `dreht_nicht`. **Aus der Reaktion:** sofort stromlos (kein Weiterdrücken), gerade kleiner Rückzug in der Gegenrichtung des Verhakens, erst dann neu drehen (Plan 04, Leiter).
* **Alternativen:** Gyro-Z ist hier der beste Sensor für „dreht nicht“; für „wandert“ hilft der **Ultraschall seitlich/vorne** (Abstandsänderung von mehr als der Drehparallaxe) und die **Beschleunigung** (Querbeschleunigung beim Schwenken, Ruck beim Anlaufen an die Wand).

## F3 Komisches Drehen beim Fahren

* **Was passiert:** Die Kante schleift an einer Seitenwand, der Roboter fährt schräg, taumelt oder pendelt (Läufe 15:42–15:46: in 12 von 47 Fahrten Seitenkontakt, teils 20 cm lang).
* **Heute:** Seitenwert ≤ 2,5 cm zählt sofort (nur diese Seite lenkt), `sticking` nach 10 cm → Rückzug in Stufen; Gyro-Lenkung (`GYRO_STEER`) hält die Sollrichtung.
* **Kamera:** (a) Drehrate unabhängig vom Gyro (`dreht_komisch`: mehr als 12°/s bei Geradeausfahrt); (b) **Ruckeln**: Hochfrequenzanteil der dx/dy-Reihe (rattern beim Schleifen), V8; (c) seitlicher Wandfuß (rechte Linie, Steigung 2,06 bei 9,25 cm Abstand: Abstand = Steigung × Kamerahöhe) als zweiter Seitenabstand, mit dem Ultraschall zu vergleichen.
* **Alternativen:** Beschleunigung quer (Reibung der Kante), Ultraschall (schon da).

## F4 Rückwärts verkeilt oder rutscht

* **Was passiert:** Rückwärtsfahren hat keinen Sensor hinten. Die hintere Ecke kann an eine Wand schwenken; die Ketten rutschen, die Encoder zählen. Bekannte Grenze (`docs/projekt/fahrcode.md`, Rückwärtsfahren): mit mehr als ca. 6° Schrägstand und über 2 cm Versatz verkeilt er sich, ohne dass es auffällt.
* **Heute:** nur Stillstandswächter. Der Rückweg nach einem Rückzug (`_way_back`) wird aus der Abnahme des Abstands vorne geschätzt, wenn eine Wand da ist.
* **Kamera:** **Sie schaut nach vorn, sieht also die Rückwärtsfahrt als Schrumpfen** (negative Ausdehnung). Ausdehnung × Wandabstand = rückwärts zurückgelegter Weg. Bleibt sie aus (ohne dass die Encoder stehen), ist er verkeilt: `festgefahren` (Richtung rückwärts). Das ist für die Kamera die **wertvollste Erkennung**, weil kein anderer Sensor in diese Richtung sieht.
* **Alternativen:** Beschleunigungssensor (Ruck am Anschlag); ein Ultraschall hinten (Hardware, Regel 3/4: Entscheidung Projektinhaber).

## F5 Positionsfehler durch Schlupf

* **Was passiert:** Fahrten enden zu kurz/zu weit, die angenommene Kachel verrutscht (Lauf 15:13).
* **Heute:** Haltepunkt nach Abstand vorne (Median), Nachsetzen, **Wandmuster-Abgleich** bei jeder Ankunft (nur Simulation geprüft).
* **Kamera:** (a) tatsächliche Strecke je Fahrt aus Ausdehnung × Abstand (grob, 10–20 %); (b) **Kachelnähte zählen** (V5): jede Naht, die durch eine feste Bildzeile läuft, ist eine Kachelgrenze (Naht ca. 1 mm sichtbar nur im Nahbereich, 11,8–20 cm vor dem Roboter); damit gäbe es einen **absoluten Längenbezug je Kachel**, wenn die Nähte erkennbar sind (E16 klärt das, hängt am echten Feld).
* **Alternativen:** optischer Bodenflusssensor (genauer, 03 H5), Gyro/Encoder wie heute.

## F6 Versetzt/hochgehoben

* **Was passiert:** Lack of Progress: der Schiedsrichter setzt den Roboter um; er muss das mitbekommen (K3) und danach die Richtung neu setzen.
* **Kamera:** Szene ändert sich stark ohne Encoder-Bewegung (`geschoben`); nur **Diagnose**, K3 bleibt maßgeblich (Regelwerk: das Team meldet LoP).

## F7 Kamera selbst ausgefallen oder unbrauchbar

* **Was passiert:** Objektiv verdeckt/verschmutzt, zu dunkel (Brücken, 25 cm Decke), geblendet (Kamerablitze von Zuschauern, Regelwerk 3.8), Bildstrom friert ein, CSI-Fehler.
* **Heute:** Aufpasser-Thread (`CAM_HANG_S` 10 s, Neustart); Helligkeitsgrenze `CAM_DARK_LEVEL` für die Kantensuche.
* **Kamera/Prüfer:** Selbstprüfung (V2): Bildzähler läuft, aber Bildinhalt **identisch** (Sensorrauschen fehlt → eingefroren), Helligkeit außerhalb, Struktur dauerhaft null, Peak-Schärfe unter Schwelle. Folge: Kamera meldet „weiß nicht“, **nie** Alarm; Warnung auf der Webseite. Grundsatz aus Plan 04: **ohne verlässliche Kamera fährt der Roboter genau wie heute.**

## F8 Bodenerkennung

* **Was passiert:** Der Farbsensor ist noch nicht eingemessen (alle Böden „normal“): Schwarz würde befahren (LoP −15, Zeit). Auch kalibriert gibt es Fehlmessungen (Weiß mit mehr Helligkeit = Silber).
* **Kamera:** Der Boden ab 11,8 cm vor der Kamera ist im Bild; schwarz gegen weiß ist **starker Kontrast** (kein Fine-Tuning nötig), Blau/Silber/Rot sind Farbunterschiede mit eigenem Weißabgleich über den Boden. **Zusatzwarnung** (Bremsen/Anhalten vor der Kante), nicht Ersatz: der Farbsensor bleibt maßgeblich, wenn kalibriert. Konfliktregel: Kamera meldet „schwarz voraus“, Farbsensor „normal“ → anhalten und mit Farbsensor am Ende der Fahrt prüfen (kostet 1 s), nicht blind befahren.
* **Alternativen:** Farbsensor einmessen (`python3 call.py --rgb`; Aufgabe des Projektinhabers, ohnehin zwingend).

## F9 Bodenwellen, Brücken, Hindernisse, Rampen

* **Regeln 2027** (siehe `docs/regelwerk_2027.md`): Bodenwellen ≤ 1 cm (5 Punkte je Kachel, wenn danach erfolgreich eine Kachel ohne Bodenwelle besucht wird), Hindernisse ≥ 15 cm hoch, mindestens 20 cm von Wänden oder an einer Wand und ≥ 20 cm von der gegenüberliegenden Kachelkante; umgestoßene bleiben liegen; Brücken mit 25 cm lichter Höhe; Rampen/Treppen später.
* **Heute:** nichts davon wird erkannt. Hindernisse in einer Kachel verfälschen Ultraschall (Wand vorne scheinbar näher) und Wandmuster.
* **Kamera:** Hindernis ≥ 15 cm hoch ist im Bild ein **Gegenstand mit eigener Silhouette** (Deckung der Wand, Tiefensprung, Schatten) zwischen Roboter und Wand; Bodenwelle (≤ 1 cm) ist im 4,5-cm-Blick eine **Kante mit Schatten quer über den Boden** im Bodenbereich (ab 11,8 cm) und beim Überfahren ein **Nickimpuls** (dy-Verschiebung 5,5 px je Grad); Brücke: **Helligkeitssprung** (Decke) + Wandfußverlauf. Vorgabe des Projektinhabers (2026-12-01): das ist das Ziel der Kamera.
* **Alternativen:** Beschleunigungssensor (Nick/Neigung beim Überfahren, sicher für Bodenwellen und Rampen, **nicht** vorausschauend); Ultraschall-Auffälligkeit (Wand näher als Raster).

## F10 / F11 (Unterstützung, kurz)

* **F10 Ultraschall vorne irreführend:** der Wandfuß liefert einen zweiten Abstand (V3). Weichen beide mehr als 3 cm (Einbaumaß und Eichung vorausgesetzt) ab, ist einer verdächtig; **nicht entscheiden, wer recht hat**, sondern die Abweichung melden und den Haltepunkt vorsichtig nach dem sicheren Rasterwert (Median beider) setzen. Zielt auf Haltepunkt-Sprünge (Lücken, ferne Echos, `FRONT_JUMP_CM`).
* **F11 Gyro driftet/fällt aus:** Der absolute Bezug zu einer Wand (rechte Wandfuß-Linie mit Ultraschall-Seitenabstand → Gierwinkel zur Wand, V3) korrigiert den Trimm unabhängig vom Gyro; das ist die Wirkung, die `heading_trim` heute über die Seitenwand-Schätzung (`HeadingEstimate`) bekommt.

## Priorisierung (Empfehlung)

1. **F7** (Selbstprüfung) – ohne sie ist nichts davon sicher.
2. **F1 + F4** (Festfahren vorwärts und rückwärts über die Bildausdehnung) – klarer Nutzen, die Kamera ist hier der einzige oder schnellere Sinn, einfache Auswertung.
3. **F2** (Drehpunkttest beim Abbiegen) – baut auf derselben Auswertung auf, Gyro bleibt Hauptsensor.
4. **F8** (Boden-Vorausschau, solange der Farbsensor nicht kalibriert ist).
5. F10, F3, F5, F9, F11, F6.

Parallel dazu ist ein **Vergleich mit dem Beschleunigungssensor** sinnvoll, weil er F1, F2, F3, F4 und F9 ohne Bildstruktur anspricht (03, A1; Experiment E-A in der Anleitung).
