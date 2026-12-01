"""Schnittstelle zwischen Explorer und Roboter.

Der Explorer benutzt nur diese Methoden. Die Simulation (simulation/sim_robot.py)
und später der echte Roboter setzen sie um.
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import Enum

from navigation.maze_map import TileType


class MoveStatus(Enum):
    OK = "ok"            # eine Kachel gefahren (vorwärts bzw. rückwärts)
    BLOCKED = "blocked"  # Wand vorne (rückwärts: hinten), nicht gefahren
    AVOIDED = "avoided"  # verbotene Kachel erkannt (z.B. schwarz), zurück auf die alte Kachel gefahren


@dataclass
class MoveResult:
    status: MoveStatus
    floor: TileType | None = None   # Boden der neuen Kachel (OK) bzw. der erkannten Kachel (AVOIDED)
    measured: bool = False          # BLOCKED: Wand vorne schon VOR der Fahrt gemessen (keine Fahrt, kein Festfahren)


class RobotInterface(ABC):
    speed_factor = 1.0      # Fahrtempo vorwärts relativ zum Normalen; der Explorer setzt es > 1 auf bekannten Strecken (kachelweise Roboter ignorieren es)

    @abstractmethod
    def read_walls(self) -> dict[str, bool]:
        """Wände an der aktuellen Kachel: {'front': bool, 'left': bool, 'right': bool}."""

    @abstractmethod
    def read_floor(self) -> TileType:
        """Boden unter dem Farbsensor."""

    @abstractmethod
    def forward(self, avoid: set[TileType]) -> MoveResult:
        """Eine Kachel vorwärts fahren. Erkennt der Farbsensor vorne einen Boden aus
        `avoid`, hält der Roboter an und fährt zurück (MoveStatus.AVOIDED)."""

    @abstractmethod
    def backward(self) -> MoveResult:
        """Eine Kachel rückwärts fahren (Blickrichtung bleibt). Nur auf eine schon besuchte Kachel: der Farbsensor sitzt
        vorne und sieht den Boden hinter dem Roboter nicht. Wand hinten: MoveStatus.BLOCKED, der Roboter steht wieder
        auf der alten Kachel."""

    @abstractmethod
    def turn_left(self):
        """90° nach links drehen."""

    @abstractmethod
    def turn_right(self):
        """90° nach rechts drehen."""

    def curve(self, direction: int) -> MoveResult | None:
        """Bogen über zwei bekannte Kacheln (vorwärts, 90° drehen, vorwärts in einem): direction +1 rechts, -1 links. None = kann dieser
        Roboter nicht (oder gerade nicht), dann fährt der Explorer vorwärts, drehen, vorwärts. BLOCKED = nicht durchgekommen, er steht
        wieder nahe der Startmitte in der alten Richtung."""
        return None

    @abstractmethod
    def wait(self, seconds: float):
        """Stehen bleiben (z.B. auf blauen Kacheln)."""

    @abstractmethod
    def signal_exit(self):
        """Am Start blinken für den Exit-Bonus (config.EXIT_SIGNAL_S)."""

    @abstractmethod
    def time(self) -> float:
        """Spielzeit in Sekunden, inkl. Kalibrierzeit (in der Simulation: Sim-Zeit)."""
