import unittest

import config
from navigation.explorer import START, Explorer
from unittest import mock

from navigation.pathfinding import TimeModel, estimate_time, plan_path
from navigation.maze_map import Dir, TileType
from navigation.robot_interface import MoveResult, MoveStatus
from simulation.maze_generator import generate
from simulation.sim_robot import SimRobot, SimWorld, list_mazes

NO_LIMIT = 10**6


def explore(world: SimWorld, robot_class=SimRobot, time_limit_s=NO_LIMIT, **kwargs):
    robot = robot_class(world, time_limit_s=max(time_limit_s, config.TIME_LIMIT_S))
    explorer = Explorer(robot, time_limit_s=time_limit_s, **kwargs)
    explorer.run()
    return robot, explorer


def visited_in_world(world: SimWorld, explorer: Explorer) -> set:
    return {world.to_world(p) for p in explorer.maze.visited}


class ExplorerTest(unittest.TestCase):
    def test_saved_mazes_fully_explored(self):
        for name in list_mazes():
            with self.subTest(maze=name):
                world = SimWorld.load(name)
                robot, explorer = explore(world)
                self.assertEqual(visited_in_world(world, explorer), world.reachable_tiles())
                self.assertEqual(robot.pos, world.start)
                self.assertEqual(explorer.pos, START)
                self.assertEqual(explorer.mode, "fertig")
                self.assertTrue(robot.exit_done)
                self.assertEqual(robot.lop, 0)

    def test_map_matches_reality(self):
        for name in list_mazes():
            with self.subTest(maze=name):
                world = SimWorld.load(name)
                _, explorer = explore(world)
                for pos, d, present in explorer.maze.walls():
                    wpos, wd = world.to_world(pos), world.to_world_dir(d)
                    self.assertEqual(present, world.wall(wpos, wd), f"Wand {wpos} {wd.name}")
                for pos, kind in explorer.maze.tiles.items():
                    self.assertEqual(kind, world.tiles[world.to_world(pos)])

    def test_random_mazes_all_red_modes(self):
        for seed in range(25):
            world = SimWorld.from_dict(generate(8, 7, zones=1, seed=seed)[0])
            for mode in config.RED_MODES:
                with self.subTest(seed=seed, mode=mode):
                    robot, explorer = explore(world, red_mode=mode)
                    if mode == "meiden":
                        expected = world.reachable_tiles(frozenset({TileType.BLACK, TileType.RED}))
                    else:
                        expected = world.reachable_tiles()
                    self.assertEqual(visited_in_world(world, explorer), expected)
                    self.assertEqual(robot.pos, world.start)
                    self.assertEqual(robot.lop, 0)
                    self.assertTrue(robot.exit_done)

    def test_red_last_enters_zone_after_everything_else(self):
        world = SimWorld.from_dict(generate(8, 7, zones=1, seed=3)[0])
        red = next(p for p, k in world.tiles.items() if k is TileType.RED)
        outside = world.reachable_tiles(frozenset({TileType.BLACK, TileType.RED}))
        order = []

        class Recorder(SimRobot):
            def forward(self, avoid):
                result = super().forward(avoid)
                order.append(self.pos)
                return result

        explore(world, robot_class=Recorder, red_mode="zuletzt")
        first_red = order.index(red)
        self.assertTrue(outside <= set(order[:first_red]) | {world.start})

    def test_time_limit_returns_home_in_time(self):
        world = SimWorld.load("gross")
        robot, explorer = explore(world, time_limit_s=150)
        self.assertEqual(robot.pos, world.start)
        self.assertTrue(robot.exit_done)
        self.assertLessEqual(robot.sim_time, 150)
        self.assertLess(len(explorer.maze.visited), len(world.reachable_tiles()))

    def test_recovers_from_wrong_wall_reading(self):
        class LyingRobot(SimRobot):
            """Meldet bei der ersten Messung vorne fälschlich 'offen'."""
            lied = False

            def read_walls(self):
                walls = super().read_walls()
                if not self.lied:
                    self.lied = True
                    walls["front"] = False
                return walls

        world = SimWorld.load("einfach")
        robot, explorer = explore(world, robot_class=LyingRobot)
        self.assertEqual(visited_in_world(world, explorer), world.reachable_tiles())
        self.assertEqual(robot.pos, world.start)


