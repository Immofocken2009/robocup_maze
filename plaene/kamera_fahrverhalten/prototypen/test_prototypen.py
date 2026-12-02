"""Tests der Prototypen mit synthetischen Bildern (kein Kamerazugriff nötig).

  python3 plaene/kamera_fahrverhalten/prototypen/test_prototypen.py
"""
import os
import sys
import unittest

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.abspath(os.path.join(HERE, "..", "..", "..")))

import consistency  # noqa: E402
import egomotion  # noqa: E402
import geometry  # noqa: E402


def texture(h=480, w=640, seed=1):
    """Glatte Zufallsstruktur (Flecken, Kanten), grob wie ein Labyrinthbild mit Fugen und Schatten."""
    rng = np.random.default_rng(seed)
    img = rng.normal(0, 1, (h, w)).astype(np.float32)
    k = np.ones(9, np.float32) / 9
    for _ in range(2):
        img = np.apply_along_axis(lambda r: np.convolve(r, k, "same"), 1, img)
        img = np.apply_along_axis(lambda r: np.convolve(r, k, "same"), 0, img)
    img = (img - img.min()) / (img.max() - img.min()) * 160 + 40
    img[::37, :] -= 40      # Fugen
    img[:, ::53] -= 30
    return img


def sample(img, tx, ty, zoom, out_h=240, out_w=320):
    """Bild nach dem Modell erzeugen: Ausschnitt, dessen Inhalt um (tx, ty) wandert und sich um `zoom` dehnt (bilinear)."""
    yy, xx = np.mgrid[0:out_h, 0:out_w].astype(np.float32)
    cx, cy = (out_w - 1) / 2, (out_h - 1) / 2
    # Zielpunkt p zeigt Inhalt, der vorher bei p − (t + zoom·(p − c)) lag (zoom klein)
    sx = cx + (xx - cx - tx) / (1 + zoom) + (img.shape[1] - out_w) / 2
    sy = cy + (yy - cy - ty) / (1 + zoom) + (img.shape[0] - out_h) / 2
    x0 = np.clip(np.floor(sx).astype(int), 0, img.shape[1] - 2)
    y0 = np.clip(np.floor(sy).astype(int), 0, img.shape[0] - 2)
    fx, fy = sx - x0, sy - y0
    return ((1 - fx) * (1 - fy) * img[y0, x0] + fx * (1 - fy) * img[y0, x0 + 1]
            + (1 - fx) * fy * img[y0 + 1, x0] + fx * fy * img[y0 + 1, x0 + 1]).astype(np.float32)


class EgomotionTest(unittest.TestCase):
    def setUp(self):
        self.img = texture()

    def pair(self, tx, ty, zoom, noise=0.0, k=2):
        a = sample(self.img, 0, 0, 0)
        b = sample(self.img, tx, ty, zoom)
        if noise:
            rng = np.random.default_rng(5)
            a = a + rng.normal(0, noise, a.shape).astype(np.float32)
            b = b + rng.normal(0, noise, b.shape).astype(np.float32)
        return egomotion.downscale(a, k), egomotion.downscale(b, k)

    def test_phase_shift_finds_large_shift(self):
        for tx in (-30, -7.5, 0, 3.25, 15):       # Pixel im 320er Bild; 15 px entsprechen ca. 2,7° Drehung
            a, b = self.pair(tx, 0, 0)
            dx, dy, peak = egomotion.phase_shift(a, b)
            self.assertAlmostEqual(dx * 2, tx, delta=0.7, msg=f"tx={tx}")
            self.assertAlmostEqual(dy, 0, delta=0.4)
            self.assertGreater(peak, 0.1)

    def test_motion_recovers_shift_and_zoom(self):
        for tx, ty, zoom in ((6.0, 0.0, 0.0), (0.0, 0.0, 0.02), (-12.0, 2.0, 0.01), (0.0, 0.0, -0.02)):
            a, b = self.pair(tx, ty, zoom)
            m = egomotion.motion(a, b)
            self.assertAlmostEqual(m["dx"] * 2, tx, delta=0.8, msg=str((tx, ty, zoom)))
            self.assertAlmostEqual(m["dy"] * 2, ty, delta=0.8)
            self.assertAlmostEqual(m["zoom"], zoom, delta=0.01)

    def test_standing_gives_zero_with_sensor_noise(self):
        a, b = self.pair(0, 0, 0, noise=2.0)
        m = egomotion.motion(a, b)
        self.assertLess(abs(m["dx"]), 0.1)
        self.assertLess(abs(m["dy"]), 0.1)
        self.assertLess(abs(m["zoom"]), 0.004)

    def test_flat_image_has_no_energy(self):
        flat = np.full((120, 160), 128, np.float32)
        m = egomotion.motion(flat, flat.copy())
        self.assertEqual(m["n"], 0)
        self.assertLess(m["energy"], 0.01)

    def test_speed_forward_zoom_is_in_range(self):
        # Roboter 13 cm/s, Bild alle 1/15 s = 0,87 cm; Wand in 20 cm Abstand: Zoom = 0,87/20 = 4,3 % je Bild
        a, b = self.pair(0, 0, 0.043)
        self.assertAlmostEqual(egomotion.motion(a, b)["zoom"], 0.043, delta=0.012)


