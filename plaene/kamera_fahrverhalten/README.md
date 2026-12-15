# Plan: Kamera nutzen, um das Fahrverhalten zu verbessern

**Stand:** 2026-12-02 · **Status:** Entwurf (Plan vollständig, Prototypen synthetisch getestet, **keine echten Bilder ausgewertet**) · **Ziele:** Z3 (kein Festfahren/LoP), Z4 (Position stimmt), Z5 (Ausfälle), Z7 (Bodenwellen/Brücken), siehe [../ziele.md](../ziele.md)

**Auftrag des Projektinhabers (wörtlich):** „einen Plan schreiben und ablegen [...] wie man die Kamera nutzen kann, um das Vorgehen zu verbessern, sowie Dinge erkennen und beheben, wie z. B. wenn man sich beim Abbiegen an einer Ecke verhakt
und komisch dreht oder stuck ist, etc., generell solche Dinge. Da du hier keinen Zugriff auf die Kamera oder deren Bilder hast, schreibe verschiedene Ideen, Umsetzungsmöglichkeiten und Anleitungen, die dann von einer anderen
Session mit Kamerazugriff ausprobiert werden sollen. Die Pläne und Anleitungen sollen umfangreich und ausgeklügelt sein, sodass das Haupt-Thinking von dieser Session gemacht wird.“

## Kern in zehn Sätzen

1. Die Kamera ist **kein Ersatz** für Gyro und Ultraschall; sie ist ein **unabhängiger Bewegungssinn** (Verschiebung, Ausdehnung, Stillstand) und ein **zweiter Blick** auf Abstand und Boden.
2. Ihr größter Nutzen: **Festfahren erkennen** (Ketten laufen, Roboter steht) schneller und **auch ohne Wand in Reichweite**, und **Rückwärtsfahren belegen** (hinten ist kein Sensor, die Kamera sieht das Schrumpfen vor sich).
3. Beim **Abbiegen** erkennt das Gyro „dreht nicht“ am besten; die Kamera ergänzt „**wandert dabei**“ (schwenkt um eine verhakte Ecke), weil sie nicht auf der Drehachse sitzt (Parallaxe, 01 §1.4).
4. Heute ist das Bewegungsmaß ein **Betrag** und trennt Fahren und Drehen nicht; richtig ist **Verschiebung und Ausdehnung getrennt** zu schätzen (Prototyp `egomotion.py`, 1,2 ms je Paar).
5. **Das größte Risiko ist Bildstruktur** (weiße Wände, weißer Boden). Experiment **E1** entscheidet, ob der Plan so läuft oder in den Rückfallplan geht.
6. Ein **Konsistenzprüfer** (`consistency.py`) vergleicht Befehl, Encoder, Gyro, Kamera und Ultraschall und meldet `festgefahren`, `dreht_nicht`, `dreht_komisch`, `schwenkt`, `geschoben` erst nach 0,4 s Widerspruch; bei „weiß nicht“ schweigt er.
7. **Reaktion** nutzt die vorhandene Rückzugsleiter, nur früher und mit **belegter** Rückwärtsfahrt; neue Arten (zweimal 45°, Gegenrichtung beim Rückwärts-Festfahren) kommen erst in Stufe S3.
8. **Einführung in Stufen** mit Schalter `CAM_ASSIST` 0–3 (Standard 0), jede Stufe mit Zahl-Abnahme; ohne verlässliche Kamera fährt der Roboter wie heute; **Nachrechnen bleibt 1:1** (neuer Hardware-Eingang `vision.poll`).
9. Alles, was nicht von echten Bildern abhängt (Prüfer, Reaktionen, `SimCamera`, Fehlerinjektion), kann **Session A ohne Kamera** schon bauen und in der Simulation prüfen; **Session B** liefert die Zahlen (Messvertrag M1–M13).
10. Daneben stehen **Alternativen ohne Kamera** (Beschleunigungssensor des MPU-6050, Bodenflusssensor) als Entscheidungsvorlage; der Prüfer ist sensorunabhängig gebaut.

## Dateien

