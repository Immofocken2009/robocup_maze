"""Tests der Kameraauswertung (vision/analysis.py) und der Bildschleife (vision/camera.py), ohne Kamera."""
import os
import threading
import time
import unittest
from functools import partial
from unittest import mock

try:
    import numpy as np
except ImportError:             # ohne numpy (z.B. Rechner ohne die Kamerapakete) gibt es nichts zu testen
    np = None

import config

if np is not None:
    from vision.analysis import Analyzer
    from vision.camera import CameraFeed

W, H = 320, 240


def image(fn) -> "np.ndarray":
    """RGB-Bild aus einer Helligkeitsfunktion fn(y, x) -> 0..255 (Felder)."""
    y, x = np.mgrid[0:H, 0:W]
    g = fn(y, x).astype(np.uint8)
    return np.stack([g, g, g], axis=-1)


@unittest.skipIf(np is None, "numpy fehlt")
class AnalysisTest(unittest.TestCase):
    def test_dark_image_skips_edges(self):
        det = Analyzer().analyse(image(lambda y, x: np.full_like(x, 5)))
        self.assertTrue(det["dark"])
        self.assertEqual(det["vertical_edges"], [])
        self.assertEqual(det["lines"], [])

    def test_flat_image_has_no_edges(self):
        det = Analyzer().analyse(image(lambda y, x: np.full_like(x, 150)))
        self.assertFalse(det["dark"])
        self.assertEqual(det["vertical_edges"], [])
        self.assertEqual(det["lines"], [])

    def test_vertical_edge_found_with_bearing(self):
        det = Analyzer().analyse(image(lambda y, x: np.where(x < 240, 200, 90)))   # Kante rechts von der Mitte
        edges = det["vertical_edges"]
        self.assertEqual(len(edges), 1)
        self.assertAlmostEqual(edges[0]["x"], 240, delta=3)
        self.assertGreater(edges[0]["bearing"], 10)          # rechts der Fahrtrichtung
        self.assertEqual(det["lines"], [])                   # keine waagerechte Kante

    def test_slanted_edge_found(self):
        # Kante, die unten weiter rechts liegt: x = 150 + 0.2 * y
        det = Analyzer().analyse(image(lambda y, x: np.where(x < 150 + 0.2 * y, 200, 90)))
        edges = det["vertical_edges"]
        self.assertEqual(len(edges), 1)
        self.assertAlmostEqual(edges[0]["slope"], 0.2, delta=0.04)
        self.assertAlmostEqual(edges[0]["x"] + edges[0]["slope"] * (120 - 0.35 * 240), 150 + 0.2 * 120, delta=4)

    def test_blurry_image_gets_no_lines(self):
        # weicher Verlauf statt scharfer Kante: Laplace-Varianz weit unter der Grenze
        det = Analyzer().analyse(image(lambda y, x: 90 + 110 * np.clip((x - 200) / 80.0, 0, 1)))
        self.assertTrue(det["blurry"])
        self.assertEqual((det["vertical_edges"], det["lines"]), ([], []))

    def test_detections_are_json_serializable(self):
        """Die Auswertung geht als JSON an die Webseite und ins Lauf-Log: keine numpy-Zahlen im Ergebnis."""
        import json
        for fn in (lambda y, x: np.where(x < 240, 200, 90), lambda y, x: np.where(y < 100 + 0.3 * x, 210, 90),
                   lambda y, x: np.full_like(x, 150)):
            json.dumps(Analyzer().analyse(image(fn)))

    def test_horizontal_boundary_is_a_flat_line(self):
        det = Analyzer().analyse(image(lambda y, x: np.where(y < 150, 210, 90)))
        self.assertEqual(det["vertical_edges"], [])
        self.assertEqual(len(det["lines"]), 1)
        line = det["lines"][0]
        self.assertAlmostEqual(line["angle"], 0.0, delta=1.0)
        self.assertAlmostEqual(line["y0"], 150, delta=3)

    def test_slanted_boundary_angle(self):
        det = Analyzer().analyse(image(lambda y, x: np.where(y < 100 + 0.3 * x, 210, 90)))
        self.assertEqual(len(det["lines"]), 1)
        self.assertAlmostEqual(det["lines"][0]["angle"], 16.7, delta=2.0)     # atan(0.3)

    def test_motion_between_frames(self):
        analyzer = Analyzer()
        base = image(lambda y, x: (x * 3 + y) % 200 + 20)
        self.assertEqual(analyzer.analyse(base)["motion"], 0.0)
        same = analyzer.analyse(base)
        self.assertEqual(same["motion"], 0.0)
        self.assertFalse(same["moving"])
        moved = analyzer.analyse(np.roll(base, 12, axis=1))
        self.assertTrue(moved["moving"])

    def test_patch_color(self):
        rgb = np.zeros((H, W, 3), np.uint8)
        rgb[..., 0], rgb[..., 1], rgb[..., 2] = 200, 100, 50
        det = Analyzer().analyse(rgb)
        self.assertEqual(det["patch"]["rgb"], [200, 100, 50])
        self.assertTrue(0 <= det["patch"]["x0"] < det["patch"]["x1"] <= W)


