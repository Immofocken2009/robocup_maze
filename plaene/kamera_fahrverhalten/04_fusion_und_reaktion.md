# 4. Fusion, Reaktion, Einbau in den Fahrcode, Simulation, Stufenplan

Stand 2026-12-02. Dies ist der Teil, den **die Session ohne Kamera** (Session A) schon bauen und in der Simulation prüfen kann, weil er nicht vom Aussehen echter Bilder abhängt, sondern vom
**Messvertrag** (4.8): einer Liste von Zahlen, die die Session mit Kamera (B) liefert. Entscheidungen für den Projektinhaber sind als `[ENTSCHEIDUNG]` markiert.

## 4.1 Grundsätze

1. **Die Kamera allein löst nie etwas Folgenreiches aus.** Ohne verlässliche Kamera (V2 „nicht ok“, keine Struktur, Kamera aus) fährt der Roboter **genau wie heute** (Ausfallsicherheits-Grundsatz in `docs/projekt/qualitaet.md`: Teil liefert `None`, kein Alarm).
2. **Erst melden, dann handeln.** Stufenweise Einführung (4.7): S1 nur aufzeichnen und melden, S2 dasselbe Rückzugsverfahren früher auslösen, S3 neue Rückzugsarten. Jede Stufe hat ein Schalter in `config.py` (`CAM_ASSIST` 0–3), Standard **0** bis die Abnahme erfüllt ist.
3. **Ein Fehlalarm kostet etwas** (ein unnötiger Rückzug ca. 3–4 s Sim-Zeit, bei Dauerfehlalarm ein Verlust der Erkundung), ein verpasstes Festfahren auch (Position weg, ggf. Zeit bis zum Zeitende). Ziel: **höchstens 1 Fehlalarm je 10 Läufe** und **mindestens 90 % der echten Festfahr-Ereignisse** gemeldet (Messung in E18).
4. **Nachrechnen bleibt 1:1** (Regel 6 „Nachrechnen bleibt 1:1“): alles, was die Fahrentscheidung beeinflusst, ist ein **aufgezeichneter Hardware-Eingang** (`vision.poll`), der Prüfer ist reine Logik. Ältere Aufzeichnungen ohne `vision.poll` rechnen sich mit Kamera aus (`None`).
5. **Entscheidungen bleiben beim Projektinhaber**: Schwellen und Reaktionen sind Vorschläge mit Zahlen; die Freigabe je Stufe gibt er.

## 4.2 Datenfluss

```
Kamera-Kindprozess (vision/camera.py)         Roboterprogramm (main.py / RealRobot)
  Bild 320×240 ──► Analyzer (heute)               CameraFeed (Aufpasser-Thread)
                 └► EgoAnalyzer (neu, V1/V2/V6)      detections / ego-Probe  ◄── Status-Nachricht (15 Hz, klein)
                         │                           │
                         └── {ct, dx, dy, zoom, peak, energy, n, health, boden} ──►  Vision.poll()  (neuer Wert oder None)
                                                                      │
                                                    Recorder.instrument(vision, "vision", ["poll"], sparse=("poll",))
                                                                      │
                                              RealRobot._check()  ─►  MotionJudge.update(Sample)  ─► Verdict
                                                                      │
                                               Fahrschleife: wartet auf Verdict → Reaktionsleiter (4.4)
```

* **Auswertung im Kindprozess** (läuft schon getrennt, belastet das GIL der Fahrschleife nicht). Er schickt je Bildpaar eine kleine Probe (ca. 100 Byte); `CameraFeed` hält die neueste und `Vision.poll()` gibt jede **neue** genau einmal zurück (`sparse`: nichts aufzeichnen, wenn nichts Neues da ist). Die Probe trägt die Aufnahmezeit `ct`; die Zuordnung zu Encoder/Gyro (Uhr der Aufzeichnung) benutzt `ct`, nicht den Empfangszeitpunkt.
* **Der Prüfer rechnet im Fahrcode-Takt**, mit den **Raten** (Wert je Sekunde, aus den letzten ~0,3 s gemittelt). Encoder und Gyro-Raten stehen im `RealRobot` ohnehin bereit.
* **Replay:** `tools/replay_run.py` liefert `vision.poll` aus dem Eintrag (wie `gyro.poll`); Aufzeichnungen ohne Eintrag liefern `None` (Prüfer schweigt, alles wie vorher). Neue Spuren (`trace`): `bewegung_urteil` (Zustand, Beleg), `kamera_gesundheit`, `kamera_abstand` (V3).
* **Struktur der Dateien** D5 (entschieden 2026-12-03, Projektinhaber): `vision/egomotion.py` (aus dem Prototyp), `vision/health.py` (V2), `hardware/motion_judge.py` (Prüfer, ohne Hardware wie `steering.py`/`drive_math.py`), **`hardware/vision_link.py`** (Abfrage-Adapter `VisionLink` und Aufbereitung `JudgeFeed`; eigene Datei, nicht in `camera.py`), `tests/test_vision_ego.py`, `tests/test_motion_judge.py`, `tests/test_vision_link.py`, dazu `SimCamera` in `simulation/sim_hardware.py`.

