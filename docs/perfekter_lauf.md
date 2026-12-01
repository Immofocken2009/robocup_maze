# Alles, was für einen perfekten Lauf (Regelwerk 2027) nötig ist, mit Stand der Umsetzung

Stand **2026-12-01** (nach den echten Läufen 15:02, 15:06, 15:10 mit Gyro, Regelwerk **2027 Final vom 2026-11-25**). Dieses Dokument wird bei jeder größeren Änderung nachgeführt. Regeln: [regelwerk_2027.md](regelwerk_2027.md),
Verbote: [nicht_erlaubt_aktuell.md](nicht_erlaubt_aktuell.md), Simulation: [simulation_regelcheck.md](simulation_regelcheck.md).

**Stand-Zeichen:**
`[REAL]` im echten Lauf gelaufen und ausgewertet · `[SIM]` Code fertig und in der Simulation getestet, am echten Roboter noch nicht · `[TEIL]` nur zum Teil · `[FEHLT]` nicht gebaut ·
`[HW]` braucht Hardware, die fehlt · `[?]` unbekannt, prüfen.

## 0. Punktequellen: was ein perfekter Lauf holt und was heute möglich ist

| Quelle (5.6) | Punkte | Heute möglich? |
|---|---|---|
| Checkpoints (silber), je besucht | 10 | `[SIM]` Code erkennt Silber und merkt den Checkpoint; **Farbsensor nicht kalibriert** → real noch nicht |
| Blaue Kacheln, je genau einmal besucht | 30 (+10 Zuverlässigkeit, +10 Exit-Bonus = 50) | `[SIM]` 5-s-Wartezeit und Meidung von Wiederholungen; Farbsensor-Kalibrierung fehlt |
| Opfer erkennen: Smiley 5 / Target 10 (lineare Kachel), 15 / 30 (Floating Tile) | je Opfer + 10 Zuverlässigkeit + 10 Exit | `[FEHLT]` `[HW]` weder Erkennung noch Identification Light |
| Rettungspakete: 10 (ein Paket), 30 (zwei) je Opfer | + 10 Zuverlässigkeit je Paket | `[FEHLT]` `[HW]` kein Abwurfsystem |
| Bodenwellen 5 / Kachel, Rampen 10, Treppen 10 | + 5 Exit je Rampe/Treppe | `[FEHLT]` |
| Zuverlässigkeitsbonus `SVI·10 + SRD·10 + SBV·10 − LoP·15` | | `[TEIL]` nur der Teil für blau und die Vermeidung von LoP |
| Exit-Bonus (Startkachel, ≥ 5 s still, Light an) | Summe aus Opfern/blau/Treppen/Rampen | `[HW]` Rückkehr zum Start `[REAL]`, Identification Light fehlt |

Praktisch: **heute holt der Roboter nur Checkpoints und blaue Kacheln und vermeidet schwarze**, sobald der Farbsensor kalibriert ist. Der große Rest (Opfer, Pakete, Rampen, Treppen, Exit) ist offen.

## 1. Fahren und Orientierung (Grundlage)

