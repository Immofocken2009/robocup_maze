# Analyse: Kanten von Hand einzeichnen und kleines ML-Modell für die Kamera

Stand 2026-12-06. Grundlage: CLAUDE.md, Plan `plaene/kamera_fahrverhalten/` (README, 01–05), `vision/analysis.py`, `vision/egomotion.py`, `tools/cam_review.py`, `docs/projekt/sensoren.md`, `programm.md`, `docs/nicht_erlaubt_aktuell.md`. Auf dem Pi wurde nur gelesen. **Ich habe kein einziges Bild angesehen**: alles unten beruht auf Zählungen aus den Lauf-Logs und auf Rechnung.

## 0. Bestand an Bilddaten

| Lauf | Bilder | Dauer | Linien Boden/Wand | senkr. Kanten | Helligkeit (Median) |
|---|---|---|---|---|---|
| 2026-11-18 (3 Läufe) | 273 | 280 s | 119 (44 %) | 19 | 170–172 |
| 2026-12-01 (5 Läufe) | 455 | 467 s | 121 (27 %) | 69 | 172–182 |
| **gesamt** | **728** | | **240 (33 %)** | **88 (12 %)** | |

Alle 728 Bilder sind **Debug-Vollbilder 2592×1944 mit 1 Bild/s** (ca. 61 % „fährt“, 30 % „dreht“, Rest Zentrieren/Messen). Die `det`-Werte stammen aus dem 320×240-Strom des ISP zur Laufzeit, alle mit denselben Schwellen (`CAM_GRAD_MIN` 18, `CAM_VEDGE_SHARE` 0,30, `CAM_LINE_TOL_PX` 3,0). In keinem Lauf ist `vision.poll` aufgezeichnet (`CAM_ASSIST` war 0). Die Daten liegen auch verschlüsselt in `media/` (8 `.cam`, 30 `.jsonl.gz`, 328 MB). Der Schlüssel wurde nicht angefasst.

**Widerspruch zur Doku:** In 01 §1.1 steht „senkrechte Kanten fast nie (0 von ca. 400)“. Die gespeicherten Werte zeigen 88 von 728 Bildern mit Kante, davon 69 aus den Läufen vom 01.12. Die Schwellen waren in allen Läufen gleich, der Git-Stand nicht. Bevor jemand an diese Zahl anknüpft, sollte man das klären.

**Folgen für alles Weitere:**
- Es gibt keine aufeinanderfolgenden Bildpaare mit 15 fps. Eigenbewegung lässt sich an diesen Daten weder prüfen noch lernen.
- Ob schwarze, blaue oder silberne Kacheln überhaupt im Bild waren, ist unbekannt. Der Farbsensor ist nicht kalibriert, das Log sagt dazu also nichts. Für Bodenfarben gibt es womöglich **null Positivbeispiele**.
- Für Aufgaben an Einzelbildern (Wandfuß, senkrechte Kanten, Nähte) reichen die Bilder aber für den Anfang.

## 1. Einzeichnen von Hand (Annotation)

**Was gezeichnet würde** (nach Nutzen geordnet):

| Nr | Objekt | Form | Wofür |
|---|---|---|---|
| A1 | Wandfuß (Grenze Boden/Wand), je sichtbarer Wand | Polylinie, 2–4 Punkte | V3, `boundary_points`/`fit_lines`, M8/M9 |
| A2 | senkrechte Wandenden/Ecken | senkrechte Strecke (x, y0, y1) | V4, `vertical_edges` |
| A3 | Kachelnähte am Boden | Linie | V5, M11 |
| A4 | Bild-Etikett: „kein Wandfuß sichtbar“, „offener Raum“, „unscharf“, „dunkel“ | Haken je Bild | Fehlalarme zählen, V2 |
| A5 | Bodenfarbflächen (schwarz/blau/silber/rot) | Vieleck | V6, M10, nur wenn solche Bilder existieren |

Wichtig ist A4. Ein Bild, in dem wirklich kein Wandfuß zu sehen ist, ist genauso Wahrheit wie eine eingezeichnete Linie. Erst damit werden Fehlalarme messbar.

**Mindestmengen:** Für das Eichen der Schwellen genügen **150–200 Bilder** mit A1+A2+A4, verteilt über beide Tage und über Fahren und Drehen. Das sind etwa 1–2 Stunden Arbeit, bei einer Linie pro Bild rund 20–30 s. Für M8 (Höhe, Neigung, Horizont) reichen **30–50 Bilder vor einer Querwand in bekanntem Abstand**, aufgenommen nach E0/E15. Diese Bilder gibt es noch nicht.

