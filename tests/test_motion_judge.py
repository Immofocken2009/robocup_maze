"""Tests für hardware/motion_judge.py (Konsistenzprüfer): Szenarien aus dem Prototyp, fehlende Felder, Fuzz, Determinismus."""
import math
import random
import unittest

from hardware import motion_judge
from hardware.motion_judge import MotionJudge, Params, Sample, Verdict

GOOD_CAM = {"dx": 0.0, "dy": 0.0, "zoom": 0.6, "peak": 0.2, "energy": 5.0}
STILL_CAM = {"dx": 0.0, "dy": 0.0, "zoom": 0.0, "peak": 0.2, "energy": 5.0}


def run(judge, seconds, dt=0.1, **kw):
    """Szenario mit festen Werten abspielen, liefert die Zustandsfolge. Die Zeit läuft über Aufrufe hinweg weiter."""
    t0 = getattr(judge, "_t", 0.0)
    out = []
    for i in range(int(round(seconds / dt))):
        t = t0 + (i + 1) * dt
        judge._t = t
        out.append(judge.update(Sample(t=t, **kw)).state)
    return out


class ScenarioTest(unittest.TestCase):
    def test_normal_drive_stays_ok(self):
        j = MotionJudge()
        self.assertEqual(set(run(j, 3, cmd="forward", enc_cmps=13, enc_dps=0, gyro_dps=1.0, cam=GOOD_CAM, us_front_cmps=-12)), {"ok"})

    def test_stuck_forward_detected_after_confirm_time(self):
        j = MotionJudge()
        states = run(j, 2, cmd="forward", enc_cmps=13, enc_dps=0, gyro_dps=0.5, cam=STILL_CAM, us_front_cmps=0.2)
        self.assertEqual(states[0], "ok")
        self.assertEqual(states[-1], "festgefahren")
        self.assertTrue(3 <= states.index("festgefahren") <= 6)

    def test_short_blip_is_ignored(self):
        j = MotionJudge()
        run(j, 1, cmd="forward", enc_cmps=13, enc_dps=0, gyro_dps=0.5, cam=GOOD_CAM, us_front_cmps=-12)
        blip = run(j, 0.2, cmd="forward", enc_cmps=13, enc_dps=0, gyro_dps=0.5, cam=STILL_CAM, us_front_cmps=0.0)
        after = run(j, 1, cmd="forward", enc_cmps=13, enc_dps=0, gyro_dps=0.5, cam=GOOD_CAM, us_front_cmps=-12)
        self.assertEqual(set(blip + after), {"ok"})

    def test_clears_after_free(self):
        j = MotionJudge()
        run(j, 1.5, cmd="forward", enc_cmps=13, enc_dps=0, gyro_dps=0.5, cam=STILL_CAM, us_front_cmps=0.0)
        self.assertEqual(j.verdict.state, "festgefahren")
        states = run(j, 1.0, cmd="forward", enc_cmps=13, enc_dps=0, gyro_dps=0.5, cam=GOOD_CAM, us_front_cmps=-12)
        self.assertEqual(states[-1], "ok")

    def test_camera_without_structure_is_not_trusted(self):
        blind = {"dx": 0.0, "dy": 0.0, "zoom": 0.0, "peak": 0.01, "energy": 0.1}
        j = MotionJudge()
        self.assertEqual(set(run(j, 2, cmd="forward", enc_cmps=13, enc_dps=0, gyro_dps=0.5, cam=blind, us_front_cmps=-12)), {"ok"})

    def test_without_camera_the_judge_claims_nothing_about_translation(self):
        j = MotionJudge()
        states = run(j, 2, cmd="forward", enc_cmps=13, enc_dps=0, gyro_dps=0.5, cam=None, us_front_cmps=0.1)
        self.assertEqual(states[-1], "ok")

    def test_stuck_in_open_space_without_front_wall(self):
        j = MotionJudge()
        states = run(j, 2, cmd="forward", enc_cmps=13, enc_dps=0, gyro_dps=0.5, cam=STILL_CAM, us_front_cmps=None)
        self.assertEqual(states[-1], "festgefahren")

    def test_camera_still_but_ultrasonic_moving_is_a_conflict_not_an_alarm(self):
        j = MotionJudge()
        states = run(j, 2, cmd="forward", enc_cmps=13, enc_dps=0, gyro_dps=0.5, cam=STILL_CAM, us_front_cmps=-12)
        self.assertEqual(set(states), {"ok"})
        self.assertIn("widerspruch", j.verdict.evidence)

    def test_turn_that_does_not_turn(self):
        j = MotionJudge()
        states = run(j, 1.5, cmd="turn", enc_cmps=0, enc_dps=40, gyro_dps=0.5, cam=STILL_CAM)
        self.assertEqual(states[-1], "dreht_nicht")

    def test_normal_turn_is_ok(self):
        cam = {"dx": -230.0, "dy": 0.0, "zoom": 0.0, "peak": 0.2, "energy": 5.0}
        j = MotionJudge()
        self.assertEqual(set(run(j, 2, cmd="turn", enc_cmps=0, enc_dps=42, gyro_dps=42, cam=cam)), {"ok"})

    def test_unexpected_rotation_while_driving(self):
        j = MotionJudge()
        states = run(j, 1.5, cmd="forward", enc_cmps=13, enc_dps=0, gyro_dps=25.0, cam=GOOD_CAM, us_front_cmps=-8)
        self.assertEqual(states[-1], "dreht_komisch")

    def test_pushed_by_hand(self):
        cam = {"dx": 90.0, "dy": 0.0, "zoom": 0.3, "peak": 0.2, "energy": 5.0}
        j = MotionJudge()
        states = run(j, 1.5, cmd="idle", enc_cmps=0, enc_dps=0, gyro_dps=15.0, cam=cam)
        self.assertEqual(states[-1], "geschoben")

    def test_swinging_turn(self):
        cam = {"dx": -230.0, "dy": 90.0, "zoom": 0.6, "peak": 0.2, "energy": 5.0}
        j = MotionJudge()
        states = run(j, 1.5, cmd="turn", enc_cmps=0, enc_dps=42, gyro_dps=42, cam=cam)
        self.assertEqual(states[-1], "schwenkt")

    def test_unknown_when_turn_has_no_evidence(self):
        j = MotionJudge()
        states = run(j, 1.5, cmd="turn", enc_cmps=0, enc_dps=42, gyro_dps=None, cam=None)
        self.assertEqual(states[-1], "unbekannt")

    def test_parameters_are_used(self):
        j = MotionJudge(Params(yaw_max_dps=50.0))
        self.assertEqual(set(run(j, 1.5, cmd="forward", enc_cmps=13, enc_dps=0, gyro_dps=25.0, cam=GOOD_CAM, us_front_cmps=-8)), {"ok"})
        j = MotionJudge(Params(confirm_s=1.0))
        states = run(j, 2, cmd="forward", enc_cmps=13, enc_dps=0, gyro_dps=0.5, cam=STILL_CAM, us_front_cmps=0.2)
        self.assertGreaterEqual(states.index("festgefahren"), 9)

    def test_states_are_known(self):
        j = MotionJudge()
        self.assertIn(j.verdict.state, motion_judge.STATES)
        self.assertIsInstance(j.verdict, Verdict)


