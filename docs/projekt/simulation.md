# Simulation und Testlabyrinthe

Webseiten-Simulation, Fahrphysik, Zufallslabyrinthe, Lauf-Regeln, JSON-Format der Labyrinthe. Gehört zu [CLAUDE.md](../../CLAUDE.md) (dort Regeln, Hardware, Struktur, Befehle).

## Simulation

- Die Simulation wird auf einer **Webseite** angezeigt: Kacheln, Wände, Roboter usw.
- Webserver: **aiohttp** (apt: `python3-aiohttp`), liefert Seite und **WebSocket (live)** auf einem Port.
- Erreichbar **auch von anderen Geräten** im Netz (Server lauscht auf `0.0.0.0`).
- Funktionen der Seite: Start / Pause / Schritt, Geschwindigkeit, Labyrinth auswählen,
  Karte vs. Wirklichkeit (Unbekanntes ausgegraut, Grenzkacheln und geplanter Weg markiert),
  Sensorwerte.
- Bodentypen: normal, schwarz, blau, silber, rot (Eingang Gefahrenzone). Keine Rampen, keine Opfer.
- **Fahrphysik mit dem echten Fahrcode** (seit 2026-11-03): Der simulierte Roboter hat eine stufenlose
  Position und Blickrichtung und fährt mit `hardware/robot.py` (PD-Lenkung, Breiten-Wächter, Halt nach
  Abstand, Schwarz/Rot erkennen). Nur Motoren, Ultraschall, Farbsensor und Uhr sind in
  `simulation/sim_hardware.py` nachgebildet. Änderungen am Fahrcode wirken so automatisch in der Simulation.
  - Ketten: Differentialantrieb, Wandkontakt pro Kette (Ketten blockieren an Wänden).
  - Ultraschall: Schallkegel (nächster Wandpunkt im Kegel), dadurch kriecht der Wert an Wandkanten hoch wie echt.
  - **Messrauschen** (Ultraschall) und **Kettenschlupf** auf der Webseite an/aus schaltbar.
  - Sim-Uhr: `RealRobot` bekommt eine austauschbare Uhr; die Simulation läuft in Sim-Zeit (Tempo einstellbar).
  - „Schritt“ = eine Aktion des Roboters (Kachel fahren, drehen, messen, warten).
  - Die Webseite zeigt **nur noch die Fahrphysik**. Der kachelweise `SimRobot` bleibt nur für die
    automatischen Tests (schnell, viele Zufallsläufe).
- **8-Minuten-Zeitlimit mit Sim-Zeit:** Jede Aktion kostet eine geschätzte Zeit (Werte in `config.py`),
  der Roboter fährt rechtzeitig heim.
- Testlabyrinthe als **JSON**: `width`, `height`, `start`, `tiles` mit `x`, `y`, `walls`, `floor`
  (Format siehe unten).
- Tests mit **unittest** (Standardbibliothek).
- Kachelweiser `SimRobot` (Tests): eine Aktion = eine Kachel bzw. eine 90°-Drehung, Ultraschall =
  Abstand von der Sensorposition (Robotermaße in `config.py`) bis zur nächsten Wand.
- **Fahrphysik an die Wirklichkeit angepasst** (2026-11-10, Vorgabe Projektinhaber, nach den Aufzeichnungen 15:04, 15:06, 15:08;
  Werte in `simulation/sim_hardware.py`, Messung jeweils im Kommentar). Alle Schlupf-Werte gelten nur mit „Kettenschlupf“ an:
  - **Ausrollen** nach „stromlos“: `MOTOR_TAU_FLOAT_S` = 0,012 s (echt 2–4 Encodergrad, vorher 9 = Simulation übertrieb);
    Hochlaufen `MOTOR_TAU_S` 0,05 s passt (gemessen ca. 0,055).
  - **Ultraschall:** Rauschen beim Fahren 0,4 cm (gemessen 0,42), im Stand `US_NOISE_STILL_CM` 0,03 (gemessen 0,01–0,03),
    Ausfälle `US_DROPOUT` 0,3 % (gemessen 0–0,7 %, vorher 3 %).
  - **Weg:** `DRIVE_SLIP` 12 %: beim Fahren mit normalem Tempo sinkt der Abstand vorne nur um das 0,87-fache der Encoderstrecke
    (in 4 Aufzeichnungen je 0,855–0,88). `MOTOR_DEG_PER_CM` wurde mit halbem Tempo eingemessen. **Echt wohl ca. 20,8 statt
    18,29 Encodergrad/cm bei normalem Tempo** (Nachmessen, dann alle dps-Werte umrechnen, siehe Regel oben). Wirkt nur bei
    Halt nach Encoder (ohne Wand in Reichweite), sonst gilt der Abstand vorne.
  - **Drift:** `DRIFT_BIAS` 4,3 % (rechte Kette macht weniger Weg; 10° auf 98,5 cm bei gleichen Encodern). Die Lenkung hält in
    den Aufzeichnungen im Mittel 6,4° je Kachel dagegen (Streuung 4,5), in der Simulation 4–6°.
  - **Ecke streift beim Drehen:** dreht er auf der Stelle und eine Ecke drückt in die Wand, rutschen die Ketten durch
    (Encoder zählen, er dreht nicht), `CORNER_SOFT_CM` 0,03; nur grob abgestimmt (siehe Kommentar), nicht gemessen.
  - **Folge:** mit diesen Werten erkundet er in der Simulation nur 3 von 6 (Labyrinth „einfach“) bzw. 1 von 6 („sonderboeden“)
    Läufen komplett und endet am Start; er verliert die Orientierung („Unerwartete Wand“, kein Weg zum Start). Ohne
    `DRIFT_BIAS` klappt alles. `test_noise_and_slip` läuft deshalb ohne Drift. Siehe Offene Fragen.