**Werkzeug** `[ENTSCHEIDUNG]` (Regel 3/4: Ort, Format und Werkzeug legt der Projektinhaber fest). Möglichkeiten:
- (a) eine kleine lokale HTML-Seite im Stil der Webseite: Bild laden, klicken, JSON speichern; etwa 150 Zeilen JS.
- (b) ein vorhandenes Werkzeug wie CVAT, Label Studio oder VIA (VGG Image Annotator, eine einzelne HTML-Datei, offline).
- Vorschlag fürs Format: eine JSON-Zeile je Bild mit Laufname, `ct`, Bildgröße 320×240 und den Linien in Pixeln. Bilder auf 320×240 verkleinert, gleiche Ausrichtung wie die Auswertung.
- Achtung: Die Projektregel „Bilder nie einzeln ansehen“ gilt für Claude-Sitzungen, nicht für den Menschen, der einzeichnet. Die Bilder müssen dazu entschlüsselt lokal liegen und dürfen nicht unverschlüsselt ins Repo.

**Nutzen ohne jedes ML:**
1. **`analysis.py` bewerten:** den aktuellen Analyzer erneut über die auf 320×240 verkleinerten Vollbilder laufen lassen, nicht die gespeicherten `det` übernehmen. Gegen die Einzeichnung zählen: Trefferquote und Fehlalarme je Bild, mittlerer Zeilenfehler des Wandfußes in px, Peilfehler der Kanten in Grad. Vorbehalt: Ein PIL-Resize des JPEG ist nicht derselbe Weg wie der ISP-Strom. Ob Ausschnitt, Bildwinkel und Schärfe gleich sind, ist ungeprüft. Ein kleiner Vorversuch muss zeigen, ob `det` reproduzierbar ist.
2. **Schwellen eichen:** Gitter über `CAM_GRAD_MIN` (z. B. 8–30), `CAM_VEDGE_SHARE` (0,15–0,5), `CAM_LINE_TOL_PX` (1,5–5), `CAM_LINE_MIN_SPAN`, `LINE_BAND`. Wähle den Punkt mit der besten Trefferquote bei festgelegter Fehlalarmgrenze. Reine numpy-Rechnung, Ergebnis sind Zahlen in `config.py`.
3. **Messvertrag:** A1 auf Bildern mit bekanntem Abstand liefert M8 und M9. A3 liefert die Sichtbarkeit der Nähte (M11). A5 liefert die Grundlage für M10. A4 schätzt grob den Anteil „Wandfuß sichtbar“ je Fahrlage.
4. **Billige Zusatzwahrheit:** Sobald Höhe, Neigung und Horizont geeicht sind, sagt die Geometrie aus 01 §1.3 zusammen mit dem Ultraschall vorne für jedes Bild mit Querwand die erwartete Wandfuß-Zeile voraus. Daraus entstehen Etiketten ohne Zeichnen. Vorher muss geprüft werden, wie `ct` und der Ultraschall-Zeitpunkt zusammenpassen (1 fps, Latenz unbekannt).

## 2. Kleines ML-Modell

Am besten passt es ins Projekt als **Erweiterung von V9** (03): offline trainieren, die Gewichte als Datei ausliefern, kein Lernen zur Laufzeit.

**Geeignete Aufgaben:**

| Aufgabe | Modell | Daten | Einschätzung |
|---|---|---|---|
| Wandfuß-Zeile je Spalte (Regression oder Klassifikation „Boden/Wand“) | 1D-Kopf auf Gradientenprofilen je Spalte (logistisch, ca. 1k Parameter) oder kleines CNN (20–120k) | 300–1000 Bilder | sinnvollster Kandidat |
| senkrechte Kanten/Ecken | CNN mit Ausgabe je Spalte | 500+ Bilder, wenige Positive | erst nach Bewertung der Schwellen |
| Bodenfarbe | Farbmerkmale + logistisch, kein CNN | Positivbeispiele fehlen | klassisch genügt (V6) |
| „Gefüge gültig“ für den Prüfer | logistisch auf `energy`, `peak`, `n` | 15-fps-Paare | keine Daten, `ENERGY_MIN`/`PEAK_MIN` genügen vorerst |
| Nähte | Linie im Bodenstreifen | E16 fehlt | erst sehen, ob Nähte sichtbar sind |

**Rechenzeit auf dem Pi 5**, gemessen am 06.12. Reines numpy (im2col + Matrixprodukt), 1 Thread, `nice 19`, Eingang 3×120×160, nur der Encoder, Zufallsgewichte. Der Roboterdienst lief dabei:

