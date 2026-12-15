"""Echter Roboter: setzt navigation/robot_interface.py mit der Hardware um.

- Geradeaus: PD-Regler an den Seitenwänden, ohne Wand Encoder-Gleichlauf.
- Kachelende nach dem Abstand vorne (zwischen den Messungen mit Encoder weitergerechnet),
  ohne Wand in Reichweite nach Encoder-Strecke.
- Drehen über Encoder, kein Ausrichten an Wänden (Ketten drehen dort durch). Stattdessen am
  Kachelende um den Schrägstand geradedrehen, der beim Fahren aus den Seitenwänden geschätzt wurde.
- Schwarz/Rot erkennt der Farbsensor vor der Kachelmitte: anhalten, zurück.

Rechenhilfen: Lenkung/Schrägstand in hardware/steering.py, Haltepunkt/Stillstand/Zentrieren in hardware/drive_math.py.

Taster (main.py) unterbrechen jede Aktion über interrupt(): K2 -> RunStopped, K3 -> LackOfProgress.
"""
import math
import statistics
import time
from collections import Counter, deque
from collections.abc import Callable
from itertools import cycle

# Die verschobenen Namen bleiben aus hardware.robot importierbar (bestehender Code, Tests).
import config
from hardware import obstacle
from hardware.color_sensor import COLOR_TO_TILE, ColorSensor
from hardware.drive_math import (EchoWatch, StallWatch, arrival_fix, arrival_target, centering_plan, off_grid, stop_distance,  # noqa: F401
                                 stop_distance_back, stop_median)
from hardware.gyro import GAP
from hardware.motors import Motors
from hardware.steering import STEER_TEXT, HeadingEstimate, Steering, _clamp, fit_slope  # noqa: F401
from hardware.ultrasonic import NAMES, Ultrasonic
from hardware.vision_link import JudgeFeed
from navigation.maze_map import TileType
from navigation.robot_interface import MoveResult, MoveStatus, RobotInterface

LOOP_S = 0.01   # Takt der Regelschleifen
FLOOR_READINGS = 3  # Boden im Stand: so viele frische Messungen, die häufigste Farbe gewinnt

FLOOR_NAMES = {TileType.NORMAL: "Weiß", TileType.BLACK: "Schwarz", TileType.BLUE: "Blau",
               TileType.SILVER: "Silber", TileType.RED: "Rot"}


class RunStopped(Exception):
    """K2: Lauf abbrechen."""


class LackOfProgress(Exception):
    """K3: Lack of Progress, der Roboter wird umgesetzt."""


class TimeUp(Exception):
    """Die 8 Minuten sind abgelaufen."""


class _HoldClock:
    """Uhr für den Stillstandswächter: ohne die Zeit, in der der Fahrcode auf Hardware gewartet hat (BrickPi3 antwortete nicht),
    sonst gälte die Wartezeit als stehende Ketten. Ruft die Roboter-Uhr genauso oft auf wie vorher (Nachrechnen bleibt 1:1)."""

    def __init__(self, robot: "RealRobot"):
        self.robot = robot

    def monotonic(self) -> float:
        return self.robot.clock.monotonic() - self.robot._held_s


