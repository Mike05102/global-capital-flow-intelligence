import unittest
from datetime import date

from gcfi.open_etf import CREDIT, daily_snapshot, merge_snapshot

STAMP = '2026-11-28T12:00:00+00:00'


class OpenETFTest(unittest.TestCase):
    def setUp(self):
        self.raw = {
            'cite': {'publisher': 'ETFIQ', 'class': 'ETFIQ-computed', 'license': CREDIT['license']},
            'asOf': '2026-11-27', 'basis': 'daily', 'window': {'days': 1},
            'funds': [{'ticker': f'A{i}', 'status': 'ok', 'basis': 'daily', 'flowUsd': i,
                       'flowPctOfStartNetAssets': .2, 'startNetAssetsUsd': 800} for i in range(300)],
        }

    def test_attribution_and_held_missingness(self):
        self.raw['funds'][1].update(held=True, flowUsd=800)
        self.raw['funds'][2].update(status='spans-sessions')
        record, _ = daily_snapshot(self.raw, 'source', STAMP, date(2026, 11, 28))
        self.assertEqual(record['funds']['A0'][:3], [0, .2, 'ok'])
        self.assertEqual(record['funds']['A1'][:3], [None, None, 'held'])
        self.assertEqual(record['funds']['A2'][:3], [None, None, 'multi'])
        self.assertNotIn(800, record['funds']['A0'])
        self.raw['cite']['class'] = 'issuer'
        with self.assertRaises(ValueError):
            daily_snapshot(self.raw, 'source', STAMP, date(2026, 11, 28))

    def test_deduplication_and_revision_preserve_first_value(self):
        day = '2026-11-27'
        editions = {day: {'date': day, 'first_seen': STAMP, 'funds': {'X': [1]}}}
        merge_snapshot(editions, {'date': day, 'first_seen': 'later', 'funds': {'X': [1]}})
        self.assertNotIn('revised', editions[day])
        for amount in (2, 3):
            merge_snapshot(editions, {'date': day, 'first_seen': 'later', 'funds': {'X': [amount], 'Y': [4]}})
        self.assertEqual(editions[day]['first_values'], {'X': [1], 'Y': None})
        self.assertEqual(editions[day]['first_seen'], STAMP)
