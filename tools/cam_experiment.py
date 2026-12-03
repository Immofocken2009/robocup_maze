"""Läufer für Kamera-Versuche (plaene/kamera_fahrverhalten/05_anleitung_kamerasession.md, 5.3): legt die echte Hardware wie main.py an,
aber ohne Explorer, und arbeitet ein Szenario aus Schritten ab. Aufgezeichnet wird wie im Lauf (Lauf-Log in logs/, Kamerabilder .cam).

  python3 -m tools.cam_experiment <name|datei.json> [--speed 0.5] [--tag Text] [--power 60] [--cam-normal]
  python3 -m tools.cam_experiment record --s 60      nur aufzeichnen (Roboter von Hand führen, Motoren stromlos)
  python3 -m tools.cam_experiment --list             mitgelieferte Szenarien (tools/cam_scenarios/*.json)

Der Roboterdienst muss gestoppt sein (sudo systemctl stop robocup-robot). K2 = Abbruch, Strg+C ebenso; am Ende und bei jedem Fehler
sind die Motoren stromlos (float, nie bremsen). Der Roboter fährt wirklich: Feld frei, nie unbeaufsichtigt.

Szenario = JSON: Liste von Schritten oder {"name", "description", "steps": [...]}. Vor jedem Schritt steht im Lauf-Log ein Eintrag
`calc what="label"` (n = laufende Nummer, text, step), damit die Auswertung die Zeitabschnitte kennt. Schritte:
  {"do":"wait","s":3}                              stehen und aufzeichnen
  {"do":"forward","cm":30}  / "backward"           robot.drive_cm(±cm) nach Encoder; mit "tile":true robot.forward() / backward() (eine Kachel, mit Kachelhalt)
  {"do":"turn","deg":90}                           Drehung auf der Stelle (Gyro, sonst Encoder), positiv = rechts; "center":true bei ±90: turn_right()/turn_left()
                                                   mit Zentrieren wie im Lauf; "encoder":true: nur nach Encoder
  {"do":"raw","dps":[l,r],"s":2}                   beide Ketten mit Drehzahl, ohne Regelung (Provozieren), danach stromlos
  {"do":"prompt","text":"..."}                     Ansage, wartet auf K1 (Aufbau ändern)
  {"do":"hand","s":3,"text":"..."}                 Ansage, Zeit läuft, Motoren stromlos (Handversuche)
  {"do":"repeat","times":5,"steps":[...]}          Gruppe mehrfach
Jeder Schritt darf haben: "label" (Text für den Eintrag), "speed" (Tempofaktor, überschreibt --speed), "max_s" (Fahrt/Drehung nach
so vielen Sekunden abbrechen und stromlos, für Provokationsversuche höchstens 3 s).
Tempo: --speed (Standard 0.5) skaliert config.DRIVE_SPEED_DPS im Prozess (nur für diesen Lauf, danach zurückgesetzt), bei forward()/backward()
mit "tile" als robot.speed_factor.
"""
import argparse
import json
import logging
import queue
import sys
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path

import config
from hardware.robot import LackOfProgress, RealRobot, RunStopped
from hardware.run_log import Recorder

log = logging.getLogger("cam_experiment")

SCENARIO_DIR = Path(__file__).resolve().parent / "cam_scenarios"
DEFAULT_SPEED = 0.5
MAX_SPEED = 1.5             # Tempofaktor: höher nur mit Absicht im Code
DEFAULT_POWER = 60          # Motorleistung in % (Motors.set_power_limit) für alle Versuche
RAW_MAX_DPS = 300           # raw: größte erlaubte Drehzahl je Kette
MAX_STEPS = 2000            # Sicherung gegen verschachtelte Wiederholungen
POLL_S = 0.05
CAM_NORMAL = {"CAM_RECORD_MODE": "normal", "CAM_REC_FPS": 15.0, "CAM_REC_QUALITY": 90}    # Aufnahmemodus für Bewegung (5.2)
DOS = ("wait", "forward", "backward", "turn", "raw", "prompt", "hand")


# --- Szenarien ---------------------------------------------------------------------

def list_scenarios() -> list[str]:
    return sorted(p.stem for p in SCENARIO_DIR.glob("*.json"))


