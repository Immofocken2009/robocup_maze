"""Auswertung eines Kamerabilds (RGB, uint8, Höhe x Breite x 3) mit numpy, ohne Hardware.

Liefert ein Dict mit allem, was die Webseite einzeichnet (Pixelkoordinaten im Bild):
  w, h, brightness, dark           Bildgröße, mittlere Helligkeit (0-255), zu dunkel für die Kantensuche
  vertical_edges                   Kanten (Wandende, Ecke), auch leicht schräg: x (Spalte in der Mitte der Kante), y0, y1, slope
                                   (Pixel in x je Bildzeile, positiv = unten weiter rechts), share, bearing (Grad zur Fahrtrichtung,
                                   positiv = rechts)
  sharpness, blurry                Varianz des Laplace-Bildes; unscharfe Bilder bekommen keine Linien und Kanten (Bewegungsunschärfe
                                   liefert sonst Scheinlinien)
  lines                            Kanten Boden/Wand als Geraden: x0, y0, x1, y1, n (Punkte), angle (Grad zur Waagerechten
                                   im Bild, positiv = nach rechts unten)
  patch                            Bildausschnitt unmittelbar vor dem Roboter (Kasten) mit mittlerer Farbe rgb
  motion                           mittlere Änderung gegenüber dem Bild davor (0-255), moving
Die Werte sind Kandidaten: Wände und Boden sind beide weiß, die Kanten hängen vom Licht ab.
"""
import math
from functools import lru_cache

import numpy as np

import config

BAND = (0.0, 0.70)              # Bildzeilen (Anteil der Höhe), in denen Wandkanten gesucht werden (oberhalb des Wandfußes)
LINE_BAND = (0.30, 0.95)        # Bildzeilen, in denen die Kante Boden/Wand gesucht wird
LINE_STEP = 4                   # jede wievielte Spalte einen Punkt der Kante suchen
MAX_VERTICAL = 6
MAX_LINES = 2
PATCH = (0.40, 0.78, 0.60, 0.95)    # x0, y0, x1, y1 als Anteil von Breite/Höhe


def gray_of(rgb: np.ndarray) -> np.ndarray:
    return rgb[..., 0] * np.float32(0.299) + rgb[..., 1] * np.float32(0.587) + rgb[..., 2] * np.float32(0.114)


@lru_cache(maxsize=4)
def _shear_tables(ny: int, w: int, max_slant: float):
    """Zu jeder Schräge die Verschiebung je Zeile und je Spalte die Zahl der Zeilen, die dabei im Bild bleiben (ändert sich nie)."""
    slants = np.arange(-max_slant, max_slant + 1e-9, 0.03)
    shifts = np.round(slants[:, None] * (np.arange(ny) - ny / 2)[None, :]).astype(int)
    cols = np.arange(w)[None, None, :] + shifts[:, :, None]
    inside = ((cols >= 0) & (cols < w)).sum(axis=1).clip(min=1)
    return slants, shifts, inside


def vertical_edges(gx: np.ndarray, gy: np.ndarray, focal_px: float, width: int) -> list[dict]:
    """Kanten, an denen entlang einer (auch schrägen) Geraden waagerechte Helligkeitssprünge liegen.

    Jede Schräge zwischen -CAM_EDGE_SLANT und +CAM_EDGE_SLANT wird ausprobiert: die Bildzeilen werden dafür gegeneinander
    verschoben und dann wie bei einer senkrechten Kante je Spalte der Anteil der Treffer gezählt."""
    h = gx.shape[0]
    y0, y1 = int(BAND[0] * h), int(BAND[1] * h)
    if y1 - y0 < 8:
        return []
    mask = (gx[y0:y1] > config.CAM_EDGE_GRAD_MIN) & (gx[y0:y1] > 1.5 * gy[y0:y1, 1:-1])
    ny, w = mask.shape
    mid = ny / 2
    rows = np.arange(ny)
    slants, shifts, inside = _shear_tables(ny, w, config.CAM_EDGE_SLANT)
    # Nur die Treffer zählen statt je Schräge das ganze Bild zu verschieben (gleiche Zahlen, ein Fünftel der Zeit)
    yy, xx = np.nonzero(mask)
    xm_all = xx[None, :] - shifts[:, yy]
    flat = (xm_all + w * np.arange(len(slants))[:, None])[(xm_all >= 0) & (xm_all < w)]
    counts = np.bincount(flat, minlength=len(slants) * w).reshape(len(slants), w)
    share = np.zeros((len(slants), w), np.float32)
    for si in range(len(slants)):
        share[si] = np.convolve(counts[si] / inside[si], np.ones(3) / 3, mode="same")
    found = []
    cand = np.argwhere(share >= config.CAM_EDGE_SHARE)
    for k in np.argsort(-share[cand[:, 0], cand[:, 1]], kind="stable"):
        si, xm = int(cand[k, 0]), int(cand[k, 1])
        if any(abs(xm + 1 - e["x"]) < 8 for e in found):
            continue                            # in der Nähe liegt schon eine bessere Kante
        s = float(slants[si])
        cols = xm + np.round(s * (rows - mid)).astype(int)
        good = (cols >= 0) & (cols < w)
        ys = np.nonzero(good & mask[rows, np.clip(cols, 0, w - 1)])[0]
        x = xm + 1
        found.append({"x": x, "y0": int(y0 + ys.min()), "y1": int(y0 + ys.max()), "slope": round(s, 2),
                      "share": round(float(share[si, xm]), 2),
                      "bearing": round(math.degrees(math.atan((x - width / 2) / focal_px)), 1)})
        if len(found) >= MAX_VERTICAL:
            break
    return found