class GeometryTest(unittest.TestCase):
    def test_focal_and_fov(self):
        self.assertAlmostEqual(geometry.F, 314.0, delta=0.5)
        self.assertAlmostEqual(geometry.VFOV_DEG, 41.8, delta=0.2)

    def test_round_trip_distance(self):
        for h, p in ((4.5, 0), (4.5, 10), (8, 15)):
            for d in (15, 20, 30, 40):
                v = geometry.front_wall_row(d, h, p)
                self.assertAlmostEqual(geometry.distance_from_row(v, h, p), d, delta=0.01)

    def test_nearest_floor_matches_bottom_row(self):
        z = geometry.nearest_floor_cm(4.5, 0)
        self.assertAlmostEqual(geometry.project(0, z, 4.5, 0)[1], geometry.H / 2, delta=0.5)

    def test_yaw_sensitivity(self):
        self.assertAlmostEqual(geometry.yaw_px_per_deg(), 5.48, delta=0.02)


def run(judge, seconds, dt=0.1, **kw):
    """Szenario mit festen Werten abspielen, liefert die Zustandsfolge."""
    t0 = judge.verdict.since if getattr(judge, "_t", None) is None else judge._t
    out = []
    n = int(round(seconds / dt))
    for i in range(n):
        t = t0 + (i + 1) * dt
        judge._t = t
        out.append(judge.update(consistency.Sample(t=t, **kw)).state)
    return out


GOOD_CAM = {"dx": 0.0, "dy": 0.0, "zoom": 0.6, "peak": 0.2, "energy": 5.0}
STILL_CAM = {"dx": 0.0, "dy": 0.0, "zoom": 0.0, "peak": 0.2, "energy": 5.0}


