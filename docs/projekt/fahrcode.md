# Fahrcode des echten Roboters

Geradeausfahren, Haltepunkt, Drehen, Zentrieren, Rückwärtsfahren, Rückzug, Encoder-Absicherung, Drift-Ausgleich, Ultraschall-Ausfall. Gehört zu [CLAUDE.md](../../CLAUDE.md) (dort Regeln, Hardware, Struktur, Befehle).

## Echter Roboter (freigegeben 2026-11-03)

- **Bibliotheken:** `brickpi3` (Motoren), `smbus2` (Farbsensor), `lgpio` (Ultraschall), `gpiozero` (Taster).
- **Drehzahlen beim Einmessen umrechnen** (entschieden 2026-11-04): Ändert sich `MOTOR_DEG_PER_CM`, werden alle
  Werte in `config.py`, die in Drehzahl (dps) oder Encodergrad angegeben sind, mit demselben Faktor umgerechnet
  (Fahr-/Drehtempo, `STALL_DEG`, `STEER_KP/KD/MAX/SLEW`, Schätzung `MOTOR_DEG_PER_90`;
  `STEER_ENC_K` bleibt). So fährt der Roboter körperlich wie in der Simulation eingestellt (ca. 13 cm/s).
- **Kein Langsamwerden vor dem Ziel** (entschieden 2026-11-04, Vorgabe Projektinhaber): Fahren und Drehen immer mit
  normalem Tempo (`DRIVE_SPEED_DPS`, `TURN_SPEED_DPS`) bis zum Ziel, dann Motoren stromlos (ausrollen).
  (Vorher: letzte 5 cm bzw. letzte Encodergrad einer Drehung langsam.) Nach jeder Aktion hält er weiterhin an.
- **Nirgends bremsen, außer der Projektinhaber sagt es** (entschieden 2026-11-04): statt `motors.stop()` (aktive
  Bremse) immer `motors.float()` (stromlos, rollt aus), auch bei K2/K3, Zeitende, schwarz/rot erkannt, blockiert,
  Warten und in `tools/test_motors.py`. `Motors.stop()` bleibt nur für den Fall, dass er es anordnet.
- **Abschalten sicher machen** (entschieden 2026-11-04): `Motors.float()` schickt „stromlos“ für beide Ports in
  **einer** Nachricht an den BrickPi3, liest danach den Status nach (`MOTOR_FLOAT_CHECK_S`) und wiederholt den
  Befehl, bis beide stromlos melden (höchstens `MOTOR_FLOAT_TRIES`, sonst Warnung im Log). Grund: einzelne
  Schreibbefehle an den BrickPi3 gehen verloren (siehe Bekannte Stolpersteine); einmal lief dadurch nach einer
  Drehung die linke Kette mit vollem Tempo weiter.
- **Geradeaus:** PD-Regler (geändert 2026-11-03, Vorgabe Projektinhaber):
  - **Grundregel: links und rechts gleich** (Abweichung = (links − rechts) / 2). Keine feste
    Wandgrenze (z.B. 20 cm) beim Lenken. Die 20-cm-Grenze gilt nur für die Karte (Messung in Kachelmitte).
  - **Gangbreite B = links + rechts** wird mitgeführt; sie ändert sich beim seitlichen Wandern nicht,
    nur wenn sich eine Wand ändert.
  - **Breite Räume** (B deutlich größer als ein Gang einer Kachel): Abstand zur **näheren** Wand
    = halbe zuletzt gemessene Gangbreite (bei weiter entfernter Wand plus ganze Kacheln), damit er
    mittig auf seiner Kachel bleibt.
  - **Gegen Ausscheren, wenn eine Wand wegbricht:**
    1. Breiten-Wächter: weicht links + rechts um mehr als ca. 1 cm von B ab, wird die Seite, die sich
       gerade geändert hat, ignoriert (seitliches Wandern löst das nie aus).
    2. Eine Seite fehlt: Abstand zur verbliebenen Wand = B / 2 (fährt in derselben Spur weiter).
    3. Beide fehlen: Ketten über die Encoder gleich halten.
    4. Zurückkehrende Wand zählt erst nach 2 zusammenpassenden Messungen, dann neue Breite B.
    5. Lenkänderung begrenzt (pro gefahrenem cm), damit Fehlmessungen nie einen Ruck geben.
    6. D-Anteil beginnt nach jedem Wechsel neu.
  - Der D-Anteil nutzt die Änderung der Abweichung pro gefahrenem cm (erkennt Schrägstand).
    **D-Anteil nur, wenn beide Seiten zählen.** Zählt nur eine Wand, lenkt er nur mit P
    (sonst hält er das langsame Hochkriechen einer wegbrechenden, v.a. weit entfernten Wand für
    Schrägstand und schert aus; Nachteil: an einer einzelnen Wand pendelt er eher).
  - **D nur im Gang, Raster begrenzt** (2026-11-11, Vorgabe Projektinhaber nach Auswertung der Läufe 15:42–15:46): D-Anteil nur im
    Modus `both` und nur bei B ≤ `CORRIDOR_MAX_CM` (zwei nahe Wände); sonst D = 0 und das D-Fenster beginnt neu. Die Abweichung aus dem
    Kachelraster (Wand weiter als ca. 20 cm) ist auf ±`STEER_GRID_MAX_CM` (2 cm) begrenzt, nahe Wände nicht. Grund: eine ferne Gegenwand
    galt als „vertraut“, D lief bis 80 dps und gab Stöße beim Wandwechsel; das Raster lenkte mit bis zu 7 cm Abweichung (Extremfall:
    25° Drehung in einer Fahrt, Ankunft mit 2,6 cm vorne).
- **Kachelende nach Abstand:** Ist vorne eine Wand in Reichweite (auch mehrere Kacheln entfernt),
  wird angehalten, wenn der Abstand vorne zur Kachelmitte passt (zwischen zwei Messungen mit Encoder
  weitergerechnet). Ohne Wand in Reichweite: nach Encoder-Strecke. Encoder begrenzt Ausreißer.
  Der Haltepunkt wird **bei jeder Messung vorne neu** ins Kachelraster gelegt (die Kachelmitte, die am
  nächsten an 30 cm liegt). Grund (aus der Fahrphysik-Simulation): der Sensor hört oft erst ein Wandende
  schräg voraus und später die eigentliche Wand; ein einmal am Start festgelegtes Ziel passte dann nicht.
