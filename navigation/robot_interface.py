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
    obstacle: object = None         # BLOCKED: gemessenes Hindernis voraus (hardware.obstacle.Sighting)


class RobotInterface(ABC):
    unexplored_ahead = True # Kachel voraus noch nie befahren und ohne bekanntes Hindernis (setzt der Explorer): nur dort wird eines gesucht
    echo_is_obstacle = False # in Blickrichtung steht ein bekanntes Hindernis: sein Echo ist keine Wand, Halt nach Encoder
    sighting = None         # beim Wändemessen gefundenes Hindernis voraus; der Explorer holt es ab und setzt es zurück
    speed_factor = 1.0      # Fahrtempo vorwärts relativ zum Normalen; der Explorer setzt es > 1 auf bekannten Strecken (kachelweise Roboter ignorieren es)

    @abstractmethod
    def read_walls(self) -> dict[str, bool | None]:
        """Wände an der aktuellen Kachel: {'front': bool, 'left': bool, 'right': bool}. None = unbekannt (der Sensor dieser Seite gilt
        als ausgefallen); der Explorer trägt dann nichts ein und misst die Kante mit einem anderen Sensor nach."""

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

    @abstractmethod
    def wait(self, seconds: float):
        """Stehen bleiben (z.B. auf blauen Kacheln)."""

    @abstractmethod
    def signal_exit(self):
        """Am Start blinken für den Exit-Bonus (config.EXIT_SIGNAL_S)."""

    @abstractmethod
    def time(self) -> float:
        """Spielzeit in Sekunden, inkl. Kalibrierzeit (in der Simulation: Sim-Zeit)."""
