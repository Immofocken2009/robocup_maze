# Erkundung und Planung

Erkundungsalgorithmus (Karte, Grenzkacheln, Wegplanung), Zeitschätzung und Heimweg, Wände mit Stimmen. Gehört zu [CLAUDE.md](../../CLAUDE.md) (dort Regeln, Hardware, Struktur, Befehle).

## Erkundungsalgorithmus (freigegeben)

Karte und Grenzkacheln (Frontier) statt Wandfolgen.

- **Karte:** Gitter, Start = (0, 0), Startblickrichtung = „Norden“ (roboterintern).
  Pro Kachel: besucht ja/nein, Bodentyp (normal/schwarz/blau/silber).
  Pro Wand zwischen zwei Kacheln: Wand / offen / unbekannt, einmal pro Kante gespeichert.
- **Start:** Boden und Wände messen, 90° drehen, nochmal messen (kein Sensor hinten).
- **Hauptschleife:**
  1. Grenzkacheln suchen (unbesucht, über offene Wand von besuchter Kachel erreichbar)
  2. keine mehr → zurück zum Start → Ende
  3. günstigsten Weg zur nächsten Grenzkachel planen
  4. Weg abfahren
  5. auf neuer Kachel Boden und Wände messen, eintragen
- **Wegplanung:** Dijkstra über (Kachel, Blickrichtung). Kosten: geradeaus 1,
  90°-Drehung 1, blaue Kachel mit Aufschlag. Wege nur über besuchte Kacheln.
- **Rückwärtsfahren statt Wenden** (entschieden 2026-11-11, Vorgabe Projektinhaber): Zusätzliche Kante „eine Kachel rückwärts“
  (Aktion **"B"**; Blickrichtung bleibt, Position geht entgegen der Blickrichtung) mit Kosten `PLAN_COST_BACKWARD` (1,5; Wenden + vorwärts
  = 3). **Nur auf bereits besuchte Kacheln** (der Farbsensor sitzt vorne: Schwarz/Rot hinter dem Roboter würde nicht erkannt; Sackgassen-
  Rückwege sind immer besucht) und nur über eine bekannt offene Wand. Keine Obergrenze an Kacheln. Blaue Kachel rückwärts: derselbe
  Aufschlag und dieselbe Wartezeit wie vorwärts. Grund: beim Wenden auf der Stelle streifen die Ecken die Wände (nur 1,2 cm Luft), das
  kostete Orientierung; rückwärts spart außerdem ca. 4 s je Sackgasse. Schnittstelle: `RobotInterface.backward()` (gleiches Ergebnis
  wie `forward`; BLOCKED = Wand hinten, der Explorer trägt sie hinten ein und plant neu). Zeitschätzung `MOVE_BACK_TIME_S` (= `MOVE_TIME_S`,
  MESSEN). Kachelweiser `SimRobot.backward()` für die Tests. Die Sackgassen-Zentrierung beim Ankommen
  wurde am 2026-11-11 entfernt (siehe „Sackgasse“ (fahrcode.md) im Abschnitt Echter Roboter).
- **Sonderfälle:**
  - Schwarz: beim Fahren Boden prüfen → stoppen, zurück, als schwarz markieren, nie wieder einplanen
  - Blau: bei jedem Befahren warten (Wartezeit laut aktuellem Regelwerk)
  - Silber: Checkpoint, Kartenstand speichern
  - Widerspruch zur Karte (z.B. Wand, wo „offen“ eingetragen): Karte korrigieren, neu planen
  - Messrauschen: Wände sind Stimmen (siehe „Wände mit Stimmen“), ein einzelner Messfehler kippt nichts
  - Zeitlimit: Heimweg-Zeit laufend schätzen, bei knapper Restzeit zum Start (Exit-Bonus)
  - Position: Kacheln per Encoder zählen, an Wänden korrigieren (Abstand vorne, mittig zwischen Seitenwänden)