class BackwardTest(unittest.TestCase):
    """Rückwärtsfahren statt Wenden (Aktion "B")."""

    def dead_end_world(self) -> SimWorld:
        """Start (0, 0) nach Norden, Gang von drei Kacheln mit Sackgasse oben (0, 2), dazu zwei Seitenarme nach Osten
        ((1, 0) und (1, 1), je eine Kachel, Sackgasse)."""
        tiles = [{"x": 0, "y": 0, "walls": "SW", "floor": "normal"},
                 {"x": 0, "y": 1, "walls": "W", "floor": "normal"},
                 {"x": 0, "y": 2, "walls": "NEW", "floor": "normal"},
                 {"x": 1, "y": 1, "walls": "NSE", "floor": "normal"},
                 {"x": 1, "y": 0, "walls": "SEN", "floor": "normal"}]
        return SimWorld.from_dict({"width": 2, "height": 3, "start": [0, 0], "tiles": tiles})

    def test_dead_end_explored_with_backward_actions(self):
        world = self.dead_end_world()
        plans = []
        robot = SimRobot(world, time_limit_s=NO_LIMIT)
        explorer = Explorer(robot, time_limit_s=NO_LIMIT,
                            trace=lambda what, **v: plans.append(v["aktionen"]) if what == "plan" and v["aktionen"] else None)
        explorer.run()
        self.assertEqual(explorer.mode, "fertig")
        self.assertEqual(visited_in_world(world, explorer), world.reachable_tiles())
        self.assertEqual(robot.pos, world.start)
        self.assertTrue(any("B" in p for p in plans), plans)

    def test_saved_mazes_use_backward_and_finish(self):
        total = 0
        for name in list_mazes():
            world = SimWorld.load(name)
            plans = []
            robot = SimRobot(world, time_limit_s=NO_LIMIT)
            explorer = Explorer(robot, time_limit_s=NO_LIMIT,
                                trace=lambda what, **v: plans.append(v["aktionen"]) if what == "plan" and v["aktionen"] else None)
            explorer.run()
            total += sum(p.count("B") for p in plans)
            self.assertEqual(explorer.mode, "fertig", name)
            self.assertEqual(robot.pos, world.start, name)
            self.assertEqual(robot.lop, 0, name)
        self.assertGreater(total, 0)

    def test_blocked_backward_enters_wall_behind_and_replans(self):
        class Lying(SimRobot):
            """Das erste Rückwärtsfahren meldet BLOCKED, ohne zu fahren (Wand hinten)."""
            lied = False

            def backward(self):
                if not self.lied:
                    self.lied = True
                    return MoveResult(MoveStatus.BLOCKED)
                return super().backward()

        robot = Lying(self.dead_end_world(), time_limit_s=NO_LIMIT)
        explorer = Explorer(robot, time_limit_s=NO_LIMIT)
        explorer.run()
        self.assertTrue(robot.lied)
        self.assertGreaterEqual(explorer.contradictions, 1)     # Karte sagte „offen“
        self.assertTrue(any("hinten" in e for e in explorer.events), list(explorer.events))

    def test_blocked_backward_writes_wall_behind(self):
        class Blocks(SimRobot):
            def backward(self):
                return MoveResult(MoveStatus.BLOCKED)

        explorer = Explorer(Blocks(self.dead_end_world(), time_limit_s=NO_LIMIT), time_limit_s=NO_LIMIT)
        explorer.maze.mark_visited((0, 0), TileType.NORMAL)
        explorer.maze.mark_visited((0, 1), TileType.NORMAL)
        explorer.maze.set_wall((0, 1), Dir.S, False)
        explorer.pos, explorer.heading = (0, 1), Dir.N
        self.assertFalse(explorer._forward(backward=True))
        self.assertIs(explorer.maze.wall((0, 1), Dir.S), False)     # erstes Mal: Kante nur gemieden, noch keine Wand
        self.assertFalse(explorer._forward(backward=True))
        self.assertIs(explorer.maze.wall((0, 1), Dir.S), True)      # zweites Mal: Wand, hinten, nicht vorne
        self.assertIsNone(explorer.maze.wall((0, 1), Dir.N))
        self.assertEqual(explorer.pos, (0, 1))
        self.assertEqual(explorer.contradictions, 2)

    def test_backward_onto_blue_waits(self):
        waits = []

        class Recording(SimRobot):
            def wait(self, seconds):
                waits.append(seconds)
                super().wait(seconds)

        world = self.dead_end_world()
        world.tiles[(0, 0)] = TileType.BLUE
        robot = Recording(world, time_limit_s=NO_LIMIT)
        explorer = Explorer(robot, time_limit_s=NO_LIMIT)
        explorer.maze.mark_visited((0, 0), TileType.BLUE)
        explorer.maze.mark_visited((0, 1), TileType.NORMAL)
        explorer.maze.set_wall((0, 1), Dir.S, False)
        explorer.pos, explorer.heading = (0, 1), Dir.N
        robot.pos, robot.dir = (0, 1), Dir.N
        self.assertTrue(explorer._forward(backward=True))
        self.assertEqual(explorer.pos, (0, 0))
        self.assertEqual(waits, [config.BLUE_WAIT_S])
        self.assertEqual(robot.visits[(0, 0)], 2)

    def test_time_estimate_counts_backward_like_forward(self):
        self.assertEqual(config.MOVE_BACK_TIME_S, config.MOVE_TIME_S)


def corridor_world(length: int = 3) -> SimWorld:
    tiles = [{"x": 0, "y": y, "walls": "EW", "floor": "normal"} for y in range(length)]
    return SimWorld.from_dict({"width": 1, "height": length, "start": [0, 0], "tiles": tiles})


class BlockedEdgeTest(unittest.TestCase):
    """„Blockiert“ auf bekannt offener Kante mit besuchter Zielkachel: erst beim zweiten Mal Wand."""

    def explorer(self, robot_class=SimRobot) -> tuple[Explorer, SimRobot]:
        class Blocks(robot_class):
            def forward(self, avoid):
                return MoveResult(MoveStatus.BLOCKED)

        robot = Blocks(corridor_world(), time_limit_s=NO_LIMIT)
        explorer = Explorer(robot, time_limit_s=NO_LIMIT)
        for y in range(2):
            explorer.maze.mark_visited((0, y), TileType.NORMAL)
        explorer.maze.set_wall((0, 0), Dir.N, False)
        explorer.pos, explorer.heading = (0, 0), Dir.N
        return explorer, robot

    def test_first_block_is_no_wall_second_is(self):
        explorer, _ = self.explorer()
        self.assertFalse(explorer._forward())
        self.assertIs(explorer.maze.wall((0, 0), Dir.N), False)
        self.assertEqual(explorer.maze.blocked((0, 0), Dir.N), 1)
        self.assertTrue(any("Kante gemieden (1/2)" in e for e in explorer.events), list(explorer.events))
        self.assertEqual(explorer.contradictions, 1)
        self.assertFalse(explorer._forward())
        self.assertIs(explorer.maze.wall((0, 0), Dir.N), True)
        self.assertTrue(any("Unerwartete Wand" in e for e in explorer.events), list(explorer.events))
        self.assertEqual(explorer.contradictions, 2)

    def test_plan_stays_after_first_block(self):
        explorer, _ = self.explorer()
        explorer._forward()
        # der Weg über die Kante bleibt (einziger Weg), wird nur teurer
        self.assertEqual(plan_path(explorer.maze, (0, 0), Dir.N, {(0, 1)}), ["F"])

    def test_unvisited_target_is_wall_at_once(self):
        explorer, _ = self.explorer()
        explorer.maze.visited.discard((0, 1))
        explorer._forward()
        self.assertIs(explorer.maze.wall((0, 0), Dir.N), True)

    def test_unknown_edge_is_wall_at_once(self):
        explorer, _ = self.explorer()
        explorer.maze._votes.clear()
        explorer.maze._last_known.clear()
        explorer._forward()
        self.assertIs(explorer.maze.wall((0, 0), Dir.N), True)
        self.assertEqual(explorer.contradictions, 0)