- Alle Browser sehen dieselbe Simulation (gemeinsamer Zustand auf dem Server).
- **Kappenprüfung am Wandende** (2026-11-11): `SimBody._collides` prüft das Wandende nicht mehr als Punkt im Roboterrechteck, sondern als runde Kappe
  (Radius `WALL_HALF`): Abstand Wandspitze–Rechteck kleiner als `WALL_HALF` (minus `soft`) = Kollision. Test `CollisionTest`.
- **Anzeige springt bei großen Sprüngen** (2026-11-11): `PoseAnim.set` in `web/app.js` interpoliert nicht, wenn sich die Pose um mehr als 3 cm oder 15°
  ändert, sondern springt direkt (sonst schneidet das Bild bei hohem Tempo durch Wände).

## Zufallslabyrinthe (`simulation/maze_generator.py`)

- Erzeugt nach dem **Regelwerk 2026** (eine Ebene): Gänge mit Sackgassen und Schleifen,
  Foyers (offene Räume), freistehende Wände (Inseln/Floating Tiles), Gefahrenzone
  (komplett ummauert, rote Eingangskachel, blockiert nichts, Start nicht darin), Start beliebig.
- **Größe frei einstellbar** auf der Webseite; offizielle 2026-Feldgrößen als Vorschlag
  (8×7, 8×8, 9×8, 7×8, 4×12).
- **Anzahl** schwarz/blau/silber/Gefahrenzonen auf der Webseite einstellbar.
  Schwarze Kacheln werden nur so gesetzt, dass alle anderen Kacheln erreichbar bleiben („lösbar“).
- **Nicht** erzeugt (spätere Phase): Bodenwellen, Hindernisse (nur von Hand im JSON, siehe unten), Treppen, Brücken, Rampen, Opfer.
- **Seed** für jedes Labyrinth (wiederholbar) + **Speichern-Knopf** (JSON in `simulation/mazes/`).

## Lauf-Regeln in der Simulation

- **Gefahrenzone:** Verhalten **vor jedem Lauf auf der Webseite wählbar**: zuletzt erkunden / meiden / normal.
- **Exit:** Der Heimweg plant 10 s Exit-Signal ein (Regel 5.6.12). Da der echte Roboter nicht blinkt,
  gibt es in der Fahrphysik **keinen Exit-Bonus** (der kachelweise Test-`SimRobot` zählt ihn noch).
- **Schiedsrichter in der Fahrphysik:** Kachel besucht, wenn die Robotermitte darauf ist. Schwarz befahren
  oder blaue Kachel vor 5 s verlassen = Lack of Progress (wird gezählt, der Lauf geht weiter).
- **Blau:** Bereits besuchte blaue Kacheln werden bei der Wegplanung **stark gemieden** (2026: −10 Punkte je Wiederholung).
- **Kalibrieren:** **40 s** der 8 Minuten gelten als verbraucht (Uhr startet bei 0:40).
- **Punkte nach Regelwerk 2026** werden live angezeigt.

## JSON-Format der Testlabyrinthe

```json
{
  "width": 4, "height": 3,
  "start": [0, 0],
  "start_dir": "N",
  "tiles": [
    {"x": 0, "y": 0, "walls": "SW", "floor": "normal"},
    {"x": 1, "y": 1, "walls": "",   "floor": "black"}
  ]
}
```

- `x` nach rechts (Osten), `y` nach oben (Norden), (0, 0) = unten links. Wie in der Roboterkarte.
- `walls`: Buchstaben N/E/S/W. Eine Wand gilt, wenn **eine** der beiden Nachbarkacheln sie einträgt.
- Ränder des Labyrinths sind immer Wand.
- `floor`: `normal`, `black`, `blue`, `silver`, `red`. `start_dir` (optional, Standard `N`): Startblickrichtung.
- Optional bei Zufallslabyrinthen: `seed` und `params` (Einstellungen des Generators).
- Optional `"obstacles": [{"x": 67, "y": 25.7, "r": 3.3}]` (seit 2026-12-07): runde Hindernisse (Dosen) in **cm** ab der linken unteren Ecke des Labyrinths (Kachel (0, 0) = 0–30), Radius in cm. Ultraschall sieht sie im Kegel wie eine Wand (nächster Punkt der Kreisfläche), die Fahrphysik rechnet die Kollision genau
  (Kreis gegen Roboter-Rechteck, der Roboter rutscht an der Tangente, kann sich um eine hängende Kette drehen; Zähler `contacts`, Ereignis „Hindernis berührt“). Die Webseite zeigt die echte Lage als Ring, die erkannte als rote Dose. Beispiel `simulation/mazes/dosen.json`. Der Generator setzt keine Hindernisse.