- **Lack of Progress:** Der Roboter behält die **ganze Karte** (kein Zurückspringen auf den Checkpoint-Stand).
- **Modus „abgebrochen: …“ statt „fertig“** (2026-11-11, geändert 2026-12-15): Nur wenn der Start am Ende **nicht erreicht** wurde, setzt der Explorer
  `mode` = „abgebrochen: Start nicht erreicht“. Grund in `explorer.stop_reason` („Zeit knapp“ zählt nicht als Abbruch). Sonst „fertig“. Der Text läuft über das normale Feld `mode`
  (Webseite, Aufzeichnung), nichts fragt auf „fertig“ ab.
- **Kein Abbruch bei unerreichbarer Grenzkachel** (2026-12-15, Wunsch Projektinhaber nach Lauf 2026-12-15 14:50, Abbruch nach 181 s von 480 s): Führt auch nach `_relax_map` kein Weg
  zu den Grenzkacheln, werden diese Ziele **übersprungen** (`explorer.skipped`, Trace `ziele_übersprungen`, nicht mehr in `_targets`), die Erkundung geht mit dem Rest weiter
  und endet mit „Alles erkundet“ und dem Heimweg. Vorher hieß das „abgebrochen: keine Grenzkachel erreichbar“. Ursache im Lauf: der Roboter hing an einem Wandende (Ecke), der Ultraschall
  vorne sah dort 9 cm bzw. 60 cm Echo, die Karte bekam eine **Wand, die es nicht gibt** (auf einer Kante, über die er gefahren war) und sperrte damit auch den Heimweg.
- **Gemessene Wand auf befahrener Kante wird freigegeben** (`Explorer._relax_measured`, `RELAX_MEASURED_MAX` = 3 je Kante, Trace `wand_freigegeben`): Gibt es keinen Weg mehr (zu Zielen oder zum Start), gelten
  auch **gemessene** Wände auf Kanten in `explorer.traversed` als Messfehler und werden wieder als offen angenommen (Kachelpaar in `resense`); ist die Wand echt, meldet die nächste Fahrt „blockiert“.
  Die alte Freigabe für „Blockiert“-Wände (einmal je Kante) bleibt davor. Tests `AbortModeTest` und `PositionCheckTest.test_relax_map_*`. Alte Aufzeichnungen, die so endeten,
  rechnen sich am Ende nicht mehr 1:1 nach (das Verhalten ist dort absichtlich anders).
- **Bodentyp besuchter Kacheln wird nicht überschrieben** (2026-11-11): `MazeMap.mark_detected` ändert besuchte Kacheln und Kacheln mit anderem
  bekanntem Typ nicht mehr (gibt False zurück). Der Explorer loggt „Widerspruch: ...“ und zählt `explorer.contradictions` (auch bei „Unerwartete Wand“
  an einer als offen bekannten Kante). **Folge seit 2026-11-11:** beide Nachbarkacheln des Widerspruchs kommen in `explorer.resense`
  und werden beim Wiederbesuch neu gemessen (siehe „Wände mit Stimmen“); sonst kein Abbruch, der Projektinhaber entscheidet später über mehr.
- **„Blockiert“ auf bekannt offener Kante nicht sofort Wand** (2026-11-11, Vorgabe Projektinhaber): Meldet `forward`/`backward` BLOCKED auf einer Kante,
  die als offen bekannt ist und deren Zielkachel besucht ist (er ist dort schon durchgefahren: Verkeilen, zweimal Schleifen), trägt der Explorer
  nicht gleich eine Wand ein, das könnte den einzigen Heimweg abschneiden. `MazeMap.mark_blocked(pos, d)` zählt je Kante (`blocked(pos, d)`);
  erst beim `WALL_AFTER_BLOCKED`-ten (2) Mal wird die Wand eingetragen (Log „Blockiert bei (x,y) nach N, Kante gemieden (1/2)“, beim zweiten
  Mal „Unerwartete Wand“). Bis dahin kostet die Kante in der Planung `PLAN_COST_SUSPECT` (30 s) zusätzlich für „F“, und „B“ darüber ist nicht
  erlaubt. Ein sicheres Befahren löscht den Zähler (`clear_blocked`, Ergänzung von Claude). Unbekannte Kante oder unbesuchte Zielkachel: sofort Wand
  wie bisher. Der Widerspruchszähler steigt bei jedem Mal. Nicht auf dem echten Roboter geprüft.
