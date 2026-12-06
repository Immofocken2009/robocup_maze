"""Kamera vorne in einem eigenen Prozess: nimmt Bilder auf, wertet sie aus, kodiert sie für die Webseite und schreibt im Lauf die
Rohbilder (logs/<Lauf>.cam). Das Roboterprogramm hält nur einen Aufpasser-Thread (`CameraFeed`), der die Nachrichten weiterreicht, die
Indexzeilen ins Lauf-Log schreibt und den Prozess neu startet, wenn er abstürzt oder hängt. So kann die Kamera die Fahrschleife weder
über das GIL verzögern noch mit einem Absturz (libcamera, Speicher) mitreißen.

Die Quelle (`PiCameraSource`, Bibliothek picamera2) ist austauschbar, damit Tests ohne Kamera laufen; sie wird im Kindprozess angelegt
und muss sich deshalb übertragen lassen (Klasse oder Funktion auf Modulebene, functools.partial). Ohne picamera2 oder ohne Kamera läuft
der Roboter normal weiter (Warnung in `warning`).
"""
import base64
import collections
import io
import logging
import multiprocessing
import queue
import signal
import threading
import time

import config
from vision.analysis import Analyzer, gray_of
from vision.egomotion import probe as ego_probe
from vision.recording import CamRecorder, cam_path, free_mb

log = logging.getLogger("vision")


def record_settings():
    """(Größe, Bilder/s, JPEG-Qualität) der Aufzeichnung laut config.CAM_RECORD_MODE, None bei „aus“."""
    mode = config.CAM_RECORD_MODE
    if mode == "debug":
        return tuple(config.CAM_DEBUG_SIZE), config.CAM_DEBUG_FPS, config.CAM_DEBUG_QUALITY
    if mode == "normal":
        return tuple(config.CAM_SIZE), config.CAM_REC_FPS, config.CAM_REC_QUALITY
    return None


class PiCameraSource:
    """Bilder von der Kamera am CSI-Anschluss (picamera2). `capture()` liefert (klein, groß): klein = RGB-Feld in CAM_SIZE für die
    Auswertung, groß = RGB-Feld in Aufzeichnungsgröße, nur wenn verlangt (sonst None)."""

    def __init__(self, size=None, fps=None):
        from libcamera import Transform
        from picamera2 import Picamera2         # fehlt die Bibliothek, schlägt es hier fehl (ImportError)
        size = tuple(size or config.CAM_SIZE)
        rec = record_settings()
        big = rec[0] if rec and tuple(rec[0]) != size else None
        self.cam = Picamera2()
        controls = {"FrameRate": float(fps or config.CAM_FPS)}
        transform = Transform(hflip=True, vflip=True) if config.CAM_ROTATE_180 else Transform()
        # "BGR888" legt die Bytes je Pixel als [R, G, B] ab (picamera2 benennt die Formate nach der Speicherordnung)
        if big:     # zwei Ströme: klein für die Auswertung (vom ISP geliefert, fast gratis), groß nur für die Aufzeichnung
            cfg = self.cam.create_video_configuration(main={"size": big, "format": "BGR888"},
                                                      lores={"size": size, "format": "BGR888"}, controls=controls,
                                                      transform=transform)
        else:
            cfg = self.cam.create_video_configuration(main={"size": size, "format": "BGR888"}, controls=controls,
                                                      transform=transform)
        self.two_streams = bool(big)
        self.cam.configure(cfg)
        self.cam.start()

    def capture(self, full: bool = False):
        if not self.two_streams:
            small = self.cam.capture_array("main")
            return small, (small if full else None)
        request = self.cam.capture_request()
        try:
            small = request.make_array("lores")
            return small, (request.make_array("main") if full else None)
        finally:
            request.release()

    def close(self):
        try:
            self.cam.stop()
        finally:
            self.cam.close()


def encode_jpeg(rgb, quality: int) -> bytes:
    from PIL import Image
    buf = io.BytesIO()
    Image.fromarray(rgb).save(buf, "JPEG", quality=quality)
    return buf.getvalue()


class _RecProxy:
    """Im Kindprozess an Stelle des Lauf-Logs: Zeit wie `Recorder.now()` (gleiche Uhr, CLOCK_MONOTONIC gilt für alle Prozesse),
    Einträge gehen an das Roboterprogramm, das sie ins Lauf-Log schreibt."""

    def __init__(self, t0: float, send):
        self.t0 = t0
        self.send = send

    def now(self) -> float:
        return round(time.monotonic() - self.t0, 4)

    def write(self, kind: str, **values):
        self.send("index", values, block=True)


