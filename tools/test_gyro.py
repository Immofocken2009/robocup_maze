"""Gyro MPU-6050 einmessen und testen (I2C-Bus 1, Adresse 0x68).

Starten (im Projektordner, ohne sudo, Roboterdienst vorher stoppen: sudo systemctl stop robocup-robot):
    python3 -m tools.test_gyro            # alle drei Schritte nacheinander
    python3 -m tools.test_gyro lage       # 1) Einbaulage: welche Achse zeigt nach oben, wie schräg liegt das Board
    python3 -m tools.test_gyro achse      # 2) Achse und Vorzeichen: Roboter von Hand nach RECHTS drehen
    python3 -m tools.test_gyro skala      # 3) Skalierung: genau volle Umdrehung(en) nach rechts
    python3 -m tools.test_gyro live       # Live-Anzeige über die echte Klasse hardware.gyro.Gyro
    python3 -m tools.test_gyro --live     # alle Schritte, danach die Live-Anzeige
Die Ergebnisse werden NICHT in config/roboter.py geschrieben, sondern als Zeilen ausgegeben (GYRO_AXIS, GYRO_SIGN, GYRO_SCALE).

Zum Einmessen liest dieses Programm die Rohdaten aller drei Achsen selbst (hardware/gyro.py liefert nur die eine Achse
aus dem FIFO). Abtastung per Polling im 5-ms-Takt, das genügt zum Einmessen.
"""
import math
import select
import struct
import sys
import time

try:
    from smbus2 import SMBus
except ImportError:     # Rechner ohne smbus2: die Schritte schlagen dann mit Meldung fehl
    SMBus = None

import config

_PWR_MGMT_1, _CONFIG, _GYRO_CONFIG, _ACCEL_CONFIG = 0x6B, 0x1A, 0x1B, 0x1C
_ACCEL_OUT = 0x3B               # 14 Byte: Beschleunigung x/y/z, Temperatur, Gyro x/y/z (je 2 Byte, Big-Endian, signed)
_ACCEL_LSB_PER_G = 16384.0      # ±2 g
_GYRO_LSB_PER_DPS = 65.5        # ±500 °/s
_RANGE_BITS = 0x08              # ±500 °/s
AXES = ("x", "y", "z")
POLL_S = 0.005
WARN_TILT_DEG = 5.0


class RawMpu:
    """Rohwerte des MPU-6050: Beschleunigung in g und Drehrate in °/s je Achse (x, y, z), ohne Nullpunkt."""

    def __init__(self):
        if SMBus is None:
            raise RuntimeError("smbus2 fehlt")
        self.bus = SMBus(config.GYRO_I2C_BUS)
        self.addr = config.GYRO_ADDRESS
        try:
            who = self.bus.read_byte_data(self.addr, 0x75)
            if who not in config.GYRO_WHO_AM_I:
                print(f"Warnung: unerwartete Kennung 0x{who:02X} (erwartet {[hex(w) for w in config.GYRO_WHO_AM_I]})")
            self.bus.write_byte_data(self.addr, _PWR_MGMT_1, 0x01)      # aufwecken, Takt PLL X-Gyro
            time.sleep(0.1)
            self.bus.write_byte_data(self.addr, _CONFIG, config.GYRO_DLPF)
            self.bus.write_byte_data(self.addr, _GYRO_CONFIG, _RANGE_BITS)
            self.bus.write_byte_data(self.addr, _ACCEL_CONFIG, 0x00)    # ±2 g
            time.sleep(0.05)
        except OSError:
            self.bus.close()
            raise

    def read(self):
        """(accel[3] in g, gyro[3] in °/s)"""
        data = bytes(self.bus.read_i2c_block_data(self.addr, _ACCEL_OUT, 14))
        ax, ay, az, _t, gx, gy, gz = struct.unpack(">7h", data)
        return ((ax / _ACCEL_LSB_PER_G, ay / _ACCEL_LSB_PER_G, az / _ACCEL_LSB_PER_G),
                (gx / _GYRO_LSB_PER_DPS, gy / _GYRO_LSB_PER_DPS, gz / _GYRO_LSB_PER_DPS))

    def close(self):
        try:
            self.bus.write_byte_data(self.addr, _PWR_MGMT_1, 0x40)      # Schlafmodus
            self.bus.close()
        except Exception:
            pass


def _enter_pressed() -> bool:
    """True, wenn im Terminal Enter gedrückt wurde (ohne zu blockieren)."""
    try:
        ready, _, _ = select.select([sys.stdin], [], [], 0)
    except (OSError, ValueError):
        return False
    if ready:
        sys.stdin.readline()
        return True
    return False


