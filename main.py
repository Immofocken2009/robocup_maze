"""Hauptprogramm vom Roboter. Läuft per robocup-robot.service oder von Hand mit python3 main.py.

K1 Start, K2 Stopp (danach wie frisch gebootet), K3 Lack of Progress (umsetzen, nochmal K3 = weiter).
Zustand geht live an die Webseite (config.ROBOT_LINK_URL), ohne Webseite fährt er trotzdem.
Läufe landen in logs/ (hardware/run_log.py), nachrechnen mit tools/replay_run.py.
"""
import asyncio
import json
import logging
import queue
import signal
import threading
import time

import aiohttp

import config
from hardware.buttons import Buttons
from hardware.color_sensor import ColorSensor
from hardware.fan import Fan
from hardware.gyro import Gyro
from hardware.motors import Motors
from hardware.robot import LackOfProgress, RealRobot, RunStopped, TimeUp
from hardware.run_log import Clock, Recorder
from hardware.ultrasonic import NAMES, Ultrasonic
from navigation.explorer import Explorer
from hardware.vision_link import VisionLink
from vision.camera import CameraFeed

log = logging.getLogger("robot")

STATUS_TEXT = {
    "start": "Wartet auf K1",
    "running": "Läuft",
    "lop": "Lack of Progress: umsetzen, dann K3",
    "finished": "Fertig: K1 startet neu, K2 setzt zurück",
    "error": "Hardware antwortet nicht",
}


def competition(robot: RealRobot, explorer: Explorer, wait_lop, on_status=lambda status: None,
                calibrate: bool = True) -> bool:
    """Ein Lauf bis zum Ende, True wenn mit K2 abgebrochen. Nimmt auch tools/replay_run.py.
    calibrate: Kalibrierzeit (config.CALIBRATION_TIME_S) geht von der Spielzeit ab.
    wait_lop(): wartet nach Lack of Progress auf 'lop' (K3) oder 'stop' (K2)."""
    robot.reset()
    robot.start_clock(config.CALIBRATION_TIME_S if calibrate else 0.0)
    on_status("running")
    resume = stopped = False
    errors = 0
    while True:
        try:
            if resume:
                explorer.resume()
            else:
                explorer.run()
            break
        except LackOfProgress:
            robot.motors.float()
            explorer.mode = "Lack of Progress"
            robot.set_action("wartet auf K3", "Roboter auf den letzten Checkpoint setzen")
            on_status("lop")
            if wait_lop() == "stop":
                stopped = True
                break
            robot.clear_interrupt()
            robot.relocated()           # umgesetzt, alte Messwerte und Rückraum passen nicht mehr
            explorer.lack_of_progress()
            on_status("running")
            resume = True
        except RunStopped:
            stopped = True
            break
        except TimeUp:
            explorer.mode = "Zeit abgelaufen"
            break
        except Exception:
            log.exception("Fehler im Lauf")
            errors += 1
            if errors > config.RUN_ERROR_RETRIES:
                explorer.mode = "Fehler, siehe Aufzeichnung oder journalctl -u robocup-robot"
                break
            robot.recover()             # Karte bleibt, aktuelle Kachel neu messen
            explorer.recover()
            resume = True
    robot.motors.float()
    robot.clear_interrupt()
    return stopped