def edge_frame():
    return image(lambda y, x: np.where(x < 240, 200, 90))


def flat_frame():
    return image(lambda y, x: np.full_like(x, 150))


class FakeSource:
    """Kamera-Nachbau. Läuft im Kamera-Prozess: wird dort aus übertragbaren Angaben gebaut (functools.partial)."""

    def __init__(self, make_frame=edge_frame, count=50, interval: float = 1 / config.CAM_FPS, crash_once=None, hang=False):
        """interval: so lange je Bild warten (die echte Kamera liefert im Takt CAM_FPS). crash_once: Pfad einer Merkdatei; fehlt sie,
        legt das erste Bild sie an und beendet den Prozess hart (Absturz). hang: das erste Bild kommt nie."""
        self.frame = make_frame()
        self.left = count
        self.interval = interval
        self.crash_once = crash_once
        self.hang = hang

    def capture(self, full=False):
        if self.crash_once and not os.path.exists(self.crash_once):
            open(self.crash_once, "w").close()
            os._exit(3)
        if self.hang:
            time.sleep(3600)
        if self.left <= 0:
            raise RuntimeError("keine Bilder mehr")
        self.left -= 1
        time.sleep(self.interval)
        return self.frame, (self.frame if full else None)

    def close(self):
        pass


def broken_source():
    raise ImportError("No module named 'picamera2'")


def fake_jpeg(rgb, quality):
    return b"JPEG%d" % rgb.shape[1]         # kein echtes JPEG nötig: Bytes zählen


class Inbox:
    """Nachrichten des Aufpassers sammeln (läuft in dessen Thread)."""

    def __init__(self):
        self.messages = []
        self.got = threading.Event()

    def __call__(self, msg):
        self.messages.append(msg)
        self.got.set()


