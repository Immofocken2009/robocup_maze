"""Brücke zwischen Kamera und Konsistenzprüfer (Plan plaene/kamera_fahrverhalten, 04_fusion_und_reaktion.md, Stufen S1/S2).

  VisionLink   Abfrage-Adapter: `poll(n)` gibt jede neue Bewegungsprobe der Kamera genau einmal zurück, sonst None. Das ist der aufgezeichnete
               Hardware-Eingang `vision.poll` (Recorder.attach, nur Treffer; `n` = laufende Nummer des Aufrufs, damit sich die Aufzeichnung
               beim Nachrechnen eindeutig zuordnen lässt).
  JudgeFeed    macht aus Probe, Encodern, Gyro-Winkel, Befehl und Abstand vorne ein `Sample` für den `MotionJudge` und gibt das Urteil zurück.
               Reine Logik: keine Uhr und keine Hardware-Aufrufe, nur Werte, die der Fahrcode ohnehin gelesen hat (die Zeit ist die
               Aufnahmezeit `ct` der Probe). Dieselbe Folge von Eingängen liefert dieselbe Folge von Urteilen (Nachrechnen bleibt 1:1).

Ohne Probe (Kamera aus, hängt, liefert nichts) schweigt der Prüfer: nach `CAM_STALE_POLLS` Abfragen ohne Probe fällt er auf „ok“ zurück und
beginnt neu, sobald wieder Proben kommen (Ausfallsicherheits-Grundsatz: Teil liefert nichts, kein Alarm, Fahren wie ohne Kamera).
"""
import statistics
from collections import deque

import config
from hardware.motion_judge import MotionJudge, Params, Sample, Verdict, _num

FRONT_RATE_MIN_DT = 0.15    # Abstand vorne: Änderung je Sekunde erst aus Messungen mindestens so weit auseinander (s)
FRONT_FRESH_S = 1.0         # älter als das: der Abstand vorne gilt als unbekannt (Sensor schweigt, Fahrt vorbei)


class VisionLink:
    """`source`: Objekt mit `poll()` (z.B. SimCamera) oder Funktion, die es liefert (das Roboterprogramm legt die Kamera erst später an)."""

    def __init__(self, source):
        self._source = source

    def poll(self, n: int = 0) -> dict | None:
        try:
            src = self._source if hasattr(self._source, "poll") else self._source()
            probe = src.poll() if src is not None else None
        except Exception:                       # noqa: BLE001 – die Kamera darf den Fahrcode nie stören
            return None
        return probe if isinstance(probe, dict) else None


def command_kind(dps: tuple[float, float] | None) -> str:
    """Befehl an die Ketten (links, rechts in °/s, vorwärts positiv) als Art für den Prüfer: forward, backward, turn oder idle."""
    if dps is None:
        return "idle"
    left, right = dps
    if left > 0 and right > 0:
        return "forward"
    if left < 0 and right < 0:
        return "backward"
    if left * right < 0:
        return "turn"
    return "idle"


