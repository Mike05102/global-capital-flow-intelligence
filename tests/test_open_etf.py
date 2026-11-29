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


class FundAnalysisTest(unittest.TestCase):
    def test_windows_use_reported_calendar_and_exclude_held_rows(self):
        from gcfi.etf_metrics import flow_metrics

        old = [['2026-11-24', 30], ['2026-11-25', 40], ['2026-11-26', 50]]
        profiles = {'SPY': {'daily': old}}
        sessions = [
            {'date': '2026-11-25', 'funds': {'SPY': [None, None, 'held', None]}},
            {'date': '2026-11-26', 'funds': {'SPY': [50, .5, 'ok', 0]}},
        ]
        item = flow_metrics({'SPY': {}}, sessions, profiles)['SPY']
        self.assertEqual(item['windows'], {'1': 50})
        self.assertEqual(item['streak'], 1)
        self.assertIsNone(item['acceleration'])

    def test_same_index_excludes_unconfirmed_and_separates_opposite_signs(self):
        from gcfi.etf_metrics import same_index_offsets

        labels = {ticker: {'index': 'S&P 500'} for ticker in ('SPY', 'IVV', 'SSO')}
        funds = {'SPY': [80, None, 'ok', 0], 'IVV': [-30, None, 'ok', 0], 'SSO': [100, None, 'ok', 0]}
        self.assertEqual(same_index_offsets(labels, funds),
                         [{'index': 'S&P 500', 'in': 80, 'out': 30, 'funds': 2, 'overlap': 30}])

    def test_equity_allocation_only_uses_filings_available_before_session(self):
        from gcfi.etf_holdings import lookthrough

        session = {'date': '2026-11-25', 'funds': {'A': [200, None, 'ok', 0], 'B': [100, None, 'ok', 0]}}
        historical = {'ticker': 'A', 'as_of': '2026-09-30', 'accepted': '2026-11-24T18:00:00Z',
                      'retrieved_at': STAMP, 'source': 'archive',
                      'holdings': [{'name': 'Example', 'cusip': '123456789', 'weight_pct': 25}]}
        result = lookthrough(session, [historical, {**historical, 'ticker': 'B', 'accepted': '2026-11-25T18:00:00Z'}])
        self.assertEqual(result['rows'][0]['estimated'], 50.0)
        self.assertEqual(result['rows'][0]['funds'], ['A'])

    def test_taxonomy_preserves_explicit_country_and_keeps_unknown_leverage_missing(self):
        from gcfi.etf_metrics import classify

        labels = {'EWT': {'region': '台湾'}, 'IBIT': {}, 'XYZ': {}}
        taxonomy = {'EWT': {'category': 'stocks', 'group': 'international-stocks', 'segment': 'china-region'},
                    'IBIT': {'category': 'crypto', 'status': 'desk'}}
        classify(labels, {}, {}, taxonomy)
        self.assertEqual(labels['EWT']['region'], '台湾')
        self.assertEqual(labels['IBIT']['strategy'], 'crypto')
        self.assertIsNone(labels['XYZ']['leverage'])

    def test_signed_contributions_reconcile_without_double_counting(self):
        from gcfi.etf_holdings import lookthrough

        session = {'date': '2026-11-25', 'funds': {'A': [200, None, 'ok', 0], 'B': [-100, None, 'ok', 0],
                                                   'C': [100, None, 'ok', 0]}}
        position = {'name': 'Example', 'cusip': '123456789', 'weight_pct': 25}
        filing = {'ticker': 'A', 'as_of': '2026-09-30', 'accepted': '2026-11-24T18:00:00Z',
                  'retrieved_at': STAMP, 'source': 'archive', 'holdings': [position, position, {**position, 'cusip': '000000000'}]}
        excessive = [{**position, 'weight_pct': 60}, {**position, 'cusip': '234567890', 'weight_pct': 60}]
        output = lookthrough(session, [filing, {**filing, 'ticker': 'B'},
                                       {**filing, 'ticker': 'C', 'holdings': excessive}])
        self.assertEqual(len(output['rows']), 1)
        self.assertEqual(output['sources'][0]['unidentified_rows'], 1)
        self.assertEqual(output['rows'][0]['estimated'], 25)
        self.assertEqual([x['estimated'] for x in output['rows'][0]['contributions']], [50, -25])
        self.assertEqual([(x['ticker'], x['allocated']) for x in output['sources']], [('A', 50), ('B', -25)])

    def test_research_uses_first_version_and_excludes_future_acquisitions(self):
        from datetime import datetime
        from gcfi.forecast_gate import first_observation

        revised = {'date': '2026-11-25', 'first_seen': STAMP,
                   'funds': {'X': [90, 9, 'ok', 0], 'Y': [20, 2, 'ok', 0]},
                   'first_values': {'X': [10, 1, 'ok', 0], 'Y': None}}
        before = datetime.fromisoformat('2026-11-25T22:00:00Z')
        after = datetime.fromisoformat(STAMP)
        self.assertIsNone(first_observation(revised, 'X', before))
        self.assertEqual(first_observation(revised, 'X', after)[0], 10)
        self.assertIsNone(first_observation(revised, 'Y', after))