- **Ketten blockiert:** Drehen sich die Ketten trotz Fahrbefehl `STALL_S` lang nicht (z.B. schräg an einer
  Wand), bricht die Fahrt ab: zurück und als Wand melden (Explorer plant neu). Drehen und Zurückfahren
  brechen ebenso ab, statt bis zum Zeitende zu drücken.
- **Drehen:** über die Encoder. **Kein Ausrichten an Wänden** (geändert 2026-11-03, Vorgabe Projektinhaber):
  weder vorne andrücken noch rückwärts an die Wand hinten fahren. Grund: an der Wand drehen die Ketten
  durch, die Encoder laufen weiter, der Stillstand wird nicht erkannt und er hängt sich auf.
  Schrägstand korrigiert die Lenkung beim nächsten Fahren an den Seitenwänden.
  (Verworfen: Andrücken vorne/hinten; umdrehen und vorne andrücken; Minimum des Abstands vorne
  suchen, weil der breite Schallkegel immer den senkrechten Abstand liefert.)
- **Schrägstand aus den Seitenwänden** (entschieden 2026-11-03, statt Ausrichten): Beim Fahren mit zwei
  Wänden (Gang) ändert sich (links − rechts) / 2 pro gefahrenem cm um den Schrägwinkel. Daraus wird per
  Ausgleichsgerade geschätzt, wie schräg er am Kachelende steht (was die Lenkung selbst gedreht hat,
  rechnen die Encoder heraus). Am Kachelende dreht er sich um diesen Winkel auf der Stelle gerade
  (ab `HEADING_FIX_MIN_DEG`, höchstens `HEADING_FIX_MAX_DEG`). Eine oder keine Wand: keine Korrektur.
  Kein Wandkontakt. **Hebel herausgerechnet** (entschieden 2026-11-04): die Seitensensoren sitzen vor der
  Drehmitte, dreht die Lenkung, verschiebt das die Messung sofort um `US_SIDE_AHEAD_CM` · sin(Drehung laut
  Encoder); das wird vor der Ausgleichsgeraden abgezogen. **Wird durch das Gyro ersetzt, sobald es umgesetzt ist** (dann nur noch Rückfall ohne Gyro).
- **Sackgasse: seit 2026-11-11 Rückwärtsfahren, kein Zentrieren mehr** (Vorgabe Projektinhaber): Der Explorer plant aus einer Sackgasse
  immer „B“ (Kosten 1,5 statt zwei Drehungen = 3, die Kachel dahinter ist immer besucht). Das Zentrieren in `read_walls` bei drei Wänden
  (`dead_end`, kostete ca. 2 s je Sackgasse) diente nur dem Wenden und ist entfernt (`centering_plan` und `_center_before_turn` ohne
  `dead_end`, Trace `sackgasse` und Aktion „setzt in der Sackgasse zurück“ gibt es nicht mehr). `read_walls` misst nur noch. Sicherheitsnetz:
  wendet er trotzdem in einer Sackgasse (z.B. „B“ wegen Blau/Zeit teurer), greift das normale Zentrieren vor der Drehung mit dem Rückraum.
  Frühere Lösung (2026-11-10): beim Wenden stießen die hinteren Ecken an (Drehkreis 12,8 cm, Wände 14 cm von der Mitte, nur 1,2 cm Luft; er
  stand mit ca. 4 cm statt 5,75 cm vorne und bis 2,7 cm außermittig), darum setzte er vorher auf Kachelmitte zurück (schräg um
  `DEAD_END_ANGLE_DEG` = 8°, höchstens `DEAD_END_MAX_BACK_CM`, ab `DEAD_END_SIDE_MIN_CM`; größerer Winkel stößt vorne an). Tests
  `DeadEndTest`: kein Zentrieren beim Ankommen, rückwärts heraus (steht auf der Kachel davor ±3 cm, Richtung ±4°), Wenden mit dem normalen
  Zentrieren. Simulation (12 Seeds, 4 Labyrinthe, mit B): Läufe komplett einfach 12, sonderboeden 12, gross 9 (vorher 8), offener_raum 12;
  Sim-Zeit unverändert (die Simulation zentrierte in Sackgassen kaum, der Gewinn von ca. 2 s je Sackgasse zeigt sich nur am echten
  Roboter). Nicht auf dem echten Roboter geprüft.
- **Wandkontakt beim Fahren** (entschieden 2026-11-11, Vorgabe Projektinhaber nach Auswertung der Läufe 15:42–15:46): In 12 von 47
  Fahrten schleifte die Kante an einer Seitenwand (Seitenwert 1,9 cm, Sensor sitzt 2 cm von der Kante nach innen), teils 20 cm lang,
  meist nach einer 90°-Drehung; die Encoder zeigen das nicht (Ketten rutschen durch), und die Lenkung wartete auf zwei passende
  Messungen und lenkte solange auch zur Wand hin. Jetzt zwei Teile: **(a)** Seitenwert <= `STEER_CONTACT_CM` (2,5 cm): diese Seite zählt
  sofort, nur sie bestimmt die Abweichung (Abstand B / 2 wie bei „eine Seite fehlt“, kein D-Anteil), die Lenkänderungs-Begrenzung
  entfällt für diese Messung, und B (`corridor`) wird mit der schleifenden Seite nicht nachgeführt; in der Aufzeichnung steht
  `kontakt` (links/rechts) in den Lenkwerten. **(b)** Bleibt eine Seite über mehr als `STEER_CONTACT_DIST_CM` (10 cm Fahrt nach
  Encoder) ununterbrochen im Kontakt, setzt `forward` um `CONTACT_BACK_CM` (5 cm) zurück, dreht um `CONTACT_ANGLE_DEG` (8°) von der Wand
  weg und **fährt zur Kachelmitte weiter** (nicht als Wand melden); Lenkung, Schrägstand-Schätzung und Stillstandswächter beginnen neu,
  die Strecke läuft weiter (`base`), der Haltepunkt nach Abstand vorne bleibt. Ereignis: Aktion „Schleift links/rechts“ und Rechenwert
  `schleift` in der Aufzeichnung. Höchstens `CONTACT_MAX_TRIES` (2) Versuche je Fahrt, danach wie „Ketten blockiert“ (zurück,
  als Wand melden). **Seit 2026-11-17 mit Stufen, siehe „Rückzug in Stufen“.** Nicht auf dem echten Roboter geprüft; in der Simulation selten ausgelöst (Sensor misst dort kaum unter 2,5 cm).