## 4.3 Der Konsistenzprüfer (Prototyp `consistency.py`)

Jeder Sensor liefert nur **„bewegt sich / steht / weiß nicht“**. Der Prüfer vergleicht mit dem Befehl und den Encodern und meldet einen Zustand erst, wenn der Widerspruch `confirm_s` (0,4 s) anhält; er endet nach `clear_s` (0,3 s) ohne Widerspruch.

| Zustand | Bedingung | typische Ursache |
|---|---|---|
| `ok` | Befehl, Encoder und verlässliche Sensoren passen zusammen | – |
| `festgefahren` | Fahrbefehl, Encoder ≥ 4 cm/s, Kamera sieht **keine Ausdehnung** (< 0,05/s) und der Ultraschall vorne **steht oder hat nichts** | F1, F4 (rückwärts) |
| `dreht_nicht` | Drehbefehl, Encoder zählen ≥ 15°/s, Gyro **und** Kamera sehen keine Drehung | F2 |
| `dreht_komisch` | Fahrt oder Stand, aber Gyro (sonst Kamera) sieht über 12°/s Drehung | F3, F2 |
| `schwenkt` | Drehbefehl, Gyro bestätigt die Drehung, aber die Kamera sieht zusätzlich große vertikale Verschiebung (Nick) | F2 (Ecke als Drehpunkt) |
| `geschoben` | Befehl Stand, Encoder stehen, Gyro **und** Kamera sehen Bewegung | F6 |
| `unbekannt` | zu wenig verlässliche Belege (Kamera blind, kein Gyro) | F7 |

Wesentliche Entwurfsentscheidungen (im Prototyp enthalten und getestet, 22 Tests):
* **Das Gyro ist kein Beleg für Translation** (Geradeausfahrt: Gyro ≈ 0 auch bei Fahrt). Translationsbelege sind nur Kamera-Ausdehnung und Ultraschall vorne; Ultraschall allein erkennt der Fahrcode schon (`_front_slips`), der Mehrwert der Kamera ist: **unabhängig bestätigen** und **ohne Wand vorne** erkennen.
* **Widerspruch Kamera steht/Ultraschall bewegt sich** → kein Alarm, nur Hinweis im Beleg (die Kamera sieht dann vielleicht gerade eine strukturlose Fläche).
* **Bewegung** wird als Geschwindigkeit in cm/s aus Ausdehnung × Wandabstand (Ultraschall vorne, sonst 40 cm) beurteilt, „steht“ dagegen **absolut** (Ausdehnung < 0,05/s), weil die Wandabhängigkeit sonst Stillstand mit Fernsicht verwechselt.
* **Hysterese** gegen Einzelfehler: 0,4 s bestätigen (ein kurzer Ausreißer löst nichts aus; Test `test_short_blip_is_ignored`).

## 4.4 Reaktionsleiter (was nach einer Meldung passiert)

Grundregel: **Bremsen ist verboten** (`motors.float()`, Projektregel), jede Reaktion beginnt mit **stromlos**; kein Weiterdrücken gegen das Hindernis.

