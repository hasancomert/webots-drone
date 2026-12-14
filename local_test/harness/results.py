"""Hakem sonucunu CSV satırına çevirir, CSV'ye ekler ve özet çıkarır.

Kırmızı robot her zaman participant (bizim taraf), mavi robot her zaman opponent.
"""

import csv
import re
from pathlib import Path

META_FIELDS = ['run_id', 'match', 'date_utc', 'label', 'participant', 'participant_version', 'opponent',
               'opponent_version', 'speed', 'sync', 'referee', 'parallel', 'webots_exit']
RESULT_FIELDS = ['status', 'winner', 'participant_won', 'reason', 'both_ko', 'end_time_s',
                 'coverage_participant', 'coverage_opponent', 'ko_max_ms_participant', 'ko_max_ms_opponent',
                 'falls_participant', 'falls_opponent', 'down_s_participant', 'down_s_opponent',
                 'left_ring_participant', 'left_ring_opponent', 'wall_s', 'rt_factor', 'note']
CSV_FIELDS = META_FIELDS + RESULT_FIELDS
_PER_SIDE = ('coverage', 'ko_max_ms', 'falls', 'down_s', 'left_ring')


def _empty_row(meta):
    row = {field: '' for field in CSV_FIELDS}
    row.update({field: meta[field] for field in META_FIELDS})
    return row


def _set_winner(row, winner_color):
    participant_won = 1 if winner_color == 'red' else 0
    row['winner'] = 'participant' if participant_won else 'opponent'
    row['participant_won'] = participant_won


def row_from_result(result, meta):
    """referee_local'in JSON sonucundan CSV satırı."""
    row = _empty_row(meta)
    _set_winner(row, result['winner'])
    row.update(status='ok' if result['complete'] else 'incomplete', reason=result['reason'],
               both_ko=int(result['both_ko']), end_time_s=result['end_time_s'], wall_s=result['wall_s'],
               rt_factor=result['rt_factor'])
    for color, side in (('red', 'participant'), ('blue', 'opponent')):
        for key in _PER_SIDE:
            value = result[color][key]
            row[f'{key}_{side}'] = int(value) if isinstance(value, bool) else value
    return row


def row_from_failure(meta, status, note):
    """Sonuç alınamayan maç (timeout, error) için satır."""
    row = _empty_row(meta)
    row.update(status=status, note=note)
    return row


_KO = re.compile(r'(Red|Blue) is KO\. (Red|Blue) wins!')
_COVERAGE = re.compile(r'(Red|Blue) wins coverage: (\S+) >=? (\S+)')
_BOTH_KO = 'Both robots are KO! Coverage rule applies.'


def parse_official_output(lines):
    """Resmi hakemin stdout satırlarından sonucu çıkarır; sonuç satırı yoksa None."""
    both_ko = False
    for line in lines:
        if _BOTH_KO in line:
            both_ko = True
        match = _KO.search(line)
        if match:
            return {'winner': match.group(2).lower(), 'reason': 'ko', 'both_ko': both_ko,
                    'coverage_red': None, 'coverage_blue': None}
        match = _COVERAGE.search(line)
        if match:
            winner = match.group(1).lower()
            winner_coverage, loser_coverage = float(match.group(2)), float(match.group(3))
            red, blue = (winner_coverage, loser_coverage) if winner == 'red' else (loser_coverage, winner_coverage)
            return {'winner': winner, 'reason': 'coverage', 'both_ko': both_ko,
                    'coverage_red': red, 'coverage_blue': blue}
    return None


def row_from_official(parsed, meta):
    """Resmi hakem çıktısından CSV satırı (resmi hakem düşme vb. ölçümleri vermez)."""
    row = _empty_row(meta)
    _set_winner(row, parsed['winner'])
    row.update(status='ok', reason=parsed['reason'], both_ko=int(parsed['both_ko']))
    if parsed['coverage_red'] is not None:
        row.update(coverage_participant=parsed['coverage_red'], coverage_opponent=parsed['coverage_blue'])
    return row


def check_csv(path):
    """Dosya varsa başlığı CSV_FIELDS ile aynı olmalı; değilse ValueError. Dosya var mı döndürür."""
    path = Path(path)
    if not (path.is_file() and path.stat().st_size > 0):
        return False
    with path.open(newline='', encoding='utf-8') as f:
        header = next(csv.reader(f), [])
    if header != CSV_FIELDS:
        raise ValueError(f'{path} farklı sütunlarla yazılmış; yeni bir dosya için --out kullanın.')
    return True


def append_rows(path, rows):
    """Satırları CSV'ye ekler; dosya yoksa başlıkla oluşturur, başlığı farklıysa ValueError."""
    path = Path(path)
    exists = check_csv(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('a', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=CSV_FIELDS)
        if not exists:
            writer.writeheader()
        writer.writerows(rows)


def _mean(values):
    values = [float(v) for v in values if v not in ('', None)]
    return sum(values) / len(values) if values else None


def aggregate(rows):
    """(participant, opponent) çifti başına sayımlar; satırlar CSV'den okunmuş (metin) da olabilir."""
    groups = {}
    for row in rows:
        groups.setdefault((row['participant'], row['opponent']), []).append(row)
    stats = []
    for (participant, opponent), group in groups.items():
        ok = [r for r in group if r['status'] == 'ok']
        won = [r for r in ok if str(r['participant_won']) == '1']
        lost = [r for r in ok if str(r['participant_won']) == '0']
        stats.append({
            'participant': participant, 'opponent': opponent, 'ok': len(ok), 'failed': len(group) - len(ok),
            'wins': len(won), 'losses': len(lost),
            'ko_wins': sum(r['reason'] == 'ko' for r in won), 'ko_losses': sum(r['reason'] == 'ko' for r in lost),
            'mean_coverage_participant': _mean(r['coverage_participant'] for r in ok),
            'mean_coverage_opponent': _mean(r['coverage_opponent'] for r in ok),
            'mean_rt_factor': _mean(r['rt_factor'] for r in ok),
        })
    return stats


def summarize(rows):
    """aggregate() sonucunu terminal için düz metin tabloya çevirir (yalnız ASCII)."""
    def fmt(value):
        return '-' if value is None else f'{value:.3f}'

    lines = [f'{"participant":<14} {"opponent":<10} {"ok":>3} {"fail":>4} {"W":>3} {"L":>3} {"KO-W":>4} '
             f'{"KO-L":>4} {"cov_p":>6} {"cov_o":>6} {"speed":>6}']
    for s in aggregate(rows):
        lines.append(f'{s["participant"]:<14} {s["opponent"]:<10} {s["ok"]:>3} {s["failed"]:>4} {s["wins"]:>3} '
                     f'{s["losses"]:>3} {s["ko_wins"]:>4} {s["ko_losses"]:>4} '
                     f'{fmt(s["mean_coverage_participant"]):>6} {fmt(s["mean_coverage_opponent"]):>6} '
                     f'{fmt(s["mean_rt_factor"]):>6}')
    return '\n'.join(lines)