def measure_attitude(mpu: RawMpu, seconds: float = 2.0) -> dict:
    """Beschleunigung über `seconds` mitteln. Ergebnis: Mittel je Achse (g), Hochachse (x/y/z), Vorzeichen, Schiefe in Grad."""
    sums = [0.0, 0.0, 0.0]
    n = 0
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        try:
            accel, _ = mpu.read()
        except OSError:
            time.sleep(POLL_S)
            continue
        for i in range(3):
            sums[i] += accel[i]
        n += 1
        time.sleep(POLL_S)
    if n == 0:
        raise RuntimeError("keine Messung (Sensor antwortet nicht)")
    mean = [s / n for s in sums]
    norm = math.sqrt(sum(m * m for m in mean))
    idx = max(range(3), key=lambda i: abs(mean[i]))
    tilt = math.degrees(math.acos(min(1.0, abs(mean[idx]) / norm))) if norm > 0 else 0.0
    return {"mean": mean, "norm": norm, "axis": AXES[idx], "sign": 1 if mean[idx] > 0 else -1, "tilt_deg": tilt, "n": n}


def measure_bias(mpu: RawMpu, seconds: float = 2.0) -> list[float]:
    """Nullpunkt (Drehrate im Stand) je Achse in °/s."""
    sums = [0.0, 0.0, 0.0]
    n = 0
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        try:
            _, gyro = mpu.read()
        except OSError:
            time.sleep(POLL_S)
            continue
        for i in range(3):
            sums[i] += gyro[i]
        n += 1
        time.sleep(POLL_S)
    if n == 0:
        raise RuntimeError("keine Messung (Sensor antwortet nicht)")
    return [s / n for s in sums]


def integrate_until_enter(mpu: RawMpu, bias: list[float]) -> list[float]:
    """Drehraten (minus Nullpunkt) aller Achsen aufsummieren, bis Enter gedrückt wird. Ergebnis: Winkel je Achse in Grad."""
    angle = [0.0, 0.0, 0.0]
    last = time.monotonic()
    last_print = 0.0
    while not _enter_pressed():
        try:
            _, gyro = mpu.read()
        except OSError:
            time.sleep(POLL_S)
            continue
        now = time.monotonic()
        dt = now - last
        last = now
        rate = [gyro[i] - bias[i] for i in range(3)]
        for i in range(3):
            angle[i] += rate[i] * dt
        if now - last_print > 0.1:
            last_print = now
            print("\r  Rate " + "  ".join(f"{a}:{r:8.1f} °/s" for a, r in zip(AXES, rate))
                  + "   Winkel " + "  ".join(f"{a}:{v:8.1f}°" for a, v in zip(AXES, angle)) + "  ", end="", flush=True)
        time.sleep(POLL_S)
    print()
    return angle


def pick_axis(angles: list[float]) -> tuple[str, int]:
    """Achse mit dem größten Betrag und GYRO_SIGN (Drehung nach rechts soll positiv werden)."""
    idx = max(range(3), key=lambda i: abs(angles[i]))
    return AXES[idx], (1 if angles[idx] > 0 else -1)


def lage(mpu: RawMpu) -> str:
    print("\n=== 1) Einbaulage ===")
    input("Roboter ruhig auf ebenen Boden stellen und nicht anfassen, dann Enter (2 s Messung) ... ")
    r = measure_attitude(mpu)
    print("Beschleunigung (g):  " + "  ".join(f"{a}: {m:+.3f}" for a, m in zip(AXES, r["mean"])) + f"   Betrag {r['norm']:.3f}")
    print(f"Die Hochachse (Schwerkraft) ist die {r['axis'].upper()}-Achse "
          f"({'zeigt nach oben' if r['sign'] > 0 else 'zeigt nach unten'}).")
    print(f"Das Board liegt {r['tilt_deg']:.1f}° schräg (Hochachse zur Senkrechten).")
    if r["tilt_deg"] > WARN_TILT_DEG:
        print(f"WARNUNG: mehr als {WARN_TILT_DEG:.0f}° schräg: Board neu einbauen, sonst misst die Drehachse Anteile der anderen Achsen.")
    if not 0.9 < r["norm"] < 1.1:
        print("Hinweis: Betrag weicht stark von 1 g ab (Roboter bewegt oder Beschleunigungssensor ungenau).")
    return r["axis"]


def achse(mpu: RawMpu) -> tuple[str, int]:
    print("\n=== 2) Achse und Vorzeichen ===")
    input("Roboter ruhig halten, dann Enter (2 s Nullpunkt messen) ... ")
    bias = measure_bias(mpu)
    print("Nullpunkt (°/s): " + "  ".join(f"{a}: {b:+.2f}" for a, b in zip(AXES, bias)))
    input("Gleich: Enter, dann den Roboter auf der Stelle von Hand nach RECHTS drehen (Uhrzeigersinn von oben, ca. 90° bis 360°), "
          "danach wieder Enter. Jetzt Enter ... ")
    angles = integrate_until_enter(mpu, bias)
    axis, sign = pick_axis(angles)
    if max(abs(a) for a in angles) < 20:
        print("Warnung: weniger als 20° gemessen, das Ergebnis ist unsicher. Nochmal mit größerer Drehung.")
    print("Aufsummiert: " + "  ".join(f"{a}: {v:+.1f}°" for a, v in zip(AXES, angles)))
    print(f"\nFür config/roboter.py:\n    GYRO_AXIS = \"{axis}\"\n    GYRO_SIGN = {sign}")
    return axis, sign


