"""Yerel hakemin resmi hakemle aynı kararı verdiğini ve sonucu doğru yazdığını sınar.

Beklenen değerler elle hesaplandı: hakem döngüsü her 10 ms'de bir kafa konumunu okur,
KO sayacı 10000 ms'yi geçince (1001. adımda) maç biter.
"""

import csv
import json
import tempfile
import unittest
from pathlib import Path

from fake_controller import MODE_REAL_TIME, FakeSim, run_referee

REPO = Path(__file__).resolve().parents[2]
OFFICIAL = REPO / 'controllers' / 'referee' / 'referee.py'
LOCAL = REPO / 'local_test' / 'referee_local' / 'referee_local.py'

RED_START = (-0.88, 0.0, 0.56)
BLUE_START = (0.88, 0.0, 0.56)


def both_standing(index, t_ms):
    return RED_START if index == 0 else BLUE_START


def red_falls_at_5s(index, t_ms):
    if index == 0:
        return (-0.88, 0.0, 0.30) if t_ms >= 5000 else RED_START
    return BLUE_START


def red_walks_half_meter(index, t_ms):
    if index == 0:
        return (-0.88 + 0.5 * min(t_ms, 10000) / 10000, 0.0, 0.56)
    return BLUE_START


def red_down_5s_then_up(index, t_ms):
    if index == 0:
        return (-0.88, 0.0, 0.30) if 5000 <= t_ms < 10000 else RED_START
    return BLUE_START


def red_leaves_ring_upright(index, t_ms):
    if index == 0:
        return (-1.05, 0.0, 0.50) if t_ms >= 3000 else RED_START
    return BLUE_START


SCENARIOS = {
    'red_falls_at_5s': (red_falls_at_5s, 'Red is KO. Blue wins!'),
    'red_walks_half_meter': (red_walks_half_meter, 'Red wins coverage: '),
    'red_down_5s_then_up': (red_down_5s_then_up, 'Blue wins coverage: 0.0 >= 0.0'),
    'both_standing': (both_standing, 'Blue wins coverage: 0.0 >= 0.0'),
    'red_leaves_ring_upright': (red_leaves_ring_upright, 'Red is KO. Blue wins!'),
}


class LocalRefereeCase(unittest.TestCase):
    def run_local(self, trajectory, extra_env=None, stop_at_ms=None):
        """Yerel hakemi çalıştırır; (stdout, sonuç sözlüğü, sim) döndürür."""
        with tempfile.TemporaryDirectory() as tmp:
            result_file = Path(tmp) / 'result.json'
            env = {'WRESTLING_RESULT_FILE': str(result_file), 'WRESTLING_START_DELAY': '0'}
            env.update(extra_env or {})
            sim = FakeSim(trajectory, stop_at_ms=stop_at_ms)
            out = run_referee(LOCAL, sim, env)
            result = json.loads(result_file.read_text(encoding='utf-8'))
        return out, result, sim


class TestSameDecisionAsOfficial(LocalRefereeCase):
    def test_stdout_matches_official_referee_in_every_scenario(self):
        for name, (trajectory, expected_line) in SCENARIOS.items():
            with self.subTest(name):
                official_out = run_referee(OFFICIAL, FakeSim(trajectory))
                local_out, _, _ = self.run_local(trajectory)
                self.assertTrue(official_out.startswith(expected_line), official_out)
                self.assertEqual(local_out, official_out)


