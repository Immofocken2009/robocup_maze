"""Lochkamera-Geometrie der Fahrzeugkamera: was sieht sie bei welcher Einbauhöhe und Neigung?

Reine Rechnung (kein numpy nötig), gedacht für Tabellen im Plan und als Hilfe beim Auswerten echter Bilder.

Koordinaten: Boden-/Wandpunkte relativ zur Kamera, x nach rechts, z nach vorn (waagerecht gemessen), die Kamera ist `h` über dem Boden.
Die Kamera ist um `pitch` Grad nach unten geneigt (0 = waagerecht). Bildpunkt (u, v) in Pixeln vom Bildmittelpunkt aus: u nach rechts, v nach unten.

    Zc = z·cos(p) + h·sin(p)          (Tiefe entlang der Blickachse)
    Yc = h·cos(p) − z·sin(p)          (nach unten, in Kamera-Koordinaten)
    u = f·x / Zc,   v = f·Yc / Zc

Aufruf als Programm gibt die Tabellen aus:  python3 plaene/kamera_fahrverhalten/prototypen/geometry.py
"""
import math

W, H = 320, 240            # Auswertungsbild (config.CAM_SIZE)
HFOV_DEG = 54.0            # config.CAM_HFOV_DEG (Camera Module v1: ca. 54° x 41°)


def focal_px(width: int = W, hfov_deg: float = HFOV_DEG) -> float:
    return (width / 2) / math.tan(math.radians(hfov_deg / 2))


F = focal_px()
VFOV_DEG = 2 * math.degrees(math.atan((H / 2) / F))     # aus quadratischen Pixeln, ca. 41,8°


def project(x: float, z: float, h: float, pitch_deg: float = 0.0, f: float = F) -> tuple[float, float] | None:
    """Bodenpunkt (x seitlich, z nach vorn, beide in cm) -> (u, v) in Pixeln vom Bildmittelpunkt, None wenn hinter der Kamera."""
    p = math.radians(pitch_deg)
    zc = z * math.cos(p) + h * math.sin(p)
    if zc <= 0:
        return None
    yc = h * math.cos(p) - z * math.sin(p)
    return f * x / zc, f * yc / zc


def visible(uv: tuple[float, float] | None, width: int = W, height: int = H) -> bool:
    return uv is not None and abs(uv[0]) <= width / 2 and abs(uv[1]) <= height / 2


def nearest_floor_cm(h: float, pitch_deg: float = 0.0) -> float:
    """Wie weit vor der Kamera beginnt der sichtbare Boden (unterste Bildzeile)?"""
    ang = math.radians(VFOV_DEG / 2 + pitch_deg)
    return h / math.tan(ang) if ang < math.pi / 2 else 0.0


def front_wall_row(d: float, h: float, pitch_deg: float = 0.0) -> float | None:
    """Bildzeile (px unter Bildmitte) des Wandfußes einer Wand quer vor dem Roboter im Abstand d (cm von der Kamera)."""
    uv = project(0.0, d, h, pitch_deg)
    return None if uv is None else uv[1]


def distance_from_row(v: float, h: float, pitch_deg: float = 0.0) -> float:
    """Umkehrung: Abstand zur Wand quer vor dem Roboter aus der Zeile ihres Fußes."""
    p = math.radians(pitch_deg)
    ang = math.atan2(v, F) + p        # Winkel unter der Waagerechten
    return h / math.tan(ang) if ang > 0 else float("inf")


def cm_per_px_front(d: float, h: float, pitch_deg: float = 0.0) -> float:
    """Auflösung der Abstandsmessung aus dem Wandfuß: cm je Bildzeile bei Abstand d."""
    a = front_wall_row(d - 0.5, h, pitch_deg)
    b = front_wall_row(d + 0.5, h, pitch_deg)
    if a is None or b is None or a == b:
        return float("inf")
    return 1.0 / abs(a - b)


def side_line_slope(s: float, h: float) -> float:
    """Wandfuß einer seitlichen Wand (parallel zur Fahrtrichtung, seitlicher Abstand s) bei waagerechter Kamera:
    Verhältnis u/v der Geraden durch den Fluchtpunkt = s/h."""
    return s / h


def yaw_px_per_deg(f: float = F) -> float:
    return f * math.pi / 180


def floor_cm_per_px(z: float, h: float, pitch_deg: float = 0.0) -> float:
    """Länge eines Bildpunkts auf dem Boden in Fahrtrichtung bei Abstand z (cm je Pixel)."""
    a = project(0.0, z - 0.5, h, pitch_deg)
    b = project(0.0, z + 0.5, h, pitch_deg)
    if a is None or b is None or a[1] == b[1]:
        return float("inf")
    return 1.0 / abs(a[1] - b[1])


def tables() -> str:
    out = [f"f = {F:.1f} px, Bildwinkel {HFOV_DEG:.0f}° x {VFOV_DEG:.1f}°, Gierwinkel {yaw_px_per_deg():.2f} px je Grad", ""]
    mounts = [(4.5, 0), (4.5, 10), (4.5, 20), (8.0, 15), (12.0, 25)]
    out.append("Einbau (Höhe cm / Neigung°) | Boden und Wandfuß sichtbar ab Abstand (cm) | Bodenpunkt in 20 cm: cm/px | in 30 cm: cm/px")
    for h, p in mounts:
        out.append(f"{h:4.1f} / {p:2d} | {nearest_floor_cm(h, p):6.1f} | "
                   f"{floor_cm_per_px(20, h, p):5.2f} | {floor_cm_per_px(30, h, p):5.2f}")
    out += ["", "Wandfuß einer Querwand: Bildzeile v (px unter Mitte) und Auflösung (cm/px) je Abstand d von der Kamera"]
    out.append("d (cm) | " + " | ".join(f"h={h}/p={p}" for h, p in mounts))
    for d in (10, 15, 20, 25, 30, 40, 60):
        cells = []
        for h, p in mounts:
            uv = project(0, d, h, p)
            cells.append("   –   " if not visible(uv) else f"{uv[1]:4.0f} ({cm_per_px_front(d, h, p):.2f})")
        out.append(f"{d:5d}  | " + " | ".join(cells))
    out += ["", "Seitenwände (Kamera 4,75 cm rechts der Mitte, Gang 28 cm): seitlicher Abstand rechts/links zur Kamera "
            f"{14 - 4.75:.2f} / {14 + 4.75:.2f} cm, Steigung u/v des Wandfußes bei h=4,5: "
            f"{side_line_slope(14 - 4.75, 4.5):.2f} / {side_line_slope(14 + 4.75, 4.5):.2f}"]
    for h, p in mounts[:1] + mounts[3:4]:
        for name, s in (("rechts", 14 - 4.75), ("links", 14 + 4.75)):
            pts = [(z, project(s if name == "rechts" else -s, z, h, p)) for z in (15, 20, 30, 45, 60, 100)]
            vis = [f"z={z}: ({uv[0]:.0f},{uv[1]:.0f})" for z, uv in pts if visible(uv)]
            out.append(f"h={h}/p={p} {name}: sichtbare Punkte des Wandfußes: " + (", ".join(vis) or "keine"))
    return "\n".join(out)


if __name__ == "__main__":
    print(tables())
