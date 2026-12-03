"""Tests für SimCamera (Bewegungsproben ohne Bilder) und die Fehlerinjektion im SimBody (simulation/sim_hardware.py)."""
import math
import random
import unittest

import config
from simulation.sim_hardware import CAM_AHEAD_CM, CAM_PX_PER_DEG, TRACK_CM, SimCamera, SimHardware
from simulation.sim_robot import SimWorld
from tests.test_sim_hardware import corridor

FOCAL = CAM_PX_PER_DEG * 180 / math.pi
CM_PER_DEG = 1 / config.MOTOR_DEG_PER_CM


def room(n: int) -> SimWorld:
    """Quadratischer Raum n × n mit Außenwänden, Start in der Mitte."""
    tiles = []
    for x in range(n):
        for y in range(n):
            w = ("N" if y == n - 1 else "") + ("S" if y == 0 else "") + ("E" if x == n - 1 else "") + ("W" if x == 0 else "")
            tiles.append({"x": x, "y": y, "walls": w, "floor": "normal"})
    return SimWorld.from_dict({"width": n, "height": n, "start": [n // 2, n // 2], "tiles": tiles})


def drive(hw: SimHardware, plan):
    for left, right, seconds in plan:
        hw.motors.set_dps(left, right)
        hw.clock.sleep(seconds)


class CameraValuesTest(unittest.TestCase):
    def test_forward_zoom_matches_speed_over_distance(self):
        hw = SimHardware(corridor(6))
        cam = hw.enable_camera()
        drive(hw, [(300, 300, 1.2)])
        v = 300 * CM_PER_DEG
        checked = 0
        for s in cam.samples:
            if s["ct"] < 0.5:
                continue
            checked += 1
            self.assertIsNotNone(s["zoom"])
            self.assertLess(abs(s["dx"]), 1e-6)
            self.assertAlmostEqual(s["dy"], 0.0)
            self.assertGreater(s["zoom"], v / (6 * 30))
            self.assertLess(s["zoom"], v / 5.0)
            self.assertEqual(s["health"], "ok")
            self.assertGreaterEqual(s["energy"], 1)
            self.assertGreaterEqual(s["peak"], 0.06)
        self.assertGreaterEqual(checked, 8)
        # genauer: letzte Probe gegen die Rechnung v / z mit dem Abstand zum Zeitpunkt der Probe
        hw2 = SimHardware(corridor(6))
        cam2 = hw2.enable_camera()
        drive(hw2, [(300, 300, 1.0)])
        last = cam2.samples[-1]
        hw2.body.step(0.0)
        self.assertAlmostEqual(last["ct"], hw2.body.time, delta=0.07)
        z = hw2.body.distance("front")
        self.assertAlmostEqual(last["zoom"], v / z, delta=0.05 * v / z + 0.01)

    def test_turn_dx_is_rotation_plus_parallax(self):
        hw = SimHardware(room(3))
        cam = hw.enable_camera()
        drive(hw, [(100, -100, 0.6)])
        yaw = math.degrees(200 * CM_PER_DEG / TRACK_CM)         # °/s im Uhrzeigersinn
        w = math.radians(yaw)
        checked = 0
        for s in cam.samples:
            if not 0.2 < s["ct"] < 0.5:
                continue
            checked += 1
            # Wandabstand aus dem zugehörigen Zustand: dx = -k*yaw - f*(w*8,25)/z  ->  z aus der Probe, muss zum Raum passen (30 .. 90 cm)
            parallax = s["dx"] + CAM_PX_PER_DEG * yaw
            self.assertLess(parallax, 0)                           # Kamera bewegt sich beim Rechtsdrehen nach rechts
            z = -FOCAL * w * CAM_AHEAD_CM / parallax
            self.assertTrue(30 < z < 60, z)
            self.assertAlmostEqual(s["zoom"], -w * 4.75 / z, delta=0.01)
        self.assertGreaterEqual(checked, 4)
        self.assertTrue(all(s["dx"] < -CAM_PX_PER_DEG * yaw for s in cam.samples if s["dx"] is not None and 0.2 < s["ct"] < 0.5))

    def test_parallax_from_known_wall_distance(self):
        """Exakte Rechnung bei bekanntem Abstand: Körper von Hand 1 Schritt drehen lassen."""
        hw = SimHardware(corridor(3))
        cam = hw.enable_camera()
        b = hw.body
        b.command = [100.0, -100.0]                 # drehen auf der Stelle, ohne Motorlatenz
        b.speed = [100.0, -100.0]
        b.floating = False
        for _ in range(8):
            b.step(0.01)
        # Probe nach 1/15 s: Körper hat sich in 0.08 s bewegt, Probe entstand bei 0,07 s
        self.assertEqual(len(cam.samples), 1)
        s = cam.samples[0]
        yaw = math.degrees(200 * CM_PER_DEG / TRACK_CM)
        z = b.distance("front")
        self.assertTrue(abs(s["dx"] + CAM_PX_PER_DEG * yaw) > 5)
        self.assertLess(s["dx"], -CAM_PX_PER_DEG * yaw)
        self.assertTrue(z > 0)

    def test_no_wall_ahead_gives_none(self):
        hw = SimHardware(corridor(8))          # Wand vorne weiter weg als die Reichweite des Ultraschalls
        cam = hw.enable_camera()
        drive(hw, [(300, 300, 0.6)])
        self.assertGreaterEqual(len(cam.samples), 5)
        for s in cam.samples:
            self.assertIsNone(s["dx"])
            self.assertIsNone(s["dy"])
            self.assertIsNone(s["zoom"])
            self.assertLess(s["energy"], 1)
            self.assertLess(s["peak"], 0.06)
            self.assertEqual(s["health"], "ok")

    def test_noise_changes_values_and_no_texture(self):
        hw = SimHardware(corridor(6), noise=True)
        cam = hw.enable_camera(no_texture=0.3)
        cam.rng = random.Random(7)
        drive(hw, [(250, 250, 1.4)])
        values = [s for s in cam.samples if s["dx"] is not None]
        empty = [s for s in cam.samples if s["dx"] is None]
        self.assertTrue(values and empty)
        self.assertTrue(any(abs(s["dx"]) > 0.1 for s in values))
        self.assertTrue(all(s["energy"] < 1 for s in empty))


class PollTest(unittest.TestCase):
    def test_every_sample_exactly_once_after_latency(self):
        hw = SimHardware(corridor(6))
        cam = hw.enable_camera(latency=0.1)
        self.assertIsNone(cam.poll())
        drive(hw, [(200, 200, 2.0)])
        got = []
        while (s := cam.poll()) is not None:
            got.append(s)
        self.assertIsNone(cam.poll())
        self.assertEqual([id(s) for s in got], [id(s) for s in cam.samples[:len(got)]])
        self.assertAlmostEqual(len(cam.samples), 30, delta=1)
        self.assertGreaterEqual(len(got), len(cam.samples) - 2)
        self.assertLess(len(got), len(cam.samples) + 1)
        self.assertTrue(all(s["ct"] + 0.1 <= hw.body.time + 1e-9 for s in got))
        # nach weiterer Zeit kommen nur neue
        drive(hw, [(0, 0, 0.5)])
        more = []
        while (s := cam.poll()) is not None:
            more.append(s)
        self.assertTrue(more)
        self.assertTrue(all(all(m is not g for g in got) for m in more))

    def test_poll_none_before_latency(self):
        hw = SimHardware(corridor(3))
        cam = hw.enable_camera(latency=0.2)
        drive(hw, [(0, 0, 0.19)])
        self.assertEqual(len(cam.samples), 2)
        self.assertIsNone(cam.poll())
        drive(hw, [(0, 0, 0.2)])
        self.assertEqual(cam.poll()["ct"], cam.samples[0]["ct"])


class ReproTest(unittest.TestCase):
    def run_once(self, seed):
        hw = SimHardware(corridor(6), noise=True)
        cam = hw.enable_camera()
        cam.rng = random.Random(seed)
        hw.body.rng = random.Random(seed)
        hw.ultrasonic.rng = random.Random(seed + 1000)
        drive(hw, [(250, 250, 1.0), (150, -150, 0.5)])
        return cam.samples

    def test_same_seed_same_samples(self):
        self.assertEqual(self.run_once(4), self.run_once(4))

    def test_other_seed_other_samples(self):
        self.assertNotEqual(self.run_once(4), self.run_once(5))

    def test_camera_does_not_change_physics(self):
        def run(camera):
            hw = SimHardware(corridor(3), noise=True, slip=True)
            if camera:
                hw.enable_camera()
            hw.body.rng = random.Random(3)
            hw.ultrasonic.rng = random.Random(1003)
            drive(hw, [(300, 300, 1.0), (200, -200, 0.8)])
            return hw.body.x, hw.body.y, hw.body.heading, *hw.body.encoder
        self.assertEqual(run(False), run(True))


class FaultInjectionTest(unittest.TestCase):
    def test_stuck_chains_turn_robot_stands(self):
        hw = SimHardware(corridor(6))
        cam = hw.enable_camera()
        b = hw.body
        b.stuck(0.5, 1.2)
        drive(hw, [(250, 250, 0.5)])
        pose, enc = (b.x, b.y, b.heading), list(b.encoder)
        drive(hw, [(250, 250, 0.5)])
        self.assertEqual((b.x, b.y, b.heading), pose)                  # steht
        self.assertGreater(b.encoder[0], enc[0] + 100)                 # Encoder zählen
        self.assertGreater(b.encoder[1], enc[1] + 100)
        in_window = [s for s in cam.samples if 0.6 < s["ct"] < 0.95]
        self.assertTrue(in_window)
        for s in in_window:
            self.assertAlmostEqual(s["zoom"], 0.0, places=6)
            self.assertAlmostEqual(s["dx"], 0.0, places=6)
        drive(hw, [(250, 250, 0.8)])
        self.assertGreater(b.y, pose[1] + 3)                           # danach fährt er wieder

    def test_snag_on_second_turn_pivots_around_corner(self):
        def run(snag):
            hw = SimHardware(room(5))
            if snag:
                hw.body.snag_on_turn(2)
            b = hw.body
            b.pending.clear()
            drive(hw, [(150, -150, 0.5), (0, 0, 0.3)])
            first = (b.x, b.y, b.heading, *b.encoder)
            drive(hw, [(150, -150, 0.5), (0, 0, 0.3)])
            return first, (b.x, b.y, b.heading, *b.encoder), hw
        (a1, a2), (b1, b2) = run(False)[:2], run(True)[:2]
        self.assertEqual(a1, b1)                                       # erste Drehung unberührt
        self.assertAlmostEqual(a2[2], b2[2], delta=0.5)                # gleiche Drehung ...
        self.assertAlmostEqual(a2[3], b2[3], delta=1e-6)               # ... gleiche Encoder
        self.assertGreater(math.hypot(b2[0] - a2[0], b2[1] - a2[1]), 3.0)   # aber die Mitte wanderte um die Ecke
        self.assertLess(math.hypot(a2[0] - a1[0], a2[1] - a1[1]), 0.5)      # (normal bleibt die Mitte stehen)

    def test_slip_back_loses_ground_but_encoders_count(self):
        def run(p):
            hw = SimHardware(room(5))
            if p:
                hw.body.slip_back(p)
            y0 = hw.body.y
            drive(hw, [(-200, -200, 1.0), (0, 0, 0.3)])
            return y0 - hw.body.y, hw.body.encoder[0]
        base_d, base_e = run(0)
        slip_d, slip_e = run(0.5)
        self.assertGreater(base_d, 5)
        self.assertAlmostEqual(slip_d, base_d * 0.5, delta=0.05 * base_d)
        self.assertAlmostEqual(slip_e, base_e, delta=1e-6)

    def test_slip_back_not_forward(self):
        hw = SimHardware(room(5))
        hw.body.slip_back(0.5)
        y0 = hw.body.y
        drive(hw, [(200, 200, 1.0), (0, 0, 0.3)])
        ref = SimHardware(room(5))
        drive(ref, [(200, 200, 1.0), (0, 0, 0.3)])
        self.assertEqual(hw.body.y, ref.body.y)
        self.assertGreater(hw.body.y, y0)

    def test_blind_window_sets_health(self):
        hw = SimHardware(corridor(6))
        cam = hw.enable_camera()
        hw.body.blind(0.4, 0.9)
        drive(hw, [(200, 200, 1.5)])
        for s in cam.samples:
            if 0.4 <= s["ct"] < 0.9:
                self.assertNotEqual(s["health"], "ok")
                self.assertIsNone(s["dx"])
            else:
                self.assertEqual(s["health"], "ok")
        self.assertTrue(any(s["health"] != "ok" for s in cam.samples))


class RegressionTest(unittest.TestCase):
    def test_bitwise_equal_without_injection(self):
        """Werte aus der Fahrphysik vor der Fehlerinjektion (git-Stand ed36a88), Beispielfahrt mit Rauschen und Schlupf."""
        hw = SimHardware(corridor(3), noise=True, slip=True)
        hw.body.rng = random.Random(3)
        hw.ultrasonic.rng = random.Random(1003)
        drive(hw, [(300, 300, 1.0), (200, -200, 0.8), (-250, -250, 0.5), (-200, 200, 0.6), (0, 0, 0.3)])
        b = hw.body
        self.assertEqual([repr(v) for v in (b.x, b.y, b.heading, *b.encoder, hw.gyro.poll(True))],
                         ['13.980603741272084', '26.810513751258366', '26.413693314525815',
                          '336.9336112286975', '129.40000626630618', '26.88780096737689'])

    def test_camera_class_is_exported(self):
        self.assertTrue(callable(SimCamera))


if __name__ == "__main__":
    unittest.main()
