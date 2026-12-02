"""Gyro MPU-6050 (I2C-Bus 1, Adresse 0x68), über smbus2 wie der Farbsensor.

Der Sensor misst selbst im festen Takt (GYRO_RATE_HZ) die Drehrate EINER Achse (der Hochachse) und legt jede Messung im FIFO
ab (2 Byte, 1024 Byte = ca. 2,5 s). `Gyro.poll()` holt alle neuen Messungen ab und summiert sie mit dem bekannten Zeitabstand
zum Winkel (`GyroIntegrator`, ohne Hardware, daher in Tests und Simulation benutzbar). Es muss mindestens alle ca. 2 s
aufgerufen werden (auch im Stand), sonst läuft der FIFO über. Dann fehlen Messungen: poll startet den FIFO selbst neu, meldet
einmal `GAP` (der Fahrcode entscheidet, ob er die Sollrichtung neu festlegt) und liefert danach wieder Winkel. Ebenso, wenn
der Sensor keine Messungen mehr liefert (z.B. nach einem Spannungseinbruch neu eingeschaltet): dann richtet poll ihn neu ein.
Jeder Neustart ist ein kurzer Registerzugriff ohne Warten; klappt er nicht, versucht es die nächste Abfrage wieder.

Winkel in Grad, positiv = Drehung nach rechts (GYRO_SIGN stellt das passend zur Einbaulage ein), nach dem Einschalten 0.
Der Nullpunkt (Drehrate im Stand) wird laufend nachgeführt: sobald die Motoren aus sind und die Messungen ein Fenster
lang (GYRO_STILL_SAMPLES) ruhig liegen, gilt das Fenster-Mittel als Nullpunkt, und die im Fenster aufgelaufene Drift wird aus
dem Winkel genommen (im Stand dreht sich der Roboter nicht).
"""
import struct
import time

try:
    from smbus2 import SMBus
except ImportError:     # Rechner ohne smbus2 (Simulation, Tests): Gyro() schlägt dann fehl
    SMBus = None

import config

_PWR_MGMT_1, _PWR_MGMT_2 = 0x6B, 0x6C
_SMPLRT_DIV, _CONFIG, _GYRO_CONFIG = 0x19, 0x1A, 0x1B
_FIFO_EN, _USER_CTRL = 0x23, 0x6A
_FIFO_COUNT_H, _FIFO_R_W, _WHO_AM_I = 0x72, 0x74, 0x75
_FIFO_BITS = {"x": 0x40, "y": 0x20, "z": 0x10}
_FIFO_SIZE = 1024
_RANGES = {250: 0, 500: 1, 1000: 2, 2000: 3}
_CHUNK = 32             # smbus2: höchstens 32 Byte je Lesen

GAP = "lücke"           # Ergebnis von poll: Messungen fehlen (FIFO übergelaufen oder Sensor neu eingerichtet), der Winkel kann gesprungen sein
GYRO_RESET_S = 0.1      # so lange braucht der Reset des MPU-6050


class _WrongDevice(Exception):
    """An der Adresse antwortet kein MPU-6050 (andere Kennung)."""


