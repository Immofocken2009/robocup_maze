"""Dosen-Szenarien in der Simulation (echter Fahrcode, mit Rauschen und Schlupf), Vergleich mit und ohne Dosenfunktion (Plan plaene/hindernisse_dosen.md).

    python3 -m tools.dosen_sim [Seeds] [--assist 0|1] [--filter] [-v Name]
      --assist 0   ohne die Dosenfunktion (OBSTACLE_ASSIST aus)     --filter   mit OBSTACLE_ECHO_OFFGRID_CM = 11
      -v Name      ein Szenario (Namensanfang) mit Ereignisprotokoll
Spalten: fertig / wieder auf der Startkachel (daheim, wahre Lage) / besuchte Kacheln / Anstöße / Lack of Progress / erkannte Dosen
(größter Lagefehler in cm) / falsche Wände je Seed / Zeit."""
import logging, math, multiprocessing, random, sys
from pathlib import Path

ROOT = str(Path(__file__).resolve().parent.parent)
sys.path.insert(0, ROOT)
logging.disable(logging.CRITICAL)
import config
import hardware.robot  # noqa: F401  (vor dem Verzweigen laden: lgpio im Kindprozess)

FILTER = "--filter" in sys.argv
T, R = 30.0, 3.3
OFF = 15.0 - 1.0 - R        # Mitte einer Dose, die die Wand berührt, ab Kachelmitte


def ring():
    """5 x 3, außen herum ein Rundgang (zwei Wege zu jeder Stelle)."""
    tiles = []
    for x in range(5):
        for y in (0, 2):
            walls = ""
            if 1 <= x <= 3:
                walls = "N" if y == 0 else "S"
            tiles.append({"x": x, "y": y, "walls": walls})
    tiles += [{"x": 0, "y": 1, "walls": "E"}, {"x": 4, "y": 1, "walls": "W"}]
    for x in (1, 2, 3):
        tiles.append({"x": x, "y": 1, "walls": "NSEW"})
    return {"width": 5, "height": 3, "start": [0, 0], "start_dir": "E", "tiles": tiles}


def corridor(n=5):
    """Ein einziger Gang mit Wänden an den Seiten: hinter der Dose geht es nur an ihr vorbei weiter."""
    return {"width": n, "height": 1, "start": [0, 0], "start_dir": "E", "tiles": [{"x": x, "y": 0} for x in range(n)]}


def room():
    """3 x 3 offen: Dose frei im Raum."""
    return {"width": 3, "height": 3, "start": [0, 0], "start_dir": "E", "tiles": [{"x": x, "y": y} for x in range(3) for y in range(3)]}


def can(tx, ty, dx=0.0, dy=0.0, r=R):
    return {"x": (tx + 0.5) * T + dx, "y": (ty + 0.5) * T + dy, "r": r}


def scenarios():
    s = {}
    for side, sy in (("rechts", -1), ("links", 1)):
        for lng in (-8, 0, 8):
            s[f"ring-seite-{side}-{lng:+d}"] = (ring(), [can(2, 0, lng, sy * OFF)])
            s[f"gang-seite-{side}-{lng:+d}"] = (corridor(), [can(2, 0, lng, sy * OFF)])
            s[f"gang-schmaledose-{side}-{lng:+d}"] = (corridor(), [can(2, 0, lng, sy * (14 - 2.0), 2.0)])
    s["ecke"] = (ring(), [can(4, 0, OFF, -OFF)])
    s["ecke-innen"] = (ring(), [can(0, 2, -OFF, OFF)])
    s["sackgasse-stirn"] = (corridor(3), [can(2, 0, OFF, 0)])
    s["raum-mitte"] = (room(), [can(1, 1)])
    s["raum-versetzt"] = (room(), [can(1, 0, 4, 8)])
    s["zwei"] = (ring(), [can(2, 0, 0, -OFF), can(2, 2, 0, OFF)])
    s["leer-ring"] = (ring(), [])
    s["leer-gang"] = (corridor(), [])
    return s


