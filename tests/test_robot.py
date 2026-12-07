"""Tests für RealRobot (hardware/robot.py): vorwärts, Taster, Einstellungen, blinde Sensoren, Kettenfaktor; mit nachgebauter
Hardware aus tests/fakes.py (nichts bewegt sich). Lenkung: test_steering.py, Zentrieren: test_centering.py, Motoren/Kalibrierung: test_hardware.py.

Der nachgebaute Roboter fährt auf einer Geraden: x = Weg der Robotermitte in cm ab der Mitte
der Startkachel. Die Zeit läuft im Nachbau SPEEDUP-mal so schnell, damit die Tests kurz bleiben.
"""
import json
import math
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

import config
from hardware.color_sensor import classify
from hardware.drive_math import EchoWatch
from hardware.robot import (HeadingEstimate, LackOfProgress, RunStopped, arrival_fix, arrival_target,
                            stop_distance, stop_median)
from navigation.maze_map import TileType
from navigation.robot_interface import MoveStatus
from tools.test_motors import angle_from_offset, new_trim
from tests.fakes import (SPEEDUP, TILE, FACE, Body, FakeMotors, FakeUltrasonic, FakeColor, make_robot, BlindUltrasonic,
                         robot_for)


class SensorsBlindTest(unittest.TestCase):
    def make(self, ultrasonic=BlindUltrasonic):
        body = Body(wall_cm=None)
        return robot_for(FakeMotors(body), ultrasonic(body), FakeColor(body))

    def test_waits_after_repeated_blind_measurements_until_echo(self):
        """Seit 2026-12-02: kein Abbruch des Laufs mehr, er steht und misst neu, bis ein Sensor wieder antwortet."""
        robot = self.make()
        robot.start_clock()
        robot.read_walls()                  # einmal ganz ohne Echo: noch kein Warten, aber Warnung
        self.assertTrue(robot.us_blind())
        seen = []
        robot.trace = lambda what, **v: seen.append(what)
        calls = {"n": 0}
        blind_measure = robot.us.measure

        def measure(side):                  # nach ein paar Versuchen kommt wieder ein Echo
            calls["n"] += 1
            if calls["n"] > 9:
                robot.us.last[side] = 12.0
                return 12.0
            return blind_measure(side)

        robot.us.measure = measure
        walls = robot.read_walls()
        self.assertIn("ultraschall_blind", seen)
        self.assertIn("ultraschall_zurück", seen)
        self.assertEqual(robot.blind_streak, 0)
        self.assertTrue(all(walls.values()))

    def test_blind_wait_ends_with_buttons(self):
        robot = self.make()
        robot.start_clock()
        robot.read_walls()
        robot.clock.at(0.3, lambda: robot.interrupt("stop"))
        with self.assertRaises(RunStopped):
            robot.read_walls()

    def test_one_sensor_with_echo_is_fine(self):
        robot = self.make(FakeUltrasonic)   # Seiten messen, vorne ohne Wand
        robot.start_clock()
        for _ in range(5):
            robot.read_walls()
        self.assertEqual(robot.blind_streak, 0)
        self.assertFalse(robot.us_blind())

    def test_streak_resets_with_echo(self):
        robot = self.make()
        robot.start_clock()
        robot.read_walls()
        robot.us = FakeUltrasonic(Body(wall_cm=None))
        robot.read_walls()
        robot.us = BlindUltrasonic(Body(wall_cm=None))
        robot.read_walls()                  # wieder nur 1 in Folge
        self.assertEqual(robot.blind_streak, 1)

    def test_warning_when_idle(self):
        robot = self.make()
        robot.poll_sensors()                # im Stand (Lauf nicht gestartet)
        self.assertTrue(robot.us_blind())

    def test_clock_with_and_without_calibration_time(self):
        robot = self.make(FakeUltrasonic)
        robot.start_clock()
        self.assertAlmostEqual(robot.time(), config.CALIBRATION_TIME_S, delta=0.5)
        robot.start_clock(0.0)
        self.assertAlmostEqual(robot.time(), 0.0, delta=0.5)

    def test_double_press_detection(self):
        import queue
        import threading
        import main
        program = main.RobotProgram.__new__(main.RobotProgram)
        program.presses = queue.Queue()
        with mock.patch.object(config, "START_DOUBLE_S", 0.3):
            self.assertFalse(program.double_press())                 # einmal K1: nichts kommt nach
            threading.Timer(0.1, program.presses.put, ["start"]).start()
            self.assertTrue(program.double_press())                  # zweites K1 schnell danach
            threading.Timer(0.1, program.presses.put, ["stop"]).start()
            self.assertFalse(program.double_press())                 # anderer Taster zählt nicht

    def test_competition_waits_instead_of_stopping(self):
        """Seit 2026-12-02 beendet „alle Sensoren blind“ den Lauf nicht mehr: er steht und wartet (hier bis zum Zeitende)."""
        from main import competition
        from navigation.explorer import Explorer
        robot = self.make()
        explorer = Explorer(robot)
        with mock.patch.object(config, "TIME_LIMIT_S", config.CALIBRATION_TIME_S + 1.0):
            self.assertFalse(competition(robot, explorer, lambda: "stop"))
        self.assertEqual(explorer.mode, "Zeit abgelaufen")
        self.assertEqual(robot.action, "Ultraschall ausgefallen")


class EchoWatchTest(unittest.TestCase):
    """Einzelner Ultraschallsensor ausgefallen: lange kein Echo (EchoWatch) -> seine Seite ist unbekannt (None), nicht „offen“."""

    def silent(self, watch, side="left", n=config.US_SILENT_MIN, moves=config.US_SILENT_MOVES, turns=config.US_SILENT_TURNS):
        for _ in range(moves):
            watch.moved()
        for _ in range(turns):
            watch.turned()
        return [watch.sample(side, None) for _ in range(n)]

    def test_failed_only_after_enough_silence_in_all_three_counts(self):
        for kwargs in ({"n": config.US_SILENT_MIN - 1}, {"moves": config.US_SILENT_MOVES - 1}, {"turns": config.US_SILENT_TURNS - 1}):
            with self.subTest(**kwargs):
                watch = EchoWatch()
                self.silent(watch, **kwargs)
                self.assertFalse(watch.failed["left"])
        watch = EchoWatch()
        results = self.silent(watch)
        self.assertTrue(watch.failed["left"])
        self.assertEqual(results.count("aus"), 1)               # nur einmal gemeldet
        self.assertEqual(results[-1], "aus")
        self.assertFalse(watch.failed["right"])                 # die anderen Sensoren bleiben unberührt

    def test_echo_resets_silence(self):
        watch = EchoWatch()
        self.silent(watch, n=config.US_SILENT_MIN - 1)
        watch.sample("left", 12.0)                              # ein Echo: Zählung beginnt neu
        self.silent(watch, n=config.US_SILENT_MIN - 1, moves=0, turns=0)
        self.assertFalse(watch.failed["left"])

    def test_comes_back_after_two_matching_echoes_not_after_one_spike(self):
        watch = EchoWatch()
        self.silent(watch)
        self.assertIsNone(watch.sample("left", 4.0))            # Störimpuls: noch nicht wieder da
        self.assertIsNone(watch.sample("left", None))
        self.assertTrue(watch.failed["left"])
        self.assertIsNone(watch.sample("left", 20.0))
        self.assertEqual(watch.sample("left", 21.5), "zurück")  # zwei passende Echos hintereinander
        self.assertFalse(watch.failed["left"])

    def test_two_echoes_far_apart_do_not_count(self):
        watch = EchoWatch()
        self.silent(watch)
        watch.sample("left", 4.0)
        self.assertIsNone(watch.sample("left", 4.0 + config.US_BACK_TOL_CM + 1))
        self.assertTrue(watch.failed["left"])

    def test_reset(self):
        watch = EchoWatch()
        self.silent(watch)
        watch.reset()
        self.assertFalse(any(watch.failed.values()))
        self.assertEqual(watch.info("left"), {"ohne_echo": 0, "fahrten": 0, "drehungen": 0})