- **Planungskosten in Sekunden** (2026-11-11, Vorgabe Projektinhaber): Dijkstra rechnet jetzt mit geschätzten Sekunden plus Aufschlag statt mit
  dimensionslosen Zahlen: `PLAN_COST_FORWARD` = `MOVE_TIME_S` (3,5), `PLAN_COST_TURN` = `TURN_TIME_S` + `PLAN_TURN_PENALTY_S` (1,0) = 3,0,
  `PLAN_COST_BACKWARD` = `MOVE_BACK_TIME_S` + `PLAN_BACK_PENALTY_S` (1,5) = 5,0 (Wenden + vorwärts = 9,5, B bleibt deutlich billiger),
  `PLAN_COST_BLUE_REVISIT` 150 s (stark meiden), `PLAN_COST_SUSPECT` 30 s. `estimate_time` bleibt reine Zeit ohne Aufschläge. Der Block „Wegplanung“
  steht in `config.py` jetzt nach „Geschätzte Dauer der Aktionen“. Nicht auf dem echten Roboter geprüft.
- **Zeitschätzung aus dem Lauf lernen, Heimweg-Rechnung** (2026-11-11 Vorgabe Projektinhaber, **überarbeitet 2026-12-02** auf Auftrag „so genau wie möglich, keine Zeit verschwenden“; Konzept und Messung in `plan.md`):
  - **Aktionsarten** (`navigation/pathfinding.action_kinds`): `N` vorwärts auf eine neue Kachel (misst Boden und Wände), `F` auf eine besuchte, `K` auf eine besuchte im schnellen Tempo
    (`Explorer._known_fast`, dieselbe Bedingung wie beim Fahren), `B` rückwärts, `T` 90°-Drehung (mit Zentrieren), blau = `BLUE_WAIT_S` getrennt. `estimate_time(maze, pos, heading, actions, times, is_fast)` nimmt je Art die Zeit.
  - **Lernen** (`TimeModel` in `navigation/pathfinding.py`, `explorer.times`): je Art Anzahl, Mittel, Streuung (Welford) der erfolgreichen Aktionen; Erwartung = `(n · Mittel + TIME_PRIOR_N · Startwert) / (n + TIME_PRIOR_N)`
    (`TIME_PRIOR_N` 2), **kann unter `config` liegen** (vorher `max(config, Mittel)`, nie optimistischer). Startwerte: `N`/`F` = `MOVE_TIME_S`, `K` = `MOVE_TIME_S` minus Fahranteil · (1 − 1/`KNOWN_SPEED_FACTOR`) (`MOVE_MEASURE_S` 0,6 bleibt),
    `B` = `MOVE_BACK_TIME_S`, `T` = `TURN_TIME_S`. Streuung ebenso geschrumpft (`TIME_PRIOR_SIGMA_FRAC` 0,25 · Startwert). **Verlustzeit:** Aktionen ohne Erfolg (blockiert, schwarz erkannt) zählen als Zuschlag je erfolgreicher Fahrt.
  - **Test „reicht die Zeit“** (`Explorer._time_check`/`_enough_time_for`): `jetzt + hin + heim + EXIT_SIGNAL_S + Puffer <= Limit`, **Puffer = `TIME_MARGIN_S` (8 s, Mindestpuffer) + `TIME_SAFETY_Z` (1,64) · σ**, σ² = Summe der Einzelstreuungen² + je Art (Anzahl · σ/√(n + k0))²
    (zufälliger und systematischer Anteil): viele Messungen und kurze Wege geben einen kleinen Puffer. Vorher pauschal 20 s. `EXIT_SIGNAL_S` = `EXIT_LIGHT_S` + 0,5 (6,5 s, vorher 7).
  - **Entscheidungen:** (1) passt das nächste Ziel nicht, prüft `_alternative` die übrigen Grenzkacheln (nach Entfernung, höchstens `TIME_ALT_MAX` 12) und nimmt die passende mit kleinster Summe hin + heim; erst wenn keine passt „Zeit knapp“, heim.
    (2) Nachprüfung unterwegs: im Modus „erkunden“ prüft `_execute` nach jeder Aktion den Rest des Plans (log=False), passt er nicht mehr, bricht der Plan ab („Zeit wird knapp, Plan abgebrochen“), `_explore` entscheidet neu.
    (3) Kein Heimweg vom Ziel bekannt: Hinweg zurück plus Heimweg von jetzt statt „reicht“ (ist auch der unbekannt, „reicht“). Trace `zeit` hat `puffer`, `sigma`, `zuschlag`, `arten`, `gemessen` ({N,F,K,B,T}); neuer Trace `alternative`.
  - **Messung** (Fahrphysik mit Drift, Rauschen, Schlupf, Gyro, 8-Minuten-Limit, erzeugte Labyrinthe 8×7 Seeds 100–123 und 9×8 Seeds 200–211, 36 Läufe, vorher gegen nachher): ungenutzte Zeit am Ende **Median 42 → 23 s** (Mittel 54 → 39 s; der Rest sind Läufe, in denen nichts Erreichbares mehr offen ist, z.B. nur noch die Gefahrenzone),
    besuchte Kacheln 44,7 → 46,6; mit zufälligen Störungen (8 % der Fahrten +6 s) Median 41 → 31 s, 42,6 → 43,5 Kacheln. **Zu spät kommen:** 0 → 1 von 36 (ohne Störungen), 1 → 1 (mit); beide neuen Fälle sind Ereignisse auf dem Heimweg, nicht die Zeitrechnung:
    (a) eine als „normal, besucht“ geführte Kachel ist schwarz (Positionsfehler), der Roboter wiederholt denselben Plan 17-mal bis zum Zeitende (`Widerspruch: black erkannt … besucht: True`; gab es vorher auch, nur anderer Seed), (b) eine Wand auf dem Heimweg wird als blockiert gemeldet (Umweg fehlt). Mindestpuffer 12 s statt 8 s brachte keinen klaren Gewinn
    (zu spät 0 / 2 statt 1 / 1, ungenutzt +1,6 / +2,7 s), darum 8 s. Gespeichert wird nichts über Läufe hinweg. Tests: `TimeModelTest`, `ActionKindsTest` (`tests/test_pathfinding.py`), `TimeLearningTest`, `TimeDecisionTest` (`tests/test_explorer.py`). **Nicht auf dem echten Roboter geprüft** (Startwerte `MOVE_TIME_S`, `TURN_TIME_S` sind weiter nicht eingemessen).