- **Vor der Drehung zentrieren** (entschieden 2026-11-11, Vorgabe Projektinhaber nach Auswertung der Läufe 15:42–15:46): Vor 15 von 22
  90°-Drehungen hatte eine Ecke höchstens 0,3 cm Luft, danach hatte die nächste Fahrt in 7 von 15 Fällen Wandkontakt. Jetzt prüft
  `RealRobot._turn` vor jeder 90°-Drehung (`_center_before_turn`, Entscheidung in `centering_plan`; Messwerte aus `read_walls`, sonst, z.B.
  bei der 2. Drehung eines Wendens, frisch gemessen): vorne < `TURN_FRONT_MIN_CM` (5,0 = 4,52 + 0,5 Reserve) → gerade zurück auf
  `FRONT_CENTER_CM` (höchstens `DEAD_END_MAX_BACK_CM`); eine Seite < `TURN_SIDE_MIN_CM` (5,5 = 5,02 + 0,5) → schräg
  (`DEAD_END_ANGLE_DEG`) von der Wand weg, nur bis mittig (B/2 bzw. `SIDE_CENTER_CM`, wenn die Gegenseite keine Wand hat). Beide: erst vorne,
  dann seitlich. Nichts, wenn keine Wand unter 20 cm oder kein Echo. **Wichtig:** reicht nur seitlich, fährt er danach den schrägen
  Rückweg wieder vor (sonst steht er bis 11 cm zu weit hinten und nach dem Drehen versetzt: in der Simulation 0/12 Läufe fertig statt 12/12).
  **Vorfahrt sparen geprüft, verworfen** (2026-11-11, Vorgabe Projektinhaber: Rest-Längsversatz merken und in der nächsten Fahrt einrechnen
  bzw. als seitlichen Startversatz der Lenkung): Der schräge Rückweg beträgt 8–12 cm (fast immer über 7), also liegt jeder Versatz weit über
  einer Schwelle von 3 cm: „Vorfahrt nur ab 3 cm“ ändert nichts (Ergebnis identisch zu heute, auch Schwellen 4/5/7 cm). „Nie vorfahren“ mit
  Versatz-Merken (nach der Drehung steht er `Versatz` cm seitlich der Spur, Startversatz in der Lenkung nur ohne Wand wirksam, mit Wand
  misst der Ultraschall ihn ohnehin selbst): Läufe komplett einfach 1/12 (heute 12), sonderboeden 3/12 (12), gross 1/12 (9), offener_raum
  6/12 (12); Seitenfehler am Kachelende 1,5–2,7 cm statt 0,8–1,1, Winkelfehler 3–4° statt 1,1–2,1° (bis 11 cm seitlich neben der Spur
  streift er in Gängen mit nur ca. 4 cm Luft an der Wand). Die Vorfahrt bleibt deshalb wie sie ist.
  Aufzeichnung: Trace `zentriert_vor_drehung`, keine neuen Hardware-Eingänge. Simulation (Drift, Rauschen, Schlupf, Kettenfaktor, 12 Seeds):
  „einfach“ 12/12 (vorher 8), „sonderboeden“ 12/12 (vorher 9), Zentrieren 2–7 mal je Lauf, im Mittel ca. 7 s Sim-Zeit je Lauf. Nicht auf dem echten Roboter geprüft.
- **Rückraum beim Zentrieren, Festfahren vorne, `sticking`-Anteil** (entschieden 2026-11-11, Vorgabe Projektinhaber nach Auswertung der
  Läufe 16:41/16:42): Das Zentrieren vor der zweiten Drehung eines Wendens setzte 12 cm schräg zurück, obwohl hinten die alte Seitenwand
  mit ca. 5 cm Luft stand; die Wand bremst, die Ketten rutschen, die Encoder zählen trotzdem 12 cm, und die Vorfahrt setzte ihn netto
  6–9 cm zu weit vor und schräg (kein Sensor hinten). **(a) Nie blind zurücksetzen:** `RealRobot.rear_free_cm` = freier Raum hinten:
  nach einer Vorwärtsfahrt die gefahrene Strecke (höchstens `TILE_SIZE_CM`, er kam von dort), nach jeder Drehung >= 45° `None`
  (unbekannt), nach Rückwärtsfahren um x cm um x weniger (nicht unter 0). Beim Zentrieren (vor Drehung, `_rear_room`) gilt
  dieser Wert, sonst `TILE_SIZE_CM − WALL_THICKNESS_CM − ROBOT_LENGTH_CM − vorne − REAR_MARGIN_CM` (0,5; z.B. vorne 8,9 → 2,1 cm; vorne
  unbekannt → 0). Die Rückfahrstrecke (gerade und schräg) wird darauf begrenzt, die seitliche Korrektur wird kleiner (Strecke · sin 8°) und
  entfällt unter `DEAD_END_SIDE_MIN_CM`. Trace-Feld `rueckraum` in `zentriert_vor_drehung`. Die Vorfahrt danach ist unverändert.
  **(b) Festfahren vorne:** am Ende von Lauf 2 meldete er die Kachel erreicht, obwohl die Ketten rutschten (Encoder 22 cm, Abstand vorne
  sank nur 9,5 cm). In `forward` werden die Vorne-Messungen mit Wand in Reichweite (dieselben wie für den Haltepunkt) als (Encoderstrecke,
  Abstand) gesammelt; sinkt der Abstand über die letzten `FRONT_STUCK_DIST_CM` (8 cm) um weniger als `FRONT_STUCK_RATIO` (0,5) · Strecke
  (echt ca. 0,87), setzt er um `CONTACT_BACK_CM` zurück (damals ohne Wegdrehen, seit 2026-11-17 dreht er dabei weg, siehe „Rückzug in Stufen“) und fährt weiter. Steigt ein Wert um mehr als
  `STEER_STEADY_CM` (anderes Echo), beginnt das Fenster neu, ebenso nach jedem Zurücksetzen. Zählt mit `sticking` zusammen zu
  `CONTACT_MAX_TRIES`, danach wie „Ketten blockiert“. Aktion „Rutscht vorne“, Trace `rutscht` (erwartet = Encoderstrecke, gemessen =
  Abnahme). **(c) `sticking` robuster:** statt „ununterbrochen <= 2,5 cm“ gilt: seit mehr als `STEER_CONTACT_DIST_CM` beobachtet, und in den
  letzten 10 cm waren mindestens `STEER_CONTACT_SHARE` (0,8) der Messungen der Seite im Kontakt, mindestens 3 (ein Ausreißer setzte
  zweimal bei 8,9 von 10 cm alles zurück). Simulation (Drift, Rauschen, Schlupf, Kettenfaktor, 12 Seeds): „einfach“ 12/12,
  „sonderboeden“ 12/12 (vorher ebenso). Nicht auf dem echten Roboter geprüft.
