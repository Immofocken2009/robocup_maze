# 5. Anleitung für die Session mit Kamerazugriff (Session B)

Stand 2026-12-03 (Werkzeug `tools/cam_experiment.py` ist gebaut, §5.3 daher „vorhanden“, `--list` zeigt die Szenarien). **Wer das liest:** eine Claude-Session, die **am echten Roboter** arbeitet (Kamera, Sensoren, Motoren erreichbar). Das Denken ist gemacht: Fragen, Verfahren, Schwellen und
Abnahmekriterien stehen in 01–04. Deine Aufgabe ist **messen, eichen, beschriften, auswerten und berichten**, damit die Session ohne Kamera (A) Prüfer und Simulation mit echten Zahlen füttern kann.
Du entscheidest nichts, was dem Projektinhaber gehört (Struktur, Algorithmus, Bibliothek, Hardware: `CLAUDE.md` Regel 3/4); du schreibst Optionen mit Zahlen dazu.

## 5.0 Pflichtlektüre und Arbeitsregeln

1. **Lies zuerst:** `CLAUDE.md` (Regeln, Hardware, Befehle, Index), dann `docs/projekt/sensoren.md` (Kamera-Abschnitt), `docs/projekt/fahrcode.md` (Rückzug, Drehen, Zentrieren), `docs/projekt/qualitaet.md` (Ausfallsicherheit), und in diesem Ordner **01 → 04**.
2. **Branch:** den, den der Projektinhaber vorgibt, **nie `main`**. Vor jeder Codeänderung den Stand committen (Regel 1). Pushen nach abgeschlossenen Aufgaben, nie mit `--force`.
3. **Kein Verhalten des Fahrcodes ändern** in dieser Session (Regel „Nachrechnen bleibt 1:1“, Regel 6). Erlaubt: neue Werkzeuge (siehe 5.3), temporäre Einstellungen für Aufnahmen (5.2, danach zurücksetzen und im Bericht nennen), Prototypen in `plaene/…/prototypen/` verbessern, Berichte in `ergebnisse/`.
4. **Bilder nie einzeln ansehen** (Sessionlimit, ca. 500 Bilder je Lauf): `python3 -m tools.cam_review stats|sheet|frame` und `prototypen/analyse_lauf.py` liefern Zahlen. Kontaktbogen-Ansichten gehen an **Haiku-Agenten** (`model: "haiku"`, Regel 7), die nur Text zurückmelden (Vorlage 5.7). Bis zu 5 Agenten parallel, je Agent ein klar abgegrenzter Teil (Experiment oder Seed-Gruppe).
5. **Sicherheit.** Der Roboter fährt. Tisch/Feld frei, Roboter nie unbeaufsichtigt, Stopp mit K2 oder Strg+C (Motoren stromlos), Motorleistung bei Versuchen begrenzen (`Motors.set_power_limit`, Fahrversuche mit Tempofaktor ≤ 0,5 wo nichts anderes steht), Provokationsversuche (E7–E11) höchstens 3 s je Versuch. **Nie das CSI-Kabel im Betrieb ziehen.**
6. **Daten gehören ins Git (verschlüsselt):** der Pre-Commit-Hook lädt neue `logs/*.cam` und `logs/*.jsonl.gz` verschlüsselt nach `media/` (Limit 5 GB; ein Lauf im Debug-Modus 10–70 MB, bei 15 Bildern/s klein deutlich weniger). Die Kamerabilder zeigen Räume und Personen: nur im eigenen Labor aufnehmen.

## 5.1 Vorbereitung (einmal)

```bash
git status && git log --oneline | head -3          # sauberer Stand, richtiger Branch
sudo systemctl stop robocup-robot                   # der Roboterdienst gehört der Kamera; vor jedem Test stoppen
python3 plaene/kamera_fahrverhalten/prototypen/test_prototypen.py   # Prototypen laufen? (22 Tests)
python3 plaene/kamera_fahrverhalten/prototypen/geometry.py          # Rechentabellen zum Vergleich mit den Messungen
python3 -m tests.parallel                                           # ganze Suite grün (434 Tests)
```

