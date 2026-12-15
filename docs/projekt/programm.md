# Roboterprogramm, Webseite, Betrieb

Ablauf von main.py, Dienste, Lüfter, Aufzeichnung und Nachrechnen, WLAN, Akku, Gestaltung der Webseite, Verschlüsselung der Aufzeichnungen. Gehört zu [CLAUDE.md](../../CLAUDE.md) (dort Regeln, Hardware, Struktur, Befehle).

- **Reiter „Einstellungen“ (Lenkung)** (entschieden 2026-11-10, Vorgabe Projektinhaber): fünfter Reiter, stellt die Stärke der
  Lenkung beim Geradeausfahren ein: `STEER_KP` (Lenkstärke), `STEER_KD` (Dämpfung), `STEER_MAX_DPS` (größte Lenkung),
  `STEER_SLEW_DPS_PER_CM` (Lenkänderung); Liste, Bereiche und Hilfetexte in `config.STEER_SETTINGS`. Regler + Zahlenfeld,
  „Speichern“, „Auf Standard zurücksetzen“. Gespeichert werden nur Abweichungen von `config.py` in **`data/settings.json`**
  (neue Datei, freigegeben); fehlt der Eintrag oder die Datei, gilt `config.py`. `config.read_settings/write_settings`
  prüfen Namen und Bereich (Webseite lehnt Werte außerhalb mit Meldung ab, Datei wird ganz oder gar nicht ersetzt).
  Der Roboter liest die Datei **vor jeder Fahrt** (`RealRobot.apply_settings`, nur wenn `settings_file` gesetzt ist, also
  nur in `main.py`; die Simulation und die Tests nutzen `config.py`), neue Werte gelten also ab der nächsten Kachel, auch im
  Lauf, kein Neustart nötig. Aufzeichnung: das Lesen (`robot.load_settings`) ist ein aufgezeichneter Eingang, beim Nachrechnen
  werden dieselben Werte wieder eingesetzt. Weitere `STEER_*`-Werte (D-Fenster, Encoder-Faktor, Breiten-Wächter) sind
  bewusst nicht einstellbar; bei Bedarf in `STEER_SETTINGS` ergänzen.
- **Exit-Signal:** wird ignoriert (keine Blinkhardware), der Roboter bleibt am Start einfach stehen.
- **Ablauf:**
  - Beim Booten startet `main.py` (systemd) und wartet auf **K1** (Start).
  - **Kalibrierzeit nur bei Doppeldruck** (entschieden 2026-11-10, Vorgabe Projektinhaber): **einmal K1 = Start ohne die 40 s**
    (Uhr startet bei 0:00), **zweimal K1 schnell hintereinander = mit 40 s** (Uhr startet bei 0:40, wie vorher immer).
    Nach dem ersten K1 wartet er `START_DOUBLE_S` (1 s) auf ein zweites K1 und startet erst danach (Start verzögert sich
    um diese Sekunde, Entscheidung Projektinhaber). Gilt auch für den Neustart nach „Fertig“. Die Entscheidung steht in der
    Aufzeichnung (`flow` „calibrate“), alte Aufzeichnungen ohne den Eintrag rechnen mit 40 s. Die Simulation rechnet weiter
    immer mit 40 s.
  - **K2** (Stopp): Lauf abbrechen, Motoren aus, zurück in den Zustand wie nach dem Booten
    (Karte leer, wartet auf K1). Das Programm selbst läuft weiter.
  - **K3** (Lack of Progress): Roboter hält an und wartet. Nach dem Umsetzen nochmal **K3** → weiter.
    Er nimmt an, dass er auf dem letzten besuchten Checkpoint steht, mit der Blickrichtung, mit der er
    dort zuletzt angekommen ist. Ohne Checkpoint: am Start, Blickrichtung wie zu Beginn des Laufs.
    Die Karte bleibt.
- **Zwei Programme**, beide per systemd beim Booten gestartet:
  `robocup-web.service` (Webseite, `python3 -m web.server`) und `robocup-robot.service` (`main.py`).
  `main.py` verbindet sich per **WebSocket** mit `ws://localhost:8000/robot` und schickt jede Änderung.
  Der Roboter fährt auch, wenn die Webseite nicht läuft, und verbindet sich später neu.