| Zustand | Situation | Reaktion (Vorschlag, Stufe S2/S3) | Danach |
|---|---|---|---|
| `festgefahren` | Fahrt vorwärts | R1: sofort stromlos; 5 cm zurück (nur wenn die Kamera die Rückwärtsfahrt bestätigt, sonst Abbruch → R3), 8° wegdrehen (wie heute, `_retreat` Stufe 1) und neu anfahren | zählt wie bisher mit `sticking`/`CONTACT_MAX_TRIES` |
| `festgefahren` | Fahrt rückwärts (F4) | R2: stromlos; **1,5 cm vorwärts** (Gegenrichtung, Kamera bestätigt Ausdehnung > 0), 6° wegdrehen **zur freien Seite** (Seitenwerte), dann erneut rückwärts, höchstens 2 Versuche | sonst `BLOCKED` (Wand hinten) wie heute |
| `dreht_nicht` | Drehung | R3: stromlos, **kleiner Rückzug aus der Drehrichtung** (2–3 cm gerade zurück oder vor, je nach dem, welche Seite frei ist, aus `rear_free_cm`/`front_free_cm`), dann Drehung in **zwei Hälften** (2×45°, `_step_turn` wie bei kleinem Gang) | wie bisher `GYRO_TURN_RETRIES` |
| `schwenkt` | Drehung | R4: wie R3, zusätzlich Position als **unsicher** markieren: `robot.position_unsure = True` → der Explorer misst die Wände der Kachel neu (`resense`) und gleicht das Wandmuster ab | Wandmuster-Abgleich (`_check_tile`) |
| `dreht_komisch` | Fahrt | R5: wie heute der Kontakt-Rückzug, aber **ohne 10 cm Anlauf** (`STEER_CONTACT_DIST_CM`), sobald die Kamera die Drehung bestätigt | Rückzug in Stufen |
| `geschoben` | Stand | keine Fahrreaktion; **nur melden**, Position unsicher markieren | K3-Ablauf des Teams |
| `unbekannt` | beliebig | nichts | – |

Eskalation: nach 2 Versuchen derselben Art an einer Stelle → heutiges Verhalten (`BLOCKED` oder „Ketten blockiert“); die Kamera ändert diese Endstufe **nicht**. **Keine** neue Art der Wand-Eintragung durch die Kamera: der Explorer bekommt weiter nur `BLOCKED`/Positionsunsicherheit.
Zusätzlich (S3) **Weg-Messung statt Schätzung:** `_way_back` (Rückweg nach einem Rückzug) nimmt die Strecke aus Ausdehnung × Wandabstand, wenn sie zur Encoderstrecke passt (±30 %), sonst wie heute.

Pseudocode der Einbindung (nur Idee, Aufgabe von Session A):

```python
# RealRobot.forward / backward / _rotate_gyro, in der Schleife, nach self._check():
verdict = self.judge.update(self._judge_sample())          # reine Logik, aus Vision.poll und den Raten
if config.CAM_ASSIST >= 1 and verdict.state != "ok":
    self.trace("bewegung_urteil", zustand=verdict.state, beleg=verdict.evidence)
if config.CAM_ASSIST >= 2 and verdict.state == "festgefahren" and self._retreats < config.CONTACT_MAX_TRIES:
    return self._retreat_for("kamera_festgefahren")        # gleiche Leiter wie „Rutscht vorne“, nur früher
```

## 4.5 Wo die Kamera Position und Karte verbessern darf

* **Abstand vorne aus dem Wandfuß (V3)** als zweite Messung: weicht er vom Ultraschall um mehr als 3 cm ab (und beide sind verlässlich), gilt der Ultraschall nicht allein für den Haltepunkt (`stop_median` nimmt den Median aus beiden); bei „Sprung“ des Ultraschalls (`FRONT_JUMP_CM`) hat die Kamera das Wort (Lösung für die ferne Echo-Fehler im Lauf 15:13). Beobachter wie `EchoWatch`: `CamWatch` zählt Widersprüche, nach `CAM_MAP_MISSES` wird die Kamera für den Abstand ignoriert.
* **Naht-/Wandende-Zähler (V5/V4)** → `explorer.relocations`-ähnliche Korrektur (Position um ±1 Kachel), **erst nachdem** E16 belegt hat, dass sie zuverlässig sind (Abnahme: 0 Fehlkorrekturen in 20 Läufen); sonst nur Spur.
* **Bodenwarnung (V6)**: Tempo raus und mit dem Farbsensor bestätigen; **nie** allein Karte/Boden schreiben (Farbsensor maßgeblich). Konflikt Kamera „schwarz“/Farbsensor „normal“ ⇒ stehen bleiben, Farbsensor am Ende der Fahrt, Entscheidung wie bisher.
* **Hindernis/Bodenwelle (V7)** ⇒ später (Z7), Kartenfeld „Hindernis“ ist eine eigene Entscheidung.

## 4.6 Simulation: alles, was nicht echte Bilder braucht, lässt sich hier schon bauen

Die Fahrphysik (`simulation/sim_hardware.py`) kennt Position, Richtung, Kettengeschwindigkeiten, Wandkontakt und `CORNER_SOFT`. Daraus lassen sich **die Größen berechnen, die die Kamera liefern würde**, ohne Bilder zu erzeugen:

