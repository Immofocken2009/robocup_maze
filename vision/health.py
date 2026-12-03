"""Bild-Selbstprüfung (Verfahren V2 in plaene/kamera_fahrverhalten/03_verfahren.md): kann die Kamera gerade etwas Brauchbares sehen?

Nur numpy, ohne Hardware. `health(gray)` liefert eine von vier Aussagen:
  "ok"              Bild brauchbar
  "dunkel"          Mittelwert unter DARK_MEAN (Abdeckung, kein Licht)
  "ueberbelichtet"  Mittelwert über BRIGHT_MEAN oder mehr als SATURATED_FRACTION der Pixel gesättigt (Blendung, Blitz)
  "kein_gefuege"    Bild gleichmäßig ohne Struktur (Hand vor der Linse, Dreck, glatte Fläche): Gradientenenergie unter ENERGY_MIN
Wer „nicht ok“ bekommt, behauptet über die Bewegung nichts (schwächste Garantie). Die Reihenfolge der Prüfung ist die obige.
"""
import numpy as np

DARK_MEAN = 25.0            # CAM_DARK_LEVEL aus dem Plan: darunter ist das Bild praktisch schwarz
BRIGHT_MEAN = 240.0         # darüber ist fast alles weiß, Kanten gehen verloren
SATURATED_LEVEL = 250       # ab diesem Grauwert gilt ein Pixel als gesättigt
SATURATED_FRACTION = 0.05   # mehr als 5 % gesättigte Pixel = Blendung
ENERGY_MIN = 1.0            # wie in V1: mittlere quadrierte Gradientenstärke unter 1 = keine Struktur


def _energy(g: np.ndarray) -> float:
    """Mittlere quadrierte zentrale Differenz (wie `energy` in egomotion.affine_flow, nur ohne den Rand)."""
    if g.shape[0] < 3 or g.shape[1] < 3:
        return 0.0
    ix = (g[1:-1, 2:] - g[1:-1, :-2]) * 0.5
    iy = (g[2:, 1:-1] - g[:-2, 1:-1]) * 0.5
    return float((ix * ix + iy * iy).mean())


def health(gray: np.ndarray) -> str:
    """Zustand des Bildes (Graustufen 0..255): "ok", "dunkel", "ueberbelichtet" oder "kein_gefuege"."""
    g = np.asarray(gray, np.float32)
    if g.size == 0:
        return "kein_gefuege"
    mean = float(g.mean())
    if mean < DARK_MEAN:
        return "dunkel"
    if mean > BRIGHT_MEAN or float((g >= SATURATED_LEVEL).mean()) > SATURATED_FRACTION:
        return "ueberbelichtet"
    if _energy(g) < ENERGY_MIN:
        return "kein_gefuege"
    return "ok"
