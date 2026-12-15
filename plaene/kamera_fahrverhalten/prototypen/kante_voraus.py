"""Prototyp: "sehr nahes Hindernis direkt vor der Linse" aus einem Kamerabild (nur numpy, wie vision/analysis.py).

Kein Produktivcode. Größen aus der Bildmitte (CENTER = x 35-65 %, y 25-75 % des Bilds), jeweils im Vergleich zum Gesamtbild:
  sharp_ratio   Laplace-Varianz Mitte / Laplace-Varianz Gesamtbild (nah = unscharf -> klein)
  smooth_share  Anteil der 8x8-Blöcke in der Mitte mit Standardabweichung < SMOOTH_STD (glatt = Fläche dicht vor der Linse)
  green_shift   Grünanteil g/(r+g+b) der Mitte minus des Gesamtbilds (grünlicher Farbstich)
  vedge_ratio   mittlere senkrechte Kantenstärke |dI/dx| Mitte / Gesamtbild
  bright_ratio  Helligkeit Mitte / Helligkeit Gesamtbild
"""
import numpy as np

CENTER = (0.35, 0.25, 0.65, 0.75)      # x0, y0, x1, y1 als Anteil
SMOOTH_STD = 3.0
BLOCK = 8


def _gray(rgb):
    return rgb[..., 0] * np.float32(0.299) + rgb[..., 1] * np.float32(0.587) + rgb[..., 2] * np.float32(0.114)


def _lapvar(g):
    if g.shape[0] < 3 or g.shape[1] < 3:
        return 0.0
    lap = g[1:-1, 1:-1] * 4 - g[:-2, 1:-1] - g[2:, 1:-1] - g[1:-1, :-2] - g[1:-1, 2:]
    return float(lap.var())


def _smooth_share(g):
    h, w = g.shape[0] // BLOCK * BLOCK, g.shape[1] // BLOCK * BLOCK
    if h == 0 or w == 0:
        return 0.0
    b = g[:h, :w].reshape(h // BLOCK, BLOCK, w // BLOCK, BLOCK).swapaxes(1, 2).reshape(-1, BLOCK * BLOCK)
    return float((b.std(axis=1) < SMOOTH_STD).mean())


def _vedge(g):
    return float(np.abs(g[:, 2:] - g[:, :-2]).mean()) if g.shape[1] > 2 else 0.0


def _green(rgb):
    m = rgb.reshape(-1, 3).mean(axis=0)
    return float(m[1] / max(float(m.sum()), 1e-6))


def features(rgb: np.ndarray) -> dict:
    """rgb: Höhe x Breite x 3 (uint8 oder float), am besten auf ca. 320 Breite verkleinert."""
    rgb = rgb.astype(np.float32, copy=False)
    g = _gray(rgb)
    h, w = g.shape
    x0, y0, x1, y1 = (int(f * s) for f, s in zip(CENTER, (w, h, w, h)))
    gc, rc = g[y0:y1, x0:x1], rgb[y0:y1, x0:x1]
    sa, sc = _lapvar(g), _lapvar(gc)
    va, vc = _vedge(g), _vedge(gc)
    return {
        "sharp_all": sa, "sharp_center": sc, "sharp_ratio": sc / sa if sa > 1e-6 else 1.0,
        "smooth_share": _smooth_share(gc),
        "green_shift": _green(rc) - _green(rgb),
        "vedge_ratio": vc / va if va > 1e-6 else 1.0,
        "bright_ratio": float(gc.mean()) / max(float(g.mean()), 1e-6),
    }


VEDGE_MIN = 1.15     # senkrechte Kantenstärke Mitte / Gesamtbild (Stichprobe: Treffer >= 1,18, Kontrollen mit US >= 20 cm <= 1,39)
US_MIN_CM = 20.0     # nur melden, wenn der vordere Ultraschall NICHT nah ist (sonst kennt der Fahrcode das Hindernis schon)


def kante_voraus(f: dict, us_front_cm: float | None, driving_forward: bool) -> bool:
    """Kamera sieht etwas dicht vor der Linse, das der Ultraschall nicht als nah meldet (nur beim Vorwärtsfahren).

    Beim Drehen gibt es viele Fehlalarme (Wandecken im Bild), deshalb nur bei der Aktion "fährt vorwärts".
    Schwellen aus 2 Läufen / 2 Hindernissen: Platzhalter, mit mehr Daten bestimmen (Bericht 2026-12-15_kante_voraus.md)."""
    if not driving_forward or us_front_cm is None or us_front_cm < US_MIN_CM:
        return False
    return f["vedge_ratio"] >= VEDGE_MIN