class GyroIntegrator:
    """Rate -> Winkel mit laufend nachgeführtem Nullpunkt. Reine Rechnung ohne Hardware.

    `feed(raw_dps, powered)`: Messungen in dps, wie der Sensor sie liefert (ohne Nullpunkt, Vorzeichen und Skalierung);
    powered = die Motoren waren während dieser Messungen an (dann gilt nichts als Stand).
    """

    def __init__(self, rate_hz: float = config.GYRO_RATE_HZ, sign: int = config.GYRO_SIGN, scale: float = config.GYRO_SCALE):
        self.dt = 1.0 / rate_hz
        self.sign = sign
        self.scale = scale
        self.angle = 0.0            # Grad, positiv = rechts
        self.rate = 0.0             # letzte Drehrate in °/s (mit Nullpunkt, Vorzeichen, Skalierung)
        self.bias = 0.0             # Nullpunkt in dps (roh)
        self.bias_valid = False
        self.fault = ""             # Text, solange der Nullpunkt unplausibel ist
        self._since_power = 0       # Messungen seit die Motoren aus sind
        self._window: list[float] = []

    def feed(self, samples, powered: bool):
        for raw in samples:
            self.angle += self.sign * self.scale * (raw - self.bias) * self.dt
            self.rate = self.sign * self.scale * (raw - self.bias)
            if powered:
                self._since_power = 0
                self._window.clear()
                continue
            self._since_power += 1
            if self._since_power <= config.GYRO_SETTLE_SAMPLES:
                continue                    # ausrollen lassen
            self._window.append(raw)
            if len(self._window) >= config.GYRO_STILL_SAMPLES:
                self._still_window()

    def gap(self):
        """Messungen fehlen (FIFO neu gestartet): das Stillstandsfenster beginnt neu (es würde sonst über die Lücke reichen)."""
        self._since_power = 0
        self._window.clear()

    def _still_window(self):
        window, self._window = self._window, []
        if max(window) - min(window) > config.GYRO_STILL_BAND_DPS:
            return                          # bewegt (von Hand gedreht, gerüttelt): kein Stand
        mean = sum(window) / len(window)
        if abs(mean) > config.GYRO_BIAS_MAX_DPS:
            self.fault = f"Nullpunkt {mean:.1f} °/s unplausibel"
            return
        self.fault = ""
        # im Stand dreht sich nichts: die Drift dieses Fensters (mit dem alten Nullpunkt gerechnet) aus dem Winkel nehmen
        self.angle -= self.sign * self.scale * (mean - self.bias) * len(window) * self.dt
        self.bias = mean if not self.bias_valid else self.bias + config.GYRO_BIAS_ALPHA * (mean - self.bias)
        self.bias_valid = True


def status_of(it: GyroIntegrator, fault: str, overflows: int, errors: int) -> dict:
    """Anzeigewerte eines Gyros (Winkel, Drehrate, Nullpunkt, Zustand); gemeinsam für `Gyro` und das Gyro der Simulation."""
    text = fault or it.fault or ("" if it.bias_valid else "Nullpunkt wird gemessen (Roboter ruhig halten)")
    return {"angle": round(it.angle, 2), "rate": round(it.rate, 2), "bias": round(it.bias, 3), "ok": not text,
            "text": text, "overflows": overflows, "errors": errors}