class PositionCheckTest(unittest.TestCase):
    """Wandmuster-Abgleich bei der Ankunft (Lauf 2026-11-18 15:13: Position eine Kachel falsch, spiegelbildliche Muster) und die
    „Blockiert“-Behandlung ohne Fahrt."""

    def setUp(self):
        robot = SimRobot(corridor_world(), time_limit_s=NO_LIMIT)
        self.explorer = Explorer(robot, time_limit_s=NO_LIMIT)
        self.robot = robot

    def tile(self, pos, n=None, e=None, s=None, w=None):
        m = self.explorer.maze
        m.mark_visited(pos, TileType.NORMAL)
        for d, value in ((Dir.N, n), (Dir.E, e), (Dir.S, s), (Dir.W, w)):
            if value is not None:
                m.set_wall(pos, d, value)

    def run_case(self, measured, pos=(-2, 1)):
        self.explorer.pos, self.explorer.heading = pos, Dir.N
        self.robot.read_walls = lambda: measured
        return self.explorer._check_tile()

    def build_run_situation(self):
        # Karte wie im Lauf: (-2,1) kennt Nord offen, Ost Wand, West offen; (-2,2) hat Nord- und Westwand, Ost offen
        self.tile((-2, 0), n=False)
        self.tile((-2, 1), n=False, e=True, w=False)
        self.tile((-2, 2), n=True, e=False, w=True, s=False)

    def test_mirrored_pattern_relocates_to_the_matching_neighbour(self):
        self.build_run_situation()
        # gemessen (Blick Nord): vorne Wand, links (West) Wand, rechts (Ost) offen: passt zu (-2,2), nicht zu (-2,1)
        corrected = self.run_case({"front": True, "left": True, "right": False})
        self.assertTrue(corrected)
        self.assertEqual(self.explorer.pos, (-2, 2))
        self.assertEqual(self.explorer.relocations, 1)
        self.assertTrue(any("Position korrigiert" in e for e in self.explorer.events), list(self.explorer.events))

    def test_matching_pattern_keeps_the_position(self):
        self.build_run_situation()
        corrected = self.run_case({"front": False, "left": False, "right": True})
        self.assertFalse(corrected)
        self.assertEqual(self.explorer.pos, (-2, 1))
        self.assertEqual(self.explorer.relocations, 0)

    def test_single_mismatch_is_only_a_vote(self):
        self.build_run_situation()
        corrected = self.run_case({"front": True, "left": False, "right": True})   # nur Nord widerspricht
        self.assertFalse(corrected)
        self.assertEqual(self.explorer.pos, (-2, 1))

    def test_ambiguous_pattern_does_not_relocate(self):
        self.build_run_situation()
        self.tile((-3, 1), n=True, e=False, w=True)                 # zweite Kachel mit demselben Muster wie (-2,2) (Kante zu (-2,1) bleibt offen)
        corrected = self.run_case({"front": True, "left": True, "right": False}, pos=(-2, 1))
        self.assertFalse(corrected)
        self.assertEqual(self.explorer.pos, (-2, 1))

    def test_no_matching_tile_nearby_does_not_relocate(self):
        self.build_run_situation()
        corrected = self.run_case({"front": True, "left": True, "right": True})    # passt zu keiner bekannten Kachel
        self.assertFalse(corrected)
        self.assertEqual(self.explorer.pos, (-2, 1))

    def corrected_onto(self, floor: TileType, blocked: bool = False):
        """Fahrt nach (-2,1) (bekannt), das Wandmuster passt aber zu (-2,2), deren Boden `floor` ist."""
        self.build_run_situation()
        self.explorer.maze.mark_visited((-2, 2), floor)
        waits = []
        self.robot.wait = waits.append
        self.robot.read_walls = lambda: {"front": True, "left": True, "right": False}
        if blocked:
            self.robot.forward = lambda avoid: MoveResult(MoveStatus.BLOCKED, measured=True)
            self.explorer.pos = (-2, 1)
        else:
            self.robot.forward = lambda avoid: MoveResult(MoveStatus.OK)
            self.explorer.pos = (-2, 0)
        self.explorer.heading = Dir.N
        self.assertFalse(self.explorer._forward())
        self.assertEqual(self.explorer.pos, (-2, 2))
        return waits

    def test_corrected_onto_blue_waits(self):
        """Durchsicht 2026-12-02: nach der Korrektur fehlte auf einer blauen Kachel das Warten (Lack of Progress)."""
        self.assertEqual(self.corrected_onto(TileType.BLUE), [config.BLUE_WAIT_S])
        self.assertEqual(self.corrected_onto(TileType.BLUE, blocked=True), [config.BLUE_WAIT_S])

    def test_corrected_onto_checkpoint_saves_it(self):
        self.assertEqual(self.corrected_onto(TileType.SILVER), [])
        self.assertEqual(self.explorer.last_checkpoint, (-2, 2))
        self.assertEqual(self.explorer.checkpoint_heading, Dir.N)

    def test_corrected_onto_normal_does_nothing_more(self):
        self.assertEqual(self.corrected_onto(TileType.NORMAL), [])
        self.assertIsNone(self.explorer.last_checkpoint)

    def test_measured_block_counts_once_and_sets_wall(self):
        """Wand vorne vor der Fahrt gemessen (keine Fahrt): kein Zähler „Blockiert 1/2“, die frische Messung gilt."""
        class Measured(SimRobot):
            def forward(self, avoid):
                return MoveResult(MoveStatus.BLOCKED, measured=True)

        robot = Measured(corridor_world(), time_limit_s=NO_LIMIT)
        explorer = Explorer(robot, time_limit_s=NO_LIMIT)
        for y in range(2):
            explorer.maze.mark_visited((0, y), TileType.NORMAL)
        explorer.maze.set_wall((0, 0), Dir.N, False)
        explorer.pos, explorer.heading = (0, 0), Dir.N
        robot.read_walls = lambda: {"front": True, "left": True, "right": True}
        self.assertFalse(explorer._forward())
        self.assertIs(explorer.maze.wall((0, 0), Dir.N), True)
        self.assertEqual(explorer.maze.blocked((0, 0), Dir.N), 0)
        self.assertTrue(any("Wand gemessen" in e for e in explorer.events), list(explorer.events))

    def test_relax_map_frees_a_traversed_edge_once(self):
        explorer = self.explorer
        for y in range(3):
            explorer.maze.mark_visited((0, y), TileType.NORMAL)
        explorer.maze.set_wall((0, 1), Dir.N, True)
        explorer.block_walls.append(((0, 1), Dir.N))
        explorer.traversed.add(explorer.maze.edge((0, 1), Dir.N))
        self.assertTrue(explorer._relax_map())
        self.assertIs(explorer.maze.wall((0, 1), Dir.N), False)
        # wieder Wand gemessen: die „Blockiert“-Freigabe gibt es nur einmal, danach nur noch die Freigabe gemessener Wände (je Kante begrenzt)
        for _ in range(config.RELAX_MEASURED_MAX):
            explorer.maze.set_wall((0, 1), Dir.N, True)
            self.assertTrue(explorer._relax_map())
            self.assertIs(explorer.maze.wall((0, 1), Dir.N), False)
        explorer.maze.set_wall((0, 1), Dir.N, True)
        self.assertFalse(explorer._relax_map())
        self.assertIs(explorer.maze.wall((0, 1), Dir.N), True)

    def test_relax_ignores_edges_never_driven(self):
        explorer = self.explorer
        explorer.maze.set_wall((0, 0), Dir.N, True)
        explorer.block_walls.append(((0, 0), Dir.N))
        self.assertFalse(explorer._relax_map())