* Kamera sichtbar? Starte `python3 main.py` kurz **ohne Lauf** (K1 nicht drücken) und sieh die Webseite (`http://<Pi>:8000`, Ansicht „Roboter“, Abschnitt „Kamera vorne“; Dienst `robocup-web` muss laufen) — oder schreibe mit `PiCameraSource().capture()` ein Bild in eine Datei und lies **nur die Zahlen** (Mittel, Struktur) aus. Ein Bild einmal per `frame` voll ansehen ist erlaubt (Montage kontrollieren).
* **Montage fotografieren und vermessen** (E0): Höhe des Objektivs über dem Boden, seitlicher Versatz zur Mittellinie, Abstand zur Vorderkante, Neigung (Wasserwaage/Handy-Neigungsmesser, Roboter auf ebenem Boden). Werte in den Bericht.
* Farbsensor kalibrieren (für E14 nötig, ohnehin offen): `python3 call.py --rgb` (ohne sudo, Dienst gestoppt).

## 5.2 Aufnahmemodus für Bewegung (temporär)

Der Standard („debug“, 1 Vollbild/s) ist für Bewegung zu langsam. Für **alle Bewegungsversuche** in `config.py` (nur während der Versuche, danach zurücksetzen und im Bericht nennen; Regel 6: `config.py` ändert nur die Hauptsitzung — arbeitest du als Unter-Agent, frag die Hauptsitzung):

```python
CAM_RECORD_MODE = "normal"     # Rohbilder in CAM_SIZE statt Vollbild
CAM_REC_FPS = 15.0             # gleiche Rate wie die Auswertung (5 ist zu langsam: 13 % Ausdehnung je Bild bei 20 cm Wand)
CAM_REC_QUALITY = 90           # JPEG, damit Struktur nicht verwischt
```

Danach ein Probelauf von 30 s; `python3 -m tools.cam_review stats` muss ca. 450 Bilder mit gleichmäßigen `ct`-Abständen (66 ms) zeigen, `dropped` 0. Wenn nicht: `CAM_REC_QUEUE_MAX` erhöhen oder 10 Bilder/s, im Bericht festhalten (**M5**).

**Belichtung festlegen (E3) kommt vor den übrigen Versuchen:** automatische Belichtung und automatischer Weißabgleich ändern Helligkeit und Unschärfe laufend. Im Kamera-Kindprozess (`vision/camera.py`, `PiCameraSource`) für die Versuche feste Werte setzen (temporäre Änderung, im Bericht): `controls = {"FrameRate": 15, "AeEnable": False, "ExposureTime": <µs>, "AnalogueGain": <x>, "AwbEnable": False, "ColourGains": (<r>, <b>)}`. Startwerte: 8000 µs, Verstärkung wie nötig für Mittelwert ≈ 120, Weißabgleich aus einer Aufnahme des weißen Bodens fest eintragen.

## 5.3 Werkzeug für Versuche: `tools/cam_experiment.py` (zu bauen, falls es fehlt)

Für gezielte Versuche braucht es einen kleinen Läufer, der die echte Hardware wie `main.py` anlegt, **ohne Explorer**, mit Aufzeichnung (Lauf-Log, Kamerabilder). **Schnittstelle (Vorschlag, vom Projektinhaber freizugeben, Regel 3):**

```
python3 -m tools.cam_experiment <name|datei.json> [--speed 0.5] [--tag Text]
```

* Aufbau der Teile wie `main.RobotProgram`: `Motors()`, `Ultrasonic()`, `ColorSensor()`, `Gyro()`, `RealRobot(...)`, `Recorder` (`rec.attach(robot)`, `rec.start(...)`), `CameraFeed` (`camera.start_recording(rec)`), Taster K2 = Abbruch.
* **Szenario** = Liste von Schritten; jeder Schritt schreibt vorher einen Eintrag `calc what="label"` (`text`, laufende Nummer), damit die Auswertung die Zeitabschnitte kennt:

| Schritt | Wirkung |
|---|---|
| `{"do":"wait","s":3}` | stehen und aufzeichnen (Stand, Nullpegel E4) |
| `{"do":"forward","cm":30}` / `backward` | `robot.drive_cm(±cm)` bzw. `robot.forward()` (mit Kachelhalt) |
| `{"do":"turn","deg":90}` | `robot._rotate(±90, snap=False)` (mit Gyro) oder `_rotate_encoder` |
| `{"do":"raw","dps":[l,r],"s":2}` | beide Ketten mit Drehzahl, **ohne Regelung** (zum Provozieren: Ketten laufen, Roboter wird festgehalten) |
| `{"do":"prompt","text":"…"}` | wartet auf K1 (Aufbau ändern, Roboter von Hand platzieren) |
| `{"do":"hand","s":3,"text":"Roboter anheben und 10 cm nach links schieben"}` | Ansage, Zeit läuft, Motoren stromlos (E12, Handversuche) |

