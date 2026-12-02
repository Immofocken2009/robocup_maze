"""Auswertung eines Kamerabilds (RGB, uint8, Höhe x Breite x 3) mit numpy, ohne Hardware.

Liefert ein Dict mit allem, was die Webseite einzeichnet (Pixelkoordinaten im Bild):
  w, h, brightness, dark           Bildgröße, mittlere Helligkeit (0-255), zu dunkel für die Kantensuche
  vertical_edges                   senkrechte Kanten (Wandende, Ecke): x, y0, y1, share, bearing (Grad zur Fahrtrichtung,
                                   positiv = rechts)
  lines                            Kanten Boden/Wand als Geraden: x0, y0, x1, y1, n (Punkte), angle (Grad zur Waagerechten
                                   im Bild, positiv = nach rechts unten)
  patch                            Bildausschnitt unmittelbar vor dem Roboter (Kasten) mit mittlerer Farbe rgb
  motion                           mittlere Änderung gegenüber dem Bild davor (0-255), moving
Die Werte sind Kandidaten: Wände und Boden sind beide weiß, die Kanten hängen vom Licht ab.
"""
import math

import numpy as np

import config

BAND = (0.15, 0.85)             # Bildzeilen (Anteil der Höhe), in denen senkrechte Kanten gesucht werden
LINE_BAND = (0.30, 0.95)        # Bildzeilen, in denen die Kante Boden/Wand gesucht wird
LINE_STEP = 4                   # jede wievielte Spalte einen Punkt der Kante suchen
MAX_VERTICAL = 4
MAX_LINES = 2
PATCH = (0.40, 0.78, 0.60, 0.95)    # x0, y0, x1, y1 als Anteil von Breite/Höhe


def gray_of(rgb: np.ndarray) -> np.ndarray:
    return rgb[..., 0] * np.float32(0.299) + rgb[..., 1] * np.float32(0.587) + rgb[..., 2] * np.float32(0.114)


def vertical_edges(gx: np.ndarray, gy: np.ndarray, focal_px: float, width: int) -> list[dict]:
    """Spalten, in denen über einen großen Teil der Höhe waagerechte Helligkeitssprünge liegen (und nicht senkrechte)."""
    h = gx.shape[0]
    y0, y1 = int(BAND[0] * h), int(BAND[1] * h)
    if y1 <= y0:
        return []
    # Spalte i von gx/gy[:, 1:-1] gehört zum Bildpunkt x = i + 1
    mask = (gx[y0:y1] > config.CAM_GRAD_MIN) & (gx[y0:y1] > 2 * gy[y0:y1, 1:-1])
    share = np.convolve(mask.mean(axis=0), np.ones(5) / 5, mode="same")
    found = []
    for i in map(int, np.nonzero(share >= config.CAM_VEDGE_SHARE)[0]):
        lo, hi = max(0, i - 6), min(len(share), i + 7)
        # größter Wert im Fenster, bei gleichen Werten (Plateau) nur der erste
        if share[i] == share[lo:hi].max() and share[i] > share[lo:i].max(initial=-1.0):
            ys = np.nonzero(mask[:, max(0, i - 1):i + 2].any(axis=1))[0]
            x = i + 1
            found.append({"x": x, "y0": int(y0 + ys.min()), "y1": int(y0 + ys.max()), "share": round(float(share[i]), 2),
                          "bearing": round(math.degrees(math.atan((x - width / 2) / focal_px)), 1)})
    found.sort(key=lambda e: -e["share"])
    return found[:MAX_VERTICAL]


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
    return [(int(x), y0 + int(k) + 1) for x, k, v in zip(xs, ks, best) if v > config.CAM_GRAD_MIN]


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
        if not out["dark"]:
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