- **Webseite, Ansicht „Roboter“:** Live-Karte des echten Roboters, aktuelle Aktion, erkannte Dinge
  (Wände, Boden, Checkpoints), Sensorwerte, Ereignisse. Daneben bleibt die Ansicht „Simulation“.
- **Gefahrenzone beim echten Roboter:** auf der Webseite vor dem Lauf wählbar, sonst `config.RED_MODE`.
- **Lüfter (entschieden 2026-11-03):** **eigene Regelung in Python** (`hardware/fan.py`, eigener Thread in
  `main.py`, alle `FAN_INTERVAL_S`). Stufen ab **45 / 52 / 60 / 68 °C** (Leistung 75 / 125 / 175 / 250 von 255,
  wie die Kernel-Stufen), 5 °C Hysterese. Lesefehler oder ab 75 °C: volle Leistung.
  Der Kernel kann auf diesem Pi nicht auf Fremdsteuerung umgestellt werden (nur `step_wise`). Darum schaltet
  `robocup-robot.service` beim Start die Kernel-Regelung ab (`thermal_zone0/mode = disabled`) und gibt
  Schreibrechte auf den Lüfter; beim Beenden oder Absturz schaltet systemd sie wieder ein, dann regelt der
  Kernel normal. `main.py` von Hand gestartet: nur Anzeige, der Kernel regelt.
  Webseite (Roboter-Ansicht): CPU-Temperatur oben, Abschnitt „System“ mit Drehzahl, Stufe, wer regelt.
- **Aufzeichnung jedes Laufs (entschieden 2026-11-03):** damit ein Lauf ohne Verbindung danach 1:1
  nachvollzogen werden kann.
  - Automatisch von K1 bis Ende/K2 nach `logs/<Datum>_<Uhrzeit>.jsonl.gz` (JSON-Zeilen, gzip). Wird laufend
    auf die Karte geschrieben, bei Stromausfall ist alles bis kurz davor lesbar. **Nichts wird automatisch gelöscht.**
  - **Eingänge an der Hardware-Grenze:** jeder Aufruf von Uhr (`monotonic`/`sleep`), Encoder, Motorbefehle,
    Ultraschall (mit Echo-Pulsbreite), Farbsensor-Rohwerte, Taster (Unterbrechung, Antwort im Lack of Progress).
    Kopf: Datum, Git-Stand, alle `config`-Werte, Farbkalibrierung, gemessene Gangbreite, Gefahrenzonen-Modus.
    Aufrufe für die Webseite (Akku, Motorleistung, Anzeige im Stand) zählen nicht dazu.
  - **Zusätzlich alle Rechenwerte:** Lenkung (Messung, welche Seite zählt, B, Abweichung, Schräg, P/D, Korrektur),
    Haltepunkt, Strecke, Farbprüfung, Drehen, Schrägstand-Schätzung, Wände, Planung (Ziele, Aktionen,
    Zeitschätzung), der Zustand wie auf der Webseite (alle `ROBOT_PUBLISH_S`), Ereignisse, Fehler mit Traceback.
  - **Nachrechnen:** `python3 -m tools.replay_run [Datei]` lässt den echten Code mit den aufgezeichneten
    Eingängen nochmal laufen und vergleicht jeden Motorbefehl und Rechenwert (meldet die erste Abweichung).
    Dafür laufen alle Zeiten des Fahrcodes über die austauschbare Uhr (auch das Bodenmessen im Stand). Mit `CAM_ASSIST` ≥ 1 kommt der Eingang `vision.poll` dazu (nur Treffer, Aufrufnummer als Argument; Kopf `vision`), siehe `sensoren.md`.
  - **Anschauen:** Webseite, dritter Reiter „Aufzeichnung“: Lauf auswählen, Zeitleiste (abspielen, spulen,
    Aktion vor/zurück), Karte, Werte und Rechnung zum Zeitpunkt, Diagramme, Rohdaten um den Zeitpunkt, Download.
