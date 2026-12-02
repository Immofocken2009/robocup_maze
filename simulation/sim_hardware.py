"""Fahrphysik für die Simulation: der echte Fahrcode (hardware/robot.py) fährt gegen nachgebildete Hardware.

SimBody          - der Roboter im Labyrinth: Position (cm), Blickrichtung, zwei Ketten mit Wandkontakt,
                   dazu der Schiedsrichter (besuchte Kacheln, Lack of Progress)
SimClock         - Sim-Zeit: sleep() rechnet die Physik weiter und bremst auf das eingestellte Tempo
SimMotors, SimUltrasonic, SimColorSensor - dieselben Methoden wie hardware/motors.py, ultrasonic.py,
                   color_sensor.py
SimHardware      - alles zusammen für ein Labyrinth
SimDrivingRobot  - der echte RealRobot, der vor jeder Aktion auf Start / Pause / Schritt wartet

Koordinaten in cm: x nach Osten, y nach Norden, Kachel (i, j) liegt bei [30·i, 30·i+30] × [30·j, 30·j+30].
Blickrichtung in Grad im Uhrzeigersinn, 0 = Norden (wie Dir: N = 0, E = 1, ...).
"""
import math
import random
from collections import Counter, defaultdict
from collections.abc import Callable

import config
from hardware.color_sensor import COLOR_TO_TILE, ColorSensor, build_calibration, features
from hardware.gyro import GyroIntegrator, status_of
from hardware.robot import RealRobot
from hardware.ultrasonic import SIDES, Ultrasonic
from navigation.maze_map import Dir, Pos, TileType
from simulation.sim_robot import SimController, SimWorld

TILE = config.TILE_SIZE_CM
WALL_HALF = config.WALL_THICKNESS_CM / 2
LENGTH, WIDTH = config.ROBOT_LENGTH_CM, config.ROBOT_WIDTH_CM
PHYSICS_DT = 0.01           # Sim-Schritt in s (so lang wie ein Takt der Regelschleifen)
MOTOR_TAU_S = 0.05          # so schnell folgt die Drehzahl dem Befehl (Regelung im BrickPi3), gemessen 2026-11-10: ca. 0,055 s
MOTOR_LATENCY_S = 0.030     # Verzögerung, bis ein Motorbefehl wirkt (Schleife, BrickPi3-Nachricht): aus den Drehungen der Läufe 2026-12-01 (15:06, 15:10): nach dem Abschalten
                            # sind 32 °/s in den ersten 50 ms, 5,5 °/s in den nächsten 50 ms und nach 0,1 s ca. 0 gemessen, und er dreht nach dem letzten Gyro-Wert noch 2,9° weiter