| Datei | Inhalt |
|---|---|
| [01_ausgangslage_und_geometrie.md](01_ausgangslage_und_geometrie.md) | Bestand, Geometrie der Optik (was sieht eine Kamera in 4,5 cm Höhe?), Parallaxe beim Drehen, Strukturgrenze, Rechenzeit |
| [02_fehlerbilder.md](02_fehlerbilder.md) | F1–F11: Festfahren, Verhaken beim Abbiegen, Schleifen, Rückwärts, Positionsfehler, Boden, Bodenwellen …; heutige Erkennung, Lücke, Kamera-Beitrag, Alternativen, Priorität |
| [03_verfahren.md](03_verfahren.md) | V1–V9 (Eigenbewegung, Selbstprüfung, Wandfuß, Kanten, Nähte, Boden, Hindernisse, Ruckeln, Lernen), Hardwareoptionen H1–H6, Alternativen A1–A3, Abnahmekriterien |
| [04_fusion_und_reaktion.md](04_fusion_und_reaktion.md) | Datenfluss, Konsistenzprüfer, Reaktionsleiter, Einbau (Replay), Simulation, Stufenplan S0–S6, Messvertrag M1–M13, Risiken |
| [05_anleitung_kamerasession.md](05_anleitung_kamerasession.md) | **Anleitung für die Session mit Kamera:** Regeln, Vorbereitung, Aufnahmemodus, Werkzeug `tools/cam_experiment.py`, Experimente E0–E18 und E-A, Auswertung, Bericht, Haiku-Vorlage, Fallstricke |
| [06_annotation_und_modell.md](06_annotation_und_modell.md) | Kanten von Hand einzeichnen und kleines ML-Modell: Bestand an Bildern, Nutzen, Rechenzeit auf dem Pi, Regeln, Stufenplan (Analyse 2026-12-06, ohne echte Bilder gesehen zu haben) |
| [prototypen/](prototypen/README.md) | getesteter Code: `geometry.py`, `egomotion.py`, `consistency.py`, `analyse_lauf.py`, Tests |
| [ergebnisse/](ergebnisse/VORLAGE.md) | hier schreibt Session B ihre Berichte |

## Arbeitsteilung

| Session | Aufgaben |
|---|---|
| **A (ohne Kamera, Denken, Code, Simulation)** | Prüfer und Reaktionsleiter im Fahrcode (hinter dem Schalter), `Vision.poll` + Aufzeichnung + Replay, `SimCamera` und Fehlerinjektion in der Simulation, Tests, Doku (`docs/projekt/`), Auswertung der Berichte von B, Entscheidungsvorlagen für den Projektinhaber |
| **B (mit Kamera, am Roboter)** | Experimente E0–E18 und E-A (Anleitung 05), Eichung und Messvertrag, Prototypen an echten Daten verbessern, Werkzeug `tools/cam_experiment.py`, Berichte in `ergebnisse/` |
| **Projektinhaber** | Entscheidungen D1–D6, Freigabe der Stufen S1–S6, Hardwareänderungen |

## Arbeitspakete

| AP | Inhalt | Wer | Status | Hängt ab von |
|---|---|---|---|---|
| AP0 | Montage, Zeitbezug, Belichtung, Nullpegel (E0–E4) | B | offen | – |
| AP1 | **Struktur-Inventur E1** (Entscheidung Plan oder Rückfall) | B | offen | AP0 (E0/E3 hilfreich) |
| AP2 | Eichung Fahrt/Drehung (E5/E6) und Messvertrag M1–M5 | B | offen | AP1 positiv |
| AP3 | Prüfer/Reaktionen/`SimCamera`/Fehlerinjektion in der Simulation | A | **S1/S2 fertig (2026-12-03):** Prüfer `hardware/motion_judge.py`, `SimCamera` + Fehlerinjektion, Simulationsabnahme (0 Fehlalarme, Stufe 1 bitgleich zu Stufe 0, `stuck` erkannt, Stufe 2 löst den Rückzug aus); **offen:** Reaktionsarten R2–R5 (S3) | – (Zahlen aus AP2 später einsetzen) |
| AP4 | `Vision.poll`, Aufzeichnung, Replay, Schalter, Spur (S1) | A | **fertig (2026-12-03):** `CameraFeed.poll`, Probe im Kamera-Kindprozess, `hardware/vision_link.py` (`VisionLink`, `JudgeFeed`), Einbau in `RealRobot` (`vision=`), `CAM_ASSIST` (0), Aufzeichnung `vision.poll`, `ReplayVision`, Spuren `bewegung_urteil`/`kamera_festgefahren`; **offen:** Probe am echten Roboter prüfen (CPU, Latenz, E2) | D5 (Struktur bestätigt, Adapter in `hardware/vision_link.py`) |
| AP5 | Fehlerbilder provozieren (E7–E13, E-A) und Schwellen bestimmen | B | offen | AP2, `tools/cam_experiment.py` |
| AP6 | Stufe S1 am Roboter prüfen (E18, 5 Läufe) | B + A | offen | AP4, AP5 |
| AP7 | S2/S3 (Rückzug früher, neue Rückzugsarten) | A, B | offen | AP6 + Freigabe |
| AP8 | Wandfuß-Abstand (E15), Boden-Vorausschau (E14), Nähte (E16), Hindernisse (E17) | B, A | offen | AP2, Entscheidung H1 (Neigung) |

## Offene Entscheidungen für den Projektinhaber (`[ENTSCHEIDUNG]`)

| Nr | Frage | Empfehlung |
|---|---|---|
| D1 | **Kamera neigen/höher setzen** (H1/H2)? | erst nach E1/E5 entscheiden; H1 (10–15° nach unten) ist billig und bringt am meisten für Boden/Wandfuß/Nähte |
| D2 | Eigene Kalibrierdatei `data/camera.json` für Höhe/Neigung/Horizont? | ja, wie `ultrasonic.json`; Eichfahrt als `call.py`-Schalter `--camera` |
| D3 | OpenCV (`python3-opencv`) zulassen? | zunächst **nein** (numpy genügt, 1,2 ms); erst wenn echte Bilder Merkmalspunkte brauchen |
| D4 | **Beschleunigungssensor** des MPU-6050 zusätzlich auslesen? | ja zum Vergleich (E-A); kleiner Treiberzusatz, löst F1–F4/F9 ohne Bildstruktur |
| D5 | Dateistruktur für den Einbau | **entschieden 2026-12-03:** wie in 04 §4.2, der Abfrage-Adapter in eigener Datei `hardware/vision_link.py` |
| D6 | Zusatzbeleuchtung (H3) und Bodenflusssensor (H5) | beides nur nach Klärung (Regel Identification Light; Datenblatt/Betriebshöhe) und nach E1 |

