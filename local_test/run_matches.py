#!/usr/bin/env python3
"""Yerel maç koşturucu: N maçı görüntüsüz oynatır, her maçı bir CSV satırı olarak yazar.

Örnekler (depo kökünden, controller'ların kullandığı Python ile):
  python local_test/run_matches.py --participant working --opponent all --n 10
  python local_test/run_matches.py --participant alice --opponent bob --gui
  python local_test/run_matches.py --participant ref:v1 --opponent eve --n 5 --speed realtime

Kırmızı robot participant, mavi robot opponent. Ayrıntılar: local_test/README.md
"""

import argparse
import json
import os
import platform
import queue
import re
import shutil
import sys
import threading
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from datetime import datetime, timezone
from pathlib import Path

LOCAL_TEST = Path(__file__).resolve().parent
REPO = LOCAL_TEST.parent
sys.path.insert(0, str(LOCAL_TEST))

from harness import results, specs, webots  # noqa: E402
from harness.project import assemble_project  # noqa: E402


def parse_args(argv):
    parser = argparse.ArgumentParser(description='Yerel güreş maçlarını koşturur ve sonuçları CSV\'ye yazar.')
    parser.add_argument('--participant', default='working',
                        help='kırmızı robot: working | ref:<git-ref> | alice..fatima | klasör (varsayılan: working)')
    parser.add_argument('--opponent', default='alice',
                        help='mavi robot(lar), virgülle ayrılmış ya da all (varsayılan: alice)')
    parser.add_argument('--n', type=int, default=1, help='rakip başına maç sayısı (varsayılan: 1)')
    parser.add_argument('--speed', choices=('fast', 'realtime'), default='fast',
                        help='fast: olabildiğince hızlı; realtime: resmi koşu gibi gerçek zamanlı')
    parser.add_argument('--sync', action='store_true',
                        help='robotları senkron yap (deterministik, resmi koşuya uymaz; hata ayıklama için)')
    parser.add_argument('--referee', choices=('local', 'official'), default='local',
                        help='official: resmi hakem (sonuç stdout\'tan okunur, ek ölçüm yok)')
    parser.add_argument('--parallel', type=int, default=1, help='aynı anda koşan maç sayısı (varsayılan: 1)')
    parser.add_argument('--gui', action='store_true', help='Webots penceresini aç, maçı gerçek zamanlı izle')
    parser.add_argument('--webots', help='Webots çalıştırılabilir dosyasının yolu (bulunamazsa)')
    parser.add_argument('--out', type=Path, default=LOCAL_TEST / 'results' / 'matches.csv',
                        help='sonuç CSV dosyası (varsayılan: local_test/results/matches.csv)')
    parser.add_argument('--runs-dir', type=Path, default=LOCAL_TEST / '_runs', help=argparse.SUPPRESS)
    parser.add_argument('--timeout', type=float, default=900, help='maç başına saniye sınırı (varsayılan: 900)')
    parser.add_argument('--start-delay', type=float, default=3.0,
                        help='hakemin başlamadan önce beklediği saniye (resmi CI hakemi: 3)')
    parser.add_argument('--traj', action='store_true', help='kafa konumlarını 10 Hz traj.csv olarak kaydet')
    parser.add_argument('--keep', action='store_true', help='maç sonrası geçici Webots projesini silme')
    parser.add_argument('--label', default=platform.system().lower(), help='CSV\'ye yazılan makine etiketi')
    parser.add_argument('--port-base', type=int, default=1235, help='ilk Webots portu (varsayılan: 1235)')
    parser.add_argument('--dry-run', action='store_true', help='projeyi kur, komutu yaz, Webots\'u başlatma')
    args = parser.parse_args(argv)

    if args.n < 1 or args.parallel < 1:
        parser.error('--n ve --parallel en az 1 olmalı')
    if args.gui and args.parallel != 1:
        parser.error('--gui ile --parallel 1 olmalı')
    if args.referee == 'official' and (args.speed == 'realtime' or args.traj):
        parser.error('--speed realtime ve --traj yalnız yerel hakemle (--referee local) çalışır')
    if args.gui and platform.system() == 'Linux' and not os.environ.get('DISPLAY'):
        parser.error('--gui için ekran (DISPLAY) gerekli')
    try:
        results.check_csv(args.out)
    except ValueError as error:
        parser.error(str(error))
    cache = args.runs_dir / '_refs'
    try:
        args.participant_source = specs.resolve_spec(args.participant, REPO, cache)
        names = specs.DEMOS if args.opponent == 'all' else [s.strip() for s in args.opponent.split(',') if s.strip()]
        args.opponent_sources = [specs.resolve_spec(name, REPO, cache) for name in names]
    except ValueError as error:
        parser.error(str(error))
    try:
        args.webots_path = webots.find_webots(args.webots, system=platform.system(), environ=os.environ)
    except FileNotFoundError as error:
        parser.error(str(error))
    return args