- **Rückwärtsfahren (`RealRobot.backward`)** (entschieden 2026-11-11, Vorgabe Projektinhaber, Planung/Schnittstelle siehe Erkundungsalgorithmus):
  - **Halt:** Encoder-Strecke `TILE_SIZE_CM`; ist vorne eine Wand in Reichweite, über den **wachsenden Abstand vorne** ins Kachelraster
    (`stop_distance_back`: Mitte bei `FRONT_CENTER_CM` + n · 30, die ca. eine Kachel weiter weg liegt als am Start, bei jeder Messung neu,
    Encoder begrenzt Ausreißer wie vorwärts). Mit Kettenfaktor wie vorwärts (`_straight`, `_eff`). **Kein Farbsensor-Stopp**, kein Zentrieren davor.
  - **Lenkung, Vorzeichen:** Die Ketten bekommen das Vorwärts-Kommando mal −1, `Steering` bekommt Strecke positiv und die Encoder mal −1
    (Modus „encoder“ regelt wie vorwärts); P und D bleiben unverändert (Abweichung nach rechts → Uhrzeigersinn → rückwärts wandert er nach
    links; D dämpft den Winkel). `HeadingEstimate(direction = −1)`: die Seitenabweichung wandert rückwärts um −sin(Schrägwinkel) je cm
    (Drift und Ausgleichsgerade drehen das Vorzeichen), Drehwinkel aus den echten Encodern.
    **Hebel gedreht:** Die Seitensensoren sitzen `US_SIDE_AHEAD_CM` vor der Drehmitte. Vorwärts dämpft das die Lenkung (wirkt wie ein
    D-Anteil), rückwärts wäre es eine Mitkopplung (Eindrehen schiebt den Sensor in die falsche Richtung; Simulation: bis 16° Schrägstand
    am Ende in der offenen Fläche). Darum rechnet `RealRobot._back_side` die Seitenwerte so um, als säßen die Sensoren um dasselbe Stück
    hinter der Drehmitte (−2 · Hebel); `HeadingEstimate.sample` rechnet das für die Schrägstandschätzung zurück.
  - **Schrägstand am Ende:** wie vorwärts aus den Seitenwänden; ohne Schätzung (eine Wand/Raum) dreht er seine eigene Lenkdrehung
    (Encoder) zurück.
  - **Blockiert:** Stillstand (`StallWatch`) → stromlos, zurück zur Startlage (`drive_cm` vorwärts), `MoveStatus.BLOCKED`
    (Wand hinten), `rear_free_cm` = 0. **Festfahren** (`_front_slips` mit Richtung −1: der Abstand vorne wächst um weniger als
    `FRONT_STUCK_RATIO` · Encoderstrecke über `FRONT_STUCK_DIST_CM`): `CONTACT_BACK_CM` vorsetzen, weiter, höchstens `CONTACT_MAX_TRIES`, dann
    BLOCKED. Kein Seitenschleifen-Erkennen (die Sensoren sehen die hinteren Ecken nicht): nur Stillstand.
  - **Rückraum / Zentrieren:** Nach dem Rückwärtsfahren ist `rear_free_cm` unbekannt (None), dafür gibt es `front_free_cm` (= gefahrene
    Strecke, er kam von dort; Drehung ≥ 45°, Vorwärtsfahren löschen es). `_center_before_turn` zentriert damit seitlich auch schräg
    nach VORNE (Trace `zentriert_vor_drehung` mit `vorwärts`), wenn hinten nichts bekannt ist, und fährt danach gerade zurück auf die
    Kachelmitte. Ohne das streifte er in der Simulation nach Rückwärtsfahren an Wänden entlang öfter beim Drehen (offener Raum 12 → 8 von 12).
  - **Aufzeichnung:** Trace `rückwärts` (Start) und `fahrt`/`seite`/`vorne`/`angekommen`/`schräglage` mit `richtung` = −1; die Anzeige
    (`motion.forward_cm` negativ, Aktionstext „fährt rückwärts“) und `tools/replay_run.py` brauchen nichts Neues (keine neuen Hardware-Eingänge).
  - **Nicht auf dem echten Roboter geprüft.** Bekannte Grenze: mit mehr als ca. 6° Schrägstand und über 2 cm Versatz zur nahen Wand
    schwenkt die hintere Ecke an die Wand (ohne Sensor hinten nicht sichtbar), er kann sich dann verkeilen (Stillstand → BLOCKED).