class JudgeFeed:
    def __init__(self, vision, params: Params | None = None):
        self.vision = vision
        self.judge = MotionJudge(params)
        self.polls = 0                          # laufende Nummer der Abfragen (Zuordnung in der Aufzeichnung)
        self.silent = 0                         # Abfragen in Folge ohne Probe
        self._hist: deque[tuple] = deque()      # (ct, links, rechts, Winkel, Probe) der letzten CAM_RATE_WINDOW_S
        self._front: deque[tuple] = deque(maxlen=3)     # (ct, Abstand vorne oder None) der letzten Messungen
        self._ct = 0.0                          # Aufnahmezeit der neuesten Probe (Zeitstempel für Messungen vorne)

    @property
    def state(self) -> str:
        return self.judge.verdict.state

    def reset(self):
        """Neuer Anfang (neue Aktion, nach einem Rückzug): sonst meldet ein noch gültiges Urteil sofort wieder dasselbe."""
        self.judge.reset()
        self._hist.clear()
        self._front.clear()
        self.silent = 0

    def note_front(self, cm: float | None):
        """Eine Ultraschallmessung vorne (None = kein Echo), gestempelt mit der Aufnahmezeit der neuesten Probe."""
        self._front.append((self._ct, cm))

    def tick(self, encoders: tuple[float, float], yaw: float | None, cmd: tuple[float, float] | None) -> Verdict:
        """Einmal je `_check`: neue Probe holen und, wenn eine da ist, das Urteil fortführen. Wirft nie eine Ausnahme."""
        n = self.polls
        self.polls += 1
        probe = self.vision.poll(n)
        if not isinstance(probe, dict) or _num(probe.get("ct")) is None:
            self.silent += 1
            if self.silent == config.CAM_STALE_POLLS:
                self.reset()
                self.silent = config.CAM_STALE_POLLS      # reset() setzt auf 0: nicht noch einmal zurücksetzen, bis wieder Proben kommen
            return self.judge.verdict
        self.silent = 0
        try:
            return self._update(probe, encoders, yaw, command_kind(cmd))
        except Exception:                       # noqa: BLE001
            return self.judge.verdict

    def _update(self, probe: dict, encoders, yaw, cmd: str) -> Verdict:
        ct = float(probe["ct"])
        self._ct = ct
        self._hist.append((ct, float(encoders[0]), float(encoders[1]), _num(yaw), probe))
        while self._hist and ct - self._hist[0][0] > config.CAM_RATE_WINDOW_S:
            self._hist.popleft()
        enc_cmps = enc_dps = gyro_dps = None
        if len(self._hist) >= 2:
            t0, l0, r0, y0, _ = self._hist[0]
            dt = ct - t0
            if dt >= 0.1:
                l1, r1 = self._hist[-1][1], self._hist[-1][2]
                enc_cmps = (l1 - l0 + r1 - r0) / 2 / config.MOTOR_DEG_PER_CM / dt
                enc_dps = (l1 - l0 - (r1 - r0)) / 2 / config.MOTOR_DEG_PER_90 * 90 / dt
                y1 = self._hist[-1][3]
                if y0 is not None and y1 is not None:
                    gyro_dps = (y1 - y0) / dt
        front_cm, us_cmps = self._front_values(ct)
        return self.judge.update(Sample(t=ct, cmd=cmd, enc_cmps=enc_cmps, enc_dps=enc_dps, gyro_dps=gyro_dps, cam=self._cam(),
                                        us_front_cmps=us_cmps, front_cm=front_cm))

    def _cam(self) -> dict | None:
        """Median der Kamerawerte im Fenster (ein Ausreißer zählt nicht, ein echter Stillstand ist nach der halben Fensterzeit sichtbar); Proben ohne Gefüge oder mit nicht brauchbarem Bild zählen nicht (alle so: Kamera blind)."""
        keys = ("dx", "dy", "zoom", "peak", "energy")
        good = [p for *_, p in self._hist if p.get("health", "ok") == "ok" and _num(p.get("dx")) is not None
                and _num(p.get("zoom")) is not None]
        if not good:
            return None
        return {k: statistics.median(_num(p.get(k)) or 0.0 for p in good) for k in keys}

    def _front_values(self, ct: float) -> tuple[float | None, float | None]:
        """(Abstand vorne, Änderung je Sekunde) aus den letzten Messungen; None, wenn keine frische Messung mit Echo da ist."""
        if not self._front:
            return None, None
        t_new, cm_new = self._front[-1]
        if cm_new is None or ct - t_new > FRONT_FRESH_S:
            return None, None
        old = [(t, cm) for t, cm in self._front if cm is not None and t_new - t >= FRONT_RATE_MIN_DT]
        if not old:
            return cm_new, None
        t_old, cm_old = old[0]
        return cm_new, (cm_new - cm_old) / (t_new - t_old)