class DeadSensorRobotTest(unittest.TestCase):
    """RealRobot mit einem Sensor ohne Echo (nachgebaut): read_walls meldet seine Seite als unbekannt, Warnung, Trace."""

    def make(self, dead="left"):
        body = Body(wall_cm=None)
        us = FakeUltrasonic(body)
        measure = us.measure
        us.measure = lambda side: (setattr(us, "last", {**us.last, side: None}) or None) if side == dead else measure(side)
        robot = robot_for(FakeMotors(body), us, FakeColor(body))
        seen = []
        robot.trace = lambda what, **v: seen.append((what, v))
        robot.start_clock()
        return robot, seen

    def age(self, robot):
        """Fahrten und Drehungen melden, wie sie der Fahrcode zählt."""
        for _ in range(config.US_SILENT_MOVES):
            robot.echo_watch.moved()
        for _ in range(config.US_SILENT_TURNS):
            robot.echo_watch.turned()

    def test_dead_sensor_side_is_unknown_not_open(self):
        robot, seen = self.make("left")
        walls = robot.read_walls()
        self.assertIs(walls["left"], False)                     # anfangs: kein Echo = offen (noch kein Verdacht)
        self.assertIsNone(robot.us_warning())
        self.age(robot)
        for _ in range(config.US_SILENT_MIN):
            walls = robot.read_walls()
        self.assertIsNone(walls["left"])                        # ausgefallen: unbekannt
        self.assertIs(walls["right"], True)                     # die anderen Seiten messen normal
        self.assertIn("us_ausfall", [w for w, _ in seen])
        self.assertIn("links", robot.us_warning())

    def test_poll_sensors_do_not_count(self):
        """Messungen im Stand (Anzeige) sind nicht aufgezeichnet und zählen nicht für den EchoWatch."""
        robot, _ = self.make("left")
        self.age(robot)
        for _ in range(10):
            robot.poll_sensors()
        self.assertFalse(robot.echo_watch.failed["left"])

    def test_sensor_back_resets_warning(self):
        robot, seen = self.make("left")
        self.age(robot)
        for _ in range(config.US_SILENT_MIN):
            robot.read_walls()
        self.assertIsNotNone(robot.us_warning())
        robot.us.measure = FakeUltrasonic(Body(wall_cm=None)).measure
        robot._watch_echoes()
        robot.read_walls()
        robot.read_walls()
        self.assertFalse(robot.echo_watch.failed["left"])      # (vorne ohne Wand im Nachbau: darüber sagt der Test nichts)
        self.assertNotIn("links", robot.us_warning() or "")
        self.assertIn("us_zurück", [w for w, _ in seen])

    def test_new_run_forgets_failure(self):
        robot, _ = self.make("left")
        self.age(robot)
        for _ in range(config.US_SILENT_MIN):
            robot.read_walls()
        self.assertTrue(robot.echo_watch.failed["left"])
        robot.start_clock()
        self.assertFalse(robot.echo_watch.failed["left"])

    def test_forward_and_turns_are_counted(self):
        robot, _ = self.make("left")
        robot.forward({TileType.BLACK})
        robot.turn_right()
        self.assertEqual(robot.echo_watch.info("left")["drehungen"], 1)
        self.assertGreaterEqual(robot.echo_watch.info("left")["fahrten"], 1)


class HardwareWaitTest(unittest.TestCase):
    """Antwortet der BrickPi3 nicht (Motors liefert None), wartet der Fahrcode an Ort und Stelle und fährt danach weiter (seit 2026-12-02,
    vorher brach eine Ausnahme den Lauf ab)."""

    def test_forward_waits_while_brickpi_does_not_answer(self):
        body = Body(wall_cm=None)
        motors = FakeMotors(body)
        real = motors.positions
        calls = {"n": 0}
        gone = int(config.STALL_S / config.HARDWARE_WAIT_S) + 3      # länger weg als der Stillstandswächter erlaubt

        def positions():
            calls["n"] += 1
            return None if 15 <= calls["n"] < 15 + gone else real()

        motors.positions = positions
        robot = robot_for(motors, FakeUltrasonic(body), FakeColor(body))
        seen = []
        robot.trace = lambda what, **v: seen.append(what)
        result = robot.forward(set())
        self.assertIs(result.status, MoveStatus.OK)                 # die Wartezeit zählt nicht als Stillstand (kein „blockiert“)
        self.assertEqual((seen.count("motoren_weg"), seen.count("motoren_zurück")), (1, 1))
        self.assertAlmostEqual(body.x, TILE, delta=3.0)
        self.assertGreaterEqual(robot._held_s, config.STALL_S)

    def test_wait_ends_with_buttons(self):
        body = Body(wall_cm=None)
        motors = FakeMotors(body)
        motors.positions = lambda: None
        robot = robot_for(motors, FakeUltrasonic(body), FakeColor(body))
        robot.clock.at(0.3, lambda: robot.interrupt("stop"))
        with self.assertRaises(RunStopped):
            robot.forward(set())


def main_module():
    import main
    return main


class ProgramTest(unittest.TestCase):
    """main.RobotProgram ohne Hardware: Warten auf Taster, Anzeige-Zustand (nichts läuft im Hintergrund)."""

    def make(self):
        import asyncio
        import main
        loop = asyncio.new_event_loop()
        self.addCleanup(loop.close)
        program = main.RobotProgram(loop)
        body = Body(wall_cm=None)
        program.robot = robot_for(FakeMotors(body), FakeUltrasonic(body), FakeColor(body))
        program.robot.motors.battery = lambda: 11.5
        program.robot.motors.power = lambda: (0, 0)
        program.robot.us.warning = program.robot.color.warning = None
        return program

    def test_sensor_error_while_waiting_does_not_kill_the_thread(self):
        import threading
        program = self.make()
        calls = []

        def poll():
            calls.append(1)
            if len(calls) == 1:
                raise OSError("I2C weg")
        program.robot.poll_sensors = poll
        with mock.patch.object(config, "IDLE_SENSOR_S", 0.05):
            threading.Timer(0.3, program.presses.put, ["start"]).start()
            self.assertEqual(program.wait_for("start"), "start")
        self.assertGreater(len(calls), 1)                       # nach dem Fehler weiter gelesen
        self.assertIsNone(program.error)                        # und der Fehler ist wieder weg

    def test_state_has_warnings_for_failed_and_ignored_ultrasonic(self):
        from navigation.explorer import Explorer
        program = self.make()
        robot = program.robot
        robot.read_walls()                  # Seiten haben ein Echo: nicht „alle blind“
        robot.echo_watch.failed["left"] = True
        program.explorer = Explorer(robot)
        program.explorer.ignored.add("front")
        warnings = program.state_msg()["warnings"]
        self.assertTrue(any("Ultraschall links" in w and "ausgefallen" in w for w in warnings), warnings)
        self.assertTrue(any("Ultraschall vorne" in w and "widerspricht der Karte" in w for w in warnings), warnings)
        robot.echo_watch.failed["left"] = False
        program.explorer.ignored.clear()
        self.assertFalse(any("Ultraschall" in w for w in program.state_msg()["warnings"]))

    def test_closing_ends_the_lack_of_progress_wait_like_k2(self):
        program = self.make()
        program.closing = True
        with mock.patch.object(config, "IDLE_SENSOR_S", 0.05):
            self.assertEqual(program.wait_for("lop", "stop"), "stop")

    def test_worker_survives_unexpected_error(self):
        program = self.make()
        program._init_hardware = lambda: True
        calls = []

        def cycle(new_run, calibrate):
            calls.append(1)
            if len(calls) == 1:
                raise KeyError("Programmfehler")
            program.closing = True
            return False, False
        program._cycle = cycle
        with mock.patch.object(main_module().time, "sleep"), self.assertLogs("robot", "ERROR"):
            program.worker()
        self.assertEqual(len(calls), 2)                         # nach dem Fehler weiter
        self.assertIn("Programmfehler", program.error)

    def test_parts_are_created_one_by_one(self):
        """Fehlt eine Bibliothek, bleiben die anderen Teile angelegt; nur das fehlende wird neu versucht."""
        import main
        program = self.make()
        program.robot = None
        made = []
        tries = {"n": 0}

        def part(name, fail_first=False):
            def make(*args, **kwargs):
                if fail_first and tries["n"] == 0:
                    tries["n"] += 1
                    raise RuntimeError("Bibliothek lgpio fehlt")
                made.append(name)
                return mock.Mock(calibration=None, warning=None, integration_s=0.01, fault="")
            return make
        with mock.patch.object(main, "Motors", part("motors")), mock.patch.object(main, "Ultrasonic", part("us", True)), \
                mock.patch.object(main, "ColorSensor", part("color")), mock.patch.object(main, "RealRobot"), \
                mock.patch.object(main, "Buttons"), mock.patch.object(config, "GYRO_ENABLED", False), \
                mock.patch.object(program.rec, "attach"), self.assertLogs("robot", "ERROR"):
            self.assertFalse(program._init_hardware())
            self.assertIn("lgpio", program.error)
            self.assertEqual(made, ["motors", "color"])
            self.assertTrue(program._init_hardware())
        self.assertEqual(made, ["motors", "color", "us"])      # Motoren und Farbsensor nicht doppelt angelegt
        self.assertIsNone(program.error)

    def test_buttons_are_retried(self):
        import main
        program = self.make()
        attempts = []

        def buttons(on_press):
            attempts.append(1)
            if len(attempts) == 1:
                raise RuntimeError("GPIO belegt")
            return mock.Mock()
        with mock.patch.object(main, "Buttons", buttons), mock.patch.object(config, "HARDWARE_RETRY_S", 0.0), \
                mock.patch.object(config, "IDLE_SENSOR_S", 0.01), self.assertLogs("robot", "ERROR"):
            program._init_buttons()
            self.assertIn("Taster", program.state_msg()["warnings"][0])
            threading.Timer(0.1, program.presses.put, ["start"]).start()
            program.wait_for("start")
        self.assertEqual(len(attempts), 2)
        self.assertIsNone(program.button_warning)
        self.assertIsNotNone(program.buttons)

    def test_part_faults_are_shown(self):
        program = self.make()
        program.robot.motors.fault = "BrickPi3 antwortet nicht (OSError: SPI)"
        program.robot.color.fault = "keine Antwort (kein ACK)"
        program.robot.motors.battery = lambda: None             # BrickPi3 antwortet nicht: letzter Wert bleibt
        program.battery = 11.0
        with mock.patch.object(config, "BATTERY_READ_S", 0.0):
            msg = program.state_msg()
        self.assertIn("BrickPi3 antwortet nicht (OSError: SPI)", msg["warnings"])
        self.assertIn("Farbsensor: keine Antwort (kein ACK)", msg["warnings"])
        self.assertEqual(msg["sensors"]["battery"], 11.0)

    def test_state_msg_survives_brickpi_read_error(self):
        program = self.make()
        msg = program.state_msg()
        self.assertEqual(msg["sensors"]["battery"], 11.5)
        program._battery_t = 0.0
        program.robot.motors.battery = mock.Mock(side_effect=OSError("SPI"))
        with mock.patch.object(config, "BATTERY_READ_S", 0.0):
            msg = program.state_msg()
        self.assertEqual(msg["sensors"]["battery"], 11.5)       # letzter Wert bleibt
        self.assertTrue(any("BrickPi3" in w for w in msg["warnings"]))
        program.battery = None                                  # noch nie gelesen: kein Absturz
        msg = program.state_msg()
        self.assertIsNone(msg["sensors"]["battery"])
        self.assertFalse(msg["battery_low"])


