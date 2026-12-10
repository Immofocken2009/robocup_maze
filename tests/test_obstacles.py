"""Hindernisse (Dosen): Erkennen, Eintragen, Wegplanung, Anzeige und der echte Fahrcode in der Simulation."""
import math
import random
import unittest
from unittest import mock

import config
from hardware import obstacle
from hardware.drive_math import off_grid
from navigation.explorer import Explorer
from navigation.maze_map import Dir, MazeMap, TileType
from navigation.obstacles import Obstacle, to_map
from navigation.pathfinding import plan_path
from simulation.sim_hardware import SimDrivingRobot, SimHardware
from simulation.sim_robot import SimWorld

ANGLES = config.OBSTACLE_SCAN_DEG


def readings(**at):
    """(Winkel, Echo) für alle Messwinkel; Schlüssel w0, l15, l30, r15, r30."""
    names = {0: "w0", -15: "l15", -30: "l30", 15: "r15", 30: "r30"}
    return [(a, at.get(names[a])) for a in ANGLES]


class ClassifyTest(unittest.TestCase):
    def test_can_on_the_left(self):
        seen = obstacle.classify(readings(w0=90.0, l15=22.0, l30=22.0, r15=95.0))
        self.assertLess(seen.lateral, 0)
        self.assertAlmostEqual(abs(seen.lateral), 14.0 - config.OBSTACLE_DIAMETER_CM / 2)    # berührt die Wand
        self.assertGreater(seen.along, config.TILE_SIZE_CM / 2)

    def test_wall_one_tile_ahead_is_not_an_obstacle(self):
        wall = config.FRONT_CENTER_CM + config.TILE_SIZE_CM
        self.assertIsNone(obstacle.classify(readings(w0=wall, l15=wall + 1, r15=wall + 1)))

    def test_no_echo_is_not_an_obstacle(self):
        self.assertIsNone(obstacle.classify(readings()))

    def test_same_distance_everywhere_is_not_narrow(self):
        self.assertIsNone(obstacle.classify(readings(w0=2.0, l15=2.0, l30=2.0, r15=2.0, r30=2.0)))

    def test_suspicious_band_excludes_walls_on_the_grid(self):
        self.assertFalse(obstacle.suspicious_front(config.FRONT_CENTER_CM))
        self.assertFalse(obstacle.suspicious_front(config.FRONT_CENTER_CM + config.TILE_SIZE_CM))
        self.assertTrue(obstacle.suspicious_front(config.FRONT_CENTER_CM + config.TILE_SIZE_CM / 2))
        self.assertFalse(obstacle.suspicious_front(None))

    def flat_wall(self, plane, silent=()):
        """Echos einer Wand quer vor dem Roboter, `plane` cm von der Robotermitte (der Sensor sitzt weiter vorn; schräg ist der Weg länger)."""
        ahead = obstacle.sensor_ahead()
        return [(a, None if a in silent else plane / math.cos(math.radians(a)) - ahead) for a in ANGLES]

    def test_wall_seen_from_too_far_away_is_not_an_obstacle(self):
        # Roboter steht 8 bis 14 cm zu weit von der Wand: sie liegt dort, wo sonst die nächste Kachel beginnt
        for plane in (22, 25, 28):
            for silent in ((), (-30.0, 30.0)):
                with self.subTest(plane=plane, silent=silent):
                    self.assertIsNone(obstacle.classify(self.flat_wall(plane, silent)))

    def test_can_is_not_taken_for_a_wall(self):
        seen = obstacle.classify(readings(w0=18.0, l15=18.6, r15=None, l30=None, r30=None))
        self.assertIsNotNone(seen)      # nur zwei Winkel auf einer Ebene: zu schmal für eine Wand

    def test_off_grid(self):
        self.assertAlmostEqual(off_grid(config.FRONT_CENTER_CM + 2 * config.TILE_SIZE_CM), 0.0)
        self.assertAlmostEqual(off_grid(config.FRONT_CENTER_CM + config.TILE_SIZE_CM + 12), 12.0)