def load_scenario(name: str) -> dict:
    """Szenario laden: Name (tools/cam_scenarios/<name>.json) oder Pfad. Prüft und entfaltet die Wiederholungen."""
    path = Path(name)
    if not (path.suffix == ".json" and path.exists()):
        path = SCENARIO_DIR / f"{name}.json"
    if not path.exists():
        raise ValueError(f"Szenario '{name}' nicht gefunden (vorhanden: {', '.join(list_scenarios()) or 'keine'})")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except ValueError as exc:
        raise ValueError(f"{path}: kein gültiges JSON ({exc})") from exc
    meta = data if isinstance(data, dict) else {"steps": data}
    steps = flatten(meta.get("steps"))
    if not steps:
        raise ValueError(f"{path}: keine Schritte")
    for i, step in enumerate(steps, 1):
        try:
            check_step(step)
        except ValueError as exc:
            raise ValueError(f"{path}, Schritt {i}: {exc}") from exc
    return {"name": meta.get("name") or path.stem, "description": meta.get("description", ""), "steps": steps}


def flatten(steps, depth: int = 0) -> list[dict]:
    if not isinstance(steps, list):
        raise ValueError("'steps' muss eine Liste sein")
    if depth > 4:
        raise ValueError("Wiederholungen zu tief verschachtelt")
    out: list[dict] = []
    for step in steps:
        if not isinstance(step, dict):
            raise ValueError(f"Schritt ist kein Objekt: {step!r}")
        if step.get("do") == "repeat":
            times = step.get("times")
            if not isinstance(times, int) or not 1 <= times <= 100:
                raise ValueError("repeat: 'times' muss eine ganze Zahl 1..100 sein")
            inner = flatten(step.get("steps"), depth + 1)
            out += [dict(s) for _ in range(times) for s in inner]
        else:
            out.append(dict(step))
        if len(out) > MAX_STEPS:
            raise ValueError(f"mehr als {MAX_STEPS} Schritte")
    return out


def _number(step: dict, key: str, low: float, high: float, required: bool = True):
    value = step.get(key)
    if value is None:
        if required:
            raise ValueError(f"{step.get('do')}: '{key}' fehlt")
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not low <= value <= high:
        raise ValueError(f"{step.get('do')}: '{key}' muss eine Zahl von {low:g} bis {high:g} sein (ist {value!r})")
    return value


def check_step(step: dict):
    """Schritt prüfen, bevor irgendetwas fährt (Fehler als ValueError mit deutscher Meldung)."""
    do = step.get("do")
    if do not in DOS:
        raise ValueError(f"unbekannter Schritt 'do': {do!r} (erlaubt: {', '.join(DOS)}, repeat)")
    _number(step, "speed", 0.05, MAX_SPEED, required=False)
    _number(step, "max_s", 0.1, 600, required=False)
    if do == "wait":
        _number(step, "s", 0, 3600)
    elif do in ("forward", "backward"):
        if step.get("tile"):
            if "cm" in step:
                raise ValueError(f"{do}: entweder 'cm' oder 'tile', nicht beides")
        else:
            _number(step, "cm", 0.1, 300)
    elif do == "turn":
        deg = _number(step, "deg", -720, 720)
        if deg == 0:
            raise ValueError("turn: 'deg' darf nicht 0 sein")
        if step.get("center") and abs(deg) != 90:
            raise ValueError("turn: 'center' geht nur bei ±90")
    elif do == "raw":
        dps = step.get("dps")
        if (not isinstance(dps, list) or len(dps) != 2
                or any(isinstance(v, bool) or not isinstance(v, (int, float)) or abs(v) > RAW_MAX_DPS for v in dps)):
            raise ValueError(f"raw: 'dps' muss [links, rechts] mit Beträgen bis {RAW_MAX_DPS} sein")
        _number(step, "s", 0, 3600)
    elif do == "hand":
        _number(step, "s", 0, 3600)
    if do in ("prompt", "hand") and not isinstance(step.get("text", ""), str):
        raise ValueError(f"{do}: 'text' muss Text sein")


def describe(step: dict) -> str:
    """Kurzer Text für den Label-Eintrag und die Ausgabe."""
    do = step["do"]
    if do == "wait":
        return f"wait {step['s']:g} s"
    if do in ("forward", "backward"):
        return f"{do} Kachel" if step.get("tile") else f"{do} {step['cm']:g} cm"
    if do == "turn":
        return f"turn {step['deg']:g} Grad" + (" zentriert" if step.get("center") else "")
    if do == "raw":
        return f"raw {step['dps'][0]:g}/{step['dps'][1]:g} dps {step['s']:g} s"
    if do == "hand":
        return f"hand {step['s']:g} s"
    return do