class SettingsTest(unittest.IsolatedAsyncioTestCase):
    """Lenk-Einstellungen der Webseite (data/settings.json)."""

    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.file = Path(self.dir.name) / "settings.json"
        for name in config.STEER_SETTINGS:      # config wird verändert: nachher zurücksetzen
            patcher = mock.patch.object(config, name, getattr(config, name))
            patcher.start()
            self.addCleanup(patcher.stop)
        self.addCleanup(self.dir.cleanup)

    def test_read_ignores_missing_file_unknown_names_and_bad_values(self):
        self.assertEqual(config.read_settings(self.file), {})
        self.file.write_text("kaputt")
        self.assertEqual(config.read_settings(self.file), {})
        self.file.write_text(json.dumps({"STEER_KP": 3, "STEER_KD": 99999, "STEER_MAX_DPS": "x",
                                         "STEER_SLEW_DPS_PER_CM": True, "ANDERES": 1}))
        self.assertEqual(config.read_settings(self.file), {"STEER_KP": 3.0})

    def test_write_and_read(self):
        config.write_settings({"STEER_KP": 4.5}, self.file)
        self.assertEqual(config.read_settings(self.file), {"STEER_KP": 4.5})
        self.assertFalse(self.file.with_name("settings.json.tmp").exists())

    def test_robot_applies_values_before_driving_and_restores_defaults(self):
        default_kd = config.STEER_KD
        config.write_settings({"STEER_KP": 2.0, "STEER_KD": 50.0}, self.file)
        body = Body(wall_cm=None)
        robot = robot_for(FakeMotors(body), FakeUltrasonic(body), FakeColor(body), settings_file=self.file)
        robot.forward(set())
        self.assertEqual((config.STEER_KP, config.STEER_KD), (2.0, 50.0))
        config.write_settings({"STEER_KP": 3.0}, self.file)         # KD nicht mehr gesetzt = Standard
        robot.forward(set())
        self.assertEqual((config.STEER_KP, config.STEER_KD), (3.0, default_kd))

    def test_robot_without_file_keeps_config(self):
        body = Body(wall_cm=None)
        with mock.patch.object(config, "STEER_KP", 1.23):
            make_robot(body).forward(set())
            self.assertEqual(config.STEER_KP, 1.23)

    async def test_server_saves_only_differences_and_validates(self):
        from web import server

        class Request:
            def __init__(self, data):
                self.data = data

            async def json(self):
                return self.data

        read, write = config.read_settings, config.write_settings
        with mock.patch.object(config, "read_settings", lambda path=self.file: read(path)), \
                mock.patch.object(config, "write_settings", lambda values, path=self.file: write(values, path)):
            ok = await server.settings_save(Request({"values": {"STEER_KP": 9.0, "STEER_KD": config.STEER_KD}}))
            self.assertEqual(ok.status, 200)
            self.assertEqual(read(self.file), {"STEER_KP": 9.0})            # Standardwert wird nicht gespeichert
            shown = {s["name"]: s["value"] for s in json.loads(ok.text)["settings"]}
            self.assertEqual(shown["STEER_KP"], 9.0)
            bad = await server.settings_save(Request({"values": {"STEER_KP": 1000}}))
            self.assertEqual(bad.status, 400)
            self.assertEqual(read(self.file), {"STEER_KP": 9.0})            # nichts verändert
            await server.settings_save(Request({"reset": True}))
            self.assertEqual(read(self.file), {})


class ForwardTest(unittest.TestCase):
    def test_stops_by_front_distance(self):
        body = Body(wall_cm=FACE + 2 * TILE)            # Wand am Ende der übernächsten Kachel
        result = make_robot(body).forward(set())
        self.assertIs(result.status, MoveStatus.OK)
        self.assertAlmostEqual(body.x, TILE, delta=1.5)

    def test_stops_by_encoder_without_wall(self):
        body = Body(wall_cm=None)
        make_robot(body).forward(set())
        self.assertAlmostEqual(body.x, TILE, delta=1.5)

    def test_front_distance_corrects_position(self):
        """Steht der Roboter 4 cm zu weit hinten, fährt er nach Abstand weiter als 30 cm."""
        body = Body(wall_cm=FACE + TILE + 4)
        make_robot(body).forward(set())
        self.assertAlmostEqual(body.x, TILE + 4, delta=1.5)

    def test_wall_ahead_blocks(self):
        body = Body(wall_cm=FACE)
        result = make_robot(body).forward(set())
        self.assertIs(result.status, MoveStatus.BLOCKED)
        self.assertEqual(body.x, 0.0)

    def test_black_tile_avoided_before_half(self):
        body = Body(wall_cm=None, floors=[TileType.NORMAL, TileType.BLACK, TileType.NORMAL])
        result = make_robot(body).forward({TileType.BLACK})
        self.assertIs(result.status, MoveStatus.AVOIDED)
        self.assertIs(result.floor, TileType.BLACK)
        self.assertLess(body.furthest, TILE / 2)     # nie mehr als halb auf der schwarzen Kachel
        self.assertAlmostEqual(body.x, 0.0, delta=1.5)

    def test_reports_floor_of_new_tile(self):
        body = Body(wall_cm=None, floors=[TileType.NORMAL, TileType.BLUE, TileType.NORMAL])
        result = make_robot(body).forward({TileType.BLACK})
        self.assertIs(result.floor, TileType.BLUE)


