"""Tests für kante_voraus.py mit synthetischen Bildern: python3 plaene/kamera_fahrverhalten/prototypen/test_kante_voraus.py"""
import os
import sys
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kante_voraus import features, kante_voraus  # noqa: E402

H, W = 243, 324


def _wall(seed=0):
    """Glatte, helle Fläche mit leichtem Rauschen und schwachem Verlauf, ein paar schwache Kanten am Rand."""
    rng = np.random.default_rng(seed)
    img = np.full((H, W, 3), 200.0) + rng.normal(0, 0.5, (H, W, 3))
    img[:, :60] += 15
    img[:, 270:] -= 15
    return img


def _with_stripe(img):
    out = img.copy()
    out[:, 150:158] -= 90        # dunkle senkrechte Kante mitten im Bild
    return out


class KanteVoraus(unittest.TestCase):
    def test_glatte_flaeche_kein_alarm(self):
        f = features(_wall())
        self.assertGreater(f["smooth_share"], 0.9)
        self.assertFalse(kante_voraus(f, 60.0, True))

    def test_kante_in_der_mitte_hoher_kantenwert(self):
        f0, f1 = features(_wall()), features(_with_stripe(_wall()))
        self.assertGreater(f1["vedge_ratio"], 1.15)
        self.assertGreater(f1["vedge_ratio"], f0["vedge_ratio"])
        self.assertGreater(f1["sharp_ratio"], 1.0)

    def test_alarm_nur_wenn_ultraschall_nichts_nahes_sieht(self):
        f = features(_with_stripe(_wall()))
        self.assertTrue(kante_voraus(f, 58.0, True))
        self.assertFalse(kante_voraus(f, 8.0, True))     # Ultraschall kennt es schon
        self.assertFalse(kante_voraus(f, None, True))    # kein Wert: nichts behaupten

    def test_kein_alarm_beim_drehen(self):
        self.assertFalse(kante_voraus(features(_with_stripe(_wall())), 58.0, False))

    def test_kante_am_rand_ist_keine_mitte(self):
        img = _wall()
        img[:, 20:28] -= 90
        self.assertFalse(kante_voraus(features(img), 58.0, True))

    def test_winzige_bilder_ohne_fehler(self):
        f = features(np.zeros((4, 4, 3)))
        self.assertIn("vedge_ratio", f)


if __name__ == "__main__":
    unittest.main()
