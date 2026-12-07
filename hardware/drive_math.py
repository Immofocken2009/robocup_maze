"""Rechenhilfen fürs Fahren: Haltepunkt im Kachelraster, Stillstandswächter, Ausfallwächter für einzelne Ultraschallsensoren,
Zentrieren vor der Drehung.
Keine Hardware.
"""
import statistics

import config


def stop_distance(front_cm: float | None, travelled: float) -> float | None:
    """Fahrstrecke (ab Start der Fahrt), bei der der Roboter mittig auf der nächsten Kachel steht,
    aus einer Messung vorne nach `travelled` cm. Die Wand darf mehrere Kacheln entfernt sein:
    gewählt wird die Kachelmitte, die am nächsten an einer Kachellänge liegt. So passt der
    Haltepunkt auch dann, wenn das Echo von einer anderen Wand oder Wandkante kommt als vorher.
    None = keine Wand in Reichweite."""
    if front_cm is None or front_cm > config.FRONT_TRUST_CM:
        return None
    ahead = travelled + front_cm - config.FRONT_CENTER_CM     # bis zur Mitte der Kachel vor der Wand
    tiles = round((ahead - config.TILE_SIZE_CM) / config.TILE_SIZE_CM)
    stop = ahead - tiles * config.TILE_SIZE_CM
    tolerance = config.FORWARD_TOLERANCE_CM
    return max(config.TILE_SIZE_CM - tolerance, min(config.TILE_SIZE_CM + tolerance, stop))


def off_grid(front_cm: float) -> float:
    """Wie weit ein Abstand vorne neben dem Kachelraster liegt (cm, 0 bis halbe Kachel). Eine Wand bei mittig stehendem Roboter: 0."""
    half = config.TILE_SIZE_CM / 2
    return abs((front_cm - config.FRONT_CENTER_CM + half) % config.TILE_SIZE_CM - half)


def stop_distance_back(front_cm: float | None, travelled: float) -> float | None:
    """Wie `stop_distance`, aber rückwärts: der Abstand vorne WÄCHST mit der gefahrenen Strecke. Fahrstrecke (ab Start der
    Fahrt), bei der der Roboter mittig auf der Kachel hinter ihm steht, aus einer Messung vorne nach `travelled` cm: die
    Kachelmitte (Abstand vorne = FRONT_CENTER_CM + n · Kachellänge), die ca. eine Kachellänge weiter weg liegt als am Start.
    None = keine Wand in Reichweite."""
    if front_cm is None or front_cm > config.FRONT_TRUST_CM:
        return None
    reached = travelled + config.FRONT_CENTER_CM - front_cm    # Strecke bis zur Mitte der Kachel direkt vor der Wand (n = 0)
    tiles = round((config.TILE_SIZE_CM - reached) / config.TILE_SIZE_CM)
    stop = reached + tiles * config.TILE_SIZE_CM
    tolerance = config.FORWARD_TOLERANCE_CM
    return max(config.TILE_SIZE_CM - tolerance, min(config.TILE_SIZE_CM + tolerance, stop))


def stop_median(values) -> float | None:
    """Haltepunkt aus den Rasterwerten der letzten Vorne-Messungen: der Median (bei 1 oder 2 Werten der Median dieser).
    Ein einzelner Störimpuls (z.B. 3 cm bei 25 cm Fahrt) verschiebt ihn so nicht. None = keine Werte."""
    return statistics.median(values) if values else None


def arrival_target(front_cm: float) -> float:
    """Sollabstand vorne am Kachelende: Kachelmitte (FRONT_CENTER_CM + n · Kachellänge), n >= 0, die dem Wert am nächsten liegt."""
    n = max(0, round((front_cm - config.FRONT_CENTER_CM) / config.TILE_SIZE_CM))
    return config.FRONT_CENTER_CM + n * config.TILE_SIZE_CM


def arrival_fix(front_cm: float | None) -> float:
    """Nachsetzen am Kachelende: wie weit nach vorne (positiv) bzw. zurück (negativ, cm), damit der Abstand vorne zur Kachelmitte
    passt. Nur ab ARRIVE_FIX_MIN_CM (sonst Messrauschen) und bis ARRIVE_FIX_MAX_CM (darüber ist es wohl ein anderes Echo).
    0.0 = nichts tun. Grund: die Seitensensoren sitzen 7,25 cm vor der Drehmitte, die Halte-Toleranz erlaubt bis 8 cm Überschuss:
    dann messen sie bei der Wandmessung schon die Nachbarkachel."""
    if front_cm is None:
        return 0.0
    delta = front_cm - arrival_target(front_cm)
    return delta if config.ARRIVE_FIX_MIN_CM <= abs(delta) <= config.ARRIVE_FIX_MAX_CM else 0.0


