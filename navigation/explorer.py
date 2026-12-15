"""Erkundungslogik: Karte aufbauen, Grenzkacheln anfahren, rechtzeitig heimfahren."""
from collections import deque
from collections.abc import Callable

import config
from navigation.maze_map import Dir, MazeMap, Pos, TileType, step
from navigation.obstacles import Obstacle, to_map
from navigation.pathfinding import TimeModel, action_kinds, follow, plan_path
from navigation.robot_interface import MoveStatus, RobotInterface

START: Pos = (0, 0)
SIDE_NAMES = {"front": "vorne", "left": "links", "right": "rechts"}


class Explorer:
    def __init__(self, robot: RobotInterface, time_limit_s: float = config.TIME_LIMIT_S,
                 red_mode: str = config.RED_MODE, on_update: Callable[[], None] | None = None,
                 trace: Callable[..., None] | None = None):
        if red_mode not in config.RED_MODES:
            raise ValueError(f"Unbekannter Modus für die Gefahrenzone: {red_mode}")
        self.robot = robot
        self.time_limit_s = time_limit_s
        self.red_mode = red_mode                # zuletzt, meiden, normal
        self.enter_red = red_mode == "normal"   # darf die Gefahrenzone gerade betreten werden?
        self.on_update = on_update or (lambda: None)   # wird nach jeder Änderung aufgerufen (Anzeige)
        self.trace = trace or (lambda what, **values: None)   # jede Entscheidung (Aufzeichnung)

        self.maze = MazeMap()
        self.pos: Pos = START
        self.heading = Dir.N
        self.mode = "bereit"            # bereit, erkunden, heimfahren, Exit-Signal, fertig, abgebrochen: ...
        self.planned: list[Pos] = []    # noch abzufahrende Kacheln des aktuellen Plans
        self.last_checkpoint: Pos | None = None
        self.checkpoint_heading = Dir.N  # Blickrichtung bei der letzten Ankunft am Checkpoint
        self.events: deque[str] = deque(maxlen=50)
        self.stop_reason: str | None = None   # warum die Erkundung vorzeitig endete (None = alles erkundet)
        self.contradictions = 0         # Widersprüche zwischen Karte und Messung (Folge: die betroffenen Kacheln werden beim Wiederbesuch neu gemessen)
        self.times = TimeModel()        # gelernte Dauer je Aktionsart (N, F, K, B, T), Streuung, Verlustzeit; siehe plan.md
        self.resense: set[Pos] = set()  # Kacheln, deren Wände beim nächsten Besuch neu gemessen werden (Widerspruch, Lack of Progress)
        self.turn_retried: set[Pos] = set()    # gesperrte Drehungen, die schon einmal wieder erlaubt wurden
        self.traversed: set[tuple[Pos, Pos]] = set()        # Kanten, über die er gefahren ist (waren sicher offen)
        self.block_walls: list[tuple[Pos, Dir]] = []        # durch „Blockiert“ als Wand eingetragene Kanten (für die Freigabe, wenn kein Weg bleibt)
        self.relaxed: set[tuple[Pos, Pos]] = set()          # schon einmal wieder freigegebene Kanten (je Kante nur einmal)
        self.relaxed_measured: dict[tuple[Pos, Pos], int] = {}   # wie oft eine gemessene Wand auf einer befahrenen Kante freigegeben wurde
        self.skipped: set[Pos] = set()  # Grenzkacheln, zu denen auch nach allem Freigeben kein Weg führt (nicht mehr angestrebt)
        self.relocations = 0            # wie oft die Position über das Wandmuster korrigiert wurde
        # Ausgefallene Ultraschallsensoren: `ignored` = widersprechen der Karte (US_MAP_MISSES mal „offen“ an einer sicheren Wand, während die
        # anderen passen), ihre Messung zählt nicht; `down` = Seiten, die in der letzten Messung unbekannt waren (Roboter meldet den Sensor als
        # ausgefallen oder er ist ignoriert): unbekannte Kanten misst er durch Drehen mit einem anderen Sensor nach (`_fill_unknown`).
        self.ignored: set[str] = set()
        self.down: set[str] = set()
        self._misses: dict[str, int] = {}

    # --- Hauptablauf ----------------------------------------------------------

    def run(self):
        self.mode = "erkunden"
        self._log("Start")
        self._sense_start()
        self._explore()

    def lack_of_progress(self):
        """Lack of Progress: Der Roboter steht jetzt auf dem letzten besuchten Checkpoint, mit der
        Blickrichtung seiner letzten Ankunft dort. Ohne Checkpoint: am Start wie zu Beginn des Laufs.
        Die Karte bleibt erhalten."""
        if self.last_checkpoint is not None:
            self.pos, self.heading = self.last_checkpoint, self.checkpoint_heading
        else:
            self.pos, self.heading = START, Dir.N
        self.planned = []
        self.resense.add(self.pos)      # von Hand hingestellt: Wände hier neu messen
        self.mode = "Lack of Progress"
        self._log(f"Lack of Progress, weiter bei {self.pos}")

    def recover(self):
        """Nach einem unerwarteten Fehler mitten in einer Aktion: Plan verwerfen, die jetzige Kachel beim Weiterfahren neu messen.
        Danach `resume`."""
        self.planned = []
        self.resense.add(self.pos)
        self._log(f"Fehler, weiter bei {self.pos}")

    def resume(self):
        """Nach Lack of Progress (oder `recover`) weiterfahren."""
        self.mode = "erkunden"
        if START not in self.maze.visited:
            self._sense_start()
        elif self.pos in self.resense and self.pos in self.maze.visited:
            self.resense.discard(self.pos)
            self._sense_walls()     # von Hand hingestellt: Wände hier neu messen (Stimmen)
        self._explore()

    def _explore(self):
        self.stop_reason = None
        while True:
            self._fill_unknown()
            targets = self._targets()
            if not targets:
                if self._retry_turns():
                    continue
                if self._red_waiting():
                    self.enter_red = True
                    self._log("Rest erkundet, jetzt die Gefahrenzone")
                    continue
                self._log("Alles erkundet")
                break
            actions = plan_path(self.maze, self.pos, self.heading, targets)
            self.trace("plan", position=self.pos, blick=self.heading.name, ziele=sorted(targets),
                       aktionen="".join(actions) if actions is not None else None)
            if actions is None:
                if self._relax_map():
                    continue
                # Kein Abbruch: diese Ziele überspringen und mit dem Rest weitermachen; zuletzt kommt der Heimweg (`_return_home`)
                self.skipped |= targets
                self.trace("ziele_übersprungen", position=self.pos, ziele=sorted(targets))
                self._log(f"Keine Grenzkachel erreichbar, {len(targets)} Ziel(e) übersprungen: {sorted(targets)}")
                continue
            if not self._enough_time_for(actions):
                actions = self._alternative(targets)    # ein anderes Ziel, das noch hineinpasst (z.B. näher am Start)
                if actions is None:
                    self._log("Zeit wird knapp, fahre heim")
                    self.stop_reason = "Zeit knapp"
                    break
            self._execute(actions)

        self.mode = "heimfahren"
        self._return_home()
        if self.pos == START:
            self.mode = "Exit-Signal"
            self._log(f"Am Start, blinke {config.EXIT_SIGNAL_S:g} s")
            self.robot.signal_exit()
            aborted = self.stop_reason and self.stop_reason != "Zeit knapp"      # „Zeit knapp“ zählt nicht als Abbruch
            self.mode = f"abgebrochen: {self.stop_reason}" if aborted else "fertig"
        else:
            self._log("Start nicht erreicht")
            self.mode = "abgebrochen: Start nicht erreicht" + (f" ({self.stop_reason})" if self.stop_reason else "")
        self.on_update()

    def _sense_start(self):
        """Boden und Wände messen, 90° drehen, nochmal messen (kein Sensor hinten)."""
        self.maze.mark_visited(self.pos, self.robot.read_floor())
        self._sense_walls()
        self.on_update()
        # nicht über `_turn`: die Drehung am Start zählt nicht ins Zeitmodell (und liest keine Uhr, Nachrechnen)
        if self.robot.turn_right() is not False:
            self.heading = self.heading.right()
        self._sense_walls()
        self.on_update()

    def _return_home(self):
        while self.pos != START:
            actions = plan_path(self.maze, self.pos, self.heading, {START})
            if actions is None:
                if self._relax_map():
                    continue
                self._log("Kein Weg zum Start bekannt")
                return
            self._execute(actions)

    def _targets(self) -> set[Pos]:
        """Grenzkacheln, die gerade angefahren werden dürfen."""
        frontier = self.maze.frontier() - self.skipped
        if not self.enter_red:
            frontier = {p for p in frontier if self.maze.kind(p) is not TileType.RED}
        return frontier

    def _red_waiting(self) -> bool:
        """Modus 'zuletzt': Gibt es eine erkannte, noch nicht betretene Gefahrenzone?"""
        return (self.red_mode == "zuletzt" and not self.enter_red
                and any(self.maze.kind(p) is TileType.RED for p in self.maze.frontier()))

    # --- Fahren ---------------------------------------------------------------

    def _execute(self, actions: list[str]):
        """Aktionen abfahren. Bricht ab, wenn eine neue Kachel erreicht wurde
        oder etwas Unerwartetes passiert (dann wird neu geplant)."""
        states = follow(self.pos, self.heading, actions)
        i = 0
        while i < len(actions):
            action = actions[i]
            self.planned = _tiles_ahead(states[i:])
            self.on_update()
            if action in ("L", "R"):
                if not self._turn(action):
                    break
            elif not self._forward(backward=action == "B"):
                break
            i += 1
            if self.mode == "erkunden" and i < len(actions) and not self._enough_time_for(actions[i:], log=False):
                self._log("Zeit wird knapp, Plan abgebrochen")    # `_explore` entscheidet neu (anderes Ziel oder heim)
                break
        self.planned = []
        self.on_update()

    def _turn(self, action: str) -> bool:
        """90° drehen ("L" oder "R") und die Blickrichtung nachführen. False = er hing fest und schaut wieder wie vorher."""
        left = action == "L"
        t0 = self.robot.time()
        turn = self.robot.turn_left if left else self.robot.turn_right
        if turn() is False:
            self.times.add_loss(self.robot.time() - t0)
            self.maze.no_turn.add(self.pos)
            self.trace("drehung_gesperrt", position=self.pos, blick=self.heading.name)
            self._log(f"Drehung bei {self.pos} hing fest: hier nicht mehr drehen")
            return False
        self._measured("T", t0)
        self.heading = self.heading.left() if left else self.heading.right()
        return True

    def _fill_unknown(self):
        """Ein Ultraschallsensor gilt als ausgefallen (oder widerspricht der Karte): Kanten der jetzigen Kachel, die deshalb unbekannt sind,
        mit einem funktionierenden Sensor nachmessen. Er dreht sich so, dass möglichst viele unbekannte Kanten vor einem funktionierenden Sensor
        liegen (bei Gleichstand die kürzere Drehung), misst und wiederholt das, bis nichts mehr zu holen ist. Nur wenn die Zeit für die Drehung
        und den Heimweg reicht."""
        for _ in range(3):
            if not self.down or self.pos not in self.maze.visited:
                return
            unknown = {d for d in Dir if self.maze.wall(self.pos, d) is None}
            turn = self._measure_turn(unknown)
            if not turn or not self._enough_time_for(turn):
                return
            self.trace("nachmessen", position=self.pos, blick=self.heading.name, unbekannt=sorted(d.name for d in unknown),
                       drehung="".join(turn), ausgefallen=sorted(self.down))
            self._log(f"Ultraschall {', '.join(SIDE_NAMES[s] for s in sorted(self.down))} ausgefallen: "
                      f"{'/'.join(sorted(d.name for d in unknown))} bei {self.pos} mit anderem Sensor nachmessen")
            if not all(self._turn(action) for action in turn):
                return
            self._sense_walls()
            self.on_update()

    def _measure_turn(self, unknown: set[Dir]) -> list[str] | None:
        """Drehung ("R", "L" oder "RR"), nach der funktionierende Sensoren die meisten unbekannten Kanten sehen. None = keine hilft."""
        working = [side for side in SIDE_NAMES if side not in self.down]
        best, best_seen = None, 0
        for turn in (["R"], ["L"], ["R", "R"]):
            heading = self.heading
            for action in turn:
                heading = heading.left() if action == "L" else heading.right()
            faces = {"front": heading, "left": heading.left(), "right": heading.right()}
            seen = len({faces[side] for side in working} & unknown)
            if seen > best_seen:
                best, best_seen = turn, seen
        return best

    def _known_fast(self, pos: Pos, way: Dir) -> bool:
        """Fährt er von `pos` in Richtung `way` vorwärts im schnellen Tempo? Ziel schon besucht, nicht neu zu messen, Kante nicht verdächtig, Gang breit genug.
        (Ein Ort für die Fahrt und für die Zeitschätzung.)"""
        target = step(pos, way)
        return (config.KNOWN_SPEED_FACTOR > 1.0 and config.TILE_SIZE_CM - config.WALL_THICKNESS_CM >= config.STEP_TURN_GANG_CM
                and target in self.maze.visited
                and target not in self.resense and pos not in self.resense and not self.maze.blocked(pos, way))

    def _forward(self, backward: bool = False) -> bool:
        """Eine Kachel vorwärts, bei backward rückwärts (Blickrichtung bleibt, nur auf besuchte Kacheln geplant).
        True = Plan weiter abfahren. Die Zeit einer Aktion ohne Erfolg (blockiert, schwarz erkannt) zählt als Verlustzeit des Zeitmodells."""
        t0 = self.robot.time()
        self._move_ok = False
        try:
            return self._forward_step(backward, t0)
        finally:
            if not self._move_ok:
                self.times.add_loss(self.robot.time() - t0)

    def _forward_step(self, backward: bool, t0: float) -> bool:
        way = self.heading.back() if backward else self.heading
        target = step(self.pos, way)
        avoid = {TileType.BLACK} if self.enter_red else {TileType.BLACK, TileType.RED}
        known = not backward and self._known_fast(self.pos, way)
        self.robot.speed_factor = config.KNOWN_SPEED_FACTOR if known else 1.0     # bekannte Strecke: schneller (die Ziel-Kachel ist befahren)
        self.robot.unexplored_ahead = not backward and self._unexplored(target)
        self.robot.echo_is_obstacle = self._obstacle_in_view()
        result = self.robot.backward() if backward else self.robot.forward(avoid)
        self.trace("ergebnis", ziel=target, status=result.status.name,
                   boden=result.floor.value if result.floor else None, **({"rückwärts": True} if backward else {}))

        if result.status is MoveStatus.BLOCKED and result.obstacle is not None and self._add_obstacle(way, result.obstacle, "kontakt"):
            return False
        if result.status is MoveStatus.BLOCKED:
            known_open = self.maze.wall(self.pos, way) is False
            if known_open:
                self._contradiction(self.pos, target)   # Karte sagte „offen“
            where = f"{'hinten ' if backward else ''}bei {self.pos}"
            if result.measured:
                # Wand vorne schon vor der Fahrt gemessen (nicht festgefahren): eine zweite Fahrt liefert dieselbe Messung, also nicht zählen.
                # Stattdessen frisch messen und das Wandmuster mit der Karte abgleichen: stimmt es nicht, ist die Position falsch.
                if known_open:
                    self._log(f"Wand gemessen bei {self.pos} nach {way.name}, Karte sagte offen")
                if self._check_tile():
                    self._arrived()             # korrigierte Kachel kann blau oder Checkpoint sein
                    return False
            # Bekannt offene Kante, Zielkachel besucht (er ist dort schon durchgefahren): erst beim zweiten Mal Wand,
            # sonst könnte ein einmaliges Verkeilen den einzigen Heimweg abschneiden.
            elif known_open and target in self.maze.visited and not self.maze.mark_blocked(self.pos, way):
                self._log(f"Blockiert {where} nach {way.name}, Kante gemieden "
                          f"({self.maze.blocked(self.pos, way)}/{config.WALL_AFTER_BLOCKED})")
                return False
            self.maze.set_wall(self.pos, way, True)
            self.block_walls.append((self.pos, way))
            self._log(f"Unerwartete Wand {where}, plane neu")
            return False
        if result.status is MoveStatus.AVOIDED:
            if not self.maze.mark_detected(target, result.floor):
                self._contradiction(self.pos, target)
                self._log(f"Widerspruch: {result.floor.value} erkannt bei {target}, "
                          f"Karte sagt {self.maze.kind(target).value} (besucht: {target in self.maze.visited})")
            what = "Schwarze Kachel" if result.floor is TileType.BLACK else "Gefahrenzone"
            self._log(f"{what} bei {target}, zurück")
            return False

        self.maze.set_wall(self.pos, way, False)    # befahren = sicher offen (harte Setzung)
        self.maze.clear_blocked(self.pos, way)
        self.traversed.add(self.maze.edge(self.pos, way))
        self.pos = target
        is_new = target not in self.maze.visited
        kind = "B" if backward else "N" if is_new else "K" if known else "F"     # Aktionsart für das Zeitmodell
        if is_new:
            floor = result.floor or self.robot.read_floor()
            self.maze.mark_visited(target, floor)
            self._sense_walls()
            if floor is TileType.SILVER:
                self._log(f"Checkpoint bei {target}")
        elif self._check_tile():
            self._measure_move(kind, t0)
            self._arrived()                     # auf der korrigierten Kachel (kann blau oder Checkpoint sein)
            return False                        # Position über das Wandmuster korrigiert: neu planen
        self._measure_move(kind, t0)            # ohne das Blau-Warten (die Schätzung rechnet es getrennt)
        self._arrived()
        return not is_new

    def _arrived(self):
        """Angekommen auf self.pos (auch nach einer Positionskorrektur): Checkpoint merken, auf Blau warten."""
        kind = self.maze.kind(self.pos)
        if kind is TileType.SILVER:
            self.last_checkpoint = self.pos
            self.checkpoint_heading = self.heading
        elif kind is TileType.BLUE:
            self._log(f"Blaue Kachel bei {self.pos}, warte {config.BLUE_WAIT_S:g} s")
            self.robot.wait(config.BLUE_WAIT_S)

    # --- Hilfsfunktionen ------------------------------------------------------

    def _sides(self) -> dict[str, Dir]:
        return {"front": self.heading, "left": self.heading.left(), "right": self.heading.right()}

    def _mismatches(self, pos: Pos, measured: dict[str, bool | None]) -> tuple[int, int]:
        """(Widersprüche, bekannte Kanten) zwischen der Messung und der Karte an `pos` (nur Kanten mit bekanntem Wert und gemessene
        Seiten zählen; None = Sensor ausgefallen)."""
        known = bad = 0
        for side, d in self._sides().items():
            value = self.maze.wall(pos, d)
            if value is not None and measured.get(side) is not None:
                known += 1
                bad += value != measured[side]
        return bad, known

    def _locate(self, measured: dict[str, bool | None]) -> Pos | None:
        """Besuchte Kachel in der Nähe (höchstens LOCATE_RADIUS Kacheln entfernt), deren bekannte Wände alle zur Messung passen
        (mindestens LOCATE_MIN_EDGES bekannte Kanten). Mehrere passende Kacheln (z.B. gleiche Gänge) oder keine: None."""
        found = []
        for cand in self.maze.visited:
            dist = abs(cand[0] - self.pos[0]) + abs(cand[1] - self.pos[1])
            if cand == self.pos or dist > config.LOCATE_RADIUS:
                continue
            bad, known = self._mismatches(cand, measured)
            if bad == 0 and known >= config.LOCATE_MIN_EDGES:
                found.append(cand)
        return found[0] if len(found) == 1 else None

    def _check_tile(self) -> bool:
        """Wände der aktuellen Kachel messen und mit der Karte abgleichen. Widersprechen mindestens LOCATE_MISMATCH bekannte Kanten
        und passt das Muster zu genau einer besuchten Nachbarkachel, war die Position falsch (Fehler der Wegstrecke): Position
        korrigieren. Sonst die Messung als Stimmen eintragen. True = Position korrigiert (neu planen)."""
        measured = self._read_walls()
        bad, known = self._mismatches(self.pos, measured)
        cand = None
        if bad >= config.LOCATE_MISMATCH and not self._near_obstacle():     # Echos von Hindernissen sind keine Wände
            cand = self._locate(measured)
            self.trace("abgleich", position=self.pos, blick=self.heading.name, gemessen=measured, widersprueche=bad, bekannt=known,
                       passt=cand)
            if cand is not None:
                old, self.pos = self.pos, cand
                self.relocations += 1
                self._contradiction(old, cand)
                self._log(f"Position korrigiert: {old} -> {cand} (Wandmuster passt dort)")
        self._sense_walls(measured)
        return cand is not None

    def _relax_map(self) -> bool:
        """Kein Weg mehr: durch „Blockiert“ gesetzte Wände auf Kanten, über die er schon gefahren ist, wieder als offen annehmen
        (einmal je Kante) und die Kacheln neu messen. True = etwas freigegeben (neu planen)."""
        freed = False
        for pos, d in self.block_walls:
            edge = self.maze.edge(pos, d)
            if edge in self.traversed and edge not in self.relaxed:
                self.relaxed.add(edge)
                self.maze.set_wall(pos, d, False)
                self.maze.clear_blocked(pos, d)
                self.resense.update(edge)
                self._log(f"Kein Weg: Wand bei {pos} nach {d.name} wieder als offen angenommen (er ist dort gefahren)")
                freed = True
        return freed or self._relax_measured() or self._retry_turns()

    def _relax_measured(self) -> bool:
        """Noch immer kein Weg: auch gemessene Wände auf Kanten, über die er gefahren ist, wieder als offen annehmen. Darüber ist er gefahren,
        die Wand ist also fast sicher ein Messfehler oder die Position war verschoben (Lauf 2026-12-15: nach dem Festfahren sperrte eine solche
        Wand den einzigen Heimweg und der Lauf endete nach 181 s von 480 s). Je Kante höchstens RELAX_MEASURED_MAX-mal, die Kacheln werden neu
        gemessen; ist die Wand echt, meldet die Fahrt „blockiert“. True = etwas freigegeben (neu planen)."""
        freed = False
        for edge in sorted(self.traversed):
            a, b = edge
            way = next((d for d in Dir if step(a, d) == b), None)
            if (way is None or self.maze.wall(a, way) is not True
                    or self.relaxed_measured.get(edge, 0) >= config.RELAX_MEASURED_MAX):
                continue
            self.relaxed_measured[edge] = self.relaxed_measured.get(edge, 0) + 1
            self.maze.set_wall(a, way, False)
            self.maze.clear_blocked(a, way)
            self.resense.update(edge)
            self.trace("wand_freigegeben", kante=[list(a), list(b)], nummer=self.relaxed_measured[edge])
            self._log(f"Kein Weg: gemessene Wand bei {a} nach {way.name} wieder als offen angenommen (er ist dort gefahren, "
                      f"{self.relaxed_measured[edge]}/{config.RELAX_MEASURED_MAX})")
            freed = True
        return freed

    def _read_walls(self) -> dict[str, bool | None]:
        """Wände messen. None = unbekannt: der Roboter meldet den Sensor als ausgefallen (lange kein Echo) oder der Sensor widerspricht
        der Karte (`_trusted`). Merkt sich in `down`, welche Seiten unbekannt waren."""
        self.robot.unexplored_ahead = self._unexplored(step(self.pos, self.heading))
        measured = self._trusted(self.robot.read_walls())
        if self.robot.sighting is not None:
            seen, self.robot.sighting = self.robot.sighting, None
            self._add_obstacle(self.heading, seen, "echo")
        self.down = {side for side, value in measured.items() if value is None}
        return measured

    def _trusted(self, raw: dict[str, bool | None]) -> dict[str, bool | None]:
        """Messung gegen die Karte prüfen, je Sensor: meldet er „offen“, wo die Karte eine sichere Wand kennt (mindestens WALL_VOTE_HARD − 1
        Stimmen, nicht durch „Blockiert“ gesetzt), während alle anderen Sensoren mit bekannter Kante zur Karte passen (die Position stimmt also),
        zählt das als Widerspruch dieses Sensors. US_MAP_MISSES Widersprüche hintereinander: der Sensor wird ignoriert (Seite None), bis er wieder
        eine Wand meldet, wo die Karte eine sichere kennt. Eine passende Messung setzt die Zählung zurück."""
        sides = self._sides()
        known = {side: self.maze.wall(self.pos, d) for side, d in sides.items()}
        blocked = {self.maze.edge(p, d) for p, d in self.block_walls}
        for side, value in raw.items():
            if value is None:
                continue
            d = sides[side]
            sure = (self.maze.votes(self.pos, d) >= config.WALL_VOTE_HARD - 1
                    and self.maze.edge(self.pos, d) not in blocked)
            if side in self.ignored:
                if value and sure:
                    self.ignored.discard(side)
                    self._misses[side] = 0
                    self.trace("sensor_zurück", seite=side, position=self.pos, blick=self.heading.name)
                    self._log(f"Ultraschall {SIDE_NAMES[side]} passt wieder zur Karte, zählt wieder")
                continue
            if known[side] is None:
                continue
            others = [(known[o], v) for o, v in raw.items()
                      if o != side and v is not None and o not in self.ignored and known[o] is not None]
            if not value and sure and others and all(k == v for k, v in others):
                self._misses[side] = self._misses.get(side, 0) + 1
                self.trace("sensor_widerspruch", seite=side, position=self.pos, blick=self.heading.name, folge=self._misses[side])
                if self._misses[side] >= config.US_MAP_MISSES:
                    self.ignored.add(side)
                    self._log(f"Ultraschall {SIDE_NAMES[side]} meldet {self._misses[side]}× offen an sicheren Wänden, wird ignoriert")
            elif value == known[side]:
                self._misses[side] = 0
        return {side: None if side in self.ignored else value for side, value in raw.items()}

    def _sense_walls(self, measured: dict[str, bool | None] | None = None):
        """Jede Messung ist eine Stimme für die Kante (Wand +1, offen -1, auch bei schon bekannten Kanten): ein einzelner
        Messfehler kippt nichts, wiederholte Gegenstimmen korrigieren die Karte. Unbekannte Seiten (None, Sensor ausgefallen) zählen nicht."""
        sides = self._sides()
        for side, present in (measured or self._read_walls()).items():
            if present is None:
                continue
            d = sides[side]
            if step(self.pos, d) in self.maze.obstacles:
                continue                        # das Echo kann vom Hindernis stammen
            if self.maze.wall(self.pos, d) not in (None, present):
                self._contradiction(self.pos, step(self.pos, d))
            self._vote(self.pos, d, present)
        self.resense.discard(self.pos)          # hier gerade gemessen (die Gegenkachel eines Widerspruchs bleibt vorgemerkt)

    # --- Hindernisse ------------------------------------------------------------

    def _obstacle_in_view(self) -> bool:
        """Steht in Blickrichtung (bis zwei Kacheln, ohne Wand dazwischen) ein bekanntes Hindernis?"""
        if not self.maze.obstacles:
            return False
        pos = self.pos
        for _ in range(2):
            if self.maze.wall(pos, self.heading):
                return False
            pos = step(pos, self.heading)
            if pos in self.maze.obstacles:
                return True
        return False

    def _unexplored(self, tile: Pos) -> bool:
        return tile not in self.maze.visited and tile not in self.maze.obstacles

    def _add_obstacle(self, way: Dir, seen, source: str) -> bool:
        """Gemessenes Hindernis in die Karte eintragen. False = es liegt in der eigenen Kachel oder die Kachel voraus ist schon befahren:
        dann gilt die alte Behandlung (Wand auf der Kante)."""
        tile = step(self.pos, way)
        if seen.along <= config.TILE_SIZE_CM / 2 or not self._unexplored(tile):
            return False
        dx, dy = to_map(seen.lateral, seen.along - config.TILE_SIZE_CM, way)
        self.maze.obstacles[tile] = Obstacle(tile, dx, dy, seen.r, source)
        self.maze.set_wall(self.pos, way, False)        # ein Hindernis ist keine Wand
        side = "rechts" if seen.lateral > 0 else "links"
        self.trace("hindernis_karte", kachel=tile, dx=dx, dy=dy, radius=seen.r, quelle=source)
        self._log(f"Hindernis in {tile} ({side}): meide die Kachel")
        return True

    def _near_obstacle(self) -> bool:
        return bool(self.maze.obstacles) and any(p in self.maze.obstacles for p in [self.pos] + [step(self.pos, d) for d in Dir])

    def _retry_turns(self) -> bool:
        """Sonst bliebe etwas unerreichbar: gesperrte Drehungen noch einmal erlauben (je Kachel nur einmal)."""
        again = self.maze.no_turn - self.turn_retried
        if not again:
            return False
        self.turn_retried |= again
        self.maze.no_turn -= again
        self._log("Gesperrte Drehungen noch einmal versuchen")
        return True

    def _contradiction(self, a: Pos, b: Pos):
        """Karte und Messung widersprechen sich: zählen, beide Kacheln beim nächsten Besuch neu messen."""
        self.contradictions += 1
        self.resense.update((a, b))

    def _vote(self, pos: Pos, d: Dir, present: bool):
        if self.maze.vote_wall(pos, d, present):
            self._log(f"Wand bei {pos} nach {d.name} korrigiert: jetzt {'Wand' if present else 'offen'}")

    def _measured(self, kind: str, t0: float):
        """Dauer einer erfolgreichen Aktion in das Zeitmodell (Aktionsart `kind`: N, F, K, B, T)."""
        self.times.add(kind, self.robot.time() - t0)

    def _measure_move(self, kind: str, t0: float):
        self._move_ok = True
        self._measured(kind, t0)

    def _times(self) -> dict[str, float]:
        """Erwartete Dauer je Art für die Schätzung (aus dem Lauf gelernt, zum Startwert aus config geschrumpft)."""
        return self.times.means()

    def _measured_means(self) -> dict[str, float | None]:
        return self.times.measured()

    def _time_check(self, actions: list[str]) -> dict | None:
        """Rechnung für „reicht die Zeit?“: zur Grenzkachel (`actions`), von dort heim, Exit-Signal, Puffer. None = vom Ziel ist kein Heimweg bekannt
        (dann: Hinweg zurück und Heimweg von hier, ist auch der unbekannt: keine Rechnung möglich).
        Puffer = Mindestpuffer + z · Streuung (`TimeModel.estimate`): wächst mit der Unsicherheit der gelernten Zeiten und der Länge des Wegs."""
        end_pos, end_heading = follow(self.pos, self.heading, actions)[-1]
        home = plan_path(self.maze, end_pos, end_heading, {START})
        there_kinds = action_kinds(self.maze, self.pos, self.heading, actions, self._known_fast)
        if home is not None:
            back_kinds = action_kinds(self.maze, end_pos, end_heading, home, self._known_fast)
        else:
            # kein Heimweg vom Ziel bekannt: den Hinweg zurück rechnen (so wie er gekommen ist) und den Heimweg von jetzt
            here = plan_path(self.maze, self.pos, self.heading, {START})
            if here is None:
                return None
            home = here
            back_kinds = [k for k in there_kinds if k != "W"] + action_kinds(self.maze, self.pos, self.heading, here, self._known_fast)
        there, sigma_there, loss_there = self.times.estimate(there_kinds)
        back, sigma_back, loss_back = self.times.estimate(back_kinds)
        _, sigma, _ = self.times.estimate(there_kinds + back_kinds)
        now = self.robot.time()
        reserve = config.TIME_MARGIN_S + config.TIME_SAFETY_Z * sigma
        return {"jetzt": now, "hin": there, "heimweg": "".join(home), "heim": back, "exit": config.EXIT_SIGNAL_S, "puffer": reserve,
                "sigma": sigma, "zuschlag": loss_there + loss_back, "grenze": self.time_limit_s,
                "reicht": now + there + back + config.EXIT_SIGNAL_S + reserve <= self.time_limit_s,
                "arten": {k: round(v, 2) for k, v in self.times.means().items()}, "gemessen": self._measured_means()}

    def _enough_time_for(self, actions: list[str], log: bool = True) -> bool:
        """Reicht die Zeit, um zur Grenzkachel, von dort heim und für das Exit-Signal? (`log`: Rechnung in die Aufzeichnung)"""
        check = self._time_check(actions)
        if check is None:
            if log:
                self.trace("zeit", heimweg=None, reicht=True)
            return True
        if log:
            self.trace("zeit", **check)
        return check["reicht"]

    def _alternative(self, targets: set[Pos]) -> list[str] | None:
        """Das nächste Ziel passt zeitlich nicht mehr: andere Grenzkacheln einzeln prüfen (nach Entfernung, höchstens TIME_ALT_MAX). Gewählt wird das,
        das noch hineinpasst und die kleinste Summe aus Hin- und Heimweg hat. None = keines passt, dann geht es heim."""
        best, best_total = None, float("inf")
        ordered = sorted(targets, key=lambda t: abs(t[0] - self.pos[0]) + abs(t[1] - self.pos[1]))[:config.TIME_ALT_MAX]
        for target in ordered:
            actions = plan_path(self.maze, self.pos, self.heading, {target})
            if actions is None:
                continue
            check = self._time_check(actions)
            if check is None or not check["reicht"]:
                continue
            if check["hin"] + check["heim"] < best_total:
                best, best_total = actions, check["hin"] + check["heim"]
        self.trace("alternative", position=self.pos, geprueft=len(ordered), aktionen="".join(best) if best else None,
                   summe=best_total if best else None)
        if best:
            self._log("Zeit wird knapp: nähere Grenzkachel statt der nächsten")
        return best

    def _log(self, text: str):
        self.events.append(f"{_clock(self.robot.time())}  {text}")
        self.on_update()


def _clock(seconds: float) -> str:
    return f"{int(seconds) // 60}:{int(seconds) % 60:02d}"


def _tiles_ahead(states: list[tuple[Pos, Dir]]) -> list[Pos]:
    tiles = []
    for pos, _ in states:
        if not tiles or tiles[-1] != pos:
            tiles.append(pos)
    return tiles