MOTOR_TAU_FLOAT_TURN_S = 0.022  # stromlos nach dem Drehen auf der Stelle (zusammen mit MOTOR_LATENCY_S; Ausrollen vorher mit 0,012 s zu kurz für das Drehen)
MOTOR_TAU_FLOAT_S = 0.012   # stromlos (Befehl 0): Ausrollen ca. 2-4 Encodergrad bei 183-244 dps (gemessen 2026-11-10)
# Kettenabstand so gewählt, dass MOTOR_DEG_PER_90 genau 90° ergibt: die Simulation fährt "wie eingemessen"
TRACK_CM = 4 * config.MOTOR_DEG_PER_90 / config.MOTOR_DEG_PER_CM / math.pi
US_CONE_DEG = 15.0          # halber Öffnungswinkel des Schallkegels
US_NOISE_CM = 0.4           # Messrauschen beim Fahren (Standardabweichung, gemessen 2026-11-10: 0,42), wenn eingeschaltet
US_NOISE_STILL_CM = 0.03    # im Stand (gemessen 2026-11-10: 0,01-0,03)
GYRO_LAG_S = 0.012          # Verzögerung der Drehrate im Chip (Tiefpass 44 Hz, FIFO, Abfrage): der Winkel hinkt der wahren Richtung so lange hinterher (aus den Läufen 2026-12-01, geschätzt)
GYRO_BIAS_SIM_DPS = 0.8     # Gyro (nur mit Rauschen): Nullpunkt des Chips (roh, MPU-6050 typisch unter 1-2 °/s)
GYRO_BIAS_DRIFT_DPS_S = 0.002   # Nullpunkt wandert langsam (Temperatur), °/s je Sim-Sekunde
GYRO_NOISE_DPS = 0.15       # Rauschen je Messung (Standardabweichung, 200 Hz mit Tiefpass)
GYRO_SCALE_ERR = 0.003      # Rest-Skalierungsfehler nach dem Einmessen (von Hand 360,4° und 361,9° je Umdrehung = 0,1 und 0,5 %, eingetragen 0,3 %)
GYRO_BIAS_START_ERR_DPS = 0.2   # Fehler des Nullpunkts, den der Roboter vor dem Start gemessen hat
US_DROPOUT = 0.003          # Anteil Messungen ohne Echo, wenn Rauschen eingeschaltet (gemessen 2026-11-10: 0-0,7 %)
# Schlupf: streut um den eingemessenen Wert (MOTOR_DEG_PER_CM und MOTOR_DEG_PER_90 enthalten den mittleren Schlupf)
SLIP_MAX = 0.03             # die Ketten rutschen unterschiedlich, bis 3 % Unterschied
DRIVE_SLIP = 0.12           # beim Geradeausfahren (normales Tempo) legt er 12 % weniger zurück, als die Encoder zählen
                            # (gemessen 2026-11-10: Abstand vorne sinkt um 0,87 der Encoderstrecke; MOTOR_DEG_PER_CM
                            # wurde mit halbem Tempo eingemessen). Drehen ist davon nicht betroffen (eingemessen).
DRIFT_BIAS = 0.043          # rechte Kette macht immer so viel weniger Weg: 10° nach rechts auf 98,5 cm bei gleichen Encodern
                            # (gemessen 2026-11-04); die Lenkung hält im Mittel ca. 4-6° je Kachel dagegen (Logs 2026-11-10)
CORNER_SOFT_CM = 0.03       # Drehen auf der Stelle: so tief muss eine Ecke in die Wand drücken, bevor die Ketten durchrutschen
                            # (er dreht dann nicht mehr). Keine Messung: so abgestimmt, dass er in der Sackgasse bei 2,7 cm
                            # Versatz und 4 cm Abstand vorne wie am echten Roboter hängen bleibt, bei 1,5 cm nicht.
TURN_SKID = 0.04            # Drehungen streuen bis ±4 % um den eingemessenen Wert
TILE_COLORS = {tile: name for name, tile in COLOR_TO_TILE.items()}
RAW = {"white": (900, 850, 700, 2500), "black": (60, 60, 50, 170), "blue": (150, 300, 600, 1000),
       "silver": (1300, 1250, 1050, 3700), "red": (900, 250, 200, 1300)}   # Rohwerte, zugleich Kalibrierung

Segment = tuple[float, float, float, float]


# --- Geometrie ------------------------------------------------------------------------

def _closest(px: float, py: float, seg: Segment) -> tuple[float, float]:
    ax, ay, bx, by = seg
    vx, vy = bx - ax, by - ay
    t = max(0.0, min(1.0, ((px - ax) * vx + (py - ay) * vy) / (vx * vx + vy * vy)))
    return ax + t * vx, ay + t * vy


def _dist(px: float, py: float, seg: Segment) -> float:
    # wie math.hypot(px - qx, py - qy) mit (qx, qy) = _closest(px, py, seg), eingesetzt (wird sehr oft aufgerufen; gleiche Rechnung, gleiches Ergebnis)
    ax, ay, bx, by = seg
    vx, vy = bx - ax, by - ay
    t = max(0.0, min(1.0, ((px - ax) * vx + (py - ay) * vy) / (vx * vx + vy * vy)))
    return math.hypot(px - (ax + t * vx), py - (ay + t * vy))