| Netz | Parameter | Zeit je Bild | Anteil eines Kerns bei 15 fps |
|---|---|---|---|
| winzig (16-32-32-32) | 24k | 13 ms | ca. 20 % |
| klein (6 Schichten, bis 64 Kanäle) | 116k | 38 ms | ca. 58 % |
| mittel (bis 128 Kanäle) | 407k | 127 ms | passt nicht (Budget 66 ms) |

- Ein U-Net-Decoder verdoppelt das ungefähr.
- Im selben Kindprozess laufen schon Analyse, Eigenbewegung (ca. 3 ms) und JPEG-Kodierung. Realistisch ist also nur das winzige Netz mit 15 fps oder das kleine mit 2–5 fps.
- Ein MobileNet mit 1M Parametern scheidet ohne Laufzeitbibliothek aus. onnxruntime, tflite und ncnn sind nicht installiert. Eine davon hinzuzufügen ist eine neue Abhängigkeit, also `[ENTSCHEIDUNG]` wie D3 (OpenCV). Ein numpy-Forward-Pass für winzige Netze kommt ohne neue Bibliothek aus.

**Trainingsdaten und Überanpassung:**
- Die 728 Bilder kommen aus **einem Raum, einem Licht, einem Feld, zwei Tagen** und sind obendrein stark korreliert (1 fps, gleiche Wege).
- Ein CNN lernt daraus eher „dieses Labor“ als „Wandfuß“.
- Gegenmittel: Helligkeit, Kontrast und Weißabgleich variieren, Rauschen, Unschärfe, kleine Verschiebungen und Neigungen um wenige Grad. Ein Spiegeln links/rechts ist nur bedingt zulässig, weil die Kamera seitlich versetzt sitzt (01 §1.3).
- Vor allem: Trennung von Trainings- und Testdaten **nach Lauf/Tag**, nicht nach Bild.
- Für ein CNN, das auf einem fremden Feld hält, wären **mehrere tausend** Bilder aus mehreren Umgebungen nötig. Für den 1D-Kopf reichen wenige hundert.

**Regelwerk:**
- Ein selbst trainiertes CNN ist **keine generative KI** im Sinn von 1.4.6. Von Claude geschriebener Trainingscode fällt unter die ohnehin nötige Offenlegung (A4 in `nicht_erlaubt_aktuell.md`).
- Die eigentlichen Risiken liegen woanders:
  - 1.5.3 und C6: Das Team muss erklären können, wie das Modell funktioniert. Bei einer Schwelle ist das trivial, bei 100k Gewichten deutlich schwerer.
  - 4.1.3: Es dürfen keine labyrinthspezifischen Daten in den Gewichten stecken. Training auf Übungsfeldern ist unkritisch, Bilder vom Wettkampffeld wären es nicht.

**Determinismus und Nachrechnen:** Nachrechnen 1:1 braucht die Modellausgabe **als aufgezeichneten Eingang** (wie `vision.poll`). Bitgleiche Inferenz ist nicht nötig. Für Offline-Regressionstests feste Threads (`OPENBLAS_NUM_THREADS=1`) und eine feste Gewichtsdatei mit Prüfsumme im Lauf-Kopf.

**Fehlerbilder eines Modells:** Es kann sicher falsch liegen, statt „weiß nicht“ zu sagen. Es reagiert auf Licht und Belag eines anderen Feldes, verwechselt Schatten, Sockel und Nähte mit dem Wandfuß und versagt still, wenn sich die Kamerahalterung um 1–2° verstellt (1° = 5,5 px). Es braucht daher denselben Gesundheits- und „weiß nicht“-Pfad wie V2.

**Wo klassisch vermutlich genügt:** Boden schwarz/weiß (starker Kontrast), Bild-Selbstprüfung, Eigenbewegung (Phasenkorrelation und Lucas-Kanade sind schon das passende Werkzeug), Bodenfarben über Farbverhältnisse. Das eigentliche Problem beim Wandfuß ist **weiß auf weiß**. Fehlt das Signal im Bild, kann auch ein Netz es nicht herzaubern. Neigung (H1) oder Licht (H3) helfen da eher.

## 3. Bewertung und Stufenplan

| Idee | Nutzen | Aufwand | Risiko | Empfehlung |
|---|---|---|---|---|
| Einzeichnen A1/A2/A4 (150–200 Bilder) | hoch: erste echte Wahrheit für `analysis.py` | 1–2 h + Werkzeug | gering | **ja** |
| Schwellen mit der Einzeichnung eichen | hoch | gering (numpy) | gering | **ja** |
| Etiketten aus Geometrie + Ultraschall | mittel–hoch | mittel, braucht E0 | Zeitabgleich | ja, nach E0 |
| 1D-Kopf je Spalte (V9-Stil) | mittel | mittel | gering, erklärbar | wenn klassisch < Ziel |
| winziges CNN (≈25k), numpy | unsicher | hoch | Überanpassung, Erklärbarkeit | später, optional |
| Netz ≥ 400k / U-Net / MobileNet | gering | hoch, neue Bibliothek | CPU, Regel 1.5.3 | **nein** |
| Modell für Bodenfarbe / Gefüge-Klassifikator | gering | – | keine Daten | nein (klassisch) |

