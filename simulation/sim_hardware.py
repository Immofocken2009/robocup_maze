"""Fahrphysik für die Simulation: der echte Fahrcode (hardware/robot.py) fährt gegen nachgebildete Hardware.

SimBody          - der Roboter im Labyrinth: Position (cm), Blickrichtung, zwei Ketten mit Wandkontakt,
                   dazu der Schiedsrichter (besuchte Kacheln, Lack of Progress)
SimClock         - Sim-Zeit: sleep() rechnet die Physik weiter und bremst auf das eingestellte Tempo
SimMotors, SimUltrasonic, SimColorSensor - dieselben Methoden wie hardware/motors.py, ultrasonic.py,
                   color_sensor.py
SimCamera        - Kamera vorne ohne Bilder: Bewegungsproben aus den wahren Bewegungen (Fehlerinjektion im SimBody: stuck, snag_on_turn, slip_back, blind)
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
from hardware.vision_link import VisionLink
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
# Kamera vorne (SimCamera): Platzhalterwerte, später aus dem Messvertrag M1-M5 (plaene/kamera_fahrverhalten/04_fusion_und_reaktion.md 4.8)
CAM_FPS = 15                    # Proben je Sekunde Sim-Zeit
CAM_PX_PER_DEG = 5.48           # Bildverschiebung je Grad Drehung, 320 px Breite (01_ausgangslage 1.2)
CAM_AHEAD_CM, CAM_RIGHT_CM = 8.25, 4.75     # Lage der Kamera zur Drehmitte (vor / rechts), 01_ausgangslage 1.4
CAM_LATENCY_S = 0.05            # Platzhalter M5: Aufnahme -> poll
CAM_DX_NOISE, CAM_DY_NOISE, CAM_ZOOM_NOISE = 3.0, 3.0, 0.01     # Platzhalter M2: Rauschen (Standardabweichung, px/s bzw. 1/s), nur mit noise
CAM_NO_TEXTURE = 0.10           # Platzhalter M1: Anteil Proben ohne Gefüge (dx, dy, zoom = None), nur mit noise
CAM_MIN_WALL_CM = 2.0           # kleinster Wandabstand für die Rechnung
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
        # Fehlerinjektion (Standard aus, dann ist die Physik bitgleich wie ohne): stuck / snag_on_turn / slip_back / blind
        self.observers: list[Callable[[], None]] = []   # werden nach jedem Physikschritt gerufen (SimCamera)
        self._stuck: list[tuple[float, float]] = []
        self._blind: list[tuple[float, float]] = []
        self._snag_turn = 0             # n-te Drehung verhakt (0 = aus)
        self._turns = 0                 # bisher begonnene Drehungen auf der Stelle
        self._spin_dir = 0              # +1 im Uhrzeigersinn, -1 dagegen, 0 keine Drehung
        self._snagged = False
        self._slip_back = 0.0
        self.segments = _wall_segments(world)
        self.near = _near(world, self.segments)
        self.obstacles = world.obstacles
        self.contacts = 0               # wie oft er neu an ein Hindernis gestoßen ist
        self._contact_at = -math.inf
        self._hit_obstacle = False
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
        best -= WALL_HALF
        for ox, oy, r in self.obstacles:        # wie eine Wand: der nächste Punkt der runden Fläche, wenn sie in den Kegel ragt
            wx, wy = ox - px, oy - py
            d = math.hypot(wx, wy)
            if d <= r:
                continue
            off = math.acos(max(-1.0, min(1.0, (wx * dx + wy * dy) / d))) - math.asin(r / d)
            if off <= math.radians(US_CONE_DEG):
                best = min(best, d - r)
        return best

    def color_point(self) -> tuple[float, float]:
        return self.point(0, LENGTH / 2 - config.COLOR_INSET_CM)

    # --- Physik ----------------------------------------------------------------------

    # --- Fehlerinjektion ---------------------------------------------------------------

    def stuck(self, t0: float, t1: float):
        """Von Sim-Zeit t0 bis t1: Ketten drehen, Roboter steht, Encoder zählen."""
        self._stuck.append((t0, t1))

    def snag_on_turn(self, n: int):
        """Bei der n-ten Drehung auf der Stelle (1 = erste) dreht er um die hintere Ecke auf der Drehseite statt um die Mitte;
        Encoder zählen wie bei einer Drehung um die Mitte, Gyro/Kamera sehen die tatsächliche Bewegung."""
        self._snag_turn = n

    def slip_back(self, p: float):
        """Rückwärtsfahrt rutscht: legt nur den Anteil (1 - p) der Kettenstrecke zurück, Encoder zählen voll."""
        self._slip_back = p

    def blind(self, t0: float, t1: float):
        """Von Sim-Zeit t0 bis t1 liefert die Kamera health != "ok"."""
        self._blind.append((t0, t1))

    def is_blind(self) -> bool:
        return any(a <= self.time < b for a, b in self._blind)

    def step(self, dt: float):
        self._step(dt)
        for cb in self.observers:
            cb()

    def _step(self, dt: float):
        self.time += dt
        while self.pending and self.pending[0][0] <= self.time + 1e-9:
            _, self.command, self.floating = self.pending.pop(0)
        if self._snag_turn:
            self._track_spin()
        for i in (0, 1):
            tau = MOTOR_TAU_S if self.command[i] else (MOTOR_TAU_FLOAT_TURN_S if self.speed[0] * self.speed[1] < 0 else MOTOR_TAU_FLOAT_S)
            self.speed[i] += (self.command[i] - self.speed[i]) * min(1.0, dt / tau)
        if abs(self.speed[0]) < 1e-3 and abs(self.speed[1]) < 1e-3:
            self.speed = [0.0, 0.0]
            return
        if self._stuck and any(a <= self.time < b for a, b in self._stuck):
            for i in (0, 1):
                self.encoder[i] += self.speed[i] * dt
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
        if self._slip_back and v < 0 and self.speed[0] < 0 and self.speed[1] < 0:
            v *= 1 - self._slip_back
        heading = self.heading + math.degrees(turn * dt)
        mid = math.radians((self.heading + heading) / 2)
        dx, dy = v * dt * math.sin(mid), v * dt * math.cos(mid)
        if self._snag_turn:
            dx, dy = self._snag_shift(dx, dy, heading)
        if self._move(dx, dy, heading):
            for i in (0, 1):
                self.encoder[i] += self.speed[i] * dt
        else:
            self.speed = [0.0, 0.0]
        self._referee()

    def _track_spin(self):
        """Zählt die Drehungen auf der Stelle (Befehle gegensinnig) für snag_on_turn."""
        direction = (1 if self.command[0] > 0 else -1) if self.command[0] * self.command[1] < 0 else 0
        if direction != self._spin_dir:
            self._spin_dir = direction
            if direction:
                self._turns += 1
            self._snagged = bool(direction) and self._turns == self._snag_turn

    def _snag_shift(self, dx: float, dy: float, heading: float) -> tuple[float, float]:
        """Fehlerinjektion snag_on_turn: bei der n-ten Drehung auf der Stelle verschiebt sich die Mitte, als drehe er um die hintere Ecke
        auf der Drehseite (nicht um die Mitte)."""
        if not self._snagged:
            return dx, dy
        direction = self._spin_dir
        # Ecke im Labyrinth (vor der Drehung), dann die Mitte um sie drehen
        cx, cy = self.point(direction * WIDTH / 2, -LENGTH / 2)
        a = math.radians(heading - self.heading)        # im Uhrzeigersinn
        ox, oy = self.x - cx, self.y - cy
        nx = ox * math.cos(a) + oy * math.sin(a)
        ny = -ox * math.sin(a) + oy * math.cos(a)
        return dx + nx - ox, dy + ny - oy

    def _track_blocked(self, track: int, direction: int) -> bool:
        """Stößt die Kette (links = 0, rechts = 1) vorne bzw. hinten an eine Wand?"""
        lateral = (-1 if track == 0 else 1) * WIDTH / 2
        px, py = self.point(lateral, direction * (LENGTH / 2 + 0.3))
        if any(math.hypot(px - ox, py - oy) < r for ox, oy, r in self.obstacles):
            return True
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
        self._hit_obstacle = False
        for ox, oy, r in self.obstacles:        # genau: Abstand Kreismitte zum Rechteck (die Umrisspunkte liegen zu weit auseinander)
            lat = (ox - x) * rx + (oy - y) * ry
            lon = (ox - x) * fx + (oy - y) * fy
            if math.hypot(max(abs(lat) - WIDTH / 2, 0.0), max(abs(lon) - LENGTH / 2, 0.0)) < r - soft:
                nx, ny = x - ox, y - oy
                n = math.hypot(nx, ny) or 1.0
                nx, ny = nx / n, ny / n
                qx, qy = ox + nx * r, oy + ny * r
                self._hit_obstacle = True
                return (qx - ny * 5, qy + nx * 5, qx + ny * 5, qy - nx * 5)     # Tangente: daran kann er entlangrutschen
        return None

    def _move(self, dx: float, dy: float, heading: float) -> bool:
        """Bewegen; an einer Wand entlangrutschen oder von ihr weggeschoben werden. False = steckt fest."""
        seg = self._collides(self.x + dx, self.y + dy, heading)
        if seg is None:
            self.x, self.y, self.heading = self.x + dx, self.y + dy, heading
            return True
        if self._hit_obstacle:
            if self.time - self._contact_at > 1.0:
                self.contacts += 1
                self.on_event("Hindernis berührt")
            self._contact_at = self.time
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


class SimCamera:
    """Kamera vorne ohne Bilder: liefert je 1/CAM_FPS s Sim-Zeit eine Probe aus den wahren Bewegungen des SimBody
    {ct, dx, dy, zoom, peak, energy, n, health} (dx, dy in px/s auf 320 px Breite, zoom in 1/s).

    dx = -CAM_PX_PER_DEG * Gierrate (°/s im Uhrzeigersinn) - f * Querbewegung der Kamera / Wandabstand (Parallaxe, Kamera nicht auf der Drehachse),
    zoom = Vorwärtsbewegung der Kamera / Wandabstand (Abstand aus dem Ultraschallmodell vorne), dy = 0.
    Keine Wand vorne (oder blind): dx, dy, zoom = None, energy/peak klein. Mit `noise`: Rauschen und Anteil "kein Gefüge".
    Zufall nur über `rng` (wie SimUltrasonic.rng setzbar). Die Proben entstehen in den Physikschritten des SimBody (Beobachter),
    poll() gibt sie nach `latency` Sim-Sekunden frei, jede genau einmal (die älteste noch nicht gelieferte je Aufruf)."""

    def __init__(self, body: SimBody, noise: bool = False, latency: float = CAM_LATENCY_S, dx_noise: float = CAM_DX_NOISE,
                 dy_noise: float = CAM_DY_NOISE, zoom_noise: float = CAM_ZOOM_NOISE, no_texture: float = CAM_NO_TEXTURE):
        self.body = body
        self.noise = noise
        self.latency = latency
        self.dx_noise, self.dy_noise, self.zoom_noise, self.no_texture = dx_noise, dy_noise, zoom_noise, no_texture
        self.rng = random.Random()
        self.samples: list[dict] = []           # alle Proben seit dem Anlegen (für Tests und Auswertung)
        self._next = 0                          # Index der nächsten, noch nicht gelieferten Probe
        self._last_t = body.time
        self._last_pose = (body.x, body.y, body.heading)
        self._due = body.time + 1.0 / CAM_FPS
        body.observers.append(self._observe)

    def _observe(self):
        b = self.body
        if b.time < self._due - 1e-9:
            return
        x0, y0, h0 = self._last_pose
        dt = b.time - self._last_t
        self.samples.append(self._sample(dt, b.x - x0, b.y - y0, h0, b.heading))
        self._last_t, self._last_pose = b.time, (b.x, b.y, b.heading)
        self._due += 1.0 / CAM_FPS
        if self._due < b.time:                  # Beobachter lange nicht gerufen (Körper am Stück gesetzt): nicht aufholen
            self._due = b.time + 1.0 / CAM_FPS

    def _sample(self, dt: float, dx_cm: float, dy_cm: float, h0: float, h1: float) -> dict:
        b = self.body
        sample = {"ct": b.time, "dx": None, "dy": None, "zoom": None, "peak": 0.0, "energy": 0.0, "n": 0, "health": "ok"}
        if b.is_blind():
            sample["health"] = "blind"
            return sample
        z = b.distance("front")
        if not z < config.US_MAX_DISTANCE_CM:
            sample.update(peak=0.01, energy=0.05)       # keine Wand vorne: nichts, woraus sich eine Ausdehnung messen ließe
            return sample
        if self.noise and self.rng.random() < self.no_texture:
            sample.update(peak=0.03, energy=0.4)        # kein Gefüge
            return sample
        z = max(z, CAM_MIN_WALL_CM)
        yaw = (h1 - h0) / dt                            # °/s im Uhrzeigersinn
        w = math.radians(yaw)
        mid = math.radians((h0 + h1) / 2)
        v_fwd = (dx_cm * math.sin(mid) + dy_cm * math.cos(mid)) / dt
        v_right = (dx_cm * math.cos(mid) - dy_cm * math.sin(mid)) / dt
        cam_fwd = v_fwd - w * CAM_RIGHT_CM              # Kamera bewegt sich beim Drehen mit
        cam_right = v_right + w * CAM_AHEAD_CM
        focal = CAM_PX_PER_DEG * 180.0 / math.pi        # Brennweite in px
        dx = -CAM_PX_PER_DEG * yaw - focal * cam_right / z
        dy = 0.0
        zoom = cam_fwd / z
        if self.noise:
            dx += self.rng.gauss(0, self.dx_noise)
            dy += self.rng.gauss(0, self.dy_noise)
            zoom += self.rng.gauss(0, self.zoom_noise)
        sample.update(dx=dx, dy=dy, zoom=zoom, peak=0.2, energy=2.0, n=400)
        return sample

    def poll(self) -> dict | None:
        """Die älteste noch nicht gelieferte Probe, sobald ihre Latenz vorbei ist; sonst None."""
        if self._next < len(self.samples) and self.samples[self._next]["ct"] + self.latency <= self.body.time + 1e-9:
            self._next += 1
            return self.samples[self._next - 1]
        return None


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
        self.camera: SimCamera | None = None       # mit enable_camera() angelegt (sonst kostet sie keine Rechenzeit)
        self.gyro_enabled = config.GYRO_ENABLED    # False: SimDrivingRobot fährt ohne Gyro (Vergleichsläufe)
        self.set_noise(noise)
        self.set_slip(slip)

    def set_noise(self, on: bool):
        self.ultrasonic.noise = on
        self.gyro.apply_noise(on)

    def enable_camera(self, **kwargs) -> SimCamera:
        self.camera = SimCamera(self.body, noise=self.ultrasonic.noise, **kwargs)
        return self.camera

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
        if config.CAM_ASSIST >= 1 and hardware.camera is None:      # Kamera als Bewegungssinn: Proben aus den wahren Bewegungen
            hardware.enable_camera()
        super().__init__(hardware.motors, hardware.ultrasonic, hardware.color,
                         on_change=on_change, clock=hardware.clock,
                         gyro=hardware.gyro if hardware.gyro_enabled else None,
                         vision=VisionLink(hardware.camera) if config.CAM_ASSIST >= 1 else None)
        self.controller = controller
        self.actions = 0

    def _begin(self, action: str):
        if self.controller:
            self.controller.wait_turn()
        self.actions += 1
        super()._begin(action)