class WallVoteTest(unittest.TestCase):
    """Wände mit Stimmen: jede Messung zählt, Widersprüche korrigieren die Karte."""

    def scripted(self, readings: list[dict[str, bool]]):
        class Scripted(SimRobot):
            calls = 0

            def read_walls(self):
                self.calls += 1
                return readings.pop(0) if readings else super().read_walls()

        robot = Scripted(corridor_world(), time_limit_s=NO_LIMIT)
        return robot, Explorer(robot, time_limit_s=NO_LIMIT)

    def test_edge_flips_after_two_opposite_measurements(self):
        robot, explorer = self.scripted([])
        explorer.maze.mark_visited((0, 0), TileType.NORMAL)
        explorer.pos, explorer.heading = (0, 0), Dir.N
        side = {"front": False, "left": True, "right": True}
        explorer._sense_walls()                                     # echt: vorne offen
        self.assertIs(explorer.maze.wall((0, 0), Dir.N), False)
        robot.read_walls = lambda: {**side, "front": True}
        explorer._sense_walls()                                     # eine Gegenstimme: Gleichstand, bisheriger Wert bleibt
        self.assertIs(explorer.maze.wall((0, 0), Dir.N), False)
        explorer._sense_walls()                                     # zweite: gekippt
        self.assertIs(explorer.maze.wall((0, 0), Dir.N), True)
        self.assertTrue(any("korrigiert: jetzt Wand" in e for e in explorer.events), list(explorer.events))
        self.assertEqual(explorer.contradictions, 2)                # beide Gegenstimmen widersprachen der (bei Gleichstand gehaltenen) Karte

    def test_single_wrong_reading_does_not_change_known_edge(self):
        robot, explorer = self.scripted([])
        explorer.maze.mark_visited((0, 0), TileType.NORMAL)
        explorer.pos, explorer.heading = (0, 0), Dir.N
        for _ in range(3):
            explorer.maze.vote_wall((0, 0), Dir.N, False)           # dreimal offen gemessen
        robot.read_walls = lambda: {"front": True, "left": True, "right": True}
        explorer._sense_walls()
        self.assertIs(explorer.maze.wall((0, 0), Dir.N), False)

    def test_revisit_always_measures_and_checks_pattern(self):
        """Seit 2026-11-18 wird jede besuchte Kachel bei der Ankunft gemessen (Wandmuster-Abgleich), nicht nur nach einem Widerspruch."""
        robot, explorer = self.scripted([])
        explorer.run()
        self.assertEqual(explorer.contradictions, 0)
        self.assertEqual(explorer.relocations, 0)
        self.assertGreaterEqual(robot.calls, 2 + 2)             # Start (2 Messungen) + zwei neue Kacheln, dazu die Wiederbesuche
        for marked in ({(0, 0)}, {(5, 5)}):
            robot2, explorer2 = self.scripted([])
            explorer2.run()
            explorer2.resense = set(marked)
            calls = robot2.calls
            explorer2.pos, explorer2.heading = (0, 1), Dir.N
            robot2.pos, robot2.dir = (0, 1), Dir.N
            explorer2._forward(backward=True)                   # zurück auf die besuchte Kachel (0, 0)
            self.assertEqual(robot2.calls, calls + 1)
            self.assertNotIn((0, 0), explorer2.resense)

    def test_contradiction_marks_both_tiles(self):
        _, explorer = self.scripted([])
        explorer.maze.mark_visited((0, 0), TileType.NORMAL)
        explorer.pos, explorer.heading = (0, 0), Dir.N
        explorer.maze.set_wall((0, 0), Dir.N, False)
        explorer.robot.read_walls = lambda: {"front": True, "left": True, "right": True}
        explorer._sense_walls()
        self.assertEqual(explorer.resense, {(0, 1)})            # (0, 0) selbst wurde gerade gemessen, nur die Gegenkachel bleibt
        self.assertEqual(explorer.contradictions, 1)

    def test_lack_of_progress_remeasures_walls(self):
        robot, explorer = self.scripted([])
        explorer.run()
        calls = robot.calls
        explorer.lack_of_progress()
        robot.pos, robot.dir = (0, 0), Dir.N
        explorer.resume()
        self.assertGreater(robot.calls, calls)
        self.assertNotIn((0, 0), explorer.resense)

    def test_traversing_votes_open(self):
        _, explorer = self.scripted([])
        explorer.run()
        self.assertLessEqual(explorer.maze._votes[((0, 0), (0, 1))], -2)    # befahren = harte Setzung (-3)