* Ausgabe: Pfad der Aufzeichnung; am Ende `analyse_lauf.py`-Zusammenfassung.
* **`record`-Modus** ohne Motoren: `python3 -m tools.cam_experiment record --s 60` (nur aufzeichnen; Roboter von Hand führen), für E0–E4, E12, E15, E16.
* Der Läufer ändert keinen Fahrcode, er ruft nur dessen öffentliche Methoden auf. Er wird mit Tests (Fakes aus `tests/fakes.py`) und `pyflakes` geliefert, **bevor** er am Roboter benutzt wird. Muss etwas im Fahrcode für das Provozieren geändert werden (z. B. Kontakt-Rückzug abschalten, damit ein Verhaken nicht sofort „repariert“ wird), geht das **nur über Einstellungen in `config.py`** (z. B. `CONTACT_MAX_TRIES = 0`), die im Bericht stehen.

## 5.4 Experimente

Gemeinsame Regeln für **jedes** Experiment: Protokoll in `ergebnisse/` (Vorlage dort), **Git-Stand und alle geänderten Einstellungen** nennen, Lichtbedingung notieren (Raumlicht, Tageslicht, Spot, gemessene Helligkeit), Wiederholungen mindestens 5, die Aufzeichnungsnamen eintragen.
Auswertung immer zuerst mit `analyse_lauf.py … --csv ergebnisse/<name>.csv --judge`, dann nur Zahlen/Kontaktbögen.

### Gruppe 1: Grundlagen (S0) — **zuerst, entscheidet über den Rest**

**E0 Montage vermessen und Kamera eichen** (M8)
* Ziel: Höhe `h`, Neigung `p`, Horizontzeile, seitlicher Versatz.
* Aufbau: Roboter gerade vor einer glatten, weißen Querwand (mit Lineal ausgerichtet), Abstand d = 12, 14, …, 40 cm (Kante der Kamera zur Wand).
* Ablauf: `record --s 5` je Abstand (Roboter ruhig halten). Wandfußzeile aus den Bildern bestimmen (RANSAC-Linie in `vision/analysis.py`/`lines`), je Abstand Median.
* Auswertung: Kurvenanpassung `v(d)` mit `geometry.front_wall_row` (Parameter `h`, `p`, `v_horizon`; `scipy` ist nicht installiert: Gauss-Newton mit numpy oder Raster-Suche). Vergleich mit der Messung per Lineal (Höhe!).
* Kriterium: Residuum ≤ 1 px (RMS) für 12–40 cm; sonst Wandfuß ist nicht erkennbar → siehe E1.
* Dauer: 30 min.

**E1 Struktur-Inventur** (M1; Entscheidung über den Plan)
* Ziel: **Wie viel Bildstruktur gibt es in echten Situationen?**
* Aufbau: Roboter in einem echten Feld (offizielle Maße, Wände weiß) in je 8 Standorten: Gang (beide Wände), Gang an Wandende, Kreuzung, offener Raum, vor Querwand in 15/30/60 cm, Ecke, Floating Tile, mit **drei Lichtbedingungen** (Raumlicht, Tageslicht seitlich, Spotlampe).
* Ablauf: je Standort 10 s aufzeichnen (Stand), dann eine Fahrt vorwärts 60 cm und eine Drehung 90° (`cam_experiment`).
* Auswertung: aus den Bildern je Standort `energy` (aus `egomotion.affine_flow`), Anteil mit `energy ≥ 1`, Bildhelligkeit, Anzahl und Qualität der Linien (`det.lines`). Kontaktbogen zur Plausibilität (Haiku).
* **Kriterium:** in ≥ 80 % der Standorte/Fahrzeit `energy ≥ 1`. **Wenn nein:** Bericht „Struktur reicht nicht“ mit den schlechtesten Standorten und Ursachenvermutung (Fugen? Schatten? Belichtung?) und **sofort an den Projektinhaber melden**: Rückfallplan (04, 4.7) und Hardwareoptionen (03, H1/H3/H5/A1). Die übrigen Experimente nur für V2, V6 und die Teile fortsetzen, die ohne Struktur laufen.
* Dauer: 2 h.