class ConsistencyTest(unittest.TestCase):
    def judge(self):
        j = consistency.MotionJudge()
        j._t = None
        return j

    def test_normal_drive_stays_ok(self):
        j = self.judge()
        self.assertEqual(set(run(j, 3, cmd="forward", enc_cmps=13, enc_dps=0, gyro_dps=1.0, cam=GOOD_CAM, us_front_cmps=-12)), {"ok"})

    def test_stuck_forward_detected_after_confirm_time(self):
        j = self.judge()
        states = run(j, 2, cmd="forward", enc_cmps=13, enc_dps=0, gyro_dps=0.5, cam=STILL_CAM, us_front_cmps=0.2)
        self.assertEqual(states[0], "ok")                                   # nicht sofort
        self.assertEqual(states[-1], "festgefahren")
        first = states.index("festgefahren")
        self.assertTrue(3 <= first <= 6, first)                             # nach ca. 0,4 s

    def test_short_blip_is_ignored(self):
        j = self.judge()
        run(j, 1, cmd="forward", enc_cmps=13, enc_dps=0, gyro_dps=0.5, cam=GOOD_CAM, us_front_cmps=-12)
        blip = run(j, 0.2, cmd="forward", enc_cmps=13, enc_dps=0, gyro_dps=0.5, cam=STILL_CAM, us_front_cmps=0.0)
        after = run(j, 1, cmd="forward", enc_cmps=13, enc_dps=0, gyro_dps=0.5, cam=GOOD_CAM, us_front_cmps=-12)
        self.assertEqual(set(blip + after), {"ok"})

    def test_clears_after_free(self):
        j = self.judge()
        run(j, 1.5, cmd="forward", enc_cmps=13, enc_dps=0, gyro_dps=0.5, cam=STILL_CAM, us_front_cmps=0.0)
        self.assertEqual(j.verdict.state, "festgefahren")
        states = run(j, 1.0, cmd="forward", enc_cmps=13, enc_dps=0, gyro_dps=0.5, cam=GOOD_CAM, us_front_cmps=-12)
        self.assertEqual(states[-1], "ok")

    def test_camera_without_structure_is_not_trusted(self):
        blind = {"dx": 0.0, "dy": 0.0, "zoom": 0.0, "peak": 0.01, "energy": 0.1}
        j = self.judge()
        states = run(j, 2, cmd="forward", enc_cmps=13, enc_dps=0, gyro_dps=0.5, cam=blind, us_front_cmps=-12)
        self.assertEqual(set(states), {"ok"})                               # US sieht Bewegung, Kamera zählt nicht

    def test_without_camera_the_judge_claims_nothing_about_translation(self):
        j = self.judge()
        states = run(j, 2, cmd="forward", enc_cmps=13, enc_dps=0, gyro_dps=0.5, cam=None, us_front_cmps=0.1)
        self.assertEqual(states[-1], "ok")          # das macht im Fahrcode schon _front_slips

    def test_stuck_in_open_space_without_front_wall(self):
        j = self.judge()
        states = run(j, 2, cmd="forward", enc_cmps=13, enc_dps=0, gyro_dps=0.5, cam=STILL_CAM, us_front_cmps=None)
        self.assertEqual(states[-1], "festgefahren")    # hier sieht nur die Kamera es

    def test_camera_still_but_ultrasonic_moving_is_a_conflict_not_an_alarm(self):
        j = self.judge()
        states = run(j, 2, cmd="forward", enc_cmps=13, enc_dps=0, gyro_dps=0.5, cam=STILL_CAM, us_front_cmps=-12)
        self.assertEqual(set(states), {"ok"})
        self.assertIn("widerspruch", j.verdict.evidence)

    def test_turn_that_does_not_turn(self):
        j = self.judge()
        states = run(j, 1.5, cmd="turn", enc_cmps=0, enc_dps=40, gyro_dps=0.5, cam=STILL_CAM)
        self.assertEqual(states[-1], "dreht_nicht")

    def test_normal_turn_is_ok(self):
        cam = {"dx": -230.0, "dy": 0.0, "zoom": 0.0, "peak": 0.2, "energy": 5.0}
        j = self.judge()
        self.assertEqual(set(run(j, 2, cmd="turn", enc_cmps=0, enc_dps=42, gyro_dps=42, cam=cam)), {"ok"})

    def test_unexpected_rotation_while_driving(self):
        j = self.judge()
        states = run(j, 1.5, cmd="forward", enc_cmps=13, enc_dps=0, gyro_dps=25.0, cam=GOOD_CAM, us_front_cmps=-8)
        self.assertEqual(states[-1], "dreht_komisch")

    def test_pushed_by_hand(self):
        cam = {"dx": 90.0, "dy": 0.0, "zoom": 0.3, "peak": 0.2, "energy": 5.0}
        j = self.judge()
        states = run(j, 1.5, cmd="idle", enc_cmps=0, enc_dps=0, gyro_dps=15.0, cam=cam)
        self.assertEqual(states[-1], "geschoben")


