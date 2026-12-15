# E-kante Kamera als zweiter Sinn für Hindernisse vorne (2026-12-15)

**Session:** A (Auswertung vorhandener Aufzeichnungen, kein Roboterlauf) · **Git-Stand:** `3a6dcc1` · **Branch:** `main` · **Dauer:** Auswertung · **Status:** halb (Hinweis vorhanden, zu wenig Daten für Schwellen)

## Aufbau
* Roboter/Montage: Kamera vorne, 4,5 cm hoch, kopfüber, Vollbild 2592x1944, 1 Bild/s (Bild-Zeitpunkt `ct` aus den „cam“-Zeilen).
* Feld/Boden/Wände: weiße Wände; im Lauf 2026-12-15_14-50-59 dünne, grünlich durchsichtig wirkende Wandenden.
* Licht: Lauf 12-15 hat einen Blau-Grün-Stich im ganzen Bild (Grünanteil Mitte minus Gesamt in normaler Fahrt schon 1,2–2,9 %), Lauf 12-01 nicht.
* Einstellungen: keine Änderung an `config/`, Bilder auf 324x243 verkleinert (PIL `draft`, Bilinear), Rechnung nur numpy.

## Durchführung
* Läufe: `logs/2026-12-15_14-50-59` (142 Bilder, letztes bei 145,1 s: danach hing der Kamera-Prozess, Ereignisse 156–179 s haben keine Bilder) und `logs/2026-12-01_15-10-03` (151 Bilder, nur Kontrolle). Nicht in `media/` hochgeladen.
* Ereignisse mit Bild: 81,4 s (rutscht, Ultraschall vorne 24 cm) und 141,1 / 142,4 / 144,9 s (rutscht, blockiert, Ultraschall vorne durchgehend 58–63 cm = sieht die Kante nicht). Das sind **2 verschiedene Hindernisse**, nicht 5.
* Positive Bilder (5): 81,4 s; 141,0; 142,0; 143,1; 144,1 s. Bild 145,1 s (Ketten blockiert) ist ganz glatt (nur noch Unschärfe, keine Struktur) und wird von keiner Größe getroffen, daher nicht mitgezählt.
* Kontrollen: Aktion „fährt vorwärts“, keine Ereignisse (rutscht/schleift) in ±3 s: 58 Bilder (neu) + 60 (alt) = 118; davon 85 mit Ultraschall vorne >= 20 cm.
* Kontrollblick (3 Bilder angesehen): 81,4 s und 144,1 s zeigen eine senkrechte Kante / einen blassgrünen Pfosten, der die Bildmitte füllt, unscharf und mit starkem Kontrast der Linien (Kante selbst nicht weit entfernt); 92,5 s (alt) ist eine Wand mit Etikett dicht vor der Linse (normaler Halt, Ultraschall sieht sie).

## Zahlen
Bild 12-15 (ratio = Mitte x 35–65 %, y 25–75 % gegen Gesamtbild; US = Ultraschall vorne in cm):

| t (s) | Rolle | US | sharp_ratio | smooth_share | green_shift | vedge_ratio | bright_ratio |
|---|---|---|---|---|---|---|---|
| 81,4 | Ereignis | 24 | 4,08 | 0,56 | +2,1 % | **3,68** | 0,93 |
| 141,0 | Ereignis | 59 | 2,05 | 0,73 | +2,0 % | **1,18** | 1,14 |
| 142,0 | Ereignis | 58 | 3,25 | 0,62 | +1,5 % | **1,29** | 1,16 |
| 143,1 | Ereignis | 59 | 2,76 | 0,74 | +2,0 % | **1,49** | 1,15 |
| 144,1 | Ereignis | 63 | 0,28 | 0,31 | +2,8 % | **1,42** | 0,85 |
| 145,1 | blockiert, nur Unschärfe | 59 | 0,85 | 1,00 | +2,6 % | 1,02 | 0,99 |
| 138,9 / 139,9 | vor dem Ereignis (Drehen links, Pfosten schon im Bild) | 57/58 | 0,45/2,97 | 0,66/0,51 | | 1,39/1,36 | 0,93/1,25 |

Verteilung der Größen (Treffer = 5 Ereignisbilder; Kontrollen = 77 Bilder mit US >= 25 cm):

| Größe | Treffer (min..max, Median) | Kontrollen (Median, p5..p95, max) | Urteil |
|---|---|---|---|
| vedge_ratio (senkrechte Kantenstärke Mitte/Gesamt) | 1,18..3,68, 1,42 | 0,32, 0,15..0,79, 1,39 | **trennt am besten** |
| sharp_ratio (Laplace-Varianz Mitte/Gesamt) | 0,28..4,08, 2,76 | 0,21, 0,04..1,16, 4,24 | trennt grob, 144,1 s verfehlt (0,28), Fehlalarm bis 4,24 |
| smooth_share (Anteil glatter Blöcke Mitte) | 0,31..0,74, 0,62 | 0,90, 0,73..0,97, min 0,53 | schwach, überlappt |
| bright_ratio | 0,85..1,16 | 0,92..1,21 | trennt nicht |
| green_shift | 1,5..2,8 % | 0,0..3 % (Lauf-abhängig) | trennt nicht (Farbstich ist Beleuchtung/Optik des Laufs, kein Hindernismerkmal) |

