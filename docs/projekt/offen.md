# Offene Fragen, Aufgaben, Stolpersteine

Befunde und Fragen an den Projektinhaber, noch umzusetzen, bekannte Stolpersteine der Hardware. Gehört zu [CLAUDE.md](../../CLAUDE.md) (dort Regeln, Hardware, Struktur, Befehle).

## Offene Fragen an den Projektinhaber

**Befund Debug-Lauf 2026-11-18 15:13: behoben** (Position verrutscht um eine Kachel, Wiederbesuche maßen die Wände nicht, zwei BLOCKED ohne Fahrt sperrten den einzigen Heimweg, Haltepunkt fiel bei fernem
Echo auf 22 cm): Wandmuster-Abgleich, BLOCKED ohne Fahrt, Freigabe, Haltepunkt-Sprung, siehe „Wandmuster-Abgleich, BLOCKED ohne Fahrt, Freigabe, Haltepunkt-Sprung“ (fahrcode.md). Kamera in diesem Lauf: 103 Bilder,
44 MB, nichts verworfen; Fehlalarme an Aufklebern, Spiegelungen, dunklen Flecken; in 4,5 cm Höhe sieht sie fast nur Wandflächen. Farbsensor weiterhin nicht kalibriert (alle Böden „normal“).

**Fehlerfunde aus der Durchsicht am 2026-12-02**, noch offen (Behebung ändert Verhalten oder ist Geschmackssache; Entscheidung Projektinhaber):
- **BLOCKED vor der Fahrt setzt die Wand hart** (`block_walls`, ±3 Stimmen): eine einzige frische Messung unter `WALL_THRESHOLD_CM` (z.B. Störimpuls 2,6–8 cm) braucht drei
  Gegenstimmen, um wieder zu kippen. Nur `_relax_map` gibt sie frei, wenn sonst kein Weg bleibt.
- **`main.py` schaltet die Motoren mit `robot.motors.float()`** statt `robot._float()` ab (nur Stil: alle Ausnahmen aus dem Fahrcode rufen vorher schon
  `_float()` auf, `_powered` stimmt also; nur nach einem unerwarteten Fehler bliebe es True, dann ist der Lauf aber ohnehin zu Ende).
- **Simulation: `robot_size` der Webseite** rechnet mit dem globalen `config.TILE_SIZE_CM`, das der Sim-Roboter mit der Kachelmessung verstellt. Die Anzeige der
  Robotergröße ist dann auf Feldern ≠ 30 cm leicht falsch.
- `tools/calibrate_ultrasonic.py`: misst ein Sensor an allen vier Abständen denselben Wert (defekt), bricht `fit_line` mit Division durch 0 ab (wie reagieren:
  wiederholen oder abbrechen?).
- `Recordings.list` kann bei einer gerade gelöschten Datei an `stat()` scheitern. `web/settings.py` hat uneinheitliche Leerzeilen (PEP 8).
- **Erkundung bricht mit der echten Drift/Schlupf in der Simulation teils ein** (2026-11-10): ohne Ausgleich nur 3 von 6 bzw. 1 von 6
  Läufen komplett; mit Kettenfaktor besser (siehe „Drift-Ausgleich Kettenfaktor“ (fahrcode.md)), aber noch nicht immer. Weiter: Orientierung nach
  Fehlfahrten wiederfinden, Strecke neu einmessen (`MOTOR_DEG_PER_CM` bei normalem Tempo ca. 20,8?). Das Gyro würde die Drift auffangen.
- **Simulation übernimmt die Einstellungen des Reiters „Einstellungen“ nicht** (nur `main.py` liest `data/settings.json`).
  Soll die Simulation sie nutzen, damit man Lenkwerte dort ausprobieren kann?

- Drift beim Geradeausfahren: ca. 10° nach rechts auf 98,5 cm, obwohl beide Encoder gleich liefen. Ausgleich per Kettenfaktor ist
  eingebaut (2026-11-11); **Einmessen steht aus** (`python3 -m tools.test_motors drift`). Wiederholbar? Mechanik prüfen
  (Kettenspannung, etwas schleift)?
- Schrägstand-Schätzung aus den Seitenwänden unterschätzt in der Fahrphysik (ohne Rauschen) um ca. 40 %
  (aus 10° Startschräge: geschätzt −0,66°, wirklich −1,10°), der Fehler wächst mit der Lenkbewegung.
  Vermutete Ursache: links/rechts werden abwechselnd gemessen, die Abweichung nutzt eine ältere Seite, die
  herausgerechnete Encoder-Drehung passt dann zeitlich nicht. Untersuchen/beheben?
  (Bestätigt: ohne Lenkbewegung trifft die Schätzung genau, 2,98° statt 3,0°.)