def run(job):
    name, seed, assist, verbose = job
    from hardware.robot import TimeUp
    from navigation.explorer import Explorer
    from simulation.sim_hardware import SimDrivingRobot, SimHardware
    from simulation.sim_robot import SimWorld
    config.OBSTACLE_ASSIST = assist
    if FILTER:
        config.OBSTACLE_ECHO_OFFGRID_CM = 11.0
    data, cans = scenarios()[name]
    if "schmaledose" in name:
        config.OBSTACLE_DIAMETER_CM = 4.0
    data = dict(data, obstacles=cans)
    world = SimWorld.from_dict(data)
    hw = SimHardware(world, noise=True, slip=True)
    hw.body.rng = random.Random(seed)
    hw.ultrasonic.rng = random.Random(seed + 1000)
    robot = SimDrivingRobot(hw)
    explorer = Explorer(robot)
    robot.start_clock()
    try:
        explorer.run()
    except TimeUp:
        explorer.mode = "Zeit abgelaufen"
    except Exception as exc:
        import traceback
        explorer.mode = f"FEHLER {type(exc).__name__}: {exc} {traceback.format_exc()[-300:]}"
    seen = {world.to_world(p) for p in explorer.maze.visited}
    wrong = []
    for p, d, present in explorer.maze.walls():
        wp, wd = world.to_world(p), world.to_world_dir(d)
        if wp in world.tiles and world.wall(wp, wd) != present:
            wrong.append((wp, wd.name, present))
    found = []
    for tile, ob in explorer.maze.obstacles.items():
        wt = world.to_world(tile)
        # Kartenrichtung -> Labyrinth: um die Startrichtung drehen
        k = int(world.start_dir)
        dx, dy = ob.dx, ob.dy
        for _ in range(k):
            dx, dy = dy, -dx
        cx, cy = (wt[0] + 0.5) * T + dx, (wt[1] + 0.5) * T + dy
        found.append((wt, min((math.hypot(cx - o["x"], cy - o["y"]) for o in cans), default=999.0)))
    out = {"mode": explorer.mode, "kacheln": len(seen), "zeit": round(robot.time()), "kontakte": hw.body.contacts, "lop": hw.body.lop,
           "start": explorer.pos == (0, 0), "dosen": [(f[0], round(f[1], 1)) for f in found], "falsch": len(wrong),
           "echt": (round(hw.body.x, 1), round(hw.body.y, 1))}
    # Wo steht er wirklich? Heimweg zählt nur, wenn er wirklich auf der Startkachel ist
    out["daheim"] = hw.body.tile_at(hw.body.x, hw.body.y) == world.start
    if verbose:
        out["log"] = list(explorer.events)
    return f"{name}#{seed}", out


if __name__ == "__main__":
    args = sys.argv[1:]
    seeds = int(args[0]) if args and args[0].isdigit() else 3
    assist = not ("--assist" in args and args[args.index("--assist") + 1] == "0")
    only = args[args.index("-v") + 1] if "-v" in args else None
    names = [n for n in scenarios() if only is None or n.startswith(only)]
    jobs = [(n, s, assist, only is not None) for n in names for s in range(seeds)]
    ctx = multiprocessing.get_context("fork")
    with ctx.Pool(4, maxtasksperchild=1) as pool:
        res = dict(pool.map(run, jobs, chunksize=1))
    print(f"{'Szenario':28s} fertig daheim Kacheln Kontakte LoP Dose(Fehler cm) falscheWaende Zeit")
    for n in names:
        rs = [res[f"{n}#{s}"] for s in range(seeds)]
        errs = [e for r in rs for _, e in r["dosen"]]
        print(f"{n:28s} {sum(r['mode']=='fertig' for r in rs)}/{seeds}   {sum(r['daheim'] for r in rs)}/{seeds}   "
              f"{'/'.join(str(r['kacheln']) for r in rs):9s} {'/'.join(str(r['kontakte']) for r in rs):7s} {sum(r['lop'] for r in rs)}  "
              f"{(str(len(errs)) + ' (' + format(max(errs), '.0f') + ')') if errs else '-':12s} {'/'.join(str(r['falsch']) for r in rs):8s} {'/'.join(str(r['zeit']) for r in rs)}")
    bad = {k: r["mode"] for k, r in res.items() if r["mode"] != "fertig"}
    for k, m in list(bad.items())[:8]:
        print(" ", k, m[:300])
    if only:
        k = f"{names[0]}#0"
        print("\n".join(res[k]["log"]))
        print(res[k])
