"""Einzeichnen: Wand- und Kantenlinien auf aufgezeichnete Kamerabilder zeichnen, Pfade /api/annot.
Die Bilder kommen aus logs/<Lauf>.cam (Lauf-Log: cam-Zeilen mit off/len), die Zeichnungen stehen in data/annotationen.json."""
import asyncio
import io
import json
import math
import os
import re
import threading
from datetime import datetime

from aiohttp import web
from PIL import Image

import config
from hardware.run_log import LOG_DIR, read_lines
from vision.recording import cam_path
from web.api import _json

RUN_NAME = re.compile(r"^[\w.-]+\.jsonl\.gz$")
ANNOT_FILE = config.PROJECT_DIR / "data" / "annotationen.json"
REF_W, REF_H = 320, 240             # Bezugsbild, in dem alle Koordinaten stehen
TAGS = ("kein_wandfuss", "offener_raum", "unscharf", "dunkel")
MAX_WALLS, MAX_EDGES, MAX_SEAMS = 12, 20, 12
MIN_PTS, MAX_PTS = 2, 8
IMG_W_MIN, IMG_W_MAX, IMG_W_DEFAULT = 160, 2592, 960
JPEG_QUALITY = 85
_ACTION = re.compile(r'"action":("(?:[^"\\]|\\.)*"|null)')

_lock = threading.Lock()
_scan_cache: dict[str, tuple[float, list[dict]]] = {}     # Lauf -> (mtime, cam-Zeilen mit Aktion)


class BadRequest(Exception):
    pass


# --- Lauf lesen -------------------------------------------------------------------------

def _scan(name: str) -> list[dict] | None:
    """cam-Zeilen eines Laufs (mit zuletzt bekannter Aktion), None wenn es den Lauf oder die .cam-Datei nicht gibt.
    Nur cam- und state-Zeilen werden angefasst, der Rest wird nicht geparst. Ergebnis wird je (Name, mtime) gemerkt."""
    path = LOG_DIR / name
    try:
        mtime = path.stat().st_mtime
    except OSError:
        return None
    if not cam_path(path).is_file():
        return None
    with _lock:
        hit = _scan_cache.get(name)
    if hit and hit[0] == mtime:
        return hit[1]
    lines, _ = read_lines(path)
    frames: list[dict] = []
    action = None
    for line in lines:
        if line.startswith('{"k":"cam"'):
            try:
                r = json.loads(line)
                frames.append({"i": len(frames), "ct": r["ct"], "w": r["w"], "h": r["h"], "action": action,
                               "off": r["off"], "len": r["len"]})
            except (ValueError, KeyError):
                continue
        elif line.startswith('{"k":"state"'):
            m = _ACTION.search(line)
            if m:
                action = json.loads(m.group(1))
    with _lock:
        _scan_cache[name] = (mtime, frames)
    return frames


def _check_run(request: web.Request) -> str:
    name = request.query.get("run", "")
    if not RUN_NAME.match(name):
        raise BadRequest("Ungültiger Laufname")
    return name


# --- Zeichnungen ------------------------------------------------------------------------

