"""Tests des Gyros: GyroIntegrator (Rate -> Winkel, Nullpunkt), Gyro (nachgebautes smbus2 mit FIFO), Nutzung im Fahrcode
(Drehen nach Gyro, Sollrichtung, Schrägstand, Trimm, Ausfall) und Steering mit `heading`. Nichts bewegt sich wirklich."""
import math
import unittest
from unittest import mock

import config
import hardware.gyro as gyro_mod
from hardware.gyro import GAP, Gyro, GyroIntegrator
from hardware.robot import Steering
from tests.fakes import Body, FakeColor, FakeGyro, FakeMotors, FakeUltrasonic, C, robot_for

HZ = 200


def integrator(sign=1, scale=1.0) -> GyroIntegrator:
    return GyroIntegrator(rate_hz=HZ, sign=sign, scale=scale)


class IntegratorTest(unittest.TestCase):
    def test_angle_from_rate(self):
        it = integrator()
        it.feed([50.0] * HZ, powered=True)          # 1 s mit 50 °/s
        self.assertAlmostEqual(it.angle, 50.0, places=6)
        self.assertAlmostEqual(it.rate, 50.0, places=6)

    def test_sign_and_scale(self):
        it = integrator(sign=-1, scale=1.1)
        it.feed([50.0] * HZ, powered=True)
        self.assertAlmostEqual(it.angle, -55.0, places=6)
        self.assertAlmostEqual(it.rate, -55.0, places=6)

    def test_bias_learned_when_still(self):
        it = integrator()
        n = config.GYRO_SETTLE_SAMPLES + config.GYRO_STILL_SAMPLES
        it.feed([0.5] * n, powered=False)
        self.assertTrue(it.bias_valid)
        self.assertAlmostEqual(it.bias, 0.5)
        # die Drift des Fensters ist aus dem Winkel genommen, nur das Ausrollen (Settle-Messungen) bleibt stehen
        self.assertAlmostEqual(it.angle, 0.5 * config.GYRO_SETTLE_SAMPLES / HZ, places=9)
        # mit dem neuen Nullpunkt läuft der Winkel im Stand nicht mehr weg
        before = it.angle
        it.feed([0.5] * 50, powered=False)
        self.assertAlmostEqual(it.angle, before, places=9)

    def test_moving_window_keeps_bias(self):
        it = integrator()
        spread = config.GYRO_STILL_BAND_DPS * 3
        it.feed([0.0] * config.GYRO_SETTLE_SAMPLES + [0.0, spread] * (config.GYRO_STILL_SAMPLES // 2), powered=False)
        self.assertFalse(it.bias_valid)
        self.assertEqual(it.bias, 0.0)
        self.assertEqual(it.fault, "")

    def test_powered_never_changes_bias(self):
        it = integrator()
        it.feed([0.5] * (3 * config.GYRO_STILL_SAMPLES + 3 * config.GYRO_SETTLE_SAMPLES), powered=True)
        self.assertFalse(it.bias_valid)
        self.assertEqual(it.bias, 0.0)
        # auch nicht, wenn die Motoren mitten im Fenster angehen: das Fenster beginnt neu
        it.feed([0.5] * (config.GYRO_SETTLE_SAMPLES + config.GYRO_STILL_SAMPLES - 5), powered=False)
        it.feed([0.5], powered=True)
        it.feed([0.5] * 10, powered=False)
        self.assertFalse(it.bias_valid)

    def test_implausible_bias_is_fault(self):
        it = integrator()
        n = config.GYRO_SETTLE_SAMPLES + config.GYRO_STILL_SAMPLES
        it.feed([config.GYRO_BIAS_MAX_DPS + 5] * n, powered=False)
        self.assertFalse(it.bias_valid)
        self.assertTrue(it.fault)
        self.assertEqual(it.bias, 0.0)
        # ein späteres plausibles Fenster nimmt den Fehler zurück
        it.feed([0.2] * config.GYRO_STILL_SAMPLES, powered=False)
        self.assertEqual(it.fault, "")
        self.assertTrue(it.bias_valid)


class FakeSMBus:
    """MPU-6050-Register und FIFO. `push_dps` legt Messungen (int16 Big-Endian, LSB = 32768 / Messbereich) in den FIFO."""

    def __init__(self, who=0x68):
        self.regs = {0x75: who}
        self.fifo = bytearray()
        self.fail = 0               # so viele Lesezugriffe schlagen mit OSError fehl
        self.fail_writes = 0        # so viele Schreibzugriffe schlagen mit OSError fehl
        self.writes = []

    def push_dps(self, values):
        lsb = 32768.0 / config.GYRO_RANGE_DPS
        for v in values:
            self.fifo += int(round(v * lsb)).to_bytes(2, "big", signed=True)

    def _maybe_fail(self):
        if self.fail:
            self.fail -= 1
            raise OSError("kein ACK")

    def read_byte_data(self, addr, reg):
        self._maybe_fail()
        if reg == 0x72:
            return len(self.fifo) >> 8
        if reg == 0x73:
            return len(self.fifo) & 0xFF
        return self.regs.get(reg, 0)

    def read_i2c_block_data(self, addr, reg, n):
        self._maybe_fail()
        assert reg == 0x74 and n <= 32
        data, self.fifo = self.fifo[:n], self.fifo[n:]
        return list(data)

    def write_byte_data(self, addr, reg, value):
        if self.fail_writes:
            self.fail_writes -= 1
            raise OSError("kein ACK")
        self.writes.append((reg, value))
        if reg == 0x6A and value & 0x04:
            self.fifo.clear()

    def close(self):
        pass


class FakeTime:
    """Uhr für das Gyro: steht, bis der Test sie mit `advance` weiterstellt; sleep zählt nur."""

    def __init__(self):
        self.t = 100.0

    def monotonic(self):
        return self.t

    def sleep(self, s):
        self.t += s

    def advance(self, s):
        self.t += s


class GyroDeviceTest(unittest.TestCase):
    def make(self, who=0x68):
        self.bus = FakeSMBus(who)
        self.clock = FakeTime()
        for patch in (mock.patch.object(gyro_mod, "time", self.clock), mock.patch.object(gyro_mod, "SMBus", lambda n: self.bus)):
            patch.start()                               # das Gyro öffnet den Bus beim Neueinrichten selbst wieder
            self.addCleanup(patch.stop)
        return Gyro()

    def settled(self) -> Gyro:
        """Gyro mit gültigem Nullpunkt (Ruhe, Motoren aus)."""
        g = self.make()
        self.bus.push_dps([0.0] * (config.GYRO_SETTLE_SAMPLES + config.GYRO_STILL_SAMPLES))
        self.assertAlmostEqual(g.poll(False), 0.0, places=6)
        return g

    def test_poll_angle_from_fifo(self):
        g = self.settled()
        self.bus.push_dps([50.0] * HZ)                  # 1 s mit 50 °/s
        angle = g.poll(True)
        self.assertAlmostEqual(angle, config.GYRO_SIGN * config.GYRO_SCALE * 50.0, places=2)
        self.assertEqual(g.samples, config.GYRO_SETTLE_SAMPLES + config.GYRO_STILL_SAMPLES + HZ)

    def test_negative_rate_and_big_block(self):
        g = self.settled()
        self.bus.push_dps([-20.0] * 300)                # mehr als ein 32-Byte-Block
        self.assertAlmostEqual(g.poll(True), -config.GYRO_SIGN * config.GYRO_SCALE * 20.0 * 300 / HZ, places=1)

    def test_no_bias_yet_is_none(self):
        g = self.make()
        self.bus.push_dps([1.0] * 10)
        self.assertIsNone(g.poll(False))
        self.assertIn("Nullpunkt", g.status()["text"])

    def test_fifo_overflow_restarts_by_itself(self):
        """Durchsicht 2026-12-02: nach einem Überlauf blieb das Gyro bis zum nächsten Lauf aus. Jetzt: einmal GAP, FIFO gleich neu,
        danach wieder Winkel (stetig weiter vom alten Winkel)."""
        g = self.settled()
        self.bus.push_dps([50.0] * HZ)
        before = g.poll(True)
        self.bus.fifo = bytearray(1020)
        self.assertEqual(g.poll(True), GAP)
        self.assertTrue(g.fault.startswith("FIFO"))
        self.assertEqual((g.overflows, g.restarts), (1, 1))
        self.assertEqual(len(self.bus.fifo), 0)          # gleich neu gestartet
        self.bus.push_dps([10.0] * 20)
        self.assertAlmostEqual(g.poll(True), before + config.GYRO_SIGN * config.GYRO_SCALE * 10.0 * 20 / HZ, places=2)
        self.assertEqual(g.fault, "")

    def test_failed_restart_is_retried_on_every_poll(self):
        g = self.settled()
        self.bus.fifo = bytearray(1020)
        self.bus.fail_writes = 2                        # der Neustart in dieser und der nächsten Abfrage scheitert (am ersten Schreibzugriff)
        self.assertEqual(g.poll(True), GAP)
        self.assertIsNone(g.poll(True))                 # zweiter Versuch scheitert
        self.assertEqual(self.bus.fail_writes, 0)
        self.assertIsNone(g.poll(True))                 # dritter Versuch klappt: FIFO neu, noch keine Messungen
        self.bus.push_dps([10.0] * 20)
        self.assertIsNotNone(g.poll(True))
        self.assertEqual(g.restarts, 1)                 # GAP nur einmal

    def test_sensor_without_data_is_set_up_again(self):
        """Liefert der Sensor keine Messungen mehr (z.B. nach einem Spannungseinbruch zurückgesetzt), richtet poll ihn neu ein,
        wartet GYRO_WAKE_S (ohne zu blockieren) und startet dann den FIFO."""
        g = self.settled()
        self.clock.advance(config.GYRO_STALL_S / 2)
        self.assertIsNotNone(g.poll(False))             # kurz ohne neue Messung: kein Fehler
        self.clock.advance(config.GYRO_STALL_S)
        self.bus.writes.clear()
        self.assertEqual(g.poll(False), GAP)
        self.assertIn((0x6B, 0x01), self.bus.writes)    # aufgeweckt und eingerichtet
        self.assertNotIn((0x6A, 0x04), self.bus.writes) # FIFO noch nicht (Sensor wacht auf)
        self.assertIsNone(g.poll(False))
        self.clock.advance(config.GYRO_WAKE_S)
        self.bus.push_dps([0.0] * 5)                    # Anlauf-Messungen: werden mit dem Neustart verworfen
        self.assertIsNone(g.poll(False))
        self.assertIn((0x6A, 0x04), self.bus.writes)
        self.bus.push_dps([0.0] * 5)
        self.assertIsNotNone(g.poll(False))

    def test_restart_without_answer_is_retried(self):
        g = self.settled()
        self.bus.fail_writes = 1
        g.restart()
        self.assertTrue(g.fault.startswith("keine Antwort"))
        self.assertIsNone(g.poll(False))                # nächste Abfrage startet neu
        self.bus.push_dps([0.0] * 5)
        self.assertIsNotNone(g.poll(False))

    def test_oserror_then_recovers(self):
        g = self.settled()
        self.bus.fail = 1
        self.assertIsNone(g.poll(True))
        self.assertTrue(g.fault.startswith("keine Antwort"))
        self.assertEqual(g.errors, 1)
        self.bus.push_dps([10.0] * 20)
        self.assertIsNotNone(g.poll(True))
        self.assertEqual(g.fault, "")

    def test_wrong_who_am_i_sets_up_later(self):
        g = self.make(who=0x12)                         # kein Fehler beim Anlegen, das Gyro richtet sich später selbst ein
        self.assertIn("Kennung", g.fault)
        self.assertIsNone(g.poll(False))
        self.bus.regs[0x75] = 0x68
        self.assertIsNone(g.poll(False))                # Sperrzeit GYRO_RETRY_S
        self.come_up(g)

    def come_up(self, g):
        """Nach der Sperrzeit: Kennung, Reset, Einstellen, FIFO-Start, jeweils ohne zu warten; danach misst es wieder."""
        self.clock.advance(config.GYRO_RETRY_S)
        self.assertIsNone(g.poll(False))                # Kennung geprüft, Reset läuft
        self.assertIn((0x6B, 0x80), self.bus.writes)
        self.assertIsNone(g.poll(False))                # Reset noch nicht durch
        self.clock.advance(gyro_mod.GYRO_RESET_S)
        self.assertEqual(g.poll(False), GAP)            # eingestellt: der Winkel beginnt neu
        self.clock.advance(config.GYRO_WAKE_S)
        self.assertIsNone(g.poll(False))                # FIFO gestartet
        self.bus.push_dps([0.0] * (config.GYRO_SETTLE_SAMPLES + config.GYRO_STILL_SAMPLES))
        self.assertAlmostEqual(g.poll(False), 0.0, places=6)
        self.assertEqual(g.fault, "")

    def test_absent_at_start_sets_up_later(self):
        self.bus = FakeSMBus()
        self.clock = FakeTime()
        patch = mock.patch.object(gyro_mod, "time", self.clock)
        patch.start()
        self.addCleanup(patch.stop)
        opened = []

        def smbus(n):
            if not opened:
                opened.append(n)
                raise FileNotFoundError("/dev/i2c-1")   # Bus fehlt beim ersten Mal
            return self.bus
        with mock.patch.object(gyro_mod, "SMBus", smbus):
            g = Gyro()
            self.assertTrue(g.fault)
            self.assertIsNone(g.poll(False))
            self.come_up(g)

    def test_lasting_silence_sets_up_again(self):
        g = self.settled()
        self.bus.fail = 10 ** 6                         # Sensor ab jetzt stumm (Kabel ab)
        for _ in range(config.GYRO_FAIL_SETUP):
            self.assertIsNone(g.poll(False))
        self.assertIn("neu eingerichtet", g.fault)
        self.assertIsNone(g.bus)                        # Bus geschlossen, Einrichtung gedrosselt
        reads = self.bus.fail
        for _ in range(50):
            self.assertIsNone(g.poll(False))            # in der Sperrzeit kein Zugriff
        self.assertEqual(self.bus.fail, reads)
        self.bus.fail = 0
        self.come_up(g)

    def test_no_smbus2(self):
        with mock.patch.object(gyro_mod, "SMBus", None):
            with self.assertRaises(RuntimeError):
                Gyro()


def make_robot(gyro_kw=None, start_angle=0.0):
    body = Body(wall_cm=None)
    motors = FakeMotors(body)
    gyro = FakeGyro(motors, **(gyro_kw or {}))
    gyro.angle = start_angle
    robot = robot_for(motors, FakeUltrasonic(body), FakeColor(body), gyro=gyro)
    robot.start_clock()
    robot._gyro_tick()                                  # erster Winkel (wie nach _check am Anfang einer Aktion)
    return robot, gyro


class RobotGyroTest(unittest.TestCase):
    def test_rotate_snap_hits_target(self):
        robot, gyro = make_robot(start_angle=7.0)
        robot._rotate(90, snap=True)
        self.assertEqual(robot.heading_ref, 7.0 + 90)   # Sollrichtung exakt, unabhängig vom Ergebnis der Drehung
        self.assertLessEqual(abs(gyro.angle - robot.heading_ref), config.GYRO_TURN_TOL_DEG + 0.5)

    def test_two_turns_add_up_without_error_with_overshoot(self):
        robot, gyro = make_robot(gyro_kw={"coast_deg": 3.0})
        robot._rotate(90, snap=True)
        robot._rotate(-90, snap=True)
        self.assertEqual(robot.heading_ref, 0.0)
        robot._rotate(90, snap=True)
        robot._rotate(90, snap=True)
        self.assertEqual(robot.heading_ref, 180.0)
        # auch bei 3° Überschwingen bleibt der Fehler klein und summiert sich nicht
        self.assertLessEqual(abs(gyro.angle - 180.0), 3.5)

    def test_unsnapped_rotate_is_relative(self):
        robot, gyro = make_robot(start_angle=10.0)
        robot._rotate(30)
        self.assertEqual(robot.heading_ref, 10.0)         # ohne snap bleibt die Sollrichtung stehen
        self.assertAlmostEqual(gyro.angle, 40.0, delta=config.GYRO_TURN_TOL_DEG + 0.5)

    def test_gyro_failure_mid_turn_finishes_with_encoder(self):
        robot, gyro = make_robot(gyro_kw={"fail_at": 30.0})
        robot._rotate(90, snap=True)                    # darf nicht abstürzen
        self.assertIsNone(robot.yaw)
        self.assertAlmostEqual(gyro.angle, 90.0, delta=8.0)   # Rest nach Encoder (der Fake zählt auch ohne Messwert weiter)
        self.assertFalse(robot._powered)

    def test_snap_turn_without_gyro_value_still_turns_heading_ref(self):
        robot, gyro = make_robot()
        robot._rotate(90, snap=True)
        self.assertEqual(robot.heading_ref, 90.0)
        gyro.fail_at = 0.0                              # Gyro liefert gerade nichts (z.B. eine Lesung ohne Antwort)
        robot._gyro_tick()
        self.assertIsNone(robot.yaw)
        robot._rotate(90, snap=True)                    # nach Encoder, die Sollrichtung dreht trotzdem mit
        self.assertEqual(robot.heading_ref, 180.0)
        gyro.fail_at = None                             # Gyro wieder da: Sollrichtung passt zur wirklichen Richtung
        robot._gyro_tick()
        self.assertLessEqual(abs(robot._heading_err()), 5.0)

    def test_gap_while_standing_keeps_heading_ref(self):
        """Messungen verloren, aber die Motoren waren die ganze Lücke über aus: er hat sich nicht gedreht, die Sollrichtung gilt weiter."""
        robot, gyro = make_robot(start_angle=3.0)
        robot._rotate(90, snap=True)
        robot._gyro_tick()                              # Winkel nach dem Ausrollen (Motoren aus)
        robot.heading_trim, robot._trim_set = 1.5, True
        gyro.gap = True
        robot._gyro_tick()
        self.assertIsNone(robot.yaw)
        self.assertEqual((robot.heading_ref, robot.heading_trim, robot._trim_set), (93.0, 1.5, True))
        robot._gyro_tick()
        self.assertIsNotNone(robot.yaw)                 # gleich wieder da

    def test_gap_while_driving_sets_new_heading_ref(self):
        """Messungen verloren, während die Motoren liefen: der Winkel ist um eine unbekannte Drehung verschoben, die Sollrichtung
        wird neu festgelegt (wie nach Lack of Progress), die nächste Wandschätzung setzt den Trimm ganz."""
        robot, gyro = make_robot()
        robot._ref()
        robot.heading_trim, robot._trim_set = 1.5, True
        robot._dps(100, 100)
        gyro.set(37.0)                                  # in der Lücke gedreht
        gyro.gap = True
        robot._gyro_tick()
        robot._float()
        self.assertEqual((robot.heading_ref, robot.heading_trim, robot._trim_set), (None, 0.0, False))
        robot._gyro_tick()
        self.assertEqual(robot._ref(), 37.0)            # die jetzige Richtung gilt als ausgerichtet
        self.assertEqual(robot._heading_err(), 0.0)

    def test_gap_after_motors_ran_since_last_value(self):
        """Motoren zwischen zwei Abfragen an und wieder aus (nur in der Lücke): zählt auch als bewegt."""
        robot, gyro = make_robot()
        robot._ref()
        robot._dps(100, -100)
        robot._float()
        gyro.gap = True
        robot._gyro_tick()
        self.assertIsNone(robot.heading_ref)

    def test_no_gyro_value_at_start_uses_encoder(self):
        body = Body(wall_cm=None)
        motors = FakeMotors(body)
        robot = robot_for(motors, FakeUltrasonic(body), FakeColor(body), gyro=FakeGyro(motors, fail_at=0.0))
        robot.start_clock()
        robot._rotate(90, snap=True)                    # yaw None: wie ohne Gyro
        self.assertIsNone(robot.heading_ref)
        turned = (motors.pos[0] - motors.pos[1]) / 2 / config.MOTOR_DEG_PER_90 * 90
        self.assertAlmostEqual(turned, 90.0, delta=3.0)

    def test_skew_fix_threshold(self):
        robot, gyro = make_robot()
        gyro.set(0.0)
        self.assertEqual(robot._gyro_skew(None), 0.0)   # setzt auch die Sollrichtung (0)
        gyro.set(config.GYRO_FIX_MIN_DEG * 0.5)
        self.assertEqual(robot._gyro_skew(None), 0.0)
        gyro.set(3.0)
        self.assertAlmostEqual(robot._gyro_skew(None), -3.0)
        gyro.set(-4.0)
        self.assertAlmostEqual(robot._gyro_skew(None), 4.0)
        threshold = max(config.GYRO_FIX_MIN_DEG, robot.turn_lead + config.GYRO_FIX_LEAD_MARGIN_DEG)   # unter dem Vorhalt fährt die Drehung nicht los
        gyro.set(threshold)
        self.assertAlmostEqual(robot._gyro_skew(None), -threshold)
        gyro.set(threshold * 0.9)
        self.assertEqual(robot._gyro_skew(None), 0.0)
        gyro.set(40.0)
        self.assertAlmostEqual(robot._gyro_skew(None), -config.GYRO_FIX_MAX_DEG)

    def test_skew_without_gyro_value_is_none(self):
        robot, gyro = make_robot()
        gyro.fail_at = 0.0
        gyro.set(1.0)
        self.assertIsNone(robot._gyro_skew(None))

    def test_trim_follows_wall_estimate_slowly_and_is_limited(self):
        robot, gyro = make_robot()
        gyro.set(4.0)           # Gyro sagt 4° gedreht, die Wände sagen "gerade" (Schätzung 0): Sollrichtung liegt bei 4°
        robot.heading_ref = 0.0
        robot._gyro_skew(0.0)
        self.assertAlmostEqual(robot.heading_trim, 4.0)          # die erste Schätzung des Laufs gilt ganz
        gyro.set(2.0)
        robot._gyro_skew(0.0)
        self.assertAlmostEqual(robot.heading_trim, 4.0 + config.GYRO_TRIM_GAIN * (2.0 - 4.0))   # danach langsam
        gyro.set(4.0)
        for _ in range(60):
            robot._gyro_skew(0.0)
        self.assertAlmostEqual(robot.heading_trim, 4.0, places=3)       # konvergiert zur Schätzung
        gyro.set(40.0)
        for _ in range(60):
            robot._gyro_skew(0.0)
        self.assertAlmostEqual(robot.heading_trim, config.GYRO_TRIM_MAX_DEG, places=3)   # begrenzt
        gyro.set(-40.0)
        for _ in range(60):
            robot._gyro_skew(0.0)
        self.assertAlmostEqual(robot.heading_trim, -config.GYRO_TRIM_MAX_DEG, places=3)

    def test_trim_unchanged_without_wall_estimate(self):
        robot, gyro = make_robot()
        gyro.set(5.0)
        robot.heading_ref = 0.0
        robot._gyro_skew(None)
        self.assertEqual(robot.heading_trim, 0.0)

    def test_reset_and_relocated_restart_gyro(self):
        robot, gyro = make_robot()
        robot.heading_ref, robot.heading_trim = 12.0, 3.0
        n = gyro.restarts
        robot.relocated()
        self.assertIsNone(robot.heading_ref)
        self.assertEqual(robot.heading_trim, 0.0)
        self.assertEqual(gyro.restarts, n + 1)
        robot.reset()
        self.assertIsNone(robot.yaw)
        self.assertEqual(gyro.restarts, n + 2)

    def test_poll_sensors_passes_powered_false(self):
        robot, gyro = make_robot()
        robot._powered = True
        robot.poll_sensors()
        self.assertFalse(gyro.polls[-1])
        self.assertIn("gyro", robot.sensors())


class SteeringHeadingTest(unittest.TestCase):
    def test_encoder_mode_holds_heading(self):
        s = Steering()
        corr = s.side("left", None, 100.0, (0.0, 0.0), heading=3.0)
        self.assertEqual(s.mode, "encoder")
        self.assertAlmostEqual(corr, config.GYRO_HOLD_K * 3.0)
        self.assertGreater(corr, 0)                      # nach rechts gedreht: nach links lenken
        s.hold(110.0, (0.0, 0.0), heading=-2.0)
        self.assertAlmostEqual(s.raw, -config.GYRO_HOLD_K * 2.0)
        self.assertEqual(s.heading, -2.0)

    def test_encoder_mode_without_heading_uses_encoders(self):
        s = Steering()
        corr = s.side("left", None, 100.0, (0.0, 0.0))
        self.assertEqual(corr, 0.0)
        corr = s.side("right", None, 101.0, (10.0, 0.0))
        self.assertAlmostEqual(corr, config.STEER_ENC_K * 10.0)
        self.assertNotIn("gyro", s.values())

    def test_encoder_heading_ignores_encoders(self):
        s = Steering()
        s.side("left", None, 100.0, (50.0, 0.0), heading=0.0)
        self.assertEqual(s.raw, 0.0)                     # Encoder-Unterschied zählt mit Gyro nicht

    def test_corridor_d_uses_heading(self):
        s = Steering()
        for i in range(4):                               # Gang, beide Seiten mittig
            s.side("left", C, 10.0 + 2 * i, (0.0, 0.0), heading=5.0)
            s.side("right", C, 11.0 + 2 * i, (0.0, 0.0), heading=5.0)
        self.assertEqual(s.mode, "both")
        self.assertAlmostEqual(s.slope, math.sin(math.radians(5.0)))
        self.assertAlmostEqual(s.raw, config.STEER_KD * math.sin(math.radians(5.0)))   # P = 0 (mittig)
        self.assertEqual(s.values()["gyro"], 5.0)

    def test_corridor_heading_is_clamped(self):
        s = Steering()
        for i in range(4):
            s.side("left", C, 10.0 + 2 * i, (0.0, 0.0), heading=45.0)
            s.side("right", C, 11.0 + 2 * i, (0.0, 0.0), heading=45.0)
        self.assertAlmostEqual(s.slope, math.sin(math.radians(config.GYRO_STEER_MAX_DEG)))

    def test_corridor_without_heading_unchanged(self):
        s = Steering()
        for i in range(4):
            s.side("left", C, 10.0 + 2 * i, (0.0, 0.0))
            s.side("right", C, 11.0 + 2 * i, (0.0, 0.0))
        self.assertEqual(s.slope, 0.0)
        self.assertEqual(s.raw, 0.0)
        self.assertIsNone(s.heading)
        self.assertNotIn("gyro", s.values())


if __name__ == "__main__":
    unittest.main()