def _safe(name):
    return re.sub(r'[^A-Za-z0-9_.-]+', '_', name)


def _new_run_dir(runs_dir):
    stamp = datetime.now().strftime('%Y%m%d-%H%M%S')
    for suffix in [''] + [f'-{i}' for i in range(1, 100)]:
        run_dir = runs_dir / (stamp + suffix)
        try:
            run_dir.mkdir(parents=True)
            return run_dir
        except FileExistsError:
            continue
    raise RuntimeError(f'{runs_dir} altında yeni koşu klasörü açılamadı')


class MatchRunner:
    def __init__(self, args, run_dir):
        self.args = args
        self.run_dir = run_dir
        self.run_id = run_dir.name
        self.use_xvfb = platform.system() == 'Linux' and not os.environ.get('DISPLAY') and not args.gui
        self.cancel = threading.Event()
        self.slots = queue.Queue()
        for slot in range(args.parallel):
            self.slots.put(slot)
        self.lock = threading.Lock()
        self.done = 0

    def meta(self, number, opponent):
        a, p = self.args, self.args.participant_source
        return {'run_id': self.run_id, 'match': number, 'label': a.label,
                'date_utc': datetime.now(timezone.utc).isoformat(timespec='seconds'),
                'participant': p.name, 'participant_version': p.version, 'opponent': opponent.name,
                'opponent_version': opponent.version, 'speed': 'realtime' if a.gui else a.speed,
                'sync': int(a.sync), 'referee': a.referee, 'parallel': a.parallel, 'webots_exit': ''}

    def prepare(self, number, opponent, slot):
        """Maç klasörünü ve projeyi kurar; (komut, ortam, maç klasörü) döndürür."""
        a = self.args
        match_dir = self.run_dir / f'{number:03d}_{_safe(a.participant_source.name)}_vs_{_safe(opponent.name)}'
        world = assemble_project(match_dir / 'project', REPO, a.participant_source, opponent,
                                 sync=a.sync, referee=a.referee)
        extra = {'PARTICIPANT_NAME': a.participant_source.name, 'OPPONENT_NAME': opponent.name,
                 'WRESTLING_RESULT_FILE': str(match_dir / 'result.json'),
                 'WRESTLING_START_DELAY': f'{a.start_delay:g}',
                 'WRESTLING_REALTIME': '1' if a.speed == 'realtime' else '0',
                 'WRESTLING_QUIT': '0' if a.gui else '1'}
        if a.traj:
            extra['WRESTLING_TRAJ_FILE'] = str(match_dir / 'traj.csv')
        env = webots.webots_env(os.environ, Path(sys.executable), extra)
        if a.referee == 'official':
            env['CI'] = 'true'  # resmi hakem resmi koşudaki gibi davransın: 3 sn bekler, performance: yazar
        command = webots.build_command(a.webots_path, world, gui=a.gui, port=a.port_base + slot,
                                       use_xvfb=self.use_xvfb, xvfb_server=100 + slot)
        return command, env, match_dir

    def play(self, number, opponent, total):
        if self.cancel.is_set():
            return None
        slot = self.slots.get()
        meta = self.meta(number, opponent)
        match_dir = None
        try:
            command, env, match_dir = self.prepare(number, opponent, slot)
            outcome = webots.run_process(command, env, match_dir / 'webots.log',
                                         None if self.args.gui else self.args.timeout,
                                         stop_line='performance:' if self.args.referee == 'official' else None,
                                         cancel=self.cancel)
            meta['webots_exit'] = '' if outcome.exit_code is None else outcome.exit_code
            row = self.make_row(meta, outcome, match_dir)
        except Exception as error:  # noqa: BLE001 - bir maçın hatası diğer maçları durdurmasın
            row = results.row_from_failure(meta, 'error', f'{type(error).__name__}: {error}')
        finally:
            self.slots.put(slot)
            if match_dir is not None and not self.args.keep:
                shutil.rmtree(match_dir / 'project', ignore_errors=True)
        with self.lock:
            results.append_rows(self.args.out, [row])
            self.done += 1
            print(f'[{self.done}/{total}] {self.describe(row)}', flush=True)
        return row

    def make_row(self, meta, outcome, match_dir):
        log = match_dir / 'webots.log'
        if outcome.cancelled:
            return results.row_from_failure(meta, 'cancelled', f'log: {log}')
        if self.args.referee == 'official':
            parsed = results.parse_official_output(log.read_text(encoding='utf-8', errors='replace').splitlines())
            if parsed:
                return results.row_from_official(parsed, meta)
        else:
            result_file = match_dir / 'result.json'
            if result_file.is_file():
                row = results.row_from_result(json.loads(result_file.read_text(encoding='utf-8')), meta)
                if outcome.timed_out:
                    row['note'] = 'Webots sonuçtan sonra kapanmadı, zorla durduruldu'
                return row
        status = 'timeout' if outcome.timed_out else 'error'
        return results.row_from_failure(meta, status, f'exit={outcome.exit_code}; log: {log}')

    @staticmethod
    def describe(row):
        pairing = f'{row["participant"]} vs {row["opponent"]}'
        if row['status'] not in ('ok', 'incomplete'):
            return f'{pairing}: {row["status"].upper()} ({row["note"]})'
        coverage = ''
        if row['coverage_participant'] != '':
            coverage = f', coverage {float(row["coverage_participant"]):.3f}-{float(row["coverage_opponent"]):.3f}'
        timing = ''
        if row['end_time_s'] != '':
            timing = f', {float(row["end_time_s"]):.1f} s, hiz x{row["rt_factor"]}'
        return f'{pairing}: {row["winner"]} kazandi ({row["reason"]}{coverage}{timing}) [{row["status"]}]'