- **Wände mit Stimmen statt einmal für immer** (2026-11-11, Vorgabe Projektinhaber, ersetzt „Wände nur beim ersten Besuch eintragen“): `MazeMap` führt je
  Kante einen Zähler (`vote_wall(pos, d, present)`: Wand +1, offen −1, begrenzt auf ±`WALL_VOTE_HARD` (3)); `wall()` = True bei > 0, False bei < 0; bei Gleichstand (0) bleibt der bisher bekannte Wert (Abweichung von der Vorgabe „None bei 0“: eine Kante, die von beiden
  Seiten widersprüchlich gemessen wird, würde sonst unbekannt und den Weg versperren; unbekannt bleibt nur, was nie gemessen wurde).
  `set_wall` ist die harte Setzung (Zähler ±3: BLOCKED-Wände, Tests). Der Explorer trägt in `_sense_walls` immer alle drei Messungen als Stimmen ein
  (auch bei bekannten Kanten); ein befahrenes `forward`/`backward` OK ist sicher offen (harte Setzung −3 statt nur einer Stimme, Abweichung von der
  Vorgabe: er ist physisch durchgefahren). Eine Gegenstimme gegen eine bekannte Kante zählt als Widerspruch, die zweite kippt sie (Log „Wand bei (x,y) nach N korrigiert: jetzt offen/Wand“).
  **Seit 2026-11-18 misst jeder Wiederbesuch bei der Ankunft die Wände und gleicht sie mit der Karte ab (siehe „Wandmuster-Abgleich“ (fahrcode.md));** vorher nur Kacheln in `explorer.resense` (Menge, kostet ca. 0,7 s je Messung; Widerspruch = Gegenstimme gegen eine bekannte Kante, „Blockiert“
  auf bekannt offener Kante oder Bodentyp-Widerspruch: beide Nachbarkacheln bzw. Kachel und Ziel kommen hinein; `_sense_walls` entfernt die gemessene Kachel);
  nach Lack of Progress kommt die Checkpoint-Kachel hinein und `resume` misst sie neu. Frontier und Planung folgen automatisch. Nicht auf dem echten Roboter geprüft.