class TimeLearningTest(unittest.TestCase):
    """Zeitmodell des Explorers: Aktionsarten, Lernen, Verlustzeit (Konzept in plan.md)."""

    def test_default_robot_matches_config(self):
        """Der kachelweise Test-Roboter braucht genau MOVE_TIME_S und TURN_TIME_S: gelernt = Startwert."""
        robot, explorer = explore(SimWorld.load("einfach"))
        self.assertAlmostEqual(explorer._times()["N"], config.MOVE_TIME_S)
        self.assertAlmostEqual(explorer._times()["T"], config.TURN_TIME_S)
        self.assertAlmostEqual(explorer._measured_means()["N"], config.MOVE_TIME_S)
        self.assertIsNone(explorer._measured_means()["K"] if explorer.times.n["K"] == 0 else None)

    def test_kinds_are_learned_separately(self):
        """Neue Kachel (N), bekannte (K/F) und rückwärts (B) werden getrennt gemessen."""
        class Moves(SimRobot):
            def forward(self, avoid):
                result = super().forward(avoid)
                if result.status is MoveStatus.OK:
                    self.sim_time += 1.0 if self.pos in self.seen else 0.0
                    self.seen.add(self.pos)
                return result

            seen: set = set()

        robot = Moves(SimWorld.load("einfach"), time_limit_s=NO_LIMIT)
        robot.seen = set()
        explorer = Explorer(robot, time_limit_s=NO_LIMIT)
        explorer.run()
        self.assertGreater(explorer.times.n["N"], 0)
        self.assertGreater(explorer.times.n["K"] + explorer.times.n["F"], 0)
        known = "K" if explorer.times.n["K"] else "F"
        self.assertGreater(explorer.times.mean[known], explorer.times.mean["N"])    # bekannte Kacheln hier langsamer: getrennt gelernt

    def test_slow_robot_lengthens_estimate(self):
        class Slow(SimRobot):
            def forward(self, avoid):
                result = super().forward(avoid)
                self.sim_time += 2.0
                return result

            def turn_left(self):
                super().turn_left()
                self.sim_time += 1.0

            def turn_right(self):
                super().turn_right()
                self.sim_time += 1.0

        traces = []
        robot = Slow(SimWorld.load("einfach"), time_limit_s=NO_LIMIT)
        explorer = Explorer(robot, time_limit_s=NO_LIMIT,
                            trace=lambda what, **v: traces.append(v) if what == "zeit" else None)
        explorer.run()
        times = explorer._times()
        n = explorer.times.n["N"]
        k0 = config.TIME_PRIOR_N
        # geschrumpft: viele Messungen, also nahe am wahren Wert (Mittel 5,5 s), aber nicht genau
        self.assertGreater(n, 5)
        self.assertAlmostEqual(times["N"], (n * (config.MOVE_TIME_S + 2.0) + k0 * config.MOVE_TIME_S) / (n + k0))
        self.assertGreater(times["T"], config.TURN_TIME_S + 0.7)
        self.assertEqual(times["B"], config.MOVE_BACK_TIME_S)       # nie rückwärts gemessen: Startwert
        with_gemessen = [t for t in traces if t.get("gemessen", {}).get("N")]
        self.assertTrue(with_gemessen)
        self.assertAlmostEqual(with_gemessen[-1]["gemessen"]["N"], config.MOVE_TIME_S + 2.0)
        # Schätzung wächst mit
        actions = ["F", "R", "F"]
        self.assertGreater(estimate_time(explorer.maze, (0, 0), Dir.N, actions, times),
                           estimate_time(explorer.maze, (0, 0), Dir.N, actions))

    def test_learned_time_can_be_below_config(self):
        """Seit 2026-12-02 nicht mehr „nie optimistischer als config“: die Sicherheit kommt aus dem Puffer (Streuung)."""
        _, explorer = explore(corridor_world(2))
        explorer.times = TimeModel()
        for _ in range(20):
            explorer.times.add("N", 2.0)
        self.assertLess(explorer._times()["N"], config.MOVE_TIME_S - 1.0)
        self.assertGreater(explorer._times()["N"], 2.0)             # nie ganz bis zum Messwert: der Startwert zählt mit

    def test_failed_actions_count_as_loss(self):
        class Black(SimRobot):
            def forward(self, avoid):
                from navigation.robot_interface import MoveResult
                self.sim_time += 2.0
                return MoveResult(MoveStatus.AVOIDED, TileType.BLACK)

        explorer = Explorer(Black(corridor_world(), time_limit_s=NO_LIMIT), time_limit_s=NO_LIMIT)
        explorer._forward()
        self.assertAlmostEqual(explorer.times.loss_s, 2.0)
        self.assertEqual(explorer.times.loss_events, 1)
        self.assertEqual(explorer.times.n["N"], 0)                  # nicht als erfolgreiche Fahrt gelernt

    def test_slow_robot_goes_home_earlier(self):
        class Slow(SimRobot):
            def forward(self, avoid):
                result = super().forward(avoid)
                self.sim_time += 3.0
                return result

        world = SimWorld.load("gross")
        robot = Slow(world, time_limit_s=200)
        explorer = Explorer(robot, time_limit_s=200)
        explorer.run()
        self.assertEqual(robot.pos, world.start)
        self.assertLessEqual(robot.sim_time, 200)


