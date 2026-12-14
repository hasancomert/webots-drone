"""Webots'u bulur, komut satırını kurar ve süreci zaman aşımıyla çalıştırır (Windows + Linux)."""

import os
import shutil
import signal
import subprocess
import threading
import time
from dataclasses import dataclass
from pathlib import Path

# Resmi koşucunun bayrakları (competition-record-action, metascript/animation.py).
OFFICIAL_FLAGS = ['--stdout', '--stderr', '--batch', '--minimize', '--mode=fast', '--no-rendering']
XVFB_SCREEN = '-screen 0 1280x1024x24'
_WINDOWS_EXE = Path('msys64') / 'mingw64' / 'bin' / 'webots.exe'


def _candidates(system, environ):
    home = environ.get('WEBOTS_HOME')
    if system == 'Windows':
        roots = [Path(home)] if home else []
        if environ.get('ProgramFiles'):
            roots.append(Path(environ['ProgramFiles']) / 'Webots')  # tüm kullanıcılar için kurulum
        if environ.get('LOCALAPPDATA'):
            roots.append(Path(environ['LOCALAPPDATA']) / 'Programs' / 'Webots')  # tek kullanıcı kurulumu
        return [root / _WINDOWS_EXE for root in roots]
    if system == 'Darwin':
        return ([Path(home) / 'Contents' / 'MacOS' / 'webots'] if home else []) + \
               [Path('/Applications/Webots.app/Contents/MacOS/webots')]
    found = shutil.which('webots', path=environ.get('PATH', ''))
    return ([Path(home) / 'webots'] if home else []) + \
           [Path('/usr/local/webots/webots'), Path('/opt/webots/webots')] + ([Path(found)] if found else [])


def find_webots(explicit, *, system, environ):
    """Webots çalıştırılabilir dosyasını bulur; bulamazsa denenen yolları ve --webots ipucunu verir."""
    if explicit:
        path = Path(explicit)
        if not path.is_file():
            raise FileNotFoundError(f'--webots ile verilen dosya yok: {path}')
        return path
    tried = _candidates(system, environ)
    for path in tried:
        if path.is_file():
            return path
    listing = '\n  '.join(str(p) for p in tried) or '(aday yok)'
    raise FileNotFoundError(f'Webots bulunamadı. Denenen yollar:\n  {listing}\n'
                            'Webots kurulu ise yolunu --webots ile verin ya da WEBOTS_HOME ortam değişkenini ayarlayın.')


def build_command(webots, world, *, gui, port, use_xvfb, xvfb_server):
    """Görüntüsüz koşu için resmi bayraklar; gui=True için gerçek zamanlı ve görüntülü."""
    if gui:
        flags = ['--stdout', '--stderr', '--batch', '--mode=realtime']
    else:
        flags = list(OFFICIAL_FLAGS)
    command = [str(webots)] + flags + [f'--port={port}', str(world)]
    if use_xvfb:
        command = ['xvfb-run', '-a', '-n', str(xvfb_server), '-s', XVFB_SCREEN] + command
    return command


def webots_env(base_env, python_exe, extra):
    """Webots için ortam: controller'ların Python'u PATH'te ilk sırada; CI değişkeni kaldırılmış."""
    env = dict(base_env)
    env.pop('CI', None)  # resmi hakemin CI dalı yalnız resmi hakem modunda bilerek açılır
    env['PATH'] = str(Path(python_exe).parent) + os.pathsep + env.get('PATH', '')
    if os.name != 'nt':
        env.setdefault('LANG', 'C.UTF-8')
    env.update(extra)
    return env


@dataclass
class RunOutcome:
    exit_code: object  # int ya da None (zorla durdurulduysa)
    timed_out: bool
    stopped: bool  # stop_line görüldüğü için durduruldu
    wall_s: float
    cancelled: bool = False  # cancel olayı (Ctrl+C) yüzünden durduruldu


def _kill_tree(process):
    if os.name == 'nt':
        subprocess.run(['taskkill', '/T', '/F', '/PID', str(process.pid)], capture_output=True)
        return
    for sig in (signal.SIGTERM, signal.SIGKILL):
        try:
            os.killpg(process.pid, sig)
        except ProcessLookupError:
            return
        try:
            process.wait(timeout=5)
            return
        except subprocess.TimeoutExpired:
            continue


def run_process(command, env, log_path, timeout_s, stop_line=None, cwd=None, cancel=None):
    """Komutu çalıştırır, çıktıyı log_path'e yazar. timeout_s=None: süresiz bekler.

    stop_line verilirse o metni içeren satır görülünce, cancel (threading.Event) kurulunca
    süreç ağacı durdurulur.
    """
    log_path = Path(log_path)
    log_path.parent.mkdir(parents=True, exist_ok=True)
    platform_args = ({'creationflags': subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == 'nt'
                     else {'start_new_session': True})
    start = time.monotonic()
    seen_stop_line = threading.Event()
    with log_path.open('w', encoding='utf-8') as log:
        process = subprocess.Popen(command, env=env, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                   encoding='utf-8', errors='replace', **platform_args)

        def pump():
            for line in process.stdout:
                log.write(line)
                log.flush()
                if stop_line and stop_line in line:
                    seen_stop_line.set()

        reader = threading.Thread(target=pump, daemon=True)
        reader.start()
        timed_out = stopped = cancelled = False
        while process.poll() is None:
            if cancel is not None and cancel.is_set():
                cancelled = True
                break
            if seen_stop_line.is_set():
                stopped = True
                break
            if timeout_s is not None and time.monotonic() - start > timeout_s:
                timed_out = True
                break
            time.sleep(0.2)
        interrupted = stopped or timed_out or cancelled
        if interrupted:
            _kill_tree(process)
        process.wait()
        reader.join(timeout=10)
    return RunOutcome(None if interrupted else process.returncode, timed_out, stopped,
                      time.monotonic() - start, cancelled)
