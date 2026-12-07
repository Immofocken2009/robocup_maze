"""RobotProgram: Taster, Arbeits-Thread, Lüfter, Kamera und Beenden. Zustand und Webseitenverbindung kommen aus state.py und link.py."""
import asyncio
import logging
import queue
import time

import aiohttp

import config
from hardware.buttons import Buttons
from hardware.fan import Fan
from hardware.gyro import Gyro
from hardware.robot import RealRobot
from hardware.run_log import Recorder
from navigation.explorer import Explorer
from vision.camera import CameraFeed
from program.competition import competition
from program.link import LinkMixin
from program.state import StateMixin

log = logging.getLogger("robot")


class RobotProgram(StateMixin, LinkMixin):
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
        if self.robot:
            self.robot.interrupt("stop")    # zuerst anhalten: das Schließen der Kamera kann lange dauern
            # Der Arbeits-Thread schließt den Lauf selbst ab (Kamerabilder zu Ende schreiben, bis 20 s). Die Kamera darf erst
            # danach zu, sonst liest niemand mehr ihre letzten Indexzeilen.
            if not self.rec.closed.wait(config.SHUTDOWN_REC_WAIT_S):
                log.warning("Aufzeichnung nach %.0f s noch offen", config.SHUTDOWN_REC_WAIT_S)
        if self.camera:
            self.camera.close()
        if self.robot:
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

    def start_camera(self):
        if not config.CAM_ENABLED:
            return
        self.camera = CameraFeed(lambda msg: self.loop.call_soon_threadsafe(self._send_cam, msg),
                                 wanted=lambda: self.viewers > 0 and self.ws is not None and not self.ws.closed)
        self.camera.start()