- **Haltepunkt vorne per Median** (entschieden 2026-11-11, Vorgabe Projektinhaber): In `forward`/`backward` setzte jede einzelne Messung vorne den Haltepunkt
  neu; ein Störimpuls (z.B. 3 cm bei 25 cm Fahrt, am 2026-11-10 gab es Impulse mit 2,6-8 cm reihenweise) ergab Halt bei 22 cm, die Fahrt endete sofort
  5 cm zu kurz. Jetzt ist `stop_at` = Median (`stop_median`) der Rasterwerte der letzten `FRONT_STOP_MEDIAN` (3) Vorne-Messungen mit Wand in Reichweite
  (bei 1 oder 2 Werten der Median dieser; Ergänzung von Claude: der Rasterwert aus der Messung vor der Fahrt ist der erste Wert). Die Liste wird nach jedem
  Zurücksetzen (Kontakt/Rutschen) geleert. Trace „vorne“ hat zusätzlich `median`. `_front_slips` bekommt weiter jede Messung. Test `StopMedianTest`.
- **Nach Lack of Progress alte Werte löschen** (entschieden 2026-11-11): `RealRobot.relocated()` setzt `_wall_values`, `rear_free_cm`, `front_free_cm` und
  `_front_fresh` auf None (`blind_streak` bleibt); `main.competition` ruft es nach `robot.clear_interrupt()` im LoP-Zweig auf (`tools/replay_run.py`
  nutzt dieselbe Funktion). Grund: der Roboter wird von Hand umgesetzt, Zentrieren vor der Drehung nutzte sonst Messwerte der alten Kachel. Test `RelocatedTest`.
- **Nachsetzen am Kachelende** (entschieden 2026-11-11): Die Seitensensoren sitzen 7,25 cm vor der Drehmitte, die Halte-Toleranz erlaubt bis 8 cm Überschuss,
  dann messen sie schon die Nachbarkachel. Nach dem Anhalten und Geradedrehen misst `_settle` (nur wenn die letzte Vorne-Messung der Fahrt eine Wand in
  Reichweite hatte, vorwärts und rückwärts) den Abstand vorne; Soll = `FRONT_CENTER_CM` + n · `TILE_SIZE_CM` (`arrival_target`, n >= 0); liegt die Abweichung
  zwischen `ARRIVE_FIX_MIN_CM` (3,0) und `ARRIVE_FIX_MAX_CM` (10,0), fährt er `drive_cm(delta)` (`arrival_fix`) und misst nochmal. Trace `nachgesetzt` (vorne, soll,
  strecke, danach), Aktion „Setzt nach“. Abweichung von der Vorgabe: gemessen wird mit `median_fast` statt `median` (spart eine Messung). Der Wert bleibt in
  `_front_fresh`. Tests `ArrivalFixTest`.
- **Stillstandszeit je Kachel sparen** (entschieden 2026-11-11): **(a)** `_front_fresh` (Abstand vorne vom Kachelende, ungültig sobald sich der Roboter bewegt:
  `_rotate`, `drive_cm`, Beginn von `forward`/`backward`, `reset`, `relocated`) und `_wall_values` (von `read_walls`) werden am Beginn von `forward`/`backward`
  (`_start_values`) statt einer neuen Messung benutzt: vorne aus den Wandwerten bzw. dem frischen Wert, die erste Seitenmessung der Lenkung aus den Wandwerten.
  Trace „vorwärts“/„rückwärts“ hat `vorne_quelle` („wände“/„frisch“/„gemessen“). **(b)** `Ultrasonic.median_fast(side, n)` (auch in `SimUltrasonic` und
  `ReplayUltrasonic`): nach 2 Messungen fertig, wenn beide ein Echo haben und höchstens `STEER_STEADY_CM` auseinanderliegen (Mittel), sonst wie `median`;
  `read_all(n)` nutzt es; `read_walls` misst bei vorhandenem `_front_fresh` nur die Seiten. Nur bestehende Hardware-Eingänge (`measure`), Nachrechnen bleibt 1:1.
  Test `StillTimeTest`, `MedianFastTest`. Sim-Zeit je Lauf: einfach 109 -> 100 s, sonderboeden 232 -> 217 s, offener_raum 116 -> 104 s.
- **D-Anteil per Ausgleichsgerade** (entschieden 2026-11-11): In `Steering._control` ist `slope` jetzt die Steigung der Ausgleichsgeraden (`fit_slope`, kleinste Quadrate)
  über alle Proben im D-Fenster, sobald mindestens 3 Proben da sind und die Spanne >= `STEER_D_WINDOW_CM` / 2 ist, sonst 0 (vorher Differenz erste/letzte Probe,
  bei 0,4 cm Rauschen über 2-4 cm Lenkrauschen bis ca. 35 dps). Fenster, Modusregeln, Slew unverändert. Test `FitSlopeTest`. In der Simulation keine messbare Änderung
  (Läufe und Zeit gleich).
- **Simulation dieser fünf Punkte** (Drift, Rauschen, Schlupf, Kettenfaktor, 12 Seeds, vorher -> nachher): einfach 12/12 -> 12/12, sonderboeden 12/12 -> 12/12,
  offener_raum 12/12 -> 12/12, **gross 9/12 -> 4/12**; Nachsetzungen je Lauf: einfach 0,0, sonderboeden 0,1, offener_raum 0,0, gross 1,2 (von ca. 61-71 Fahrten).
  Mit 60 Seeds gross: 36/60 (vorher) -> 30/60, mit 120 Seeds ca. 61 % -> 47 %; Einzeln abgeschaltet (60 Seeds): ohne Median 32, ohne Nachsetzen 32, ohne beide 33,
  ohne Ausgleichsgerade 30, ohne `median_fast` 27, ohne Wiederverwenden 29: keine einzelne Ursache erkennbar, im Rauschen (Streuung ca. ±4); gross ist ein chaotisches
  Labyrinth (andere Messfolge = anderer Zufall). Nicht auf dem echten Roboter geprüft.