class RealRobot(RobotInterface):
    def __init__(self, motors: Motors, ultrasonic: Ultrasonic, color: ColorSensor,
                 on_change: Callable[[], None] | None = None, clock=time, settings_file=None, gyro=None, vision=None):
        self.motors = motors
        self.us = ultrasonic
        self.color = color
        self.gyro = gyro        # hardware/gyro.py oder None (ohne Gyro: Drehen nach Encoder, Schrägstand aus den Seitenwänden)
        # Kamera als Bewegungssinn (CAM_ASSIST, hardware/vision_link.py): vision = VisionLink oder None (dann ändert sich nichts am Fahren und
        # es gibt keine zusätzlichen aufgezeichneten Aufrufe)
        self.judge_feed = JudgeFeed(vision) if vision is not None else None
        self._cam_state = "ok"          # letztes Urteil des Prüfers (für die Spur und den Rückzug früher)
        self._cmd_dps: tuple[float, float] | None = None    # letzter Motorbefehl (links, rechts), None = stromlos
        self.on_change = on_change or (lambda: None)   # nach jeder Änderung (Anzeige, wird gedrosselt)
        self.trace = lambda what, **values: None        # jeder Rechenschritt (Aufzeichnung, hardware/run_log.py)
        self.clock = clock      # monotonic() und sleep(); die Simulation gibt ihre Sim-Uhr hinein
        self.settings_file = settings_file      # Einstellungen der Webseite; None = nur die Werte aus config.py
        self._defaults = {name: getattr(config, name) for name in config.STEER_SETTINGS}

        self._interrupt: str | None = None
        self.started_at: float | None = None
        self.calibration_s = config.CALIBRATION_TIME_S
        # für die Anzeige
        self.action = "bereit"
        self.detail = ""
        self.motion: dict | None = None     # {"forward_cm": x} oder {"turn_deg": x}, seit Aktionsbeginn
        self.walls: dict[str, bool | None] | None = None   # zuletzt erkannte Wände (None = Sensor ausgefallen, unbekannt)
        self.floor: TileType | None = None          # zuletzt erkannter Boden
        self._wall_values = None    # letzte Wandmessung, solange der Roboter seither nicht gefahren oder gedreht ist
        self.blind_streak = 0       # Wandmessungen hintereinander, bei denen alle drei Sensoren kein Echo hatten
        self.echo_watch = EchoWatch()   # einzelner Ultraschallsensor ausgefallen (lange kein Echo): seine Seite gilt in read_walls als unbekannt
        self._polling = False       # poll_sensors misst gerade (nur Anzeige, nicht aufgezeichnet: zählt nicht für den EchoWatch)
        self._watch_echoes()
        self._held_s = 0.0          # so lange hat der Fahrcode insgesamt auf Hardware gewartet (zählt nicht als Stillstand)
        self._stall_clock = _HoldClock(self)
        self.encoders = (0.0, 0.0)
        self.corridor_cm = config.CORRIDOR_CM   # gemessene Gangbreite, bleibt über die Fahrten erhalten
        # Freier Raum hinter dem Roboter (cm) fürs Zurücksetzen; kein Sensor hinten: nach einer Fahrt = gefahrene Strecke
        # (er kam von dort), nach einer Drehung None = unbekannt, nach Rückwärtsfahren um x cm entsprechend weniger
        self.rear_free_cm: float | None = None
        # Freier Raum vor dem Roboter (cm), nur nach Rückwärtsfahren bekannt (er kam von dort, `backward`): damit kann er vor
        # einer Drehung auch nach VORNE seitlich zentrieren, wenn hinten nichts bekannt ist. Sonst None = unbekannt.
        self.front_free_cm: float | None = None
        # Abstand vorne (cm) vom Kachelende (`_settle`), gültig nur, solange er sich seither nicht bewegt hat: spart `read_walls`
        # und dem nächsten `forward`/`backward` die Messung vorne. None = nicht vorhanden.
        self._front_fresh: float | None = None
        # Prüfung der Encoder gegen Lesefehler des BrickPi3 (`_positions`): letzter guter Rohwert, verworfene Lesungen in Folge,
        # Versatz (nach einer echten Unterbrechung, z.B. von Hand bewegt, damit die gezählte Strecke nicht springt)
        self._enc_last: tuple[float, float] | None = None
        self._enc_bad: list[tuple[float, float]] = []
        self._enc_offset = (0.0, 0.0)
        # Kachelgröße (Regelwerk 2027: 26-32 cm je Feld): am Start zwischen zwei Wänden ausmessen, siehe `_tile_sample`
        if config.TILE_AUTO_APPLIED:
            config.apply_tile_size(config.DEFAULT_TILE_SIZE_CM)      # ein früherer Roboter hat gemessen: neu beginnen
        self._tile_base = config.TILE_SIZE_CM
        self._tile_samples: list[float] = []
        # Gyro: aktueller Winkel (Grad, positiv = rechts, None = nicht brauchbar), Sollrichtung (Winkel zum Start + Vielfache von 90)
        # und Trimm aus den Seitenwänden (der Start stand nicht ganz gerade), gelerntes Vorhalten beim Drehen (Ausrollen)
        self.yaw: float | None = None
        self.heading_ref: float | None = None
        self.heading_trim = 0.0
        self.turn_lead = config.GYRO_TURN_LEAD_DEG
        self._trim_set = False      # der Trimm wurde im Lauf schon einmal aus den Seitenwänden gesetzt
        self._powered = False       # die Motoren sind befohlen (für den Nullpunkt des Gyros: nur im Stand nachführen)
        self._yaw_seen: float | None = None     # letzter brauchbarer Winkel (wenn das Gyro mitten in einer Drehung ausfällt)
        self._yaw_lost = False
        self._moved_since_yaw = False   # Motoren seit dem letzten Gyro-Winkel an gewesen (fehlen Messungen, kann er sich gedreht haben)
        self.light = 0              # Helligkeit der Identification Light in % (nur Anzeige)
        self.speed_factor = 1.0     # Fahrtempo vorwärts (Explorer setzt es > 1 auf bekannten Strecken)
        self.sighting, self._turn_missing = None, 0.0      # Hindernisse

    def _watch_echoes(self):
        """Jede Ultraschallmessung (auch die in median, median_fast, read_all) an den EchoWatch melden. Die Messung selbst bleibt unverändert
        (gleiche Hardware-Aufrufe, das Nachrechnen bleibt 1:1); die Aufzeichnung hängt sich später außen herum (Recorder.attach)."""
        measure = self.us.measure

        def watched(side):
            cm = measure(side)
            if not self._polling:
                self._echo_seen(side, cm)
                if side == "front" and self.judge_feed is not None:
                    self.judge_feed.note_front(cm)
            return cm
        self.us.measure = watched

    def _echo_seen(self, side: str, cm: float | None):
        event = self.echo_watch.sample(side, cm)
        if event == "aus":
            self.trace("us_ausfall", seite=side, **self.echo_watch.info(side))
            self.on_change()
        elif event == "zurück":
            self.trace("us_zurück", seite=side, wert=cm)
            self.on_change()

    def us_warning(self) -> str | None:
        """Für die Anzeige: einzelne Ultraschallsensoren, die als ausgefallen gelten."""
        failed = [NAMES[side] for side in EchoWatch.SIDES if self.echo_watch.failed[side]]
        if not failed:
            return None
        return (f"Ultraschall {', '.join(failed)}: lange kein Echo, gilt als ausgefallen (Seite unbekannt, wird mit einem anderen Sensor "
                f"nachgemessen). Kabel prüfen")

    # --- Steuerung durch main.py ------------------------------------------------

    def start_clock(self, calibration_s: float = config.CALIBRATION_TIME_S):
        """Uhr starten; calibration_s: so viel der Spielzeit ist schon verbraucht (Kalibrieren)."""
        self._tile_reset()
        self.echo_watch.reset()
        self.calibration_s = calibration_s
        self.started_at = self.clock.monotonic()
        self.heading_ref, self.heading_trim, self._trim_set = None, 0.0, False     # der Start steht gerade: die Richtung jetzt ist Sollrichtung 0
        self._light(0)              # Identification Light aus: jede andere Benutzung als Opfer/Exit ist eine Fehlidentifikation (2027 Final 6.5.1)

    def reset(self):
        """Zustand wie nach dem Einschalten (Motoren aus, Uhr steht)."""
        self._float()
        self.speed_factor = 1.0
        self._light(-1)             # nach dem Lauf wieder die Firmware
        self.started_at = None
        self._interrupt = None
        self.motion = None
        self.walls = None
        self.floor = None
        self.blind_streak = 0
        self.echo_watch.reset()
        self._judge_reset()
        self.rear_free_cm = None
        self.front_free_cm = None
        self._front_fresh = None
        self.sighting, self._turn_missing = None, 0.0
        self._tile_reset()
        self._reset_encoder_check()
        self.heading_ref, self.heading_trim, self.turn_lead, self._trim_set = None, 0.0, config.GYRO_TURN_LEAD_DEG, False
        self.yaw, self._yaw_lost = None, False
        if self.gyro is not None:
            self.gyro.restart()
        self.set_action("bereit")

    def relocated(self):
        """Nach Lack of Progress: der Roboter wurde von Hand umgesetzt, alle Werte von der alten Stelle gelten nicht mehr
        (Wandmessung, Raum hinten/vorne, Abstand vorne vom Kachelende). Sonst nutzt das Zentrieren vor der Drehung Messwerte der
        alten Kachel und einen alten Rückraum. `blind_streak` bleibt (der Sensorausfall hängt nicht vom Ort ab)."""
        self._wall_values = None
        self._judge_reset()
        self.sighting = None
        self.rear_free_cm = None
        self.front_free_cm = None
        self._front_fresh = None
        self._reset_encoder_check()         # beim Umsetzen von Hand drehen sich die Ketten
        self.heading_ref, self.heading_trim, self._trim_set = None, 0.0, False     # von Hand gerade hingestellt: die Gyro-Richtung jetzt gilt als genau ausgerichtet
        self.yaw, self._yaw_lost = None, False
        if self.gyro is not None:
            self.gyro.restart()                 # FIFO neu: Lack of Progress dauert länger, als der FIFO puffert

    def recover(self):
        """Nach einem unerwarteten Fehler mitten in einer Aktion: Motoren aus, die Werte der abgebrochenen Aktion gelten nicht mehr
        (wie `relocated`, aber die Gyro-Sollrichtung bleibt: niemand hat ihn umgesetzt)."""
        self._float()
        self._judge_reset()
        self._wall_values = None
        self.rear_free_cm = None
        self.front_free_cm = None
        self._front_fresh = None
        self.motion = None

    def interrupt(self, reason: str):
        """Von einem anderen Thread: laufende Aktion abbrechen ('stop' oder 'lop')."""
        self._interrupt = reason

    def clear_interrupt(self):
        self._interrupt = None

    def poll_sensors(self):
        """Im Stand alle Sensoren einmal lesen (für die Anzeige)."""
        self._polling = True
        try:
            self.us.read_all()
        finally:
            self._polling = False
        self.color.read_color()
        positions = self.motors.positions()
        if positions is not None:                   # None: BrickPi3 antwortet gerade nicht (letzte Werte bleiben in der Anzeige)
            self.encoders = positions
        if self.gyro is not None:
            self._powered = False
            value = self.gyro.poll(False)           # im Stand: Nullpunkt nachführen, FIFO leeren
            self.yaw = None if value == GAP else value

    def sensors(self) -> dict:
        color = self.color.last_color
        gyro = {"gyro": {**self.gyro.status(), "ref": None if self.heading_ref is None else round(self.heading_ref + self.heading_trim, 2)}} \
            if self.gyro is not None else {}
        return {**self.us.last, **gyro, "tile_cm": round(config.TILE_SIZE_CM, 1),
                "rgbc": list(self.color.last_raw) if self.color.last_raw else None,
                "color": COLOR_TO_TILE[color].value if color else None,
                "encoders": [round(e) for e in self.encoders]}

    # --- RobotInterface ---------------------------------------------------------

    def time(self) -> float:
        if self.started_at is None:
            return self.calibration_s
        return self.calibration_s + self.clock.monotonic() - self.started_at

    def load_settings(self) -> dict:
        """Einstellungen der Webseite lesen (eigene Methode, damit die Aufzeichnung sie mitschreibt)."""
        return config.read_settings(self.settings_file)

    def apply_settings(self):
        """Vor jeder Fahrt: Lenk-Einstellungen der Webseite übernehmen (nicht gesetzte = Standardwerte)."""
        if not self.settings_file:
            return
        values = self.load_settings()
        for name, default in self._defaults.items():
            setattr(config, name, values.get(name, default))
        self.trace("einstellungen", werte={name: getattr(config, name) for name in self._defaults})

    def read_walls(self) -> dict[str, bool | None]:
        self._begin("misst Wände")
        if self._front_fresh is not None:       # vorne schon am Kachelende gemessen (`_settle`): nur die Seiten messen
            values = {"front": self._front_fresh,
                      **{side: self.us.median_fast(side, config.US_READINGS) for side in ("left", "right")}}
        else:
            values = self.us.read_all(config.US_READINGS)
        # Sensor ausgefallen (EchoWatch): seine Seite ist unbekannt (None), nicht „offen“
        self.walls = {side: None if self.echo_watch.failed[side] else v is not None and v < config.WALL_THRESHOLD_CM
                      for side, v in values.items()}
        self.trace("wände", werte=values, wände=self.walls)
        if self.walls["front"] is not None and (seen := self._find_obstacle(values["front"])) is not None:
            self.sighting, self.walls["front"] = seen, False
        self._wall_values = None if self.sighting else values
        self._tile_sample(values)
        self.blind_streak = self.blind_streak + 1 if all(v is None for v in values.values()) else 0
        self.on_change()
        if self.blind_streak >= config.US_BLIND_STOP:
            self._wait_for_echo()
            return self.read_walls()            # neu messen, sobald ein Sensor wieder antwortet
        return self.walls

    def _wait_for_echo(self):
        """Alle drei Ultraschallsensoren ohne Echo (z.B. Wackelkontakt an der gemeinsamen Versorgung, Lauf 2026-11-10 14:23): nicht blind
        weiterfahren, den Lauf aber auch nicht beenden. Stehen bleiben und alle US_BLIND_RETRY_S neu messen, bis wieder ein Sensor
        antwortet (Ultrasonic richtet sich bei Fehlern selbst neu ein). Taster und Zeitlimit wirken weiter (_check)."""
        self._float()
        self.trace("ultraschall_blind", streak=self.blind_streak)
        self.set_action("Ultraschall ausgefallen", "wartet, bis ein Sensor wieder antwortet")
        t0 = self.clock.monotonic()
        while True:
            self._check()
            self.clock.sleep(config.US_BLIND_RETRY_S)
            if any(v is not None for v in self.us.read_all(1).values()):
                break
        self.blind_streak = 0
        self.trace("ultraschall_zurück", gewartet=self.clock.monotonic() - t0)

    def _tile_reset(self):
        """Neuer Lauf: das Kachelmaß vom Lauf davor verwerfen, am Start wird neu gemessen."""
        self._tile_samples = []
        if config.TILE_SIZE_CM != self._tile_base:
            config.apply_tile_size(self._tile_base)
            self.corridor_cm = config.CORRIDOR_CM

    def _tile_sample(self, values: dict):
        """Kachelraster aus einer Wandmessung zwischen zwei Wänden: Gang = links + rechts + Abstand der Seitensensoren, Raster = Gang + Wanddicke (unabhängig davon, ob er
        mittig steht und von einer leichten Schräglage nur ein wenig). Erst `TILE_SAMPLES` Messungen (Median; bei gerader Anzahl das Mittel der beiden mittleren) legen das Maß für den Lauf
        fest, vorher gilt der Median bisheriger Messungen,
        sobald er mehr als `TILE_APPLY_MIN_DELTA_CM` vom jetzigen Maß abweicht. Ohne zwei gegenüberliegende Wände (offener Raum, Ecke) bleibt das Maß wie es ist."""
        if not config.TILE_AUTO or len(self._tile_samples) >= config.TILE_SAMPLES:
            return
        left, right = values.get("left"), values.get("right")
        if left is None or right is None:
            return
        gap = left + right + config.ROBOT_WIDTH_CM - 2 * config.US_SIDE_INSET_CM
        tile = gap + config.WALL_THICKNESS_CM
        margin = config.TILE_MEASURE_MARGIN_CM
        if not config.TILE_RANGE_CM[0] - margin <= tile <= config.TILE_RANGE_CM[1] + margin:
            return
        self._tile_samples.append(tile)
        median = statistics.median(self._tile_samples)
        estimate = round(max(config.TILE_RANGE_CM[0], min(config.TILE_RANGE_CM[1], median)), 1)
        applied = abs(estimate - config.TILE_SIZE_CM) >= config.TILE_APPLY_MIN_DELTA_CM
        self.trace("kachel", gang=gap, kachel=tile, proben=len(self._tile_samples), schätzung=estimate, angewendet=applied)
        if applied:
            config.apply_tile_size(estimate, auto=True)
            self.corridor_cm = config.CORRIDOR_CM

    def _center_before_turn(self, values: dict):
        """Vor dem Drehen mittig setzen, damit die Ecken (Drehkreis 12,8 cm) nicht an die Wände stoßen: vorne auf den Kachelmitten-Abstand zurück (Auslaufen ohne Bremse schiebt ihn zu nah an die Wand)
        und seitlich mittig, indem er um einen kleinen Winkel von der näheren Wand weg dreht, schräg zurücksetzt und
        wieder gerade dreht. Die Entscheidung steht in `centering_plan`."""
        front, left, right = values["front"], values["left"], values["right"]
        back, side = centering_plan(front, left, right)
        wants_back = back > 0
        rear = self._rear_room(front)
        back = min(back, rear)
        angle = dist = 0.0
        if side:
            angle = config.DEAD_END_ANGLE_DEG
            dist = min(abs(side) / math.sin(math.radians(angle)), config.DEAD_END_MAX_BACK_CM, rear)
            if dist * math.sin(math.radians(angle)) < config.DEAD_END_SIDE_MIN_CM - 1e-9:
                angle = dist = 0.0                              # hinten zu wenig Platz: Seitenkorrektur würde nichts bringen
        ahead = False
        if side and not dist and not wants_back and self.front_free_cm is not None:
            # hinten nichts bekannt (z.B. nach Rückwärtsfahren), vorne frei: schräg nach VORNE statt zurück
            room = self.front_free_cm if front is None else min(self.front_free_cm, front - config.TURN_FRONT_MIN_CM)
            dist = min(abs(side) / math.sin(math.radians(config.DEAD_END_ANGLE_DEG)), config.DEAD_END_MAX_BACK_CM,
                       max(0.0, room - config.REAR_MARGIN_CM))
            if dist * math.sin(math.radians(config.DEAD_END_ANGLE_DEG)) >= config.DEAD_END_SIDE_MIN_CM - 1e-9:
                angle, ahead = config.DEAD_END_ANGLE_DEG, True
            else:
                dist = 0.0
        extra = max(0.0, back - dist * math.cos(math.radians(angle))) if not ahead else 0.0   # reicht der schräge Weg nicht nach hinten
        if dist or extra >= 0.5:
            self.trace("zentriert_vor_drehung", vorne=front, links=left, rechts=right, seite=side, zurück=back,
                       winkel=angle, strecke=dist, gerade=extra, rueckraum=rear, **({"vorwärts": True} if ahead else {}))
        if dist == 0.0 and extra < 0.5:
            return
        self.set_action("Zentriert vor Drehung", f"{max(dist, extra):.0f} cm")
        self._wall_values = None
        if angle and ahead:
            turn = -angle if side > 0 else angle                # nach links schieben, vorwärts = erst nach links drehen
            self._rotate(turn)
            self.drive_cm(dist)
            self._rotate(-turn)
            self.drive_cm(-dist * math.cos(math.radians(angle)))    # wieder gerade zurück auf die Kachelmitte (der Raum ist frei)
        elif angle:
            turn = angle if side > 0 else -angle                # nach links schieben = erst nach rechts drehen
            self._rotate(turn)
            self.drive_cm(-dist)
            self._rotate(-turn)
        if extra >= 0.5:
            self.drive_cm(-extra)
        elif not ahead and (forward := dist * math.cos(math.radians(angle)) - back) >= 0.5:
            self.drive_cm(forward)          # nur seitlich nötig: wieder vor, sonst steht er nach dem Drehen versetzt

    def _rear_room(self, front: float | None) -> float:
        """Wie weit er hinten Platz hat (cm), ohne Sensor hinten. Bekannt aus der letzten Fahrt (`rear_free_cm`), sonst
        aus dem Abstand vorne: Innenmaß der Kachel − Roboterlänge − vorne (hinten steht dann die Kachelwand), minus
        REAR_MARGIN_CM. Vorne unbekannt: 0 (nie blind zurücksetzen: die Ketten rutschen an der Wand, die Encoder zählen
        trotzdem, Läufe 2026-11-11)."""
        if self.rear_free_cm is not None:
            return max(0.0, self.rear_free_cm)
        if front is None:
            return 0.0
        return max(0.0, config.TILE_SIZE_CM - config.WALL_THICKNESS_CM - config.ROBOT_LENGTH_CM - front
                   - config.REAR_MARGIN_CM)

    def us_blind(self) -> bool:
        """Für die Anzeige: alle drei Sensoren ohne Echo (im Stand sofort, im Lauf ab der ersten Wandmessung)."""
        none = all(v is None for v in self.us.last.values())
        return none and (self.started_at is None or self.blind_streak > 0)

    def read_floor(self) -> TileType:
        self._begin("misst Boden")
        return self._measure_floor()

    def _start_values(self) -> tuple[dict | None, float | None, str]:
        """Beginn von `forward`/`backward`: Messwerte, die noch gelten (Roboter hat sich seit `read_walls` bzw. dem Nachsetzen nicht
        bewegt), nicht noch einmal messen. Ergebnis: (Wandwerte oder None, Abstand vorne, Quelle 'wände'/'frisch'/'gemessen').
        Löscht beides: ab jetzt bewegt er sich."""
        values, fresh = self._wall_values, self._front_fresh
        self._wall_values = None
        self._front_fresh = None
        self.apply_settings()
        self._begin("prüft vorne")
        if values is not None:
            return values, values["front"], "wände"
        if fresh is not None:
            return None, fresh, "frisch"
        return None, self.us.median("front"), "gemessen"

    def _settle(self, front: float | None = None):
        """Am Kachelende (nach Anhalten und Geradedrehen), wenn vorne eine Wand in Reichweite war: Abstand vorne messen und, wenn er
        um ARRIVE_FIX_MIN_CM bis ARRIVE_FIX_MAX_CM vom Kachelmitten-Abstand abweicht, nachsetzen (`arrival_fix`), dann noch einmal
        messen. Der Wert bleibt in `_front_fresh` (für `read_walls` und den nächsten Start), im Normalfall kostet das also nichts extra."""
        if front is None:
            front = self.us.median_fast("front")
        delta = arrival_fix(front)
        if delta:
            self.set_action("Setzt nach", f"{delta:+.1f} cm")
            self.drive_cm(delta)
            after = self.us.median_fast("front")
            self.trace("nachgesetzt", vorne=front, soll=arrival_target(front), strecke=delta, danach=after)
            front = after
        self._front_fresh = front

    def forward(self, avoid: set[TileType]) -> MoveResult:
        result = self._drive_forward(avoid)
        self.echo_watch.moved()
        return result

    def _find_obstacle(self, front: float | None):
        """Echo vorne, wo keine Wand stehen kann: noch einmal messen, dann ausmessen und ansehen. None = kein Hindernis."""
        if not self._may_be_obstacle() or not obstacle.suspicious_front(front):
            return None
        if not obstacle.suspicious_front(self.us.median_fast("front")):
            return None
        return self._measure_obstacle()

    def _may_be_obstacle(self) -> bool:
        """Hindernisse werden nur gesucht, wo er noch nie war: durch eine besuchte Kachel ist er schon gefahren."""
        return config.OBSTACLE_ASSIST and self.unexplored_ahead

    def _off_heading(self) -> float:
        """Grad bis zur Sollrichtung (rechts positiv). 0 ohne Gyro oder wenn voraus kein Hindernis stehen kann."""
        if not self._may_be_obstacle() or self.gyro is None or self._ref() is None:
            return 0.0
        return self.heading_ref + self.heading_trim - self.yaw

    def _retreat(self, back: float) -> bool:
        """Nach dem Blockieren zurück zum Fahrtbeginn. Hat ihn der Anstoß verdreht (an einer runden Dose dreht er um die hängende
        Kette), erst ein Stück lösen und gerade drehen, sonst fährt er schräg zurück und misst danach in die falsche Richtung.
        True = er schaut wieder in Fahrtrichtung."""
        if back >= 0.5:
            first = min(back, config.OBSTACLE_FREE_BACK_CM)
            off = self._off_heading()
            if abs(off) > config.OBSTACLE_REALIGN_DEG and back - first >= 0.5:
                self.drive_cm(-first)
                self._rotate(self._off_heading())
                self.drive_cm(-(back - first))
            else:
                self.drive_cm(-back)
        for _ in range(2):                      # Drehen auf losem Grund trifft nicht immer: einmal nachdrehen
            off = self._off_heading()
            if abs(off) <= config.OBSTACLE_REALIGN_DEG:
                break
            self.trace("gerade_nach_anstoss", fehler=off)
            self._rotate(off)
        return abs(self._off_heading()) <= config.OBSTACLE_REALIGN_DEG

    def _measure_obstacle(self):
        """Ausmessen und ansehen. None = nichts gefunden, oder es liegt in der eigenen Kachel."""
        seen = obstacle.measure(self)
        if seen is None or seen.along <= config.TILE_SIZE_CM / 2:
            return None
        obstacle.look_at(self, seen)
        return seen

    def _drive_forward(self, avoid: set[TileType]) -> MoveResult:
        values, front, source = self._start_values()
        if (seen := self._find_obstacle(front)) is not None:
            return MoveResult(MoveStatus.BLOCKED, obstacle=seen)
        if front is not None and front < config.WALL_THRESHOLD_CM:
            self.set_action("Wand vorne", f"{front:.1f} cm")
            return MoveResult(MoveStatus.BLOCKED, measured=True)
        # Echo passt in kein Kachelraster und voraus ist unbekannt: vermutlich eine Dose, die Rasterwerte daneben nicht zum Halten nehmen
        limit = config.OBSTACLE_ECHO_OFFGRID_CM
        odd = limit > 0 and self._may_be_obstacle() and front is not None and off_grid(front) > limit
        stop_at = None if odd or self.echo_is_obstacle else stop_distance(front, 0.0)
        last_grid = stop_at                     # Raster der letzten Messung vorne (None = keine Wand in Reichweite)
        grid_hist: deque[float] = deque([] if stop_at is None else [stop_at], maxlen=config.FRONT_STOP_MEDIAN)
        prev_front: tuple[float, float] | None = None if front is None else (0.0, front)    # (gefahrene cm, Abstand vorne) der letzten Messung
        far_echo = False                        # das Echo vorne sprang nach oben (anderes, weiter entferntes Ziel): ferne Werte zählen nicht mehr
        stop_text = "Halt nach Abstand vorne" if stop_at is not None else "Halt nach Encoder"
        stop_at = stop_at or config.TILE_SIZE_CM
        self.trace("vorwärts", vorne=front, halt_bei=stop_at, halt_nach=stop_text, gang=self.corridor_cm, vorne_quelle=source)

        l0, r0 = self._positions()
        base = 0.0                              # schon gefahrene cm vor l0/r0 (nach dem Zurücksetzen bei Wandkontakt neu gesetzt)
        steering = Steering(self.corridor_cm)
        heading = HeadingEstimate()
        herr = self._steer_heading()            # Abweichung von der Sollrichtung nach Gyro für die Lenkung (None: ohne Gyro oder abgeschaltet)
        for side in ("left", "right"):          # erste Seitenmessung, zählt nach der zweiten
            cm = values[side] if values is not None else self.us.measure(side)
            steering.side(side, cm, base, (0.0, 0.0), herr)
            self.trace("seite", seite=side, cm=cm, gefahren=base, **steering.values())
        tries = 0                               # Rückzüge wegen Schleifen an der Wand, Rutschen vorne oder fehlendem Fortschritt
        front_hist: deque[tuple[float, float]] = deque()    # (gefahrene cm, Abstand vorne) für Festfahren und Fortschritt
        if front is not None and last_grid is not None:     # der Abstand vor der Fahrt gehört dazu: Fortschritt über die Fahrt
            front_hist.append((base, front))
        slipping = False
        retry_angle = 0.0                       # Drehung der Rückzüge gegen die Richtung beim Start (Grad, rechts positiv)
        arrived: float | None = None            # Abstand vorne bei der Ankunft (Fortschrittsprüfung), `_settle` nutzt ihn mit
        self.set_action("fährt vorwärts", f"{stop_text}, {STEER_TEXT[steering.mode]}")
        order = cycle(("front", "left", "front", "right"))
        corr, mode = 0.0, steering.mode
        bad, last_color_t = 0, 0.0
        stall = StallWatch(self._stall_clock)

        while True:
            self._check()
            herr = self._steer_heading()
            travelled = base + self._travelled(l0, r0)
            heading.track(travelled, self._eff(l0, r0))

            # Boden: schwarz/rot vor der Kachelmitte erkennen
            now = self.clock.monotonic()
            if now - last_color_t >= self.color.integration_s:
                last_color_t = now
                tile = self.color.read_tile()
                bad = bad + 1 if tile in avoid else 0
                self.trace("farbe", boden=tile, meiden=tile in avoid, hintereinander=bad)
                if bad >= config.COLOR_STOP_COUNT:
                    self._float()
                    self.floor = tile
                    self.set_action(f"{FLOOR_NAMES[tile]} erkannt", "fährt zurück")
                    if abs(retry_angle) >= 0.5:
                        self._rotate(-retry_angle)      # wieder in der Richtung vom Fahrtbeginn (nach einem Rückzug dieser Fahrt)
                        retry_angle = 0.0
                    self.drive_cm(-(base + self._travelled(l0, r0)))
                    return MoveResult(MoveStatus.AVOIDED, tile)

            # Ultraschall: abwechselnd vorne und seitlich
            if self.us.ready():
                side = next(order)
                cm = self.us.measure(side)
                travelled = base + self._travelled(l0, r0)
                if side == "front":
                    grid = None if self.echo_is_obstacle else stop_distance(cm, travelled)
                    if odd and cm is not None and off_grid(travelled + cm) > config.FORWARD_TOLERANCE_CM:
                        grid = None
                    last_grid = grid
                    if cm is not None:
                        # Sprung nach oben: der Abstand wuchs, statt mit der Fahrt zu sinken (Echo von einer anderen, weiter entfernten Wand
                        # durch eine Lücke). Solche fernen Werte liegen nicht im Kachelraster und setzten den Halt an die Toleranzgrenze.
                        if prev_front is not None and cm > prev_front[1] - (travelled - prev_front[0]) + config.FRONT_JUMP_CM:
                            far_echo = True
                        prev_front = (travelled, cm)
                    if grid is not None and not (far_echo and cm > config.FRONT_FAR_CM):
                        grid_hist.append(grid)      # Median der letzten Rasterwerte: ein Störimpuls verschiebt den Halt nicht
                        stop_at = stop_median(grid_hist)
                    self.trace("vorne", cm=cm, gefahren=travelled, raster=grid, halt_bei=stop_at, median=stop_at)
                    if grid is not None and not slipping:
                        slipping = self._front_slips(front_hist, travelled, cm)
                else:
                    heading.track(travelled, self._eff(l0, r0))
                    corr = steering.side(side, cm, travelled, self._eff(l0, r0), herr)
                    if steering.mode == "both":
                        heading.sample(steering.offset)
                    self.trace("seite", seite=side, cm=cm, gefahren=travelled, schräg_proben=len(heading.samples),
                               **steering.values())

            # Schleift an einer Seitenwand (Encoder zeigen es nicht), rutscht er vorne (Abstand sinkt viel weniger als die
            # Encoderstrecke) oder fehlt am Fahrtende der Fortschritt: Rückzug und neu anfahren. 1. Rückzug: CONTACT_BACK_CM zurück,
            # CONTACT_ANGLE_DEG wegdrehen. 2. Rückzug: ganz zurück zur sicheren Stelle (Fahrtbeginn, der Weg ist frei befahren), neu
            # messen, anders wegdrehen. Danach beginnen Lenkung, Schrägstand-Schätzung und Wächter von vorn.
            touching = steering.sticking(travelled)
            if not slipping and self._cam_stuck():          # Kamera: Ketten laufen, Roboter steht (CAM_ASSIST >= 2): derselbe Rückzug, nur früher
                slipping = True
                self.trace("kamera_festgefahren", gefahren=travelled)
            if (touching or slipping) and tries < config.CONTACT_MAX_TRIES:
                tries += 1
                arrived = None                          # Messung der verworfenen Ankunft gilt nach dem Rückzug nicht mehr
                self._float()
                if touching:
                    name = "links" if touching == "left" else "rechts"
                    self.trace("schleift", seite=touching, gefahren=travelled, versuch=tries)
                    self.set_action(f"Schleift {name}", "setzt zurück")
                else:
                    self.set_action("Rutscht vorne", "setzt zurück")
                full = tries >= 2
                if full and abs(retry_angle) >= 0.5:
                    self._rotate(-retry_angle)          # erst geradedrehen: sonst fährt er schräg blind zurück (hinten kein Sensor)
                    retry_angle = 0.0
                net = max(0.0, base + self._travelled(l0, r0))      # Encoderstrecke seit Fahrtbeginn
                back = config.CONTACT_BACK_CM
                if full:                                # zurück zur sicheren Stelle (Fahrtbeginn), so weit er WIRKLICH gekommen ist
                    back = self._way_back(net, front, last_grid is not None)
                target = self._retry_turn(touching, tries)
                turn = target - retry_angle
                self.trace("rueckzug", versuch=tries, grund="schleift" if touching else "rutscht", gefahren=travelled,
                           zurück=back, drehung=turn, winkel=target, voll=full)
                if full:
                    self.set_action("Zurück zur sicheren Stelle", f"{back:.0f} cm")
                if back >= 0.5:
                    self.drive_cm(-back)
                if abs(turn) >= 0.5:
                    self._rotate(turn)
                    retry_angle = target
                # Fenster neu: Encoder, Lenkung und Schrägstandschätzung beginnen nach dem Wegdrehen von vorn
                # (die Drehung läge sonst als falscher Schrägstand in den alten Messungen)
                base += self._travelled(l0, r0)
                l0, r0 = self.encoders
                if full:
                    base = 0.0                          # an der sicheren Stelle beginnt die Fahrt von vorn (die Encodersumme stimmt
                                                        # nach rutschenden Ketten nicht mit dem echten Weg überein)
                corridor = steering.corridor
                steering = Steering(corridor)
                steering.corr_at = base
                heading = HeadingEstimate()
                heading.at = base
                front_hist.clear()
                grid_hist.clear()
                prev_front, far_echo = None, False
                if front is not None and last_grid is not None and not full:   # der Abstand vor der Fahrt bleibt Bezug der
                    front_hist.append((0.0, front))                                # Fortschrittsprüfung am Ende
                slipping = False
                self._judge_reset()
                if full:                                # an der sicheren Stelle neu messen: Abstand vorne und Haltepunkt
                    front = self.us.median_fast("front")
                    last_grid = None if self.echo_is_obstacle else stop_distance(front, base)
                    if last_grid is not None:
                        grid_hist.append(last_grid)
                        stop_at = last_grid
                        front_hist.append((base, front))
                    self.trace("neu_gemessen", vorne=front, halt_bei=stop_at)
                    # Seitenversatz: rutscht er vorne, obwohl vor ihm nichts Sichtbares steht (dünne Kante, Wandende), nicht wieder dieselbe
                    # Linie, sondern 90° zur freieren Seite, SIDESTEP_CM fahren, zurückdrehen (statt der Wegdrehung dieses Rückzugs)
                    if config.SIDESTEP_ASSIST and not touching and (front is None or front >= config.SIDESTEP_FAR_ECHO_CM):
                        left, right = self.us.median_fast("left"), self.us.median_fast("right")
                        pick = [(v, s) for v, s in ((left, "left"), (right, "right"))
                                if v is not None and v >= config.SIDESTEP_MIN_SIDE_CM]
                        if pick:
                            side = max(pick)[1]
                            self.trace("seitenversatz", seite=side, cm=config.SIDESTEP_CM, front=front, links=left, rechts=right)
                            self.set_action("Seitenversatz", f"{'links' if side == 'left' else 'rechts'}, {config.SIDESTEP_CM:.1f} cm")
                            if abs(retry_angle) >= 0.5:
                                self._rotate(-retry_angle)      # die Wegdrehung dieses Rückzugs zurück: Versatz im rechten Winkel zur Fahrtlinie
                                retry_angle = 0.0
                            turn90 = -90.0 if side == "left" else 90.0
                            self._rotate(turn90)
                            self.drive_cm(config.SIDESTEP_CM)
                            self._rotate(-turn90)
                            l0, r0 = self.encoders          # der Versatz zählt nicht als Fahrt
                herr = self._steer_heading()
                for side in ("left", "right"):
                    cm = self.us.measure(side)
                    steering.side(side, cm, base, (0.0, 0.0), herr)
                    self.trace("seite", seite=side, cm=cm, gefahren=base, **steering.values())
                corr, mode = 0.0, steering.mode
                stall = StallWatch(self._stall_clock)
                self.set_action("fährt vorwärts", f"{stop_text}, {STEER_TEXT[steering.mode]}")
                continue

            # Ketten blockiert (oder schleift/rutscht trotz Zurücksetzen): nicht ewig weiterdrücken, zurück und als Wand melden
            if stall.stalled(self.encoders) or touching or slipping:
                self._float()
                self.trace("blockiert", gefahren=travelled, encoder=self.encoders)
                self.set_action("Ketten blockiert", "fährt zurück")
                if abs(retry_angle) >= 0.5:
                    self._rotate(-retry_angle)          # wieder in der Richtung vom Fahrtbeginn, der Explorer geht von gerade aus
                    retry_angle = 0.0
                back = self._way_back(travelled, front, last_grid is not None)
                aligned = self._retreat(back)
                return MoveResult(MoveStatus.BLOCKED,
                                  obstacle=self._measure_obstacle() if self._may_be_obstacle() and aligned else None)

            # Wie weit noch? Haltepunkt aus der letzten Messung vorne (Encoder begrenzt ihn)
            remaining = stop_at - travelled - config.FORWARD_STOP_LEAD_CM * self.speed_factor     # Nachlauf nach dem Abschalten: früher abschalten
            if remaining <= 0:
                if last_grid is not None and travelled >= config.PROGRESS_MIN_CM:
                    # Fortschrittsprüfung: ist der Abstand vorne über die Fahrt wirklich gesunken? Rutschende Ketten zählen Encoderstrecke
                    # ohne Weg (Lauf 2026-11-17: Messung 34,6 und danach 34,1 cm nach "einer Kachel"). Messung im Stand.
                    self._float()
                    arrived = self.us.median_fast("front")
                    if self._front_slips(front_hist, travelled, arrived):
                        self.trace("kein_fortschritt", gefahren=travelled, vorne=arrived, anfang=front)
                        slipping = True
                        continue
                self.trace("angekommen", gefahren=travelled, halt_bei=stop_at)
                break
            speed = config.DRIVE_SPEED_DPS * self.speed_factor
            corr = steering.hold(travelled, self._eff(l0, r0), herr)
            self.trace("fahrt", gefahren=travelled, halt_bei=stop_at, rest=remaining, tempo=speed,
                       korrektur=corr, modus=steering.mode, links_dps=speed - corr,
                       rechts_dps=(speed + corr) * config.MOTOR_TRIM_RIGHT)
            if steering.mode != mode:
                mode = steering.mode
                self.detail = f"{stop_text}, {STEER_TEXT[mode]}"
            self._dps(*self._straight(speed - corr, speed + corr))
            self.motion = {"forward_cm": round(travelled, 1)}
            self.on_change()
            self.clock.sleep(LOOP_S)

        self._float()
        self.corridor_cm = steering.corridor
        heading.track(base + self._travelled(l0, r0), self._eff(l0, r0))
        self.rear_free_cm = max(0.0, min(base + self._travelled(l0, r0), config.TILE_SIZE_CM))   # er kam von dort
        self.front_free_cm = None
        skew = heading.degrees()
        fix = 0.0
        if skew is not None and abs(skew) >= config.HEADING_FIX_MIN_DEG:
            fix = -_clamp(skew, config.HEADING_FIX_MAX_DEG)
        elif skew is None and abs(retry_angle) >= config.HEADING_FIX_MIN_DEG:
            fix = -retry_angle                  # kein Wandbezug schätzbar: die bekannte Drehung der Rückzüge zurücknehmen
        gyro_fix = self._gyro_skew(skew)        # mit Gyro: Winkel zur Sollrichtung statt Schätzung aus den Seitenwänden
        if gyro_fix is not None:
            fix = gyro_fix
        self.trace("schräglage", proben=len(heading.samples), geschätzt=skew,
                   encoder_drehung=math.degrees(heading.angle), dreht=fix, rueckzug_winkel=retry_angle)
        if fix:
            self.detail = f"dreht sich {abs(fix):.1f}° gerade"
            self._rotate(fix)
        if last_grid is not None:
            self._settle(arrived if not fix else None)   # nach einer Drehung neu messen, sonst gilt der Wert der Ankunft
        floor = self._measure_floor()
        return MoveResult(MoveStatus.OK, floor)

    def _way_back(self, net: float, front0: float | None, wall_in_reach: bool) -> float:
        """Wie weit zurück zur Stelle, an der die Fahrt begann (cm, höchstens eine Kachel). `net` = Encoderstrecke seit dem Fahrtbeginn.
        Rutschende Ketten zählen mehr Strecke, als er fährt, und hinten ist kein Sensor: stünde vorne eine Wand in Reichweite, zeigt
        die Abnahme ihres Abstands (`front0` = Abstand zu Beginn) den echten Weg, sofern er zur Encoderstrecke passt. Misst im Stand."""
        back = min(max(net, 0.0), config.TILE_SIZE_CM)
        if wall_in_reach and front0 is not None:
            now = self.us.median_fast("front")
            if now is not None and -3.0 <= front0 - now <= net + 12.0:
                back = min(max(front0 - now, 0.0), config.TILE_SIZE_CM)
        return back

    @staticmethod
    def _retry_turn(touching: str | None, attempt: int) -> float:
        """Drehwinkel (Grad, rechts positiv, gegen die Richtung beim Fahrtbeginn) für den Rückzug Nr. `attempt`. Schleift eine Seite,
        dreht jeder Versuch von dieser Wand weg. Ist die Seite unbekannt (Rutschen vorne, kein Fortschritt), wechselt die Richtung:
        zuerst RETRY_FIRST_TURN (links), dann die andere Seite."""
        if touching:
            return config.CONTACT_ANGLE_DEG if touching == "left" else -config.CONTACT_ANGLE_DEG
        sign = config.RETRY_FIRST_TURN if attempt % 2 == 1 else -config.RETRY_FIRST_TURN
        return sign * config.CONTACT_ANGLE_DEG

    def backward(self) -> MoveResult:
        result = self._drive_backward()
        self.echo_watch.moved()
        return result

    def _drive_backward(self) -> MoveResult:
        """Eine Kachel rückwärts (Blickrichtung bleibt), nur auf eine besuchte Kachel (Farbsensor sitzt vorne).

        Vorzeichen (alles gegen die Fahrtrichtung `direction` = −1 geprüft, Rechnung im Kopf der Entscheidung 2026-11-11):
        - Die Ketten bekommen das Vorwärts-Kommando mal −1: (−(Tempo − k), −(Tempo + k)). k > 0 (Abweichung nach rechts)
          dreht die Blickrichtung im Uhrzeigersinn, rückwärts wandert der Roboter dabei nach links: das Eindrehen wirkt
          wie vorwärts gegen die Abweichung. P und D der `Steering` bleiben unverändert: die Abweichung (links − rechts) / 2
          und ihre Änderung pro gefahrenem cm (positiv = driftet nach rechts, rückwärts = −sin Schrägwinkel) zeigen
          beide in die richtige Richtung (D dämpft den Winkel: Schräg nach rechts rückwärts = Abweichung sinkt → k < 0).
        - `Steering` bekommt die Encoder mal −1 (Strecke zählt positiv, Modus „encoder“ regelt dann wie vorwärts),
          `HeadingEstimate` die echten Encoder (Drehwinkel im Uhrzeigersinn) und direction = −1 (Abweichung wandert
          rückwärts um −sin Winkel).
        - Hebel der Seitensensoren (sitzen US_SIDE_AHEAD_CM vor der Drehmitte): vorwärts dämpft er die Lenkung (Eindrehen
          nach links schiebt den Sensor sofort nach links: wirkt wie ein D-Anteil), rückwärts wäre es eine Mitkopplung
          (Eindrehen im Uhrzeigersinn schiebt den Sensor nach rechts, der Regler sähe noch mehr Abweichung: P-Regler ohne
          Dämpfung, Simulation: bis 16° Schrägstand am Ende). Darum die Seitenwerte für `Steering` so umrechnen, als säßen
          die Sensoren um dasselbe Stück HINTER der Drehmitte (`_back_side`: −2 · Hebel statt +Hebel).
        - Halt: Fahrstrecke TILE_SIZE_CM, bei Wand vorne in Reichweite nach dem wachsenden Abstand vorne ins Raster
          (`stop_distance_back`). Kein Farbsensor-Stopp, kein Zentrieren vorher.
        - Ketten blockiert / Festfahren vorne: zurück nach vorn (zur Startlage), BLOCKED = Wand hinten."""
        values, front, source = self._start_values()
        stop_at = None if self.echo_is_obstacle else stop_distance_back(front, 0.0)
        last_grid = stop_at
        grid_hist: deque[float] = deque([] if stop_at is None else [stop_at], maxlen=config.FRONT_STOP_MEDIAN)
        stop_text = "Halt nach Abstand vorne" if stop_at is not None else "Halt nach Encoder"
        stop_at = stop_at or config.TILE_SIZE_CM
        self.trace("rückwärts", vorne=front, halt_bei=stop_at, halt_nach=stop_text, gang=self.corridor_cm, vorne_quelle=source)

        l0, r0 = self._positions()
        base = 0.0                              # schon gefahrene cm (positiv) vor l0/r0, nach dem Vorsetzen neu gesetzt
        steering = Steering(self.corridor_cm)
        heading = HeadingEstimate(-1)
        for side in ("left", "right"):
            cm = values[side] if values is not None else self.us.measure(side)
            steering.side(side, cm, base, (0.0, 0.0))
            self.trace("seite", seite=side, cm=cm, gefahren=base, richtung=-1, **steering.values())
        tries = 0
        front_hist: deque[tuple[float, float]] = deque()
        slipping = False
        self.set_action("fährt rückwärts", f"{stop_text}, {STEER_TEXT[steering.mode]}")
        order = cycle(("front", "left", "front", "right"))
        corr, mode = 0.0, steering.mode
        stall = StallWatch(self._stall_clock)

        def distance() -> float:
            return base - self._travelled(l0, r0)       # gefahrene Strecke, positiv

        def enc() -> tuple[float, float]:
            el, er = self._eff(l0, r0)
            return -el, -er                             # für `Steering`: wie vorwärts gezählt

        while True:
            self._check()
            travelled = distance()
            el, er = self._eff(l0, r0)
            heading.track(travelled, (el, er))

            if self.us.ready():
                side = next(order)
                cm = self.us.measure(side)
                travelled = distance()
                if side == "front":
                    grid = None if self.echo_is_obstacle else stop_distance_back(cm, travelled)
                    last_grid = grid
                    if grid is not None:
                        grid_hist.append(grid)
                        stop_at = stop_median(grid_hist)
                    self.trace("vorne", cm=cm, gefahren=travelled, raster=grid, halt_bei=stop_at, median=stop_at, richtung=-1)
                    if grid is not None and not slipping:
                        slipping = self._front_slips(front_hist, travelled, cm, -1)
                else:
                    el, er = self._eff(l0, r0)
                    heading.track(travelled, (el, er))
                    corr = steering.side(side, self._back_side(side, cm, heading.angle), travelled, enc())
                    if steering.mode == "both":
                        heading.sample(steering.offset)
                    self.trace("seite", seite=side, cm=cm, gefahren=travelled, schräg_proben=len(heading.samples),
                               richtung=-1, **steering.values())

            # Rutscht er (Abstand vorne wächst viel weniger als die Encoderstrecke): vorsetzen, weiter; sonst wie blockiert
            if slipping and tries < config.CONTACT_MAX_TRIES:
                tries += 1
                self._float()
                self.trace("rutscht_zurück", gefahren=travelled, versuch=tries)
                self.set_action("Rutscht hinten", "setzt vor")
                self.drive_cm(config.CONTACT_BACK_CM)
                base = distance()
                l0, r0 = self.encoders
                corridor = steering.corridor
                steering = Steering(corridor)
                steering.corr_at = base
                heading = HeadingEstimate(-1)
                heading.at = base
                front_hist.clear()
                grid_hist.clear()
                slipping = False
                for side in ("left", "right"):
                    cm = self.us.measure(side)
                    steering.side(side, cm, base, (0.0, 0.0))
                    self.trace("seite", seite=side, cm=cm, gefahren=base, richtung=-1, **steering.values())
                corr, mode = 0.0, steering.mode
                stall = StallWatch(self._stall_clock)
                self.set_action("fährt rückwärts", f"{stop_text}, {STEER_TEXT[steering.mode]}")
                continue

            if stall.stalled(self.encoders) or slipping:
                self._float()
                self.trace("blockiert", gefahren=travelled, encoder=self.encoders, richtung=-1)
                self.set_action("Ketten blockiert", "fährt wieder vor")
                self.drive_cm(distance())
                self.rear_free_cm = 0.0         # Wand hinten
                return MoveResult(MoveStatus.BLOCKED)

            remaining = stop_at - travelled
            if remaining <= 0:
                self.trace("angekommen", gefahren=travelled, halt_bei=stop_at, richtung=-1)
                break
            speed = config.DRIVE_SPEED_DPS
            corr = steering.hold(travelled, enc())
            self.trace("fahrt", gefahren=travelled, halt_bei=stop_at, rest=remaining, tempo=speed,
                       korrektur=corr, modus=steering.mode, links_dps=-(speed - corr),
                       rechts_dps=-(speed + corr) * config.MOTOR_TRIM_RIGHT, richtung=-1)
            if steering.mode != mode:
                mode = steering.mode
                self.detail = f"{stop_text}, {STEER_TEXT[mode]}"
            self._dps(*self._straight(-(speed - corr), -(speed + corr)))
            self.motion = {"forward_cm": -round(travelled, 1)}
            self.on_change()
            self.clock.sleep(LOOP_S)

        self._float()
        self.corridor_cm = steering.corridor
        heading.track(distance(), self._eff(l0, r0))
        self.rear_free_cm = None        # kein Sensor hinten: unbekannt (Rückraum wird aus dem Abstand vorne geschätzt)
        self.front_free_cm = max(0.0, min(distance(), config.TILE_SIZE_CM))   # er kam von dort
        skew = heading.degrees()
        if skew is None:
            # Kein Schrägstand aus zwei Wänden schätzbar (Raum, eine Wand): wenigstens die eigene Lenkdrehung zurücknehmen
            # (rückwärts ohne Dämpfung, Simulation: Lenkung dreht ihn in der offenen Fläche bis ca. 4° weiter)
            skew = math.degrees(heading.angle)
        fix = 0.0
        if abs(skew) >= config.HEADING_FIX_MIN_DEG:
            fix = -_clamp(skew, config.HEADING_FIX_MAX_DEG)
        gyro_fix = self._gyro_skew(None)        # mit Gyro: Winkel zur Sollrichtung (die Wandschätzung rückwärts führt den Trimm nicht nach)
        if gyro_fix is not None:
            fix = gyro_fix
        self.trace("schräglage", proben=len(heading.samples), geschätzt=skew,
                   encoder_drehung=math.degrees(heading.angle), dreht=fix, richtung=-1)
        if fix:
            self.detail = f"dreht sich {abs(fix):.1f}° gerade"
            self._rotate(fix)
        if last_grid is not None:
            self._settle()
        floor = self._measure_floor()
        return MoveResult(MoveStatus.OK, floor)

    @staticmethod
    def _back_side(side: str, cm: float | None, angle: float) -> float | None:
        """Seitenwert für die Lenkung beim Rückwärtsfahren: der Hebel der Sensoren (cm, positiv wenn der Sensor durch die
        Drehung seit dem Start nach rechts rückt: links +, rechts −) wird doppelt abgezogen, so dass er wie hinter der
        Drehmitte sitzend wirkt (siehe `backward`). angle in rad, positiv = im Uhrzeigersinn gedreht."""
        if cm is None:
            return None
        shift = 2 * config.US_SIDE_AHEAD_CM * math.sin(angle)
        return max(0.0, cm - shift if side == "left" else cm + shift)

    def _front_slips(self, hist: deque, travelled: float, cm: float | None, direction: int = 1) -> bool:
        """Festfahren vorne: sinkt der Abstand vorne über die letzten FRONT_STUCK_DIST_CM cm Encoderstrecke um weniger
        als FRONT_STUCK_RATIO · Strecke, drehen die Ketten durch (Läufe 2026-11-11: 22 cm Encoder, 9,5 cm weniger Abstand).
        hist = (gefahrene cm, Abstand vorne) der Messungen mit Wand in Reichweite. Steigt der Wert (anderes Echo,
        Wandkante), beginnt das Fenster neu. direction -1 = rückwärts: der Abstand wächst statt zu sinken, Vorzeichen gedreht."""
        if cm is None:
            return False
        if hist and direction * (cm - hist[-1][1]) > config.STEER_STEADY_CM:
            hist.clear()
        hist.append((travelled, cm))
        while len(hist) > 1 and travelled - hist[1][0] >= config.FRONT_STUCK_DIST_CM:
            hist.popleft()
        span = travelled - hist[0][0]
        if span < config.FRONT_STUCK_DIST_CM:
            return False
        drop = direction * (hist[0][1] - cm)
        if drop >= config.FRONT_STUCK_RATIO * span:
            return False
        self.trace("rutscht", erwartet=span, gemessen=drop, strecke=span, gefahren=travelled, vorne=cm)
        return True

    def turn_left(self):
        ok = self._turn(-1)
        self.echo_watch.turned()
        return ok

    def turn_right(self):
        ok = self._turn(1)
        self.echo_watch.turned()
        return ok

    def wait(self, seconds: float):
        self._begin("wartet")
        self._float()
        end = self.clock.monotonic() + seconds
        while (left := end - self.clock.monotonic()) > 0:
            self._check()
            self.detail = f"noch {left:.1f} s"
            self.on_change()
            self.clock.sleep(0.05)

    def signal_exit(self):
        """Exit-Bonus (2027 Final 5.6.12): auf der Startkachel still stehen, Identification Light mindestens 5 s an."""
        self._begin("Exit-Licht")
        self._float()
        end = self.clock.monotonic() + config.EXIT_LIGHT_S
        try:
            while (left := end - self.clock.monotonic()) > 0:
                if config.EXIT_LIGHT_MODE == "blink":
                    self._light(config.LIGHT_PERCENT if int(left * 2) % 2 else 0)
                else:
                    self._light(config.LIGHT_PERCENT)
                self._check()
                self.detail = f"noch {left:.1f} s"
                self.on_change()
                self.clock.sleep(0.05)
        finally:
            self._light(0)
        self.set_action("steht am Start")

    def _light(self, percent: int):
        """Identification Light (BrickPi3-LED). Fehlt `led` (Simulation, Tests) oder gibt der Bus einen Fehler, passiert nichts."""
        led = getattr(self.motors, "led", None)
        self.light = percent
        if led is not None:
            try:
                led(percent)
            except OSError:
                pass

    # --- Bausteine --------------------------------------------------------------

    def _begin(self, action: str):
        """Neue Aktion: Der Explorer hat die letzte schon in seine Position übernommen."""
        self._check()
        self._judge_reset()
        self.motion = None
        self.set_action(action)

    def set_action(self, action: str, detail: str = ""):
        self.action = action
        self.detail = detail
        self.on_change()

    def _check(self):
        """Taster oder Zeitlimit: anhalten und die Aktion abbrechen."""
        reason = self._read_interrupt()
        if reason:
            self._float()
            raise RunStopped if reason == "stop" else LackOfProgress
        self._gyro_tick()
        self._vision_tick()
        if self.started_at is not None and self.time() >= config.TIME_LIMIT_S:
            self._float()
            raise TimeUp

    # --- Gyro -------------------------------------------------------------------

    def _dps(self, left: float, right: float):
        self._powered = True
        self._moved_since_yaw = True
        self._cmd_dps = (left, right)
        self.motors.set_dps(left, right)

    def _float(self):
        self._powered = False
        self._cmd_dps = None
        self.motors.float()

    # --- Kamera als Bewegungssinn --------------------------------------------------

    def _vision_tick(self):
        """Konsistenzprüfer fortführen (nur mit Kamera, CAM_ASSIST >= 1): neue Probe, Encoder, Gyro und Befehl ergeben das Urteil. Ändert es sich,
        steht es in der Spur `bewegung_urteil`. Ohne Kamera passiert hier nichts (keine Aufrufe, keine Spur)."""
        feed = self.judge_feed
        if feed is None:
            return
        verdict = feed.tick(self.encoders, self.yaw, self._cmd_dps)
        if verdict.state != self._cam_state:
            self._cam_state = verdict.state
            self.trace("bewegung_urteil", zustand=verdict.state, seit=verdict.since, beleg=verdict.evidence)

    def _judge_reset(self):
        """Prüfer neu beginnen lassen (neue Aktion, nach einem Rückzug, nach dem Umsetzen): ein noch gültiges Urteil löste sonst sofort wieder aus."""
        if self.judge_feed is not None:
            self.judge_feed.reset()
            self._cam_state = "ok"

    def _cam_stuck(self) -> bool:
        """Stufe 2 (CAM_ASSIST >= 2): Die Kamera sagt „festgefahren“ (Ketten laufen, der Roboter steht), während er vorwärts fährt."""
        return (self.judge_feed is not None and config.CAM_ASSIST >= 2 and self._cam_state == "festgefahren"
                and self._cmd_dps is not None and min(self._cmd_dps) > 0)

    def _gyro_tick(self):
        """Gyro abfragen (bei jedem Schleifendurchlauf, FIFO höchstens ca. 2 s alt). Fällt es aus, fährt er wie ohne Gyro weiter."""
        if self.gyro is None:
            return
        value = self.gyro.poll(self._powered)
        if value == GAP:
            self._gyro_gap()
            value = None
        self.yaw = value
        if self.yaw is None:
            if not self._yaw_lost:
                self._yaw_lost = True
                self.trace("gyro_ausfall")
        else:
            self._yaw_seen = self.yaw
            self._moved_since_yaw = self._powered
            if self._yaw_lost:
                self._yaw_lost = False
                self.trace("gyro_zurück")

    def _gyro_gap(self):
        """Das Gyro hat Messungen verloren und sich selbst neu gestartet (FIFO übergelaufen, Sensor neu eingerichtet). Stand der
        Roboter die ganze Lücke über, hat er sich nicht gedreht: die Sollrichtung gilt weiter. Liefen die Motoren, ist der Winkel
        um eine unbekannte Drehung verschoben: Sollrichtung neu festlegen wie nach Lack of Progress (die jetzige Richtung gilt
        als ausgerichtet, die nächste Schätzung aus den Seitenwänden setzt den Trimm ganz)."""
        moved = self._moved_since_yaw or self._powered
        self.trace("gyro_neustart", bewegt=moved, sollrichtung_neu=moved and self.heading_ref is not None)
        if moved:
            self.heading_ref, self.heading_trim, self._trim_set = None, 0.0, False

    def _ref(self) -> float | None:
        """Sollrichtung in Gyro-Grad (Richtung beim Start + Vielfache von 90 + Trimm aus den Seitenwänden); None ohne Gyro."""
        if self.yaw is None:
            return None
        if self.heading_ref is None:
            self.heading_ref = self.yaw
        return self.heading_ref + self.heading_trim

    def _heading_err(self) -> float | None:
        """Wie weit der Roboter von der Sollrichtung abweicht (Grad, positiv = nach rechts gedreht); None ohne Gyro."""
        ref = self._ref()
        return None if ref is None else self.yaw - ref

    def _steer_heading(self) -> float | None:
        """Winkel zur Sollrichtung für `Steering`, nur wenn die Lenkung nach Gyro eingeschaltet ist (GYRO_STEER)."""
        return self._heading_err() if config.GYRO_STEER else None

    def _gyro_skew(self, wall_skew: float | None) -> float | None:
        """Am Fahrtende: Winkel, um den er sich geradedrehen soll (Grad, 0 = nicht drehen), nach Gyro; None ohne Gyro.
        Eine Schätzung aus den Seitenwänden (zwei Wände, Schrägstand zur Gangrichtung) führt die Sollrichtung nach (Trimm,
        langsam und begrenzt): so gleicht sich aus, dass der Start nicht ganz gerade stand."""
        self._gyro_tick()
        if self._ref() is None:
            return None
        if wall_skew is not None:
            wanted = _clamp(self.yaw - wall_skew - self.heading_ref, config.GYRO_TRIM_MAX_DEG)
            gain = config.GYRO_TRIM_GAIN if self._trim_set else config.GYRO_TRIM_FIRST_GAIN     # die erste Schätzung des Laufs zählt stärker
            self._trim_set = True
            self.heading_trim += gain * (wanted - self.heading_trim)
        err = self._heading_err()
        # Unter dem Vorhalt fährt die Drehung gar nicht los (er ist Latenz von Abfrage und Abschalten, kein Ausrollen): echte Läufe 2026-12-01,
        # 27 von 31 Korrekturen standen drei Versuche lang still (0,43 s je Korrektur, ohne Wirkung). Darum nur Winkel, die der Vorhalt übersteigt.
        threshold = max(config.GYRO_FIX_MIN_DEG, self.turn_lead + config.GYRO_FIX_LEAD_MARGIN_DEG)
        fix = -_clamp(err, config.GYRO_FIX_MAX_DEG) if abs(err) >= threshold else 0.0
        self.trace("gyro_schräglage", abweichung=err, wand=wall_skew, trimm=self.heading_trim, dreht=fix)
        return fix

    def _read_interrupt(self) -> str | None:
        """Unterbrechung durch einen Taster (eigene Methode, damit die Aufzeichnung sie mitschreibt)."""
        return self._interrupt

    def _reset_encoder_check(self):
        self._enc_last, self._enc_bad, self._enc_offset = None, [], (0.0, 0.0)

    def _positions(self) -> tuple[float, float]:
        """Encoder lesen, aber Lesefehler des BrickPi3 verwerfen: Springt ein Wert zwischen zwei Lesungen um mehr als ENC_JUMP_DEG
        (körperlich nicht möglich; gemessen: rechts 65323 statt 10966, eine Lesung, 3 von 15 Läufen), bleibt der letzte gute Wert.
        Ohne den Filter meldete er "angekommen" nach 1486 cm Strecke in 0,05 s und stand eine Kachel falsch. Passen ENC_RESYNC_AFTER
        verworfene Lesungen hintereinander zusammen (Ketten von Hand bewegt), gilt der neue Wert mit angepasstem Versatz, die
        gezählte Strecke springt dann nicht. Nur die Fahrcode-Lesungen laufen hierüber; `poll_sensors` (Anzeige im Stand) nicht, es
        wird nicht aufgezeichnet und darf den Zustand des Filters nicht verändern."""
        raw = self.motors.positions()
        raw = self._wait_for_motors() if raw is None else tuple(raw)
        last = self._enc_last
        if last is not None and any(abs(raw[i] - last[i]) > config.ENC_JUMP_DEG for i in (0, 1)):
            bad = self._enc_bad
            if bad and all(abs(raw[i] - bad[-1][i]) <= config.ENC_RESYNC_TOL_DEG for i in (0, 1)):
                bad.append(raw)
            else:
                self._enc_bad = bad = [raw]
            if len(bad) < config.ENC_RESYNC_AFTER:
                self.trace("encoder_ausreisser", roh=list(raw), letzter=list(last), anzahl=len(bad))
                return (last[0] - self._enc_offset[0], last[1] - self._enc_offset[1])
            self._enc_offset = (self._enc_offset[0] + raw[0] - last[0], self._enc_offset[1] + raw[1] - last[1])
        self._enc_bad = []
        self._enc_last = raw
        return (raw[0] - self._enc_offset[0], raw[1] - self._enc_offset[1])

    def _wait_for_motors(self) -> tuple[float, float]:
        """Der BrickPi3 antwortet nicht (Motors baut die Verbindung selbst neu auf): an Ort und Stelle warten, bis er wieder Encoder
        liefert, statt den Lauf abzubrechen. Taster und Zeitlimit wirken weiter (_check); die Wartezeit zählt nicht als Stillstand der
        Ketten (_HoldClock), danach schickt die Fahrschleife ihre Drehzahlen wie vorher."""
        t0 = self.clock.monotonic()
        self._float()
        self.trace("motoren_weg")
        detail, self.detail = self.detail, "BrickPi3 antwortet nicht, wartet"
        self.on_change()
        while (raw := self.motors.positions()) is None:
            self._check()
            self.clock.sleep(config.HARDWARE_WAIT_S)
        waited = self.clock.monotonic() - t0
        self._held_s += waited
        self.detail = detail
        self.trace("motoren_zurück", gewartet=waited)
        return tuple(raw)

    def _travelled(self, l0: float, r0: float) -> float:
        self.encoders = self._positions()
        l, r = self.encoders
        return ((l - l0) + (r - r0) / config.MOTOR_TRIM_RIGHT) / 2 / config.MOTOR_DEG_PER_CM

    def _eff(self, l0: float, r0: float) -> tuple[float, float]:
        """Wirksame Encoder seit dem Start beim Geradeausfahren: die rechte Kette ist um den Kettenfaktor
        schneller befohlen, rechts zählt daher (r − r0) / MOTOR_TRIM_RIGHT (gleicher Weg wie links)."""
        l, r = self.encoders
        return l - l0, (r - r0) / config.MOTOR_TRIM_RIGHT

    @staticmethod
    def _straight(left: float, right: float) -> tuple[float, float]:
        """Drehzahlen beim Geradeausfahren: rechts mal Kettenfaktor (Drift-Ausgleich, nicht beim Drehen)."""
        return left, right * config.MOTOR_TRIM_RIGHT

    def _measure_floor(self) -> TileType:
        """Im Stand: frische Messungen (über die Roboter-Uhr gewartet), die häufigste Farbe gewinnt."""
        tiles = []
        for _ in range(FLOOR_READINGS):
            self.clock.sleep(self.color.integration_s)
            tiles.append(self.color.read_tile())
        self.floor = Counter(tiles).most_common(1)[0][0]
        self.trace("boden", messungen=tiles, ergebnis=self.floor)
        self.on_change()
        return self.floor

    def _turn(self, direction: int):
        """90° drehen, direction +1 = rechts, -1 = links."""
        self._begin("dreht rechts" if direction > 0 else "dreht links")
        values = self._wall_values              # frisch nur direkt nach read_walls, sonst (z.B. 2. Drehung) neu messen
        if values is None:
            values = self.us.read_all(config.US_READINGS)
        self._wall_values = None
        self._center_before_turn(values)
        self.set_action("dreht rechts" if direction > 0 else "dreht links")
        nudge = self._step_nudge(values, direction)
        self._turn_missing = 0.0
        if nudge:
            # Stufendrehung: 45°, kurz vor/zurück (weg von der Wand, die die Ecke streifen würde), 45°
            self.trace("stufendrehung", versatz=nudge, werte=values)
            self._rotate(direction * 45, snap=True)
            self.drive_cm(nudge)
            self._rotate(direction * 45, snap=True)
        else:
            self._rotate(direction * 90, snap=True)
        return self._check_turn(direction)

    def _check_turn(self, direction: int) -> bool:
        """Hat die 90°-Drehung geklappt? Blieb er hängen, dreht er dorthin zurück, wo er herkam (dort war frei)."""
        missing = self._turn_missing
        if self.gyro is not None and self.heading_ref is not None and self.yaw is not None:
            missing = direction * (self.heading_ref + self.heading_trim - self.yaw)
        if not config.OBSTACLE_ASSIST or missing <= config.OBSTACLE_TURN_FAIL_DEG:
            return True
        self.trace("drehung_haengt", richtung=direction, fehlt=missing)
        self.set_action("Drehung hängt", "dreht zurück")
        if self.heading_ref is not None:
            self.heading_ref -= direction * 90
        self._rotate(-direction * max(0.0, 90.0 - missing))
        return False

    def _step_nudge(self, values: dict | None, direction: int) -> float:
        """Bei kleinem Gang: Versatz in cm (+ vor, − zurück) für die Stufendrehung, 0 = in einem Zug drehen. Die Ecke gegenüber der Drehrichtung
        streift bei ca. 45° die Wand auf dieser Seite (Gegenseite offen: vorne frei) bzw. die Wand vorne; vor fährt von der Seitenwand weg,
        zurück von der Wand vorne. Beide Wände (Ecke) oder keine: kein Versatz möglich bzw. nötig. Zurück nur, wenn hinten Platz bekannt ist."""
        if not config.STEP_TURN or values is None or config.TILE_SIZE_CM - config.WALL_THICKNESS_CM >= config.STEP_TURN_GANG_CM:
            return 0.0
        limit = config.WALL_THRESHOLD_CM
        near = lambda v: v is not None and v < limit        # noqa: E731
        front = near(values.get("front"))
        opposite = near(values.get("right" if direction < 0 else "left"))
        if opposite and not front:
            return config.STEP_TURN_NUDGE_CM
        if front and not opposite:
            room = self.rear_free_cm
            return -config.STEP_TURN_NUDGE_CM if room is not None and room >= config.STEP_TURN_NUDGE_CM else 0.0
        return 0.0

    def _rotate(self, deg: float, snap: bool = False):
        """Auf der Stelle drehen, positiv = rechts. Mit Gyro nach Winkel, sonst über die Encoder. snap: eine 90°-Drehung des Explorers,
        sie zielt auf die nächste volle Sollrichtung (Fehler summieren sich nicht), sonst relativ zur jetzigen Richtung."""
        self._wall_values = None
        self._front_fresh = None
        if abs(deg) >= 45:
            self.rear_free_cm = None            # nach einer Drehung steht hinten etwas anderes
            self.front_free_cm = None
        if self.gyro is not None and self._ref() is not None:
            if snap:
                self.heading_ref += deg
                target = self.heading_ref + self.heading_trim
            else:
                target = self.yaw + deg
            if self._rotate_gyro(target):
                return
            # Gyro mitten in der Drehung ausgefallen: den Rest nach Encoder
            deg = target - self._yaw_seen if self._yaw_seen is not None else deg
            self.trace("gyro_rest_encoder", rest=deg)
            if abs(deg) < 1.0:
                return
        elif snap and self.heading_ref is not None:
            # Gyro gerade nicht brauchbar (z.B. eine Lesung ohne Antwort), die Sollrichtung ist aber schon gesetzt: sie dreht trotzdem mit.
            # Sonst steht sie nach dieser 90°-Drehung um 90° falsch, sobald das Gyro wieder Werte liefert (Lenkung nach Gyro und das
            # Geradedrehen am Kachelende zielen dann in die alte Richtung, bis zu GYRO_FIX_MAX_DEG je Kachel).
            self.heading_ref += deg
        self._rotate_encoder(deg)

    def _rotate_gyro(self, target: float) -> bool:
        """Auf den Winkel `target` (Gyro-Grad) drehen: mit normalem Tempo bis `turn_lead` Grad vor dem Ziel, dann stromlos und
        ausrollen lassen (keine Bremse, kein Langsamwerden), danach höchstens GYRO_TURN_RETRIES Nachkorrekturen. Das Vorhalten
        lernt aus dem Überschwingen. False, wenn das Gyro ausfiel (der Rest wird dann nach Encoder gedreht)."""
        for attempt in range(config.GYRO_TURN_RETRIES + 1):
            self._check()
            if self.yaw is None:
                return False
            err = target - self.yaw
            if abs(err) <= config.GYRO_TURN_TOL_DEG:
                break
            direction = 1 if err > 0 else -1
            l0, r0 = self._positions()
            stall = StallWatch(self._stall_clock)
            limit = abs(err) / 90 * config.MOTOR_DEG_PER_90 * 1.6 + 40   # Encoder als Sicherung, falls das Gyro nichts zählt
            lead = self.turn_lead
            if direction * (target - self.yaw) <= lead:
                break                           # der Vorhalt deckt den Rest: losfahren brächte nichts (Latenz), weitere Versuche auch nicht
            while True:
                self._check()
                self.encoders = self._positions()
                if self.yaw is None:
                    self._float()
                    return False
                l, r = self.encoders
                done = direction * ((l - l0) - (r - r0)) / 2
                remaining = direction * (target - self.yaw)
                if remaining <= lead or stall.stalled(self.encoders) or done > limit:
                    break
                speed = config.TURN_SPEED_DPS
                self.trace("drehen_gyro", ziel=target, winkel=self.yaw, rest=remaining, tempo=speed, versuch=attempt, vorhalt=lead)
                self._dps(direction * speed, -direction * speed)
                self.motion = {**(self.motion or {}), "turn_deg": round(direction * done / config.MOTOR_DEG_PER_90 * 90)}
                self.on_change()
                self.clock.sleep(LOOP_S)
            self._float()
            end = self.clock.monotonic() + config.GYRO_TURN_SETTLE_S
            while self.clock.monotonic() < end:     # ausrollen lassen
                self.clock.sleep(LOOP_S)
                self._check()
            if self.yaw is None:
                return False
            over = direction * (self.yaw - target)  # positiv = über das Ziel hinaus
            if attempt == 0 and abs(err) >= 45:
                self.turn_lead = max(0.0, min(config.GYRO_TURN_LEAD_MAX_DEG, lead + 0.5 * over))
            self.trace("gedreht_gyro", ziel=target, winkel=self.yaw, fehler=-over * direction, versuch=attempt,
                       vorhalt=self.turn_lead)
        return True

    def _rotate_encoder(self, deg: float):
        """Auf der Stelle über die Encoder drehen (ohne Gyro), positiv = rechts."""
        direction = 1 if deg > 0 else -1
        target = abs(deg) / 90 * config.MOTOR_DEG_PER_90
        l0, r0 = self._positions()
        stall = StallWatch(self._stall_clock)
        while True:
            self._check()
            self.encoders = self._positions()
            l, r = self.encoders
            done = direction * ((l - l0) - (r - r0)) / 2
            remaining = target - done
            if remaining <= 0 or stall.stalled(self.encoders):
                self._turn_missing += max(0.0, remaining) / config.MOTOR_DEG_PER_90 * 90
                break
            speed = config.TURN_SPEED_DPS
            self.trace("drehen", winkel=deg, ziel=target, gedreht=done, rest=remaining, tempo=speed)
            self._dps(direction * speed, -direction * speed)
            self.motion = {**(self.motion or {}),
                           "turn_deg": round(direction * 90 * done / config.MOTOR_DEG_PER_90)}
            self.on_change()
            self.clock.sleep(LOOP_S)
        self._float()

    def drive_cm(self, cm: float):
        """Gerade nach Encoder fahren (negativ = rückwärts), beide Ketten im Gleichlauf."""
        self._wall_values = None
        self._front_fresh = None
        if cm < 0 and self.rear_free_cm is not None:
            self.rear_free_cm = max(0.0, self.rear_free_cm + cm)
        if self.front_free_cm is not None:
            self.front_free_cm = max(0.0, self.front_free_cm - cm)    # vorwärts verkleinert den freien Raum vorne
        direction = 1 if cm >= 0 else -1
        l0, r0 = self._positions()
        stall = StallWatch(self._stall_clock)
        while True:
            self._check()
            done = direction * self._travelled(l0, r0)
            remaining = abs(cm) - done
            if remaining <= 0 or stall.stalled(self.encoders):
                break
            speed = config.DRIVE_SPEED_DPS
            el, er = self._eff(l0, r0)
            corr = _clamp(config.STEER_ENC_K * (el - er), config.STEER_MAX_DPS)
            self.trace("strecke", ziel=cm, gefahren=done, rest=remaining, tempo=speed, korrektur=corr)
            self._dps(*self._straight(direction * speed - corr, direction * speed + corr))
            self.on_change()
            self.clock.sleep(LOOP_S)
        self._float()