**E2 Zeitbezug und Last** (M5, M13)
* Ziel: Bildabstand, Ausfälle, **Verzögerung gegen Gyro**, CPU-Last.
* Ablauf: 20 s aufzeichnen mit 3 Drehungen von Hand/Motor (die Drehrate ist am Gyro bekannt); parallel `top -b -n 20 -d 1 | grep -E "python|cpu"` in einer zweiten Shell.
* Auswertung: Kreuzkorrelation der Reihen `dx(t)` (Kamera) und Gyro-Drehrate → Versatz in ms; Bildabstände aus `ct` (Median, p95, größter Abstand); CPU des Kindprozesses.
* Kriterium: Bildabstand p95 ≤ 100 ms bei 15 fps, Verlust ≤ 2 %, Gesamt-CPU ≤ 25 % eines Kerns.

**E3 Belichtung und Unschärfe** (M6)
* Aufbau: Roboter dreht auf der Stelle (42°/s) und fährt 60 cm im Gang, je mit Belichtung 4, 8, 16, 32 ms (Verstärkung so, dass der Mittelwert ≈ 120 bleibt).
* Auswertung: `peak`, Fehler von `dx` gegen Gyro (Median), Rauschen (Standardabweichung von dx im Stand); Schärfe der Kanten (mittlere Gradientenstärke).
* Kriterium: kürzeste Zeit, bei der das Rauschen noch ≤ 1,5-fach der längsten ist; Empfehlung für `CAM_EXPOSURE_US`/`CAM_GAIN`.

**E4 Nullpegel im Stand** (M2)
* Aufbau: 60 s Stand (Motoren stromlos), danach 60 s „Ketten laufen frei“ (Roboter auf einem Block aufgebockt, `raw` mit 150 dps je Kette, Kamera blickt unverändert auf die Wand).
* Auswertung: Standardabweichung und p99 von `|dx|`, `|dy|`, `|zoom|` je Rate; Anteil der Paare über den Schwellen von `Params` (`cam_still_*`).
* Kriterium: 99 % der Stand-Paare unter `cam_still_shift_pxps` (2 px/s) und `cam_still_zoom_rate` (0,05/s); sonst Schwellen anpassen und begründen.

**E5 Referenzfahrten: Eichung** (M3, M4)
* Aufbau: 100 cm gerader Gang (beide Wände), Einzelwand, offene Fläche mit Querwand 100 cm voraus; Ultraschall und Gyro aktiv.
* Ablauf: je Situation 5 Fahrten vorwärts mit Tempo 0,5, 1,0 und (bekannt schnell) 1,3; 5 Drehungen je 90°/180°/360° auf der Stelle bei Wandabstand vorne 10/20/30 cm (Roboter an die Querwand stellen).
* Auswertung: **Fahrt:** Ausdehnung gegen v/z mit z aus dem Ultraschall vorne (Faktor, Streuung); **Drehung:** Verschiebung gegen Gyro-Rate (Steigung px je Grad, getrennt nach Wandabstand, vergleiche mit Tabelle 1.4).
* Kriterium (V1): Geschwindigkeit aus der Kamera im Median innerhalb **20 %** der Encoder-Geschwindigkeit, Drehung Korrelation ≥ 0,9, Steigung 5,5–8,5 px/° je nach Abstand (Parallaxe).

**E6 Rückwärts-Referenz** (M4)
* Wie E5 rückwärts (5 Fahrten je Situation): Ausdehnung muss **negativ** sein und |zoom| ≈ v/z.
* Kriterium: Vorzeichen in 100 % der Paare mit Struktur richtig.

### Gruppe 2: Fehlerbilder provozieren (S1–S3)

Jeder Versuch wird **vom Beobachter beschriftet** (`label`: „normal“, „festgefahren“, „verhakt“, „schleift“ …), Beginn und Ende per Zeit im Protokoll; Fehlerfälle höchstens 3 s, danach `float`. Anzahl: **mindestens 10 Fälle je Fehlerbild** und 30 normale Vergleichsfahrten in denselben Bedingungen (Basis für Schwellen und Trefferquote, **M7**).