| Fähigkeit | Stand | Anmerkung |
|---|---|---|
| Geradeausfahren mit PD-Lenkung an den Seitenwänden, in Gang/Raum/ohne Wand | `[REAL]` | Läufe 15:02/15:06/15:10, 18 Kacheln, fertig; Lenkung nach Gyro (`GYRO_STEER`) nur in der Simulation verglichen |
| Halt am Kachelende nach Abstand vorne, Nachsetzen | `[REAL]` | im Mittel 0,6 cm zu weit vorne → `FORWARD_STOP_LEAD_CM` (neu, noch nicht im echten Lauf) |
| Drehen auf 90° nach Gyro, Sollrichtung über den ganzen Lauf | `[REAL]` | Fehler nach 90° im Mittel 0,1°; Kachelende-Korrektur neu (`[SIM]`) |
| Zentrieren vor der Drehung (Ecken streifen sonst die Wand) | `[REAL]` | 9–11 Mal je Lauf, soll mit dem früheren Abschalten seltener werden |
| Rückwärtsfahren statt Wenden | `[REAL]` | 1–5 Mal je Lauf |
| Rückzug in Stufen bei Schleifen/Rutschen/Festfahren | `[REAL]` | 2 Mal im Lauf 15:10, beide gelöst |
| Positionsprüfung per Wandmuster, Kartenreparatur, „Freigabe statt Abbruch“ | `[SIM]` | im echten Lauf nicht ausgelöst |
| Kettendrift ausgleichen (`MOTOR_TRIM_RIGHT`) | `[FEHLT]` | Wert 1,0, **nicht eingemessen** (`python3 -m tools.test_motors drift`) |
| **Kachelgröße 26–32 cm je Feld** (Final 4.1.2): der Roboter misst Gang und Raster am Start zwischen zwei Wänden (Median von 3 Messungen) und stellt Halteraster, Sollabstände und Gangbreite um | `[SIM]` 27–34 cm 4/4 Läufe fertig, 26 cm 2/4 (Drehkreis passt nicht in 24 cm Gang), 28 cm vorher 0/4; nicht echt geprüft, Wanddicke 2 cm angenommen (siehe [simulation_regelcheck.md](simulation_regelcheck.md) Abschnitt 4) |
| Fahrstrecke/Drehzahlen bei normalem Tempo einmessen (`MOTOR_DEG_PER_CM` ca. 20,8 statt 18,29?) | `[TEIL]` | Gyro fängt den Drehfehler auf, Strecke nicht |
| Schnellere Fahrt/Drehung (Tempo erhöhen) | `[FEHLT]` | Vorschlag offen, Entscheidung Projektinhaber |

## 2. Erkunden und Planen

| Fähigkeit | Stand |
|---|---|
| Karte mit Grenzkacheln (Frontier), Dijkstra über (Kachel, Richtung), Kosten in Sekunden | `[REAL]` |
| Heimweg-Zeit laufend schätzen, rechtzeitig zum Start, Zeit aus dem Lauf lernen | `[REAL]` (Lauf endete jeweils „fertig“ nach 132–157 s, weit vor 480 s) |
| Wände als Stimmen, Widersprüche, Wandmuster-Abgleich | `[SIM]` |
| **Restzeit sinnvoll nutzen** (nach „fertig“ noch Opfer/Wiederholungen): heute endet der Lauf nach 2–3 min, 5 min bleiben ungenutzt | `[FEHLT]` (nichts zu holen ohne Opfer/Rampen/Treppen) |
| Ebenen/dritte Koordinate in Karte und Planung | `[FEHLT]` |
| **Floating Tiles erkennen** (Schwarz als virtuelle Wand), um dort zuerst nach Opfern zu suchen | `[TEIL]` die Simulation kennt die Einstufung (`SimWorld.linear_tiles`), der **Roboter** nicht (er kennt die Startkachel/Wandfolge erst nach dem Erkunden) |

## 3. Bodenkacheln

| Fähigkeit | Stand | Anmerkung |
|---|---|---|
| Farbsensor TCS34725 liest Rohwerte | `[REAL]` | Werte werden gelesen (z. B. 1631/2508/2613/6665) |
| **Farbkalibrierung (Weiß, Schwarz, Blau, Silber, Rot) mit Streuung** | **`[FEHLT]`** | **nicht eingemessen**, alle Böden gelten als „normal“. **Zwingend vor jedem Test mit Sonderkacheln** (`python3 call.py --rgb`) |
| Schwarz erkennen, anhalten, zurück, nie wieder einplanen | `[SIM]` | bei Fehlerkennung = LoP |
| Blau: 5 s stehen, danach weiter; Wiederholungen meiden | `[SIM]` | |
| Silber: Checkpoint merken | `[SIM]` | |
| Rot: Eingang der Gefahrenzone, Verhalten wählbar (zuletzt/meiden/normal) | `[SIM]` | Standard „zuletzt“ |
| Erkennung bei Bodenwellen, Löchern (5 mm), Höhenversatz (3 mm) und wechselndem Licht | `[FEHLT]` | |