class TestResultFile(LocalRefereeCase):
    def test_ko_result(self):
        _, r, _ = self.run_local(red_falls_at_5s)
        self.assertTrue(r['complete'])
        self.assertEqual((r['winner'], r['reason'], r['both_ko']), ('blue', 'ko', False))
        self.assertAlmostEqual(r['end_time_s'], 15.0)
        self.assertEqual(r['red']['ko_max_ms'], 10010)
        self.assertEqual(r['red']['falls'], 1)
        self.assertAlmostEqual(r['red']['down_s'], 10.01)
        self.assertEqual(r['blue']['ko_max_ms'], 0)
        self.assertEqual(r['blue']['falls'], 0)
        self.assertEqual(r['red']['final_head'], [-0.88, 0.0, 0.30])

    def test_coverage_result_runs_full_three_minutes(self):
        _, r, _ = self.run_local(red_walks_half_meter)
        self.assertEqual((r['winner'], r['reason']), ('red', 'coverage'))
        self.assertAlmostEqual(r['end_time_s'], 180.01)
        self.assertAlmostEqual(r['red']['coverage'], 0.5, places=9)
        self.assertEqual(r['blue']['coverage'], 0.0)
        self.assertFalse(r['red']['left_ring'])

    def test_recovered_fall_resets_ko_counter(self):
        _, r, _ = self.run_local(red_down_5s_then_up)
        self.assertEqual((r['winner'], r['reason']), ('blue', 'coverage'))
        self.assertEqual(r['red']['ko_max_ms'], 5000)
        self.assertEqual(r['red']['falls'], 1)
        self.assertAlmostEqual(r['red']['down_s'], 5.0)

    def test_leaving_ring_counts_as_ko_without_falling(self):
        _, r, _ = self.run_local(red_leaves_ring_upright)
        self.assertEqual((r['winner'], r['reason']), ('blue', 'ko'))
        self.assertAlmostEqual(r['end_time_s'], 13.0)
        self.assertTrue(r['red']['left_ring'])
        self.assertEqual(r['red']['falls'], 0)

    def test_names_come_from_environment(self):
        _, r, _ = self.run_local(both_standing, {'PARTICIPANT_NAME': 'v1', 'OPPONENT_NAME': 'alice'})
        self.assertEqual((r['red']['name'], r['blue']['name']), ('v1', 'alice'))

    def test_interrupted_match_is_marked_incomplete(self):
        _, r, _ = self.run_local(both_standing, stop_at_ms=50000)
        self.assertFalse(r['complete'])
        self.assertAlmostEqual(r['end_time_s'], 50.0)


class TestWebotsControl(LocalRefereeCase):
    def test_quits_webots_with_status_zero_by_default(self):
        _, _, sim = self.run_local(red_falls_at_5s)
        self.assertEqual(sim.quit_status, 0)

    def test_simulation_keeps_running_briefly_before_quit(self):
        # Gerçek Webots'ta hakemin son print satırı, kapanmadan önce birkaç adım daha
        # atılmazsa log'a ulaşmıyor (Linux'ta görüldü). Maç 15000 ms'de bitti, son adımla
        # 15010 ms oldu; çıkıştan önce en az 100 ms daha ilerlemeli.
        _, result, sim = self.run_local(red_falls_at_5s)
        self.assertAlmostEqual(result['end_time_s'], 15.0)
        self.assertGreaterEqual(sim.quit_at_ms, 15010 + 100)

    def test_does_not_quit_when_disabled(self):
        _, _, sim = self.run_local(red_falls_at_5s, {'WRESTLING_QUIT': '0'})
        self.assertIsNone(sim.quit_status)

    def test_realtime_flag_switches_simulation_to_real_time(self):
        _, r, sim = self.run_local(red_falls_at_5s, {'WRESTLING_REALTIME': '1'})
        self.assertEqual(sim.modes, [MODE_REAL_TIME])
        self.assertTrue(r['realtime'])

    def test_fast_mode_does_not_touch_simulation_mode(self):
        _, r, sim = self.run_local(red_falls_at_5s)
        self.assertEqual(sim.modes, [])
        self.assertFalse(r['realtime'])


class TestTrajectoryFile(LocalRefereeCase):
    def test_trajectory_is_sampled_every_100_ms(self):
        with tempfile.TemporaryDirectory() as tmp:
            traj = Path(tmp) / 'traj.csv'
            self.run_local(red_walks_half_meter, {'WRESTLING_TRAJ_FILE': str(traj)})
            with traj.open(newline='', encoding='utf-8') as f:
                rows = list(csv.DictReader(f))
        self.assertEqual(list(rows[0].keys()), ['t', 'red_x', 'red_y', 'red_z', 'blue_x', 'blue_y', 'blue_z'])
        self.assertEqual(len(rows), 1801)  # 0.0, 0.1, ..., 180.0 s
        row_5s = rows[50]
        self.assertAlmostEqual(float(row_5s['t']), 5.0)
        self.assertAlmostEqual(float(row_5s['red_x']), -0.63, places=6)


if __name__ == '__main__':
    unittest.main()
