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
    """Fehler am BrickPi3 (SPI, Spannung weg) bleiben hier: jeder Zugriff wird bei einem Fehler einmal wiederholt; scheitern
    MOTOR_FAIL_RECONNECT Zugriffe hintereinander, gilt die Verbindung als verloren und wird höchstens alle MOTOR_RETRY_S neu
    aufgebaut (bei jedem weiteren Zugriff, ohne zu warten). Solange nichts antwortet, liefert `positions()` None (der Fahrcode
    wartet dann an Ort und Stelle), Befehle verfallen. Antwortet der BrickPi3 beim Start nicht, entsteht das Objekt trotzdem
    und verbindet sich, sobald er antwortet. Nur eine fehlende Bibliothek ist ein Fehler beim Anlegen."""

    def __init__(self):
        if brickpi3 is None:
            raise RuntimeError("Bibliothek brickpi3 fehlt (BrickPi3-Software installieren)")
        self._lib = brickpi3.BrickPi3                # Klasse merken (Neuverbindung, Konstanten)
        self.ports = {side: getattr(self._lib, f"PORT_{config.MOTOR_PORTS[side]}") for side in SIDES}
        self.FLOAT = self._lib.MOTOR_FLOAT
        self.sign = config.MOTOR_DIRECTION
        self.bp = None
        self.fault = ""             # Text, solange der BrickPi3 nicht antwortet
        self.errors = 0             # gescheiterte Zugriffe
        self.restarts = 0           # Verbindung neu aufgebaut
        self._failed = 0            # gescheiterte Zugriffe hintereinander
        self._retry_at = 0.0
        if self._connect():
            self.float()

    # --- Verbindung -----------------------------------------------------------------

    def _connect(self) -> bool:
        """BrickPi3 (neu) verbinden, höchstens alle MOTOR_RETRY_S. True = verbunden."""
        if self.bp is not None:
            return True
        now = time.monotonic()
        if now < self._retry_at:
            return False
        self._retry_at = now + config.MOTOR_RETRY_S
        try:
            self.bp = self._lib()           # prüft Hersteller, Board und Firmware über SPI
        except Exception as exc:            # IOError (keine SPI-Antwort), FirmwareVersionError, SPI-Gerät fehlt
            if not self.fault:
                log.warning("BrickPi3 antwortet nicht: %s: %s", type(exc).__name__, exc)
            self.fault = f"BrickPi3 antwortet nicht ({type(exc).__name__}: {exc})"
            return False
        if self.fault:
            self.restarts += 1
            log.warning("BrickPi3 wieder verbunden")
        self.fault, self._failed = "", 0
        return True

    def _do(self, fn, *args, default=None):
        """Ein Zugriff auf den BrickPi3 mit einer Wiederholung; scheitert er, `default` (keine Ausnahme)."""
        if not self._connect():
            return default
        for attempt in range(2):
            try:
                result = fn(self.bp, *args)
                self._failed = 0
                return result
            except OSError as exc:          # brickpi3 meldet fehlende SPI-Antworten als IOError
                self.errors += 1
                error = exc
        self._failed += 1
        self.fault = f"BrickPi3 antwortet nicht ({error})"
        if self._failed >= config.MOTOR_FAIL_RECONNECT:
            log.warning("BrickPi3: %d Zugriffe hintereinander gescheitert, Verbindung wird neu aufgebaut", self._failed)
            self.bp = None
        return default

    # --- Fahren -----------------------------------------------------------------------

    def set_dps(self, left: float, right: float):
        """Drehzahl in Grad pro Sekunde, positiv = vorwärts."""
        for side, dps in (("left", left), ("right", right)):
            self._do(lambda bp, port, v: bp.set_motor_dps(port, v), self.ports[side], int(dps * self.sign[side]))

    def positions(self) -> tuple[float, float] | None:
        """Encoder in Grad (links, rechts), positiv = vorwärts gefahren. None = BrickPi3 antwortet gerade nicht."""
        values = self._do(lambda bp: tuple(bp.get_motor_encoder(self.ports[side]) for side in SIDES))
        return None if values is None else tuple(v * self.sign[side] for v, side in zip(values, SIDES))

    def power(self) -> tuple[int | None, int | None]:
        """Aktuelle Motorleistung in % (links, rechts), positiv = vorwärts. None = stromlos oder keine Antwort."""
        result = []
        for side in SIDES:
            status = self._do(lambda bp, port: bp.get_motor_status(port), self.ports[side])
            power = None if status is None else status[1]
            result.append(None if power is None or power == self.FLOAT else power * self.sign[side])
        return tuple(result)

    def set_power_limit(self, percent: int):
        """Höchste Motorleistung in % (0 = ohne Grenze)."""
        for port in self.ports.values():
            self._do(lambda bp, p: bp.set_motor_limits(p, percent, 0), port)

    def stop(self):
        """Anhalten und bremsen. Nur auf Anweisung des Projektinhabers benutzen (sonst float: ausrollen)."""
        for port in self.ports.values():
            self._do(lambda bp, p: bp.set_motor_power(p, 0), port)

    def float(self):
        """Motoren stromlos, Ketten frei drehbar. Beide Ports in einer Nachricht und danach nachlesen, bis beide
        stromlos melden (gemessen 2026-11-04: von zwei Nachrichten direkt hintereinander ging die zweite in ca. 5 %
        verloren, dann lief eine Kette mit dem letzten Tempo weiter)."""
        both = sum(self.ports.values())
        floating = self.FLOAT
        for _ in range(config.MOTOR_FLOAT_TRIES):
            if not self._connect():
                return                      # keine Verbindung: nichts zu schicken (der Fahrcode wartet, bis sie wieder da ist)
            self._do(lambda bp: bp.set_motor_power(both, floating))
            time.sleep(config.MOTOR_FLOAT_CHECK_S)
            status = [self._do(lambda bp, p: bp.get_motor_status(p), port) for port in self.ports.values()]
            if all(st is not None and st[1] == floating for st in status):
                return
        log.warning("Motoren melden nach %d Versuchen nicht stromlos", config.MOTOR_FLOAT_TRIES)

    def led(self, percent: int):
        """Onboard-LED des BrickPi3 (Identification Light): Helligkeit in %, 0 = aus, -1 = zurück an die Firmware."""
        self._do(lambda bp: bp.set_led(int(percent)))

    def battery(self) -> "float | None":           # (in Anführungszeichen: die Methode float verdeckt hier den Typ)
        """Akkuspannung in V, None = keine Antwort."""
        return self._do(lambda bp: bp.get_voltage_battery())

    def close(self):
        self.set_power_limit(0)
        self.float()
