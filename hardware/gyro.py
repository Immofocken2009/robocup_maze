"""Gyro MPU-6050 (I2C-Bus 1, Adresse 0x68), über smbus2 wie der Farbsensor.

Der Sensor misst selbst im festen Takt (GYRO_RATE_HZ) die Drehrate EINER Achse (der Hochachse) und legt jede Messung im FIFO
ab (2 Byte, 1024 Byte = ca. 2,5 s). `Gyro.poll()` holt alle neuen Messungen ab und summiert sie mit dem bekannten Zeitabstand
zum Winkel (`GyroIntegrator`, ohne Hardware, daher in Tests und Simulation benutzbar). Es muss mindestens alle ca. 2 s
aufgerufen werden (auch im Stand), sonst läuft der FIFO über: dann ist der Winkel unsicher (`fault`, poll gibt None).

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
        if SMBus is None:
            raise RuntimeError("smbus2 fehlt")
        self.bus = SMBus(config.GYRO_I2C_BUS)
        self.addr = config.GYRO_ADDRESS
        who = self._read(_WHO_AM_I)
        if who not in config.GYRO_WHO_AM_I:
            raise RuntimeError(f"Gyro: unerwartete Kennung 0x{who:02X}")
        axis = config.GYRO_AXIS.lower()
        if axis not in _FIFO_BITS or config.GYRO_RANGE_DPS not in _RANGES:
            raise RuntimeError("Gyro: GYRO_AXIS oder GYRO_RANGE_DPS ungültig")
        self.lsb = 32768.0 / config.GYRO_RANGE_DPS
        self._write(_PWR_MGMT_1, 0x80)              # Reset
        time.sleep(0.1)
        self._write(_PWR_MGMT_1, 0x01)              # Takt: PLL mit X-Gyro (genauer als der interne Oszillator)
        self._write(_PWR_MGMT_2, 0x00)
        time.sleep(0.05)
        self._write(_CONFIG, config.GYRO_DLPF)
        self._write(_SMPLRT_DIV, max(0, min(255, round(1000 / config.GYRO_RATE_HZ) - 1)))   # Basis 1 kHz mit Tiefpass
        self._write(_GYRO_CONFIG, _RANGES[config.GYRO_RANGE_DPS] << 3)
        self._fifo_bit = _FIFO_BITS[axis]
        self.integrator = GyroIntegrator()
        self.fault = ""                              # Text solange das Gyro nicht brauchbar ist
        self.overflows = 0
        self.errors = 0
        self.samples = 0
        self.restart()

    # --- Registerzugriff ------------------------------------------------------------

    def _read(self, reg: int) -> int:
        return self.bus.read_byte_data(self.addr, reg)

    def _write(self, reg: int, value: int):
        self.bus.write_byte_data(self.addr, reg, value)

    # --- Schnittstelle --------------------------------------------------------------

    def restart(self):
        """FIFO leeren und neu starten, Fehler zurücknehmen (Nullpunkt und Winkel bleiben)."""
        try:
            self._write(_FIFO_EN, 0x00)
            self._write(_USER_CTRL, 0x04)           # FIFO zurücksetzen
            self._write(_USER_CTRL, 0x40)           # FIFO an
            self._write(_FIFO_EN, self._fifo_bit)
            self.fault = ""
        except OSError as e:
            self.fault = f"keine Antwort ({e})"

    def poll(self, powered: bool) -> float | None:
        """Alle neuen Messungen abholen und aufsummieren. Ergebnis: Winkel in Grad (positiv = rechts) oder None, wenn das Gyro
        nicht brauchbar ist (keine Antwort, FIFO übergelaufen, Nullpunkt noch nicht gemessen oder unplausibel).
        powered: die Motoren sind an (dann zählt die Zeit nicht als Stand für den Nullpunkt)."""
        if self.fault.startswith("FIFO"):
            return None                              # bleibt bis restart()
        try:
            count = (self._read(_FIFO_COUNT_H) << 8) | self._read(_FIFO_COUNT_H + 1)
            if count >= _FIFO_SIZE - 8:
                self.overflows += 1
                self.fault = "FIFO übergelaufen: zu selten abgefragt, Winkel unsicher"
                self._write(_USER_CTRL, 0x44)
                self._write(_USER_CTRL, 0x40)
                return None
            samples = []
            left = count // 2 * 2
            while left > 0:
                n = min(left, _CHUNK)
                data = bytes(self.bus.read_i2c_block_data(self.addr, _FIFO_R_W, n))
                samples.extend(v / self.lsb for v in struct.unpack(f">{n // 2}h", data))
                left -= n
        except OSError as e:
            self.errors += 1
            self.fault = f"keine Antwort ({e})"
            return None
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
        try:
            self._write(_FIFO_EN, 0x00)
            self._write(_PWR_MGMT_1, 0x40)           # Schlafmodus
            self.bus.close()
        except Exception:
            pass