class LightAndSpeedTest(unittest.TestCase):
    def test_light_off_in_run_and_on_for_exit(self):
        body = Body(wall_cm=None)
        robot = make_robot(body)
        robot.start_clock()
        self.assertEqual(robot.motors.leds[-1], 0)              # während des Laufs aus
        self.addCleanup(setattr, config, "EXIT_LIGHT_S", config.EXIT_LIGHT_S)
        config.EXIT_LIGHT_S = 0.3
        robot.signal_exit()
        self.assertIn(config.LIGHT_PERCENT, robot.motors.leds)  # beim Exit an
        self.assertEqual(robot.motors.leds[-1], 0)              # danach wieder aus
        robot.reset()
        self.assertEqual(robot.motors.leds[-1], -1)             # nach dem Lauf Firmware

    def test_fast_on_known_route_is_faster(self):
        times = {}
        for factor in (1.0, 1.3):
            body = Body(wall_cm=None)
            robot = make_robot(body)
            robot.speed_factor = factor
            t0 = robot.clock.monotonic()
            robot.forward(set())
            times[factor] = robot.clock.monotonic() - t0
            self.assertAlmostEqual(body.x, TILE, delta=2.0)
        self.assertLess(times[1.3], times[1.0])


class StepTurnTest(unittest.TestCase):
    def setUp(self):
        self.addCleanup(config.apply_tile_size, config.DEFAULT_TILE_SIZE_CM)
        config.apply_tile_size(28.0)        # Gang 26 cm: klein
        self.robot = make_robot(Body(wall_cm=None))

    def test_nudge_rules(self):
        near, far = 8.0, 40.0
        r = self.robot
        # Linksdrehung: Gegenseite = rechts. Wand rechts, vorne frei: vor (von der Seitenwand weg)
        self.assertEqual(r._step_nudge({"front": far, "left": far, "right": near}, -1), config.STEP_TURN_NUDGE_CM)
        # Wand vorne, rechts frei: zurück, nur wenn hinten Platz bekannt ist
        values = {"front": near, "left": far, "right": far}
        self.assertEqual(r._step_nudge(values, -1), 0.0)
        r.rear_free_cm = 10.0
        self.assertEqual(r._step_nudge(values, -1), -config.STEP_TURN_NUDGE_CM)
        # Ecke (vorne und Gegenseite) oder nichts: kein Versatz
        self.assertEqual(r._step_nudge({"front": near, "left": far, "right": near}, -1), 0.0)
        self.assertEqual(r._step_nudge({"front": far, "left": far, "right": far}, -1), 0.0)

    def test_big_gang_turns_in_one_go(self):
        config.apply_tile_size(30.0)
        self.assertEqual(self.robot._step_nudge({"front": 40.0, "left": 40.0, "right": 8.0}, -1), 0.0)

    def test_step_turn_reaches_90_degrees(self):
        """In der Fahrphysik (Raster 28): Linksdrehung mit Wand rechts, vorne frei: Stufendrehung, danach 90° und kaum versetzt."""
        from simulation.sim_hardware import SimDrivingRobot, SimHardware
        from simulation.sim_robot import SimWorld
        import simulation.sim_hardware as sh
        self.addCleanup(setattr, sh, "TILE", sh.TILE)
        sh.TILE = 28.0
        world = SimWorld.from_dict({"width": 2, "height": 2, "start": [1, 0], "tiles": [
            {"x": 1, "y": 0, "walls": "ES", "floor": "normal"}, {"x": 0, "y": 0, "walls": "WS", "floor": "normal"},
            {"x": 1, "y": 1, "walls": "EN", "floor": "normal"}, {"x": 0, "y": 1, "walls": "WN", "floor": "normal"}]})
        hw = SimHardware(world)
        robot = SimDrivingRobot(hw)
        robot.start_clock()
        events = []
        orig = robot.trace
        robot.trace = lambda name, **kw: (events.append(name), orig(name, **kw))[1]
        for _ in range(60):
            robot._check()
            hw.clock.sleep(0.01)
        x0, y0 = hw.body.x, hw.body.y
        robot.read_walls()
        robot.turn_left()
        self.assertIn("stufendrehung", events)
        self.assertAlmostEqual(hw.body.heading, -90.0, delta=3.0)
        self.assertLess(abs(hw.body.x - x0) + abs(hw.body.y - y0), 4.0)


class TrimTest(unittest.TestCase):
    """Kettenfaktor MOTOR_TRIM_RIGHT: nur beim Geradeausfahren, nicht beim Drehen."""

    def recorded(self, robot):
        calls = []
        original = robot.motors.set_dps
        robot.motors.set_dps = lambda l, r: (calls.append((l, r)), original(l, r))[1]
        return calls

    def test_formula(self):
        # 10° nach rechts auf 100 cm, Ketten 15 cm auseinander: rechte Kette 0,1745 · 15 / 100 = 2,6 % mehr Weg
        self.assertAlmostEqual(new_trim(1.0, 10.0, 100.0, 15.0), 1.026, places=3)
        self.assertEqual(new_trim(1.037, 0.0, 100.0, 15.0), 1.037)
        self.assertLess(new_trim(1.0, -5.0, 100.0, 15.0), 1.0)          # nach links gedriftet: rechts langsamer
        # Versatz 17,6 cm auf 100 cm = atan(0,352) = 19,4°; Versatz 8,8 cm = 10°
        self.assertAlmostEqual(angle_from_offset(8.8, 100.0), 9.98, delta=0.05)
        self.assertAlmostEqual(new_trim(1.0, angle_from_offset(8.8, 100.0), 100.0, 15.0), 1.026, places=3)

    def test_forward_commands_right_track_faster_and_keeps_encoders_in_step(self):
        with mock.patch.object(config, "MOTOR_TRIM_RIGHT", 1.05):
            robot = make_robot(Body(wall_cm=None))
            calls = self.recorded(robot)
            robot.forward(set())
        self.assertTrue(calls)
        moving = [(l, r) for l, r in calls if l > 0 and r > 0]
        self.assertAlmostEqual(sum(r / l for l, r in moving) / len(moving), 1.05, delta=0.02)
        left, right = robot.motors.positions()
        self.assertAlmostEqual(left, right / 1.05, delta=0.03 * left)   # wirksame Encoder im Gleichlauf

    def test_drive_cm_in_step_with_trim(self):
        with mock.patch.object(config, "MOTOR_TRIM_RIGHT", 1.05):
            robot = make_robot(Body(wall_cm=None))
            robot.drive_cm(40)
        left, right = robot.motors.positions()
        self.assertAlmostEqual(right / left, 1.05, delta=0.02)
        self.assertAlmostEqual(left / config.MOTOR_DEG_PER_CM, 40, delta=2.0)

    def test_turn_ignores_trim(self):
        with mock.patch.object(config, "MOTOR_TRIM_RIGHT", 1.05):
            robot = make_robot(Body(wall_cm=None))
            calls = self.recorded(robot)
            robot.turn_right()
        self.assertTrue(all(abs(l) == abs(r) == config.TURN_SPEED_DPS for l, r in calls if l or r))


class TurnAndButtonsTest(unittest.TestCase):
    def test_turn_uses_encoder_target(self):
        body = Body(wall_cm=None)
        robot = make_robot(body)
        robot.turn_right()
        left, right = robot.motors.positions()
        self.assertAlmostEqual(left, config.MOTOR_DEG_PER_90, delta=15)
        self.assertAlmostEqual(right, -config.MOTOR_DEG_PER_90, delta=15)

    def test_interrupts(self):
        robot = make_robot(Body(wall_cm=None))
        robot.interrupt("lop")
        with self.assertRaises(LackOfProgress):
            robot.wait(5)
        robot.interrupt("stop")
        with self.assertRaises(RunStopped):
            robot.forward(set())


