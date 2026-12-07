"""Hindernisse (Dosen u.ä.) in der Karte und die Fahrregeln, die daraus folgen. Reine Rechnung, keine Hardware.

Ein Hindernis gehört zu einer Kachel; `dx`/`dy` sind seine Mitte in cm ab der Kachelmitte (x nach Osten, y nach Norden wie die Karte).
Regeln (Plan plaene/hindernisse_dosen.md):
  - hineinfahren nur, wenn daneben genug Platz ist (dann mit seitlichem Versatz, siehe `lane_for`)
  - in einer Hinderniskachel wird nicht gedreht, und rückwärts hineinfahren gibt es nicht (hinten ist kein Sensor)
  - `maze.no_turn`: Kacheln, in denen eine Drehung hängen blieb
Ohne Hindernisse und ohne Eintrag in `no_turn` ändert nichts davon die Wegplanung.
"""
import math
from dataclasses import dataclass

import config
from navigation.maze_map import Dir, MazeMap, Pos, step


@dataclass
class Obstacle:
    tile: Pos
    dx: float
    dy: float
    r: float
    source: str = "echo"        # echo: gemessen, bevor er dran war; kontakt: erst angestoßen


def corridor_cm() -> float:
    """Freie Breite einer Kachel zwischen zwei Wänden."""
    return config.TILE_SIZE_CM - config.WALL_THICKNESS_CM


def relative(ob: Obstacle, heading: Dir) -> tuple[float, float]:
    """(seitlich, längs) in cm aus Sicht eines Roboters mit Blick `heading`: seitlich positiv = rechts, längs positiv = voraus."""
    return {Dir.N: (ob.dx, ob.dy), Dir.E: (-ob.dy, ob.dx), Dir.S: (-ob.dx, -ob.dy), Dir.W: (ob.dy, -ob.dx)}[heading]


def to_map(lateral: float, along: float, heading: Dir) -> tuple[float, float]:
    """Umkehrung von `relative`: (seitlich, längs) -> (dx, dy)."""
    return {Dir.N: (lateral, along), Dir.E: (along, -lateral), Dir.S: (-lateral, -along), Dir.W: (-along, lateral)}[heading]


def free_width(ob: Obstacle, heading: Dir) -> float:
    """Breite des breiteren Durchgangs neben dem Hindernis (cm), in Fahrtrichtung `heading` gesehen."""
    lateral, _ = relative(ob, heading)
    return corridor_cm() / 2 + abs(lateral) - ob.r


def lane_for(ob: Obstacle, heading: Dir, margin: float) -> float | None:
    """Seitlicher Versatz (cm, positiv = rechts der Mitte), mit dem er an dem Hindernis vorbeikommt. None = passt nicht."""
    free = free_width(ob, heading)
    if free < config.ROBOT_WIDTH_CM + 2 * margin:
        return None
    lateral, _ = relative(ob, heading)
    middle = corridor_cm() / 2 - free / 2           # Mitte des freien Streifens, auf der Gegenseite des Hindernisses
    return -middle if lateral > 0 else middle


def may_enter(maze: MazeMap, pos: Pos, d: Dir) -> bool:
    """Darf er von `pos` vorwärts in die Nachbarkachel in Richtung `d`?"""
    ob = maze.obstacles.get(step(pos, d))
    return ob is None or lane_for(ob, d, maze.obstacle_margin) is not None


def may_turn(maze: MazeMap, pos: Pos) -> bool:
    return pos not in maze.obstacles and pos not in maze.no_turn


def lanes(maze: MazeMap, pos: Pos, d: Dir) -> tuple[float, float]:
    """(Versatz während der Fahrt, Versatz am Ziel) für die Fahrt von `pos` nach `d`. (0, 0) = keine Hindernisse beteiligt."""
    here, there = maze.obstacles.get(pos), maze.obstacles.get(step(pos, d))
    ob = there or here
    lane = lane_for(ob, d, maze.obstacle_margin) if ob else None
    if lane is None:
        return 0.0, 0.0
    return lane, lane if there else 0.0


def distance_to_centre(ob: Obstacle) -> float:
    return math.hypot(ob.dx, ob.dy)