* **`SimCamera`** liefert je 1/15 s eine Probe `{ct, dx, dy, zoom, peak, energy, health}` aus den wahren Bewegungen des `SimBody`: `dx` = −5,48 px/° × Gierrate + Parallaxe (Tabelle 1.4, mit dem Wandabstand aus der Geometrie), `zoom` = v_vorwärts / Abstand zur Wand vorne, `dy` ≈ 0 plus Nick bei Rampen; Rauschen und Ausfälle aus dem **Messvertrag** (Rauschpegel im Stand, Anteil „kein Gefüge“, Latenz). Bei fehlender Wand vorne: keine Ausdehnung messbar (`energy` klein).
* **Fehlerinjektion** im `SimBody` (neue Schalter, Standard aus): `stuck(t0, t1)` (Ketten drehen, Roboter steht, Encoder zählen: wie F1), `snag_on_turn(n)` (bei der n-ten Drehung dreht der Roboter um die Ecke statt um die Mitte, Encoder zählen, Gyro/Kamera sehen die tatsächliche Bewegung: F2), `slip_back(p)` (Rückwärtsfahrt rutscht: F4), `blind(t0, t1)` (Kamera liefert `health != ok`: F7).
* **Prüfungen in der Simulation:** (a) ohne Fehlerinjektion **0 Meldungen** des Prüfers in den vier Standardlabyrinthen × 12 Seeds (Fehlalarmtest, gegen die echten Rauschpegel); (b) mit Fehlerinjektion: Meldung nach ≤ 0,6 s, Reaktion ohne Karten-Widersprüche; Läufe komplett wie ohne Fehler (einfach/sonderboeden/offener_raum/gross: 12/12 je Labyrinth), Zeitverlust je gelöstem Fall ≤ 5 s; (c) mit `CAM_ASSIST` 0 sind die Ergebnisse **bitgleich** zu heute (Regressionstest).
* **Was die Simulation nicht zeigt:** ob echte Bilder die Probe zuverlässig liefern. Das entscheidet die Kamera-Session (E1, E5). Die Simulationsergebnisse sind also **Obergrenze** („wenn die Kamera so gut ist wie im Messvertrag steht“).

## 4.7 Stufenplan und Abnahme

| Stufe | Inhalt | Wer | Abnahme |
|---|---|---|---|
| **S0** | Vorbereitung: Bildaufnahme für Bewegung (15 Bilder/s klein), Experimente E0–E5, Selbstprüfung V2, `analyse_lauf.py` an echten Läufen | B | E1: Struktur ≥ 1 in ≥ 80 % der Fahrzeit (sonst Rückfallplan); E5: Geschwindigkeitsabweichung ≤ 20 % (Median), Drehung Korrelation ≥ 0,9; Messvertrag ausgefüllt |
| **S1** | `Vision.poll` + Aufzeichnung + Replay, Prüfer läuft **nur mit** (Spur `bewegung_urteil`, Webseitenwarnung), `CAM_ASSIST = 1` | A (Fahrcode), B (Test am Roboter) | Replay 1:1 für alte und neue Aufzeichnungen, Suite grün, in 5 echten Läufen **höchstens 1 Fehlalarm je 10 Läufe-Äquivalent** und 100 % der provozierten Festfahr-Fälle (E7) gemeldet |
| **S2** | Meldung löst den **vorhandenen** Rückzug früher aus (`CAM_ASSIST = 2`) | A, B | Simulation (4.6) + 10 echte Läufe ohne Verschlechterung der Zeit (Median) und ohne zusätzliche LoP; Festfahr-Reaktion ≤ 1 s nach Beginn des Festfahrens |
| **S3** | neue Rückzugsarten R2 (rückwärts), R3/R4 (Drehung), Weg-Messung (`CAM_ASSIST = 3`) | A, B | provozierte Fälle E8/E9 gelöst in ≥ 90 % der Versuche ohne Eingriff; Kartenwidersprüche nicht höher als ohne |
| **S4** | Wandfuß-Abstand als zweite Messung, Haltepunkt (V3), `CamWatch` | A, B | E15: ≤ 1 cm Median; Sim/real: weniger Haltepunkt-Ausreißer (> 3 cm) als ohne |
| **S5** | Boden-Vorausschau schwarz/blau/rot (V6) als Zusatzwarnung | B, A | E14: Schwarz ≥ 98 %, 0 Fehlalarme in 200 Kacheln |
| **S6** | Naht-/Kanten-Zähler → Positionskorrektur (V5/V4); Hindernis/Bodenwelle (V7) | B, A | 0 Fehlkorrekturen in 20 Läufen; Z7-Anforderungen nach Regelwerk |

