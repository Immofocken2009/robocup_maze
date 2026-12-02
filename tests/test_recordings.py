"""Tests der Aufbereitung für die Webseite (Ansicht „Aufzeichnung“, web/server.py)."""
import asyncio
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from aiohttp import WSMsgType

from hardware.run_log import Recorder, read_run
from tests.test_run_log import record


class ViewerTest(unittest.TestCase):
    """Aufbereitung für die Webseite (web/server.py, Ansicht „Aufzeichnung“)."""

    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.path = Path(self.dir.name) / "lauf.jsonl.gz"

    def tearDown(self):
        self.dir.cleanup()

    def test_unchanged_map_is_stored_once(self):
        from web.server import Recording
        tiles = {"tiles": [{"x": 1, "y": 2, "floor": "normal", "visited": True}], "walls": [], "frontier": [],
                 "planned": [], "checkpoint": None}
        rec = Recorder()
        rec.start(self.path)
        rec.state({"action": "a", "pose": {"x": 0, "y": 0, "dir": 0}, "map": tiles, "events": ["e1"]})
        rec.state({"action": "b", "pose": {"x": 1, "y": 0, "dir": 0}, "map": tiles, "events": ["e1"]})
        rec.stop()
        states = [r["msg"] for r in read_run(self.path)[0] if r["k"] == "state"]
        self.assertIn("map", states[0])
        self.assertNotIn("map", states[1])
        view = Recording(self.path)
        _, frame = view.frame_at(view.frame_t[-1])
        self.assertEqual((frame["action"], frame["map"], frame["events"]), ("b", tiles, ["e1"]))

    def test_battery_series(self):
        from web.server import Recording
        rec = Recorder()
        rec.start(self.path)
        for volt in (8.4, 8.3, None):
            rec.state({"action": "a", "pose": {"x": 0, "y": 0, "dir": 0}, "sensors": {"battery": volt}})
        rec.stop()
        points = Recording(self.path).series["akku"]
        self.assertEqual([v for _, v in points], [8.4, 8.3])        # ohne Messwert kein Punkt

    def test_values_at_time(self):
        from web.server import Recording, _finite
        record(self.path)
        view = Recording(self.path)
        summary = view.summary()
        json.dumps(_finite(summary), allow_nan=False)
        t = summary["duration"] / 2
        at = view.at(t)
        json.dumps(_finite(at), allow_nan=False)
        self.assertTrue({"seite", "plan"} <= set(at["calc"]))
        self.assertTrue({"motors.positions", "us.measure:front", "clock.monotonic"} <= set(at["io"]))
        raw, i = at["raw"], at["cursor"]
        self.assertLessEqual(raw[i]["t"], t)
        self.assertGreater(raw[i + 1]["t"], t)


class BrowserQueueTest(unittest.IsolatedAsyncioTestCase):
    """Warteschlange je Browser (web/server.py, web/sim_session.py): Sendefehler und hängende Browser werden erkannt."""

    async def asyncSetUp(self):
        from aiohttp import web as aioweb
        from aiohttp.test_utils import TestClient, TestServer
        import web.server as server
        app = aioweb.Application()
        app.router.add_get("/ws", server.websocket)
        app.on_startup.append(server.on_startup)
        app.on_shutdown.append(server.on_shutdown)
        self.client = TestClient(TestServer(app))
        await self.client.start_server()
        self.app = app

    async def asyncTearDown(self):
        await self.client.close()

    async def connect(self):
        ws = await self.client.ws_connect("/ws")
        for _ in range(100):                        # bis der Server die Warteschlange angelegt hat
            if self.app["session"].queues:
                break
            await asyncio.sleep(0.01)
        return ws

    async def gone(self):
        for _ in range(200):
            if not self.app["session"].queues:
                return True
            await asyncio.sleep(0.01)
        return False

    async def test_send_error_closes_and_removes_the_queue(self):
        """Durchsicht 2026-12-02: brach das Senden ab, blieb die Warteschlange und wuchs weiter."""
        from aiohttp import web as aioweb
        with mock.patch.object(aioweb.WebSocketResponse, "send_str", side_effect=ConnectionResetError("weg")):
            ws = await self.connect()
            self.app["session"].send_text("x")
            msg = await ws.receive(timeout=5)
            self.assertIn(msg.type, (WSMsgType.CLOSE, WSMsgType.CLOSED, WSMsgType.CLOSING))
            self.assertTrue(await self.gone())

    async def test_browser_that_does_not_keep_up_is_dropped(self):
        from web.sim_session import QUEUE_MAX
        ws = await self.connect()
        session = self.app["session"]
        for i in range(QUEUE_MAX + 10):             # ohne await: der Sender kommt nicht dazwischen, die Warteschlange läuft voll
            session.send_text(json.dumps({"n": i}))
        self.assertFalse(session.queues)
        received = 0
        while True:
            msg = await ws.receive(timeout=5)
            if msg.type != WSMsgType.TEXT:
                break
            received += 1
        self.assertLess(received, QUEUE_MAX + 10)          # die ersten Nachrichten (Stand beim Verbinden) waren schon gesendet
        self.assertIn(msg.type, (WSMsgType.CLOSE, WSMsgType.CLOSED, WSMsgType.CLOSING))


if __name__ == "__main__":
    unittest.main()