- **Encoder gegen Lesefehler absichern** (entschieden 2026-11-17, Vorgabe Projektinhaber nach dem Lauf 14:12): Der BrickPi3 lieferte bei 106,16 s für die
  rechte Kette einmal 65323 statt ca. 10966; der Fahrcode hielt das für 1486 cm Strecke und meldete „angekommen“ nach 0,05 s, die Position war danach
  eine Kachel falsch. Solche Einzelwerte gab es in 3 von 15 aufgezeichneten Läufen (immer rechts, eine Lesung). `RealRobot._positions()` liest die Encoder
  für den Fahrcode (`forward`, `backward`, `_travelled`, `_rotate`, `drive_cm`) und verwirft einen Sprung über `ENC_JUMP_DEG` (400°) zwischen zwei
  Lesungen: der letzte gute Wert bleibt (Trace `encoder_ausreisser`). Passen `ENC_RESYNC_AFTER` (3) verworfene Lesungen hintereinander zusammen
  (untereinander höchstens `ENC_RESYNC_TOL_DEG` auseinander, z.B. Ketten von Hand bewegt), gilt der neue Wert mit angepasstem Versatz, die gezählte Strecke
  springt nicht. Der Filter selbst macht keine zusätzlichen Uhr-Aufrufe. `poll_sensors` (Anzeige im Stand, nicht aufgezeichnet) liest
  weiter roh und ändert den Zustand des Filters nicht; `reset()` und `relocated()` setzen ihn zurück. Aufzeichnungen mit so einem Lesefehler
  (15:04 am 2026-11-10, 15:44 und 14:12) rechnen sich nicht mehr 1:1 nach, weil der Filter ihn jetzt verwirft. **Alle Aufzeichnungen vor dem 2026-11-17 rechnen sich
  mit dem jetzigen Code nicht mehr nach** (die Fortschrittsprüfung am Fahrtende hält an und misst vor dem Verlassen der Schleife; die Abweichung beginnt in der ersten Fahrt
  mit Wand in Reichweite, geprüft an 14:12): ältere Aufzeichnungen nur mit dem im Kopf genannten Git-Stand nachrechnen. Drei Verteidigungslinien in dieser
  Reihenfolge: Filter, Rutsch-Erkennung in der Fahrschleife, Fortschrittsprüfung am Fahrtende.
- **Fortschrittsprüfung am Fahrtende** (entschieden 2026-11-17): Beim Erreichen des Haltepunkts (Wand vorne in Reichweite, mindestens
  `PROGRESS_MIN_CM` (15) Encoderstrecke) hält er an, misst den Abstand vorne und prüft ihn mit `_front_slips` gegen die Reihe der Messungen der Fahrt (der
  Abstand vor der Fahrt gehört mit in die Reihe): sinkt er um weniger als `FRONT_STUCK_RATIO` mal die Strecke und steigt nicht um mehr als `STEER_STEADY_CM`,
  zählt das wie „Rutscht vorne“ (Trace `kein_fortschritt`), sonst „angekommen“. Ein Anstieg setzt das Fenster zurück (Echo gewechselt), so gibt ein
  Wandende im Schallkegel am Anfang keinen Fehlalarm. Der Messwert wird in `_settle` wiederverwendet, wenn danach nicht gedreht wird (keine
  zusätzliche Messung im Normalfall). Nur `forward`; `backward` bekam nur den Encoder-Filter.
- **Seitenwerte gegen das Kachelraster prüfen** (entschieden 2026-11-17): Ein Seitenwert, der mehr als `STEER_PLAUSIBLE_CM` (6) von jedem Rasterabstand
  (Wand 5,25 + n · 30 cm) abweicht, ist keine Rasterwand (Wandende, freistehende Wand, oder er steht in einem offenen Raum weit neben der Mitte).
  Die Abweichung zum Lenken ist dann auf `STEER_GRID_MAX_CM` (2 cm) begrenzt, also nur schwache Lenkung (vorher bis 14 cm Abweichung und 71 dps in die
  Wand, Lauf 14:12). `Steering.unexpected` zählt solche Messungen, `unerwartet_links/rechts` stehen in den Lenkwerten. **Verwerfen** statt Begrenzen wurde
  getestet und ist **schlechter**: die Simulation hat lange gleichmäßige Wände in 49 cm Abstand (Roboter 14 cm neben der Mitte in einem offenen Raum), mit
  Verwerfen stiegen die Kartenwidersprüche (erzeugte Labyrinthe 1,9 auf 7,3 je Lauf). Im Modus „both“ (zwei nahe Wände) gilt die Begrenzung nicht.
- **Rückzug in Stufen** (entschieden 2026-11-17, Vorgabe Projektinhaber: leichtes Wegdrehen und neu anfahren, nach dem 2. Fehlschlag nochmal probieren):
  Schleift er an einer Seitenwand, rutscht er vorne oder fehlt der Fortschritt am Fahrtende, gibt es bis zu `CONTACT_MAX_TRIES` (2) Rückzüge, also bis zu
  drei Versuche je Fahrt, danach wie bisher „Ketten blockiert“ (zurück, `BLOCKED`; der Explorer trägt eine Wand erst beim 2. `BLOCKED` auf einer bekannt
  offenen Kante ein). **1. Rückzug:** `CONTACT_BACK_CM` (5) zurück und `CONTACT_ANGLE_DEG` (8°) wegdrehen. **2. Rückzug:** erst geradedrehen (zurück in die Richtung vom Fahrtbeginn, sonst fährt er schräg blind zurück), dann ganz zurück zur sicheren Stelle
  (Fahrtbeginn: der Weg ist frei befahren), dort Abstand vorne neu messen (Trace `neu_gemessen`), die Fahrt beginnt von vorn (`base` = 0, die Encodersumme stimmt
  nach rutschenden Ketten nicht mehr), anders wegdrehen. Wie weit zurück, bestimmt `_way_back`: der echte Weg aus der Abnahme des Abstands vorne, wenn eine
  Wand in Reichweite ist und der Wert zur Encoderstrecke passt (sonst Encoderstrecke, höchstens eine Kachel); rutschende Ketten zählen mehr Strecke, als er
  fährt, hinten ist kein Sensor. Dieselbe Berechnung gilt für das endgültige „Blockiert“ (vorher fuhr er die ganze Encoderstrecke zurück, auch hinter den
  Start). **Wegdrehen:** schleift eine Seite, dreht jeder Versuch von dieser Wand weg; ist die Seite unbekannt (Rutschen, kein Fortschritt), zuerst nach
  links (`RETRY_FIRST_TURN` = −1, die rechte Kette driftet nach rechts, solange `MOTOR_TRIM_RIGHT` nicht eingemessen ist; rechts vorne hing er), im 2. Rückzug
  nach rechts. Die Winkel gelten gegen die Richtung beim Fahrtbeginn (`retry_angle`, im 2. Rückzug aus der Linksstellung 16°). **Am Fahrtende** dreht er die
  Rückzugsdrehung zurück, wenn kein Wandbezug den Schrägstand schätzen kann (sonst gilt die Schätzung); ebenso vor dem Zurückfahren bei „Ketten blockiert“ und bei
  Schwarz/Rot erkannt (nach einem Rückzug dieser Fahrt), damit der Explorer nie von einer verdrehten Richtung ausgeht. Trace `schräglage` hat `rueckzug_winkel`. Trace
  `rueckzug` (versuch, grund, zurück, drehung, winkel, voll). Das Rutschen vorne drehte vorher nicht weg, es setzte 5 cm gerade zurück und fuhr dieselbe Linie
  nochmal (im Lauf 14:12 dreimal in drei Sekunden). Nur `forward`.