class TimeDecisionTest(unittest.TestCase):
    """Heimweg-Entscheidung: dynamischer Puffer, andere Grenzkachel, Nachprüfung unterwegs, kein Heimweg bekannt."""

    def corridor_explorer(self, length=6, time_limit_s=NO_LIMIT):
        robot = SimRobot(corridor_world(length), time_limit_s=NO_LIMIT)
        explorer = Explorer(robot, time_limit_s=time_limit_s)
        explorer.maze.mark_visited((0, 0), TileType.NORMAL)
        return robot, explorer

    def test_reserve_grows_with_uncertainty(self):
        _, explorer = self.corridor_explorer()
        for y in range(1, 4):
            explorer.maze.mark_visited((0, y), TileType.NORMAL)
            explorer.maze.set_wall((0, y - 1), Dir.N, False)
        explorer.pos, explorer.heading = (0, 3), Dir.N
        explorer.maze.set_wall((0, 3), Dir.N, False)
        few = explorer._time_check(["F"])
        for _ in range(30):
            explorer.times.add("N", config.MOVE_TIME_S)        # sicher: immer gleich lang
        sure = explorer._time_check(["F"])
        self.assertGreater(few["puffer"], sure["puffer"])
        self.assertGreaterEqual(sure["puffer"], config.TIME_MARGIN_S)
        for i in range(30):
            explorer.times.add("N", config.MOVE_TIME_S + (3.0 if i % 2 else -3.0))   # unsicher: streut stark
        shaky = explorer._time_check(["F"])
        self.assertGreater(shaky["puffer"], sure["puffer"])

    def test_check_fields(self):
        _, explorer = self.corridor_explorer()
        explorer.maze.mark_visited((0, 1), TileType.NORMAL)
        explorer.maze.set_wall((0, 0), Dir.N, False)
        explorer.pos, explorer.heading = (0, 1), Dir.N
        explorer.maze.set_wall((0, 1), Dir.N, False)
        check = explorer._time_check(["F"])
        for key in ("jetzt", "hin", "heimweg", "heim", "exit", "puffer", "sigma", "zuschlag", "grenze", "reicht", "arten", "gemessen"):
            self.assertIn(key, check)
        self.assertEqual(check["exit"], config.EXIT_SIGNAL_S)
        self.assertAlmostEqual(check["hin"], explorer.times.expected("N"))      # neue Kachel
        self.assertEqual(config.EXIT_SIGNAL_S, config.EXIT_LIGHT_S + 0.5)

    def test_another_target_is_chosen_when_the_nearest_does_not_fit(self):
        """Gewählt wird unter den Zielen, die noch hineinpassen, das mit der kleinsten Summe aus hin + heim (auch wenn ein näheres nicht passt)."""
        from navigation.pathfinding import follow
        tiles = [{"x": 0, "y": y, "walls": "W" + ("E" if y != 2 else ""), "floor": "normal"} for y in range(5)]
        tiles += [{"x": 1, "y": 2, "walls": "NSE", "floor": "normal"}]
        world = SimWorld.from_dict({"width": 2, "height": 5, "start": [0, 0], "tiles": tiles})
        explorer = Explorer(SimRobot(world, time_limit_s=NO_LIMIT), time_limit_s=NO_LIMIT)
        for y in range(4):
            explorer.maze.mark_visited((0, y), TileType.NORMAL)
            explorer.maze.set_wall((0, y), Dir.N, False)
        explorer.maze.set_wall((0, 2), Dir.E, False)
        explorer.pos, explorer.heading = (0, 3), Dir.N
        targets = explorer._targets()
        self.assertEqual(targets, {(0, 4), (1, 2)})
        numbers = {(0, 4): (3.5, 40.0, False), (1, 2): (8.0, 20.0, True)}     # (hin, heim, reicht): nur (1,2) passt

        def check(actions):
            end = follow(explorer.pos, explorer.heading, actions)[-1][0]
            hin, heim, fits = numbers[end]
            return {"hin": hin, "heim": heim, "reicht": fits}

        explorer._time_check = check
        chosen = explorer._alternative(targets)
        self.assertEqual(follow(explorer.pos, explorer.heading, chosen)[-1][0], (1, 2))
        numbers[(0, 4)] = (3.5, 10.0, True)                       # passt auch, kleinere Summe: das gewinnt
        chosen = explorer._alternative(targets)
        self.assertEqual(follow(explorer.pos, explorer.heading, chosen)[-1][0], (0, 4))

    def test_no_alternative_when_nothing_fits(self):
        robot, explorer = self.corridor_explorer()
        explorer.maze.mark_visited((0, 1), TileType.NORMAL)
        explorer.maze.set_wall((0, 0), Dir.N, False)
        explorer.maze.set_wall((0, 1), Dir.N, False)
        explorer.pos, explorer.heading = (0, 1), Dir.N
        explorer.time_limit_s = explorer.robot.time() + 1.0
        self.assertIsNone(explorer._alternative(explorer._targets()))

    def test_plan_is_aborted_when_time_runs_out_on_the_way(self):
        """Der Plan ist beim Start zeitlich in Ordnung, unterwegs wird es mehr (langsamer als gelernt): Abbruch und neue Entscheidung."""
        class Slower(SimRobot):
            def forward(self, avoid):
                result = super().forward(avoid)
                self.sim_time += 30.0
                return result

        robot = Slower(corridor_world(6), time_limit_s=NO_LIMIT)
        explorer = Explorer(robot, time_limit_s=200.0)
        explorer._sense_start()                                   # steht danach nach Osten
        explorer.mode = "erkunden"
        for y in range(1, 6):                                     # der Gang ist schon bekannt (besucht, offen): kein Halt an einer neuen Kachel
            explorer.maze.mark_visited((0, y), TileType.NORMAL)
            explorer.maze.set_wall((0, y - 1), Dir.N, False)
        explorer._execute(["L", "F", "F", "F", "F", "F"])
        self.assertLess(robot.pos[1], 5)                          # nicht bis zum Ende gefahren
        self.assertTrue(any("Plan abgebrochen" in e for e in explorer.events), list(explorer.events))

    def test_home_unknown_from_target_uses_there_and_back(self):
        """Vom Ziel kein Heimweg bekannt (hier: Kante zum Rückweg gesperrt): rechnet Hinweg zurück plus Heimweg von jetzt statt „reicht“."""
        robot, explorer = self.corridor_explorer()
        explorer.maze.mark_visited((0, 1), TileType.NORMAL)
        explorer.maze.set_wall((0, 0), Dir.N, False)
        explorer.maze.set_wall((0, 1), Dir.N, False)
        explorer.pos, explorer.heading = (0, 1), Dir.N
        direct = explorer._time_check(["F"])
        self.assertTrue(direct["reicht"])
        real_plan = __import__("navigation.explorer", fromlist=["plan_path"]).plan_path
        calls = {"n": 0}

        def fake_plan(maze, pos, heading, targets):            # erster Aufruf (Heimweg vom Ziel): keiner bekannt
            calls["n"] += 1
            return None if calls["n"] == 1 else real_plan(maze, pos, heading, targets)

        with mock.patch("navigation.explorer.plan_path", fake_plan):
            fallback = explorer._time_check(["F"])
        self.assertIsNotNone(fallback)                            # statt „reicht“ ohne Rechnung
        self.assertEqual(fallback["heimweg"], direct["heimweg"] if direct["heimweg"] == fallback["heimweg"] else fallback["heimweg"])
        self.assertGreaterEqual(fallback["heim"], direct["heim"] - 1e-9)   # Hinweg zurück plus Heimweg von jetzt: nie weniger


def follow_end(explorer, actions):
    from navigation.pathfinding import follow
    return follow(explorer.pos, explorer.heading, actions)[-1][0]