class StallWatch:
    """Merkt, wenn sich die Ketten trotz Fahrbefehl länger nicht drehen (z.B. schräg an einer Wand)."""

    def __init__(self, clock):
        self.clock = clock
        self.ref: tuple[float, float] | None = None
        self.since = clock.monotonic()

    def stalled(self, enc: tuple[float, float]) -> bool:
        now = self.clock.monotonic()
        if self.ref is None or abs(enc[0] - self.ref[0]) + abs(enc[1] - self.ref[1]) > config.STALL_DEG:
            self.ref, self.since = enc, now
            return False
        return now - self.since >= config.STALL_S


class EchoWatch:
    """Erkennt den Ausfall eines einzelnen Ultraschallsensors (Kabel, Sensor defekt): er liefert dann kein Echo mehr, und „kein Echo“
    hieße sonst „keine Wand“ (falsche offene Wände in der Karte). Ausgefallen: seit seinem letzten Echo mindestens US_SILENT_MOVES Fahrten,
    US_SILENT_TURNS 90°-Drehungen und US_SILENT_MIN Messungen ohne Echo. Wieder da: 2 Echos hintereinander, die höchstens US_BACK_TOL_CM
    auseinanderliegen (Störimpulse eines kaputten Sensors kommen einzeln). Keine Hardware: der Fahrcode meldet jede Messung (`sample`),
    jede Fahrt (`moved`) und jede 90°-Drehung (`turned`)."""

    SIDES = ("front", "left", "right")

    def __init__(self):
        self.reset()

    def reset(self):
        self.failed = dict.fromkeys(self.SIDES, False)
        self._quiet = dict.fromkeys(self.SIDES, 0)      # Messungen ohne Echo seit dem letzten Echo
        self._moves = dict.fromkeys(self.SIDES, 0)      # Fahrten seit dem letzten Echo
        self._turns = dict.fromkeys(self.SIDES, 0)      # 90°-Drehungen seit dem letzten Echo
        self._echo: dict[str, float | None] = dict.fromkeys(self.SIDES)    # Wert der letzten Messung, wenn sie ein Echo hatte

    def moved(self):
        for side in self.SIDES:
            self._moves[side] += 1

    def turned(self):
        for side in self.SIDES:
            self._turns[side] += 1

    def sample(self, side: str, cm: float | None) -> str | None:
        """Eine Messung melden. Ergebnis: "aus" (gerade als ausgefallen erkannt), "zurück" (antwortet wieder) oder None."""
        if cm is None:
            self._echo[side] = None
            self._quiet[side] += 1
            if (not self.failed[side] and self._quiet[side] >= config.US_SILENT_MIN
                    and self._moves[side] >= config.US_SILENT_MOVES and self._turns[side] >= config.US_SILENT_TURNS):
                self.failed[side] = True
                return "aus"
            return None
        prev, self._echo[side] = self._echo[side], cm
        self._quiet[side] = self._moves[side] = self._turns[side] = 0
        if self.failed[side] and prev is not None and abs(cm - prev) <= config.US_BACK_TOL_CM:
            self.failed[side] = False
            return "zurück"
        return None

    def info(self, side: str) -> dict:
        """Für Aufzeichnung und Anzeige: wie lange der Sensor schon schweigt."""
        return {"ohne_echo": self._quiet[side], "fahrten": self._moves[side], "drehungen": self._turns[side]}


def centering_plan(front: float | None, left: float | None, right: float | None) -> tuple[float, float]:
    """Wie weit zentrieren vor einer Drehung: (zurück in cm, seitlicher Versatz in cm, > 0 = nach links schieben).
    Nur, wenn eine Ecke anstoßen würde (vorne < TURN_FRONT_MIN_CM, Seite < TURN_SIDE_MIN_CM), und dann nur so weit wie
    nötig. Kein Echo oder offene Fläche (nichts unter WALL_THRESHOLD_CM): (0, 0)."""
    values = [v for v in (front, left, right) if v is not None]
    if not values or min(values) >= config.WALL_THRESHOLD_CM:
        return 0.0, 0.0
    back = 0.0
    if front is not None and front < config.TURN_FRONT_MIN_CM:
        back = min(config.FRONT_CENTER_CM - front, config.DEAD_END_MAX_BACK_CM)
    side = 0.0
    near_left = left is not None and left < config.TURN_SIDE_MIN_CM
    near_right = right is not None and right < config.TURN_SIDE_MIN_CM
    if near_left or near_right:
        if near_left and near_right:
            side = (left - right) / 2
        elif near_left:
            wall = right is not None and right < config.WALL_THRESHOLD_CM
            side = left - ((left + right) / 2 if wall else config.SIDE_CENTER_CM)
        else:
            wall = left is not None and left < config.WALL_THRESHOLD_CM
            side = ((left + right) / 2 if wall else config.SIDE_CENTER_CM) - right
        if abs(side) <= config.DEAD_END_SIDE_MIN_CM:
            side = 0.0
    return back, side
