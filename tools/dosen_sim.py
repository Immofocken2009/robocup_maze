"""Dosen-Szenarien in der Simulation (echter Fahrcode, mit Rauschen und Schlupf), Vergleich mit und ohne Dosenfunktion
(Plan plaene/hindernisse_dosen.md).

    python3 -m tools.dosen_sim [Seeds] [--assist 0|1] [--filter] [-v Name]
      --assist 0   ohne die Dosenfunktion (OBSTACLE_ASSIST aus)
      --filter     mit OBSTACLE_ECHO_OFFGRID_CM = 11
      -v Name      nur Szenarien mit diesem Namensanfang, dazu das Ereignisprotokoll des ersten

Spalten: fertig / wieder auf der Startkachel (daheim, wahre Lage) / besuchte Kacheln / Anstöße / Lack of Progress /
erkannte Dosen (größter Lagefehler in cm) / falsche Wände / Zeit inkl. 40 s Kalibrierzeit; mit "/" getrennt je Seed.
"""
import argparse
import logging
import math
import multiprocessing
import random
import traceback

import config
from navigation.explorer import Explorer
from simulation.sim_hardware import SimDrivingRobot, SimHardware
from simulation.sim_robot import SimWorld

TILE = 30.0
RADIUS = 3.3                        # 0,5-l-Dose
AT_WALL = 15.0 - 1.0 - RADIUS       # Mitte einer Dose, die die Wand berührt, ab Kachelmitte
FILTER_CM = 11.0


def ring() -> dict:
    """5 x 3, außen herum ein Rundgang (zwei Wege zu jeder Stelle)."""
    tiles = [{"x": x, "y": y, "walls": ("N" if y == 0 else "S") if 1 <= x <= 3 else ""} for x in range(5) for y in (0, 2)]
    tiles += [{"x": 0, "y": 1, "walls": "E"}, {"x": 4, "y": 1, "walls": "W"}]
    tiles += [{"x": x, "y": 1, "walls": "NSEW"} for x in (1, 2, 3)]
    return {"width": 5, "height": 3, "start": [0, 0], "start_dir": "E", "tiles": tiles}


def corridor(length: int = 5) -> dict:
    """Ein einziger Gang: hinter die Dose kommt er nur an ihr vorbei."""
    return {"width": length, "height": 1, "start": [0, 0], "start_dir": "E", "tiles": [{"x": x, "y": 0} for x in range(length)]}


def room() -> dict:
    """3 x 3 offen: Dose frei im Raum."""
    return {"width": 3, "height": 3, "start": [0, 0], "start_dir": "E",
            "tiles": [{"x": x, "y": y} for x in range(3) for y in range(3)]}


def can(tx: int, ty: int, dx: float = 0.0, dy: float = 0.0, r: float = RADIUS) -> dict:
    """Dose in Kachel (tx, ty), `dx`/`dy` cm ab der Kachelmitte."""
    return {"x": (tx + 0.5) * TILE + dx, "y": (ty + 0.5) * TILE + dy, "r": r}


def scenarios() -> dict[str, tuple[dict, list[dict]]]:
    """Name -> (Labyrinth, Dosen)."""
    result = {}
    for side, sign in (("rechts", -1), ("links", 1)):
        for along in (-8, 0, 8):
            result[f"ring-seite-{side}-{along:+d}"] = (ring(), [can(2, 0, along, sign * AT_WALL)])
            result[f"gang-seite-{side}-{along:+d}"] = (corridor(), [can(2, 0, along, sign * AT_WALL)])
            result[f"gang-schmaledose-{side}-{along:+d}"] = (corridor(), [can(2, 0, along, sign * (14 - 2.0), 2.0)])
    result["ecke"] = (ring(), [can(4, 0, AT_WALL, -AT_WALL)])
    result["ecke-innen"] = (ring(), [can(0, 2, -AT_WALL, AT_WALL)])
    result["sackgasse-stirn"] = (corridor(3), [can(2, 0, AT_WALL, 0)])
    result["raum-mitte"] = (room(), [can(1, 1)])
    result["raum-versetzt"] = (room(), [can(1, 0, 4, 8)])
    result["zwei"] = (ring(), [can(2, 0, 0, -AT_WALL), can(2, 2, 0, AT_WALL)])
    result["leer-ring"] = (ring(), [])
    result["leer-gang"] = (corridor(), [])
    return result


