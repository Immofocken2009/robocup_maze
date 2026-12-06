"""Ablauf eines Laufs (competition) und die Statustexte. Nimmt auch tools/replay_run.py und die Tests."""
import logging

import config
from hardware.robot import LackOfProgress, RealRobot, RunStopped, TimeUp
from navigation.explorer import Explorer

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
