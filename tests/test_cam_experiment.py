"""Tests für tools/cam_experiment.py (Läufer für Kamera-Versuche) mit nachgebauter Hardware aus tests/fakes.py: das Szenario wird
abgearbeitet, die Label-Einträge stehen im Lauf-Log, K2 bricht ab, die Motoren sind am Ende und bei Fehlern stromlos."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import config
from hardware.robot import RealRobot
from hardware.run_log import read_run
from tests.fakes import Body, FakeColor, FakeGyro, FakeMotors, FakeUltrasonic
from tools import cam_experiment as ce


class Color(FakeColor):
    """FakeColor mit dem, was Aufzeichnung und Anzeige zusätzlich lesen."""
    calibration = None
    warning = None
    last_raw = None
    last_color = None

    def read_raw(self):
        return (10, 20, 30, 60)


class Ultrasonic(FakeUltrasonic):
    calibration = None
    warning = None


class Motors(FakeMotors):
    def __init__(self, body):
        super().__init__(body)
        self.floats = 0
        self.limits = []

    def float(self):
        self.floats += 1
        self.set_dps(0, 0)

    def set_power_limit(self, percent):
        self.limits.append(percent)


class Camera:
    def __init__(self, ready=True):
        self.ready = ready
        self.events = []

    def wait_ready(self, timeout):
        return self.ready

    def start_recording(self, rec):
        self.events.append("start_recording")

    def stop_recording(self):
        self.events.append("stop_recording")

    def close(self):
        self.events.append("close")


class Buttons:
    def __init__(self, on_press):
        self.on_press = on_press
        self.closed = False
        Buttons.last = self

    def close(self):
        self.closed = True


class Rig:
    """Ein Versuchsaufbau mit Nachbauten; `run` ruft main() wie die Kommandozeile."""

    def __init__(self, gyro=True, camera=True):
        self.body = Body(wall_cm=None)
        self.motors = Motors(self.body)
        self.camera = Camera() if camera else None
        self.gyro = FakeGyro(self.motors) if gyro else None
        self.made = 0
        self.dir = tempfile.TemporaryDirectory()
        self.lines: list[str] = []

    def hardware(self):
        self.made += 1
        return ce.Hardware(self.motors, Ultrasonic(self.body), Color(self.body), self.gyro, self.camera, self.body.clock, Buttons)

    def run(self, *argv) -> int:
        return ce.main(list(argv), self.hardware, Path(self.dir.name), self.lines.append)

    def log(self) -> list[dict]:
        files = list(Path(self.dir.name).glob("*.jsonl.gz"))
        assert len(files) == 1, files
        records, complete = read_run(files[0])
        assert complete
        return records

    def labels(self) -> list[str]:
        return [r["text"] for r in self.log() if r["k"] == "calc" and r["what"] == "label"]

    def press(self, dt: float, function: str):
        self.body.clock.at(dt, lambda: Buttons.last.on_press(function))


def scenario(tmp: Path, steps: list, name: str = "t") -> str:
    path = tmp / f"{name}.json"
    path.write_text(json.dumps({"name": name, "steps": steps}))
    return str(path)


class ExperimentTest(unittest.TestCase):
    def setUp(self):
        self.rig = Rig()
        self.tmp = Path(self.rig.dir.name)
        self.drive_speed = config.DRIVE_SPEED_DPS

    def tearDown(self):
        self.assertEqual(config.DRIVE_SPEED_DPS, self.drive_speed)      # Einstellung zurückgesetzt
        self.rig.dir.cleanup()

    def test_scenario_runs_with_labels(self):
        rig = self.rig
        steps = [{"do": "wait", "s": 1}, {"do": "forward", "cm": 10}, {"do": "backward", "cm": 10, "label": "zurück"},
                 {"do": "turn", "deg": 90}, {"do": "raw", "dps": [60, 60], "s": 0.5}, {"do": "hand", "s": 0.5, "text": "umsetzen"},
                 {"do": "prompt", "text": "bereit?"}]
        rig.press(15, "start")
        code = rig.run(scenario(self.tmp, steps), "--tag", "probe")
        self.assertEqual(code, 0, rig.lines)
        labels = rig.labels()
        self.assertEqual(labels, ["wait 1 s", "forward 10 cm", "zurück", "turn 90 Grad", "raw 60/60 dps 0.5 s", "hand 0.5 s",
                                  "prompt", "ende"])
        records = rig.log()
        self.assertEqual(records[0]["tag"], "probe")
        self.assertEqual(records[0]["experiment"], "t")
        numbers = [r["n"] for r in records if r["k"] == "calc" and r["what"] == "label"]
        self.assertEqual(numbers, list(range(1, 9)))
        self.assertTrue(any(r["k"] == "io" and r["src"] == "motors.set_dps" for r in records))
        self.assertTrue(rig.lines[-1].startswith("Aufzeichnung: "))
        self.assertEqual(rig.motors.dps, [0, 0])
        self.assertTrue(rig.motors.floats >= 1)
        self.assertEqual(rig.camera.events, ["start_recording", "stop_recording"])
        self.assertEqual(rig.motors.limits, [ce.DEFAULT_POWER, 0])
        self.assertTrue(Buttons.last.closed)

    def test_drive_moves_and_speed_applies(self):
        rig = self.rig
        seen = []
        real = RealRobot.drive_cm

        def drive(robot, cm):
            seen.append(config.DRIVE_SPEED_DPS)
            real(robot, cm)
        with mock.patch.object(RealRobot, "drive_cm", drive):
            code = rig.run(scenario(self.tmp, [{"do": "forward", "cm": 20}, {"do": "forward", "cm": 5, "speed": 1.0}]), "--speed", "0.4")
        self.assertEqual(code, 0)
        self.assertAlmostEqual(seen[0], self.drive_speed * 0.4)
        self.assertAlmostEqual(seen[1], self.drive_speed * 1.0)
        self.assertGreater(rig.body.x, 20)

    def test_turn_uses_gyro(self):
        rig = self.rig
        self.assertEqual(rig.run(scenario(self.tmp, [{"do": "turn", "deg": 90}, {"do": "turn", "deg": -90}])), 0, rig.lines)
        self.assertGreater(len(rig.gyro.polls), 2)
        self.assertLess(abs(rig.gyro.angle), 10)         # wieder in der Ausgangsrichtung

    def test_abort_with_k2(self):
        rig = self.rig
        rig.press(2, "stop")
        code = rig.run(scenario(self.tmp, [{"do": "wait", "s": 100}, {"do": "forward", "cm": 50}]))
        self.assertEqual(code, 130)
        self.assertEqual(rig.labels(), ["wait 100 s"])    # der zweite Schritt begann nicht
        self.assertLess(rig.body.clock.t - 1000.0, 10)
        self.assertEqual(rig.motors.dps, [0, 0])
        self.assertEqual(rig.camera.events[-1], "stop_recording")
        self.assertTrue(any(r["k"] == "end" for r in rig.log()))

    def test_abort_with_k2_while_driving(self):
        rig = self.rig
        rig.press(1, "stop")
        code = rig.run(scenario(self.tmp, [{"do": "forward", "cm": 200}]))
        self.assertEqual(code, 130)
        self.assertLess(rig.body.x, 100)
        self.assertEqual(rig.motors.dps, [0, 0])

    def test_max_s_ends_only_this_step(self):
        rig = self.rig
        code = rig.run(scenario(self.tmp, [{"do": "forward", "cm": 250, "max_s": 1}, {"do": "wait", "s": 1}]))
        self.assertEqual(code, 0, rig.lines)
        self.assertLess(rig.body.x, 100)
        self.assertEqual(rig.labels()[-2:], ["wait 1 s", "ende"])
        self.assertTrue(any("max_s" in line for line in rig.lines))

    def test_error_leaves_motors_off(self):
        rig = self.rig
        with mock.patch.object(RealRobot, "drive_cm", side_effect=RuntimeError("kaputt")):
            code = rig.run(scenario(self.tmp, [{"do": "forward", "cm": 20}]))
        self.assertEqual(code, 1)
        self.assertTrue(any("kaputt" in line for line in rig.lines))
        self.assertEqual(rig.motors.dps, [0, 0])
        self.assertTrue(rig.motors.floats >= 1)
        self.assertTrue(any(r["k"] == "end" for r in rig.log()))

    def test_record_mode(self):
        rig = self.rig
        code = rig.run("record", "--s", "3")
        self.assertEqual(code, 0, rig.lines)
        self.assertEqual(rig.labels(), ["record 3 s", "ende"])
        self.assertEqual([c for c in rig.motors.dps], [0, 0])
        self.assertFalse(any(r["k"] == "io" and r["src"] == "motors.set_dps" and r["a"] != [0, 0]
                             for r in rig.log()))     # kein Motorbefehl außer Stromlos
        self.assertTrue(rig.body.clock.t - 1000.0 >= 3)

    def test_record_without_gyro_and_camera(self):
        rig = Rig(gyro=False, camera=False)
        self.assertEqual(rig.run("record", "--s", "1"), 0, rig.lines)
        rig.dir.cleanup()

    def test_cam_normal_sets_and_restores(self):
        rig = self.rig
        seen = {}
        original = (config.CAM_RECORD_MODE, config.CAM_REC_FPS, config.CAM_REC_QUALITY)
        rig.camera.start_recording = lambda rec: seen.update(mode=config.CAM_RECORD_MODE, fps=config.CAM_REC_FPS)
        self.assertEqual(rig.run("record", "--s", "1", "--cam-normal"), 0)
        self.assertEqual(seen, {"mode": "normal", "fps": 15.0})
        self.assertEqual((config.CAM_RECORD_MODE, config.CAM_REC_FPS, config.CAM_REC_QUALITY), original)

    def test_hardware_failure_reported(self):
        def broken():
            raise OSError("kein SPI")
        lines = []
        self.assertEqual(ce.main(["probe"], broken, Path(self.tmp), lines.append), 1)
        self.assertTrue(any("kein SPI" in line for line in lines))


class ScenarioTest(unittest.TestCase):
    def test_bundled_scenarios_are_valid(self):
        names = ce.list_scenarios()
        for needed in ("e5_fahrt_050", "e5_fahrt_100", "e5_drehung_90", "e5_drehung_180", "e5_drehung_360",
                       "e7a_festfahren_wand", "e9_drehen_nahe_wand"):
            self.assertIn(needed, names)
        for name in names:
            steps = ce.load_scenario(name)["steps"]
            self.assertTrue(steps, name)
            for step in steps:
                self.assertIn(step["do"], ce.DOS)
        for name in ("e7a_festfahren_wand", "e9_drehen_nahe_wand"):      # Provokation: nie länger als 3 s ungeregelt
            for step in ce.load_scenario(name)["steps"]:
                if step["do"] == "raw":
                    self.assertLessEqual(step["s"], 3)
                if step["do"] == "turn":
                    self.assertLessEqual(step.get("max_s", 99), 10)

    def test_repeat_is_expanded(self):
        steps = ce.flatten([{"do": "repeat", "times": 3, "steps": [{"do": "wait", "s": 1}, {"do": "turn", "deg": 90}]}])
        self.assertEqual([s["do"] for s in steps], ["wait", "turn"] * 3)

    def test_invalid_steps_are_refused_before_touching_hardware(self):
        bad = [[{"do": "fly"}], [{"do": "forward"}], [{"do": "forward", "cm": -3}], [{"do": "turn", "deg": 0}],
               [{"do": "turn", "deg": 45, "center": True}], [{"do": "raw", "dps": [1000, 0], "s": 1}],
               [{"do": "raw", "dps": [10], "s": 1}], [{"do": "wait", "s": "x"}], [{"do": "wait", "s": 1, "speed": 9}],
               [{"do": "repeat", "times": 0, "steps": []}], []]
        with tempfile.TemporaryDirectory() as tmp:
            for steps in bad:
                rig = Rig()
                lines = []
                code = ce.main([scenario(Path(tmp), steps)], rig.hardware, Path(tmp), lines.append)
                self.assertEqual(code, 2, steps)
                self.assertEqual(rig.made, 0, steps)
                rig.dir.cleanup()

    def test_unknown_scenario_and_arguments(self):
        lines = []
        factory = mock.Mock()
        self.assertEqual(ce.main(["gibtsnicht"], factory, None, lines.append), 2)
        self.assertEqual(ce.main([], factory, None, lines.append), 2)
        self.assertEqual(ce.main(["probe", "--speed", "3"], factory, None, lines.append), 2)
        self.assertEqual(ce.main(["probe", "--power", "0"], factory, None, lines.append), 2)
        self.assertEqual(ce.main(["record", "--s", "0"], factory, None, lines.append), 2)
        factory.assert_not_called()

    def test_list(self):
        lines = []
        self.assertEqual(ce.main(["--list"], mock.Mock(), None, lines.append), 0)
        self.assertTrue(any(line.startswith("probe:") for line in lines))


if __name__ == "__main__":
    unittest.main()
