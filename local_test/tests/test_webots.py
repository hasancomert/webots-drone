"""Webots'u bulma, komut satırı, ortam değişkenleri ve süreç yönetimini sınar."""

import os
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

LOCAL_TEST = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LOCAL_TEST))

from harness.webots import build_command, find_webots, run_process, webots_env  # noqa: E402


def make_file(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text('', encoding='utf-8')
    return path


class TestFindWebots(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_explicit_path_is_used(self):
        exe = make_file(self.root / 'my' / 'webots')
        self.assertEqual(find_webots(str(exe), system='Linux', environ={}), exe)

    def test_missing_explicit_path_is_an_error(self):
        with self.assertRaises(FileNotFoundError):
            find_webots(str(self.root / 'nope'), system='Linux', environ={})

    def test_windows_install_under_program_files(self):
        exe = make_file(self.root / 'Webots' / 'msys64' / 'mingw64' / 'bin' / 'webots.exe')
        self.assertEqual(find_webots(None, system='Windows', environ={'ProgramFiles': str(self.root)}), exe)

    def test_windows_per_user_install(self):
        exe = make_file(self.root / 'Programs' / 'Webots' / 'msys64' / 'mingw64' / 'bin' / 'webots.exe')
        self.assertEqual(find_webots(None, system='Windows', environ={'LOCALAPPDATA': str(self.root)}), exe)

    def test_webots_home_has_priority_on_windows(self):
        make_file(self.root / 'pf' / 'Webots' / 'msys64' / 'mingw64' / 'bin' / 'webots.exe')
        home_exe = make_file(self.root / 'home' / 'msys64' / 'mingw64' / 'bin' / 'webots.exe')
        environ = {'ProgramFiles': str(self.root / 'pf'), 'WEBOTS_HOME': str(self.root / 'home')}
        self.assertEqual(find_webots(None, system='Windows', environ=environ), home_exe)

    def test_linux_webots_home(self):
        exe = make_file(self.root / 'webots')
        self.assertEqual(find_webots(None, system='Linux', environ={'WEBOTS_HOME': str(self.root)}), exe)

    def test_not_found_tells_how_to_fix(self):
        with self.assertRaisesRegex(FileNotFoundError, '--webots'):
            find_webots(None, system='Windows', environ={'ProgramFiles': str(self.root)})


class TestBuildCommand(unittest.TestCase):
    WEBOTS = Path('/w/webots')
    WORLD = Path('/p/worlds/x.wbt')

    def test_headless_uses_the_official_flags(self):
        command = build_command(self.WEBOTS, self.WORLD, gui=False, port=1235, use_xvfb=False, xvfb_server=100)
        self.assertEqual(command, [str(self.WEBOTS), '--stdout', '--stderr', '--batch', '--minimize', '--mode=fast',
                                   '--no-rendering', '--port=1235', str(self.WORLD)])

    def test_xvfb_wraps_headless_run_with_its_own_server_number(self):
        command = build_command(self.WEBOTS, self.WORLD, gui=False, port=1236, use_xvfb=True, xvfb_server=101)
        self.assertEqual(command[:6], ['xvfb-run', '-a', '-n', '101', '-s', '-screen 0 1280x1024x24'])
        self.assertEqual(command[6], str(self.WEBOTS))

    def test_gui_renders_in_real_time(self):
        command = build_command(self.WEBOTS, self.WORLD, gui=True, port=1235, use_xvfb=False, xvfb_server=100)
        self.assertIn('--mode=realtime', command)
        self.assertNotIn('--minimize', command)
        self.assertNotIn('--no-rendering', command)


class TestWebotsEnv(unittest.TestCase):
    def test_controller_python_comes_first_and_ci_is_removed(self):
        python_exe = Path('/venv/bin/python3')
        env = webots_env({'PATH': '/usr/bin', 'CI': 'true'}, python_exe, {'X': '1'})
        self.assertEqual(env['PATH'].split(os.pathsep)[0], str(python_exe.parent))
        self.assertNotIn('CI', env)
        self.assertEqual(env['X'], '1')


def python(code):
    return [sys.executable, '-c', code]


class TestRunProcess(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.log = Path(self.tmp.name) / 'run.log'

    def tearDown(self):
        self.tmp.cleanup()

    def test_exit_code_and_output_are_kept(self):
        outcome = run_process(python('print("merhaba"); import sys; sys.exit(3)'), dict(os.environ), self.log, 30)
        self.assertEqual((outcome.exit_code, outcome.timed_out, outcome.stopped), (3, False, False))
        self.assertIn('merhaba', self.log.read_text(encoding='utf-8'))

    def test_stop_line_ends_the_run_early(self):
        code = 'import time; print("performance:1", flush=True); time.sleep(60)'
        outcome = run_process(python(code), dict(os.environ), self.log, 30, stop_line='performance:')
        self.assertTrue(outcome.stopped)
        self.assertLess(outcome.wall_s, 20)

    def test_cancel_event_stops_the_run(self):
        cancel = threading.Event()
        threading.Timer(1.0, cancel.set).start()
        outcome = run_process(python('import time; time.sleep(60)'), dict(os.environ), self.log, 30, cancel=cancel)
        self.assertEqual((outcome.cancelled, outcome.timed_out, outcome.exit_code), (True, False, None))
        self.assertLess(outcome.wall_s, 20)

    @unittest.skipIf(os.name == 'nt', 'süreç ağacı denetimi /proc ile yapılıyor')
    def test_timeout_kills_the_whole_process_tree(self):
        pid_file = Path(self.tmp.name) / 'grandchild.pid'
        code = ('import subprocess, sys, time; '
                'p = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"]); '
                f'open(r"{pid_file}", "w").write(str(p.pid)); time.sleep(60)')
        outcome = run_process(python(code), dict(os.environ), self.log, 3)
        self.assertTrue(outcome.timed_out)
        grandchild = int(pid_file.read_text())
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline and process_alive(grandchild):
            time.sleep(0.1)
        self.assertFalse(process_alive(grandchild))


def process_alive(pid):
    try:
        with open(f'/proc/{pid}/stat', encoding='utf-8') as f:
            state = f.read().rsplit(')', 1)[1].split()[0]
    except FileNotFoundError:
        return False
    return state != 'Z'  # zombi: ölmüş, sadece ebeveynin onu toplaması bekleniyor


if __name__ == '__main__':
    unittest.main()