- **Netzwerk / WLAN über die Webseite** (entschieden 2026-11-04, Vorgabe Projektinhaber: WLAN-Verbindungen anlegen,
  damit nicht immer ein Kabel nötig ist; **ist LAN da, wird LAN genutzt**):
  - **Vierter Reiter „Netzwerk“** (`web/index.html`, `web/app.js`, Code in `web/server.py`, Pfade `/api/network`,
    `/api/network/scan`, `/connect`, `/forget`): Status (LAN/WLAN, Netzname, IP, was genutzt wird), Netze in der Nähe
    suchen und verbinden, verstecktes Netz von Hand eintragen, gespeicherte Netze anzeigen und löschen.
  - **Technik:** NetworkManager über `nmcli` (ohne Shell, Argumentliste), nicht blockierend (`asyncio`, Zeitlimits).
    Das Passwort steht nur während des Aufrufs in der Befehlszeile, nie in Meldungen oder im Log; die Seite schickt
    gespeicherte Passwörter nie zurück. Unterstützt: offen, WPA/WPA2, WPA3 (SAE); nicht: Unternehmens-WLAN (802.1X), WEP.
  - **LAN hat Vorrang:** NetworkManager gibt LAN die Routenmetrik 100; Verbindungen, die die Seite anlegt, bekommen
    `ipv4/ipv6.route-metric` = `NET_WIFI_METRIC` (600) ausdrücklich. Beide gleichzeitig verbunden: der Pi nutzt LAN
    und ist trotzdem über beide Adressen erreichbar. Die Seite zeigt, was gerade genutzt wird.
    **WLAN-Energiesparen aus** (Vorgabe Projektinhaber 2026-11-04): Verbindungen der Seite bekommen
    `802-11-wireless.powersave` = `NET_WIFI_POWERSAVE` (2 = aus), damit die Live-Seite über WLAN nicht verzögert.
    Gilt nur für diese Verbindungen: das netplan-Profil „Immoh“ und die Schnittstelle selbst bleiben im Standard.
  - **Eigene Verbindungen:** heißen `robocup-<Netzname>` (`NET_WIFI_PREFIX`), laufen mit Autoverbinden und systemweit
    gespeichertem Passwort (`psk-flags 0`, geht auch ohne angemeldeten Benutzer). Schlägt das Verbinden
    fehl (z.B. falsches Passwort), wird die neu angelegte Verbindung wieder gelöscht. Gibt es für den Namen schon eine
    Verbindung, wird sie gestartet statt eine doppelte anzulegen.
  - **Entfernen und neu eintragen (2026-12-15, Wunsch Projektinhaber):** Jede gespeicherte Verbindung hat „Löschen“ und
    „Passwort neu“ (setzt Passwort und Art WPA2/WPA3 neu, auch bei netplan-Profilen wie „Immoh“). Eine gerade verbundene
    Verbindung wird erst getrennt, aber nur wenn das LAN verbunden ist (serverseitig geprüft, sonst bricht die Verbindung
    zum Pi ab). Profile von netplan baut das System beim Neustart aus `/etc/netplan` neu: nach dem Löschen kommen sie
    mit dem alten Passwort zurück (die Seite sagt das); dauerhaft entfernen geht nur in `/etc/netplan` (root).
  - **Rechte:** Der Dienst läuft ohne angemeldete Sitzung, die Systemregel von NetworkManager (polkit) erlaubt Änderungen
    aber nur lokal angemeldeten Sitzungen. Darum `robocup-network.rules` (nur `settings.modify.system`, `network-control`,
    `wifi.scan`, nur für `immo`). Einmal einrichten, siehe Befehle. Ohne die Regel zeigt der Reiter einen Hinweis mit dem
    Befehl (`can_change` aus `nmcli general permissions`).
  - **Kein Schutz** (Entscheidung Projektinhaber, wie der Rest der Seite): jeder im selben Netz kann Netze hinzufügen oder
    löschen, das Passwort geht unverschlüsselt (http) durchs lokale Netz. Im fremden Netz (Wettkampf) bewusst bedenken.
  - Tests: `tests/test_run_log.py` (`NetworkTest` in `tests/test_network.py`, mit nachgebautem nmcli, nie das echte Netzwerk).
