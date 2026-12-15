"""Tests für den Seitenversatz im 2. (vollen) Rückzug (hardware/robot.py, config.SIDESTEP_*): Rutscht der Roboter vorne, obwohl das Echo
vorne weit ist (dünne Kante, die der Ultraschall nicht sieht), versetzt er sich seitlich statt dieselbe Linie nochmal zu fahren."""
import unittest
from unittest import mock

import config
from tests.fakes import FACE, TILE, Body, FakeColor, FakeUltrasonic, robot_for
from tests.test_robot import NoReadyUltrasonic, SlipMotors


class SideUltrasonic(NoReadyUltrasonic):
    """Seitenwerte frei wählbar (None = kein Echo), vorne wie gewohnt."""

    def __init__(self, body, left=30.0, right=30.0):
        super().__init__(body)
        self.sides = {"left": left, "right": right}

    def measure(self, side):
        if side == "front":
            return FakeUltrasonic.measure(self, side)
        self.last[side] = self.sides[side]
        return self.sides[side]


class SidestepTest(unittest.TestCase):
    def run_forward(self, wall_cm=FACE + 2 * TILE, left=30.0, right=30.0, assist=True, touching=None):
        body = Body(wall_cm=wall_cm)
        us = SideUltrasonic(body, left, right)
        if touching:                            # eine Seite schleift an der Wand (Rückzugsgrund "schleift")
            us.sides[touching] = 2.0
            us.ready = lambda: True
        robot = robot_for(SlipMotors(body, 2.0), us, FakeColor(body))
        seen, calls = [], []
        robot.trace = lambda what, **v: seen.append((what, v))
        rotate, drive = robot._rotate, robot.drive_cm
        robot._rotate = lambda deg, **kw: (calls.append(("dreht", round(deg, 1))), rotate(deg, **kw))[1]
        robot.drive_cm = lambda cm: (calls.append(("fährt", round(cm, 1))), drive(cm))[1]
        with mock.patch.object(config, "SIDESTEP_ASSIST", assist):
            result = robot.forward(set())
        return result, seen, calls

    @staticmethod
    def steps(seen):
        return [what for what, _ in seen]

    def test_sidestep_runs_towards_the_freer_side(self):
        _, seen, calls = self.run_forward(left=20.0, right=35.0)
        steps = [v for what, v in seen if what == "seitenversatz"]
        self.assertEqual(len(steps), 1)
        self.assertEqual(steps[0]["seite"], "right")
        self.assertEqual(steps[0]["cm"], config.SIDESTEP_CM)
        self.assertEqual((steps[0]["links"], steps[0]["rechts"]), (20.0, 35.0))
        self.assertIsNotNone(steps[0]["front"])
        i = calls.index(("dreht", 90.0))
        self.assertEqual(calls[i + 1], ("fährt", round(config.SIDESTEP_CM, 1)))
        self.assertEqual(calls[i + 2], ("dreht", -90.0))
        # nach "neu_gemessen" und vor dem Weiterfahren
        self.assertLess(self.steps(seen).index("neu_gemessen"), self.steps(seen).index("seitenversatz"))

    def test_sidestep_to_the_left(self):
        _, seen, calls = self.run_forward(left=40.0, right=20.0)
        self.assertEqual([v["seite"] for what, v in seen if what == "seitenversatz"], ["left"])
        i = calls.index(("dreht", -90.0))
        self.assertEqual(calls[i + 1], ("fährt", round(config.SIDESTEP_CM, 1)))
        self.assertEqual(calls[i + 2], ("dreht", 90.0))

    def test_near_front_echo_changes_nothing(self):
        near = self.run_forward(wall_cm=FACE + 20.0)
        base = self.run_forward(wall_cm=FACE + 20.0, assist=False)
        self.assertNotIn("seitenversatz", self.steps(near[1]))
        self.assertEqual(near[2], base[2])
        self.assertEqual(self.steps(near[1]), self.steps(base[1]))

    def test_assist_off_changes_nothing(self):
        off = self.run_forward(assist=False)
        self.assertNotIn("seitenversatz", self.steps(off[1]))
        self.assertTrue(any(what == "neu_gemessen" for what, _ in off[1]))
        self.assertNotIn(("dreht", 90.0), off[2])
        self.assertNotIn(("dreht", -90.0), off[2])

    def test_no_free_side_changes_nothing(self):
        for left, right in ((5.0, 8.0), (None, None), (11.9, None)):
            with self.subTest(left=left, right=right):
                res = self.run_forward(left=left, right=right)
                self.assertNotIn("seitenversatz", self.steps(res[1]))
                self.assertNotIn(("dreht", 90.0), res[2])
                self.assertNotIn(("dreht", -90.0), res[2])

    def test_grinding_never_triggers_a_sidestep(self):
        _, seen, calls = self.run_forward(touching="left")
        self.assertTrue(any(what == "schleift" for what, _ in seen))
        self.assertNotIn("seitenversatz", self.steps(seen))
        self.assertNotIn(("dreht", 90.0), calls)
        self.assertNotIn(("dreht", -90.0), calls)


if __name__ == "__main__":
    unittest.main()