class HelperTest(unittest.TestCase):
    def test_stop_distance(self):
        c = config.FRONT_CENTER_CM
        self.assertEqual(stop_distance(c + TILE, 0), TILE)              # Wand hinter der nächsten Kachel
        self.assertEqual(stop_distance(c + 2 * TILE + 3, 0), TILE + 3)  # eine Kachel weiter, 3 cm zu weit hinten
        self.assertEqual(stop_distance(c + 2 * TILE - 10, 10), TILE)    # nach 10 cm Fahrt gemessen
        # Echo springt auf eine weiter entfernte Wand: Haltepunkt bleibt bei einer Kachel
        self.assertAlmostEqual(stop_distance(c + 3 * TILE - 13, 13), TILE)
        self.assertIsNone(stop_distance(None, 0))
        self.assertIsNone(stop_distance(config.FRONT_TRUST_CM + 1, 0))

    def test_heading_estimate(self):
        """Schräg (4° nach rechts) durch den Gang, dabei lenkt er sich laut Encoder um 3° zurück.
        Die Seitensensoren sitzen vor der Drehmitte und wandern beim Lenken mit."""
        h = HeadingEstimate()
        deg_per_degree = config.MOTOR_DEG_PER_90 / 90 * 2     # Encoderunterschied pro Grad Drehung
        offset = 0.5                                        # Drehmitte, seitlich
        for i in range(13):
            s = 2.0 * i
            angle = 4.0 - 3.0 * s / 24                      # wahrer Schrägstand
            h.track(s, (-deg_per_degree * (4.0 - angle), 0.0))
            h.sample(offset + config.US_SIDE_AHEAD_CM * math.sin(math.radians(angle)))
            offset += math.sin(math.radians(angle)) * 2.0
        self.assertAlmostEqual(h.degrees(), 1.0, delta=0.1)

    def test_heading_needs_enough_samples(self):
        h = HeadingEstimate()
        for s in range(config.HEADING_MIN_SAMPLES - 1):
            h.track(5.0 * s, (0.0, 0.0))
            h.sample(0.3 * s)
        self.assertIsNone(h.degrees())

    def test_classify_nearest_color(self):
        cal = {"white": (900, 850, 700, 2500), "black": (60, 60, 50, 170),
               "blue": (150, 300, 600, 1000), "silver": (1300, 1250, 1050, 3700),
               "red": (900, 250, 200, 1300)}
        self.assertEqual(classify((880, 830, 690, 2450), cal), "white")
        self.assertEqual(classify((50, 55, 45, 150), cal), "black")
        self.assertEqual(classify((140, 280, 620, 1050), cal), "blue")
        self.assertEqual(classify((950, 260, 190, 1350), cal), "red")


class FrontSpikeUltrasonic(FakeUltrasonic):
    """Vorne ein einzelner Störimpuls (3 cm), sobald der Roboter `at_x` cm gefahren ist (nur in der Fahrschleife)."""

    def __init__(self, body, at_x):
        super().__init__(body)
        self.at_x, self.fired = at_x, False

    def measure(self, side):
        if side == "front" and not self.fired and self.body.x >= self.at_x:
            self.fired = True
            self.last[side] = 3.0
            return 3.0
        return super().measure(side)


class StopMedianTest(unittest.TestCase):
    def test_median_function(self):
        self.assertIsNone(stop_median([]))
        self.assertEqual(stop_median([30.0]), 30.0)
        self.assertEqual(stop_median([30.0, 22.0]), 26.0)           # bei 2 Werten der Median dieser
        self.assertEqual(stop_median([30.0, 30.0, 22.0]), 30.0)     # Ausreißer verändert nichts
        self.assertEqual(stop_median([22.0, 30.0, 30.5]), 30.0)

    def drive_with_spike(self, back=False):
        body = Body(wall_cm=FACE + 2 * TILE)
        us = FrontSpikeUltrasonic(body, 23.0)
        robot = robot_for(FakeMotors(body), us, FakeColor(body))
        seen = []
        robot.trace = lambda what, **v: seen.append((what, v))
        result = robot.forward(set())
        return body, result, seen

    def test_spike_does_not_stop_early(self):
        """Störimpuls 3 cm bei 23 cm Fahrt: ohne Median wäre der Halt auf 22 cm gesetzt (5 cm zu kurz)."""
        body, result, seen = self.drive_with_spike()
        self.assertIs(result.status, MoveStatus.OK)
        self.assertAlmostEqual(body.x, TILE, delta=1.5)
        spike = [v for what, v in seen if what == "vorne" and v["cm"] == 3.0][0]
        self.assertAlmostEqual(spike["raster"], 22.0, delta=0.01)    # der Rasterwert selbst ist verfälscht ...
        self.assertAlmostEqual(spike["median"], TILE, delta=1.5)     # ... der Haltepunkt nicht

    def test_without_median_it_would_stop_early(self):
        with mock.patch.object(config, "FRONT_STOP_MEDIAN", 1), mock.patch.object(config, "ARRIVE_FIX_MAX_CM", 0.0):
            body, _, _ = self.drive_with_spike()
        self.assertLess(body.x, 26.0)           # stoppt sofort, 7 cm zu kurz


class FarEchoUltrasonic(FakeUltrasonic):
    """Vorne ab `at_x` cm Fahrt ein weit entferntes, nicht im Kachelraster liegendes Echo (Wand durch eine Lücke schräg getroffen)."""

    def __init__(self, body, at_x, echo_cm):
        super().__init__(body)
        self.at_x, self.echo_cm = at_x, echo_cm

    def measure(self, side):
        if side == "front" and self.body.x >= self.at_x:
            cm = self.echo_cm - (self.body.x - self.at_x)      # das ferne Ziel rückt mit der Fahrt heran (sonst wäre es „Rutschen“)
            self.last[side] = cm
            return cm
        return super().measure(side)


class FarEchoTest(unittest.TestCase):
    """Springt der Abstand vorne nach oben (anderes, fernes Echo), zählen ferne Werte nicht mehr für den Haltepunkt: vorher fiel er auf
    die Toleranzgrenze (22 cm) und die Fahrt endete 8-11 cm zu kurz (Lauf 2026-11-18 15:13)."""

    def drive(self):
        body = Body(wall_cm=FACE + TILE)                    # Wand genau eine Kachel voraus: richtig ist Halt bei 30 cm
        us = FarEchoUltrasonic(body, 8.0, 77.0)
        robot = robot_for(FakeMotors(body), us, FakeColor(body))
        with mock.patch.object(config, "ARRIVE_FIX_MAX_CM", 0.0):
            result = robot.forward(set())
        return body, result

    def test_far_echo_does_not_move_the_stop(self):
        body, result = self.drive()
        self.assertIs(result.status, MoveStatus.OK)
        self.assertAlmostEqual(body.x, TILE, delta=2.5)

    def test_without_the_guard_it_stops_short(self):
        with mock.patch.object(config, "FRONT_JUMP_CM", 10**6):
            body, _ = self.drive()
        self.assertGreater(abs(body.x - TILE), 4.0)


class RelocatedTest(unittest.TestCase):
    def test_clears_values_of_the_old_place(self):
        robot = make_robot(Body(wall_cm=None))
        robot._wall_values = {"front": 10.0, "left": 6.0, "right": 6.0}
        robot.rear_free_cm, robot.front_free_cm, robot._front_fresh = 20.0, 10.0, 12.0
        robot.blind_streak = 1
        robot.relocated()
        self.assertIsNone(robot._wall_values)
        self.assertIsNone(robot.rear_free_cm)
        self.assertIsNone(robot.front_free_cm)
        self.assertIsNone(robot._front_fresh)
        self.assertEqual(robot.blind_streak, 1)

    def test_competition_calls_it_after_lack_of_progress(self):
        import main
        calls = []
        robot = make_robot(Body(wall_cm=None))
        robot.relocated = lambda: calls.append("relocated")
        robot.clear_interrupt = lambda: calls.append("clear")

        class Explorer:
            mode = ""
            runs = 0

            def run(self):
                raise LackOfProgress

            def resume(self):
                return None

            def lack_of_progress(self):
                calls.append("lop")

        main.competition(robot, Explorer(), lambda: "lop")
        self.assertEqual(calls[:3], ["clear", "relocated", "lop"])


