"""Kachelgröße am Start ausmessen (Regelwerk 2027 Final 4.1.2: Gang 26-32 cm, Raster 28-34 cm): Messung aus links + rechts, Median, Festlegen, Rückstellung je Lauf."""
import statistics
import unittest

import config
from hardware.robot import RealRobot
from tests.fakes import Body, FakeColor, FakeMotors, FakeUltrasonic


class FixedUltrasonic(FakeUltrasonic):
    """Liefert vorgegebene Werte (front, left, right) wie `read_all`."""

    def __init__(self, body, values=None):
        super().__init__(body)
        self.values = values or {"front": 20.0, "left": 5.0, "right": 5.0}

    def read_all(self, n=1):
        self.last = dict(self.values)
        return dict(self.values)

    def median_fast(self, side, n=3):
        return self.values[side]


def sides_for(tile: float, offset: float = 0.0) -> tuple[float, float]:
    """links/rechts, die ein Roboter in einer Kachel der Größe `tile` misst (offset > 0: weiter nach rechts versetzt)."""
    gap = tile - config.WALL_THICKNESS_CM
    total = gap - (config.ROBOT_WIDTH_CM - 2 * config.US_SIDE_INSET_CM)
    return total / 2 + offset, total / 2 - offset


class TileSizeTest(unittest.TestCase):
    def setUp(self):
        config.apply_tile_size(config.DEFAULT_TILE_SIZE_CM)
        self.addCleanup(config.apply_tile_size, config.DEFAULT_TILE_SIZE_CM)
        body = Body(wall_cm=None)
        self.us = FixedUltrasonic(body)
        self.robot = RealRobot(FakeMotors(body), self.us, FakeColor(body))
        self.seen = []
        self.robot.trace = lambda what, **v: self.seen.append((what, v))

    def measure(self, left, right, front=20.0):
        self.us.values = {"front": front, "left": left, "right": right}
        self.robot._wall_values = None
        self.robot._front_fresh = None
        self.robot.read_walls()

    def test_default_30_unchanged(self):
        self.measure(*sides_for(30.0))
        self.assertEqual(config.TILE_SIZE_CM, 30.0)

    def test_measures_28_at_start_regardless_of_offset(self):
        self.measure(*sides_for(28.0, offset=1.5))          # nicht mittig: die Summe zählt
        self.assertAlmostEqual(config.TILE_SIZE_CM, 28.0, places=1)
        self.assertAlmostEqual(config.SIDE_CENTER_CM, sides_for(28.0)[0], places=1)
        self.assertAlmostEqual(self.robot.corridor_cm, config.CORRIDOR_CM)       # Gangbreite der Lenkung folgt

    def test_derived_values_follow(self):
        config.apply_tile_size(32.0)
        self.assertAlmostEqual(config.FRONT_CENTER_CM, (32 - config.WALL_THICKNESS_CM) / 2 - (config.ROBOT_LENGTH_CM / 2 - config.US_FRONT_INSET_CM))
        self.assertAlmostEqual(config.CORRIDOR_MAX_CM, config.CORRIDOR_CM + 16.0)

    def test_one_wall_or_open_room_does_not_count(self):
        self.measure(5.0, 40.0)                              # rechts offen
        self.measure(None, 5.0)                              # links kein Echo
        self.measure(25.0, 25.0)                             # breiter Raum: Summe weit über der Spanne
        self.assertEqual(config.TILE_SIZE_CM, 30.0)
        self.assertFalse([w for w, _ in self.seen if w == "kachel"])

    def test_median_of_samples_then_frozen(self):
        tiles = [28.0, 28.4, 27.8, 28.2, 31.5, 28.1, 27.9, 28.3, 28.0, 33.0][:config.TILE_SAMPLES]   # zwei Ausreißer zählen nicht
        for tile in tiles:
            self.measure(*sides_for(tile))
        self.assertAlmostEqual(self.seen[-1][1]["schätzung"], statistics.median(tiles), places=1)
        self.assertAlmostEqual(config.TILE_SIZE_CM, statistics.median(tiles), delta=config.TILE_APPLY_MIN_DELTA_CM)
        self.assertEqual(len([w for w, _ in self.seen if w == "kachel"]), config.TILE_SAMPLES)
        self.measure(*sides_for(33.0))                       # danach bleibt das Maß fest
        self.assertEqual(len([w for w, _ in self.seen if w == "kachel"]), config.TILE_SAMPLES)

    def test_even_count_takes_the_mean_of_the_middle_two(self):
        """Durchsicht 2026-12-02: bei 2 Messungen zählte die größere statt des Mittels."""
        self.measure(*sides_for(28.0))
        self.measure(*sides_for(29.0))
        self.assertAlmostEqual(self.seen[-1][1]["schätzung"], 28.5, places=1)

    def test_noise_below_threshold_not_applied(self):
        self.measure(*sides_for(30.2))
        self.assertEqual(config.TILE_SIZE_CM, 30.0)

    def test_result_clamped_to_allowed_range(self):
        self.measure(*sides_for(27.5))                       # unter 28 (Rauschen): zählt, wird auf 28 begrenzt
        self.assertAlmostEqual(config.TILE_SIZE_CM, 28.0, places=1)

    def test_start_clock_and_new_robot_restore_default(self):
        self.measure(*sides_for(28.0))
        self.assertAlmostEqual(config.TILE_SIZE_CM, 28.0, places=1)
        self.robot.start_clock()
        self.assertEqual(config.TILE_SIZE_CM, 30.0)
        self.assertAlmostEqual(self.robot.corridor_cm, config.CORRIDOR_CM)
        self.measure(*sides_for(28.0))
        self.assertAlmostEqual(config.TILE_SIZE_CM, 28.0, places=1)
        body = Body(wall_cm=None)
        RealRobot(FakeMotors(body), FakeUltrasonic(body), FakeColor(body))        # neuer Roboter beginnt wieder bei 30
        self.assertEqual(config.TILE_SIZE_CM, 30.0)

    def test_switched_off(self):
        config.TILE_AUTO = False
        self.addCleanup(setattr, config, "TILE_AUTO", True)
        self.measure(*sides_for(28.0))
        self.assertEqual(config.TILE_SIZE_CM, 30.0)

    def test_sensors_report_tile_size(self):
        self.measure(*sides_for(28.0))
        self.assertAlmostEqual(self.robot.sensors()["tile_cm"], 28.0, places=1)


if __name__ == "__main__":
    unittest.main()