def _wall_segments(world: SimWorld) -> list[Segment]:
    """Alle Wände, aneinanderstoßende Stücke zu durchgehenden Wänden zusammengefasst
    (die Fugen sind keine Kanten, an denen ein Echo entsteht)."""
    lines: dict[tuple[str, float], list[tuple[float, float]]] = defaultdict(list)
    for i, j in world.tiles:
        x0, y0 = i * TILE, j * TILE
        edges = {Dir.N: ("h", y0 + TILE, x0), Dir.S: ("h", y0, x0), Dir.W: ("v", x0, y0), Dir.E: ("v", x0 + TILE, y0)}
        for d, (kind, at, start) in edges.items():
            if world.wall((i, j), d):
                lines[(kind, at)].append((start, start + TILE))
    segments = []
    for (kind, at), spans in lines.items():
        spans = sorted(set(spans))
        a, b = spans[0]
        for c, e in spans[1:] + [(math.inf, math.inf)]:
            if c <= b:
                b = max(b, e)
                continue
            segments.append((a, at, b, at) if kind == "h" else (at, a, at, b))
            a, b = c, e
    return sorted(segments)


def _near(world: SimWorld, segments: list[Segment]) -> dict[Pos, list[Segment]]:
    """Wände in der Umgebung jeder Kachel (3 × 3), damit die Kollisionsprüfung schnell bleibt."""
    near = {}
    for i, j in world.tiles:
        x0, x1, y0, y1 = (i - 1) * TILE - 1, (i + 2) * TILE + 1, (j - 1) * TILE - 1, (j + 2) * TILE + 1
        near[(i, j)] = [s for s in segments
                        if max(s[0], s[2]) >= x0 and min(s[0], s[2]) <= x1
                        and max(s[1], s[3]) >= y0 and min(s[1], s[3]) <= y1]
    return near


# Punkte auf dem Umriss des Roboters (quer, längs), für die Kollisionsprüfung
_OUTLINE = [(qx * WIDTH / 2, qy * LENGTH / 2)
            for qx, qy in ((-1, 1), (0, 1), (1, 1), (1, .5), (1, 0), (1, -.5), (1, -1), (0, -1),
                           (-1, -1), (-1, -.5), (-1, 0), (-1, .5))]
# Kein Punkt des Roboters liegt weiter als die halbe Diagonale von der Mitte weg. Eine Wand, deren Abstand zur Mitte größer ist als das
# plus WALL_HALF plus Reserve, kann keinen Umrisspunkt und mit keinem Wandende den Roboter treffen: _collides überspringt sie (gleiches Ergebnis, schneller).
_REACH = math.hypot(WIDTH / 2, LENGTH / 2) + WALL_HALF + 1.0


# --- Roboter im Labyrinth --------------------------------------------------------------

