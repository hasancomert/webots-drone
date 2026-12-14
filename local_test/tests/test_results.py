"""Hakem sonucunun CSV satırına çevrilmesini, CSV'ye eklemeyi ve özeti sınar."""

import csv
import sys
import tempfile
import unittest
from pathlib import Path

LOCAL_TEST = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LOCAL_TEST))

from harness.results import (CSV_FIELDS, aggregate, append_rows, parse_official_output,  # noqa: E402
                             row_from_failure, row_from_official, row_from_result, summarize)

META = {'run_id': 'r1', 'match': 1, 'date_utc': '2026-12-14T12:00:00Z', 'label': 'linux',
        'participant': 'v1', 'participant_version': 'abc1234', 'opponent': 'alice',
        'opponent_version': '990c4e4', 'speed': 'fast', 'sync': 0, 'referee': 'local', 'parallel': 1,
        'webots_exit': 0}


def referee_result(winner, reason, red_coverage, blue_coverage, complete=True):
    side = {'name': 'x', 'ko_max_ms': 0, 'falls': 0, 'down_s': 0.0, 'left_ring': False, 'final_head': [0, 0, 0.5]}
    return {'complete': complete, 'winner': winner, 'reason': reason, 'both_ko': False, 'end_time_s': 180.01,
            'wall_s': 100.0, 'rt_factor': 1.8, 'realtime': False,
            'red': dict(side, coverage=red_coverage, falls=2), 'blue': dict(side, coverage=blue_coverage)}


class TestRowFromResult(unittest.TestCase):
    def test_red_is_the_participant(self):
        row = row_from_result(referee_result('red', 'coverage', 0.8, 0.2), META)
        self.assertEqual((row['winner'], row['participant_won'], row['reason']), ('participant', 1, 'coverage'))
        self.assertEqual((row['coverage_participant'], row['coverage_opponent']), (0.8, 0.2))
        self.assertEqual((row['falls_participant'], row['falls_opponent']), (2, 0))
        self.assertEqual((row['status'], row['opponent'], row['end_time_s']), ('ok', 'alice', 180.01))
        self.assertEqual(set(row), set(CSV_FIELDS))

    def test_blue_win_is_an_opponent_win(self):
        row = row_from_result(referee_result('blue', 'ko', 0.1, 0.0), META)
        self.assertEqual((row['winner'], row['participant_won'], row['reason']), ('opponent', 0, 'ko'))

    def test_interrupted_match_is_flagged(self):
        row = row_from_result(referee_result('blue', 'coverage', 0.1, 0.1, complete=False), META)
        self.assertEqual(row['status'], 'incomplete')

    def test_failure_row_keeps_match_identity_and_no_result(self):
        row = row_from_failure(META, 'timeout', 'no result after 900 s')
        self.assertEqual((row['status'], row['note'], row['opponent']), ('timeout', 'no result after 900 s', 'alice'))
        self.assertEqual((row['winner'], row['participant_won'], row['coverage_participant']), ('', '', ''))


class TestOfficialOutput(unittest.TestCase):
    CASES = [
        (['INFO: referee: Starting controller', 'Red is KO. Blue wins!'], ('blue', 'ko', False, None, None)),
        (['Blue is KO. Red wins!'], ('red', 'ko', False, None, None)),
        (['Red wins coverage: 0.5 > 0.25'], ('red', 'coverage', False, 0.5, 0.25)),
        (['Blue wins coverage: 0.25 >= 0.25'], ('blue', 'coverage', False, 0.25, 0.25)),
        (['Both robots are KO! Coverage rule applies.', 'Blue wins coverage: 0.3 >= 0.1'],
         ('blue', 'coverage', True, 0.1, 0.3)),
    ]

    def test_every_official_result_line_is_understood(self):
        for lines, (winner, reason, both_ko, red, blue) in self.CASES:
            with self.subTest(lines[-1]):
                parsed = parse_official_output(lines)
                self.assertEqual((parsed['winner'], parsed['reason'], parsed['both_ko']), (winner, reason, both_ko))
                self.assertEqual((parsed['coverage_red'], parsed['coverage_blue']), (red, blue))

    def test_output_without_result_gives_none(self):
        self.assertIsNone(parse_official_output(['INFO: nothing happened']))

    def test_official_row_maps_red_to_participant(self):
        row = row_from_official(parse_official_output(['Red wins coverage: 0.5 > 0.25']), META)
        self.assertEqual((row['winner'], row['participant_won']), ('participant', 1))
        self.assertEqual((row['coverage_participant'], row['coverage_opponent']), (0.5, 0.25))
        self.assertEqual(row['falls_participant'], '')


class TestAppendRows(unittest.TestCase):
    def test_header_is_written_once(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'sub' / 'matches.csv'
            row = row_from_result(referee_result('red', 'coverage', 0.8, 0.2), META)
            append_rows(path, [row])
            append_rows(path, [row])
            with path.open(newline='', encoding='utf-8') as f:
                lines = list(csv.reader(f))
        self.assertEqual(lines[0], CSV_FIELDS)
        self.assertEqual(len(lines), 3)

    def test_file_with_other_columns_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'old.csv'
            path.write_text('a,b\n1,2\n', encoding='utf-8')
            with self.assertRaisesRegex(ValueError, '--out'):
                append_rows(path, [row_from_failure(META, 'error', '')])


class TestAggregate(unittest.TestCase):
    def test_wins_losses_and_ko_are_counted_per_opponent(self):
        rows = [row_from_result(referee_result('red', 'ko', 0.6, 0.0), META),
                row_from_result(referee_result('red', 'coverage', 0.8, 0.2), META),
                row_from_result(referee_result('blue', 'ko', 0.2, 0.0), META),
                row_from_failure(dict(META, opponent='bob'), 'timeout', '')]
        alice, bob = aggregate(rows)
        self.assertEqual((alice['opponent'], alice['ok'], alice['failed']), ('alice', 3, 0))
        self.assertEqual((alice['wins'], alice['losses'], alice['ko_wins'], alice['ko_losses']), (2, 1, 1, 1))
        self.assertAlmostEqual(alice['mean_coverage_participant'], (0.6 + 0.8 + 0.2) / 3)
        self.assertAlmostEqual(alice['mean_rt_factor'], 1.8)
        self.assertEqual((bob['opponent'], bob['ok'], bob['failed'], bob['wins']), ('bob', 0, 1, 0))

    def test_rows_read_back_from_csv_aggregate_the_same(self):
        rows = [row_from_result(referee_result('red', 'coverage', 0.8, 0.2), META)]
        as_text = [{key: str(value) for key, value in row.items()} for row in rows]
        self.assertEqual(aggregate(as_text), aggregate(rows))

    def test_summary_names_each_pairing(self):
        text = summarize([row_from_result(referee_result('red', 'ko', 0.6, 0.0), META),
                          row_from_failure(dict(META, opponent='bob'), 'error', '')])
        self.assertIn('alice', text)
        self.assertIn('bob', text)


if __name__ == '__main__':
    unittest.main()