class MissingFieldsTest(unittest.TestCase):
    def test_all_optional_none_is_no_alarm(self):
        for cmd in ("forward", "backward", "turn", "idle"):
            j = MotionJudge()
            states = run(j, 3, cmd=cmd, enc_cmps=13 if cmd != "turn" and cmd != "idle" else 0, enc_dps=42 if cmd == "turn" else 0)
            self.assertTrue(set(states) <= {"ok", "unbekannt"}, (cmd, set(states)))

    def test_encoder_none_is_unknown_not_alarm(self):
        j = MotionJudge()
        states = run(j, 2, cmd="forward", enc_cmps=None, enc_dps=None, gyro_dps=30.0, cam=STILL_CAM, us_front_cmps=0.0)
        self.assertEqual(set(states) - {"ok", "unbekannt"}, set())

    def test_missing_time_is_ignored(self):
        j = MotionJudge()
        v = j.update(Sample(t=None, cmd="forward", enc_cmps=13, enc_dps=0))
        self.assertEqual(v.state, "ok")
        v = j.update(Sample(t=float("nan")))
        self.assertEqual(v.state, "ok")

    def test_cam_with_missing_keys_counts_as_blind(self):
        j = MotionJudge()
        states = run(j, 2, cmd="forward", enc_cmps=13, enc_dps=0, gyro_dps=0.5, cam={"dx": 0.0}, us_front_cmps=0.0)
        self.assertEqual(set(states), {"ok"})
        states = run(j, 2, cmd="forward", enc_cmps=13, enc_dps=0, gyro_dps=0.5, cam={}, us_front_cmps=0.0)
        self.assertEqual(set(states), {"ok"})

    def test_cam_fields_none_or_nan(self):
        cam = {"dx": None, "dy": None, "zoom": float("nan"), "peak": 0.2, "energy": 5.0}
        j = MotionJudge()
        self.assertEqual(set(run(j, 2, cmd="forward", enc_cmps=13, enc_dps=0, gyro_dps=0.5, cam=cam, us_front_cmps=0.0)), {"ok"})

    def test_nan_and_inf_inputs_are_unknown(self):
        j = MotionJudge()
        states = run(j, 2, cmd="forward", enc_cmps=13, enc_dps=0, gyro_dps=float("inf"), cam=GOOD_CAM, us_front_cmps=float("nan"),
                     front_cm=float("nan"))
        self.assertEqual(set(states), {"ok"})

    def test_front_cm_none_uses_default_distance(self):
        cam = {"dx": 0.0, "dy": 0.0, "zoom": 0.2, "peak": 0.2, "energy": 5.0}      # 0.2 * 40 = 8 cm/s
        ev = motion_judge.cam_evidence(cam, Params(), 13, None)
        self.assertEqual(ev["translation"], "move")
        ev = motion_judge.cam_evidence(cam, Params(), 13, 5.0)                      # 0.2 * 5 = 1 cm/s
        self.assertNotEqual(ev["translation"], "move")

    def test_cmd_garbage_acts_like_idle(self):
        j = MotionJudge()
        states = run(j, 1, cmd=None, enc_cmps=0, enc_dps=0)
        self.assertEqual(set(states), {"ok"})