class SimBody:
    def __init__(self, world: SimWorld):
        self.world = world
        self.x = (world.start[0] + 0.5) * TILE
        self.y = (world.start[1] + 0.5) * TILE
        self.heading = 90.0 * int(world.start_dir)
        self.command = [0.0, 0.0]       # befohlene Drehzahl (dps), links / rechts, positiv = vorwärts
        self.pending: list[tuple[float, list[float], bool]] = []    # Befehle, die erst nach MOTOR_LATENCY_S wirken: (Zeit, Drehzahlen, stromlos)
        self.speed = [0.0, 0.0]         # tatsächliche Drehzahl
        self.encoder = [0.0, 0.0]
        self.floating = True
        self.slip_on = False
        self._slip = [0.0, 0.0]
        self._turn_err = 0.0
        self.rng = random.Random()
        self.segments = _wall_segments(world)
        self.near = _near(world, self.segments)
        # Schiedsrichter
        self.time = 0.0
        self.tile: Pos = world.start
        self.entered_at = 0.0
        self.visits: Counter[Pos] = Counter({world.start: 1})
        self.lop = 0
        self.on_event: Callable[[str], None] = lambda text: None

    # Umrechnung Roboter -> Labyrinth
    def _axes(self, heading: float) -> tuple[float, float, float, float]:
        h = math.radians(heading)
        return math.sin(h), math.cos(h), math.cos(h), -math.sin(h)    # vorwärts (x, y), rechts (x, y)

    def point(self, lateral: float, ahead: float, x=None, y=None, heading=None) -> tuple[float, float]:
        fx, fy, rx, ry = self._axes(self.heading if heading is None else heading)
        x = self.x if x is None else x
        y = self.y if y is None else y
        return x + lateral * rx + ahead * fx, y + lateral * ry + ahead * fy

    def tile_at(self, x: float, y: float) -> Pos:
        return int(x // TILE), int(y // TILE)

    def floor_at(self, x: float, y: float) -> TileType:
        return self.world.tiles.get(self.tile_at(x, y), TileType.NORMAL)

    def _segments_near(self, x: float, y: float) -> list[Segment]:
        return self.near.get(self.tile_at(x, y), self.segments)

    # --- Sensoren --------------------------------------------------------------------

    def sensor_pose(self, side: str) -> tuple[float, float, float, float]:
        """Ultraschall: Position und Blickrichtung (Einheitsvektor)."""
        fx, fy, rx, ry = self._axes(self.heading)
        if side == "front":
            px, py = self.point(0, LENGTH / 2 - config.US_FRONT_INSET_CM)
            return px, py, fx, fy
        sign = -1 if side == "left" else 1
        px, py = self.point(sign * (WIDTH / 2 - config.US_SIDE_INSET_CM), config.US_SIDE_AHEAD_CM)
        return px, py, sign * rx, sign * ry

    def distance(self, side: str) -> float:
        """Erstes Echo im Schallkegel. Jede Wand antwortet höchstens mit ihrem nächsten Punkt:
        dem Lotfußpunkt (dort spiegelt sie den Schall zurück) oder dem zugewandten Wandende.
        Flach gestreifte Wände antworten nicht. Am Wandende kriecht der Wert beim Vorbeifahren
        langsam hoch, bis das Ende den Kegel verlässt."""
        px, py, dx, dy = self.sensor_pose(side)
        cos_half = math.cos(math.radians(US_CONE_DEG))
        best = math.inf
        for seg in self.segments:
            qx, qy = _closest(px, py, seg)
            wx, wy = qx - px, qy - py
            d = math.hypot(wx, wy)
            if d > 1e-9 and (wx * dx + wy * dy) / d >= cos_half:
                best = min(best, d)
        return best - WALL_HALF

    def color_point(self) -> tuple[float, float]:
        return self.point(0, LENGTH / 2 - config.COLOR_INSET_CM)

    # --- Physik ----------------------------------------------------------------------

    def step(self, dt: float):
        self.time += dt
        while self.pending and self.pending[0][0] <= self.time + 1e-9:
            _, self.command, self.floating = self.pending.pop(0)
        for i in (0, 1):
            tau = MOTOR_TAU_S if self.command[i] else (MOTOR_TAU_FLOAT_TURN_S if self.speed[0] * self.speed[1] < 0 else MOTOR_TAU_FLOAT_S)
            self.speed[i] += (self.command[i] - self.speed[i]) * min(1.0, dt / tau)
        if abs(self.speed[0]) < 1e-3 and abs(self.speed[1]) < 1e-3:
            self.speed = [0.0, 0.0]
            return
        if self.slip_on:
            self._slip = [min(SLIP_MAX, max(0.0, s + self.rng.gauss(0, 0.002))) for s in self._slip]
            self._turn_err = min(TURN_SKID, max(-TURN_SKID, self._turn_err + self.rng.gauss(0, 0.003)))

        ground = []
        for i in (0, 1):
            lost = (self._slip[i] + (DRIFT_BIAS if i == 1 else 0.0)) if self.slip_on else 0.0
            v = self.speed[i] / config.MOTOR_DEG_PER_CM * (1 - lost)
            if v and self._track_blocked(i, 1 if v > 0 else -1):
                v = 0.0
                self.speed[i] = 0.0         # Kette steht an der Wand, Motor blockiert
            ground.append(v)

        turn = (ground[0] - ground[1]) / TRACK_CM          # rad/s, im Uhrzeigersinn
        if self.slip_on:
            turn *= 1 + self._turn_err
        v = (ground[0] + ground[1]) / 2
        if self.slip_on:
            v *= 1 - DRIVE_SLIP
        heading = self.heading + math.degrees(turn * dt)
        mid = math.radians((self.heading + heading) / 2)
        if self._move(v * dt * math.sin(mid), v * dt * math.cos(mid), heading):
            for i in (0, 1):
                self.encoder[i] += self.speed[i] * dt
        else:
            self.speed = [0.0, 0.0]
        self._referee()

    def _track_blocked(self, track: int, direction: int) -> bool:
        """Stößt die Kette (links = 0, rechts = 1) vorne bzw. hinten an eine Wand?"""
        lateral = (-1 if track == 0 else 1) * WIDTH / 2
        px, py = self.point(lateral, direction * (LENGTH / 2 + 0.3))
        return any(_dist(px, py, seg) < WALL_HALF for seg in self._segments_near(self.x, self.y))

    def _collides(self, x: float, y: float, heading: float, soft: float = 0.0) -> Segment | None:
        """soft: so tief darf eine Ecke in die Wand drücken (Wand gibt nach), ohne dass es als Kollision zählt."""
        fx, fy, rx, ry = self._axes(heading)
        points = [(x + a * rx + b * fx, y + a * ry + b * fy) for a, b in _OUTLINE]
        reach = _REACH + max(0.0, -soft)
        for seg in self._segments_near(x, y):
            if _dist(x, y, seg) > reach:
                continue                    # zu weit weg (siehe _REACH)
            if any(_dist(px, py, seg) < WALL_HALF - soft for px, py in points):
                return seg
            for ex, ey in ((seg[0], seg[1]), (seg[2], seg[3])):     # Wandende (Kappe, Radius WALL_HALF) im Roboter
                lat = (ex - x) * rx + (ey - y) * ry
                lon = (ex - x) * fx + (ey - y) * fy
                gap = math.hypot(max(abs(lat) - WIDTH / 2, 0.0), max(abs(lon) - LENGTH / 2, 0.0))
                if gap < WALL_HALF - soft:
                    return seg
        return None

    def _move(self, dx: float, dy: float, heading: float) -> bool:
        """Bewegen; an einer Wand entlangrutschen oder von ihr weggeschoben werden. False = steckt fest."""
        seg = self._collides(self.x + dx, self.y + dy, heading)
        if seg is None:
            self.x, self.y, self.heading = self.x + dx, self.y + dy, heading
            return True
        if (abs(heading - self.heading) > 0.3 and math.hypot(dx, dy) < 0.05
                and self._collides(self.x + dx, self.y + dy, heading, CORNER_SOFT_CM)):
            return True     # Drehen auf der Stelle, Ecke streift die Wand: Ketten rutschen, Encoder zählen, er dreht nicht
        ux, uy = seg[2] - seg[0], seg[3] - seg[1]
        length = math.hypot(ux, uy)
        ux, uy = ux / length, uy / length
        along = dx * ux + dy * uy
        qx, qy = _closest(self.x, self.y, seg)
        nx, ny = self.x - qx, self.y - qy
        n = math.hypot(nx, ny) or 1.0
        nx, ny = nx / n * 0.3, ny / n * 0.3
        for x, y, h in ((self.x + along * ux, self.y + along * uy, heading),
                        (self.x + dx + nx, self.y + dy + ny, heading),
                        (self.x + along * ux, self.y + along * uy, self.heading)):
            if self._collides(x, y, h) is None:
                self.x, self.y, self.heading = x, y, h
                return True
        return False

    def _referee(self):
        """Kachel besucht, wenn die Robotermitte darauf ist (mehr als der halbe Roboter)."""
        tile = self.tile_at(self.x, self.y)
        if tile == self.tile:
            return
        tiles = self.world.tiles
        if tiles.get(self.tile) is TileType.BLUE and self.time - self.entered_at < config.BLUE_WAIT_S:
            self.lop += 1
            self.on_event(f"blaue Kachel {self.tile} vor {config.BLUE_WAIT_S:g} s verlassen: Lack of Progress")
        self.tile = tile
        self.entered_at = self.time
        self.visits[tile] += 1
        if tiles.get(tile) is TileType.BLACK:
            self.lop += 1
            self.on_event(f"schwarze Kachel {tile} befahren: Lack of Progress")


# --- Nachgebildete Hardware --------------------------------------------------------------

class SimClock:
    """Sim-Zeit für RealRobot. sleep() rechnet die Physik weiter; mit Steuerung auch Pause und Tempo."""

    def __init__(self, body: SimBody, controller: SimController | None = None,
                 on_tick: Callable[[], None] | None = None):
        self.body = body
        self.controller = controller
        self.on_tick = on_tick or (lambda: None)
        self.t = 0.0
        self._unpaced = 0.0         # Sim-Zeit, für die noch nicht in Echtzeit gewartet wurde

    def monotonic(self) -> float:
        return self.t

    def sleep(self, seconds: float):
        end = self.t + seconds
        while self.t < end - 1e-9:
            if self.controller:
                self.controller.wait_running()
            dt = min(PHYSICS_DT, end - self.t)
            self.body.step(dt)
            self.t += dt
            if self.controller:
                self._unpaced += dt
                if self._unpaced / self.controller.speed >= 0.01:
                    self.controller.sleep(self._unpaced)
                    self._unpaced = 0.0
        self.on_tick()


class SimMotors:
    def __init__(self, body: SimBody):
        self.body = body

    def set_dps(self, left: float, right: float):
        self.body.pending.append((self.body.time + MOTOR_LATENCY_S, [float(left), float(right)], False))

    def positions(self) -> tuple[float, float]:
        return tuple(self.body.encoder)

    def power(self) -> tuple[int | None, int | None]:
        if self.body.floating:
            return None, None
        return tuple(round(max(-100.0, min(100.0, c / 10))) for c in self.body.command)

    def stop(self):
        self.set_dps(0, 0)

    def float(self):
        self.body.pending.append((self.body.time + MOTOR_LATENCY_S, [0.0, 0.0], True))

    def led(self, percent: int):
        self.body.led = percent         # Identification Light (nur Anzeige)

    def battery(self) -> float:
        return 12.0

    def close(self):
        self.float()


class SimUltrasonic:
    median = Ultrasonic.median          # gleiche Auswertung wie beim echten Sensor
    median_fast = Ultrasonic.median_fast
    read_all = Ultrasonic.read_all

    def __init__(self, body: SimBody, clock: SimClock):
        self.body = body
        self.clock = clock
        self.noise = False
        self.rng = random.Random()
        self.last: dict[str, float | None] = {side: None for side in SIDES}
        self._last_ping = -math.inf
        self.calibration = None         # die Simulation misst ohne Fehler, keine Kalibrierung
        self.warning = None
        self.dead: set[str] = set()     # ausgefallene Sensoren (Kabel ab): kein Echo, auch nicht an einer Wand (Tests, Vergleichsläufe)

    def ready(self) -> bool:
        return self.clock.monotonic() - self._last_ping >= config.US_CYCLE_S

    def measure(self, side: str) -> float | None:
        pause = config.US_CYCLE_S - (self.clock.monotonic() - self._last_ping)
        if pause > 0:
            self.clock.sleep(pause)
        self._last_ping = self.clock.monotonic()
        cm = None if side in self.dead else self.body.distance(side)
        if cm is not None and self.noise:
            still = not any(self.body.speed)
            cm = None if self.rng.random() < US_DROPOUT else cm + self.rng.gauss(
                0, US_NOISE_STILL_CM if still else US_NOISE_CM)
        if cm is not None and cm > config.US_MAX_DISTANCE_CM:
            cm = None
        self.last[side] = cm
        return cm

    def close(self):
        pass


class SimColorSensor:
    read_color = ColorSensor.read_color     # gleiche Auswertung wie beim echten Sensor
    read_tile = ColorSensor.read_tile

    def __init__(self, body: SimBody, clock: SimClock):
        self.body = body
        self.clock = clock
        self.integration_s = max(1, round(config.COLOR_INTEGRATION_MS / 2.4)) * 0.0024
        white_c = RAW["white"][3]
        stats = {}      # synthetische Streuung: 3 % der Merkmale (die Simulation misst ohne Fehler)
        for name, raw in RAW.items():
            f = features(raw, white_c)
            stats[name] = {"mean": list(f), "std": [0.03 * x for x in f]}
        self.calibration = build_calibration(RAW, stats)
        self.warning = None
        self.last_raw: tuple[int, int, int, int] | None = None
        self.last_color: str | None = None

    def read_raw(self) -> tuple[int, int, int, int]:
        self.last_raw = RAW[TILE_COLORS[self.body.floor_at(*self.body.color_point())]]
        return self.last_raw

    def close(self):
        pass


class SimGyro:
    """Gyro für die Fahrphysik, gleiche Schnittstelle wie hardware/gyro.Gyro (poll, restart, status, close).

    Jeder poll() zerlegt die vergangene Sim-Zeit in Messungen mit GYRO_RATE_HZ und füttert den echten GyroIntegrator
    (Nullpunkt-Nachführung eingeschlossen). Die Rohwerte sind mit dem Kehrwert von GYRO_SIGN * GYRO_SCALE vorverzerrt,
    der Integrator liefert also den wahren Winkel plus Fehler. Der Nullpunkt gilt von Anfang an (Roboter stand vor dem Start still).
    Mit `noise`: Nullpunkt, Drift, Rauschen und Skalierungsfehler; ohne: perfekt."""

    def __init__(self, body: "SimBody", clock: "SimClock"):
        self.body = body
        self.clock = clock
        self.noise = False
        self.integrator = GyroIntegrator()
        self.fault = ""
        self.overflows = 0
        self.errors = 0
        self._bias_true = 0.0
        self._last_t = clock.monotonic()
        self._last_heading = body.heading
        self._hist: list[tuple[float, float]] = [(self._last_t, body.heading)]   # (Zeit, Richtung) bei jedem poll, für GYRO_LAG_S
        self.apply_noise(False)

    def apply_noise(self, on: bool):
        """Fehler ein/aus; setzt den Nullpunkt des Roboters wie nach dem Stillstehen vor dem Start."""
        self.noise = on
        self._bias_true = GYRO_BIAS_SIM_DPS if on else 0.0
        self.integrator.bias = self._bias_true + (GYRO_BIAS_START_ERR_DPS if on else 0.0)
        self.integrator.bias_valid = True

    def restart(self):
        self.fault = ""

    def poll(self, powered: bool) -> float | None:
        t = self.clock.monotonic()
        self._hist.append((t, self.body.heading))
        del self._hist[:-8]
        heading = self._lagged(t - GYRO_LAG_S)      # der Chip meldet die Richtung von vor GYRO_LAG_S
        dt = t - self._last_t
        rate_hz = config.GYRO_RATE_HZ
        if dt <= 1e-9:
            self._last_heading = heading        # Richtung ohne vergangene Zeit geändert (Test setzt den Körper um): kein Drehen
        else:
            n = int(dt * rate_hz + 1e-9)
            if n >= 1:                          # weniger als eine Messung: Zeit und Drehung bleiben bis zum nächsten poll stehen
                true_rate = (heading - self._last_heading) * rate_hz / n     # die n Messungen summieren genau die Drehung
                k = 1.0 / (self.integrator.sign * self.integrator.scale)
                samples = []
                for _ in range(n):
                    meas = true_rate
                    if self.noise:
                        self._bias_true += GYRO_BIAS_DRIFT_DPS_S / rate_hz
                        meas = true_rate / (1 + GYRO_SCALE_ERR) + self.body.rng.gauss(0, GYRO_NOISE_DPS)
                    samples.append(meas * k + self._bias_true)
                self.integrator.feed(samples, powered)
                self._last_t, self._last_heading = t, heading
        if self.fault or self.integrator.fault:
            return None
        return self.integrator.angle if self.integrator.bias_valid else None

    def _lagged(self, t: float) -> float:
        """Richtung zur Zeit t (linear zwischen den letzten poll-Zeitpunkten)."""
        h = self._hist
        if t <= h[0][0]:
            return h[0][1]
        for (t0, a), (t1, b) in zip(h, h[1:]):
            if t0 <= t <= t1:
                return a + (b - a) * (t - t0) / (t1 - t0) if t1 > t0 else b
        return h[-1][1]

    def status(self) -> dict:
        return status_of(self.integrator, self.fault, self.overflows, self.errors)

    def close(self):
        pass


class SimHardware:
    """Nachgebildete Hardware für ein Labyrinth."""

    def __init__(self, world: SimWorld, controller: SimController | None = None,
                 noise: bool = False, slip: bool = False, on_tick: Callable[[], None] | None = None):
        self.body = SimBody(world)
        self.clock = SimClock(self.body, controller, on_tick)
        self.motors = SimMotors(self.body)
        self.ultrasonic = SimUltrasonic(self.body, self.clock)
        self.color = SimColorSensor(self.body, self.clock)
        self.gyro = SimGyro(self.body, self.clock)
        self.gyro_enabled = config.GYRO_ENABLED    # False: SimDrivingRobot fährt ohne Gyro (Vergleichsläufe)
        self.set_noise(noise)
        self.set_slip(slip)

    def set_noise(self, on: bool):
        self.ultrasonic.noise = on
        self.gyro.apply_noise(on)

    def set_slip(self, on: bool):
        self.body.slip_on = on

    def pose(self) -> dict:
        """Für die Anzeige: Mitte in Kacheln (Kachel i = Wert i) und Drehung in Vierteln."""
        b = self.body
        return {"x": b.x / TILE - 0.5, "y": b.y / TILE - 0.5, "angle": b.heading / 90}

    def beams(self) -> list[dict]:
        """Ultraschall-Strahlen für die Anzeige, in Kacheln (Ecke unten links = 0, 0)."""
        result = []
        for side in SIDES:
            px, py, dx, dy = self.body.sensor_pose(side)
            cm = self.ultrasonic.last[side]
            reach = cm if cm is not None else config.US_MAX_DISTANCE_CM
            result.append({"x0": px / TILE, "y0": py / TILE, "x1": (px + dx * reach) / TILE,
                           "y1": (py + dy * reach) / TILE, "echo": cm is not None})
        return result


class SimDrivingRobot(RealRobot):
    """Der echte Fahrcode. Wartet vor jeder Aktion auf Start / Pause / Schritt der Webseite."""

    def __init__(self, hardware: SimHardware, controller: SimController | None = None,
                 on_change: Callable[[], None] | None = None):
        super().__init__(hardware.motors, hardware.ultrasonic, hardware.color,
                         on_change=on_change, clock=hardware.clock,
                         gyro=hardware.gyro if hardware.gyro_enabled else None)
        self.controller = controller
        self.actions = 0

    def _begin(self, action: str):
        if self.controller:
            self.controller.wait_turn()
        self.actions += 1
        super()._begin(action)