- **Akku und Verbrauch:** Der BrickPi3 misst nur Spannungen, keinen Strom. Die Webseite zeigt die
  **Akkuspannung in V** (oben in der Leiste, Warnung unter `config.BATTERY_LOW_V`) und statt des Stroms
  die **Motorleistung in % pro Kette** (vom BrickPi3, kein echter Stromwert). Ein Strommodul
  (z.B. INA226) wurde angeboten, ist aber vorerst nicht gewünscht.

## Reiter „Einzeichnen“ (2026-12-06, Vorgabe Projektinhaber)

- Sechster Reiter: Kamerabilder der Läufe (`logs/<Lauf>.cam`) anzeigen und von Hand Wandfuß (Linienzug), Kanten (auch schräg), Kachelnähte einzeichnen, dazu Markierungen „kein Wandfuß sichtbar“, „offener Raum“,
  „unscharf“, „dunkel“. Zweck: echte Wahrheit, um `vision/analysis.py` zu messen und die `CAM_*`-Schwellen zu eichen (Analyse `plaene/kamera_fahrverhalten/06_annotation_und_modell.md`).
- Code: `web/annotations.py` (Pfade `/api/annot/runs`, `frames`, `image` (verkleinertes JPEG, Breite `w`), `item` (GET/POST), `export`), `web/view_annotate.js`, Reiter und Container in `index.html`, Stil am Ende von `style.css`.
  Koordinaten gelten in einem Bezugsbild 320x240. Gespeichert wird in `data/annotationen.json` (Schlüssel `<Lauf>#<Bildnummer>`, atomar geschrieben; leere Einzeichnung löscht den Eintrag), nur Koordinaten, keine Bilder.
  Bedienung: Werkzeuge 1–4 (Wandfuß, Kante, Naht, Radieren), Enter beendet den Linienzug, Strg+Z, ←/→ blättern, N = nächstes ohne Einzeichnung; speichert selbstständig.
- Tests `tests/test_annotations.py` (11, mit nachgebautem Lauf). Am echten Browser geprüft (Bild laden, zeichnen, speichern, löschen); Touch und Dunkelmodus nicht ausführlich.

## Aufzeichnungen verschlüsselt ins Repo (2026-12-01, Vorgabe Projektinhaber)

- Bei **jedem Commit** legt der lokale Git-Hook `.git/hooks/pre-commit` (liegt nicht im Repo, bei Neuklon neu einrichten: er ruft `python3 -m tools.media_crypt upload`
  auf und macht `git add media`; blockiert den Commit nie) alle neuen `logs/*.cam` und `logs/*.jsonl.gz` verschlüsselt nach `media/`. Dateien, die jünger als 120 s sind
  (laufende Aufzeichnung), bleiben für den nächsten Commit liegen.
- **Verfahren:** AES-256-GCM, 256-Bit-Zufallsschlüssel in `~/.robocup_media.key` (Rechte 600, **nur lokal, nie im Repo; ohne ihn sind die Daten unwiederbringlich verloren, Backup
  selbst anlegen, nicht ins Repo**). Teilschlüssel per HKDF-SHA256, Teile zu `MEDIA_CHUNK_MB` (64, GitHub-Grenze 100 MB je Datei), eigener Nonce je Teil, Dateikennung/Teilnummer/Anzahl
  als authentifizierte Zusatzdaten. Dateinamen im Repo = HMAC-Kennungen, Klartextnamen und SHA-256 stehen im verschlüsselten `media/manifest.enc`. **Sichtbar bleiben Anzahl und Größe der Teile
  und der Zeitpunkt der Commits.** Das Repo ist öffentlich und ein Push ist dauerhaft (Git-Verlauf): ein späteres Schlüsselleck öffnet alles, was je hochgeladen wurde.
- **Limit** `MEDIA_LIMIT_GB` (5): ist `media/` so groß, lädt das Werkzeug nichts mehr dazu und meldet es (die Dateien bleiben lokal in `logs/`). GitHub empfiehlt Repos unter 1 GB;
  Klonen wird mit der Zeit langsam. Ein Lauf im Debug-Modus sind ca. 10-70 MB (frühere Schätzung 200-250 MB gilt nur bei dunklem Raum und langen Läufen).
