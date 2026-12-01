#!/usr/bin/env python3
"""Convert rescue.rcj.cloud Rescue Maze map JSON (RCJ scoring system format) to the project format.

Usage: python3 -I convert_rescue_rcj_cloud.py   (reads raw/rescue_rcj_cloud/<year>/*.json, writes converted/*.json)

Source format (robocup-junior/rcj-rescue-cms, models/mazeMap.js): cells keyed "x,y,z" on a doubled grid.
Odd/odd = tile, odd/even and even/odd = wall slot, even/even = corner. width = tiles in x, length = tiles in y.
The editor draws y=0 as the TOP row (y grows downward); we treat the top as north and flip y so that
project y grows north with (0,0) bottom-left. Start direction is not stored in the source: "N" is a placeholder.
Void tiles (tile.reachable not True, incl. black tiles which are reachable) get walls NESW and are listed in "void_tiles".
virtualWall cells are NOT converted to walls (counted in "virtual_walls").
"""
import json, glob, os, re
HERE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(HERE, "raw", "rescue_rcj_cloud")
OUT = os.path.join(HERE, "converted")
os.makedirs(OUT, exist_ok=True)
URL = {"2023": "https://rescue.rcj.cloud/events/2023/Maze%20Fields/{f}.json",
       "2024": "https://rescue.rcj.cloud/events/2024/Maze%20Fields/{f}.json",
       "2025": "https://rescue.rcj.cloud/events/2025/Maze/Fields/{f}.json",
       "2026": "https://rescue.rcj.cloud/events/2026/Maze/Fields/{f}.json"}
EVENT = {"2023": "RoboCup 2023 Bordeaux", "2024": "RoboCup 2024 Eindhoven",
         "2025": "RoboCup 2025 Salvador", "2026": "RoboCup 2026 Incheon"}

def conv(path, year):
    d = json.load(open(path))
    W, L = d["width"], d["length"]
    cells = {}
    for k, v in d["cells"].items():
        x, y, z = map(int, k.split(","))
        cells[(x, y, z)] = v
    zs = sorted({z for (_, _, z) in cells})
    st = d["startTile"]
    base = os.path.splitext(os.path.basename(path))[0]
    res = []
    for z in zs:
        tiles, void, notes, victims = [], [], [], []
        links = []
        nreach = 0
        for j in range(L):
            for i in range(W):
                x, y = 2 * i + 1, 2 * j + 1
                c = cells.get((x, y, z))
                t = (c or {}).get("tile") or {}
                py = L - 1 - j
                if not t.get("reachable"):
                    void.append([i, py])
                    tiles.append({"x": i, "y": py, "walls": "NESW", "floor": "normal"})
                    continue
                nreach += 1
                def w(cx, cy):
                    return bool((cells.get((cx, cy, z)) or {}).get("isWall"))
                walls = "".join(ch for ch, on in (("N", w(x, y - 1)), ("E", w(x + 1, y)),
                                                  ("S", w(x, y + 1)), ("W", w(x - 1, y))) if on)
                floor = "black" if t.get("black") else "blue" if t.get("blue") else "red" if t.get("red") \
                    else "silver" if t.get("checkpoint") else "normal"
                tiles.append({"x": i, "y": py, "walls": walls, "floor": floor})
                for a in ("ramp", "steps", "speedbump"):
                    if t.get(a): notes.append({"x": i, "y": py, "feature": a})
                if t.get("changeFloorTo", z) != z:
                    links.append({"x": i, "y": py, "to_level": t["changeFloorTo"]})
                for side, n in (("top", "N"), ("right", "E"), ("bottom", "S"), ("left", "W"), ("floor", "floor")):
                    vv = (t.get("victims") or {}).get(side)
                    if vv and vv != "None": victims.append({"x": i, "y": py, "side": n, "type": vv})
        if nreach == 0:
            continue
        sx, sj = (st["x"] - 1) // 2, (st["y"] - 1) // 2
        has_start = st["z"] == z
        out = {"name": f"{year}_{base}" + (f"_z{z}" if len(zs) > 1 else ""),
               "source": URL[year].format(f=base), "year": int(year), "event": EVENT[year],
               "license": "none stated on rescue.rcj.cloud page; scoring-system code is MIT; map data terms unspecified",
               "width": W, "height": L,
               "start": [sx, L - 1 - sj] if has_start else [tiles[0]["x"], tiles[0]["y"]],
               "start_dir": "N", "tiles": tiles,
               "level": z, "levels_in_source": zs,
               "start_is_placeholder": not has_start,
               "start_dir_note": "start direction not in source; N is a placeholder",
               "void_tiles": void,
               "level_links": links, "features": notes, "victims": victims,
               "virtual_walls": sum(1 for (cx, cy, cz), v in cells.items() if cz == z and v.get("virtualWall")),
               "orientation_note": "source y grows downward in the editor; flipped here, top row = north"}
        res.append(out)
    return res

n = 0
for year in URL:
    for p in sorted(glob.glob(os.path.join(RAW, year, "*.json"))):
        for o in conv(p, year):
            json.dump(o, open(os.path.join(OUT, o["name"] + ".json"), "w"), indent=1)
            n += 1
print("written", n)