class AnalyseLaufTest(unittest.TestCase):
    """Ende-zu-Ende: eine künstliche Aufzeichnung mit bekannter Bewegung (Stand, Fahrt, Drehung, Festfahren) auswerten."""

    def make_run(self, directory):
        import gzip
        import io
        import json
        from pathlib import Path
        from PIL import Image
        import config
        img = texture(h=480, w=1700, seed=3)
        fps, dt = 10, 0.1
        cam_bytes, records, t = bytearray(), [], 0.0
        zoom_t, shift_pos = 0.0, 0.0
        enc_cm = 0.0
        turn_deg = 0.0
        gyro = 0.0
        # Abschnitte (Sekunden): stehen, fahren, drehen, festfahren (Encoder laufen, Bild steht), fahren
        plan = [("stehen", 2), ("fahren", 2), ("drehen", 2), ("festfahren", 2), ("fahren", 2)]
        for name, seconds in plan:
            for _ in range(int(seconds * fps)):
                t = round(t + dt, 3)
                v = 13.0 if name in ("fahren", "festfahren") else 0.0
                w = 42.0 if name == "drehen" else 0.0
                enc_cm += v * dt
                turn_deg += w * dt
                gyro += w * dt
                zoom_rate = 0.6 if name == "fahren" else 0.0
                tx = -5.48 * w * dt                     # Drehung nach rechts: Inhalt wandert nach links
                zoom_t += zoom_rate * dt
                zoom_pos = float(np.exp(zoom_t)) - 1
                shift_pos += tx
                frame = sample(img, shift_pos, 0, zoom_pos)
                buf = io.BytesIO()
                Image.fromarray(np.clip(frame, 0, 255).astype(np.uint8)).convert("RGB").save(buf, "JPEG", quality=90)
                records.append({"k": "cam", "t": t, "ct": t, "off": len(cam_bytes), "len": buf.tell(), "w": 320, "h": 240,
                                "det": {"w": 320, "h": 240, "brightness": 100.0, "dark": False, "vertical_edges": [], "lines": [],
                                        "motion": 0.0, "moving": False, "patch": {}}})
                cam_bytes += buf.getvalue()
                deg = enc_cm * config.MOTOR_DEG_PER_CM
                l = deg + turn_deg / 90 * config.MOTOR_DEG_PER_90
                r = deg - turn_deg / 90 * config.MOTOR_DEG_PER_90
                records.append({"k": "io", "t": t, "src": "motors.positions", "a": [], "r": [l, r]})
                records.append({"k": "io", "t": t, "src": "gyro.poll", "a": [True], "r": gyro})
                us = 60.0 - (enc_cm if name != "festfahren" else 0.0) % 40
                records.append({"k": "io", "t": t, "src": "us.measure", "a": ["front"], "r": us if name != "festfahren" else 30.0})
        records.append({"k": "calc", "t": 6.5, "what": "rutscht", "erwartet": 5.0, "gemessen": 0.0})
        records.append({"k": "end", "t": t})
        path = Path(directory) / "test.jsonl.gz"
        with gzip.open(path, "wt", encoding="utf-8") as f:
            for rec in records:
                f.write(json.dumps(rec) + "\n")
        (Path(directory) / "test.cam").write_bytes(bytes(cam_bytes))
        return path

    def test_end_to_end(self):
        import tempfile
        import analyse_lauf
        with tempfile.TemporaryDirectory() as d:
            path = self.make_run(d)
            run = analyse_lauf.Run(path)
            rows = analyse_lauf.build_rows(run)
            self.assertGreater(len(rows), 80)
            by = {}
            for r in rows:
                by.setdefault(analyse_lauf.segment(r), []).append(r)
            # Drehung: Verschiebung ca. −230 px/s, Gyro und Kamera passen zusammen
            turning = [r for r in by["drehen"] if r["energy"] > 1]
            self.assertGreater(len(turning), 10)
            self.assertAlmostEqual(float(np.median([r["dx"] for r in turning])), -230.0, delta=40)
            # Fahrt: Ausdehnung ca. 0,6 je Sekunde
            driving = [r for r in by["fahren"] if r["zoom"] > 0.3]
            self.assertGreater(len(driving), 10)
            text = analyse_lauf.summary(rows, consistency.Params())
            self.assertIn("Eichung Drehsensor", text)
            report = analyse_lauf.judge_run(rows, [(6.5, "rutscht")], consistency.Params())
            self.assertIn("festgefahren", report)
            self.assertNotIn("von der Kamera NICHT gemeldet", report)


if __name__ == "__main__":
    unittest.main()
