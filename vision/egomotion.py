"""Eigenbewegung aus zwei aufeinanderfolgenden Graubildern (nur numpy, ohne Hardware, ohne OpenCV).

Übernommen aus dem Prototyp `plaene/kamera_fahrverhalten/prototypen/egomotion.py` (Stufe S1, Verfahren V1 in 03_verfahren.md).

  phase_shift(a, b)    globale Verschiebung (dx, dy) per Phasenkorrelation (FFT), `peak` = Schärfe des Maximums (0..1; klein = kein
                       verlässlicher Treffer). Robust gegen Helligkeitsänderungen, findet auch große Verschiebungen.
  affine_flow(a, b)    Lucas-Kanade im Ganzen: Verschiebung (tx, ty) plus Zoom `e` (Ausdehnung vom Bildmittelpunkt; e > 0 = Fahrt auf die
                       Wand zu). `energy` = mittlere quadrierte Gradientenstärke (Strukturmaß), `n` = Pixel mit genug Gradient.
  motion(a, b)         beides zusammen: grob per Phasenkorrelation, Rest per Lucas-Kanade. Dict dx, dy, zoom, peak, energy, n.
  probe(prev, cur, ct, dt)  kleines Dict für die Nachricht an den Fahrcode: Raten je Sekunde, mit Gesundheitsfeld (vision/health.py).

Konvention: dx > 0 = Bildinhalt wandert nach rechts (Roboter dreht nach links), dy > 0 = Inhalt wandert nach unten, zoom > 0 = Inhalt dehnt
sich (Vorwärtsfahrt). Bilder: Graustufen, gleiche Form, am besten 160x120 (`downscale`).
Rechenzeit: siehe Bericht der Stufe S1 (x86 ca. 2 ms je Paar bei 160x120).
"""
import numpy as np

from vision.health import health as image_health