def position_errors(world: SimWorld, explorer: Explorer, cans: list[dict]) -> list[float]:
    """Je eingetragener Dose: Abstand (cm) zur nächsten echten. Die Karte liegt um die Startrichtung gedreht im Labyrinth."""
    errors = []
    for tile, obstacle in explorer.maze.obstacles.items():
        x, y = world.to_world(tile)
        dx, dy = obstacle.dx, obstacle.dy
        for _ in range(int(world.start_dir)):
            dx, dy = dy, -dx
        cx, cy = (x + 0.5) * TILE + dx, (y + 0.5) * TILE + dy
        errors.append(round(min((math.hypot(cx - c["x"], cy - c["y"]) for c in cans), default=999.0), 1))
    return errors


def run(job: tuple[str, int, bool, bool]) -> tuple[str, dict]:
    """Ein Lauf in einem eigenen Prozess (config wird darin verstellt)."""
    name, seed, assist, use_filter = job
    config.OBSTACLE_ASSIST = assist
    if use_filter:
        config.OBSTACLE_ECHO_OFFGRID_CM = FILTER_CM
    if "schmaledose" in name:
        config.OBSTACLE_DIAMETER_CM = 4.0
    data, cans = scenarios()[name]
    world = SimWorld.from_dict(dict(data, obstacles=cans))
    hardware = SimHardware(world, noise=True, slip=True)
    hardware.body.rng = random.Random(seed)
    hardware.ultrasonic.rng = random.Random(seed + 1000)
    robot = SimDrivingRobot(hardware)
    explorer = Explorer(robot)
    robot.start_clock()
    try:
        explorer.run()
    except Exception as exc:        # auch TimeUp: der Lauf zählt, die Zeile nennt den Grund
        explorer.mode = f"{type(exc).__name__}: {exc} {traceback.format_exc()[-300:]}"
    body = hardware.body
    wrong = sum(world.wall(world.to_world(p), world.to_world_dir(d)) != present
                for p, d, present in explorer.maze.walls() if world.to_world(p) in world.tiles)
    return f"{name}#{seed}", {
        "mode": explorer.mode,
        "home": body.tile_at(body.x, body.y) == world.start,
        "tiles": len(explorer.maze.visited),
        "contacts": body.contacts,
        "lop": body.lop,
        "errors": position_errors(world, explorer, cans),
        "wrong": wrong,
        "time": round(robot.time()),
        "events": list(explorer.events),
    }


def row(name: str, runs: list[dict]) -> str:
    n = len(runs)
    joined = lambda key: "/".join(str(r[key]) for r in runs)
    errors = [e for r in runs for e in r["errors"]]
    found = f"{len(errors)} ({max(errors):.0f})" if errors else "-"
    return (f"{name:28s} {sum(r['mode'] == 'fertig' for r in runs)}/{n}   {sum(r['home'] for r in runs)}/{n}   "
            f"{joined('tiles'):9s} {joined('contacts'):7s} {sum(r['lop'] for r in runs)}  {found:12s} "
            f"{joined('wrong'):8s} {joined('time')}")


def main():
    parser = argparse.ArgumentParser(description="Dosen-Szenarien in der Simulation")
    parser.add_argument("seeds", type=int, nargs="?", default=3)
    parser.add_argument("--assist", type=int, choices=(0, 1), default=1)
    parser.add_argument("--filter", action="store_true")
    parser.add_argument("-v", dest="only", metavar="Name")
    args = parser.parse_args()
    logging.disable(logging.CRITICAL)
    names = [n for n in scenarios() if args.only is None or n.startswith(args.only)]
    if not names:
        parser.error(f"kein Szenario beginnt mit {args.only!r}")
    jobs = [(n, s, bool(args.assist), args.filter) for n in names for s in range(args.seeds)]
    # "fork": die Importe oben sind dann schon geladen (nach dem Verzweigen schlüge der Import von lgpio fehl)
    with multiprocessing.get_context("fork").Pool(maxtasksperchild=1) as pool:
        results = dict(pool.map(run, jobs, chunksize=1))
    print(f"{'Szenario':28s} fertig daheim Kacheln Kontakte LoP Dose(Fehler cm) falscheWaende Zeit")
    for name in names:
        print(row(name, [results[f"{name}#{s}"] for s in range(args.seeds)]))
    for key, result in [(k, r) for k, r in results.items() if r["mode"] != "fertig"][:8]:
        print(" ", key, result["mode"][:300])
    if args.only:
        first = results[f"{names[0]}#0"]
        print("\n".join(first.pop("events")))
        print(first)


if __name__ == "__main__":
    main()
