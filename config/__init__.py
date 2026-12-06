"""Einstellungen für den ganzen Roboter, aufgeteilt in roboter.py, navigation.py, kamera.py und programm.py.

Der Rest vom Code schreibt weiter `config.NAME`: hier kommt alles zusammen. Werte, die zur Laufzeit geändert werden
(Replay, Tests, Kachelmaß) werden auf diesem Paket gesetzt, nicht in den Dateien darunter.
"""
import json
import os
from pathlib import Path

from config.roboter import *  # noqa: F401,F403
from config.navigation import *  # noqa: F401,F403
from config.kamera import *  # noqa: F401,F403
from config.programm import *  # noqa: F401,F403
from config.roboter import SETTINGS_FILE, STEER_SETTINGS, WALL_THICKNESS_CM, ROBOT_LENGTH_CM, ROBOT_WIDTH_CM, US_FRONT_INSET_CM, US_SIDE_INSET_CM  # noqa: F401


def read_settings(path: Path = SETTINGS_FILE) -> dict[str, float]:
    """Gespeicherte Einstellungen lesen, nur bekannte Namen und Zahlen im erlaubten Bereich.
    Datei fehlt oder kaputt: leeres dict, dann gelten die Standardwerte."""
    try:
        data = json.loads(Path(path).read_text())
    except (OSError, ValueError):
        return {}
    values = {}
    for name, (_label, _unit, low, high, _help) in STEER_SETTINGS.items():
        v = data.get(name) if isinstance(data, dict) else None
        if isinstance(v, (int, float)) and not isinstance(v, bool) and low <= v <= high:
            values[name] = float(v)
    return values


def write_settings(values: dict[str, float], path: Path = SETTINGS_FILE):
    """Einstellungen speichern. Erst in eine tmp-Datei, dann umbenennen, damit nie eine halbe Datei rumliegt."""
    path = Path(path)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(values, indent=2) + "\n")
    os.replace(tmp, path)


def apply_tile_size(tile_cm: float, auto: bool = False):
    """Kachelgröße setzen und alles Abgeleitete neu rechnen (der Rest liest `config.TILE_SIZE_CM` beim Aufruf)."""
    global TILE_SIZE_CM, FRONT_CENTER_CM, SIDE_CENTER_CM, CORRIDOR_CM, CORRIDOR_MAX_CM, TILE_AUTO_APPLIED
    TILE_SIZE_CM = float(tile_cm)
    FRONT_CENTER_CM = (TILE_SIZE_CM - WALL_THICKNESS_CM) / 2 - (ROBOT_LENGTH_CM / 2 - US_FRONT_INSET_CM)
    SIDE_CENTER_CM = (TILE_SIZE_CM - WALL_THICKNESS_CM) / 2 - (ROBOT_WIDTH_CM / 2 - US_SIDE_INSET_CM)
    CORRIDOR_CM = 2 * SIDE_CENTER_CM
    CORRIDOR_MAX_CM = CORRIDOR_CM + TILE_SIZE_CM / 2
    TILE_AUTO_APPLIED = auto
