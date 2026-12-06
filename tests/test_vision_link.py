"""Tests für die Brücke Kamera -> Konsistenzprüfer (hardware/vision_link.py) und ihren Einbau in den Fahrcode (CAM_ASSIST, Stufen S1/S2):
Abfrage-Adapter, Aufbereitung der Prüfer-Eingänge, Urteil im Fahrcode, früherer Rückzug, Aufzeichnen und Nachrechnen.
Der Fahrcode läuft in der Fahrphysik mit `SimCamera` (Proben aus den wahren Bewegungen, Fehlerinjektion `stuck`)."""
import random
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import config
import main
from hardware.run_log import Recorder, read_run
from hardware.vision_link import JudgeFeed, VisionLink, command_kind
from navigation.explorer import Explorer
from simulation.sim_hardware import SimDrivingRobot, SimHardware
from simulation.sim_robot import SimWorld
from tests.fakes import FakeVision, cam_probe
from tools.replay_run import replay_run

CM = config.MOTOR_DEG_PER_CM


class VisionLinkTest(unittest.TestCase):
    def test_polls_object_and_callable(self):
        fake = FakeVision([cam_probe(1.0)])
        self.assertEqual(VisionLink(fake).poll(0)["ct"], 1.0)
        self.assertEqual(VisionLink(lambda: fake).poll(1), None)       # leer
        fake.push(cam_probe(2.0))
        self.assertEqual(VisionLink(lambda: fake).poll(2)["ct"], 2.0)

    def test_no_camera_or_broken_camera_gives_none(self):
        self.assertIsNone(VisionLink(lambda: None).poll(0))             # Kamera noch nicht angelegt

        class Broken:
            def poll(self):
                raise RuntimeError("weg")
        self.assertIsNone(VisionLink(Broken()).poll(0))
        self.assertIsNone(VisionLink(lambda: 5).poll(0))                # Quelle ohne poll
        self.assertIsNone(VisionLink(FakeVisionNoDict()).poll(0))       # liefert keinen Dict

    def test_command_kind(self):
        self.assertEqual(command_kind(None), "idle")
        self.assertEqual(command_kind((100, 100)), "forward")
        self.assertEqual(command_kind((-100, -100)), "backward")
        self.assertEqual(command_kind((100, -100)), "turn")
        self.assertEqual(command_kind((0, 0)), "idle")
        self.assertEqual(command_kind((100, 0)), "idle")


class FakeVisionNoDict:
    def poll(self):
        return "etwas"


def drive_feed(feed, seconds, zoom, cm_per_s=15.0, cmd=(200.0, 200.0), start=0.0, enc0=0.0, hz=15, health="ok", front=None):
    """Proben mit `hz` füttern, die Encoder laufen mit cm_per_s. Ergebnis: Liste (t, Zustand), Encoder am Ende."""
    states, enc = [], enc0
    n = int(seconds * hz)
    for i in range(n):
        t = start + (i + 1) / hz
        enc += cm_per_s * CM / hz
        if front is not None:
            feed.note_front(front)
        feed.vision.push(cam_probe(t, zoom=zoom, health=health))
        states.append((t, feed.tick((enc, enc), 0.0, cmd).state))
    return states, enc