- **Hindernisse (Dosen)** (2026-12-07, Vorgabe Projektinhaber: „Strategien einbauen, Dosen vernünftig in Karte und Aufzeichnung“; Plan `plaene/hindernisse_dosen.md`, Schalter `OBSTACLE_ASSIST`): `navigation/obstacles.py` (`Obstacle`: Kachel, Mitte in cm ab Kachelmitte, Radius), `MazeMap.obstacles`/`no_turn`.
  **Entscheidung: eine Hinderniskachel wird nicht befahren und nicht gedreht, kein seitliches Vorbeifahren.** Grund (Simulation): neben einer 6,6-cm-Dose bleiben im 28-cm-Gang 21,4 cm für 19,5 cm Roboter; der Vorbeifahrversuch (Spur versetzen, 15°) endete in wiederholtem Anstoßen und
  verschlechterte alles. Eingetragen wird nur in **noch nie befahrene** Kacheln (`Explorer._add_obstacle`, `_unexplored`): so bleibt jeder befahrene Weg, auch der Heimweg, frei; Kante dorthin „offen“ (keine Wand), keine Wandstimmen und keine Positionskorrektur aus Echos neben ihr (`_near_obstacle`).
  `maze.frontier()` und `plan_path` meiden die Kachel (`not in maze.obstacles`). Gefunden wird eine Dose durch ein verdächtiges Echo vorne beim Wändemessen (`robot.sighting`, Eintrag „echo“) oder nach einem Anstoß (`MoveResult.obstacle`, Eintrag „kontakt“, höchstens ein Anstoß je Dose).
  `robot.unexplored_ahead` und `robot.echo_is_obstacle` setzt der Explorer vor jeder Fahrt bzw. jedem Wändemessen (`_forward`, `_read_walls`, `_obstacle_in_view`). Hängt eine 90°-Drehung (`turn_left/right` geben False zurück), merkt `_turn` die Kachel in `maze.no_turn`, Trace `drehung_gesperrt`; `_retry_turns` erlaubt sie einmal wieder, wenn sonst nichts erreichbar ist.
  **Versucht und verworfen:** (1) seitliches Vorbeifahren (s.o.). (2) Hindernisse nach Zielmangel einmal freigeben (Rückfallebene gegen Fehlalarme): doppelt so viele Anstöße, mehr falsche Wände, in einem Fall nur 1 von 5 wieder daheim. **Anzeige:** `state_msg` (`map.obstacles`, in Kacheln) → Karte im Reiter Roboter, Simulation und Aufzeichnung (`MapCanvas.cans`); Simulation zeigt zusätzlich die echte Lage als Ring. Tests `tests/test_obstacles.py`. **Nicht am echten Roboter geprüft.**
- **Später:** Rampen/Etagen (dritte Koordinate), Opfererkennung
  (pro Wand merken, ob schon abgesucht).
