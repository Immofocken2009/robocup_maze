"""Antrieb: zwei Ketten mit großen LEGO-Motoren am BrickPi3 (B = links, C = rechts).

Alle Werte sind so umgerechnet, dass positiv = vorwärts heißt (config.MOTOR_DIRECTION).
"""
import logging
import time

try:
    import brickpi3
except ImportError:     # Rechner ohne BrickPi3-Bibliothek (Simulation, Tests): Motors() schlägt dann fehl
    brickpi3 = None

import config

log = logging.getLogger("motors")

SIDES = ("left", "right")


class Motors:
    def __init__(self):
        self.bp = brickpi3.BrickPi3()   # wirft eine Ausnahme, wenn der BrickPi3 nicht antwortet
        self.ports = {side: getattr(self.bp, f"PORT_{config.MOTOR_PORTS[side]}") for side in SIDES}
        self.sign = config.MOTOR_DIRECTION
        self.float()

    def set_dps(self, left: float, right: float):
        """Drehzahl in Grad pro Sekunde, positiv = vorwärts."""
        for side, dps in (("left", left), ("right", right)):
            self.bp.set_motor_dps(self.ports[side], int(dps * self.sign[side]))

    def positions(self) -> tuple[float, float]:
        """Encoder in Grad (links, rechts), positiv = vorwärts gefahren."""
        return tuple(self.bp.get_motor_encoder(self.ports[side]) * self.sign[side] for side in SIDES)

    def power(self) -> tuple[int | None, int | None]:
        """Aktuelle Motorleistung in % (links, rechts), positiv = vorwärts. None = stromlos."""
        result = []
        for side in SIDES:
            power = self.bp.get_motor_status(self.ports[side])[1]
            result.append(None if power == self.bp.MOTOR_FLOAT else power * self.sign[side])
        return tuple(result)

    def set_power_limit(self, percent: int):
        """Höchste Motorleistung in % (0 = ohne Grenze)."""
        for port in self.ports.values():
            self.bp.set_motor_limits(port, percent, 0)

    def stop(self):
        """Anhalten und bremsen. Nur auf Anweisung des Projektinhabers benutzen (sonst float: ausrollen)."""
        for port in self.ports.values():
            self.bp.set_motor_power(port, 0)

    def float(self):
        """Motoren stromlos, Ketten frei drehbar. Beide Ports in einer Nachricht und danach nachlesen, bis beide
        stromlos melden (gemessen 2026-11-04: von zwei Nachrichten direkt hintereinander ging die zweite in ca. 5 %
        verloren, dann lief eine Kette mit dem letzten Tempo weiter)."""
        both = sum(self.ports.values())
        for _ in range(config.MOTOR_FLOAT_TRIES):
            self.bp.set_motor_power(both, self.bp.MOTOR_FLOAT)
            time.sleep(config.MOTOR_FLOAT_CHECK_S)
            try:
                if all(self.bp.get_motor_status(port)[1] == self.bp.MOTOR_FLOAT for port in self.ports.values()):
                    return
            except OSError:
                pass            # Lesefehler: nochmal schicken
        log.warning("Motoren melden nach %d Versuchen nicht stromlos", config.MOTOR_FLOAT_TRIES)

    def led(self, percent: int):
        """Onboard-LED des BrickPi3 (Identification Light): Helligkeit in %, 0 = aus, -1 = zurück an die Firmware."""
        self.bp.set_led(int(percent))

    def battery(self) -> float:
        return self.bp.get_voltage_battery()

    def close(self):
        self.set_power_limit(0)
        self.float()