class JudgeFeedTest(unittest.TestCase):
    def feed(self):
        return JudgeFeed(FakeVision())

    def test_normal_drive_gives_no_alarm(self):
        feed = self.feed()
        states, _ = drive_feed(feed, 3.0, zoom=0.4)         # 15 cm/s bei 40 cm Wandabstand
        self.assertTrue(all(s == "ok" for _, s in states), states)

    def test_chains_run_but_robot_stands_is_reported_quickly(self):
        feed = self.feed()
        drive_feed(feed, 1.0, zoom=0.4)
        states, _ = drive_feed(feed, 1.5, zoom=0.0, start=1.0, enc0=15.0 * CM)
        first = next(t for t, s in states if s == "festgefahren")
        self.assertLessEqual(first - 1.0, 0.6 + 1 / 15)     # Abnahme 4.6: gemeldet nach höchstens 0,6 s (+ ein Bildabstand)

    def test_short_blip_is_ignored(self):
        feed = self.feed()
        states, enc = drive_feed(feed, 1.0, zoom=0.4)
        more, enc = drive_feed(feed, 2 / 15, zoom=0.0, start=1.0, enc0=enc)
        more2, _ = drive_feed(feed, 1.0, zoom=0.4, start=1 + 2 / 15, enc0=enc)
        self.assertTrue(all(s == "ok" for _, s in states + more + more2))

    def test_unusable_image_claims_nothing(self):
        feed = self.feed()
        states, _ = drive_feed(feed, 2.0, zoom=0.0, health="kein_gefuege")
        self.assertTrue(all(s != "festgefahren" for _, s in states), states)

    def test_front_wall_that_moves_contradicts_camera(self):
        """Kamera sieht nichts, der Ultraschall vorne sieht die Wand näher kommen: kein Alarm (nur Hinweis im Beleg)."""
        feed = self.feed()
        states = []
        enc = 0.0
        for i in range(30):
            enc += 15.0 * CM / 15
            if i % 3 == 0:
                feed.note_front(60.0 - i)                   # alle 0,2 s eine Messung, der Abstand sinkt um 15 cm/s
            feed.vision.push(cam_probe((i + 1) / 15, zoom=0.0))
            states.append(feed.tick((enc, enc), 0.0, (200.0, 200.0)).state)
        self.assertTrue(all(s != "festgefahren" for s in states), states)

    def test_reset_ends_latched_verdict(self):
        feed = self.feed()
        states, _ = drive_feed(feed, 1.5, zoom=0.0)
        self.assertEqual(states[-1][1], "festgefahren")
        feed.reset()
        self.assertEqual(feed.state, "ok")

    def test_silent_camera_resets_after_stale_polls(self):
        feed = self.feed()
        drive_feed(feed, 1.5, zoom=0.0)
        self.assertEqual(feed.state, "festgefahren")
        for _ in range(config.CAM_STALE_POLLS):
            feed.tick((0.0, 0.0), 0.0, None)                # keine Proben mehr
        self.assertEqual(feed.state, "ok")

    def test_poll_numbers_count_every_call(self):
        feed = self.feed()
        for _ in range(5):
            feed.tick((0.0, 0.0), 0.0, None)
        self.assertEqual(feed.vision.calls, [0, 1, 2, 3, 4])

    def test_broken_probe_does_not_raise(self):
        feed = self.feed()
        feed.vision.push({"ct": "x"})
        feed.vision.push({"ct": float("nan")})
        feed.vision.push({"ct": 1.0, "dx": "?", "zoom": None})
        for _ in range(4):
            feed.tick((0.0, 0.0), None, None)
        self.assertEqual(feed.state, "ok")


# --- Fahrcode in der Fahrphysik --------------------------------------------------------------------------------------------------

def run_sim(maze="sonderboeden", seed=1, stuck=None, path: Path | None = None):
    """Ein Lauf mit Rauschen und Schlupf; aufgezeichnet, wenn path gesetzt ist. Ergebnis: (Explorer, Hardware, Rechenschritte)."""
    hw = SimHardware(SimWorld.load(maze), noise=True, slip=True)
    hw.body.rng = random.Random(seed)
    hw.ultrasonic.rng = random.Random(seed + 1000)
    if config.CAM_ASSIST >= 1:
        hw.enable_camera().rng = random.Random(seed + 2000)
    for window in stuck or ():
        hw.body.stuck(*window)
    robot = SimDrivingRobot(hw)
    calcs: list[tuple[float, str, dict]] = []
    rec = Recorder() if path is not None else None
    if rec:
        rec.attach(robot)
    record = rec.calc if rec else (lambda what, **values: None)

    def trace(what, **values):                      # alle Rechenschritte mitzählen, auch die des Explorers
        calcs.append((hw.clock.t, what, values))
        record(what, **values)
    robot.trace = trace
    explorer = Explorer(robot, red_mode="zuletzt", trace=trace)
    calibrate = False
    if rec:
        rec.start_run(robot, "zuletzt", path)
        calibrate = rec.flow("calibrate", calibrate)
    stopped = main.competition(robot, explorer, lambda: "lop", calibrate=calibrate)
    if rec:
        rec.stop(mode=explorer.mode, stopped=stopped)
    return explorer, hw, calcs