def boundary_points(gy: np.ndarray, width: int) -> list[tuple[int, int]]:
    """Je Spalte (im Abstand LINE_STEP) die Zeile mit dem stärksten senkrechten Helligkeitssprung."""
    h = gy.shape[0]
    y0, y1 = int(LINE_BAND[0] * h), int(LINE_BAND[1] * h)
    xs = np.arange(LINE_STEP, width - LINE_STEP, LINE_STEP)
    if len(xs) == 0 or y1 <= y0:
        return []
    # je Spalte x das Mittel über die 5 Spalten x-2 .. x+2 (alle auf einmal; gleiche Rechnung wie Spalte für Spalte)
    columns = np.lib.stride_tricks.sliding_window_view(gy[y0:y1], 5, axis=1)[:, xs - 2].mean(axis=-1)
    ks = columns.argmax(axis=0)
    best = columns[ks, np.arange(len(xs))]
    return [(int(x), y0 + int(k) + 1) for x, k, v in zip(xs, ks, best) if v > config.CAM_LINE_GRAD_MIN]


def fit_lines(points: list[tuple[int, int]], width: int) -> list[dict]:
    """Bis zu MAX_LINES Geraden durch die Randpunkte (RANSAC mit festem Ablauf, daher wiederholbar)."""
    arr = np.array(points, dtype=np.float32).reshape(-1, 2)
    lines = []
    for _ in range(MAX_LINES):
        n = len(arr)
        if n < 8:
            break
        # alle Paare (a, b) in fester Reihenfolge auf einmal prüfen (statt Paar für Paar in einer Python-Schleife):
        # gleiche Paare, gleiche Rechnung in float32, bei gleich vielen Treffern gewinnt wie vorher das erste Paar
        pa = [(a, b) for a in range(n) for b in range(a + max(3, n // 8), n, max(1, n // 12))]
        best_count, best = 0, None
        if pa:
            ia, ib = np.array(pa).T
            dx = arr[ib, 0] - arr[ia, 0]
            ok = dx >= 1
            ia, ib, dx = ia[ok], ib[ok], dx[ok]
            if len(ia):
                slope = (arr[ib, 1] - arr[ia, 1]) / dx
                inl = np.abs(arr[None, :, 1] - (arr[ia, 1, None] + slope[:, None] * (arr[None, :, 0] - arr[ia, 0, None]))) \
                    <= config.CAM_LINE_TOL_PX
                counts = inl.sum(axis=1)
                i = int(counts.argmax())
                if counts[i] > 0:
                    best_count, best = int(counts[i]), inl[i]
        if best is None or best_count < 8:
            break
        xs, ys = arr[best, 0], arr[best, 1]
        if xs.max() - xs.min() < config.CAM_LINE_MIN_SPAN * width:
            break
        slope, icpt = np.polyfit(xs, ys, 1)
        x0, x1 = float(xs.min()), float(xs.max())
        lines.append({"x0": int(x0), "y0": int(round(icpt + slope * x0)), "x1": int(x1), "y1": int(round(icpt + slope * x1)),
                      "n": best_count, "angle": round(math.degrees(math.atan(float(slope))), 1)})
        arr = arr[~best]
    return lines


class Analyzer:
    """Wertet Bild für Bild aus und merkt sich das vorige (für die Bewegung)."""

    def __init__(self, hfov_deg: float | None = None):
        self.hfov_deg = hfov_deg or config.CAM_HFOV_DEG
        self._prev: np.ndarray | None = None

    def analyse(self, rgb: np.ndarray) -> dict:
        gray = gray_of(rgb.astype(np.float32, copy=False))
        h, w = gray.shape
        focal = (w / 2) / math.tan(math.radians(self.hfov_deg / 2))
        brightness = float(gray.mean())
        out = {"w": w, "h": h, "brightness": round(brightness, 1), "dark": brightness < config.CAM_DARK_LEVEL,
               "vertical_edges": [], "lines": []}
        lap = gray[1:-1, 1:-1] * 4 - gray[:-2, 1:-1] - gray[2:, 1:-1] - gray[1:-1, :-2] - gray[1:-1, 2:]
        out["sharpness"] = round(float(lap.var()), 2)
        out["blurry"] = out["sharpness"] < config.CAM_BLUR_LAPVAR
        if not out["dark"] and not out["blurry"]:
            gx = np.abs(gray[:, 2:] - gray[:, :-2])
            gy = np.abs(gray[2:, :] - gray[:-2, :])
            out["vertical_edges"] = vertical_edges(gx, gy, focal, w)
            out["lines"] = fit_lines(boundary_points(gy, w), w)
        px0, py0, px1, py1 = (int(f * size) for f, size in zip(PATCH, (w, h, w, h)))
        mean = rgb[py0:py1, px0:px1].reshape(-1, 3).mean(axis=0)
        out["patch"] = {"x0": px0, "y0": py0, "x1": px1, "y1": py1, "rgb": [int(round(float(v))) for v in mean]}
        small = gray[::4, ::4].copy()        # Kopie: die Ansicht würde das ganze Float-Bild am Leben halten
        motion = 0.0
        if self._prev is not None and self._prev.shape == small.shape:
            motion = float(np.abs(small - self._prev).mean())
        self._prev = small
        out["motion"] = round(motion, 2)
        out["moving"] = motion >= config.CAM_MOTION_MIN
        return out