def main(argv=None):
    args = parse_args(argv)
    run_dir = _new_run_dir(args.runs_dir)
    runner = MatchRunner(args, run_dir)
    jobs = [(opponent, k) for opponent in args.opponent_sources for k in range(args.n)]

    if args.dry_run:
        command, env, match_dir = runner.prepare(1, args.opponent_sources[0], 0)
        print('Proje:', match_dir / 'project')
        print('Komut:', ' '.join(f'"{c}"' if ' ' in c else c for c in command))
        print('Controller Python:', sys.executable)
        return 0

    print(f'Webots: {args.webots_path}')
    print(f'{len(jobs)} mac, {args.parallel} paralel, hiz={args.speed}, sync={int(args.sync)}, '
          f'hakem={args.referee}, kosu klasoru: {run_dir}', flush=True)
    rows = []
    pool = ThreadPoolExecutor(max_workers=args.parallel)
    futures = [pool.submit(runner.play, number, opponent, len(jobs))
               for number, (opponent, _) in enumerate(jobs, start=1)]
    pending = set(futures)
    try:
        while pending:
            # Kısa aralıklarla bekle: zaman aşımsız bir kilit beklemesi Windows'ta Ctrl+C ile kesilemiyor.
            done, pending = wait(pending, timeout=0.5, return_when=FIRST_COMPLETED)
            for future in done:
                row = future.result()
                if row is not None:
                    rows.append(row)
    except KeyboardInterrupt:
        print('Durduruluyor: calisan Webots surecleri kapatiliyor...', flush=True)
        runner.cancel.set()
        pool.shutdown(wait=True, cancel_futures=True)
        return 130
    pool.shutdown(wait=True)

    print()
    print(results.summarize(rows))
    print(f'\nCSV: {args.out}')
    return 0 if all(row['status'] == 'ok' for row in rows) else 1


if __name__ == '__main__':
    sys.exit(main())