def what(calcs, name):
    return [(t, v) for t, w, v in calcs if w == name]


class RobotWithCameraTest(unittest.TestCase):
    def test_without_camera_nothing_changes(self):
        with mock.patch.object(config, "CAM_ASSIST", 0):
            hw = SimHardware(SimWorld.load("einfach"))
            self.assertIsNone(SimDrivingRobot(hw).judge_feed)
            self.assertIsNone(hw.camera)

    def test_stage_1_reports_but_drives_exactly_like_stage_0(self):
        """Stufe 1 meldet nur: dieselbe Fahrt (Zeit, Karte, alle Rechenschritte) wie ohne Kamera, ohne Fehlalarm im ungestörten Lauf."""
        results = []
        for assist in (0, 1):
            with mock.patch.object(config, "CAM_ASSIST", assist):
                explorer, hw, calcs = run_sim("einfach", seed=3)
            results.append((explorer.mode, sorted(explorer.maze.visited), hw.clock.t, [c for c in calcs if c[1] != "bewegung_urteil"]))
            if assist:
                self.assertEqual(what(calcs, "bewegung_urteil"), [], "Fehlalarm im ungestörten Lauf")
        self.assertEqual(results[0], results[1])

    def test_stuck_on_the_way_is_reported_stage_1_and_stage_2_retreats_earlier(self):
        window = [(6.0, 7.5)]                                # die Ketten laufen, der Roboter steht (Fehlerinjektion)
        with mock.patch.object(config, "CAM_ASSIST", 1):
            ex1, hw1, calcs1 = run_sim(stuck=window)
        verdicts = [v["zustand"] for _, v in what(calcs1, "bewegung_urteil")]
        self.assertIn("festgefahren", verdicts)
        self.assertEqual(what(calcs1, "kamera_festgefahren"), [])        # Stufe 1 handelt nicht
        with mock.patch.object(config, "CAM_ASSIST", 2):
            ex2, hw2, calcs2 = run_sim(stuck=window)
        reaction = what(calcs2, "kamera_festgefahren")
        self.assertTrue(reaction)
        self.assertEqual(ex2.mode, "fertig")
        t_cam = reaction[0][0]
        retreats = [t for t, v in what(calcs2, "rueckzug") if t >= t_cam]
        self.assertTrue(retreats and retreats[0] - t_cam < 0.5)        # derselbe Rückzug, gleich nach der Meldung
        self.assertGreaterEqual(len(ex2.maze.visited), len(ex1.maze.visited))


class RecordReplayTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.path = Path(self.dir.name) / "lauf.jsonl.gz"

    def tearDown(self):
        self.dir.cleanup()

    def replay(self, assist, stuck=None, replay_assist=None):
        with mock.patch.object(config, "CAM_ASSIST", assist):
            run_sim(stuck=stuck, path=self.path)
        records, complete = read_run(self.path)
        self.assertTrue(complete)
        with mock.patch.object(config, "CAM_ASSIST", assist if replay_assist is None else replay_assist):
            return records, replay_run(records)

    def test_stage_1_round_trip_is_identical(self):
        records, (same, report) = self.replay(1, stuck=[(6.0, 7.5)])
        self.assertTrue(records[0]["vision"])
        self.assertTrue(any(r.get("src") == "vision.poll" for r in records))
        self.assertTrue(any(r.get("what") == "bewegung_urteil" for r in records))
        self.assertTrue(same, report)

    def test_stage_2_round_trip_is_identical(self):
        records, (same, report) = self.replay(2, stuck=[(6.0, 7.5)])
        self.assertTrue(any(r.get("what") == "kamera_festgefahren" for r in records))
        self.assertTrue(same, report)

    def test_recording_without_camera_replays_even_if_the_setting_is_on_now(self):
        """Ältere Aufzeichnungen (ohne Kamera, ohne `vision` im Kopf) rechnen sich nach, auch wenn CAM_ASSIST inzwischen an ist."""
        records, (same, report) = self.replay(0, replay_assist=2)
        self.assertFalse(records[0].get("vision"))
        self.assertFalse(any(r.get("src") == "vision.poll" for r in records))
        self.assertTrue(same, report)


if __name__ == "__main__":
    unittest.main()