@unittest.skipIf(np is None, "numpy fehlt")
class CameraFeedTest(unittest.TestCase):
    """Die Kamera läuft in einem eigenen Prozess (seit 2026-12-02)."""

    def run_feed(self, source_factory, wanted=lambda: True, wait=10.0, until=None):
        inbox = Inbox()
        feed = CameraFeed(inbox, wanted=wanted, source_factory=source_factory)
        feed.start()
        self.addCleanup(feed.close)
        done = until or (lambda f, i: i.messages)
        deadline = time.monotonic() + wait
        while time.monotonic() < deadline and not done(feed, inbox):
            time.sleep(0.02)
        feed.close()
        return feed, inbox.messages

    def test_sends_message_with_detections(self):
        try:
            import PIL  # noqa: F401
        except ImportError:
            self.skipTest("PIL fehlt")
        feed, messages = self.run_feed(partial(FakeSource, edge_frame, 200))
        self.assertTrue(messages)
        m = messages[0]
        self.assertEqual(m["type"], "cam")
        self.assertTrue(m["jpeg"])
        self.assertEqual(len(m["det"]["vertical_edges"]), 1)
        self.assertIn("rec", m)
        self.assertIsNone(feed.warning)

    def test_no_message_when_nobody_listens(self):
        feed, messages = self.run_feed(partial(FakeSource, flat_frame, 200), wanted=lambda: False,
                                       until=lambda f, i: f.detections is not None)
        self.assertEqual(messages, [])
        self.assertIsNotNone(feed.detections)       # ausgewertet wird trotzdem (für die Fahrsteuerung später)

    def test_missing_camera_gives_warning_not_crash(self):
        feed, messages = self.run_feed(broken_source, until=lambda f, i: f.warning)
        self.assertEqual(messages, [])
        self.assertIn("Kamera nicht verfügbar", feed.warning)
        self.assertIn("picamera2", feed.warning)

    def test_crashed_process_is_restarted(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d, mock.patch.object(config, "CAM_RETRY_S", 0.1):
            mark = os.path.join(d, "abgestürzt")
            feed, messages = self.run_feed(partial(FakeSource, edge_frame, 200, crash_once=mark), wanted=lambda: False, wait=30.0,
                                           until=lambda f, i: f.detections is not None)
        self.assertEqual(feed.restarts, 1)
        self.assertIsNotNone(feed.detections)       # der neue Prozess liefert wieder
        self.assertIsNone(feed.warning)

    def test_hanging_process_is_restarted(self):
        with mock.patch.object(config, "CAM_HANG_S", 0.5), mock.patch.object(config, "CAM_START_S", 0.0), \
                mock.patch.object(config, "CAM_RETRY_S", 30.0):
            feed, _ = self.run_feed(partial(FakeSource, edge_frame, 200, hang=True), wanted=lambda: False, wait=30.0,
                                    until=lambda f, i: f.restarts)
        self.assertGreaterEqual(feed.restarts, 1)
        self.assertIn("antwortet seit", feed.warning)


class FakeRec:
    """Nachbau von hardware.run_log.Recorder für die Kamera-Aufzeichnung."""

    def __init__(self, path):
        from types import SimpleNamespace
        self.log = SimpleNamespace(path=path)
        self.records = []

    def write(self, kind, **values):
        self.records.append({"k": kind, **values})

    def now(self):
        return round(time.monotonic(), 4)


@unittest.skipIf(np is None, "numpy fehlt")
class RecordingTest(unittest.TestCase):
    def setUp(self):
        import tempfile
        from pathlib import Path
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.path = Path(self.dir.name) / "2026-01-01_10-00-00.jsonl.gz"

    def record(self, mode, fps, wait=0.6, source=None):
        """Aufzeichnung starten, sobald die Kamera liefert, `wait` s laufen lassen, beenden."""
        with mock.patch.object(config, "CAM_RECORD_MODE", mode), mock.patch.object(config, "CAM_DEBUG_FPS", fps), \
                mock.patch.object(config, "CAM_REC_FPS", fps):
            feed = CameraFeed(lambda m: None, wanted=lambda: False, source_factory=source or partial(FakeSource, edge_frame, 10 ** 6),
                              encode=fake_jpeg)
            self.addCleanup(feed.close)
            rec = FakeRec(self.path)
            feed.start()
            self.assertTrue(feed.wait_ready(20.0))
            feed.start_recording(rec)
            time.sleep(wait)
            info = feed.recording_info()
            after = feed.stop_recording() or feed.recording_info()
            feed.close()
        return feed, rec, info, after

    def check_file(self, cams):
        data = (self.path.parent / "2026-01-01_10-00-00.cam").read_bytes()
        offset = 0
        for r in cams:
            self.assertEqual(r["off"], offset)
            self.assertEqual(data[r["off"]:r["off"] + r["len"]], b"JPEG320")
            self.assertEqual((r["w"], r["h"]), (W, H))
            self.assertIn("vertical_edges", r["det"])
            offset += r["len"]
        self.assertEqual(len(data), offset)

    def test_cam_path(self):
        from vision.recording import cam_path
        self.assertEqual(cam_path(self.path).name, "2026-01-01_10-00-00.cam")

    def test_records_index_lines_and_file(self):
        feed, rec, info, after = self.record("normal", 20.0)
        self.assertTrue(info["on"])
        cams = [r for r in rec.records if r["k"] == "cam"]
        self.assertGreaterEqual(len(cams), 3)
        self.check_file(cams)                       # nach stop_recording sind alle Indexzeilen da
        self.assertFalse(after["on"])
        self.assertEqual(after["frames"], len(cams))

    def test_rate_is_limited(self):
        _, rec, _, _ = self.record("normal", 5.0, wait=1.1)
        cams = [r for r in rec.records if r["k"] == "cam"]
        self.assertTrue(3 <= len(cams) <= 8, len(cams))

    def test_mode_off_records_nothing(self):
        _, rec, info, _ = self.record("aus", 5.0, wait=0.3)
        self.assertFalse(info["on"])
        self.assertEqual(rec.records, [])
        self.assertFalse(list(self.path.parent.glob("*.cam")))

    def test_low_disk_space_disables_recording(self):
        import vision.camera as cam
        with mock.patch.object(cam, "free_mb", lambda path: 10.0):
            feed, rec, info, _ = self.record("normal", 5.0, wait=0.3)
        self.assertFalse(info["on"])
        self.assertIn("MB frei", feed.rec_warning)

    def test_recording_goes_on_after_crash(self):
        """Stürzt der Kamera-Prozess im Lauf ab, hängt der neue Prozess an dieselbe Datei an (Lage `off` stimmt weiter)."""
        crash_after = self.path.parent / "crash_after"
        with mock.patch.object(config, "CAM_RETRY_S", 0.1):
            feed, rec, _, after = self.record("normal", 20.0, wait=6.0,
                                              source=partial(CrashLaterSource, str(crash_after)))
        cams = [r for r in rec.records if r["k"] == "cam"]
        self.assertEqual(feed.restarts, 1)
        data = (self.path.parent / "2026-01-01_10-00-00.cam").read_bytes()
        for a, b in zip(cams, cams[1:]):
            self.assertGreaterEqual(b["off"], a["off"] + a["len"])      # nichts überschrieben (der Absturz kann ein halbes Bild hinterlassen)
        for r in cams:
            self.assertEqual(data[r["off"]:r["off"] + r["len"]], b"JPEG320")
        self.assertGreater(len(cams), 15)                               # vor und nach dem Absturz
        self.assertEqual(after["frames"], len(cams))


class CrashLaterSource(FakeSource):
    """Stürzt einmal ab, nachdem 15 Bilder geliefert sind (Merkdatei verhindert den zweiten Absturz)."""

    def __init__(self, mark):
        super().__init__(edge_frame, 10 ** 6)
        self.mark = mark
        self.n = 0

    def capture(self, full=False):
        self.n += 1
        if self.n > 15 and not os.path.exists(self.mark):
            open(self.mark, "w").close()
            os._exit(3)
        return super().capture(full)


@unittest.skipIf(np is None, "numpy fehlt")
class CamReviewTest(unittest.TestCase):
    """tools/cam_review.py auf einer kleinen künstlichen Aufzeichnung."""

    def setUp(self):
        import gzip
        import json
        import tempfile
        from pathlib import Path
        try:
            from PIL import Image
        except ImportError:
            self.skipTest("PIL fehlt")
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.path = Path(self.dir.name) / "2026-01-01_10-00-00.jsonl.gz"
        det = {"w": W, "h": H, "brightness": 120.0, "dark": False, "motion": 1.0, "moving": False,
               "vertical_edges": [{"x": 200, "y0": 40, "y1": 200, "share": .5, "bearing": 8.0}],
               "lines": [{"x0": 20, "y0": 150, "x1": 300, "y1": 160, "n": 30, "angle": 2.0}], "patch": {}}
        records = [{"k": "head", "t": 0.0}]
        blob = b""
        import io
        for i in range(6):
            buf = io.BytesIO()
            Image.new("RGB", (640, 480), (40 * i, 100, 100)).save(buf, "JPEG")
            jpeg = buf.getvalue()
            records.append({"k": "cam", "t": i + .1, "ct": float(i), "off": len(blob), "len": len(jpeg), "w": 640, "h": 480, "det": det})
            blob += jpeg
        records.append({"k": "state", "t": 0.5, "msg": {"action": "fährt"}})
        records.append({"k": "calc", "t": 3.2, "what": "rutscht"})
        records.append({"k": "end", "t": 6.0})
        with gzip.open(self.path, "wt", encoding="utf-8") as f:
            f.write("".join(json.dumps(r) + "\n" for r in records))
        (Path(self.dir.name) / "2026-01-01_10-00-00.cam").write_bytes(blob)

    def test_stats_lists_frames_and_events(self):
        from tools.cam_review import Run, stats
        text = stats(Run(self.path))
        self.assertEqual(text.count("fährt"), 5)       # das erste Bild kommt vor dem ersten Zustand
        self.assertIn("3.2s rutscht", text)

    def test_sheet_with_events_contains_event_frame(self):
        from PIL import Image
        from tools.cam_review import Run, pick, sheet
        from pathlib import Path
        run = Run(self.path)
        picked = pick(run, 4, events=True)
        self.assertEqual([round(f["ct"]) for f, _ in picked], [3])
        out = sheet(run, 4, 2, False, Path(self.dir.name) / "s.jpg")
        self.assertEqual(Image.open(out).size, (800, 600))      # 4 Bilder, 2 Spalten, 400 x 300

    def test_frame_extracts_jpeg(self):
        from PIL import Image
        from tools.cam_review import Run
        run = Run(self.path)
        self.assertEqual(run.image(run.frame_near(2.2)).size, (640, 480))


if __name__ == "__main__":
    unittest.main()