def _load() -> dict:
    """Ganze Datei, kaputt oder fehlend zählt als leer."""
    try:
        data = json.loads(ANNOT_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _write(data: dict):
    ANNOT_FILE.parent.mkdir(parents=True, exist_ok=True)
    tmp = ANNOT_FILE.with_name(ANNOT_FILE.name + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, ANNOT_FILE)


def _num(v, hi: float, what: str) -> float:
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or not 0 <= v <= hi:
        raise BadRequest(f"{what}: Zahl zwischen 0 und {hi:g} erwartet")
    return float(v)


def _point(p, what: str) -> list:
    if not isinstance(p, (list, tuple)) or len(p) != 2:
        raise BadRequest(f"{what}: Punkt muss [x, y] sein")
    return [_num(p[0], REF_W, what + " x"), _num(p[1], REF_H, what + " y")]


def _lines(value, what: str, limit: int, min_pts: int, max_pts: int) -> list:
    if not isinstance(value, list) or len(value) > limit:
        raise BadRequest(f"{what}: Liste mit höchstens {limit} Einträgen erwartet")
    result = []
    for line in value:
        if not isinstance(line, list) or not min_pts <= len(line) <= max_pts:
            raise BadRequest(f"{what}: je {min_pts} bis {max_pts} Punkte erwartet")
        result.append([_point(p, what) for p in line])
    return result


def validate(ann) -> dict:
    """Prüft eine Zeichnung und gibt die bereinigte Fassung zurück (BadRequest mit deutschem Text bei Fehlern)."""
    if not isinstance(ann, dict):
        raise BadRequest("annotation muss ein Objekt sein")
    unknown = set(ann) - {"walls", "edges", "seams", "tags", "saved"}
    if unknown:
        raise BadRequest("Unbekannte Felder: " + ", ".join(sorted(map(str, unknown))))
    walls = _lines(ann.get("walls", []), "walls", MAX_WALLS, MIN_PTS, MAX_PTS)
    seams = _lines(ann.get("seams", []), "seams", MAX_SEAMS, 2, 2)
    edges_in = ann.get("edges", [])
    if not isinstance(edges_in, list) or len(edges_in) > MAX_EDGES:
        raise BadRequest(f"edges: Liste mit höchstens {MAX_EDGES} Einträgen erwartet")
    edges = []
    for e in edges_in:
        if not isinstance(e, dict) or set(e) not in ({"x", "y0", "y1"}, {"x", "y0", "y1", "x1"}):
            raise BadRequest("edges: je {x, y0, y1} erwartet, optional x1 für schräge Kanten")
        edge = {"x": _num(e["x"], REF_W, "edges x"), "y0": _num(e["y0"], REF_H, "edges y0"),
                "y1": _num(e["y1"], REF_H, "edges y1")}
        if "x1" in e:       # x gehört zu y0, x1 zu y1; fehlt x1, ist die Kante senkrecht
            x1 = _num(e["x1"], REF_W, "edges x1")
            if x1 != edge["x"]:
                edge["x1"] = x1
        edges.append(edge)
    tags = ann.get("tags", [])
    if not isinstance(tags, list) or any(not isinstance(t, str) or t not in TAGS for t in tags):
        raise BadRequest("tags: nur " + ", ".join(TAGS) + " erlaubt")
    if len(set(tags)) != len(tags):
        raise BadRequest("tags: doppelte Einträge")
    return {"walls": walls, "edges": edges, "seams": seams, "tags": tags}


def _count_labelled(data: dict, name: str) -> int:
    prefix = name + "#"
    return sum(1 for k in data if k.startswith(prefix))


# --- Handler ----------------------------------------------------------------------------

def _runs_sync() -> list[dict]:
    try:
        names = sorted((p.name for p in LOG_DIR.glob("*.jsonl.gz") if RUN_NAME.match(p.name)), reverse=True)
    except OSError:
        return []
    data = _load()
    runs = []
    for name in names:
        frames = _scan(name)
        if frames:
            runs.append({"name": name, "frames": len(frames), "labelled": _count_labelled(data, name)})
    return runs


async def runs_list(request: web.Request) -> web.Response:
    return _json({"runs": await asyncio.to_thread(_runs_sync)})


def _frames_sync(name: str):
    frames = _scan(name)
    if frames is None:
        return None
    data = _load()
    out = [{"i": f["i"], "ct": f["ct"], "w": f["w"], "h": f["h"], "action": f["action"],
            "done": f"{name}#{f['i']}" in data} for f in frames]
    return {"run": name, "frames": out, "labelled": _count_labelled(data, name)}


async def frames_list(request: web.Request) -> web.Response:
    try:
        name = _check_run(request)
    except BadRequest as e:
        return _json({"error": str(e)}, 400)
    result = await asyncio.to_thread(_frames_sync, name)
    if result is None:
        return _json({"error": "Lauf nicht gefunden"}, 404)
    return _json(result)


def _index(request: web.Request, key: str = "i") -> int:
    try:
        return int(request.query.get(key, ""))
    except ValueError:
        raise BadRequest("Ungültiger Bildindex")


def _image_sync(name: str, i: int, width: int) -> bytes | None:
    frames = _scan(name)
    if frames is None or not 0 <= i < len(frames):
        return None
    f = frames[i]
    try:
        with open(cam_path(LOG_DIR / name), "rb") as fh:
            fh.seek(f["off"])
            raw = fh.read(f["len"])
        img = Image.open(io.BytesIO(raw)).convert("RGB")
    except (OSError, ValueError):
        return None
    if width < img.width:
        img = img.resize((width, max(1, round(img.height * width / img.width))), Image.LANCZOS)
    out = io.BytesIO()
    img.save(out, "JPEG", quality=JPEG_QUALITY)
    return out.getvalue()


async def image(request: web.Request) -> web.Response:
    try:
        name = _check_run(request)
        i = _index(request)
        try:
            width = int(request.query.get("w", IMG_W_DEFAULT))
        except ValueError:
            raise BadRequest("Ungültige Breite")
    except BadRequest as e:
        return _json({"error": str(e)}, 400)
    width = max(IMG_W_MIN, min(IMG_W_MAX, width))
    jpeg = await asyncio.to_thread(_image_sync, name, i, width)
    if jpeg is None:
        return _json({"error": "Bild nicht gefunden"}, 404)
    return web.Response(body=jpeg, content_type="image/jpeg")


async def item_get(request: web.Request) -> web.Response:
    try:
        name = _check_run(request)
        i = _index(request)
    except BadRequest as e:
        return _json({"error": str(e)}, 400)
    with _lock:
        data = _load()
    return _json(data.get(f"{name}#{i}", {}))


def _save_sync(name: str, i: int, ann: dict) -> bool:
    """False: Lauf oder Bild gibt es nicht."""
    frames = _scan(name)
    if frames is None or not 0 <= i < len(frames):
        return False
    key = f"{name}#{i}"
    with _lock:
        data = _load()
        if ann["walls"] or ann["edges"] or ann["seams"] or ann["tags"]:
            data[key] = {**ann, "saved": datetime.now().isoformat(timespec="seconds")}
        else:
            data.pop(key, None)
        _write(data)
    return True


async def item_post(request: web.Request) -> web.Response:
    try:
        body = await request.json()
    except ValueError:
        return _json({"error": "Ungültiges JSON"}, 400)
    try:
        if not isinstance(body, dict) or not isinstance(body.get("run"), str) or not RUN_NAME.match(body["run"]):
            raise BadRequest("Ungültiger Laufname")
        i = body.get("i")
        if isinstance(i, bool) or not isinstance(i, int):
            raise BadRequest("Ungültiger Bildindex")
        ann = validate(body.get("annotation"))
    except BadRequest as e:
        return _json({"error": str(e)}, 400)
    try:
        found = await asyncio.to_thread(_save_sync, body["run"], i, ann)
    except OSError:
        return _json({"error": "Speichern fehlgeschlagen"}, 500)
    if not found:
        return _json({"error": "Bild nicht gefunden"}, 404)
    return _json({"ok": True})


async def export(request: web.Request) -> web.Response:
    with _lock:
        data = _load()
    return web.Response(text=json.dumps(data, ensure_ascii=False, indent=1), content_type="application/json",
                        headers={"Content-Disposition": 'attachment; filename="annotationen.json"'})


def add_annotation_routes(app: web.Application):
    app.router.add_get("/api/annot/runs", runs_list)
    app.router.add_get("/api/annot/frames", frames_list)
    app.router.add_get("/api/annot/image", image)
    app.router.add_get("/api/annot/item", item_get)
    app.router.add_post("/api/annot/item", item_post)
    app.router.add_get("/api/annot/export", export)