def downscale(img: np.ndarray, k: int) -> np.ndarray:
    """Mittelwert über k x k Blöcke (k=2: 320x240 -> 160x120)."""
    h, w = (img.shape[0] // k) * k, (img.shape[1] // k) * k
    return img[:h, :w].reshape(h // k, k, w // k, k).mean(axis=(1, 3)).astype(np.float32)


def _window(shape) -> np.ndarray:
    return np.outer(np.hanning(shape[0]), np.hanning(shape[1])).astype(np.float32)


def phase_shift(a: np.ndarray, b: np.ndarray) -> tuple[float, float, float]:
    """Verschiebung (dx, dy, peak) von a nach b."""
    win = _window(a.shape)
    fa = np.fft.rfft2((a - a.mean()) * win)
    fb = np.fft.rfft2((b - b.mean()) * win)
    cross = fb * np.conj(fa)
    cross /= np.abs(cross) + 1e-6
    corr = np.fft.irfft2(cross, s=a.shape)
    iy, ix = np.unravel_index(int(corr.argmax()), corr.shape)
    h, w = corr.shape

    def refine(m1, m0, p1):
        denom = m1 - 2 * m0 + p1
        return 0.0 if abs(denom) < 1e-9 else 0.5 * (m1 - p1) / denom

    sx = refine(corr[iy, (ix - 1) % w], corr[iy, ix], corr[iy, (ix + 1) % w])
    sy = refine(corr[(iy - 1) % h, ix], corr[iy, ix], corr[(iy + 1) % h, ix])
    dx = ix + sx
    dy = iy + sy
    if dx > w / 2:
        dx -= w
    if dy > h / 2:
        dy -= h
    peak = float(corr[iy, ix])
    return float(dx), float(dy), peak


def shift_back(img: np.ndarray, dx: int, dy: int) -> tuple[np.ndarray, tuple[slice, slice]]:
    """Bild um (dx, dy) ganze Pixel zurückschieben, liefert den gültigen Ausschnitt als Slices (für beide Bilder passend)."""
    h, w = img.shape
    ys = slice(max(0, dy), h + min(0, dy))
    xs = slice(max(0, dx), w + min(0, dx))
    return img, (ys, xs)


def affine_flow(a: np.ndarray, b: np.ndarray, grad_min: float = 1.0) -> dict:
    """Kleine Bewegung zwischen a und b: u = tx + e·x, v = ty + e·y (x, y vom Bildmittelpunkt, in Pixeln)."""
    h, w = a.shape
    m = (a + b) * 0.5
    ix = np.zeros_like(m)
    iy = np.zeros_like(m)
    ix[:, 1:-1] = (m[:, 2:] - m[:, :-2]) * 0.5
    iy[1:-1, :] = (m[2:, :] - m[:-2, :]) * 0.5
    it = b - a
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    xx -= (w - 1) / 2
    yy -= (h - 1) / 2
    g2 = ix * ix + iy * iy
    sel = g2 > grad_min ** 2
    sel[0, :] = sel[-1, :] = False
    sel[:, 0] = sel[:, -1] = False
    n = int(sel.sum())
    out = {"tx": 0.0, "ty": 0.0, "e": 0.0, "n": n, "energy": float(g2.mean())}
    if n < 30:
        return out
    ixs, iys, its = ix[sel], iy[sel], it[sel]
    A = np.stack([ixs, iys, ixs * xx[sel] + iys * yy[sel]], axis=1)
    # Normalengleichung; Bewegung u erfüllt Ix·u + Iy·v + It = 0
    sol, *_ = np.linalg.lstsq(A, -its, rcond=None)
    out.update(tx=float(sol[0]), ty=float(sol[1]), e=float(sol[2]))
    return out


def motion(a: np.ndarray, b: np.ndarray, grad_min: float = 1.0) -> dict:
    """Gesamtbewegung von a nach b: grob per Phasenkorrelation, fein per Lucas-Kanade auf dem verbleibenden Rest."""
    dx0, dy0, peak = phase_shift(a, b)
    ix, iy = int(round(dx0)), int(round(dy0))
    h, w = a.shape
    # a(x) -> b(x + shift): vergleiche b[y+iy, x+ix] mit a[y, x] auf dem gemeinsamen Ausschnitt
    ay0, ay1 = max(0, -iy), h - max(0, iy)
    ax0, ax1 = max(0, -ix), w - max(0, ix)
    if ay1 - ay0 < h // 2 or ax1 - ax0 < w // 2:
        return {"dx": dx0, "dy": dy0, "zoom": 0.0, "peak": peak, "energy": 0.0, "n": 0}
    sub_a = a[ay0:ay1, ax0:ax1]
    sub_b = b[ay0 + iy:ay1 + iy, ax0 + ix:ax1 + ix]
    flow = affine_flow(sub_a, sub_b, grad_min)
    return {"dx": ix + flow["tx"], "dy": iy + flow["ty"], "zoom": flow["e"], "peak": peak, "energy": flow["energy"], "n": flow["n"]}


def expected_yaw_shift_px(deg: float, f: float = 314.0) -> float:
    """Wie viele Pixel (bei 320 px Breite) wandert ein weit entfernter Bildinhalt bei einer Drehung um `deg` Grad?"""
    return f * np.tan(np.radians(deg))


# Schwellen für „weiß nicht“ (03_verfahren.md V2): ohne Struktur oder ohne scharfen Korrelationsgipfel gibt es keine Werte.
ENERGY_MIN = 1.0
PEAK_MIN = 0.06
REF_WIDTH = 320.0     # dx, dy der Probe gelten für ein 320 px breites Bild


def probe(prev: np.ndarray, cur: np.ndarray, ct: float, dt: float) -> dict:
    """Eine Probe für die Nachricht an den Fahrcode (ca. 100 Byte).

    prev, cur: Graubilder gleicher Form (160x120 oder 320x240; breiter als 160 px wird um ganzzahlige Faktoren verkleinert).
    ct: Aufnahmezeit von `cur`; dt: Zeit zwischen prev und cur in Sekunden.
    Ergebnis: {"ct", "dx", "dy", "zoom", "peak", "energy", "n", "health"}. dx, dy in px/s bezogen auf 320 px Breite, zoom in 1/s.
    Bei energy < 1, peak < 0,06 oder dt <= 0 sind dx, dy, zoom None („weiß nicht“, kein Alarm); `health` kommt aus health(cur).
    """
    k = max(1, prev.shape[1] // 160)
    a = downscale(np.asarray(prev, np.float32), k) if k > 1 else np.asarray(prev, np.float32)
    b = downscale(np.asarray(cur, np.float32), k) if k > 1 else np.asarray(cur, np.float32)
    m = motion(a, b)
    out = {"ct": float(ct), "dx": None, "dy": None, "zoom": None, "peak": round(float(m["peak"]), 3),
           "energy": round(float(m["energy"]), 2), "n": int(m["n"]), "health": image_health(b)}
    if dt > 0 and m["energy"] >= ENERGY_MIN and m["peak"] >= PEAK_MIN:
        scale = REF_WIDTH / a.shape[1] / dt
        out["dx"] = round(float(m["dx"]) * scale, 2)
        out["dy"] = round(float(m["dy"]) * scale, 2)
        out["zoom"] = round(float(m["zoom"]) / dt, 4)
    return out