## Stand der Umsetzung (2026-12-03, Commit 481dc20)

**Fertig (Session A, ohne Kamera, mit Tests):**
* `vision/egomotion.py` (Eigenbewegung, `probe()`), `vision/health.py` (V2, vier Zustände), `tests/test_vision_ego.py` (18 Tests)
* `hardware/motion_judge.py` (Prüfer, wirft nie, ohne Uhr), `tests/test_motion_judge.py` (31 Tests)
* `SimCamera` und Fehlerinjektion in `simulation/sim_hardware.py`, `tests/test_sim_camera.py` (17 Tests, ohne Injektion bitgleich)
* `tools/cam_experiment.py` + `tools/cam_scenarios/` + `tests/test_cam_experiment.py` (16 Tests, nie am Roboter gelaufen)
* Dateistruktur D5 vom Projektinhaber am 2026-12-03 bestätigt (Adapter in `hardware/vision_link.py`).

**Fertig am 2026-12-03 (Session A, zweiter Teil, Stufen S1/S2, Standard `CAM_ASSIST` = 0):** Einbindung in den Fahrcode (`CameraFeed.poll`, Probe im Kindprozess, `hardware/vision_link.py`, `RealRobot(vision=...)`, `config.CAM_ASSIST` und Nebenwerte, Spuren `bewegung_urteil`/`kamera_festgefahren`, Aufzeichnung `vision.poll`, `ReplayVision`), Stufe 2 (vorhandener Rückzug früher bei „festgefahren“ in der Vorwärtsfahrt), Simulationsabnahme nach 04 §4.6 (Ergebnis in `docs/projekt/sensoren.md`), `tests/test_vision_link.py` (18 Tests), Gesamtsuite (534 Tests) und `pyflakes` (jetzt installiert) grün. Beschreibung: `docs/projekt/sensoren.md` „Kamera als Bewegungssinn“.

**Noch zu tun (Session A):** Stufe 3 (Reaktionen R2–R5: Rückwärts-Gegenrichtung, 2×45°-Drehung bei `dreht_nicht`/`schwenkt`, `position_unsure` im Explorer, Weg-Messung) nach Freigabe durch den Projektinhaber; `analyse_lauf.py` am Ende von `cam_experiment`.

**Noch zu tun (Session B, Roboter nötig):** alle Experimente E0–E18 und E-A, Messvertrag M1–M13; die Platzhalterwerte in `SimCamera` (Latenz 0,05 s, Rauschen, 10 % „kein Gefüge“) sind Annahmen.

**Beim Projektinhaber:** D1–D4 und D6 offen; Freigabe von Stufe 3 und von `CAM_ASSIST` > 0 am echten Roboter (erst nach E1/E7).

**Nachtrag 2026-12-15 (Lauf 14:50, Festfahren an einer unsichtbaren Kante):** `kante_voraus.py` (Prototyp, Bericht `ergebnisse/2026-12-15_kante_voraus.md`): `vedge_ratio` trennt in der kleinen Stichprobe (2 Hindernisse, 1 Lauf), noch **nicht im Fahrcode**; Empfehlung Stufe 1 (nur Trace) und mehr Messungen (dünne Wandenden, schnellerer Bildtakt beim Fahren). Gebaut ist stattdessen der Seitenversatz ohne Kamera (`docs/projekt/fahrcode.md`).

## Rückfallplan

Fällt E1 negativ aus (zu wenig Struktur): V1/V3/V5 werden eingestellt oder auf Einzelfälle begrenzt. Bleiben: V2, V6, **Beschleunigungssensor als Bewegungssinn** (A1), Prüfer/Reaktionen/Simulation (sensorunabhängig) und die Hardware-Entscheidungsvorlage (H1/H3/H5). Der Plan ist damit auch im schlechtesten Fall nicht verloren.

## Nächste Schritte (Stand 2026-12-02)

1. Projektinhaber: D1, D4 durchsehen (blockieren den Anfang der Experimente).
2. **Session B:** Anleitung 05 lesen, E0–E4 und **E1**, Ergebnis melden (bestanden/nicht bestanden), erst dann weitermachen.
3. **Session A:** Stufe 3 (R2–R5) nach Freigabe; Zahlen aus dem Messvertrag in `SimCamera` und `Params` einsetzen, sobald Session B sie liefert.

**Analyse und Recherche 2026-12-07:** [07_analyse_und_recherche.md](07_analyse_und_recherche.md) (Kamera bleibt laut Projektinhaber unverändert).