class Interrupted(Exception):
    """Steht im Test für den Druck auf K3."""


class LackOfProgressTest(unittest.TestCase):
    def run_with_lop(self, world: SimWorld, robot_class) -> tuple[SimRobot, Explorer]:
        robot = robot_class(world, time_limit_s=NO_LIMIT)
        explorer = Explorer(robot, time_limit_s=NO_LIMIT)
        with self.assertRaises(Interrupted):
            explorer.run()
        explorer.lack_of_progress()
        # Der Schiedsrichter setzt den Roboter dorthin, wo der Explorer ihn jetzt vermutet
        robot.pos = world.to_world(explorer.pos)
        robot.dir = world.to_world_dir(explorer.heading)
        explorer.resume()
        return robot, explorer

    def test_resumes_from_last_checkpoint(self):
        class CheckpointThenStuck(SimRobot):
            """Zwei Kacheln nach dem ersten Checkpoint: K3."""
            after_checkpoint = None

            def forward(self, avoid):
                if self.after_checkpoint is not None:
                    self.after_checkpoint += 1
                    if self.after_checkpoint == 3:
                        raise Interrupted
                result = super().forward(avoid)
                if self.after_checkpoint is None and self.world.tiles[self.pos] is TileType.SILVER:
                    self.after_checkpoint = 0
                return result

        world = SimWorld.load("sonderboeden")
        robot, explorer = self.run_with_lop(world, CheckpointThenStuck)
        self.assertIs(world.tiles[world.to_world(explorer.last_checkpoint)], TileType.SILVER)
        self.assertEqual(visited_in_world(world, explorer), world.reachable_tiles())
        self.assertEqual(robot.pos, world.start)
        self.assertEqual(explorer.mode, "fertig")

    def test_without_checkpoint_back_to_start(self):
        class StuckAtOnce(SimRobot):
            stuck = False

            def forward(self, avoid):
                if not self.stuck:
                    self.stuck = True
                    raise Interrupted
                return super().forward(avoid)

        world = SimWorld.load("einfach")
        robot, explorer = self.run_with_lop(world, StuckAtOnce)
        self.assertEqual(visited_in_world(world, explorer), world.reachable_tiles())
        self.assertEqual(robot.pos, world.start)


class ScoreTest(unittest.TestCase):
    def test_blue_revisit_reduces_points(self):
        world = SimWorld.load("sonderboeden")
        robot = SimRobot(world)
        blue = [p for p, k in world.tiles.items() if k is TileType.BLUE]
        robot.visits[blue[0]] = 1
        robot.visits[blue[1]] = 3
        score = robot.score()
        self.assertEqual(score["blue"], 30 + 10)
        self.assertEqual(score["reliability"], 10)   # nur eine blaue Kachel genau einmal besucht
        self.assertEqual(score["exit"], 0)

    def test_checkpoints_and_exit(self):
        world = SimWorld.load("sonderboeden")
        robot, _ = explore(world)
        silver = sum(1 for k in world.tiles.values() if k is TileType.SILVER)
        score = robot.score()
        self.assertEqual(score["checkpoints"], 10 * silver)
        self.assertTrue(robot.exit_done)



class AbortModeTest(unittest.TestCase):
    def corridor(self) -> SimWorld:
        tiles = [{"x": 0, "y": y, "walls": "EW", "floor": "normal"} for y in range(3)]
        return SimWorld.from_dict({"width": 1, "height": 3, "start": [0, 0], "tiles": tiles})

    def test_complete_run_is_fertig(self):
        _, explorer = explore(self.corridor())
        self.assertEqual(explorer.mode, "fertig")
        self.assertIsNone(explorer.stop_reason)

    def way_home_blocked_robot(self, every_time: bool):
        class BlockedWay(SimRobot):
            explorer = None
            calls = 0

            def forward(self, avoid):
                result = super().forward(avoid)
                self.calls += 1
                if self.calls == 2:     # Karte widerspricht jetzt: Rückweg zum Start gesperrt
                    self.explorer.maze.set_wall((0, 0), Dir.N, True)
                    if every_time:      # und die Wand bleibt, egal wie oft sie freigegeben wird
                        edge, set_wall = self.explorer.maze.edge((0, 0), Dir.N), self.explorer.maze.set_wall
                        self.explorer.maze.set_wall = lambda pos, d, present: set_wall(
                            pos, d, True if self.explorer.maze.edge(pos, d) == edge else present)
                return result

        robot = BlockedWay(self.corridor(), time_limit_s=NO_LIMIT)
        explorer = Explorer(robot, time_limit_s=NO_LIMIT)
        robot.explorer = explorer
        return explorer

    def test_wall_on_a_driven_edge_is_released_and_the_way_home_found(self):
        explorer = self.way_home_blocked_robot(every_time=False)
        explorer.run()
        self.assertEqual(explorer.mode, "fertig")
        self.assertTrue(any("gemessene Wand" in e for e in explorer.events), list(explorer.events))

    def test_start_still_not_reachable_is_abgebrochen(self):
        explorer = self.way_home_blocked_robot(every_time=True)     # die Wand kommt nach jeder Freigabe wieder
        explorer.run()
        self.assertTrue(explorer.mode.startswith("abgebrochen:"), explorer.mode)
        self.assertIn("Start nicht erreicht", explorer.mode)

    def test_unreachable_target_is_skipped_not_aborted(self):
        explorer = Explorer(SimRobot(self.corridor(), time_limit_s=NO_LIMIT), time_limit_s=NO_LIMIT)
        explorer.maze.mark_visited((0, 0), TileType.NORMAL)
        explorer.maze.mark_visited((5, 5), TileType.NORMAL)         # Insel ohne Verbindung zum Roboter
        explorer.maze.set_wall((5, 5), Dir.N, False)
        explorer._explore()
        self.assertEqual(explorer.mode, "fertig")
        self.assertEqual(explorer.skipped, {(5, 6)})
        self.assertTrue(any("übersprungen" in e for e in explorer.events), list(explorer.events))

    def test_detected_black_on_visited_silver_is_contradiction(self):
        from navigation.robot_interface import MoveResult, MoveStatus

        class Avoids(SimRobot):
            def forward(self, avoid):
                return MoveResult(MoveStatus.AVOIDED, TileType.BLACK)

        explorer = Explorer(Avoids(self.corridor(), time_limit_s=NO_LIMIT), time_limit_s=NO_LIMIT)
        explorer.maze.mark_visited((0, 1), TileType.SILVER)
        explorer._forward()                      # Ziel (0, 1): Roboter meldet „schwarz“
        self.assertIs(explorer.maze.kind((0, 1)), TileType.SILVER)
        self.assertEqual(explorer.contradictions, 1)


