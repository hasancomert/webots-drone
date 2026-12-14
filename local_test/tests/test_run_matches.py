"""run_matches.py'yi sahte bir Webots ile uçtan uca sınar (gerçek Webots gerekmez)."""

import contextlib
import csv
import io
import json
import os
import sys
import tempfile
import threading
import time
import unittest
import _thread
from pathlib import Path
from unittest import mock

LOCAL_TEST = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LOCAL_TEST))

import run_matches  # noqa: E402

# Sahte Webots: argv ve ortamı kaydeder, FAKE_WEBOTS_MODE'a göre davranır.
FAKE_WEBOTS = '''#!{python}
import json, os, sys, time
result_file = os.environ["WRESTLING_RESULT_FILE"]
record = {{"argv": sys.argv[1:], "env": {{k: os.environ.get(k) for k in (
    "CI", "PARTICIPANT_NAME", "OPPONENT_NAME", "WRESTLING_REALTIME", "WRESTLING_START_DELAY",
    "WRESTLING_QUIT", "WRESTLING_TRAJ_FILE")}}}}
with open(os.path.join(os.path.dirname(result_file), "fake.json"), "w") as f:
    json.dump(record, f)
mode = os.environ.get("FAKE_WEBOTS_MODE", "ok")
if mode == "hang":
    time.sleep(60)
if mode == "crash":
    print("boom")
    sys.exit(1)
if mode == "official":
    print("Red wins coverage: 0.5 > 0.1", flush=True)
    print("performance:1", flush=True)
    time.sleep(60)
side = {{"ko_max_ms": 0, "falls": 0, "down_s": 0.0, "left_ring": False, "final_head": [0, 0, 0.5]}}
result = {{"complete": True, "winner": "red", "reason": "coverage", "both_ko": False, "end_time_s": 180.01,
          "wall_s": 100.0, "rt_factor": 1.8, "realtime": False,
          "red": dict(side, name="p", coverage=0.5), "blue": dict(side, name="o", coverage=0.1)}}
with open(result_file, "w") as f:
    json.dump(result, f)
print("Red wins coverage: 0.5 > 0.1")
'''


@unittest.skipIf(os.name == 'nt', 'sahte Webots bir shebang script; Windows bunu doğrudan çalıştıramaz')
class RunMatchesCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.webots = root / 'fake-webots'
        self.webots.write_text(FAKE_WEBOTS.format(python=sys.executable), encoding='utf-8')
        self.webots.chmod(0o755)
        self.out = root / 'results.csv'
        self.runs = root / 'runs'
        patcher = mock.patch.dict(os.environ, {'DISPLAY': ':99'})  # xvfb-run gerekmesin
        patcher.start()
        self.addCleanup(patcher.stop)

    def tearDown(self):
        self.tmp.cleanup()

    def run_cli(self, *args, mode='ok'):
        argv = ['--webots', str(self.webots), '--out', str(self.out), '--runs-dir', str(self.runs),
                '--start-delay', '0', *args]
        buffer = io.StringIO()
        with mock.patch.dict(os.environ, {'FAKE_WEBOTS_MODE': mode}), contextlib.redirect_stdout(buffer):
            code = run_matches.main(argv)
        return code, buffer.getvalue()

    def rows(self):
        with self.out.open(newline='', encoding='utf-8') as f:
            return list(csv.DictReader(f))

    def records(self):
        return [json.loads(p.read_text()) for p in sorted(self.runs.rglob('fake.json'))]