# --- Hardware ----------------------------------------------------------------------

@dataclass
class Hardware:
    """Alles, was der Läufer an der Hardware braucht. Tests setzen hier die Nachbauten aus tests/fakes.py ein."""
    motors: object
    us: object
    color: object
    gyro: object = None
    camera: object = None                # CameraFeed oder None (ohne Kamera); start/wait_ready/start_recording/stop_recording/close
    clock: object = time                 # monotonic() und sleep()
    make_buttons: object = None          # make_buttons(on_press) -> Objekt mit close(); None = keine Taster
    closers: list = field(default_factory=list)     # weitere Objekte mit close() (werden rückwärts geschlossen)


def default_hardware() -> Hardware:
    """Die echte Hardware wie in main.py (_init_hardware): Motoren, Ultraschall, Farbsensor, Gyro, Kamera, Taster."""
    from hardware.buttons import Buttons
    from hardware.color_sensor import ColorSensor
    from hardware.gyro import Gyro
    from hardware.motors import Motors
    from hardware.run_log import Clock
    from hardware.ultrasonic import Ultrasonic
    from vision.camera import CameraFeed
    motors, us, color = Motors(), Ultrasonic(), ColorSensor()
    closers = [color, us, motors]
    gyro = None
    if config.GYRO_ENABLED:
        try:
            gyro = Gyro()
            closers.append(gyro)
        except Exception as exc:
            print(f"Gyro nicht nutzbar ({type(exc).__name__}: {exc}), Drehen nach Encoder")
    camera = None
    if config.CAM_ENABLED:
        camera = CameraFeed(lambda msg: None, wanted=lambda: False)     # kein Browser: nur Auswertung und Aufzeichnung
        camera.start()
        closers.append(camera)
    return Hardware(motors, us, color, gyro, camera, Clock(), Buttons, closers)


# --- Läufer ------------------------------------------------------------------------

