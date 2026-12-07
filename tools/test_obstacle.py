"""Eine echte Dose ausmessen: zeigt, was der Roboter von ihr sieht (Grundlage für die OBSTACLE_*-Werte in config/navigation.py).

Starten (im Projektordner, ohne sudo, Roboterdienst vorher stoppen: sudo systemctl stop robocup-robot):
    python3 -m tools.test_obstacle "links an der wand, mitte"      # der Text beschreibt, wo die Dose steht

Aufbau: Roboter mittig auf einer Kachel eines Gangs, Blick auf die Nachbarkachel, dort die 0,5-l-Dose. Der Roboter DREHT sich auf der
Stelle um bis zu 30° nach links und rechts (keine Fahrt). Strg+C bricht ab. Jede Messung wird an logs/dosen_messung.txt angehängt.
"""
import sys
import time

import config
from hardware import obstacle
from hardware.color_sensor import ColorSensor
from hardware.motors import Motors
from hardware.robot import RealRobot
from hardware.ultrasonic import Ultrasonic

OUT = config.PROJECT_DIR / "logs" / "dosen_messung.txt"


def report(note: str, values: dict, measured: dict, seen) -> str:
    """Eine Messung als Text (cm, Winkel in Grad, rechts positiv)."""
    fmt = lambda v: "-" if v is None else f"{v:.1f}"
    echos = "  ".join(f"{a:+.0f}°={fmt(c)}" for a, c in zip(measured.get("winkel", []), measured.get("echos", [])))
    found = "nichts erkannt" if seen is None else (f"Dose erkannt: {abs(seen.lateral):.1f} cm {'rechts' if seen.lateral > 0 else 'links'}, "
                                                   f"{seen.along:.1f} cm voraus (ab Kachelmitte), Richtung {seen.bearing:+.0f}°")
    return (f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {note}\n"
            f"  geradeaus: vorne {fmt(values['front'])}  links {fmt(values['left'])}  rechts {fmt(values['right'])}"
            f"  (verdächtig: {'ja' if obstacle.suspicious_front(values['front']) else 'nein'})\n"
            f"  gedreht:   {echos}\n  {found}\n")


def main():
    note = " ".join(sys.argv[1:]).strip()
    if not note:
        print(__doc__)
        return
    parts = []
    try:
        motors, us, color = Motors(), Ultrasonic(), ColorSensor()
        parts += [motors, us, color]
        gyro = None
        if config.GYRO_ENABLED:
            try:
                from hardware.gyro import Gyro
                gyro = Gyro()
                parts.append(gyro)
                print("Gyro misst den Nullpunkt, Roboter nicht anfassen ...")
                time.sleep(3.0)
            except Exception as exc:
                print(f"Gyro nicht nutzbar ({type(exc).__name__}: {exc}), Drehen nach Encoder")
        robot = RealRobot(motors, us, color, gyro=gyro)
        robot.reset()
        measured = {}
        robot.trace = lambda what, **v: measured.update(v) if what == "hindernis_messung" else None
        values = {side: us.median(side) for side in ("front", "left", "right")}
        seen = obstacle.measure(robot)
        text = report(note, values, measured, seen)
        print(text, end="")
        OUT.parent.mkdir(exist_ok=True)
        with OUT.open("a", encoding="utf-8") as f:
            f.write(text)
    except KeyboardInterrupt:
        print("\nAbgebrochen")
    finally:
        for part in reversed(parts):
            part.close()


if __name__ == "__main__":
    main()
