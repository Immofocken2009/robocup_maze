"""Hauptprogramm vom Roboter. Läuft per robocup-robot.service oder von Hand mit python3 main.py.

K1 Start, K2 Stopp (danach wie frisch gebootet), K3 Lack of Progress (umsetzen, nochmal K3 = weiter).
Zustand geht live an die Webseite (config.ROBOT_LINK_URL), ohne Webseite fährt er trotzdem.
Läufe landen in logs/ (hardware/run_log.py), nachrechnen mit tools/replay_run.py.
Der Code liegt im Paket program/. Hier bleiben die Namen, die Tests und tools/replay_run.py über main holen,
und das Anlegen der Hardware (die Tests tauschen die Klassen hier aus).
"""
import asyncio
import logging
import signal
import threading
import time  # noqa: F401

import config
from hardware.buttons import Buttons
from hardware.color_sensor import ColorSensor
from hardware.gyro import Gyro  # noqa: F401
from hardware.motors import Motors
from hardware.robot import RealRobot
from hardware.run_log import Clock
from hardware.ultrasonic import Ultrasonic
from hardware.vision_link import VisionLink
from program import robot_program
from program.competition import STATUS_TEXT, competition  # noqa: F401

log = logging.getLogger("robot")


class RobotProgram(robot_program.RobotProgram):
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