class FuzzTest(unittest.TestCase):
    ODD = [None, float("nan"), float("inf"), -float("inf"), 0, 0.0, 1e308, -1e308, 13, -13, 42.5, True, "x", [], {}]

    def random_sample(self, rng, t):
        def num():
            return rng.choice((None, rng.uniform(-300, 300), rng.choice(self.ODD)))
        cam = rng.choice((None, {}, "kaputt", 5,
                          {k: num() for k in ("dx", "dy", "zoom", "peak", "energy")},
                          {"dx": rng.uniform(-300, 300), "zoom": rng.uniform(-1, 1), "peak": 0.2, "energy": 5.0}))
        return Sample(t=t, cmd=rng.choice(("forward", "backward", "turn", "idle", None, 3, "")), enc_cmps=num(), enc_dps=num(),
                      gyro_dps=num(), cam=cam, us_front_cmps=num(), front_cm=num())

    def test_never_raises_and_state_is_known(self):
        for seed in range(20):
            rng = random.Random(seed)
            j = MotionJudge()
            t = 0.0
            for _ in range(300):
                t += rng.choice((0.1, 0.1, 0.2, 0.0, -0.05))          # auch Stillstand und Zeitsprung zurück
                v = j.update(self.random_sample(rng, t if rng.random() > 0.02 else rng.choice(self.ODD)))
                self.assertIn(v.state, motion_judge.STATES)

    def test_garbage_objects_do_not_raise(self):
        j = MotionJudge()
        for obj in (None, 5, "x", object(), {}, [], Sample):
            self.assertIn(j.update(obj).state, motion_judge.STATES)

    def test_random_valid_inputs_never_alarm_without_evidence(self):
        rng = random.Random(7)
        j = MotionJudge()
        t = 0.0
        for _ in range(200):
            t += 0.1
            v = j.update(Sample(t=t, cmd=rng.choice(("forward", "turn", "idle")), enc_cmps=rng.uniform(-20, 20),
                                enc_dps=rng.uniform(-60, 60)))
            self.assertIn(v.state, ("ok", "unbekannt"))


class DeterminismTest(unittest.TestCase):
    def sequence(self, seed, n=250):
        rng = random.Random(seed)
        out, t = [], 0.0
        cams = (None, GOOD_CAM, STILL_CAM, {"dx": -230.0, "dy": 90.0, "zoom": 0.6, "peak": 0.2, "energy": 5.0})
        for _ in range(n):
            t = round(t + 0.1, 3)
            out.append(Sample(t=t, cmd=rng.choice(("forward", "turn", "idle", "backward")), enc_cmps=rng.choice((0, 13, -13)),
                              enc_dps=rng.choice((0, 42)), gyro_dps=rng.choice((None, 0.5, 25.0, 42.0)), cam=rng.choice(cams),
                              us_front_cmps=rng.choice((None, 0.0, -12.0)), front_cm=rng.choice((None, 20.0))))
        return out

    @staticmethod
    def states(judge, samples):
        return [(v.state, v.since) for v in (judge.update(s) for s in samples)]

    def test_same_sequence_same_result_in_two_judges(self):
        for seed in range(5):
            seq = self.sequence(seed)
            self.assertEqual(self.states(MotionJudge(), seq), self.states(MotionJudge(), seq))

    def test_second_pass_after_reset_is_identical(self):
        seq = self.sequence(3)
        j = MotionJudge()
        first = self.states(j, seq)
        j.reset()
        self.assertEqual(self.states(j, seq), first)

    def test_other_judges_do_not_interfere(self):
        seq = self.sequence(4)
        alone = self.states(MotionJudge(), seq)
        a, b = MotionJudge(), MotionJudge()
        mixed = []
        for s in seq:
            mixed.append((a.update(s).state, a.verdict.since))
            b.update(self.sequence(9)[0])
        self.assertEqual(mixed, alone)

    def test_sample_is_not_modified(self):
        cam = dict(GOOD_CAM)
        s = Sample(t=1.0, cmd="forward", enc_cmps=13, enc_dps=0, cam=cam)
        MotionJudge().update(s)
        self.assertEqual(cam, GOOD_CAM)
        self.assertTrue(math.isclose(s.t, 1.0))


if __name__ == "__main__":
    unittest.main()