class _QueueLog(logging.Handler):
    """Meldungen des Kindprozesses an das Roboterprogramm (dort landen sie in journalctl und im Lauf-Log)."""

    def __init__(self, send):
        super().__init__(logging.INFO)
        self.send = send

    def emit(self, record):
        try:
            self.send("log", (record.levelno, record.name, self.format(record)), block=True)
        except Exception:
            pass


def _child_main(ctrl, out, wanted, source_factory, encode, cam_config: dict):
    """Einstieg des Kamera-Prozesses."""
    for name, value in cam_config.items():      # Einstellungen wie im Roboterprogramm (auch zur Laufzeit geänderte)
        setattr(config, name, value)

    def send(kind, data, block=False):
        try:
            out.put((kind, data), block=block, timeout=1.0 if block else None)
        except queue.Full:
            pass                                # Roboterprogramm liest nicht schnell genug: Anzeige darf verloren gehen

    root = logging.getLogger()
    root.handlers[:] = [_QueueLog(send)]
    root.setLevel(logging.INFO)
    loop = _CameraLoop(source_factory, encode, send, lambda: bool(wanted.value))
    signal.signal(signal.SIGINT, signal.SIG_IGN)            # Strg+C gilt dem Roboterprogramm, das beendet diesen Prozess selbst
    signal.signal(signal.SIGTERM, lambda *_: setattr(loop, "quit", True))     # systemd stoppt alles: Aufzeichnung sauber schließen
    loop.run(ctrl)


class _CameraLoop:
    """Die Bildschleife (läuft im Kindprozess)."""

    def __init__(self, source_factory, encode, send, wanted):
        self.source_factory = source_factory
        self.encode = encode
        self.send = send
        self.wanted = wanted
        self.warning: str | None = None
        self.recorder: CamRecorder | None = None
        self.rec_path = None
        self.rec_interval = 0.0
        self.rec_due = 0.0
        self.frames = 0
        self.quit = False
        self.prev_gray = None                   # (Graubild, Aufnahmezeit) des letzten Bildes für die Bewegungsprobe
        self.parent = multiprocessing.parent_process()

    def control(self, ctrl):
        """Befehle des Roboterprogramms: Aufzeichnung an/aus, beenden."""
        while True:
            try:
                cmd = ctrl.get_nowait()
            except queue.Empty:
                return
            if cmd[0] == "quit":
                self.quit = True
            elif cmd[0] == "record":
                _, path, t0, quality, fps = cmd
                if self.recorder is not None and self.rec_path == path:
                    continue
                self.stop_recording(report=False)
                try:            # anhängen: nach einem Neustart des Prozesses geht dieselbe Datei weiter (Lage `off` stimmt)
                    self.recorder = CamRecorder(path, _RecProxy(t0, self.send), quality, self.encode, append=True)
                except OSError as exc:
                    self.recorder = None
                    log.warning("Kamera-Aufzeichnung aus (%s)", exc)
                    continue
                self.rec_path, self.rec_interval, self.rec_due = path, 1.0 / fps, 0.0
            elif cmd[0] == "stop_record":
                self.stop_recording(report=True)

    def stop_recording(self, report: bool):
        recorder, self.recorder, self.rec_path = self.recorder, None, None
        stats = None
        if recorder is not None:
            recorder.close()
            stats = {"frames": recorder.frames, "dropped": recorder.dropped, "bytes": recorder.bytes}
        if report:
            self.send("rec_done", stats, block=True)

    def rec_info(self) -> dict:
        r = self.recorder
        return {"on": r is not None, "frames": r.frames if r else 0, "dropped": r.dropped if r else 0,
                "warning": r.warning if r else None}

    def status(self, det=None, probe=None):
        self.send("status", {"frames": self.frames, "warning": self.warning, "det": det, "rec": self.rec_info(), "probe": probe})

    def ego_probe(self, small, t_capture: float) -> dict | None:
        """Bewegungsprobe aus dem Bildpaar (letztes und jetziges Bild), nur mit CAM_ASSIST >= 1. Die Zeit zwischen den Bildern ist die der
        Aufnahme (die Schleife läuft im Debug-Modus mit Vollbildern unregelmäßig). Fehler hier dürfen die Bildschleife nicht stören."""
        if config.CAM_ASSIST < 1:
            self.prev_gray = None
            return None
        gray = gray_of(small.astype("float32", copy=False))
        prev, self.prev_gray = self.prev_gray, (gray, t_capture)
        if prev is None or t_capture - prev[1] <= 0:
            return None
        try:
            return ego_probe(prev[0], gray, t_capture, t_capture - prev[1])
        except Exception:                       # noqa: BLE001
            log.exception("Kamera: Bewegungsprobe")
            return None

    def run(self, ctrl):
        analyzer = Analyzer()
        last_sent = 0.0
        fps_t, fps_n, fps = time.monotonic(), 0, 0.0
        source = None
        while not self.quit:
            self.control(ctrl)
            if self.quit or (self.parent is not None and not self.parent.is_alive()):
                break
            try:
                if source is None:
                    source = self.source_factory()
                    self.warning = None
                    log.info("Kamera bereit")
                recorder = self.recorder
                now = time.monotonic()
                want_full = recorder is not None and now >= self.rec_due
                small, full = source.capture(want_full)
                t0 = time.monotonic()
                probe = self.ego_probe(small, t0)
                det = analyzer.analyse(small)
                load_ms = (time.monotonic() - t0) * 1000
                self.frames += 1
                fps_n += 1
                if want_full and full is not None:
                    self.rec_due = now + self.rec_interval
                    recorder.submit(recorder.rec.now(), full, det)
                if t0 - fps_t >= 2.0:
                    fps, fps_t, fps_n = fps_n / (t0 - fps_t), t0, 0
                self.status(det, probe)             # auch Lebenszeichen für den Aufpasser
                if t0 - last_sent >= config.CAM_PUBLISH_S and self.wanted():
                    last_sent = t0
                    jpeg = self.encode(small, config.CAM_JPEG_QUALITY)
                    self.send("msg", {"type": "cam", "id": self.frames, "fps": round(fps, 1), "load_ms": round(load_ms, 1),
                                      "jpeg": base64.b64encode(jpeg).decode("ascii"), "det": det})
            except Exception as exc:
                text = f"{type(exc).__name__}: {exc}"
                if self.warning is None:
                    log.warning("Kamera: %s", text)
                self.warning = f"Kamera nicht verfügbar ({text})"
                _release(source)
                source = None
                self.status()
                end = time.monotonic() + config.CAM_RETRY_S
                while time.monotonic() < end and not self.quit:      # Befehle auch beim Warten annehmen
                    time.sleep(0.05)
                    self.control(ctrl)
        self.stop_recording(report=False)
        _release(source)