**Stufe 0 – Sammeln und Einzeichnen:**
- Werkzeug und Format festlegen `[ENTSCHEIDUNG]`.
- 150–200 der vorhandenen Bilder einzeichnen.
- Neu aufnehmen nach 05: E0 (Montage, M8), E15 (Querwand in bekannten Abständen), E16 (Nähte, Wandenden) und 15-fps-Aufnahmen im Modus 5.2. Wenn möglich auch Bodenfarben (E14, Farbsensor vorher kalibrieren).

**Stufe 1 – Klassische Auswertung eichen:**
- Reproduzierbarkeit von `det` aus den Vollbildern prüfen.
- `analysis.py` gegen die Einzeichnung bewerten und die Schwellen per Gitter eichen.
- M8/M9/M11 ausrechnen. Ergebnis sind Zahlen in `config.py` und ein Bericht in `ergebnisse/`.

**Stufe 2 – optional, kleines Modell:**
- Nur wenn Stufe 1 die Abnahme aus 03 klar verfehlt (z. B. V3: ≤ 1 cm Median bei ≥ 70 % der Bilder) und genug Daten aus mindestens zwei Umgebungen da sind.
- Zuerst der 1D-Kopf, erst danach ein CNN mit ≈25k Parametern, das in numpy läuft.
- Ausgabe als aufgezeichneter Eingang, mit „weiß nicht“-Pfad.
- Freigabe durch den Projektinhaber (Regel 4, neue Technik).

**Nicht geprüft:**
- Keine Bildinhalte. Ob Wandfuß, Ecken oder Nähte für einen Menschen überhaupt sichtbar sind, weiß ich nicht.
- Die Rechenzeiten gelten für Zufallsgewichte und ohne die Last aus der restlichen Bildauswertung.
- Ob die Vollbilder verkleinert die gespeicherten `det` reproduzieren, ist offen.
- Ob Bodenfarben in den Aufnahmen vorkommen, ist offen.
- Der Grund für den Widerspruch „0 von 400“ zu 88 von 728 Kanten ist offen.

## Eichung an den ersten 100 Einzeichnungen (2026-12-06)

Ein Lauf (`2026-12-01_15-10-03`), 100 Bilder: 66 mit Wandfuß, 34 als „kein Wandfuß“ und „unscharf“ markiert; 121 Kanten (119 schräg), 41 Nähte. Ausgewertet auf dem 320×240-Bild, Treffer bei höchstens 8 px (und 8 Grad) Abstand.

| Stand | Wandfuß gefunden | Linie in „leeren“ Bildern | Kanten gefunden |
|---|---|---|---|
| vorher (`CAM_GRAD_MIN` 18, nur senkrecht) | 29 von 66 | 2 von 34 | 7 von 121 (6 %) |
| jetzt (Sprung 4 bzw. 5, schräg, Unschärfegrenze 2,5) | 57 von 66 | 9 von 34 | 102 von 121 (84 %), 35 % der gemeldeten ohne Gegenstück |

- Der Abstand zur eingezeichneten Wandfußlinie liegt unabhängig von den Schwellen bei etwa 1,4 px (Median).
- Die „falschen“ Linien liegen fast alle in unscharfen Bildern (Bewegungsunschärfe, Drehung). Eine Qualität der Linie (Kontrast, Stetigkeit) trennt sie nicht, die Schärfe des Bildes schon: Varianz des Laplace-Bildes, AUC 0,90. Deshalb `CAM_BLUR_LAPVAR`: darunter keine Linien und Kanten.
- Kanten stehen im Bild schräg (Perspektive); die Suche in `vertical_edges` probiert Schrägen bis ±0,3 px je Zeile (`CAM_EDGE_SLANT`).
- Grenzen: nur ein Lauf, eine Beleuchtung; „ohne Gegenstück“ heißt nur „nicht eingezeichnet“. Schärfegrenze 3,7 statt 2,5 gäbe 52 von 66 und 6 von 34.
- Neue Werte: `CAM_LINE_GRAD_MIN`, `CAM_EDGE_GRAD_MIN`, `CAM_EDGE_SHARE`, `CAM_EDGE_SLANT`, `CAM_BLUR_LAPVAR` in `config/kamera.py`. `CAM_GRAD_MIN` gilt nicht mehr für die Analyse.