class TestRunMatches(RunMatchesCase):
    def test_each_match_becomes_a_csv_row(self):
        code, out = self.run_cli('--participant', 'alice', '--opponent', 'alice,bob', '--n', '2')
        self.assertEqual(code, 0)
        rows = self.rows()
        self.assertEqual([r['opponent'] for r in rows], ['alice', 'alice', 'bob', 'bob'])
        self.assertEqual({(r['status'], r['participant_won'], r['coverage_participant']) for r in rows},
                         {('ok', '1', '0.5')})
        self.assertEqual(list(self.runs.rglob('project')), [])  # geçici projeler silindi
        self.assertEqual(len(list(self.runs.rglob('result.json'))), 4)
        self.assertIn('bob', out)

    def test_official_flags_and_environment_reach_webots(self):
        self.run_cli('--participant', 'alice', '--opponent', 'bob', '--speed', 'realtime')
        record, = self.records()
        self.assertEqual(record['argv'][:6], ['--stdout', '--stderr', '--batch', '--minimize', '--mode=fast',
                                              '--no-rendering'])
        self.assertTrue(record['argv'][-1].endswith('wrestling_local.wbt'))
        self.assertEqual(record['env'], {'CI': None, 'PARTICIPANT_NAME': 'alice', 'OPPONENT_NAME': 'bob',
                                         'WRESTLING_REALTIME': '1', 'WRESTLING_START_DELAY': '0',
                                         'WRESTLING_QUIT': '1', 'WRESTLING_TRAJ_FILE': None})

    def test_parallel_matches_use_separate_ports(self):
        code, _ = self.run_cli('--participant', 'alice', '--opponent', 'bob', '--n', '4', '--parallel', '2')
        self.assertEqual(code, 0)
        ports = {arg for record in self.records() for arg in record['argv'] if arg.startswith('--port=')}
        self.assertTrue(ports <= {'--port=1235', '--port=1236'}, ports)
        self.assertEqual([r['parallel'] for r in self.rows()], ['2'] * 4)

    def test_hanging_webots_is_killed_and_recorded_as_timeout(self):
        code, _ = self.run_cli('--participant', 'alice', '--opponent', 'bob', '--timeout', '2', mode='hang')
        self.assertEqual(code, 1)
        row, = self.rows()
        self.assertEqual((row['status'], row['winner']), ('timeout', ''))

    def test_crash_without_result_is_an_error_row(self):
        code, _ = self.run_cli('--participant', 'alice', '--opponent', 'bob', mode='crash')
        self.assertEqual(code, 1)
        row, = self.rows()
        self.assertEqual(row['status'], 'error')
        self.assertIn('exit=1', row['note'])

    def test_official_referee_result_is_read_from_output(self):
        code, _ = self.run_cli('--participant', 'alice', '--opponent', 'bob', '--referee', 'official',
                               mode='official')
        self.assertEqual(code, 0)
        row, = self.rows()
        self.assertEqual((row['status'], row['winner'], row['coverage_participant'], row['referee']),
                         ('ok', 'participant', '0.5', 'official'))
        self.assertEqual(self.records()[0]['env']['CI'], 'true')

    def test_ctrl_c_stops_running_webots_and_records_cancel(self):
        threading.Timer(2.0, _thread.interrupt_main).start()  # Ctrl+C taklidi
        start = time.monotonic()
        code, _ = self.run_cli('--participant', 'alice', '--opponent', 'bob', '--n', '3', '--timeout', '60',
                               mode='hang')
        self.assertEqual(code, 130)
        self.assertLess(time.monotonic() - start, 20)
        self.assertEqual([r['status'] for r in self.rows()], ['cancelled'])

    def test_dry_run_prepares_project_without_starting_webots(self):
        code, out = self.run_cli('--participant', 'alice', '--opponent', 'bob', '--dry-run')
        self.assertEqual(code, 0)
        self.assertIn('--no-rendering', out)
        self.assertEqual(self.records(), [])
        self.assertEqual(len(list(self.runs.rglob('wrestling_local.wbt'))), 1)
        self.assertFalse(self.out.exists())


class TestArgumentChecks(RunMatchesCase):
    def assert_rejected(self, *args):
        with self.assertRaises(SystemExit) as caught, contextlib.redirect_stderr(io.StringIO()):
            self.run_cli('--participant', 'alice', '--opponent', 'bob', *args)
        self.assertEqual(caught.exception.code, 2)

    def test_gui_cannot_run_in_parallel(self):
        self.assert_rejected('--gui', '--parallel', '2')

    def test_official_referee_cannot_do_real_time_or_trajectory(self):
        self.assert_rejected('--referee', 'official', '--speed', 'realtime')
        self.assert_rejected('--referee', 'official', '--traj')

    def test_csv_with_other_columns_is_rejected_before_any_run(self):
        self.out.write_text('a,b\n1,2\n', encoding='utf-8')
        with self.assertRaises(SystemExit) as caught, contextlib.redirect_stderr(io.StringIO()):
            self.run_cli('--participant', 'alice', '--opponent', 'bob')
        self.assertEqual(caught.exception.code, 2)
        self.assertFalse(self.runs.exists())

    def test_unknown_opponent_is_rejected_before_any_run(self):
        self.assert_rejected_spec('zorro')

    def assert_rejected_spec(self, opponent):
        with self.assertRaises(SystemExit) as caught, contextlib.redirect_stderr(io.StringIO()):
            self.run_cli('--participant', 'alice', '--opponent', opponent)
        self.assertEqual(caught.exception.code, 2)
        self.assertFalse(self.runs.exists())


if __name__ == '__main__':
    unittest.main()