- **Simulation dieser Änderungen** (2026-11-17, Drift, Rauschen, Schlupf, Kettenfaktor; gespeicherte Labyrinthe 12 Seeds, „gross“ 60 Seeds, dazu 24 erzeugte 8×7-Labyrinthe
  mit freistehenden Wänden, Seed 100-123): einfach, sonderboeden, offener_raum unverändert 12/12 (Zeit +0,2 bis +1,2 s); „gross“ fertig 30/60 → 32/60, erkundet 88,1 →
  90,9 %, Abbrüche 22 → 18, Kartenwidersprüche 12,2 → 15,6 (streut stark: gleich viele Läufe besser wie schlechter, die Labyrinthe sind chaotisch; Zwischenstände 12,7 bis 16,8);
  erzeugte Labyrinthe erkundet 76,9 → 83,6 % (sie werden in 8 Minuten nie fertig), Abbrüche 7 → 4, Widersprüche 5,5 → 1,5, „Rutscht“ 35 → 27. Gemessen nach der letzten Korrektur
  (Zurückdrehen bei allen Ausgängen, Geradedrehen vor dem 2. Rückzug). Der Gewinn kommt aus den Rückzugsstufen (alle Varianten mit ihnen um 83 %), die
  Seitenwert-Begrenzung hält die Widersprüche niedrig. Der Encoder-Filter spielt in der Simulation keine Rolle (kein Lesefehler nachgebildet). **Nicht auf dem echten
  Roboter geprüft.**
- **Wandmuster-Abgleich, BLOCKED ohne Fahrt, Freigabe, Haltepunkt-Sprung** (entschieden 2026-11-18, Vorgabe Projektinhaber: „bau den Rest ein“, nach dem Befund des Laufs 15:13, siehe „Offene Fragen“ (offen.md)):
  - **Abgleich bei jeder Ankunft auf einer besuchten Kachel** (`Explorer._check_tile`): die Wände werden gemessen (`read_walls`, vorne meist gratis aus `_front_fresh`) und mit den bekannten Kanten der
    Karte verglichen. Widersprechen mindestens `LOCATE_MISMATCH` (2) Kanten, sucht `_locate` unter den besuchten Kacheln bis `LOCATE_RADIUS` (2, Manhattan) eine, deren bekannte Kanten (mindestens
    `LOCATE_MIN_EDGES` 2) alle zur Messung passen. **Genau eine** passende Kachel: Position wird dorthin korrigiert („Position korrigiert: A -> B (Wandmuster passt dort)“, `explorer.relocations`, Trace `abgleich`, die
    Kacheln kommen in die Widerspruchsliste), `_forward` gibt False zurück (neu planen). Keine oder mehrere (z.B. gleiche Gänge): Position bleibt, die Messung zählt nur als Stimmen (wie bisher).
    Grund: Fehler der Wegstrecke (Fahrten endeten zu kurz/zu weit) verschieben die angenommene Position um eine Kachel, die Karte passt dann nicht mehr zu den Sensoren. Die Blickrichtung wird als richtig angenommen
    (Drehungen sind genau; mit Gyro später ohnehin). Der Abgleich kostet bei jedem Wiederbesuch eine Seitenmessung.
  - **BLOCKED vor der Fahrt** (`MoveResult.measured` = True: `RealRobot.forward` meldet Wand vorne unter `WALL_THRESHOLD_CM` schon vor dem Losfahren, auch `SimRobot`): zählt **nicht** in `mark_blocked`
    (zwei gleiche Messungen ohne Fahrt sind keine zwei Belege; im Lauf 15:13 trugen sie in 0,24 s die einzige Verbindung als Wand ein). Stattdessen `_check_tile` (frisch messen, Abgleich, ggf. Position
    korrigieren); bleibt die Position, gilt die frische Messung: Kante wird Wand (hart), Eintrag in `explorer.block_walls`. Das Festfahren (Stillstand, BLOCKED ohne `measured`) behält die Regel „erst beim 2. Mal Wand“.
  - **Freigabe statt Abbruch** (`Explorer._relax_map`): findet der Explorer keinen Weg (zu einer Grenzkachel oder zum Start), werden durch BLOCKED gesetzte Wände auf Kanten, über die er schon gefahren ist (`explorer.traversed`),
    einmal je Kante wieder als offen angenommen (`explorer.relaxed`), die Kacheln kommen in `resense`, dann wird neu geplant. Erst wenn das nichts bringt, endet der Lauf wie bisher mit „abgebrochen“.
  - **Haltepunkt-Sprung** (`RealRobot.forward`): wächst der Abstand vorne um mehr als `FRONT_JUMP_CM` (15) gegen die Fahrt (anderes, fernes Echo durch eine Lücke, liegt nicht im Kachelraster), zählen danach Messungen
    über `FRONT_FAR_CM` (45) nicht mehr für den Haltepunkt (`stop_at` bleibt); Messungen darunter (Wand wirklich nah) zählen wie immer. Vorher fiel `stop_at` auf die Toleranzgrenze (22 cm): Fahrten endeten
    8-11 cm zu kurz, die nächste ebenso zu weit. Nur `forward` (nicht `backward`); zurückgesetzt nach jedem Rückzug. Tests `FarEchoTest`.
  - **Simulation** (Kachelweiser `SimRobot`, heimlich zwei Kacheln statt einer bei der n-ten Fahrt): „einfach“ mit Abgleich 5 von 5 Läufen fertig, ohne Abgleich 0 von 5 (abgebrochen), „offener_raum“ und „sonderboeden“ unverändert
    (offener Raum: gleiche Muster, nicht eindeutig). Fahrphysik-Matrix siehe unten. **Nicht auf dem echten Roboter geprüft.** Tests `PositionCheckTest`, `FarEchoTest`.
