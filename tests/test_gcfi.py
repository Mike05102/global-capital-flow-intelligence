import csv
import io
import unittest
from datetime import date, timedelta

import numpy as np

from gcfi.analysis import flow_statistics, holm, make_samples, metrics, position_statistics, research
from gcfi.data import dedupe, number, observation, parse_mof, parse_tic

from gcfi.liquidity import parse_rrp
from gcfi.mmf import rotation

STAMP = '2026-01-11T00:00:00+00:00'
SOURCE = 'https://example.invalid/statistics'


class FlowTest(unittest.TestCase):
    def test_flow_windows_missing_gap_and_z_score(self):
        start = date(2024, 1, 6)
        rows = [observation((start + timedelta(weeks=i)).isoformat(), STAMP, SOURCE, flow=i)
                for i in range(54)]
        stats = flow_statistics(rows)
        self.assertEqual(stats['windows'], {'1d': None, '1w': 53, '4w': 206, '13w': 611, '52w': 1430})
        self.assertEqual(stats['acceleration'], 1)
        self.assertEqual(stats['streak'], 53)
        self.assertGreater(stats['zscore'], 1.7)
        self.assertIsNone(flow_statistics(rows[:-2] + rows[-1:])['windows']['4w'])
        self.assertIsNone(flow_statistics(rows[:-1] + [dict(rows[-1], net_flow=None)])['streak'])

    def test_mof_units_publication_and_missing(self):
        stream = io.StringIO()
        writer = csv.writer(stream)
        writer.writerow(['Final Update  January 10 , 2025', 'Unit: 100 million Yen'])
        writer.writerows([[]] * 13)
        start = date(2024, 1, 7)
        for index in range(52):
            first = start + timedelta(weeks=index)
            last = first + timedelta(days=6)
            row = [''] * 23
            row[0] = f'{first.year}．{first.month}．{first.day}～{last.month}．{last.day}'
            row[3], row[14] = '1,234', '−16'
            writer.writerow(row)
        result = parse_mof(stream.getvalue().encode('cp932'), STAMP)
        self.assertEqual(result['out-equity'][-1]['net_flow'], 123_400_000_000)
        self.assertEqual(result['in-equity'][-1]['net_flow'], -1_600_000_000)
        self.assertEqual(result['out-equity'][-1]['published_date'], '2025-01-10')
        self.assertIsNone(result['out-equity'][-2]['published_date'])
        self.assertEqual(result['in-long'][-1]['status'], 'missing')

    def test_deduplication_refuses_conflicting_values(self):
        row = observation('2025-01-01', STAMP, SOURCE, value=1)
        self.assertEqual(dedupe([row, row]), [row])
        with self.assertRaises(ValueError):
            dedupe([row, dict(row, value=2)])
        self.assertIsNone(number('NaN'))
        self.assertEqual(number('−１２３'), -123)

    def test_tic_uses_comparable_months_and_preserves_holdings(self):
        header = ['country', 'country_code', 'date']
        header += [f'us_lt_{asset}_{field}' for asset in ('total', 'govt_bond', 'corp_bond', 'eqty')
                   for field in ('pos', 'net')]
        rows = [
            ['Japan', '58800', '2023-01', '17', '4', '', '', '', '', '', ''],
            ['Japan', '58800', '2024-02', '20', '-3', '', '', '', '', '', ''],
        ]
        body = 'Millions of dollars\n' + '\n'.join('\t'.join(row) for row in [header, *rows])
        item = parse_tic(body.encode(), STAMP, 2, '2020-01-01')['tic-2-58800-total']
        first, second = item['rows']
        self.assertEqual(item['geography'], 'country')
        self.assertEqual(first['holding_value'], 17_000_000)
        self.assertIsNone(first['net_flow'])
        self.assertEqual(first['holding_status'], 'observed')
        self.assertEqual(second['period_end'], '2024-02-29')
        self.assertEqual(second['net_flow'], -3_000_000)

    def test_positions_use_contracts(self):
        rows = [observation('2025-01-07', STAMP, SOURCE, value=-3, open_interest=100),
                observation('2025-01-14', STAMP, SOURCE, value=5, open_interest=100)]
        self.assertEqual(position_statistics(rows), {'change': 8, 'net_share': .05})
        self.assertIsNone(rows[-1]['net_flow'])


class LiquidityTest(unittest.TestCase):
    def test_rrp_aggregates_distinct_operations_without_inventing_fund_flows(self):
        import json
        sample = [{'operationType': 'Reverse Repo', 'operationDate': '2025-01-02',
                   'operationId': str(index), 'totalAmtAccepted': 1_000_000}
                  for index in range(100)]
        body = json.dumps({'repo': {'operations': sample}})
        rows = parse_rrp(body, STAMP, SOURCE, date(2025, 1, 3))
        self.assertEqual(rows[0]['value'], 100_000_000)
        self.assertIsNone(rows[0]['net_flow'])
        with self.assertRaises(ValueError):
            parse_rrp(json.dumps({'repo': {'operations': [*sample, sample[-1]]}}),
                      STAMP, SOURCE, date(2025, 1, 3))


class MoneyFundsTest(unittest.TestCase):
    def test_estimated_rotation_caps_both_sides_and_excludes_aggregates(self):
        def item(key, flow, leaf=True, end='2026-01-31'):
            return {'id': key, 'leaf': leaf, 'latest': {'net_flow': flow, 'period_end': end}}
        items = [item('a', -80), item('b', -20), item('c', 40), item('d', 30), item('aggregate', 500, False)]
        links = rotation(items)
        self.assertEqual(len(links), 4)
        self.assertAlmostEqual(sum(edge['amount'] for edge in links), 70)
        self.assertAlmostEqual(sum(edge['amount'] for edge in links if edge['to'] == 'c'), 40)
        self.assertTrue(all(edge['status'] == 'estimated' for edge in links))
        self.assertEqual(rotation([*items, item('different', 2, end='2025-12-31')]), [])


class AnalysisTest(unittest.TestCase):
    def test_holm_is_monotone_on_ranked_p_values(self):
        np.testing.assert_allclose(holm([.04, .009, .025]), [.05, .027, .05])

    def test_drawdown_includes_initial_capital(self):
        score = metrics(np.array([-.1, .04]), '2025-01-01', '2025-01-03', 1, np.array([0., 0.]))
        self.assertAlmostEqual(score['max_drawdown'], -.1)
        self.assertEqual(score['win_rate'], .5)

    def test_horizon_labels_do_not_overlap(self):
        start = date(2020, 1, 1)
        rng = np.random.default_rng(8)
        prices = np.exp(np.cumsum(rng.normal(0, .01, 350)))
        rows = [observation((start + timedelta(days=i)).isoformat(), STAMP, SOURCE, price=price)
                for i, price in enumerate(prices)]
        samples = make_samples(rows, 5)
        self.assertTrue(all(a[1] <= b[0] for a, b in zip(samples, samples[1:])))
        result = research(rows)
        self.assertEqual(result['status'], 'NO TRADE')
        self.assertEqual(len(result['horizons']), 6)
        self.assertTrue(result['horizons'][0]['available'])
        self.assertFalse(result['horizons'][-1]['available'])
        self.assertIn('holm_p', result['horizons'][0]['models'][0]['holdout'])


if __name__ == '__main__':
    unittest.main()
