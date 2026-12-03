"""Tests der Eigenbewegung (vision/egomotion.py) und der Bild-Selbstprüfung (vision/health.py) mit synthetischen Bildern, ohne Kamera."""
import time
import unittest

try:
    import numpy as np
except ImportError:
    np = None

if np is not None:
    from vision import egomotion, health as vhealth


def texture(h=480, w=640, seed=1):
    """Glatte Zufallsstruktur (Flecken, Kanten), grob wie ein Labyrinthbild mit Fugen und Schatten."""
    rng = np.random.default_rng(seed)
    img = rng.normal(0, 1, (h, w)).astype(np.float32)
    k = np.ones(9, np.float32) / 9
    for _ in range(2):
        img = np.apply_along_axis(lambda r: np.convolve(r, k, "same"), 1, img)
        img = np.apply_along_axis(lambda r: np.convolve(r, k, "same"), 0, img)
    img = (img - img.min()) / (img.max() - img.min()) * 160 + 40
    img[::37, :] -= 40
    img[:, ::53] -= 30
    return img


def sample(img, tx, ty, zoom, out_h=240, out_w=320):
    """Bild nach dem Modell: Inhalt wandert um (tx, ty) und dehnt sich um `zoom` (bilinear)."""
    yy, xx = np.mgrid[0:out_h, 0:out_w].astype(np.float32)
    cx, cy = (out_w - 1) / 2, (out_h - 1) / 2
    sx = cx + (xx - cx - tx) / (1 + zoom) + (img.shape[1] - out_w) / 2
    sy = cy + (yy - cy - ty) / (1 + zoom) + (img.shape[0] - out_h) / 2
    x0 = np.clip(np.floor(sx).astype(int), 0, img.shape[1] - 2)
    y0 = np.clip(np.floor(sy).astype(int), 0, img.shape[0] - 2)
    fx, fy = sx - x0, sy - y0
    return ((1 - fx) * (1 - fy) * img[y0, x0] + fx * (1 - fy) * img[y0, x0 + 1]
            + (1 - fx) * fy * img[y0 + 1, x0] + fx * fy * img[y0 + 1, x0 + 1]).astype(np.float32)


@unittest.skipIf(np is None, "numpy fehlt")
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
        for tx in (-30, -7.5, 0, 3.25, 15):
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

    def test_probe_rates_on_320_px_reference(self):
        dt = 1 / 15
        for k in (1, 2):                      # 320x240 und 160x120 Eingabe: gleiche Raten
            a = sample(self.img, 0, 0, 0)
            b = sample(self.img, 6.0, 0, 0.02)
            if k == 2:
                a, b = egomotion.downscale(a, 2), egomotion.downscale(b, 2)
            p = egomotion.probe(a, b, 12.5, dt)
            self.assertEqual(set(p), {"ct", "dx", "dy", "zoom", "peak", "energy", "n", "health"})
            self.assertEqual(p["ct"], 12.5)
            self.assertEqual(p["health"], "ok")
            self.assertAlmostEqual(p["dx"], 6.0 / dt, delta=0.8 / dt, msg=f"k={k}")
            self.assertAlmostEqual(p["zoom"], 0.02 / dt, delta=0.01 / dt)
            self.assertAlmostEqual(p["dy"], 0.0, delta=0.8 / dt)

    def test_probe_standing_is_near_zero(self):
        a, b = self.pair(0, 0, 0, noise=2.0)
        p = egomotion.probe(a, b, 1.0, 1 / 15)
        self.assertLess(abs(p["dx"]), 3.0)
        self.assertLess(abs(p["zoom"]), 0.1)

    def test_probe_without_structure_gives_none(self):
        flat = np.full((120, 160), 128, np.float32)
        p = egomotion.probe(flat, flat.copy(), 3.0, 0.1)
        self.assertIsNone(p["dx"])
        self.assertIsNone(p["dy"])
        self.assertIsNone(p["zoom"])
        self.assertEqual(p["health"], "kein_gefuege")

    def test_probe_unrelated_images_gives_none_on_low_peak(self):
        a = egomotion.downscale(sample(texture(seed=1), 0, 0, 0), 2)
        b = egomotion.downscale(sample(texture(seed=2), 0, 0, 0), 2)
        p = egomotion.probe(a, b, 1.0, 0.1)
        if p["peak"] < egomotion.PEAK_MIN:
            self.assertIsNone(p["dx"])

    def test_probe_bad_dt_gives_none(self):
        a, b = self.pair(6, 0, 0)
        self.assertIsNone(egomotion.probe(a, b, 1.0, 0.0)["dx"])

    def test_timing_is_reported_and_small(self):
        for k in (2, 1):
            a, b = self.pair(5, 0, 0.01, k=k)
            t0 = time.perf_counter()
            for _ in range(5):
                egomotion.probe(a, b, 0.0, 0.07)
            ms = (time.perf_counter() - t0) / 5 * 1000
            self.assertLess(ms, 200, f"{ms:.1f} ms bei {a.shape}")


@unittest.skipIf(np is None, "numpy fehlt")
class HealthTest(unittest.TestCase):
    def test_textured_image_is_ok(self):
        self.assertEqual(vhealth.health(sample(texture(), 0, 0, 0)), "ok")

    def test_dark(self):
        self.assertEqual(vhealth.health(sample(texture(), 0, 0, 0) * 0.1), "dunkel")
        self.assertEqual(vhealth.health(np.zeros((120, 160), np.float32)), "dunkel")

    def test_overexposed_by_mean(self):
        self.assertEqual(vhealth.health(np.full((120, 160), 250.0, np.float32)), "ueberbelichtet")

    def test_overexposed_by_saturated_fraction(self):
        img = sample(texture(), 0, 0, 0)
        img[:, :40] = 255.0                                  # 12,5 % gesättigt, Mittel noch normal
        self.assertLess(float(img.mean()), vhealth.BRIGHT_MEAN)
        self.assertEqual(vhealth.health(img), "ueberbelichtet")

    def test_few_saturated_pixels_are_ok(self):
        img = sample(texture(), 0, 0, 0)
        img[:5, :5] = 255.0
        self.assertEqual(vhealth.health(img), "ok")

    def test_no_structure(self):
        self.assertEqual(vhealth.health(np.full((120, 160), 128.0, np.float32)), "kein_gefuege")
        rng = np.random.default_rng(3)
        covered = 128 + rng.normal(0, 0.3, (120, 160)).astype(np.float32)   # nur Sensorrauschen
        self.assertEqual(vhealth.health(covered), "kein_gefuege")

    def test_dark_beats_no_structure(self):
        self.assertEqual(vhealth.health(np.full((120, 160), 5.0, np.float32)), "dunkel")

    def test_uint8_input(self):
        self.assertEqual(vhealth.health(sample(texture(), 0, 0, 0).astype(np.uint8)), "ok")


if __name__ == "__main__":
    unittest.main()
