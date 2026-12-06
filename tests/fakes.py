"""Nachgebaute Hardware für die Tests des Fahrcodes (Motoren, Ultraschall, Farbsensor, BrickPi3) und
kleine gemeinsame Hilfen. Kein Testmodul; die Tests importieren von hier (`from tests.fakes import ...`)."""
import config
from hardware.gyro import GAP
from hardware.robot import RealRobot, Steering
from navigation.maze_map import TileType

SPEEDUP = 4.0
TILE = config.TILE_SIZE_CM
FACE = (TILE - config.WALL_THICKNESS_CM) / 2   # Wandfläche von der Kachelmitte


class SimClock:
    """Uhr für die Tests (statt der echten Zeit): steht, bis der Fahrcode sleep() aufruft, und springt dann, ohne zu warten. So laufen
    die Tests des Fahrcodes ohne echtes Warten und immer gleich (Rechenzeit zählt nicht als Fahrzeit).
    at(dt, fn): fn aufrufen, sobald die Uhr dt Sekunden weiter ist (z.B. einen Taster drücken, statt threading.Timer in echter Zeit)."""

    def __init__(self, t: float = 1000.0):
        self.t = t
        self._events: list[tuple[float, object]] = []

    def monotonic(self) -> float:
        return self.t

    def sleep(self, seconds: float):
        self.t += max(0.0, seconds)
        for event in [e for e in self._events if e[0] <= self.t]:
            self._events.remove(event)
            event[1]()

    def at(self, dt: float, fn):
        self._events.append((self.t + dt, fn))


class Body:
    """Gerade Strecke mit einer Wand vorne (Abstand ihrer Fläche von der Mitte der Startkachel). Trägt die Uhr, die Motoren-Nachbau
    und Roboter gemeinsam benutzen."""

    def __init__(self, wall_cm: float | None, floors: list[TileType] | None = None):
        self.wall_cm = wall_cm
        self.floors = floors or [TileType.NORMAL] * 10
        self.x = 0.0
        self.furthest = 0.0
        self.clock = SimClock()

    def max_x(self) -> float:
        """Weiter kommt der Roboter nicht (Vorderkante an der Wand)."""
        return float("inf") if self.wall_cm is None else self.wall_cm - config.ROBOT_LENGTH_CM / 2


class FakeMotors:
    def __init__(self, body: Body):
        self.body = body
        self.pos = [0.0, 0.0]
        self.dps = [0.0, 0.0]
        self.t = body.clock.monotonic()

    def _advance(self):
        now = self.body.clock.monotonic()
        dt = (now - self.t) * SPEEDUP
        self.t = now
        step = [d * dt for d in self.dps]
        fwd = (step[0] + step[1]) / 2 / config.MOTOR_DEG_PER_CM
        if fwd > 0 and self.body.x + fwd > self.body.max_x():     # an der Wand: Ketten stehen
            step = [0.0, 0.0]
            fwd = 0.0
        self.pos = [p + s for p, s in zip(self.pos, step)]
        self.body.x += fwd
        self.body.furthest = max(self.body.furthest, self.body.x)

    def set_dps(self, left, right):
        self._advance()
        self.dps = [left, right]

    def positions(self):
        self._advance()
        return tuple(self.pos)

    def stop(self):
        self.set_dps(0, 0)

    float = stop

    def led(self, percent):
        self.leds = getattr(self, "leds", []) + [percent]


class FakeUltrasonic:
    def __init__(self, body: Body):
        self.body = body
        self.last = {"front": None, "left": None, "right": None}

    def ready(self):
        return True

    def measure(self, side):
        if side == "front":
            cm = None
            if self.body.wall_cm is not None:
                cm = self.body.wall_cm - self.body.x - (config.ROBOT_LENGTH_CM / 2 - config.US_FRONT_INSET_CM)
                cm = cm if cm <= config.US_MAX_DISTANCE_CM else None
        else:
            cm = config.SIDE_CENTER_CM
        self.last[side] = cm
        return cm

    def median(self, side, n=3):
        return self.measure(side)

    def median_fast(self, side, n=3):
        return self.measure(side)

    def read_all(self, n=1):
        return {side: self.measure(side) for side in self.last}