- Auslaufen nach jeder Drehung (kein Langsamwerden, keine Bremse): in der Fahrphysik dreht er jedes Mal ca. 2° zu
  weit, unabhängig vom Winkel. Bei 90° fängt das Einmessen es auf, bei der kleinen Korrektur am Kachelende nicht
  (1° befohlen → ca. 3°). Am echten Roboter gemessen (2026-11-04): nur 2 Encodergrad (ca. 0,5°), die Simulation
  übertreibt also. Simulation anpassen? Ausgleich (Vorhalt) nötig?

## Noch umzusetzen

- [ ] **Schlupf lernen (Punkt 6) und Seiten öfter messen (Punkt 8)**, vom Projektinhaber am 2026-11-11 beschlossen, **unfertig**: der Agent brach
  durch das Nutzungslimit ab. Der Zwischenstand (ungetestet, auf dem Stand vor dem Zusammenführen mit GitHub) liegt auf dem Branch
  `wip-schlupf-seiten`; er enthält `drive_ratio` (gelernter Wegfaktor für den Halt nach Encoder), `US_FRONT_SKIP`, `Ultrasonic.measure_pair` mit
  Schalter `US_SIDES_TOGETHER` (Standard aus, Übersprechen noch ungeprüft) (die Korrektur des Vorzeichens von
  `front_free_cm` in `drive_cm` ist seit 2026-11-17 im Hauptstand, Test `FrontFreeTest`). Beim Übernehmen
  ist `hardware/robot.py` inzwischen aufgeteilt (siehe „Aufteilung in kleinere Module“ (qualitaet.md)), die Änderungen müssen von Hand dorthin übertragen werden.
- [ ] **Gyro MPU-6050: Prüfung im Lauf am echten Roboter** (Code fertig und eingemessen 2026-12-01, Einzelheiten in [gyro.md](gyro.md)): Drehungen, Geradeausfahrt, Neustart nach Ausfall prüfen.


## Bekannte Stolpersteine

- **netplan-Profile** (`netplan-eth0`, `netplan-wlan0-<Name>`) sind aus `/etc/netplan` erzeugt: Löschen oder Ändern mit
  `nmcli` hält nur bis zum Neustart. Darum fasst die Webseite sie nicht an.
- `nmcli device wifi list --rescan yes` meldet auch ohne Berechtigung Erfolg und zeigt dann die alte Liste.
- WLAN-Energiesparen ist auf `wlan0` an (`iw dev wlan0 get power_save`), kann die Live-Seite über WLAN verzögern.
  Verbindungen der Seite schalten es ab (`NET_WIFI_POWERSAVE`); für das netplan-Profil „Immoh“ ginge das nur
  für alle Verbindungen zusammen über eine NetworkManager-Datei in `/etc/NetworkManager/conf.d/` (`wifi.powersave = 2`).

- **BrickPi3 verliert einzelne Schreibbefehle** (gemessen 2026-11-04, ohne zweites Programm): von zwei Nachrichten
  direkt hintereinander ging die zweite in ca. 5 % verloren; auch eine einzelne Nachricht direkt nach anderen
  manchmal (14 von 500). Lesebefehle prüft die Bibliothek (Antwort 0xA5), Schreibbefehle nicht. Drehzahlen beim
  Fahren schickt der Code alle 10 ms neu (harmlos), das Abschalten wird nachgeprüft. Der gemeldete Status kann
  bis ca. 50 ms hinterherhinken. Greifen zwei Programme gleichzeitig zu (Dienst + Testprogramm), gehen mehr
  verloren: vor Motortests immer `sudo systemctl stop robocup-robot`.

- I2C ist eingeschaltet (`dtparam=i2c_arm=on`), Bus 1 = GPIO 2 (SDA) / GPIO 3 (SCL).
- Gyro-Reihe an J2 verdreht gesteckt → SDA hängt auf LOW, der ganze I2C-Bus (auch Farbsensor) ist blockiert.
  Prüfen mit `pinctrl get 2,3`: im Ruhezustand müssen beide `hi` sein.

- `lgpio` (Backend von `gpiozero` auf dem Pi 5) legt Dateien im aktuellen
  Arbeitsverzeichnis an. Programme müssen aus einem beschreibbaren Ordner gestartet werden.
- RCWL-9610A nur an 3,3 V betreiben: an 5 V wäre auch das Echo-Signal 5 V → würde einen Spannungsteiler brauchen.