def skala(mpu: RawMpu, axis: str | None = None) -> float | None:
    print("\n=== 3) Skalierung ===")
    axis = (axis or config.GYRO_AXIS).lower()
    if axis not in AXES:
        print(f"Ungültige Achse {axis!r}.")
        return None
    print(f"Verwendete Achse: {axis.upper()} (aus Schritt 2 bzw. config.GYRO_AXIS).")
    raw = input("Wie viele volle Umdrehungen nach rechts drehst du? [1] ").strip()
    try:
        turns = float(raw.replace(",", ".")) if raw else 1.0
    except ValueError:
        print("Keine Zahl.")
        return None
    if turns <= 0:
        print("Die Anzahl muss größer als 0 sein.")
        return None
    input("Roboter an einer Kante/Linie ausrichten und ruhig halten, dann Enter (2 s Nullpunkt) ... ")
    bias = measure_bias(mpu)
    input(f"Enter, dann genau {turns:g} Umdrehung(en) nach RECHTS drehen, an der Kante wieder anhalten, und Enter. Jetzt Enter ... ")
    angles = integrate_until_enter(mpu, bias)
    measured = abs(angles[AXES.index(axis)])
    if measured < 1:
        print("Fast nichts gemessen (Achse falsch? Erst Schritt 2).")
        return None
    scale = turns * 360.0 / measured
    print(f"Gemessen {measured:.1f}°, soll {turns * 360:.0f}°.")
    if abs(scale - 1) > 0.1:
        print("Hinweis: Abweichung über 10 %: Achse falsch, nicht genau eine Umdrehung, oder Bereich nicht ±500 °/s. Wiederholen.")
    print(f"\nFür config/roboter.py:\n    GYRO_SCALE = {scale:.3f}")
    return scale


def live():
    """Live-Anzeige über die echte Klasse hardware.gyro.Gyro (benutzt GYRO_AXIS/SIGN/SCALE aus config.py)."""
    from hardware.gyro import GAP, Gyro
    print("\n=== Live (hardware.gyro.Gyro) ===")
    print("Roboter ruhig halten, bis der Nullpunkt gemessen ist. Beenden mit Strg+C.\n")
    gyro = Gyro()
    try:
        while True:
            angle = gyro.poll(False)
            if angle == GAP:                # Messungen verloren, das Gyro hat sich neu gestartet
                angle = None
            st = gyro.status()
            text = f"  [{st['text']}]" if st["text"] else ""
            ang = f"{angle:8.2f}°" if angle is not None else "       –"
            print(f"\rWinkel {ang}  Rate {st['rate']:8.2f} °/s  Nullpunkt {st['bias']:7.3f}°/s  "
                  f"Überläufe {st['overflows']}  Neustarts {gyro.restarts}  Fehler {st['errors']}{text}      ", end="", flush=True)
            time.sleep(0.05)
    except KeyboardInterrupt:
        print()
    finally:
        gyro.close()


STEPS = ("lage", "achse", "skala", "live")


def main(steps=None, show_live: bool = False):
    """steps: Liste aus lage/achse/skala/live (leer/None = die ersten drei nacheinander)."""
    steps = [s.lower() for s in (steps or [])]
    bad = [s for s in steps if s not in STEPS]
    if bad:
        print(f"Unbekannt: {', '.join(bad)}. Möglich: {', '.join(STEPS)}, --live")
        return
    if not steps:
        steps = ["lage", "achse", "skala"]
    if show_live and "live" not in steps:
        steps.append("live")
    raw_steps = [s for s in steps if s != "live"]
    axis = None
    if raw_steps:
        try:
            mpu = RawMpu()
        except (OSError, RuntimeError) as e:
            print(f"Gyro nicht erreichbar ({e}). Kabel, Adresse 0x68 (i2cdetect -y -r 1) und Roboterdienst prüfen.")
            return
        try:
            for step in raw_steps:
                if step == "lage":
                    lage(mpu)
                elif step == "achse":
                    axis, _sign = achse(mpu)
                elif step == "skala":
                    skala(mpu, axis)
        except KeyboardInterrupt:
            print("\nAbgebrochen.")
            return
        finally:
            mpu.close()
    if "live" in steps:
        try:
            live()
        except (OSError, RuntimeError) as e:
            print(f"Gyro nicht erreichbar ({e}).")


if __name__ == "__main__":
    _args = sys.argv[1:]
    main([a for a in _args if a != "--live"], show_live="--live" in _args)