class MapTest(unittest.TestCase):
    def maze(self):
        m = MazeMap()
        m.mark_visited((0, 0), TileType.NORMAL)
        m.set_wall((0, 0), Dir.N, False)
        m.obstacles[(0, 1)] = Obstacle((0, 1), -10.7, 0.0, 3.3)
        return m

    def test_obstacle_tile_is_neither_target_nor_path(self):
        m = self.maze()
        self.assertNotIn((0, 1), m.frontier())
        self.assertIsNone(plan_path(m, (0, 0), Dir.N, {(0, 1)}))

    def test_to_map(self):
        self.assertEqual(to_map(5, 2, Dir.N), (5, 2))
        self.assertEqual(to_map(5, 2, Dir.E), (2, -5))
        self.assertEqual(to_map(5, 2, Dir.S), (-5, -2))
        self.assertEqual(to_map(5, 2, Dir.W), (-2, 5))

    def test_blocked_turn_is_not_planned(self):
        m = self.maze()
        m.no_turn.add((0, 0))
        self.assertIsNone(plan_path(m, (0, 0), Dir.E, {(0, -1)}))

    def test_only_unvisited_tiles_get_an_obstacle(self):
        explorer = Explorer(mock.Mock(**{"time.return_value": 0.0}))
        explorer.maze.mark_visited((0, 0), TileType.NORMAL)
        explorer.maze.mark_visited((0, 1), TileType.NORMAL)
        seen = obstacle.Sighting(-10.7, 30.0, 3.3, -20.0)
        self.assertFalse(explorer._add_obstacle(Dir.N, seen, "kontakt"))    # (0, 1) ist befahren: der Weg zurück bleibt frei
        self.assertTrue(explorer._add_obstacle(Dir.E, seen, "kontakt"))
        self.assertEqual(list(explorer.maze.obstacles), [(1, 0)])
        self.assertIs(explorer.maze.wall((0, 0), Dir.E), False)


def corridor_with_can(dx: float, dy: float) -> SimWorld:
    """Fünf Kacheln Gang nach Osten, Dose in der dritten, `dx`/`dy` cm ab deren Mitte."""
    return SimWorld.from_dict({"width": 5, "height": 1, "start": [0, 0], "start_dir": "E",
                               "tiles": [{"x": x, "y": 0} for x in range(5)],
                               "obstacles": [{"x": 75 + dx, "y": 15 + dy, "r": 3.3}]})


class SimTest(unittest.TestCase):
    def run_world(self, world, assist=True, seed=0):
        with mock.patch.object(config, "OBSTACLE_ASSIST", assist):
            hw = SimHardware(world, noise=True, slip=True)
            hw.body.rng = random.Random(seed)
            hw.ultrasonic.rng = random.Random(seed + 1000)
            robot = SimDrivingRobot(hw)
            explorer = Explorer(robot)
            robot.start_clock()
            explorer.run()
        return explorer, hw

    def test_can_against_the_wall_is_mapped_once_and_avoided(self):
        explorer, hw = self.run_world(corridor_with_can(-8, -10.7))
        self.assertEqual(len(explorer.maze.obstacles), 1)
        tile, ob = next(iter(explorer.maze.obstacles.items()))
        self.assertEqual(tile, (0, 2))          # Karte: Startrichtung ist Norden
        self.assertAlmostEqual(ob.dx, 10.7, delta=1.0)
        self.assertAlmostEqual(ob.dy, -8.0, delta=4.0)
        self.assertLessEqual(hw.body.contacts, 1)
        self.assertEqual(hw.body.lop, 0)
        self.assertEqual(explorer.pos, (0, 0))
        self.assertNotIn(tile, explorer.maze.visited)

    def test_without_assist_nothing_is_mapped(self):
        explorer, _ = self.run_world(corridor_with_can(-8, -10.7), assist=False)
        self.assertEqual(explorer.maze.obstacles, {})


if __name__ == "__main__":
    unittest.main()