**Rückfallplan, wenn E1 negativ ausfällt** (zu wenig Struktur): V1/V3/V5 entfallen oder werden auf Einzelfälle begrenzt; bleiben: V2 (Selbstprüfung), V6 (Boden: hoher Kontrast), Alternativen A1 (Beschleunigungssensor) und Hardware H1/H3/H5 als Entscheidungsvorlage für den Projektinhaber. Der Plan bleibt in dieser Form nützlich, weil Prüfer, Reaktionsleiter und Simulation **sensorunabhängig** gebaut sind (Eingang: „bewegt sich / steht“ aus beliebigen Sensoren, z. B. Beschleunigung statt Kamera).

## 4.8 Messvertrag: was die Session mit Kamera liefern muss

Die Zahlen, auf die Prüfer und Simulation warten. Die Session B trägt sie in `ergebnisse/messvertrag.md` ein (Vorlage `ergebnisse/VORLAGE.md`).

| Nr | Größe | Einheit | Verwendung | Experiment |
|---|---|---|---|---|
| M1 | Anteil der Bildpaare mit `energy ≥ 1` und `peak ≥ 0,06`, getrennt nach Fahren/Drehen/Stehen/Gang/Ecke/offener Raum | % | `SimCamera` (Anteil „weiß nicht“), Abnahme S0 | E1, E5 |
| M2 | Rauschpegel im Stand: Standardabweichung von dx, dy, zoom bei laufenden Motoren (aus) / Ketten laufen frei (angehoben) | px/s, 1/s | Fehlalarmschwellen | E4 |
| M3 | Eichung: Verschiebung je Grad und Wandabstand (Steigung, Achsenabschnitt) | px/° | Drehparallaxe, `cam_yaw_px_per_deg`, `schwenkt` | E5 |
| M4 | Eichung: Ausdehnung gegen v/z (Faktor, Streuung) | – | Geschwindigkeit aus Kamera | E5, E6 |
| M5 | Latenz Aufnahme → `poll` und Bildabstand (Median, p95), Ausfallrate | ms, % | `SimCamera`, Bestätigungszeit | E2 |
| M6 | Beste Belichtungszeit/Verstärkung und Unschärfegrenze | ms, – | `CAM_EXPOSURE_*` (neu) | E3 |
| M7 | Kennlinien der Erkennung je Fehlerbild: Verzögerung bis zur Meldung, Trefferquote, Fehlalarme je Minute | s, %, 1/min | Schwellen `Params` | E7–E12 |
| M8 | Eichung Montage: Höhe, Neigung, Horizontzeile, seitlicher Versatz | cm, °, px | V3 | E0 |
| M9 | Wandfuß-Abstand: Fehler gegen Lineal (Median, p95) und Anteil verlässlicher Bilder | cm, % | V3 | E15 |
| M10 | Boden-Vorausschau: Entdeckungsabstand und Fehlalarmrate je Farbe | cm, % | V6 | E14 |
| M11 | Nähte: Sichtbarkeit je Belag, Zählgenauigkeit | %, – | V5 | E16 |
| M12 | Vergleich Beschleunigungssensor (Ruck, Schwingung) bei E7–E12 | – | A1, Entscheidung D4 | E-A |
| M13 | CPU-Last des Kindprozesses (%) und Speicher auf dem Pi 5 mit Auswertung und Aufzeichnung | %, MB | Machbarkeit | E2 |

## 4.9 Risiken

| Risiko | Wirkung | Gegenmaßnahme |
|---|---|---|
| Zu wenig Bildstruktur (weiß auf weiß) | V1/V3/V5 unbrauchbar | E1 zuerst; Rückfallplan; H1/H3; Sensorunabhängiger Prüfer |
| Fehlalarme im echten Feld | unnötige Rückzüge, Zeitverlust | Stufen S1→S3 mit Abnahme, Schalter, „weiß nicht“ statt Alarm, Hysterese |
| Kamera/Gestell lockert sich (Neigung) | V3-Abstand falsch | Eichkontrolle am Start (Referenzfahrt zur Wand), Abweichung → V3 aus |
| Zeitversatz Bild/Gyro/Encoder | falsche Vergleiche | `ct` nutzen, E2 misst Versatz, Prüfer vergleicht über 0,3 s Fenster |
| Mehr Last auf dem Pi (Kamera, Aufzeichnung 15 Hz) | Fahrschleife stockt | Kindprozess, E2 misst CPU; im Zweifel 10 statt 15 Bilder/s |
| Regeln: Zusatzbeleuchtung (H3) | Fehlidentifikation, LED nicht dediziert | nur nach Klärung; zunächst ohne |
| Neue Hardware verfälscht Eichungen | Messungen ungültig | nur nach Entscheidung; Eichungen neu |