Schwellwert-Scan `vedge_ratio >= S` und US vorne >= G und Aktion „fährt vorwärts“ (Treffer von 5 / Fehlalarme von Kontrollen mit US >= G):

| G (cm) | S = 1,15 | S = 1,2 | S = 1,3 | S = 1,4 |
|---|---|---|---|---|
| 15 | 5/5, FA 2/96 | 4/5, 2/96 | 3/5, 2/96 | 3/5, 1/96 |
| 20 | **5/5, FA 1/85** | 4/5, 1/85 | 3/5, 1/85 | 3/5, 0/85 |
| 25 | 4/5, FA 1/77 | 3/5, 1/77 | 2/5, 1/77 | 2/5, 0/77 |

Der eine Fehlalarm ist 90,5 s im alten Lauf: Anfahrt an eine Wand mit Etikett bei 30 cm Ultraschall, also ein echtes Hindernis, das der Ultraschall kurz darauf selbst meldet (kein echter Fehlalarm, nur zu früh). Ohne die Beschränkung auf „fährt vorwärts“ gibt es viele weitere Auslösungen beim Drehen (12 Bilder in beiden Läufen, Wandecken im Bild mit vedge_ratio 1,2–2,3), deshalb nur beim Vorwärtsfahren auswerten.

| Größe | Wert | Kriterium aus 05 | erfüllt |
|---|---|---|---|
| Treffer (Kante, US sieht nichts) | 5/5 Bilder, 2/2 Hindernisse | – (Plan nennt noch keins) | ja, aber n=2 |
| Fehlalarme Vorwärtsfahrt, US >= 20 cm | 1 von 85 (zu früh, nicht falsch) | – | ja |
| Rechenzeit | Bild dekodieren + Größen ca. 0,02 s (gemessen, Pi 5, JPEG-Verkleinerung über `draft`, 5 Wiederholungen) | Bildtakt 1 s | ja |

## Entscheidung
**Ergebnis: noch zu wenig Daten, aber ein brauchbarer Hinweis.** Die beste Größe ist `vedge_ratio` (mittlere senkrechte Kantenstärke in der Bildmitte geteilt durch die des ganzen Bilds), Schwelle 1,15, nur bei Aktion „fährt vorwärts“ und Ultraschall vorne >= 20 cm. Sie trennt in der Stichprobe (5 Treffer von 2 Hindernissen, 85 Kontrollen) sauber. Die Stichprobe ist aber sehr klein (zwei Hindernisse, ein Lauf mit Befund), die Schwelle liegt knapp (kleinster Treffer 1,18, größte Kontrolle 1,39 bei einer echten Wand), und die Größe misst nur „senkrechte Linie mit viel Kontrast in der Mitte“, nicht Abstand: eine Kante in 30 cm Entfernung würde ebenso auslösen. Der Farbstich taugt nicht (Lauf-abhängig). Bild mit reiner Unschärfe (145,1 s, Linse ganz zu) wird nicht erkannt; das ist die Stelle, an der Ketten/Encoder-Prüfung (`rutscht`, `blockiert`) ohnehin greifen.

Empfehlung zum Einbau: **Stufe 1 nur Trace/Warnung** (Wert `vedge_ratio` und Auslösung als `trace` je Bild bei „fährt vorwärts“ aufzeichnen, Fahrverhalten unverändert), noch nicht den Fahrcode (Anhalten/Ausweichen) ändern. Erst nach mehr Daten Stufe 2 (z. B. Rückzug früher, wenn zweimal hintereinander ausgelöst und `rutscht` folgt).

## Offene Fragen / Hinweise an Session A und den Projektinhaber
* Mehr Daten nötig: Läufe mit absichtlichen Hindernissen, die der Ultraschall nicht sieht (dünnes Wandende, durchsichtiges Material, Kante im Kegel-Zwischenraum), je Typ >= 10 Bilder, auch bei anderem Licht (Blaustich wie 12-15 und neutral wie 12-01) und mit Bildern kurz VOR dem Anstoß (bei 1 Bild/s gibt es höchstens 1–2 je Annäherung; schnellerer Bildtakt beim Vorwärtsfahren wäre hilfreich).
* Kontrollen mit Wand + Etikett/Beschriftung dicht vor der Linse messen (Fehlalarm-Quelle, sonst nur 1 Fall).
* Warum der Kamera-Prozess nach 145 s hing, ist offen (keine Bilder danach, daher keine Auswertung der Ereignisse 156–179 s).
* Prototyp: `plaene/kamera_fahrverhalten/prototypen/kante_voraus.py` (`features`, `kante_voraus`), Tests `test_kante_voraus.py` (6 Tests, ca. 0,1 s); die README der Prototypen kennt die Dateien noch nicht (Hauptsitzung nachführen, 22 Tests dort bleiben unverändert).