class FakeColor:
    integration_s = 0.0

    def __init__(self, body: Body):
        self.body = body
        self.last_raw = None
        self.last_color = None

    def read_tile(self):
        sensor = self.body.x + config.ROBOT_LENGTH_CM / 2 - config.COLOR_INSET_CM
        return self.body.floors[int((sensor + TILE / 2) // TILE)]

    def read_floor(self):
        return self.read_tile()

    def read_color(self):
        return None


def make_robot(body: Body) -> RealRobot:
    return robot_for(FakeMotors(body), FakeUltrasonic(body), FakeColor(body))


def robot_for(motors: FakeMotors, us, color, **kwargs) -> RealRobot:
    """RealRobot mit der Uhr des Motoren-Nachbaus (SimClock seines Body)."""
    return RealRobot(motors, us, color, clock=motors.body.clock, **kwargs)


class BlindUltrasonic(FakeUltrasonic):
    """Alle drei Sensoren ohne Echo (z.B. Versorgung weg)."""
    def measure(self, side):
        self.last[side] = None
        return None


class FakeBrickPi3:
    """BrickPi3 ohne Hardware: Port-Bits wie im Original, die ersten `lose` Schreibbefehle gehen verloren. `absent`: so oft scheitert
    das Anlegen noch (keine SPI-Antwort); `fail` (je Objekt): so viele Zugriffe scheitern mit OSError."""
    PORT_A, PORT_B, PORT_C, PORT_D = 1, 2, 4, 8
    MOTOR_FLOAT = -128
    lose = 0
    absent = 0

    def __init__(self):
        if FakeBrickPi3.absent > 0:
            FakeBrickPi3.absent -= 1
            raise OSError("No SPI response")
        self.power = {p: 0 for p in (1, 2, 4, 8)}
        self.sent = []
        self.fail = 0

    def _maybe_fail(self):
        if self.fail > 0:
            self.fail -= 1
            raise OSError("No SPI response")

    def get_motor_encoder(self, port: int):
        self._maybe_fail()
        return 100 * port

    def get_voltage_battery(self):
        self._maybe_fail()
        return 8.0

    def set_motor_dps(self, port: int, dps: int):
        self._maybe_fail()
        self.sent.append((port, ("dps", dps)))

    def set_motor_power(self, ports: int, power: int):
        self.sent.append((ports, power))
        if FakeBrickPi3.lose > 0:
            FakeBrickPi3.lose -= 1
            return
        for p in self.power:
            if ports & p:
                self.power[p] = power

    def get_motor_status(self, port: int):
        return [0, self.power[port], 0, 0]


def drive(steering: Steering, left: list, right: list, step_cm: float = 2.0) -> list[float]:
    """Seitenmessungen abwechselnd links/rechts einspeisen, je step_cm Fahrt dazwischen."""
    corrections, travelled = [], 0.0
    for l, r in zip(left, right):
        for side, cm in (("left", l), ("right", r)):
            travelled += step_cm
            corrections.append(steering.side(side, cm, travelled, (0.0, 0.0)))
    return corrections


C = config.SIDE_CENTER_CM          # Abstand Sensor–Wand in der Kachelmitte
FAR = C + TILE                      # Wand eine Kachel weiter



class FakeGyro:
    """Gyro ohne Hardware für RealRobot. Der Winkel (Grad, positiv = rechts) kommt aus den Encodern der FakeMotors
    (Drehung = (links - rechts) / 2 Encodergrad, MOTOR_DEG_PER_90 je 90°) mal `gain`; beim Abschalten der Motoren rollt er
    `coast_deg` weiter (Überschwingen). Oder der Test setzt den Winkel mit `set(angle)` (dann ohne Motoren).
    `fail_at`: ab dieser Abweichung vom Start (Grad, Betrag) liefert poll None (Ausfall mitten in der Drehung).
    `gap = True`: die nächste Abfrage meldet GAP (Messungen verloren, FIFO neu gestartet), danach wieder Winkel."""

    def __init__(self, motors: FakeMotors | None = None, gain: float = 1.0, coast_deg: float = 0.0, fail_at: float | None = None):
        self.motors = motors
        self.gain = gain
        self.coast_deg = coast_deg
        self.fail_at = fail_at
        self.angle = 0.0            # der "wirkliche" Winkel des Fake
        self.polls: list[bool] = []
        self.restarts = 0
        self.fault = ""
        self.gap = False
        self._moving = 0            # Richtung der letzten Motorbewegung (+1/-1), 0 = steht
        self._enc0 = 0.0
        self._manual = motors is None

    def set(self, angle: float):
        self.angle = angle
        self._manual = True

    def poll(self, powered: bool):
        self.polls.append(powered)
        if not self._manual:
            self.motors._advance()
            enc = (self.motors.pos[0] - self.motors.pos[1]) / 2
            self.angle += self.gain * (enc - self._enc0) / config.MOTOR_DEG_PER_90 * 90
            self._enc0 = enc
            turning = self.motors.dps[0] - self.motors.dps[1]
            direction = 1 if turning > 0 else -1 if turning < 0 else 0
            if self._moving and not direction:      # Motoren gerade abgeschaltet: ausrollen
                self.angle += self._moving * self.coast_deg
            self._moving = direction
        if self.gap:
            self.gap = False
            return GAP
        if self.fail_at is not None and abs(self.angle) >= self.fail_at:
            return None
        return self.angle

    def restart(self):
        self.restarts += 1

    def status(self) -> dict:
        return {"angle": self.angle, "rate": 0.0, "bias": 0.0, "ok": True, "text": "", "overflows": 0, "errors": 0}


class FakeVision:
    """Kamera-Nachbau für die Tests (statt VisionLink): `poll(n)` gibt die vorgegebenen Bewegungsproben nacheinander zurück, None = keine
    neue Probe. `calls` merkt sich die Nummern der Aufrufe."""

    def __init__(self, probes=()):
        self.queue = list(probes)
        self.calls: list[int] = []

    def push(self, probe: dict | None):
        self.queue.append(probe)

    def poll(self, n: int = 0):
        self.calls.append(n)
        return self.queue.pop(0) if self.queue else None


def cam_probe(ct: float, dx: float = 0.0, dy: float = 0.0, zoom: float = 0.0, peak: float = 0.2, energy: float = 2.0,
              health: str = "ok") -> dict:
    """Eine Bewegungsprobe wie vision/egomotion.py `probe` (Raten je Sekunde)."""
    return {"ct": ct, "dx": dx, "dy": dy, "zoom": zoom, "peak": peak, "energy": energy, "n": 400, "health": health}

