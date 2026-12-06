"""Tests des Einzeichnen-Backends (web/annotations.py, mit nachgebautem Lauf in einem Temp-Ordner)."""
import gzip
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from aiohttp import web
from aiohttp.test_utils import TestClient, TestServer
from PIL import Image

from web import annotations

RUN = "2026-12-01_10-00-00.jsonl.gz"
GOOD = {"walls": [[[10, 20], [100, 200.5]]], "edges": [{"x": 50, "y0": 10, "y1": 90}],
        "seams": [[[0, 0], [320, 240]]], "tags": ["unscharf"]}


def make_run(log_dir: Path, name=RUN, n=3):
    cam = bytearray()
    lines = [{"k": "head", "t": 0}, {"k": "state", "t": 0.1, "msg": {"action": "fährt vorwärts"}}]
    for i in range(n):
        buf = io.BytesIO()
        Image.new("RGB", (640, 480), (i * 50, 10, 10)).save(buf, "JPEG")
        jpeg = buf.getvalue()
        lines.append({"k": "cam", "t": i + 0.5, "ct": i + 0.4, "off": len(cam), "len": len(jpeg), "w": 640, "h": 480,
                      "det": {}})
        cam += jpeg
        if i == 0:
            lines.append({"k": "state", "t": 0.7, "msg": {"action": None}})
    with gzip.open(log_dir / name, "wt", encoding="utf-8") as f:
        for r in lines:
            f.write(json.dumps(r, ensure_ascii=False, separators=(",", ":")) + "\n")
    (log_dir / (name[:-len(".jsonl.gz")] + ".cam")).write_bytes(bytes(cam))


class AnnotationsTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.logs = root / "logs"
        self.logs.mkdir()
        self.file = root / "data" / "annotationen.json"
        make_run(self.logs)
        # Lauf ohne .cam und Lauf ohne cam-Zeilen tauchen nicht auf
        with gzip.open(self.logs / "2026-11-01_10-00-00.jsonl.gz", "wt") as f:
            f.write('{"k":"head","t":0}\n')
        with gzip.open(self.logs / "2026-11-02_10-00-00.jsonl.gz", "wt") as f:
            f.write('{"k":"head","t":0}\n')
        (self.logs / "2026-11-02_10-00-00.cam").write_bytes(b"")
        for p in (mock.patch.object(annotations, "LOG_DIR", self.logs), mock.patch.object(annotations, "ANNOT_FILE", self.file)):
            p.start()
            self.addCleanup(p.stop)
        annotations._scan_cache.clear()
        app = web.Application()
        annotations.add_annotation_routes(app)
        self.client = TestClient(TestServer(app))
        await self.client.start_server()
        self.addAsyncCleanup(self.client.close)
        self.addCleanup(self.tmp.cleanup)

    async def save(self, ann, i=0, run=RUN):
        return await self.client.post("/api/annot/item", json={"run": run, "i": i, "annotation": ann})

    async def test_runs(self):
        make_run(self.logs, "2026-12-03_10-00-00.jsonl.gz", n=2)
        data = await (await self.client.get("/api/annot/runs")).json()
        self.assertEqual([r["name"] for r in data["runs"]], ["2026-12-03_10-00-00.jsonl.gz", RUN])
        self.assertEqual(data["runs"][1], {"name": RUN, "frames": 3, "labelled": 0})
        await self.save(GOOD, 1)
        data = await (await self.client.get("/api/annot/runs")).json()
        self.assertEqual(data["runs"][1]["labelled"], 1)

    async def test_frames(self):
        await self.save(GOOD, 2)
        data = await (await self.client.get("/api/annot/frames", params={"run": RUN})).json()
        self.assertEqual(data["run"], RUN)
        self.assertEqual(data["labelled"], 1)
        self.assertEqual([f["i"] for f in data["frames"]], [0, 1, 2])
        self.assertEqual(data["frames"][0]["action"], "fährt vorwärts")
        self.assertIsNone(data["frames"][1]["action"])
        self.assertEqual((data["frames"][0]["w"], data["frames"][0]["h"]), (640, 480))
        self.assertEqual([f["done"] for f in data["frames"]], [False, False, True])
        self.assertEqual((await self.client.get("/api/annot/frames", params={"run": "2026-01-01_00-00-00.jsonl.gz"})).status, 404)

    async def test_image(self):
        async def size(**params):
            reply = await self.client.get("/api/annot/image", params={"run": RUN, **params})
            self.assertEqual(reply.status, 200)
            self.assertEqual(reply.content_type, "image/jpeg")
            return Image.open(io.BytesIO(await reply.read())).size
        self.assertEqual(await size(i=0, w=320), (320, 240))
        self.assertEqual(await size(i=1), (640, 480))        # Standard 960 vergrößert nicht
        self.assertEqual(await size(i=2, w=10), (160, 120))  # Untergrenze
        self.assertEqual(await size(i=2, w=99999), (640, 480))

    async def test_image_errors(self):
        for params, status in (({"run": RUN, "i": 3}, 404), ({"run": RUN, "i": -1}, 404),
                               ({"run": RUN, "i": "x"}, 400), ({"run": RUN, "i": 0, "w": "breit"}, 400),
                               ({"run": "../x", "i": 0}, 400), ({"run": "../../etc/passwd", "i": 0}, 400),
                               ({"run": "a/b.jsonl.gz", "i": 0}, 400), ({"run": "2026-01-01_00-00-00.jsonl.gz", "i": 0}, 404),
                               ({"i": 0}, 400)):
            reply = await self.client.get("/api/annot/image", params=params)
            self.assertEqual(reply.status, status, params)
            self.assertIn("error", await reply.json())
            self.assertNotIn(self.tmp.name, json.dumps(await reply.json()))

    async def test_schraege_kante(self):
        slanted = dict(GOOD, edges=[{"x": 50, "y0": 10, "y1": 90, "x1": 70}, {"x": 5, "y0": 1, "y1": 9, "x1": 5}])
        self.assertEqual((await self.save(slanted)).status, 200)
        item = await (await self.client.get("/api/annot/item", params={"run": RUN, "i": 0})).json()
        self.assertEqual(item["edges"], [{"x": 50, "y0": 10, "y1": 90, "x1": 70}, {"x": 5, "y0": 1, "y1": 9}])
        bad = dict(GOOD, edges=[{"x": 50, "y0": 10, "y1": 90, "x1": 999}])
        self.assertEqual((await self.save(bad)).status, 400)

    async def test_roundtrip(self):
        self.assertEqual(await (await self.client.get("/api/annot/item", params={"run": RUN, "i": 0})).json(), {})
        self.assertEqual((await self.save(GOOD)).status, 200)
        item = await (await self.client.get("/api/annot/item", params={"run": RUN, "i": 0})).json()
        self.assertEqual(item["walls"], [[[10, 20], [100, 200.5]]])
        self.assertEqual(item["edges"], GOOD["edges"])
        self.assertEqual(item["tags"], ["unscharf"])
        self.assertIn("saved", item)
        stored = json.loads(self.file.read_text())
        self.assertEqual(list(stored), [f"{RUN}#0"])
        # nur Tags ist auch eine Zeichnung, fehlende Felder werden leer
        await self.save({"tags": ["dunkel"]}, 1)
        item = await (await self.client.get("/api/annot/item", params={"run": RUN, "i": 1})).json()
        self.assertEqual((item["walls"], item["edges"], item["seams"]), ([], [], []))

    async def test_validation(self):
        w = lambda pts: {"walls": [pts]}
        bad = [
            {"foo": 1}, [], {"walls": [[[1, 2]]]}, w([[0, i] for i in range(9)]), {"walls": [[[0, 0], [1, 1]]] * 13},
            w([[321, 0], [0, 0]]), w([[0, 241], [0, 0]]), w([[-1, 0], [0, 0]]), w([[True, 0], [0, 0]]),
            w([["1", 0], [0, 0]]), w([[float("nan"), 0], [0, 0]]), w([[0, 0, 0], [0, 0]]),
            {"edges": [{"x": 1, "y0": 2}]}, {"edges": [{"x": 1, "y0": 2, "y1": 3, "z": 4}]},
            {"edges": [{"x": 1, "y0": 2, "y1": 300}]}, {"edges": [{"x": 1, "y0": 0, "y1": 1}] * 21},
            {"seams": [[[0, 0], [1, 1], [2, 2]]]}, {"seams": [[[0, 0], [1, 1]]] * 13},
            {"tags": ["quatsch"]}, {"tags": ["dunkel", "dunkel"]}, {"tags": "dunkel"}, {"walls": "x"},
        ]
        for ann in bad:
            reply = await self.save(ann)
            self.assertEqual(reply.status, 400, ann)
            self.assertIn("error", await reply.json())
        self.assertFalse(self.file.exists())
        self.assertEqual((await self.client.post("/api/annot/item", data="kein json")).status, 400)
        for body in ({"run": "../x", "i": 0, "annotation": GOOD}, {"run": RUN, "i": "0", "annotation": GOOD},
                     {"run": RUN, "i": True, "annotation": GOOD}, {"i": 0, "annotation": GOOD}, [1]):
            self.assertEqual((await self.client.post("/api/annot/item", json=body)).status, 400, body)
        self.assertEqual((await self.save(GOOD, 3)).status, 404)
        self.assertEqual((await self.save(GOOD, 0, "2026-01-01_00-00-00.jsonl.gz")).status, 404)
        self.assertEqual((await self.save({"walls": [[[0, 0], [320, 240]]] * 12, "edges": [{"x": 0, "y0": 0, "y1": 1}] * 20,
                                           "tags": list(annotations.TAGS)})).status, 200)

    async def test_delete_by_empty(self):
        await self.save(GOOD, 0)
        await self.save({"tags": ["dunkel"]}, 1)
        await self.save({"walls": [], "edges": [], "seams": [], "tags": []}, 0)
        self.assertEqual(list(json.loads(self.file.read_text())), [f"{RUN}#1"])
        self.assertEqual(await (await self.client.get("/api/annot/item", params={"run": RUN, "i": 0})).json(), {})

    async def test_corrupt_file(self):
        self.file.parent.mkdir(parents=True)
        for content in ("{kaputt", "[1,2]", ""):
            self.file.write_text(content)
            self.assertEqual(await (await self.client.get("/api/annot/item", params={"run": RUN, "i": 0})).json(), {})
            self.assertEqual((await self.client.get("/api/annot/export")).status, 200)
            self.assertEqual((await self.client.get("/api/annot/runs")).status, 200)
        self.file.write_text("{kaputt")
        self.assertEqual((await self.save(GOOD)).status, 200)
        self.assertEqual(list(json.loads(self.file.read_text())), [f"{RUN}#0"])

    async def test_export(self):
        reply = await self.client.get("/api/annot/export")
        self.assertEqual(await reply.json(), {})       # ohne Datei leer
        await self.save(GOOD)
        reply = await self.client.get("/api/annot/export")
        self.assertIn('attachment; filename="annotationen.json"', reply.headers["Content-Disposition"])
        self.assertEqual(list(await reply.json()), [f"{RUN}#0"])

    async def test_atomic_write(self):
        await self.save(GOOD)
        before = self.file.read_text()
        with mock.patch.object(annotations.os, "replace", side_effect=OSError("voll")):
            reply = await self.save({"tags": ["dunkel"]}, 1)
        self.assertEqual(reply.status, 500)
        self.assertNotIn(self.tmp.name, json.dumps(await reply.json()))
        self.assertEqual(self.file.read_text(), before)          # alte Datei unverändert
        self.assertEqual((await self.save({"tags": ["dunkel"]}, 1)).status, 200)
        self.assertEqual(sorted(p.name for p in self.file.parent.iterdir()), ["annotationen.json"])   # kein .tmp übrig

    async def test_cache_follows_mtime(self):
        await self.client.get("/api/annot/runs")
        make_run(self.logs, n=2)
        os.utime(self.logs / RUN, (1, 2e9))
        data = await (await self.client.get("/api/annot/runs")).json()
        self.assertEqual(data["runs"][0]["frames"], 2)


if __name__ == "__main__":
    unittest.main()