**E7 Festfahren vorwärts (F1)**
* Varianten: (a) Roboter fährt gegen eine Querwand (Ketten rutschen am Boden, Encoder zählen) bei Tempo 0,5; (b) von Hand festgehalten („Handbremse“, leichter Gegendruck, 2 s); (c) eine Kette auf einer 1,5 cm hohen Leiste hängend; (d) ohne Wand in Reichweite (offene Fläche, vorne > 150 cm frei), von Hand festgehalten.
* Messung: Kamera, Encoder, Gyro, Ultraschall, **Beschleunigung (E-A)**. Auswertung: Zeit von Beginn des Festfahrens bis zur Prüfermeldung, Trefferquote, Fehlalarme in den Vergleichsfahrten.
* Kriterium (Abnahme S1): Meldung ≤ 0,6 s nach Beginn in ≥ 90 % der Fälle (a–c), (d) mindestens 80 %; Fehlalarme ≤ 1 je 30 normale Fahrten.

**E8 Festfahren rückwärts (F4)**
* Varianten: (a) gegen eine Wand hinten rückwärts (stoppt), (b) eine hintere Ecke an einer schrägen Wand verkeilt (Roboter 10° gedreht), (c) Handbremse rückwärts.
* Kriterium: Meldung ≤ 0,6 s (a, c), (b) als „festgefahren“ oder „dreht_komisch“; Vorzeichenprüfung (Rückwärtsausdehnung negativ) im Normalfall.

**E9 Verhaken beim Abbiegen (F2)**
* Aufbau: Roboter 3,5 / 4,5 / 5,5 cm vor einer Querwand (vorne) bzw. 3 / 5 cm seitlich an einer Wand; Drehung 90° (beide Richtungen), `centering` nicht abschalten — das **Zentrieren vor der Drehung ist Teil der Wirklichkeit**; zusätzlich Versuch mit unzentriert (Einstellung `TURN_FRONT_MIN_CM = 0` temporär), um häufiger Verhaken zu erzeugen.
* Beschriftung durch Beobachter: „dreht normal“, „dreht nicht“, „schwenkt um Ecke“.
* Auswertung: Verschiebung/Ausdehnung/`dy` bei Verhaken gegen Normalfall; Gyro-Winkel; Zeit bis `dreht_nicht`/`schwenkt` beim Prüfer; Trennschärfe (ROC) der Merkmale `|dx − dx_erwartet|`, `dy`, `zoom`.
* Kriterium (Abnahme S3): Verhaken ≥ 90 % erkannt in ≤ 0,5 s nach Beginn der Drehung; Fehlalarme in normalen Drehungen ≤ 1 je 100.

**E10 Seitenschleifen (F3)**
* Aufbau: Fahrt 60 cm an einer Seitenwand mit 5° und 8° Schrägstand (Roboter von Hand angestellt), Seitenwert zu Beginn 1,5–3 cm.
* Auswertung: Ruckelmaß (V8) gegen Kontaktdauer (Seitenwert ≤ 2,5 cm), `dreht_komisch`, Wandfuß-Seitenabstand (V3) gegen Ultraschall.
* Kriterium: ROC-Fläche (Ruckeln trennt Schleifen von normaler Fahrt) ≥ 0,9.

**E11 Komisches Drehen beim Fahren (F3)**
* Aufbau: `MOTOR_TRIM_RIGHT` temporär 1,12 (Bogenfahrt), `STEER_KP = 0` (keine Korrektur, Einstellungsreiter oder `data/settings.json`), 100 cm in offener Fläche mit Wand voraus.
* Auswertung: Kamera-Drehrate gegen Gyro (Korrelation), `dreht_komisch`-Schwelle (12°/s) vs. reale Drehraten (normal: wenige °/s).

**E12 Versetzen/Hochheben (F6)**
* Aufbau: während der Fahrt und im Stand den Roboter 10 cm anheben und umsetzen (3 Wiederholungen).
* Kriterium: `geschoben` oder `unbekannt`, **kein** `festgefahren`.

**E13 Kamera selbst blind (F7)**
* Aufbau: (a) Objektiv mit der Hand abdecken, (b) Licht aus, (c) Blitz einer anderen Kamera/Taschenlampe direkt, (d) Objektiv verschmutzt (Fingerabdruck).
* Messung: `health`-Feld (V2). Kriterium: in ≤ 1 s als nicht ok erkannt in 10/10 Versuchen (a–c), (d) mindestens `kein_gefüge`; in keinem Fall `festgefahren` oder andere Alarme.

### Gruppe 3: zusätzliche Verfahren (S4–S6)