- **Drift-Ausgleich Kettenfaktor** (entschieden 2026-11-11, Vorgabe Projektinhaber): Die rechte Kette legt pro Encodergrad weniger Weg
  zurück als die linke (ca. 10° nach rechts auf 98,5 cm bei gleichen Encodern). `config.MOTOR_TRIM_RIGHT` (Standard 1,0) ist der
  Faktor für die Drehzahl der rechten Kette (> 1 = rechts schneller). Wirkt **nur beim Geradeausfahren** (`RealRobot.forward` und
  `drive_cm`, über `_straight`), nicht beim Drehen (`_rotate`, `MOTOR_DEG_PER_90` ist so eingemessen). Lenkung: links = Tempo − Korrektur,
  rechts = (Tempo + Korrektur) · Faktor. **Encoder-Umrechnung:** überall beim Geradeausfahren, wo links und rechts verglichen oder gemittelt
  werden, zählt rechts als (r − r0) / Faktor (`_eff`, `_travelled`: Gleichlauf, Lenkung im Modus „encoder“, Strecke, `HeadingEstimate.track`).
  Der Faktor wird zur Laufzeit aus `config` gelesen, steht im Kopf der Aufzeichnung; keine neuen Hardware-Eingänge, Nachrechnen bleibt 1:1.
  **Einmessen:** `python3 -m tools.test_motors drift` (Roboter fährt `DRIFT_TEST_CM` = 100 cm nach Encoder, danach Winkel oder seitlichen
  Versatz s eingeben, θ ≈ atan(2·s/D) bei Versatz): neuer Faktor = alter · (1 + θ_rad · `TRACK_WIDTH_CM` / D) (`TRACK_WIDTH_CM` = 15 cm
  Kettenmitten), Ausgabe als Zeile für `config.py`; Lauf wiederholen, bis er gerade fährt. **Wert noch nicht eingemessen** (Standard 1,0,
  erwartet ca. 1,03–1,045). Die Simulation bildet die Drift mit `DRIFT_BIAS` (4,3 %) nach; Faktor 1/(1 − 0,043) gleicht sie aus
  (Richtungsfehler je Kachel ohne Lenkung 4,98° statt 1,38°). **Messergebnisse aus der Simulation** (ermittelt 2026-11-11, Erkundung
  mit Drift, Rauschen und Schlupf): Läufe komplett „einfach“ 15/24 mit Faktor statt 9/24 ohne, „sonderboeden“ 11/16 statt 1/16;
  ohne Drehfehler (Auslaufen/Schlupf beim Drehen) 21/24 bzw. 16/16. `ExploreTest.test_noise_and_slip` läuft jetzt mit Drift und Faktor.
- **Schneller auf bekannten Strecken** (entschieden 2026-12-01, Vorgabe Projektinhaber): `Explorer._forward` setzt `robot.speed_factor` = `KNOWN_SPEED_FACTOR` (1,3), wenn die Zielkachel schon besucht ist, nicht in `resense` liegt, die Kante nicht verdächtig (`blocked`) ist und es vorwärts geht; sonst 1,0. `RealRobot.forward` fährt mit `DRIVE_SPEED_DPS · Faktor`, der Abschalt-Vorhalt `FORWARD_STOP_LEAD_CM` wächst mit; Rückwärts, Drehen, `drive_cm` bleiben beim normalen Tempo. `KNOWN_SPEED_FACTOR = 1.0` schaltet ab. Planungskosten und Zeitschätzung unverändert (konservativ). Nur bei Gang >= `STEP_TURN_GANG_CM` (27 cm): bei kleinem Gang (Raster 28) verlor die Simulation mit 1,3 die Orientierung (`sonderboeden` 3/4, 30 Widersprüche). Offen: Durchfahren mehrerer bekannter Kacheln ohne Halt. Nicht echt geprüft (Haltegenauigkeit bei höherem Tempo am echten Ultraschall beobachten).
- **Stufendrehung bei kleinem Gang** (entschieden 2026-12-01, Vorgabe Projektinhaber: bei Platten < 27 cm): `STEP_TURN`/`STEP_TURN_GANG_CM` (27, Gang = Raster − Wanddicke)/`STEP_TURN_NUDGE_CM` (1,5). `RealRobot._turn` dreht dann 2 × 45° (Gyro, `snap`) mit 1,5 cm Versatz dazwischen (`_step_nudge`: vor, wenn Wand auf der Gegenseite und vorne frei; zurück, wenn Wand vorne, Gegenseite offen und `rear_free_cm` bekannt; Ecke oder keine Wand: normal). Trace `stufendrehung`, keine neuen Hardware-Eingänge. Simulation: kein messbarer Unterschied, +0–3 s je Lauf. Nicht echt geprüft. Details `docs/drehstrategien.md`.
- **Kurvenfahrt: gebaut, geprüft, wieder entfernt** (2026-12-01, Vorgabe Projektinhaber): Der Bogen mit Radius = Raster passt nicht, die innere vordere Ecke streift den Wandpfosten (Luft −1 cm bei Raster 28–34); Rechnung und Simulationsbefund in `docs/drehstrategien.md`. Der Code steht nur noch im Git-Verlauf (Commit `a35e1e1`).
