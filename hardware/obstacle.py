"""Hindernisse erkennen, ausmessen und ansehen (Plan plaene/hindernisse_dosen.md).

Wird nur aktiv, wenn es einen Anlass gibt: ein Echo vorne in einem Abstand, an dem im Kachelraster keine Wand stehen kann, eine Fahrt,
die festhing, und nur Richtung einer noch nie befahrenen Kachel. Ohne Anlass kommt hier kein einziger Hardware-Aufruf dazu.

Ausmessen: auf der Stelle in Schritten nach links und rechts drehen und jedes Mal vorne messen. Das Hindernis erscheint nur in einem
Teil der Winkel; dessen Mitte gibt die Richtung (unabhängig davon, wie breit der Schallkegel ist), das kürzeste Echo den Abstand.
In einem Gang muss ein Hindernis eine Wand berühren (Regel 4.4.2), die Seite genügt dann für die Lage.
"""
import math
from dataclasses import dataclass

import config


@dataclass
class Sighting:
    """Gemessenes Hindernis aus Sicht des Roboters in der Kachelmitte: `lateral` positiv = rechts, `along` ab der Kachelmitte voraus."""
    lateral: float
    along: float
    r: float
    bearing: float              # Grad, rechts positiv


def sensor_ahead() -> float:
    """Abstand des vorderen Ultraschalls von der Robotermitte (cm)."""
    return config.ROBOT_LENGTH_CM / 2 - config.US_FRONT_INSET_CM


def suspicious_front(front: float | None) -> bool:
    """Echo vorne in einem Abstand, an dem keine Wand stehen kann (zwischen der Wand dieser und der nächsten Kachel)."""
    if front is None:
        return False
    low = config.FRONT_CENTER_CM + config.OBSTACLE_BAND_NEAR_CM
    high = config.FRONT_CENTER_CM + config.TILE_SIZE_CM - config.OBSTACLE_BAND_FAR_CM
    return low <= front <= high


def _flat(readings: list[tuple[float, float | None]], ahead: float) -> bool:
    """Liegen die Echos mehrerer benachbarter Winkel auf einer Ebene quer zur Fahrtrichtung, ist das eine Wand und keine Dose. Steht der
    Roboter weiter von der Wand weg als in der Kachelmitte, liegt sie sonst im Bereich der nächsten Kachel (und ein Echo fehlt bei 30°)."""
    points = [(a, (ahead + cm) * math.cos(math.radians(a))) for a, cm in readings if cm is not None]
    for _, along in points:
        angles = [a for a, other in points if abs(other - along) <= config.OBSTACLE_FLAT_CM]
        if max(angles) - min(angles) >= config.OBSTACLE_FLAT_SPAN_DEG:
            return True
    return False


def classify(readings: list[tuple[float, float | None]]) -> Sighting | None:
    """Aus (Winkel, Echo)-Paaren ein Hindernis bestimmen. None = nichts, was nicht auch eine Wand sein könnte."""
    ahead = sensor_ahead()
    if _flat(readings, ahead):
        return None
    half = (config.TILE_SIZE_CM - config.WALL_THICKNESS_CM) / 2        # Wandfläche der eigenen Kachel, von der Mitte aus
    margin = config.OBSTACLE_WALL_MARGIN_CM
    objects = []
    for angle, cm in readings:
        if cm is None:
            continue
        along = (ahead + cm) * math.cos(math.radians(angle))
        in_next_tile = half + margin < along < half + config.TILE_SIZE_CM - margin
        close = along < half - margin
        if in_next_tile or close:
            objects.append((angle, cm))
    if not objects:
        return None
    nearest = min(cm for _, cm in objects)
    same = [a for a, cm in objects if cm - nearest <= config.OBSTACLE_SAME_CM]
    angles = [a for a, _ in readings]
    if min(angles) in same and max(angles) in same:
        return None                 # in allen Richtungen gleich nah: nichts Schmales (breite Fläche oder Störung)
    bearing = (min(same) + max(same)) / 2
    r = config.OBSTACLE_DIAMETER_CM / 2
    reach = ahead + nearest + r
    lateral = reach * math.sin(math.radians(bearing))
    along = reach * math.cos(math.radians(bearing))
    wall = half - r                                                     # Mitte eines Hindernisses, das die Seitenwand berührt
    if abs(bearing) >= config.OBSTACLE_SIDE_DEG:
        lateral = math.copysign(wall, bearing)
    else:
        lateral = max(-wall, min(wall, lateral))
    return Sighting(lateral, along, r, bearing)


def straighten(robot, yaw0: float | None):
    """Mit Gyro wieder genau in die Richtung vor dem Drehen (jede Drehung zielt relativ, die Fehler summierten sich sonst)."""
    if yaw0 is not None and robot.yaw is not None and abs(yaw0 - robot.yaw) > config.OBSTACLE_BACK_DEG:
        robot._rotate(yaw0 - robot.yaw)


def measure(robot) -> Sighting | None:
    """Ausmessen in der Kachelmitte; der Roboter schaut danach wieder wie vorher. Gedreht wird relativ in Schritten."""
    robot.set_action("misst Hindernis")
    readings: list[tuple[float, float | None]] = []
    at, yaw0 = 0.0, robot.yaw
    for angle in config.OBSTACLE_SCAN_DEG:
        robot._rotate(angle - at)
        at = angle
        readings.append((angle, robot.us.median_fast("front")))
    robot._rotate(-at)
    straighten(robot, yaw0)
    seen = classify(readings)
    robot.trace("hindernis_messung", winkel=[a for a, _ in readings], echos=[c for _, c in readings],
                gefunden=seen is not None, **({} if seen is None else
                                             {"seitlich": seen.lateral, "voraus": seen.along, "richtung": seen.bearing}))
    return seen


def look_at(robot, seen: Sighting):
    """Kurz zum Hindernis drehen und stehen: so hat die Aufzeichnung ein ruhiges Kamerabild davon."""
    turn = max(-config.OBSTACLE_LOOK_MAX_DEG, min(config.OBSTACLE_LOOK_MAX_DEG, seen.bearing))
    yaw0 = robot.yaw
    robot.set_action("sieht sich das Hindernis an", f"{abs(turn):.0f}° {'rechts' if turn > 0 else 'links'}")
    robot._rotate(turn)
    robot.trace("hindernis", seitlich=seen.lateral, voraus=seen.along, richtung=seen.bearing, radius=seen.r)
    end = robot.clock.monotonic() + config.OBSTACLE_LOOK_S
    while robot.clock.monotonic() < end:
        robot._check()
        robot.clock.sleep(0.05)
    robot._rotate(-turn)
    straighten(robot, yaw0)