class RunErrorTest(unittest.TestCase):
    """Unerwarteter Fehler im Lauf (seit 2026-12-02): Karte bleibt, die Kachel wird neu gemessen, der Lauf geht weiter (höchstens
    RUN_ERROR_RETRIES mal); der Arbeits-Thread stirbt nie."""

    class Explorer:
        def __init__(self, fails):
            self.mode, self.fails, self.calls = "", fails, []

        def run(self):
            self.calls.append("run")
            self._step()

        def resume(self):
            self.calls.append("resume")
            self._step()

        def _step(self):
            if self.fails:
                self.fails -= 1
                raise ValueError("Programmfehler")
            self.mode = "fertig"

        def recover(self):
            self.calls.append("recover")

    def test_run_goes_on_after_error(self):
        import main
        robot = make_robot(Body(wall_cm=None))
        explorer = self.Explorer(fails=config.RUN_ERROR_RETRIES)
        with self.assertLogs("robot", "ERROR"):
            self.assertFalse(main.competition(robot, explorer, lambda: "stop"))
        self.assertEqual(explorer.mode, "fertig")
        self.assertEqual(explorer.calls, ["run"] + ["recover", "resume"] * config.RUN_ERROR_RETRIES)

    def test_too_many_errors_end_the_run(self):
        import main
        robot = make_robot(Body(wall_cm=None))
        explorer = self.Explorer(fails=10)
        with self.assertLogs("robot", "ERROR"):
            main.competition(robot, explorer, lambda: "stop")
        self.assertTrue(explorer.mode.startswith("Fehler"))
        self.assertEqual(explorer.calls.count("resume"), config.RUN_ERROR_RETRIES)

    def test_recover_keeps_gyro_heading_but_drops_old_values(self):
        robot = make_robot(Body(wall_cm=None))
        robot._wall_values, robot._front_fresh, robot.heading_ref = {"front": 5.0}, 5.0, 12.0
        robot._powered = True
        robot.recover()
        self.assertEqual((robot._wall_values, robot._front_fresh, robot._powered), (None, None, False))
        self.assertEqual(robot.heading_ref, 12.0)

    def test_real_explorer_recover_resenses_tile(self):
        from navigation.explorer import Explorer
        explorer = Explorer(make_robot(Body(wall_cm=None)))
        explorer.planned = [(0, 1)]
        explorer.recover()
        self.assertEqual(explorer.planned, [])
        self.assertIn(explorer.pos, explorer.resense)


class ArrivalFixTest(unittest.TestCase):
    FC = config.FRONT_CENTER_CM

    def test_target_is_nearest_tile_center(self):
        self.assertAlmostEqual(arrival_target(self.FC + 4), self.FC)
        self.assertAlmostEqual(arrival_target(self.FC + TILE - 3), self.FC + TILE)
        self.assertAlmostEqual(arrival_target(self.FC - 3), self.FC)       # n nie negativ

    def test_thresholds(self):
        self.assertIsNone(None if arrival_fix(None) == 0.0 else 1)
        self.assertEqual(arrival_fix(self.FC + 2.0), 0.0)                  # Rauschen
        self.assertAlmostEqual(arrival_fix(self.FC + 4.0), 4.0)            # zu weit weg: vor
        self.assertAlmostEqual(arrival_fix(self.FC - 3.5), -3.5)           # zu nah: zurück
        self.assertAlmostEqual(arrival_fix(self.FC + TILE + 9.0), 9.0)     # mehrere Kacheln weiter
        self.assertEqual(arrival_fix(self.FC + 12.0), 0.0)                 # über ARRIVE_FIX_MAX_CM: anderes Echo
        self.assertEqual(arrival_fix(self.FC + TILE / 2 + 0.1), arrival_fix(self.FC + TILE / 2 + 0.1))

    def test_robot_settles_when_tolerance_leaves_overshoot(self):
        """Wand 12 cm weiter als die Kachelmitte: der Halt wird auf 38 cm begrenzt (4 cm zu kurz), dann setzt er nach vorn."""
        body = Body(wall_cm=FACE + TILE + 12)
        robot = make_robot(body)
        seen = []
        robot.trace = lambda what, **v: seen.append((what, v))
        result = robot.forward(set())
        self.assertIs(result.status, MoveStatus.OK)
        fixes = [v for what, v in seen if what == "nachgesetzt"]
        self.assertEqual(len(fixes), 1)
        self.assertAlmostEqual(fixes[0]["strecke"], 4.0, delta=1.0)
        self.assertAlmostEqual(fixes[0]["danach"], config.FRONT_CENTER_CM, delta=1.0)
        self.assertAlmostEqual(body.x, TILE + 12, delta=1.5)
        self.assertAlmostEqual(robot._front_fresh, config.FRONT_CENTER_CM, delta=1.0)

    def test_no_extra_measurement_without_wall_or_when_in_place(self):
        body = Body(wall_cm=None)
        robot = make_robot(body)
        robot.forward(set())
        self.assertIsNone(robot._front_fresh)                               # keine Wand in Reichweite: nichts gemessen
        body = Body(wall_cm=FACE + TILE)
        robot = make_robot(body)
        seen = []
        robot.trace = lambda what, **v: seen.append(what)
        robot.forward(set())
        self.assertNotIn("nachgesetzt", seen)
        self.assertIsNotNone(robot._front_fresh)                            # trotzdem für read_walls / nächste Fahrt gemerkt

    def test_moving_clears_fresh_value(self):
        robot = make_robot(Body(wall_cm=None))
        robot._front_fresh = 8.0
        robot._rotate(10)
        self.assertIsNone(robot._front_fresh)
        robot._front_fresh = 8.0
        robot.drive_cm(1)
        self.assertIsNone(robot._front_fresh)
        robot._front_fresh = 8.0
        robot.reset()
        self.assertIsNone(robot._front_fresh)


class StillTimeTest(unittest.TestCase):
    """Stillstandszeit sparen: gültige Messwerte nicht noch einmal messen."""

    class Counting(FakeUltrasonic):
        def __init__(self, body):
            super().__init__(body)
            self.calls = []

        def measure(self, side):
            self.calls.append(side)
            return super().measure(side)

    def make(self, wall_cm):
        body = Body(wall_cm=wall_cm)
        us = self.Counting(body)
        robot = robot_for(FakeMotors(body), us, FakeColor(body))
        robot.trace = lambda what, **v: self.seen.append((what, v))
        self.seen = []
        return body, us, robot

    def test_read_walls_takes_front_from_fresh_value(self):
        body, us, robot = self.make(FACE + TILE)
        robot.forward(set())
        us.calls.clear()
        robot._front_fresh = 7.5
        walls = robot.read_walls()
        self.assertNotIn("front", us.calls)
        self.assertEqual(us.calls.count("left"), 1)                         # (Fake: median_fast = eine Messung)
        self.assertEqual([v for what, v in self.seen if what == "wände"][-1]["werte"]["front"], 7.5)
        self.assertTrue(walls["front"])

    def test_forward_uses_wall_values_without_measuring(self):
        body, us, robot = self.make(None)
        robot.read_walls()
        us.calls.clear()
        robot.forward(set())
        first_loop = us.calls[0]                                            # erste Messung ist die der Fahrschleife
        start = [v for what, v in self.seen if what == "vorwärts"][0]
        self.assertEqual(start["vorne_quelle"], "wände")
        seiten = [v for what, v in self.seen if what == "seite"][:2]
        self.assertEqual([v["cm"] for v in seiten], [config.SIDE_CENTER_CM] * 2)
        self.assertIn(first_loop, ("front", "left", "right"))
        self.assertLessEqual(us.calls[:2].count("left") + us.calls[:2].count("right"), 1)   # nicht schon am Start beide Seiten

    def test_forward_sources(self):
        body, us, robot = self.make(None)
        robot.forward(set())
        self.assertEqual([v for what, v in self.seen if what == "vorwärts"][0]["vorne_quelle"], "gemessen")
        body, us, robot = self.make(FACE + 2 * TILE)
        robot._front_fresh = 40.0
        robot.forward(set())
        self.assertEqual([v for what, v in self.seen if what == "vorwärts"][0]["vorne_quelle"], "frisch")
        self.assertNotIn("front", us.calls[:1])                             # Start ohne Messung vorne

    def test_backward_clears_values_too(self):
        body, us, robot = self.make(None)
        robot.read_walls()
        robot._front_fresh = 9.0
        robot.backward()
        self.assertEqual([v for what, v in self.seen if what == "rückwärts"][0]["vorne_quelle"], "wände")