def _release(source):
    if source is not None:
        try:
            source.close()
        except Exception:
            log.exception("Kamera schließen")


class CameraFeed:
    """Startet und überwacht den Kamera-Prozess. Meldet Bild und Auswertung an `on_message` (Dict, Typ „cam“); Bild kodieren und
    senden kostet Rechenzeit: nur, wenn `wanted()` wahr ist (Browser verbunden). Im Lauf (`start_recording`) zeichnet der Prozess
    Rohbilder auf (vision/recording.py, config.CAM_RECORD_MODE), die Indexzeilen schreibt dieser Aufpasser ins Lauf-Log.
    Stürzt der Prozess ab oder meldet er sich CAM_HANG_S lang nicht, wird er beendet und nach CAM_RETRY_S neu gestartet."""

    def __init__(self, on_message, wanted=lambda: True, source_factory=PiCameraSource, encode=None):
        self.on_message = on_message
        self.wanted = wanted
        self.source_factory = source_factory
        self.encode = encode or encode_jpeg
        self.warning: str | None = None          # Kamera fehlt (Meldung des Prozesses) oder Prozess neu gestartet
        self.detections: dict | None = None      # letzte Auswertung (später für die Fahrsteuerung)
        self.frames = 0
        self.restarts = 0                        # so oft wurde der Prozess neu gestartet
        self.rec_warning: str | None = None
        self._probes: collections.deque = collections.deque(maxlen=config.CAM_PROBE_MAX)    # Bewegungsproben für `poll` (CAM_ASSIST >= 1)
        self._ctx = multiprocessing.get_context("spawn")    # frischer Interpreter: erbt keine Threads und Sperren des Roboterprogramms
        self._wanted = self._ctx.Value("b", 0, lock=False)
        self._lock = threading.Lock()
        self._proc = None
        self._ctrl = None
        self._out = None
        self._beat = 0.0
        self._rec = None                         # Lauf-Log (hardware.run_log.Recorder), solange aufgezeichnet wird
        self._rec_cmd = None                     # Befehl an den Prozess (wird nach einem Neustart wiederholt)
        self._rec_child = {"on": False, "frames": 0, "dropped": 0, "warning": None}
        self._rec_frames = 0                     # Indexzeilen dieser Aufzeichnung (= geschriebene Bilder, auch über Neustarts)
        self._rec_dropped = 0                    # verworfene Bilder früherer Prozesse dieser Aufzeichnung
        self._rec_done = threading.Event()
        self._ready = threading.Event()
        self._stop = threading.Event()
        self._closing = False
        self._thread: threading.Thread | None = None

    def start(self):
        self._thread = threading.Thread(target=self._supervise, name="camera", daemon=True)
        self._thread.start()

    def poll(self) -> dict | None:
        """Die älteste noch nicht abgeholte Bewegungsprobe (vision/egomotion.py `probe`), jede genau einmal; zu alte (älter als
        CAM_PROBE_MAX_AGE_S, z.B. nach einem Neustart des Prozesses) werden verworfen. None: keine neue Probe."""
        while True:
            try:
                probe = self._probes.popleft()
            except IndexError:
                return None
            if time.monotonic() - probe["ct"] <= config.CAM_PROBE_MAX_AGE_S:
                return probe

    def wait_ready(self, timeout: float) -> bool:
        """Warten, bis das erste Bild ausgewertet ist (für Tests und Werkzeuge)."""
        return self._ready.wait(timeout)

    def close(self):
        self._closing = True                     # ab jetzt keinen neuen Prozess mehr starten
        self.stop_recording()
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=5)
        self._end_process()

    # --- Aufzeichnung (nur im Lauf) -------------------------------------------------

    def start_recording(self, rec):
        """Mit dem Lauf-Log `rec` (hardware.run_log.Recorder, nach `start_run`) mitschreiben."""
        self.stop_recording()
        settings = record_settings()
        self.rec_warning = None
        if settings is None or rec.log is None:
            return
        size, fps, quality = settings
        path = cam_path(rec.log.path)
        try:
            if free_mb(path) < config.CAM_REC_MIN_FREE_MB:
                self.rec_warning = f"Kamera-Aufzeichnung aus: nur {free_mb(path):.0f} MB frei"
                log.warning(self.rec_warning)
                return
        except OSError as exc:
            self.rec_warning = f"Kamera-Aufzeichnung aus ({exc})"
            log.warning(self.rec_warning)
            return
        with self._lock:
            self._rec = rec
            self._rec_frames = self._rec_dropped = 0
            self._rec_cmd = ("record", path, time.monotonic() - rec.now(), quality, fps)
            self._send(self._rec_cmd)
        log.info("Kamera-Aufzeichnung: %s (%dx%d, %.1f Bilder/s)", path.name, size[0], size[1], fps)

    def stop_recording(self) -> dict | None:
        """Aufzeichnung beenden; wartet, bis der Prozess alle Bilder geschrieben und ihre Indexzeilen geschickt hat (danach darf das
        Lauf-Log schließen). Ergebnis: Zähler der Aufzeichnung (None, wenn keine lief)."""
        with self._lock:
            if self._rec_cmd is None:
                return None
            self._rec_cmd = None
            self._rec_done.clear()
            alive = self._send(("stop_record",))
        if alive and not self._rec_done.wait(20.0):
            log.warning("Kamera-Aufzeichnung: Prozess meldet das Ende nicht")
        with self._lock:
            self._rec = None
            info = self.recording_info()
            self._rec_child = {"on": False, "frames": 0, "dropped": 0, "warning": None}
        log.info("Kamera-Aufzeichnung beendet: %d Bilder, %d verworfen", info["frames"], info["dropped"])
        return info

    def warnings(self) -> list[str]:
        """Meldungen für die Webseite: Kamera fehlt, Prozess neu gestartet, Aufzeichnung aus oder gestoppt."""
        return [w for w in (self.warning, self.rec_warning, self._rec_child.get("warning")) if w]

    def recording_info(self) -> dict:
        c = self._rec_child
        return {"on": self._rec_cmd is not None and bool(c["on"]),
                "frames": self._rec_frames, "dropped": self._rec_dropped + c["dropped"],
                "mode": config.CAM_RECORD_MODE}

    # --- Prozess --------------------------------------------------------------------

    def _send(self, cmd) -> bool:
        """Befehl an den laufenden Prozess (unter self._lock aufrufen). False, wenn keiner läuft (dann gilt _rec_cmd beim Start)."""
        if self._proc is None or not self._proc.is_alive():
            return False
        try:
            self._ctrl.put(cmd)
            return True
        except (OSError, ValueError):
            return False

    def _start_process(self):
        cam_config = {name: getattr(config, name) for name in dir(config) if name.startswith("CAM_")}
        with self._lock:
            self._ctrl, self._out = self._ctx.Queue(), self._ctx.Queue(maxsize=200)   # je Prozess neu: ein getöteter
            # Prozess kann eine Warteschlange kaputt hinterlassen
            self._proc = self._ctx.Process(target=_child_main, name="camera", daemon=True,
                                           args=(self._ctrl, self._out, self._wanted, self.source_factory, self.encode, cam_config))
            self._proc.start()
            self._beat = time.monotonic() + config.CAM_START_S     # Interpreter und Bibliotheken laden dauert
            if self._rec_cmd is not None:
                self._ctrl.put(self._rec_cmd)

    def _end_process(self, kill: bool = False):
        with self._lock:
            proc, self._proc = self._proc, None
        if proc is None:
            return
        if not kill and proc.is_alive():
            try:
                self._ctrl.put(("quit",))
            except (OSError, ValueError):
                pass
            proc.join(3.0)
        if proc.is_alive():
            proc.terminate()
            proc.join(1.0)
        if proc.is_alive():
            proc.kill()
            proc.join(1.0)
        for q in (self._ctrl, self._out):
            try:
                q.cancel_join_thread()
                q.close()
            except Exception:
                pass

    def _died(self, text: str):
        """Prozess abgestürzt oder hängt: aufräumen, Zähler der Aufzeichnung merken, nach CAM_RETRY_S neu starten."""
        self.restarts += 1
        self.warning = f"Kamera-Prozess {text}, wird neu gestartet"
        log.warning(self.warning)
        self._end_process(kill=True)
        with self._lock:
            self._rec_dropped += self._rec_child["dropped"]
            self._rec_child = {"on": False, "frames": 0, "dropped": 0, "warning": None}
            if self._rec_cmd is None:
                self._rec_done.set()             # wartet jemand auf das Ende der Aufzeichnung: es kommt nicht mehr
        if not self._closing:
            self._stop.wait(config.CAM_RETRY_S)

    def _supervise(self):
        while not self._stop.is_set():
            try:
                if self._proc is None:
                    if self._closing:
                        self._stop.wait(0.1)
                        continue
                    self._start_process()
                elif not self._proc.is_alive():
                    self._died(f"beendet (Code {self._proc.exitcode})")
                    continue
                try:
                    self._wanted.value = 1 if self.wanted() else 0
                except Exception:
                    self._wanted.value = 0
                try:
                    kind, data = self._out.get(timeout=0.1)
                except queue.Empty:
                    if time.monotonic() - self._beat > config.CAM_HANG_S:
                        self._died(f"antwortet seit {config.CAM_HANG_S:g} s nicht")
                    continue
                self._beat = time.monotonic()
                self._handle(kind, data)
            except Exception:
                log.exception("Kamera-Aufpasser")       # nie den Thread verlieren
                self._stop.wait(1.0)

    def _handle(self, kind, data):
        if kind == "status":
            self.frames = data["frames"]
            if data["det"] is not None:
                self.detections = data["det"]
                self._ready.set()
            if data.get("probe") is not None:
                self._probes.append(data["probe"])
            self.warning = data["warning"]      # auch die Meldung „neu gestartet“ verschwindet, sobald die Kamera wieder liefert
            with self._lock:
                if self._rec_cmd is not None:
                    self._rec_child = data["rec"]
        elif kind == "msg":
            data["rec"] = self.recording_info()
            self.on_message(data)
        elif kind == "index":
            rec = self._rec
            if rec is not None:
                self._rec_frames += 1
                rec.write("cam", **data)
        elif kind == "log":
            level, name, text = data
            logging.getLogger(name).log(level, text)
        elif kind == "rec_done":
            if data:
                with self._lock:
                    self._rec_child = {"on": False, "frames": data["frames"], "dropped": data["dropped"],
                                       "warning": self._rec_child.get("warning")}
            self._rec_done.set()