**E14 Boden-Vorausschau (V6)** (M10): Farbstreifen (echte Feldkacheln oder Folien in den Regelfarben schwarz, blau, silber, rot; in 3 Lichtbedingungen) in 60 cm Entfernung, Roboter fährt zu (Tempo 0,5/1,0/1,3) bis kurz vor die Kante (Notabbruch durch Entfernungsmessung am Streifen, nicht blind). Messung: Abstand (aus V3/Geometrie), bei dem das Klassifikatorergebnis stabil wird, Fehlklassifikation auf Weiß (200 Kacheln Normalfahrt). **Farbsensor vorher kalibrieren.** Kriterium: Schwarz ≥ 98 % ab ≥ 10 cm, **0 Fehlalarme in 200 Weiß-Kachelfahrten**; Blau/Rot ≥ 90 % bei ≤ 2 % Fehlalarmen.

**E15 Wandfuß-Abstand (V3)** (M9): Roboter vor einer Querwand in 2-cm-Schritten von 12 bis 60 cm (Lineal), je 5 s, 3 Lichtbedingungen. Auswertung: Zeile → Abstand mit den Eichwerten aus E0, Fehler gegen Lineal und gegen Ultraschall (Median, p95), Anteil verlässlicher Bilder (RANSAC-Linie vorhanden). Kriterium: ≤ 1,0 cm (Median), ≤ 2,0 cm (p95) bei ≥ 70 % der Bilder.

**E16 Nähte und Wandenden (V5, V4)** (M11): (a) Fahrt über mindestens 5 Kachelnähte auf drei Feldbelägen (so viele echte Felder/Beläge wie vorhanden), Bodenstreifen im Bild in Pixeln/Zeit; Zählgenauigkeit gegen die bekannte Kachelzahl; (b) Fahrt an 5 Wandenden vorbei (offene Seite): Zeitpunkt des Auftauchens im Bild. Kriterium wie 03 (≥ 95 % Nähte, Fehlzählung ≤ 1 je 50; Wandenden ≥ 80 %).

**E17 Hindernis, Bodenwelle, Brücke (V7)** (nur wenn Regelmaß-Teile vorhanden): Bodenwelle 1 cm (z. B. Leiste 10×1 cm auf Boden), Hindernis (Dose ≥ 15 cm) nach Regelmaß ≥ 20 cm von der Wand, Brücke (25 cm lichte Höhe). Ablauf: Anfahrt 60 cm, Tempo 0,5. Messung: Entdeckung im Bild (Abstand), Nickimpuls beim Überfahren, Beschleunigung (E-A). Kriterium wie 03.

**E-A Beschleunigungssensor-Vergleich** (M12, `[ENTSCHEIDUNG]` D4)
* Ziel: Prüfen, ob der **ungenutzte Beschleunigungssensor des MPU-6050** F1–F4 und F9 ebenso gut oder besser erkennt als die Kamera — das ist die billigste Alternative.
* Ablauf: in einem eigenen Werkzeug (nicht im Fahrcode) neben dem FIFO die Register `0x3B…0x40` (ACCEL_XOUT_H..ZOUT_L) mit ca. 100 Hz lesen und mit dem Zeitstempel der Aufzeichnung ablegen (`calc what="accel"`), bei E7–E11 und E17 mitlaufen lassen.
* Auswertung: Ruck (Differenz), Varianz (Vibration), Neigung (atan2) je Fehlerbild; Trennschärfe gegen die Kamera-Merkmale. Bericht mit Empfehlung (Beschleunigung allein / Kamera allein / beide).

### Gruppe 4: Langläufe (S1–S2)

**E18 Ganzer Lauf mit Kamera im echten Feld** (M7)
* Aufbau: wie ein Wettkampflauf (`python3 main.py`, K1), Aufnahmemodus 5.2, mindestens **5 Läufe** (verschiedene Felder/Lichtverhältnisse).
* Auswertung: `analyse_lauf.py <Lauf> --judge`: Meldungen des Prüfers gegen die Ereignisse des Fahrcodes (Rutscht, Schleift, Kein Fortschritt, Rückzug, blockiert, Gyro-/Ultraschallausfall), **Fehlalarme je Lauf**, verpasste Ereignisse, Reaktionszeit.
* Kriterium (Abnahme S1): ≤ 1 Fehlalarm je 10 Läufe-Äquivalent, ≥ 90 % der Fahrcode-Ereignisse zusätzlich oder früher gemeldet.

## 5.5 Auswertung: Ablauf