class FrontFreeTest(unittest.TestCase):
    def test_drive_cm_updates_free_room_with_right_sign(self):
        robot = make_robot(Body(wall_cm=None))
        robot.front_free_cm = 20.0
        robot.drive_cm(5)                       # vorwärts: vorne wird weniger frei
        self.assertAlmostEqual(robot.front_free_cm, 15.0)
        robot.drive_cm(-4)                      # zurück: vorne wird mehr frei
        self.assertAlmostEqual(robot.front_free_cm, 19.0)
        robot.drive_cm(30)                      # nie unter 0
        self.assertEqual(robot.front_free_cm, 0.0)


class GlitchMotors(FakeMotors):
    """Lesefehler des BrickPi3: die rechte Kette meldet ab der `at_call`-ten Lesung `count` Mal 65323 (wie im Lauf 2026-11-17). Zwei
    Lesungen hintereinander, damit sicher eine davon den Anfang einer Schleife trifft (der Filter verwirft bis zu zwei)."""

    def __init__(self, body, at_call, count=2):
        super().__init__(body)
        self.at_call, self.count, self.calls = at_call, count, 0

    def positions(self):
        pos = super().positions()
        self.calls += 1
        return (pos[0], 65323.0) if self.at_call <= self.calls < self.at_call + self.count else pos


class SlipMotors(FakeMotors):
    """Ketten rutschen an einem Hindernis: die Encoder zählen, der Roboter kommt aber nur bis `cap` cm. `release_on_back`: nach dem
    ersten Zurücksetzen ist er frei."""

    def __init__(self, body, cap, release_on_back=False):
        super().__init__(body)
        self.cap, self.release_on_back = cap, release_on_back

    def set_dps(self, left, right):
        if self.release_on_back and left < 0 and right < 0:
            self.cap = float("inf")
        super().set_dps(left, right)

    def _advance(self):
        now = self.body.clock.monotonic()
        dt = (now - self.t) * SPEEDUP
        self.t = now
        step = [d * dt for d in self.dps]
        fwd = (step[0] + step[1]) / 2 / config.MOTOR_DEG_PER_CM
        if fwd > 0:
            fwd = max(0.0, min(fwd, self.cap - self.body.x, self.body.max_x() - self.body.x))
        self.pos = [p + s for p, s in zip(self.pos, step)]
        self.body.x += fwd


class NoReadyUltrasonic(FakeUltrasonic):
    """In der Fahrschleife wird nichts gemessen (nur Messungen im Stand), damit die Prüfung am Fahrtende allein zählt."""

    def ready(self):
        return False


class OpenSidesUltrasonic(FakeUltrasonic):
    """Seitlich kein Echo (freie Fläche, kein Wandbezug), vorne wie gewohnt."""

    def measure(self, side):
        if side == "front":
            return super().measure(side)
        self.last[side] = None
        return None


class EncoderFilterTest(unittest.TestCase):
    def drive_with_glitch(self, ultrasonic=FakeUltrasonic, at_call=30):
        body = Body(wall_cm=FACE + TILE)
        robot = robot_for(GlitchMotors(body, at_call=at_call), ultrasonic(body), FakeColor(body))
        seen = []
        robot.trace = lambda what, **v: seen.append((what, v))
        return body, robot.forward(set()), seen

    def test_bad_values_are_ignored_without_any_retreat(self):
        """Falsche Lesungen (65323 statt ca. 10966) beenden die Fahrt nicht und lösen keinen Rückzug aus."""
        body, result, seen = self.drive_with_glitch()
        self.assertIs(result.status, MoveStatus.OK)
        self.assertAlmostEqual(body.x, TILE, delta=1.5)
        bad = [v for what, v in seen if what == "encoder_ausreisser"]
        self.assertEqual(len(bad), 2)
        self.assertEqual(bad[0]["roh"][1], 65323.0)
        self.assertFalse(any(what in ("rutscht", "rueckzug", "kein_fortschritt") for what, _ in seen))

    def test_without_the_filter_the_slip_detection_has_to_catch_it(self):
        """Ohne Filter hält nur noch die Rutsch-Erkennung dagegen, mit einem unnötigen Rückzug samt Drehung."""
        with mock.patch.object(config, "ENC_JUMP_DEG", 1e12):
            body, result, seen = self.drive_with_glitch()
        self.assertTrue(any(what == "rueckzug" for what, _ in seen))

    def test_progress_check_catches_it_without_filter_and_without_measuring_while_driving(self):
        """Letzte Verteidigung: nur am Fahrtende gemessen, der Abstand vorne ist kaum gesunken, also kein angekommen."""
        with mock.patch.object(config, "ENC_JUMP_DEG", 1e12):
            body, result, seen = self.drive_with_glitch(ultrasonic=NoReadyUltrasonic, at_call=8)
        self.assertTrue(any(what == "kein_fortschritt" for what, _ in seen))
        self.assertIs(result.status, MoveStatus.OK)
        self.assertAlmostEqual(body.x, TILE, delta=3.0)

    def test_hand_move_is_taken_over_after_three_matching_values_without_a_jump(self):
        robot = make_robot(Body(wall_cm=None))
        robot.motors.pos = [100.0, 100.0]
        self.assertEqual(robot._positions(), (100.0, 100.0))
        robot.motors.pos = [5000.0, 5000.0]                       # von Hand gedreht
        out = [robot._positions() for _ in range(config.ENC_RESYNC_AFTER)]
        self.assertEqual(out[:-1], [(100.0, 100.0)] * (config.ENC_RESYNC_AFTER - 1))   # zuerst verworfen
        self.assertEqual(out[-1], (100.0, 100.0))                  # dann übernommen, aber die Strecke springt nicht
        robot.motors.pos = [5010.0, 5010.0]
        self.assertEqual(robot._positions(), (110.0, 110.0))

    def test_unrelated_bad_values_never_resync(self):
        robot = make_robot(Body(wall_cm=None))
        robot._positions()
        for bad in (5000.0, 9000.0, 20000.0, 40000.0):            # jede Lesung anders: nie 3 zusammenpassende
            robot.motors.pos = [bad, bad]
            self.assertEqual(robot._positions(), (0.0, 0.0))

    def test_poll_sensors_does_not_touch_the_filter(self):
        """Die Anzeige im Stand wird nicht aufgezeichnet und darf den Zustand des Filters nicht ändern."""
        robot = make_robot(Body(wall_cm=None))
        robot._positions()
        robot.motors.pos = [9999.0, 9999.0]
        robot.poll_sensors()
        self.assertEqual(robot._enc_last, (0.0, 0.0))
        self.assertEqual(robot._enc_bad, [])

    def test_reset_and_relocated_clear_the_filter(self):
        robot = make_robot(Body(wall_cm=None))
        robot._positions()
        robot.motors.pos = [5000.0, 5000.0]
        robot._positions()
        for call in (robot.reset, robot.relocated):
            robot._enc_last, robot._enc_bad, robot._enc_offset = (1.0, 1.0), [(2.0, 2.0)], (3.0, 3.0)
            call()
            self.assertEqual((robot._enc_last, robot._enc_bad, robot._enc_offset), (None, [], (0.0, 0.0)))