class RobotProgram:
    def __init__(self, loop: asyncio.AbstractEventLoop):
        self.loop = loop
        self.presses: queue.Queue[str] = queue.Queue()   # Tastendrücke ('start', 'stop', 'lop')
        self.status = "start"
        self.error: str | None = None
        self.red_mode = config.RED_MODE
        self.robot: RealRobot | None = None
        self.explorer: Explorer | None = None
        self.buttons: Buttons | None = None
        self.button_warning: str | None = None  # Taster gehen nicht, Retry alle HARDWARE_RETRY_S
        self._buttons_t = 0.0
        self._parts: dict = {}                  # Hardware-Teile (Name -> Objekt), fehlende werden neu versucht
        self.battery: float | None = None
        self._battery_t = 0.0
        self.motor_power: list = [None, None]
        self.gyro_warning: str | None = None    # Gyro nicht gefunden, fährt ohne
        self.brick_warning: str | None = None   # BrickPi3 antwortet bei Akku/Leistung nicht (nur Anzeige)
        self._publish_t = 0.0
        self.latest: str | None = None              # letzter Zustand für neue Verbindungen
        self.ws: aiohttp.ClientWebSocketResponse | None = None
        self.closing = False
        self.fan = Fan()
        self.camera: CameraFeed | None = None       # Kamera vorne, nur Anzeige
        self.viewers = 0                            # Browser, die zusehen (meldet die Webseite)
        self.rec = Recorder()       # Aufzeichnung (logs/)

    # --- Taster (gpiozero-Thread) -----------------------------------------------

    def on_button(self, function: str):
        if self.robot:
            if function == "stop":
                self.robot.interrupt("stop")
            elif function == "lop" and self.status == "running":
                self.robot.interrupt("lop")
        self.presses.put(function)

    def wait_for(self, *functions: str) -> str:
        """Auf Taster warten, Sensoren lesen dabei weiter für die Anzeige."""
        while not self.presses.empty():         # alte Drücke weg
            self.presses.get_nowait()
        while True:
            if self.closing:
                if "stop" in functions:         # Programm endet: wie K2, damit die Aufzeichnung abgeschlossen wird
                    return "stop"
                time.sleep(config.IDLE_SENSOR_S)
                continue
            try:
                function = self.presses.get(timeout=config.IDLE_SENSOR_S)
                if function in functions:
                    return function
            except queue.Empty:
                pass
            if self.button_warning and time.monotonic() - self._buttons_t >= config.HARDWARE_RETRY_S:
                self._init_buttons()
            try:
                with self.rec.paused():         # nur Anzeige, nicht im Lauf
                    self.robot.poll_sensors()
            except Exception as exc:            # Sensor hängt: anzeigen und weiterwarten, Thread soll nicht sterben
                text = f"Sensoren im Stand: {type(exc).__name__}: {exc}"
                if text != self.error:
                    log.error(text)
                self.error = text
            else:
                self.error = None
            self.publish()

    # --- Ablauf (Arbeits-Thread) ------------------------------------------------

    def worker(self):
        while not self._init_hardware():
            time.sleep(config.HARDWARE_RETRY_S)
        new_run = calibrate = False
        while not self.closing:
            try:                            # Thread darf nie sterben, sonst reagiert nichts mehr
                new_run, calibrate = self._cycle(new_run, calibrate)
            except Exception as exc:
                log.exception("Arbeits-Thread")
                self.error = f"{type(exc).__name__}: {exc}"
                new_run = False
                time.sleep(1.0)

    def _cycle(self, new_run: bool, calibrate: bool) -> tuple[bool, bool]:
        """Auf K1 warten (falls nicht schon gestartet), Lauf fahren, dann auf K1/K2."""
        if not new_run:
            self.status = "start"
            self.explorer = None
            self.robot.reset()
            self.robot.set_action("wartet auf K1")
            self.publish(force=True)
            self.wait_for("start")
            if self.closing:
                return False, False
            calibrate = self.double_press()
        if self._run(calibrate):            # K2: zurück auf Start
            return False, False
        self.robot.set_action("steht")
        self.publish(force=True)
        new_run = self.wait_for("start", "stop") == "start"
        return new_run, new_run and self.double_press()

    def double_press(self) -> bool:
        """Zweites K1 innerhalb START_DOUBLE_S = mit Kalibrierzeit (40 s), sonst ohne. Start wartet so lange."""
        deadline = time.monotonic() + config.START_DOUBLE_S
        while (left := deadline - time.monotonic()) > 0:
            try:
                if self.presses.get(timeout=left) == "start":
                    return True
            except queue.Empty:
                pass
        return False

    def _init_hardware(self) -> bool:
        """Teile einzeln anlegen. Die Klassen werfen nur bei fehlender Bibliothek, kaputte Hardware melden sie selbst.
        Bei Fehler bleiben die anderen Teile stehen, nur das fehlende wird neu versucht."""
        self.status = "error"
        missing = []
        for name, make in (("motors", Motors), ("us", Ultrasonic), ("color", ColorSensor)):
            if name not in self._parts:
                try:
                    self._parts[name] = make()
                except Exception as exc:
                    missing.append(f"{make.__name__}: {type(exc).__name__}: {exc}")
        if missing:
            self.error = "; ".join(missing)
            log.error("Hardware: %s", self.error)
            self.publish(force=True)
            return False
        gyro = self._init_gyro()
        self.robot = RealRobot(self._parts["motors"], self._parts["us"], self._parts["color"], on_change=self.publish,
                               clock=Clock(), settings_file=config.SETTINGS_FILE, gyro=gyro,
                               vision=VisionLink(lambda: self.camera) if config.CAM_ASSIST >= 1 and config.CAM_ENABLED else None)
        self.rec.attach(self.robot)
        self._init_buttons()
        self.error = None
        log.info("Hardware bereit")
        return True

    def _init_buttons(self):
        """Taster anlegen. Klappt es nicht (z.B. Pin belegt), versucht wait_for es später nochmal."""
        self._buttons_t = time.monotonic()
        try:
            self.buttons = Buttons(self.on_button)
        except Exception as exc:
            text = f"Taster nicht nutzbar ({type(exc).__name__}: {exc}), neuer Versuch"
            if text != self.button_warning:
                log.error(text)
            self.button_warning = text
            return
        if self.button_warning:
            log.info("Taster wieder nutzbar")
        self.button_warning = None

    def _init_gyro(self) -> Gyro | None:
        """Gyro anlegen. Fehlt nur der Sensor, meldet er sich später selbst. Fehlt die Bibliothek, fährt er ohne (Warnung, K1 geht trotzdem)."""
        self.gyro_warning = None
        if not config.GYRO_ENABLED:
            return None
        try:
            gyro = Gyro()
        except Exception as exc:
            self.gyro_warning = f"{config.GYRO_WARN_NO_DEVICE} ({type(exc).__name__}: {exc})"
            log.warning("Gyro: %s", self.gyro_warning)
            return None
        self._parts["gyro"] = gyro          # wird mit den anderen geschlossen
        return gyro

    def _run(self, calibrate: bool) -> bool:
        """Lauf mit Aufzeichnung, True bei K2."""
        robot = self.robot
        self.explorer = Explorer(robot, red_mode=self.red_mode, on_update=self._explorer_update,
                                 trace=self.rec.calc)
        self.rec.start_run(robot, self.red_mode)
        if self.camera:
            self.camera.start_recording(self.rec)       # Kamerabilder erst ab Start
        calibrate = self.rec.flow("calibrate", calibrate)
        stopped = False
        try:
            stopped = competition(robot, self.explorer, self._wait_lop, self._set_status, calibrate)
        finally:
            self.status = "finished"
            if self.camera:
                self.camera.stop_recording()
            self.rec.stop(mode=self.explorer.mode, stopped=stopped, visited=len(self.explorer.maze.visited))
        return stopped

    def _wait_lop(self) -> str:
        return self.rec.flow("lop_wait", self.wait_for("lop", "stop"))

    def _set_status(self, status: str):
        self.status = status
        self.publish(force=True)

    def _explorer_update(self):
        # kommt nur zwischen zwei Aktionen, Bewegungsanzeige ist durch
        self.robot.motion = None
        self.publish(force=True)

    def fan_loop(self):
        """Eigener Thread für den Lüfter."""
        while not self.closing:
            try:
                self.fan.update()
            except Exception:
                log.exception("Lüfter")
            time.sleep(config.FAN_INTERVAL_S)

    def shutdown(self):
        self.closing = True
        if self.camera:
            self.camera.close()
        if self.robot:
            self.robot.interrupt("stop")
            self.rec.closed.wait(1.0)       # Aufzeichnung fertig schreiben
            time.sleep(0.1)
        self._close_parts()
        if self.buttons:
            self.buttons.close()

    def _close_parts(self):
        for part in reversed(list(self._parts.values())):
            try:
                part.close()
            except Exception:
                log.exception("Beim Schließen von %s", type(part).__name__)
        self._parts = {}

    # --- Zustand an die Webseite ------------------------------------------------

    def publish(self, force: bool = False):
        """Zustand an die Webseite, gedrosselt. Arbeits-Thread."""
        now = time.monotonic()
        if not force and now - self._publish_t < config.ROBOT_PUBLISH_S:
            return
        self._publish_t = now
        with self.rec.paused():             # Akku, Motorleistung, Uhr: nur Anzeige
            msg = self.state_msg()
        self.rec.state(msg)
        data = json.dumps(msg)
        self.loop.call_soon_threadsafe(self._send, data)

    def state_msg(self) -> dict:
        r, e = self.robot, self.explorer
        msg = {
            "type": "robot",
            "status": self.status,
            "status_text": STATUS_TEXT[self.status],
            "error": self.error,
            "red_mode": self.red_mode,
            "time": r.time() if r and r.started_at is not None else None,
            "time_limit": config.TIME_LIMIT_S,
            "wall_threshold": config.WALL_THRESHOLD_CM,
            "warnings": [],
            "pose": {"x": 0, "y": 0, "dir": 0},
            "map": {"tiles": [], "walls": [], "frontier": [], "planned": [], "checkpoint": None},
            "events": [],
            "mode": "bereit",
        }
        fan = self.fan
        msg["system"] = {"cpu_temp": fan.temp, "fan_rpm": fan.rpm, "fan_level": fan.level,
                         "fan_levels": len(config.FAN_STEPS),
                         "fan_percent": round(fan.pwm / 2.55) if fan.pwm is not None else None,
                         "fan_control": "Python" if fan.python_controls else "Kernel",
                         "cpu_hot": fan.temp is not None and fan.temp >= config.CPU_HOT_C}
        if fan.warning:
            msg["warnings"].append(fan.warning)
        if self.button_warning:
            msg["warnings"].append(self.button_warning)
        if self.rec.problem():
            msg["warnings"].append(self.rec.problem())
        if self.camera:
            msg["warnings"] += self.camera.warnings()
        if msg["system"]["cpu_hot"]:
            msg["warnings"].append(f"CPU heiß ({fan.temp:.0f} °C)")
        if r:
            try:                # nur Anzeige, Lesefehler am BrickPi3 bricht den Lauf nicht ab, alte Werte bleiben
                if time.monotonic() - self._battery_t > config.BATTERY_READ_S:
                    self._battery_t = time.monotonic()
                    value = r.motors.battery()          # None = BrickPi3 antwortet nicht (meldet Motors selbst)
                    if value is not None:
                        self.battery = value
                power = list(r.motors.power())
                if None not in power:
                    self.motor_power = power
                self.brick_warning = None
            except Exception as exc:
                if self.brick_warning is None:
                    log.warning("BrickPi3 antwortet nicht (Akku/Motorleistung): %s: %s", type(exc).__name__, exc)
                self.brick_warning = f"BrickPi3 antwortet nicht ({type(exc).__name__}), Akku und Motorleistung veraltet"
            battery = self.battery
            low = battery is not None and battery < config.BATTERY_LOW_V
            msg.update(action=r.action, detail=r.detail, motion=r.motion,
                       detected={"walls": r.walls, "floor": r.floor.value if r.floor else None},
                       sensors={**r.sensors(), "battery": round(battery, 2) if battery is not None else None,
                                "motor_power": self.motor_power},
                       battery_low=low)
            for part, prefix in ((r.motors, ""), (r.us, ""), (r.color, "Farbsensor: ")):
                fault = getattr(part, "fault", "")     # Teil hängt, richtet sich selbst neu ein
                if fault:
                    msg["warnings"].append(prefix + fault)
            if r.color.warning:
                msg["warnings"].append(r.color.warning)
            if r.us.warning:
                msg["warnings"].append(r.us.warning)
            if r.us_blind():
                msg["warnings"].append(config.US_BLIND_WARN)
            elif r.us_warning():
                msg["warnings"].append(r.us_warning())
            if e and e.ignored:
                msg["warnings"].append("Ultraschall " + ", ".join(NAMES[s] for s in sorted(e.ignored))
                                       + " widerspricht der Karte (meldet offen an sicheren Wänden), wird ignoriert")
            if self.brick_warning:
                msg["warnings"].append(self.brick_warning)
            if self.gyro_warning:
                msg["warnings"].append(self.gyro_warning)
            elif r.gyro is not None:
                g = r.gyro.status()
                # "Nullpunkt wird gemessen" vor dem Lauf ist normal
                if not g["ok"] and (self.status == "running" or not g["text"].startswith("Nullpunkt")):
                    msg["warnings"].append("Gyro: " + g["text"])
            if low:
                msg["warnings"].append(f"Akku schwach ({battery:.1f} V)")
        if e:
            maze = e.maze
            frontier = maze.frontier()      # einmal rechnen, wird zweimal gebraucht
            msg.update(
                mode=e.mode,
                pose={"x": e.pos[0], "y": e.pos[1], "dir": int(e.heading)},
                map={
                    "tiles": [{"x": p[0], "y": p[1], "floor": kind.value, "visited": p in maze.visited}
                              for p, kind in maze.tiles.items()],
                    "walls": [{"x": p[0], "y": p[1], "dir": d.name, "wall": present}
                              for p, d, present in maze.walls()],
                    "frontier": [list(p) for p in frontier],
                    "planned": [list(p) for p in e.planned],
                    "checkpoint": list(e.last_checkpoint) if e.last_checkpoint else None,
                },
                events=list(e.events)[-30:],
                stats={"visited": len(maze.visited), "frontier": len(frontier)},
            )
        return msg

    def _send(self, data: str):
        """Im Event-Loop, an die Webseite wenn verbunden."""
        self.latest = data
        if self.ws is not None and not self.ws.closed:
            asyncio.ensure_future(self.ws.send_str(data))

    def _send_cam(self, msg: dict):
        """Im Event-Loop, Kamerabild an die Webseite. Binär, damit es nicht als letzter Zustand gespeichert wird."""
        if self.ws is not None and not self.ws.closed:
            asyncio.ensure_future(self.ws.send_bytes(json.dumps(msg).encode()))   # binär = flüchtig

    def start_camera(self):
        if not config.CAM_ENABLED:
            return
        self.camera = CameraFeed(lambda msg: self.loop.call_soon_threadsafe(self._send_cam, msg),
                                 wanted=lambda: self.viewers > 0 and self.ws is not None and not self.ws.closed)
        self.camera.start()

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


def main():
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    program = RobotProgram(loop)
    threading.Thread(target=program.worker, daemon=True).start()
    threading.Thread(target=program.fan_loop, daemon=True).start()
    program.start_camera()
    link = loop.create_task(program.link())
    for sig in (signal.SIGTERM, signal.SIGINT):
        loop.add_signal_handler(sig, link.cancel)
    print(f"Roboterprogramm läuft. K1 = Start, K2 = Stopp, K3 = Lack of Progress. "
          f"Webseite: {config.ROBOT_LINK_URL}")
    try:
        loop.run_until_complete(link)
    except asyncio.CancelledError:
        pass
    finally:
        program.shutdown()
        log.info("Beendet, Motoren aus")


if __name__ == "__main__":
    main()