1. `python3 -m tools.cam_review stats <Lauf>` (Überblick, nur Text), `python3 -m tools.cam_review sheet <Lauf> --events` (Kontaktbogen um Ereignisse, an einen Haiku-Agenten geben).
2. `python3 plaene/kamera_fahrverhalten/prototypen/analyse_lauf.py <Lauf> --csv ergebnisse/<name>.csv --judge`: Bildpaare, Eichung, Prüfer gegen Ereignisse.
3. **Prototypen verbessern, wo echte Daten es zeigen** (z. B. Zonen statt Ganzbild, andere Vorfilter): in `prototypen/`, mit Tests, `python3 -m pyflakes`, **vorher/nachher-Zahlen** im Bericht. Prototyp-Änderungen werden eigene Commits.
4. Schwellen: nur aus Zahlen (ROC-Kurve, p99 des Normalfalls), nicht nach Gefühl; im Bericht Tabelle „Schwelle, Trefferquote, Fehlalarm“.
5. **Messvertrag M1–M13** (04, 4.8) in `ergebnisse/messvertrag.md` ausfüllen; offene Punkte mit Grund.

## 5.6 Bericht und Übergabe

* Je Experiment eine Datei `ergebnisse/<Datum>_E<nr>_<kurz>.md` nach `ergebnisse/VORLAGE.md` (Kopf: Git-Stand, Aufbau, Einstellungen, Licht, Dateinamen der Aufzeichnungen; Tabelle der Zahlen; **Entscheidung nach Kriterium** (bestanden / nicht bestanden / halb); offene Fragen).
* Zum Schluss `README.md` dieses Ordners: Status der Arbeitspakete, „nächste Schritte“, offene `[ENTSCHEIDUNG]`. Commit, Push.
* **Sofort melden** (nicht erst am Ende): (a) E1 negativ, (b) Sicherheitsvorfall, (c) Hinweise, dass der Fahrcode selbst ein Problem hat (z. B. Verhaken ohne Kamera nachweisbar durch bestimmte Einstellung), (d) Hardwareentscheidungen (H1–H6, A1), (e) Regelfragen (Zusatzbeleuchtung).

## 5.7 Vorlage für Haiku-Agenten (Kontaktbögen, nur Text zurück)

> Aufgabe: Sieh dir die Bilddatei `<Pfad>` (Kontaktbogen aus einem Roboterlauf, Beschriftung je Kachel: Zeit, Ereignis, Aktion) an und beantworte **nur als Text**, ohne Dateien zu ändern: Für jedes Bild (Nummer nach Zeitbeschriftung): (1) Was ist vor der Kamera sichtbar (Wand quer, Gangwände, offener Raum, Ecke, Boden-Farbe, Objekt)? (2) Ist das Bild scharf oder verwischt? (3) Gibt es erkennbare Struktur (Fugen, Kanten, Schatten) oder ist alles weiß/uniform? (4) Passt die gelbe Linie/blaue Kante zu etwas Sichtbarem? Antworte in einer Tabelle, maximal 3 Wörter je Zelle, danach 3 Sätze Auffälligkeiten. Rate nicht.

## 5.8 Fallstricke

* Der Roboterdienst belegt Kamera und Hardware: vor Versuchen `sudo systemctl stop robocup-robot`, danach wieder starten, wenn der Projektinhaber das will. `rpicam-*`-Programme gehen nur mit gestopptem Dienst.
* `ct` (Aufnahmezeit der Kamera) und `t` (Schreibzeit) sind zwei Zeiten; für den Vergleich mit Gyro/Encoder `ct` benutzen und den Versatz aus E2 abziehen.
* Der Debug-Modus füllt die Karte (200–250 MB je Lauf bei dunklem Raum): nach den Versuchen zurück auf den Standard und den Platz prüfen (`df -h`).
* Auflösung der Bilder in der `.cam`-Datei ≠ Auflösung der Auswertung (`det` bezieht sich auf 320×240): beim Umrechnen aufpassen (`analyse_lauf.py` rechnet auf 160×120 herunter und die Raten auf 320 px zurück).
* Der Pre-Commit-Hook lädt Aufzeichnungen mit hoch: vor dem Commit prüfen, dass keine Personen/Räume erkennbar sind, die nicht ins Repo sollen (die Daten sind verschlüsselt, das Repo ist öffentlich; ein späteres Schlüsselleck öffnet alles).
* Keine Zusatzbeleuchtung am Roboter benutzen, ohne dass der Projektinhaber es freigegeben hat (Regel: Identification Light ist dediziert).