class RetreatLadderTest(unittest.TestCase):
    """Fortschrittsprüfung am Fahrtende und Rückzug in Stufen."""

    def make(self, cap, release_on_back=False, wall_cm=FACE + 2 * TILE, ultrasonic=NoReadyUltrasonic):
        body = Body(wall_cm=wall_cm)
        robot = robot_for(SlipMotors(body, cap, release_on_back), ultrasonic(body), FakeColor(body))
        seen, rotations, backs = [], [], []
        robot.trace = lambda what, **v: seen.append((what, v))
        rotate, drive = robot._rotate, robot.drive_cm
        robot._rotate = lambda deg: (rotations.append(deg), rotate(deg))[1]
        robot.drive_cm = lambda cm: (backs.append(cm), drive(cm))[1]
        return body, robot, seen, rotations, backs

    def test_arrival_without_progress_is_detected(self):
        """Encoder melden 30 cm, der Abstand vorne ist nur 2 cm gesunken: nicht "angekommen"."""
        body, robot, seen, rotations, backs = self.make(cap=2.0)
        result = robot.forward(set())
        self.assertTrue(any(what == "kein_fortschritt" for what, _ in seen))
        self.assertIs(result.status, MoveStatus.BLOCKED)        # nach den Rückzügen wie "Ketten blockiert"
        self.assertEqual([v["versuch"] for what, v in seen if what == "rueckzug"], [1, 2])
        self.assertAlmostEqual(sum(rotations), 0.0)             # nach BLOCKED wieder in der Richtung vom Fahrtbeginn

    def test_normal_arrival_is_not_flagged(self):
        body, robot, seen, _, _ = self.make(cap=float("inf"))
        result = robot.forward(set())
        self.assertIs(result.status, MoveStatus.OK)
        self.assertFalse(any(what in ("kein_fortschritt", "rueckzug") for what, _ in seen))

    def test_retreat_turns_alternate_when_side_unknown(self):
        """1. Rückzug: 5 cm zurück, 8° nach links. 2. Rückzug: ganz zurück zur sicheren Stelle, 8° nach rechts, also 16° aus der
        Linksstellung (Winkel gegen die Richtung beim Fahrtbeginn, nicht gegen die jetzige)."""
        body, robot, seen, rotations, backs = self.make(cap=2.0)
        robot.forward(set())
        a = config.CONTACT_ANGLE_DEG
        # 1. Rückzug: 8° links. 2. Rückzug: erst geradedrehen (sonst fährt er schräg blind zurück), zurück, dann 8° rechts.
        # Nach dem endgültigen Blockiert wieder gerade: die Richtung ist am Ende wie am Anfang.
        self.assertEqual(rotations[:4], [-a, a, a, -a])
        self.assertAlmostEqual(sum(rotations), 0.0)         # danach misst er nach einem Hindernis und schaut am Ende wieder wie vorher
        self.assertEqual(len(rotations), 4 + len(config.OBSTACLE_SCAN_DEG) + 1)     # + zurück in die Fahrtrichtung
        retreats = [v for what, v in seen if what == "rueckzug"]
        self.assertFalse(retreats[0]["voll"])
        self.assertAlmostEqual(retreats[0]["zurück"], config.CONTACT_BACK_CM)
        self.assertTrue(retreats[1]["voll"])
        self.assertEqual([v["winkel"] for v in retreats], [-config.CONTACT_ANGLE_DEG, config.CONTACT_ANGLE_DEG])

    def test_full_retreat_backs_up_straight(self):
        """Der volle Rückzug fährt auf der Linie des Fahrtbeginns zurück, nicht mit der Drehung des 1. Rückzugs."""
        body, robot, seen, rotations, backs = self.make(cap=2.0)
        order = []
        rotate, drive = robot._rotate, robot.drive_cm
        robot._rotate = lambda deg: (order.append(("dreht", round(deg, 1))), rotate(deg))[1]
        robot.drive_cm = lambda cm: (order.append(("fährt", round(cm, 1))), drive(cm))[1]
        robot.forward(set())
        first_full = next(i for i, (kind, v) in enumerate(order) if kind == "dreht" and v == config.CONTACT_ANGLE_DEG)
        self.assertEqual(order[first_full][0], "dreht")             # geradedrehen kommt vor dem Zurückfahren
        self.assertEqual(order[first_full + 1][0], "fährt")
        self.assertLess(order[first_full + 1][1], 0)

    def test_full_retreat_goes_back_only_as_far_as_he_really_came(self):
        """Rutschende Ketten zählen 30 cm, wirklich gefahren sind 2: der 2. Rückzug setzt nicht 30 cm zurück (hinten kein Sensor)."""
        body, robot, seen, rotations, backs = self.make(cap=2.0)
        robot.forward(set())
        full = [v for what, v in seen if what == "rueckzug" and v["voll"]][0]
        self.assertLess(full["zurück"], 6.0)
        self.assertLess(abs(body.x), 8.0)       # auch nach dem endgueltigen Blockiert steht er ungefaehr am Fahrtbeginn

    def test_full_retreat_measures_again_and_starts_over(self):
        body, robot, seen, rotations, backs = self.make(cap=2.0)
        robot.forward(set())
        again = [v for what, v in seen if what == "neu_gemessen"]
        self.assertEqual(len(again), 1)
        self.assertIsNotNone(again[0]["vorne"])

    def test_turns_are_undone_at_the_end_without_a_wall_estimate(self):
        """Hat der Rückzug geholfen (danach frei) und gibt es keinen Wandbezug, dreht er am Fahrtende die Rückzugsdrehung zurück."""
        body, robot, seen, rotations, backs = self.make(cap=2.0, release_on_back=True, ultrasonic=OpenSidesUltrasonic)
        result = robot.forward(set())
        self.assertIs(result.status, MoveStatus.OK)
        self.assertEqual(rotations[0], -config.CONTACT_ANGLE_DEG)
        self.assertAlmostEqual(rotations[-1], config.CONTACT_ANGLE_DEG)             # zurück in die Ausgangsrichtung
        self.assertAlmostEqual(sum(rotations), 0.0)                                 # Richtung wie am Fahrtbeginn
        self.assertAlmostEqual(body.x, TILE, delta=3.0)

    def test_known_side_always_turns_away_from_that_wall(self):
        class Touching(NoReadyUltrasonic):
            def ready(self):
                return True

            def measure(self, side):
                cm = super().measure(side)
                if side == "left":
                    cm = 2.0                                    # linke Kante schleift an der Wand
                    self.last[side] = cm
                return cm

        body, robot, seen, rotations, backs = self.make(cap=float("inf"), ultrasonic=Touching)
        robot.forward(set())
        turns = [v["winkel"] for what, v in seen if what == "rueckzug"]
        self.assertTrue(turns)
        self.assertEqual(set(turns), {config.CONTACT_ANGLE_DEG})    # immer nach rechts, von der linken Wand weg

    def test_wall_comes_into_reach_after_the_start(self):
        """Am Fahrtbeginn keine Wand in Reichweite (Abstand vorne unbekannt), sie taucht erst später auf, dann hängt er: der Rückzug darf
        nicht an dem fehlenden Startwert scheitern (TypeError in der Abstandsreihe, gefunden im Lauf der Testsuite)."""
        body, robot, seen, rotations, backs = self.make(cap=28.0, wall_cm=FACE + 4 * TILE, ultrasonic=FakeUltrasonic)
        with mock.patch.object(config, "FORWARD_STOP_LEAD_CM", 0.0):    # der Test prüft den Rückzug, nicht den Haltepunkt (ein Zentimeter früher endet die Fahrt vor dem Festfahren)
            result = robot.forward(set())
        self.assertTrue(any(what == "rueckzug" for what, _ in seen))
        self.assertIn(result.status, (MoveStatus.OK, MoveStatus.BLOCKED))


class ShutdownOrderTest(unittest.TestCase):
    def test_robot_stops_before_camera_closes(self):
        """Beenden: zuerst den Roboter anhalten, dann auf die Aufzeichnung warten, erst dann die Kamera schließen (das kann dauern)."""
        import main
        order = []
        program = main.RobotProgram.__new__(main.RobotProgram)
        program.robot = mock.Mock(interrupt=lambda reason: order.append(f"interrupt:{reason}"))
        program.camera = mock.Mock(close=lambda: order.append("camera"))
        program.rec = mock.Mock(closed=mock.Mock(wait=lambda timeout: order.append("aufzeichnung") or True))
        program.buttons = None
        program._parts = {"motors": mock.Mock(close=lambda: order.append("motors"))}
        program.shutdown()
        self.assertEqual(order, ["interrupt:stop", "aufzeichnung", "camera", "motors"])