class Gyro:
    """MPU-6050, Drehrate einer Achse per FIFO. Schnittstelle zum Fahrcode: `poll(powered)`, `restart()`, Anzeigewerte."""

    def __init__(self):
        """Wirft nur, wenn smbus2 fehlt oder die Einstellungen ungültig sind. Antwortet der Sensor nicht (fehlt, Wackelkontakt, falsche
        Kennung), bleibt das Gyro angelegt, meldet `fault` und richtet sich bei späteren Abfragen selbst ein (gedrosselt, ohne zu warten)."""
        if SMBus is None:
            raise RuntimeError("Bibliothek smbus2 fehlt (sudo apt install python3-smbus2): Gyro nicht nutzbar")
        axis = config.GYRO_AXIS.lower()
        if axis not in _FIFO_BITS or config.GYRO_RANGE_DPS not in _RANGES:
            raise RuntimeError("Gyro: GYRO_AXIS oder GYRO_RANGE_DPS ungültig")
        self.addr = config.GYRO_ADDRESS
        self.lsb = 32768.0 / config.GYRO_RANGE_DPS
        self._fifo_bit = _FIFO_BITS[axis]
        self.integrator = GyroIntegrator()
        self.bus = None
        self.fault = ""                              # Text solange das Gyro nicht brauchbar ist
        self.overflows = 0
        self.errors = 0
        self.restarts = 0                            # selbst neu gestartet (FIFO übergelaufen, Sensor neu eingerichtet)
        self.samples = 0
        self._stage = "absent"                       # "absent" (nicht eingerichtet), "reset" (Reset läuft), "ready"
        self._stage_at = 0.0                         # ab dann der nächste Einrichtungsschritt
        self._fails = 0                              # Abfragen ohne Antwort hintereinander
        self._restart_due = False                    # FIFO-Neustart steht aus (ab _restart_at), wird bei jeder Abfrage versucht
        self._restart_at = 0.0
        self._last_data = time.monotonic()           # Zeit der letzten Messung aus dem FIFO (Sensor steht still?)
        try:                                         # beim Anlegen darf es warten (Roboter steht noch)
            self._begin_setup(time.monotonic())
            time.sleep(GYRO_RESET_S)
            self._configure()
            time.sleep(0.05)
            self._stage = "ready"
        except (OSError, _WrongDevice) as e:
            self._absent(e)
            return
        self.restart()

    # --- Registerzugriff ------------------------------------------------------------

    def _read(self, reg: int) -> int:
        return self.bus.read_byte_data(self.addr, reg)

    def _write(self, reg: int, value: int):
        self.bus.write_byte_data(self.addr, reg, value)

    def _configure(self):
        """Takt, Tiefpass, Abtastrate, Messbereich setzen (beim Start und wenn der Sensor neu eingerichtet werden muss)."""
        self._write(_PWR_MGMT_1, 0x01)              # aufwecken, Takt: PLL mit X-Gyro (genauer als der interne Oszillator)
        self._write(_PWR_MGMT_2, 0x00)
        self._write(_CONFIG, config.GYRO_DLPF)
        self._write(_SMPLRT_DIV, max(0, min(255, round(1000 / config.GYRO_RATE_HZ) - 1)))   # Basis 1 kHz mit Tiefpass
        self._write(_GYRO_CONFIG, _RANGES[config.GYRO_RANGE_DPS] << 3)

    def _restart_fifo(self):
        """FIFO leeren und wieder einschalten (vier kurze Schreibzugriffe, kein Warten). OSError, wenn der Sensor nicht antwortet."""
        self._write(_FIFO_EN, 0x00)
        self._write(_USER_CTRL, 0x04)               # FIFO zurücksetzen
        self._write(_USER_CTRL, 0x40)               # FIFO an
        self._write(_FIFO_EN, self._fifo_bit)
        self._restart_due = False
        self._last_data = time.monotonic()

    def _begin_setup(self, now: float):
        """Bus öffnen, Kennung prüfen, zurücksetzen (der Reset braucht GYRO_RESET_S, eingestellt wird danach)."""
        if self.bus is None:
            self.bus = SMBus(config.GYRO_I2C_BUS)
        who = self._read(_WHO_AM_I)
        if who not in config.GYRO_WHO_AM_I:
            raise _WrongDevice(f"unerwartete Kennung 0x{who:02X}")
        self._write(_PWR_MGMT_1, 0x80)              # Reset
        self._stage, self._stage_at = "reset", now + GYRO_RESET_S

    def _absent(self, err: Exception):
        """Sensor nicht brauchbar: Bus schließen, nach GYRO_RETRY_S neu einrichten (bis dahin None)."""
        self.errors += 1
        self.fault = f"keine Antwort, wird neu eingerichtet ({err})"
        self._stage, self._stage_at, self._fails = "absent", time.monotonic() + config.GYRO_RETRY_S, 0
        self.integrator.gap()
        if self.bus is not None:
            try:
                self.bus.close()
            except Exception:
                pass
            self.bus = None

    def _setup_step(self, now: float) -> str | None:
        """Ein Schritt der Einrichtung bei einer Abfrage, ohne zu warten. Ist sie fertig, einmal GAP (der Winkel beginnt neu)."""
        if now < self._stage_at:
            return None
        try:
            if self._stage == "absent":
                self._begin_setup(now)
                return None
            self._configure()                        # Reset ist durch
        except (OSError, _WrongDevice) as e:
            self._absent(e)
            return None
        self._stage = "ready"
        return self._lost("Sensor neu eingerichtet", config.GYRO_WAKE_S)

    def _lost(self, fault: str, delay: float = 0.0) -> str:
        """Messungen verloren: FIFO neu starten (gleich, oder nach `delay` s, wenn der Sensor erst aufwachen muss; klappt es nicht,
        bei jeder weiteren Abfrage wieder) und einmal GAP melden."""
        self.restarts += 1
        self.fault = fault
        self.integrator.gap()
        self._restart_due, self._restart_at = True, time.monotonic() + delay
        if delay <= 0:
            try:
                self._restart_fifo()                # gleich neu starten
            except OSError:
                self.errors += 1                    # die nächste Abfrage versucht es wieder
        return GAP

    # --- Schnittstelle --------------------------------------------------------------

    def restart(self):
        """FIFO leeren und neu starten, Fehler zurücknehmen (Nullpunkt und Winkel bleiben). Antwortet der Sensor nicht,
        versucht es die nächste Abfrage wieder."""
        self.integrator.gap()
        if self._stage != "ready":
            if self._stage == "absent":
                self._stage_at = 0.0                # gleich bei der nächsten Abfrage neu einrichten
            return
        try:
            self._restart_fifo()
            self.fault = ""
        except OSError as e:
            self.errors += 1
            self.fault = f"keine Antwort ({e})"
            self._restart_due, self._restart_at = True, 0.0

    def poll(self, powered: bool) -> float | str | None:
        """Alle neuen Messungen abholen und aufsummieren. Ergebnis: Winkel in Grad (positiv = rechts); None, wenn gerade kein
        Winkel da ist (keine Antwort, Neustart läuft, Nullpunkt noch nicht gemessen oder unplausibel; der Winkel bleibt stetig);
        GAP (einmal), wenn Messungen verloren sind (FIFO übergelaufen, Sensor lieferte nichts mehr): der Winkel kann gesprungen sein.
        powered: die Motoren sind an (dann zählt die Zeit nicht als Stand für den Nullpunkt)."""
        now = time.monotonic()
        if self._stage != "ready":
            return self._setup_step(now)
        try:
            if self._restart_due:
                if now < self._restart_at:
                    return None                      # Sensor wacht noch auf
                self._restart_fifo()
                return None                          # FIFO gerade neu: noch keine Messungen
            count = (self._read(_FIFO_COUNT_H) << 8) | self._read(_FIFO_COUNT_H + 1)
            if count >= _FIFO_SIZE - 8:
                self.overflows += 1
                return self._lost("FIFO übergelaufen (zu selten abgefragt), neu gestartet")
            if count < 2 and now - self._last_data > config.GYRO_STALL_S:
                # keine Messungen mehr (der Sensor wurde z.B. durch einen Spannungseinbruch zurückgesetzt und schläft): neu einrichten,
                # der FIFO startet erst, wenn er wach ist (die ersten Messungen danach sind unbrauchbar); antwortet er nicht, frühestens
                # nach GYRO_STALL_S wieder versuchen (jede Abfrage kostet sonst fünf Schreibzugriffe)
                self._last_data = now
                self._configure()
                return self._lost("keine Messungen mehr, Sensor neu eingerichtet", config.GYRO_WAKE_S)
            samples = []
            left = count // 2 * 2
            while left > 0:
                n = min(left, _CHUNK)
                data = bytes(self.bus.read_i2c_block_data(self.addr, _FIFO_R_W, n))
                samples.extend(v / self.lsb for v in struct.unpack(f">{n // 2}h", data))
                left -= n
        except OSError as e:
            self.errors += 1
            self._fails += 1
            if self._fails >= config.GYRO_FAIL_SETUP:  # antwortet länger nicht: ganz neu einrichten (gedrosselt)
                self._absent(e)
            else:
                self.fault = f"keine Antwort ({e})"
            return None
        self._fails = 0
        if samples:
            self._last_data = now
        self.fault = ""
        self.samples += len(samples)
        self.integrator.feed(samples, powered)
        if self.integrator.fault:
            return None
        return self.integrator.angle if self.integrator.bias_valid else None

    # --- Anzeige --------------------------------------------------------------------

    @property
    def bias(self) -> float:
        return self.integrator.bias

    @property
    def rate(self) -> float:
        return self.integrator.rate

    def status(self) -> dict:
        """Für die Webseite: Winkel, Drehrate, Nullpunkt, Zustand."""
        return status_of(self.integrator, self.fault, self.overflows, self.errors)

    def close(self):
        if self.bus is None:
            return
        try:
            self._write(_FIFO_EN, 0x00)
            self._write(_PWR_MGMT_1, 0x40)           # Schlafmodus
            self.bus.close()
        except Exception:
            pass