class Experiment:
    """Ein Versuch: Szenario oder `record`. run() gibt den Programmcode zurück (0 = fertig, 1 = Fehler, 130 = mit K2/Strg+C abgebrochen)."""

    def __init__(self, hw: Hardware, speed: float = DEFAULT_SPEED, tag: str = "", power: int = DEFAULT_POWER,
                 log_dir: Path | None = None, out=print, cam_normal: bool = False):
        self.hw = hw
        self.speed = speed
        self.tag = tag
        self.power = power
        self.log_dir = log_dir
        self.out = out
        self.cam_normal = cam_normal
        self.stop = threading.Event()
        self.presses: queue.Queue[str] = queue.Queue()
        self.robot: RealRobot | None = None
        self.rec = Recorder()
        self.path: Path | None = None
        self._step_id = 0
        self._saved_config: dict = {}
        self._last_state = (0.0, "")

    # --- Taster (gpiozero-Thread) ---

    def on_button(self, function: str):
        if function == "stop":
            self.abort()
        elif function == "start":
            self.presses.put("start")

    def abort(self):
        self.stop.set()
        if self.robot is not None:
            self.robot.interrupt("stop")

    # --- Ablauf ---

    def run(self, steps: list[dict] | None, name: str, record_s: float | None = None) -> int:
        """steps: Szenario; None = nur aufzeichnen für record_s Sekunden (Motoren stromlos)."""
        hw = self.hw
        buttons = None
        code = 0
        stopped = False
        try:
            self._apply_config()
            robot = self.robot = RealRobot(hw.motors, hw.us, hw.color, on_change=self._on_change, clock=hw.clock, gyro=hw.gyro)
            self.rec.attach(robot)
            if hasattr(hw.motors, "set_power_limit"):
                hw.motors.set_power_limit(self.power)
            robot.reset()
            if hw.make_buttons is not None:
                buttons = hw.make_buttons(self.on_button)
            self._start_recording(name, steps)
            if hw.camera is not None:
                if not hw.camera.wait_ready(config.CAM_START_S):
                    self.out("Warnung: die Kamera liefert noch kein Bild, Aufzeichnung läuft trotzdem")
                hw.camera.start_recording(self.rec)
            if steps is None:
                self._record_only(record_s)
            else:
                self._do_steps(steps)
        except (RunStopped, KeyboardInterrupt):
            stopped = True
        except Exception as exc:
            log.exception("Fehler im Versuch")
            self.out(f"FEHLER: {type(exc).__name__}: {exc}")
            code = 1
        finally:
            self._finish(buttons, stopped, code)
        if stopped and code == 0:
            self.out("Abgebrochen (K2 / Strg+C), Motoren stromlos")
            code = 130
        return code

    def _apply_config(self):
        """Tempo und Aufnahmemodus nur im Prozess setzen (Werte aus config.py kommen am Ende zurück)."""
        self._saved_config = {"DRIVE_SPEED_DPS": config.DRIVE_SPEED_DPS}
        if self.cam_normal:
            self._saved_config.update({k: getattr(config, k) for k in CAM_NORMAL})
            for key, value in CAM_NORMAL.items():
                setattr(config, key, value)

    def _start_recording(self, name: str, steps):
        head = {"experiment": name, "tag": self.tag, "speed": self.speed, "power": self.power,
                "steps": len(steps) if steps is not None else 0}
        path = self.log_dir / self._file_name() if self.log_dir else None
        robot = self.robot
        color = robot.color
        self.rec.start(path, red_mode=config.RED_MODE, corridor_cm=robot.corridor_cm,
                       color_calibration=getattr(color, "calibration", None), color_integration_s=getattr(color, "integration_s", None),
                       color_warning=getattr(color, "warning", None), us_calibration=getattr(robot.us, "calibration", None),
                       us_warning=getattr(robot.us, "warning", None), gyro=robot.gyro is not None, **head)
        self.path = self.rec.log.path if self.rec.log is not None else None
        if self.path is None:
            raise RuntimeError(self.rec.fault or "Aufzeichnung nicht möglich")

    @staticmethod
    def _file_name() -> str:
        from datetime import datetime
        from hardware.run_log import SUFFIX
        return f"{datetime.now():%Y-%m-%d_%H-%M-%S}{SUFFIX}"

    def _on_change(self):
        """Anzeigezustand ins Log (gedrosselt), damit tools/cam_review die Aktionen kennt."""
        robot = self.robot
        if robot is None or self.rec.log is None:
            return
        now = time.monotonic()
        state = (now, robot.action)
        if robot.action == self._last_state[1] and now - self._last_state[0] < 0.25:
            return
        self._last_state = state
        self.rec.state({"type": "robot", "action": robot.action, "detail": robot.detail, "motion": robot.motion})

    def _finish(self, buttons, stopped: bool, code: int):
        """Immer: Motoren stromlos, Kamera und Aufzeichnung beenden, Hardware schließen, Einstellungen zurück."""
        hw = self.hw
        steps = [("Motoren stromlos", lambda: hw.motors.float()),
                 ("Taster", lambda: buttons.close() if buttons else None),
                 ("Kamera", lambda: hw.camera.stop_recording() if hw.camera is not None else None),
                 ("Aufzeichnung", lambda: self.rec.stop(experiment_stopped=stopped, error=code == 1)),
                 ("Leistungsgrenze", lambda: hw.motors.set_power_limit(0) if hasattr(hw.motors, "set_power_limit") else None)]
        for what, fn in steps:
            try:
                fn()
            except Exception as exc:
                self.out(f"Beim Beenden ({what}): {type(exc).__name__}: {exc}")
        for part in reversed(hw.closers):
            try:
                part.close()
            except Exception as exc:
                self.out(f"Beim Schließen von {type(part).__name__}: {type(exc).__name__}: {exc}")
        try:
            hw.motors.float()           # zuletzt noch einmal (Schließen der Teile darf nichts mehr bewegen)
        except Exception:
            pass
        for key, value in self._saved_config.items():
            setattr(config, key, value)
        if self.path is not None:
            self.out(f"Aufzeichnung: {self.path}")

    # --- Schritte ---

    def _label(self, n: int, text: str, step: dict | None):
        self.rec.calc("label", n=n, text=text, step=step)
        self.robot.set_action(f"Versuch: {text}")
        self.out(f"[{n}] {text}")

    def _do_steps(self, steps: list[dict]):
        for n, step in enumerate(steps, 1):
            if self.stop.is_set():
                raise RunStopped
            text = step.get("label") or describe(step)
            self._label(n, text, step)
            self._run_step(step)
        self._label(len(steps) + 1, "ende", None)

    def _run_step(self, step: dict):
        robot = self.robot
        do = step["do"]
        speed = step.get("speed", self.speed)
        self._step_id += 1
        cancel = self._arm(step.get("max_s"), self._step_id)
        try:
            if not self.stop.is_set():
                robot.clear_interrupt()
            if do == "wait":
                robot.wait(step["s"])
            elif do in ("forward", "backward"):
                self._drive(step, speed)
            elif do == "turn":
                self._turn(step)
            elif do == "raw":
                self._raw(step)
            elif do == "prompt":
                self._prompt(step)
            elif do == "hand":
                self._hand(step)
        except LackOfProgress:              # max_s abgelaufen (interrupt("timeout")): der Schritt endet stromlos, weiter mit dem nächsten
            self.rec.calc("label", n=None, text="max_s erreicht, Schritt abgebrochen", step=None)
            self.out("    max_s erreicht, Schritt abgebrochen")
        finally:
            cancel()
            self._step_id += 1
            robot.motors.float()
            if not self.stop.is_set():
                robot.clear_interrupt()
            robot.speed_factor = 1.0
            config.DRIVE_SPEED_DPS = self._saved_config["DRIVE_SPEED_DPS"]

    def _arm(self, max_s, step_id: int):
        """Nach max_s Sekunden die laufende Aktion abbrechen (robot.interrupt('timeout') -> LackOfProgress in _check)."""
        if max_s is None:
            return lambda: None

        def fire():
            if step_id == self._step_id and not self.stop.is_set() and self.robot is not None:
                self.robot.interrupt("timeout")
        if hasattr(self.hw.clock, "at"):            # SimClock der Tests
            self.hw.clock.at(max_s, fire)
            return lambda: None
        timer = threading.Timer(max_s, fire)
        timer.daemon = True
        timer.start()
        return timer.cancel

    def _drive(self, step: dict, speed: float):
        robot = self.robot
        forward = step["do"] == "forward"
        if step.get("tile"):
            robot.speed_factor = speed          # forward() rechnet DRIVE_SPEED_DPS * speed_factor
            if forward:
                robot.forward(set())            # kein Bodentyp wird gemieden
            else:
                robot.backward()
        else:
            config.DRIVE_SPEED_DPS = self._saved_config["DRIVE_SPEED_DPS"] * speed
            robot.drive_cm(step["cm"] if forward else -step["cm"])

    def _sync_gyro(self):
        """Winkel des Gyros aktuell holen (robot.yaw), bevor gedreht wird; sonst kennt _rotate ihn nicht."""
        self.robot.motors.float()
        self.robot.poll_sensors()

    def _turn(self, step: dict):
        robot = self.robot
        deg = step["deg"]
        self._sync_gyro()
        if step.get("center"):
            if deg > 0:
                robot.turn_right()
            else:
                robot.turn_left()
        elif step.get("encoder"):
            robot._rotate_encoder(deg)          # nichtöffentlich: Drehen nur nach Encoder (ohne Gyro-Winkel)
        else:
            robot._rotate(deg, snap=False)      # nichtöffentlich: beliebiger Winkel (turn_left/right drehen nur ±90)

    def _idle(self, seconds: float | None, until_press: bool = False, paused: bool = False, text: str = ""):
        """Stromlos stehen, Sensoren lesen (damit Gyro-FIFO und Aufzeichnung weiterlaufen), bis die Zeit um ist, K1 (until_press) oder K2."""
        robot, clock = self.robot, self.hw.clock
        while not self.presses.empty():
            self.presses.get_nowait()
        end = None if seconds is None else clock.monotonic() + seconds
        while end is None or clock.monotonic() < end:
            if self.stop.is_set():
                raise RunStopped
            if until_press and not self.presses.empty():
                return
            if paused:
                with self.rec.paused():
                    robot.poll_sensors()
            else:
                robot.poll_sensors()
            robot.detail = text
            self._on_change()
            clock.sleep(POLL_S)

    def _prompt(self, step: dict):
        text = step.get("text", "")
        self.out(f"    {text}  -> K1 drücken (K2 = Abbruch)")
        self.robot.motors.float()
        self._idle(None, until_press=True, paused=True, text=text)

    def _hand(self, step: dict):
        text = step.get("text", "")
        self.out(f"    {text}  ({step['s']:g} s, Motoren stromlos)")
        self.robot.motors.float()
        self._idle(step["s"], text=text)

    def _raw(self, step: dict):
        robot, clock = self.robot, self.hw.clock
        left, right = step["dps"]
        end = clock.monotonic() + step["s"]
        robot.motors.set_dps(left, right)
        while clock.monotonic() < end:
            if self.stop.is_set():
                raise RunStopped
            reason = robot._read_interrupt()            # nichtöffentlich: Unterbrechung lesen (max_s und K2)
            if reason:
                robot.motors.float()
                raise RunStopped if reason == "stop" else LackOfProgress
            robot.motors.positions()                    # Encoder mitschreiben
            if robot.gyro is not None:
                robot.gyro.poll(True)                   # FIFO leeren (Gyro läuft sonst voll)
            clock.sleep(POLL_S)
        robot.motors.float()
        robot.poll_sensors()

    def _record_only(self, seconds: float):
        self.out(f"Aufzeichnung läuft {seconds:g} s, Motoren stromlos (K2 oder Strg+C = Ende)")
        self._label(1, f"record {seconds:g} s", None)
        try:
            self._idle(seconds)
        except RunStopped:
            self.out("Aufzeichnung vorzeitig beendet (K2)")
        self._label(2, "ende", None)


