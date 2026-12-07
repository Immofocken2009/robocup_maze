"""Hindernisse (Dosen u.ä.) in der Karte. Reine Rechnung, keine Hardware.

Ein Hindernis gehört zu einer Kachel; `dx`/`dy` sind seine Mitte in cm ab der Kachelmitte (x nach Osten, y nach Norden wie die Karte).
Die Kachel wird nicht befahren (Plan plaene/hindernisse_dosen.md): neben einer Dose bleiben im 28-cm-Gang nur ca. 21 cm für 19,5 cm
Roboterbreite. Eingetragen wird nur in noch nie befahrene Kacheln, der Weg zurück bleibt also immer frei.
"""
from dataclasses import dataclass

from navigation.maze_map import Dir, Pos


@dataclass
class Obstacle:
    tile: Pos
    dx: float
    dy: float
    r: float
    source: str = "echo"        # echo: gemessen, bevor er dran war; kontakt: erst angestoßen


def to_map(lateral: float, along: float, heading: Dir) -> tuple[float, float]:
    """(seitlich, längs) aus Sicht des Roboters (rechts und voraus positiv) -> (dx, dy)."""
    return {Dir.N: (lateral, along), Dir.E: (along, -lateral), Dir.S: (-lateral, -along), Dir.W: (-along, lateral)}[heading]