- Befehle: `python3 -m tools.media_crypt upload|list|verify|decrypt [Name ...] [--out Ordner]` (Standard `logs/restored/`). `verify` prüft alle Teile (Tags, Größe, SHA-256).
  Test mit manipuliertem Teil: wird erkannt.

## Gestaltung der Webseite

- **Schlicht**, soll nicht nach typischer KI-Seite aussehen.
- Farben aus dem echten Feld: weiße Kacheln, erkannte Wände in **Holzton**, Roboter **LEGO-gelb**
  mit dunklem Pfeil, Bodenfarben schwarz/blau/silber/rot. Oberfläche kühles Grau, Schiefer-Dunkel als Text-/Knopffarbe.
- Keine Web-Schriften (Pi evtl. ohne Internet), Systemschrift, Zahlen mit fester Breite.
- Keine Karten mit Schatten, keine Großbuchstaben-Überschriften, keine Monospace-Labels, keine Verläufe.
- Hell- und Dunkelmodus, auf dem Handy einspaltig, reduzierte Bewegung wird respektiert.
- **Aufgeräumt am 2026-11-04** (Vorgabe Projektinhaber: „schicker, ohne unnötige Infos“), gleicher Stil, saubere Gruppierung:
  - **Entfernt:** die Labyrinth-Infozeile in der Simulation (Name, Seed, Größe, erreichbare Kacheln, davon floating,
    „nicht gespeichert“). Seed und Größe stehen weiter im Erzeugen-Formular und in der gespeicherten JSON-Datei, der
    Server schickt sie weiter mit; der Speichern-Knopf ist ausgegraut, wenn das Labyrinth schon gespeichert ist.
    Alles andere (Rohwerte, Abschnitt „System“, Hilfetexte) bleibt, bis der Projektinhaber etwas Weiteres benennt.
  - **Aufbau:** Ansichten als Reiter mit gelber Linie unter dem aktiven; Seitenspalte durch eine senkrechte Linie
    abgesetzt, ihre Abschnitte durch Linien getrennt (keine Kartenkästen); „Jetzt“-Zeile mit gelbem Balken wie der
    Roboter; Uhr mit großer Zeit; Akku und CPU als kleine Beschriftung über dem Wert; Ereignisse mit Trennlinien.
  - **Technik:** `color-scheme: light dark` (dunkle Eingabefelder im Dunkelmodus); auf Touchgeräten größere
    Tippflächen; auf schmalen Bildschirmen stehen die Reiter über die ganze Breite unter dem Titel.
  - **Achtung:** `.stage` bekommt kein Padding, die Karte (`MapCanvas.resize`) misst die Breite ihres Elternelements.
    Jede ID, die `app.js` mit `$("...")` anspricht, muss in `index.html` stehen, sonst bricht die Ansicht still ab.

- **Identification Light = Onboard-LED des BrickPi3** (entschieden 2026-12-01, Vorgabe Projektinhaber): `Motors.led(percent)` (`bp.set_led`, -1 = Firmware). **Im Lauf aus** (`start_clock` setzt 0, `reset` gibt an die Firmware zurück), `signal_exit` schaltet sie am Start `EXIT_LIGHT_S` (6 s, Regel: mindestens 5 s) als **Dauerlicht** an (`EXIT_LIGHT_MODE` = "dauer" wie im Final-Text; "blink" = 500 ms an/aus), danach wieder aus; der Heimweg plant `EXIT_SIGNAL_S` (6,5 s) dafür ein. Nur Ausgabe, kein neuer Hardware-Eingang für die Aufzeichnung (`led` ist nicht eingehängt). Sichtbarkeit für den Field Judge und Dauerlicht-vs-Blinken am echten Roboter prüfen. Nicht echt geprüft. Frühere Aussage: Light fehlt (kein Exit-Bonus, keine Opferpunkte) gilt nur noch für Opfer; jede andere Benutzung ist Fehlidentifikation (−5). **Exit-Bonus: 5 s still auf der Startkachel mit Dauerlicht.**