## 4. Lack of Progress und Bedienung

| Fähigkeit | Stand | Anmerkung |
|---|---|---|
| LoP-Ablauf: anhalten, auf Fortsetzung warten, Karte behalten, Richtung wie am Checkpoint | `[SIM]` | über K3 |
| LoP-Verfahren einfach, immer gleich und dem Field Judge vorgeführt (Final 6.1.2, 6.4); Spannungsschalter (1.3.2) | `[TEIL]` Ablauf mit K3 vorhanden, **nicht aufgeschrieben/vorgeführt**; Spannungsschalter unbekannt |
| Einstellungen im Lauf einfrieren | `[FEHLT]` | A2 |
| Karte am Checkpoint nichtflüchtig sichern (falls LoP einen Neustart enthält) | `[FEHLT]` | C4 |
| Wiederanlauf an unbekannter Stelle/Richtung (Roboter darf in beliebiger Richtung eingesetzt werden) | `[TEIL]` | Annahme: gleiche Richtung wie bei der letzten Ankunft; der Kapitän wählt die Richtung, also machbar |

## 5. Exit-Bonus

| Fähigkeit | Stand |
|---|---|
| Zurück zur Startkachel, Position sicher | `[REAL]` |
| **Auf der Startkachel stehen bleiben und die Identification Light mindestens 5 s einschalten** | **`[HW]`** (Light fehlt; `signal_exit` ist leer) |
| Exit nur auf der Startkachel (sonst −5) | `[TEIL]` (Position muss sicher sein, Wandmuster-Abgleich hilft) |

## 6. Räumliche Elemente (Rampen, Treppen, Brücken, Bodenwellen, Hindernisse)

| Fähigkeit | Stand | Anmerkung |
|---|---|---|
| Neigung messen (Rampe/Treppe erkennen) | `[FEHLT]` | Beschleunigungssensor im MPU-6050 vorhanden (Board liegt 6,5° schräg: Offset einmessen) |
| Rampe hoch/runter (≤ 25°), nicht umkippen, ganz in der oberen Kachel anhalten | `[FEHLT]` | Ketten, Schwerpunkt, Tempo |
| Treppen (≤ 2 cm Stufenhöhe, Oberseite ≥ 15 cm), Neigung < 25° (Gefahrenzone < 30°) | `[FEHLT]` | |
| Brücken: unter Kacheln durchfahren (lichte Höhe 25 cm), Roboterhöhe ≤ 25 cm | `[FEHLT]` `[?]` | Höhe messen |
| Bodenwellen ≤ 1 cm (Gefahrenzone ≤ 2 cm), Geröll ≤ 1 cm: fahren ohne Stillstand/Drift | `[FEHLT]` | Stillstandswächter und Encoder könnten sie als „Schleifen“ deuten |
| Hindernisse ≥ 15 cm (beliebige Form): erkennen, umfahren oder als Wand eintragen | `[FEHLT]` | Ultraschall sieht sie wie Wände; Platzierung ≥ 20 cm von Wänden bzw. an der Wand |
| Mehrere Ebenen in Karte und Explorer | `[FEHLT]` | |

## 7. Opfer und Rettungspakete

| Fähigkeit | Stand | Anmerkung |
|---|---|---|
| Kamera vorne, Live-Anzeige, Aufzeichnung | `[REAL]` | Camera Module v1, 4,5 cm hoch; Opfer hängen ca. 7 cm hoch: Bildausschnitt/Neigung prüfen |
| Smiley erkennen (traurig/neutral/glücklich, Ø 4 cm, farbig auf der Wand) | `[FEHLT]` | |
| Cognitive Target auswerten (5 Ringe einzeln summieren: 2/1/0), Attrappen ablehnen | `[FEHLT]` | |
| **Stoppen ≤ 15 cm vor dem Opfer, 5 s still, Light 500 ms an/aus** | `[HW]` `[FEHLT]` | |
| Opfer in der Karte merken (Wand, Kachel, Art, schon erledigt), nicht an Wänden zu Sonderkacheln erwarten | `[FEHLT]` | |
| **Rettungspakete abwerfen**: ≥ 1,5 cm je Seite, ≥ 3,375 cm³, bleiben liegen, eindeutig sichtbar; verletzt 2, stabil 1, unverletzt 0 | `[HW]` `[FEHLT]` | keine Höchstzahl mehr |
| Opfer-Erkennung nie außerhalb 15 cm melden (−5) | `[FEHLT]` | |
| Kamera auch bei Blitzen/Licht/Magnetfeld sicher | `[FEHLT]` | |