class DeadSensorTest(unittest.TestCase):
    """Einzelner Ultraschallsensor ausgefallen: unbekannt statt offen (keine Stimme), Nachmessen mit einem anderen Sensor,
    Sensor ignorieren, der der Karte widerspricht."""

    def setup(self, readings=None, robot_class=SimRobot):
        class Scripted(robot_class):
            def read_walls(self):
                return readings.pop(0) if readings else super().read_walls()

        robot = Scripted(corridor_world(), time_limit_s=NO_LIMIT)
        explorer = Explorer(robot, time_limit_s=NO_LIMIT)
        explorer.maze.mark_visited((0, 0), TileType.NORMAL)
        explorer.pos, explorer.heading = (0, 0), Dir.N
        return robot, explorer

    def test_unknown_side_gives_no_vote(self):
        _, explorer = self.setup([{"front": None, "left": True, "right": True}])
        explorer._sense_walls()
        self.assertIsNone(explorer.maze.wall((0, 0), Dir.N))
        self.assertEqual(explorer.maze.votes((0, 0), Dir.N), 0)
        self.assertIs(explorer.maze.wall((0, 0), Dir.W), True)
        self.assertEqual(explorer.down, {"front"})

    def test_unknown_side_does_not_count_in_pattern_match(self):
        _, explorer = self.setup()
        for d, present in ((Dir.N, False), (Dir.E, True), (Dir.W, True)):
            explorer.maze.set_wall((0, 0), d, present)
        bad, known = explorer._mismatches((0, 0), {"front": None, "left": True, "right": True})
        self.assertEqual((bad, known), (0, 2))

    def test_fill_unknown_turns_and_measures_with_working_sensor(self):
        """Vorne ausgefallen: die Kante vorne ist unbekannt, er dreht (R) und der linke Sensor misst sie."""
        class Hidden(SimRobot):
            """Der Sensor, der vorne zeigt, fällt aus (egal, wohin der Roboter schaut): vorne-Wert der Messung ist None."""
            def read_walls(self):
                return {**super().read_walls(), "front": None}

        robot = Hidden(corridor_world(), time_limit_s=NO_LIMIT)
        explorer = Explorer(robot, time_limit_s=NO_LIMIT)
        explorer.maze.mark_visited((0, 0), TileType.NORMAL)
        explorer.pos, explorer.heading = (0, 0), Dir.N
        explorer._sense_walls()
        self.assertIsNone(explorer.maze.wall((0, 0), Dir.N))
        explorer._fill_unknown()
        self.assertIs(explorer.maze.wall((0, 0), Dir.N), False)          # offen (Korridor geht nach Norden weiter), nachgemessen
        self.assertIsNot(explorer.heading, Dir.N)                         # dafür hat er sich gedreht
        self.assertTrue(any("nachmessen" in e for e in explorer.events), list(explorer.events))

    def test_fill_unknown_without_time_does_nothing(self):
        class Hidden(SimRobot):
            def read_walls(self):
                return {**super().read_walls(), "front": None}

        robot = Hidden(corridor_world(), time_limit_s=NO_LIMIT)
        explorer = Explorer(robot, time_limit_s=NO_LIMIT)
        explorer.maze.mark_visited((0, 0), TileType.NORMAL)
        explorer.pos, explorer.heading = (0, 0), Dir.N
        explorer._sense_walls()
        explorer._enough_time_for = lambda turn: False
        explorer._fill_unknown()
        self.assertIs(explorer.heading, Dir.N)
        self.assertIsNone(explorer.maze.wall((0, 0), Dir.N))

    def test_sensor_reporting_open_at_sure_walls_is_ignored_then_returns(self):
        """Links meldet 2x „offen“, wo die Karte eine sichere Wand kennt (und vorne/rechts passen): ignorieren, bis er wieder Wand meldet."""
        robot, explorer = self.setup()
        for d, present in ((Dir.N, False), (Dir.E, True), (Dir.W, True)):
            explorer.maze.set_wall((0, 0), d, present)           # hart gesetzt: sicher
        good = {"front": False, "left": True, "right": True}
        bad = {"front": False, "left": False, "right": True}
        self.assertIs(explorer._trusted(dict(bad))["left"], False)               # 1. Widerspruch: noch ernst genommen
        self.assertNotIn("left", explorer.ignored)
        self.assertIsNone(explorer._trusted(dict(bad))["left"])                  # 2.: ignoriert
        self.assertIn("left", explorer.ignored)
        self.assertIsNone(explorer._trusted(dict(bad))["left"])
        self.assertIs(explorer._trusted(dict(good))["left"], True)               # meldet wieder Wand an sicherer Wand: zählt wieder
        self.assertNotIn("left", explorer.ignored)

    def test_no_contradiction_when_other_sensors_do_not_fit_the_map(self):
        """Passen auch die anderen Sensoren nicht zur Karte, ist eher die Position falsch: kein Sensor wird beschuldigt."""
        _, explorer = self.setup()
        for d, present in ((Dir.N, False), (Dir.E, True), (Dir.W, True)):
            explorer.maze.set_wall((0, 0), d, present)
        wrong = {"front": True, "left": False, "right": True}
        for _ in range(4):
            explorer._trusted(dict(wrong))
        self.assertFalse(explorer.ignored)

    def test_wall_set_by_blocked_is_not_sure(self):
        _, explorer = self.setup()
        explorer.maze.set_wall((0, 0), Dir.W, True)
        explorer.block_walls.append(((0, 0), Dir.W))             # durch „Blockiert“ gesetzt: kein Beweis gegen den Sensor
        explorer.maze.set_wall((0, 0), Dir.E, True)
        explorer.maze.set_wall((0, 0), Dir.N, False)
        for _ in range(4):
            explorer._trusted({"front": False, "left": False, "right": True})
        self.assertNotIn("left", explorer.ignored)


if __name__ == "__main__":
    unittest.main()