# --- Aufruf ------------------------------------------------------------------------

def parse(argv: list[str] | None = None) -> argparse.Namespace:
    ap = argparse.ArgumentParser(prog="python3 -m tools.cam_experiment",
                                 description="Kamera-Versuch: Szenario abfahren und aufzeichnen (Anleitung 05, 5.3).")
    ap.add_argument("scenario", nargs="?", help="Name aus tools/cam_scenarios/, Pfad einer .json-Datei oder 'record'")
    ap.add_argument("--speed", type=float, default=DEFAULT_SPEED, help=f"Tempofaktor (Standard {DEFAULT_SPEED}, höchstens {MAX_SPEED})")
    ap.add_argument("--tag", default="", help="Text, der in den Kopf der Aufzeichnung kommt")
    ap.add_argument("--power", type=int, default=DEFAULT_POWER, help=f"Motorleistung in %% (Standard {DEFAULT_POWER})")
    ap.add_argument("--s", type=float, default=60.0, help="record: Dauer in Sekunden (Standard 60)")
    ap.add_argument("--cam-normal", action="store_true",
                    help="Aufnahmemodus für Bewegung nur für diesen Lauf (normal, 15 Bilder/s, Qualität 90), config.py bleibt unverändert")
    ap.add_argument("--list", action="store_true", help="Szenarien auflisten")
    return ap.parse_args(argv)