## 8. Robustheit

| Fähigkeit | Stand |
|---|---|
| Ultraschall komplett ausgefallen erkennen und anhalten | `[REAL]` (trat am 2026-11-10 und 2026-12-01 auf; Ursache offen: Versorgung/Kontakt vs. Software) |
| Encoder-Lesefehler abfangen | `[REAL]` |
| Gyro fällt aus → Rückfall auf Encoder und Seitenwände, Warnung | `[SIM]` |
| Kamera/BrickPi3/Farbsensor fällt aus, Roboter fährt weiter | `[SIM]` |
| Ultraschall-Kalibrierung je Sensor | `[REAL]` (`data/ultrasonic.json`) |
| Gyro eingemessen: Achse Z, Vorzeichen −1, Skala 0,997 | `[REAL]` |
| Kettendrift (`MOTOR_TRIM_RIGHT`) | `[FEHLT]` |
| Akkuspannung überwachen | `[REAL]` (Warnung unter `BATTERY_LOW_V`) |
| Toleranz gegen ±10 % Maße und Licht | `[TEIL]` Wandsensorik regelt nach Messung, nicht getestet gegen echte Abweichungen |

## 9. Wettkampfvorbereitung

| Punkt | Stand |
|---|---|
| Aufzeichnung jedes Laufs, 1:1 Nachrechnen, Auswertung | `[REAL]` (Läufe verschlüsselt im Repo) |
| Simulation mit Fahrphysik, Latenz, Gyro (an echte Läufe angepasst) | `[REAL]` kalibriert an 15:06/15:10 |
| Simulation mit schweren Labyrinthen und 32 echten Wettkampffeldern 2023–2026 | `[SIM]` fertig, siehe [historische_labyrinthe.md](historische_labyrinthe.md) |
| **Offenlegung der KI-Werkzeuge** (Final 1.4.6) in TDP/Quellcode | `[FEHLT]` Pflicht, siehe [nicht_erlaubt_aktuell.md](nicht_erlaubt_aktuell.md) A4 |
| Quellcode abgeben, TDP, Poster, Video, BOM | `[FEHLT]` |
| Forum lesen (Regelkorrekturen, Kachelmaß 28/30) | `[FEHLT]` |

## 10. Empfohlene Reihenfolge (nach Punkten je Aufwand)

1. **Farbsensor kalibrieren** (Minuten, schaltet Checkpoints/blau/schwarz im echten Lauf frei).
2. **Kettendrift einmessen** (Minuten).
3. **Regelkonformität**: Einstellungen im Lauf einfrieren, Griff und Spannungsschalter prüfen, Höhe messen, Identification Light einbauen, LoP-Verfahren aufschreiben, **KI-Offenlegung** (jeweils klein, aber Pflicht oder Voraussetzung für Punkte).
3b. **Kachelgröße am echten Feld prüfen**: Anzeige „Kachelgröße (gemessen)“ der Webseite am Start vergleichen (Maßband), Wanddicke messen.
4. **Exit-Bonus** mit Light (nach 3).
5. **Opfer**: Smiley-/Target-Erkennung mit Kamera, Kartenverwaltung, 15-cm-Stopp, Light-Blinken (großer Block).
6. **Rettungspakete**: Mechanik, dann Ablauf.
7. **Neigung und Rampen/Treppen/Bodenwellen** (Beschleunigungssensor, dritte Koordinate).
8. **Floating-Tile-Strategie** für die dreifachen Opferpunkte.
