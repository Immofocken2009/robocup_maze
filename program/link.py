"""Verbindung zur Webseite (WebSocket): Zustand und Kamerabild hin, Befehle her (Mixin für RobotProgram)."""
import asyncio
import json
import logging

import aiohttp

import config

log = logging.getLogger("robot")


class LinkMixin:
    def _send(self, data: str):
        """Im Event-Loop, an die Webseite wenn verbunden."""
        self.latest = data
        if self.ws is not None and not self.ws.closed:
            asyncio.ensure_future(self.ws.send_str(data))

    def _send_cam(self, msg: dict):
        """Im Event-Loop, Kamerabild an die Webseite. Binär, damit es nicht als letzter Zustand gespeichert wird."""
        if self.ws is not None and not self.ws.closed:
            asyncio.ensure_future(self.ws.send_bytes(json.dumps(msg).encode()))   # binär = flüchtig

    async def link(self):
        """Verbindung zur Webseite halten, Befehle annehmen."""
        async with aiohttp.ClientSession() as session:
            while True:
                try:
                    async with session.ws_connect(config.ROBOT_LINK_URL, heartbeat=10) as ws:
                        self.ws = ws
                        log.info("Mit der Webseite verbunden")
                        if self.latest:
                            await ws.send_str(self.latest)
                        async for msg in ws:
                            if msg.type == aiohttp.WSMsgType.TEXT:
                                try:
                                    self.handle(json.loads(msg.data))
                                except (ValueError, TypeError, AttributeError):
                                    log.warning("Ungültige Nachricht von der Webseite: %s", msg.data)
                except (aiohttp.ClientError, OSError):
                    pass
                self.ws = None
                await asyncio.sleep(config.ROBOT_LINK_RETRY_S)

    def handle(self, msg: dict):
        if msg.get("cmd") == "viewers" and isinstance(msg.get("count"), int):
            self.viewers = msg["count"]
            return
        if (msg.get("cmd") == "red_mode" and msg.get("value") in config.RED_MODES
                and self.status in ("start", "finished")):
            self.red_mode = msg["value"]