def main(argv: list[str] | None = None, hardware_factory=default_hardware, log_dir: Path | None = None, out=print) -> int:
    args = parse(argv)
    if args.list:
        for name in list_scenarios():
            out(f"{name}: {load_scenario(name)['description']}")
        return 0
    if not args.scenario:
        out("Szenario fehlt (Name, Datei oder 'record'; --list zeigt die mitgelieferten)")
        return 2
    if not 0.05 <= args.speed <= MAX_SPEED:
        out(f"--speed muss zwischen 0.05 und {MAX_SPEED} liegen")
        return 2
    if not 1 <= args.power <= 100:
        out("--power muss zwischen 1 und 100 liegen")
        return 2
    if args.scenario == "record":
        if not 0 < args.s <= 3600:
            out("--s muss zwischen 0 und 3600 liegen")
            return 2
        steps, name = None, "record"
    else:
        try:
            scenario = load_scenario(args.scenario)
        except ValueError as exc:
            out(f"Szenario fehlerhaft: {exc}")
            return 2
        steps, name = scenario["steps"], scenario["name"]
        out(f"Szenario {name}: {len(steps)} Schritte, Tempo {args.speed:g}, Leistung {args.power} %")
    try:
        hw = hardware_factory()
    except Exception as exc:
        out(f"Hardware nicht bereit: {type(exc).__name__}: {exc} (läuft robocup-robot noch? sudo systemctl stop robocup-robot)")
        return 1
    exp = Experiment(hw, args.speed, args.tag, args.power, log_dir, out, args.cam_normal)
    try:
        return exp.run(steps, name, args.s)
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    sys.exit(main())
