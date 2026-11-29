from datetime import date, datetime, timedelta, timezone
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from gcfi.backtest import HORIZONS, Opportunity, evaluate, holm, instrument_trials, test_horizon
from gcfi.eia import parse
from gcfi.etf_holdings import security_identifier, usable_isin
from gcfi.market_inputs import equity_liquidity
from gcfi.fundamentals import collect_fundamentals, quarter_facts
from gcfi.open_etf import archive_forecast
from gcfi.sec_filings import manager_report, series_map
from urllib.error import HTTPError

START = datetime(2020, 1, 6, 14, 30, tzinfo=timezone.utc)


class IntegratedTest(unittest.TestCase):
    def test_point_in_time_executable_fill_cost_fx_and_revision(self):
        bars, publications, quotes = [], [], []
        for offset in range(30):
            opening = START + timedelta(days=offset)
            close = opening + timedelta(hours=7)
            d = opening.date().isoformat()
            bars.append({'date': d, 'open_at': opening.isoformat(), 'open_kind': 'exchange_open_auction',
                         'open_confirmed_at': (opening + timedelta(seconds=2)).isoformat(), 'open': 100 + offset,
                         'close': 100 + offset, 'close_available_at': close.isoformat(),
                         'benchmark_open': 100 + offset / 2, 'volume': 10000})
            publications.append({'date': d, 'first_seen': (close+timedelta(hours=1)).isoformat(),
                                 'initial_publication_at': close.isoformat(), 'funds': {'ETF': [90, 9, 'ok']},
                                 'first_values': {'ETF': [10, offset / 100, 'ok']}})
            quotes.append({'at': opening.isoformat(), 'available_at': opening.isoformat(),
                           'bid': 149., 'ask': 150., 'kind': 'executable_quote'})
        trials = instrument_trials('ETF', publications, bars, 'USD', 10, 20, quotes)
        first = trials[1][0]
        self.assertEqual(first.entry, START+timedelta(days=21))
        self.assertAlmostEqual(first.flow[0], .20)
        self.assertAlmostEqual(first.long, (122/121)*(149/150)*(.998/1.001)-1)
        self.assertLess(first.benchmark, first.long)
        # Initial provider time is necessary; an early capture cannot substitute.
        del publications[0]['initial_publication_at']
        self.assertEqual(instrument_trials('ETF', publications, bars, 'USD', 10, 20, quotes)[1][0].entry,
                         START+timedelta(days=22))
        quotes[22]['available_at'] = (START+timedelta(days=22, seconds=1)).isoformat()
        self.assertEqual(instrument_trials('ETF', publications, bars, 'USD', 10, 20, quotes)[1][0].entry,
                         START+timedelta(days=23))
        bars[23]['open_kind'] = 'reference_mark'
        self.assertEqual(instrument_trials('ETF', publications, bars, 'USD', 10, 20, quotes)[1][0].entry,
                         START+timedelta(days=24))

    def test_models_evaluate_and_multiplicity_is_global(self):
        rows = []
        for i in range(200):
            enter = START+timedelta(days=i)
            exit = enter+timedelta(days=1)
            flow, r = (1., .02) if i % 3 == 0 else (-1., -.01)
            rows.append(Opportunity(enter, exit, exit, (0., 0., 0., .02, 1.), (flow, 0., 0., 0., 0.),
                                    r, .005, 'down'))
        report = test_horizon(rows, 1)
        self.assertEqual(report['status'], 'evaluated')
        self.assertGreater(report['paired_mean'], 0)
        self.assertLess(report['augmented']['sample'], 30)
        self.assertEqual(report['p'], 1)
        self.assertEqual(len(report['price_validation_returns']), 6)
        self.assertEqual(len(report['price_volume_validation_returns']), 6)
        self.assertAlmostEqual(report['paired_mean'], report['volume_paired_mean'])
        self.assertEqual(report['lead_correlations'][0]['regime'], 'all')
        passing = {**report, 'p': .02}
        family = [passing, {'status': 'insufficient'}, {'status': 'insufficient'}]
        holm(family)
        self.assertAlmostEqual(passing['adjusted_p'], .06)
        self.assertFalse(passing['statistical_pass'])
        self.assertEqual(evaluate([], {})['horizons'], list(HORIZONS))

    def test_eia_restores_missing_days_and_separates_release_edition(self):
        rows = []
        first = date(2026, 5, 18)
        for i in range(25):
            monday = first+timedelta(days=7*i)
            friday = monday+timedelta(days=4)
            rows.append(f'<tr><td>{monday:%Y %b-%d} to {friday:%b-%d}</td>'
                        '<td>80</td><td>NA</td><td>81</td><td>W</td><td>79</td></tr>')
        doc = '<h1>WTI</h1>' + ''.join(rows) + '<td>Release Date: 11/06/2026</td><td>Next Release Date: 11/11/2026</td>'
        release, points = parse(doc.encode(), 'https://example.test/eia', 'WTI', START.isoformat(), date(2026, 11, 7))
        self.assertEqual(release, '2026-11-06')
        self.assertEqual((points[-4]['price'], points[-4]['status']), (None, 'missing'))
        self.assertIsNone(points[-1]['published_at'])

    def test_sec_ids_and_13f_period_are_validated(self):
        self.assertTrue(usable_isin('JP3102000001'))
        self.assertFalse(usable_isin('JP3102000002'))
        self.assertEqual(security_identifier({'isin': 'JP3102000001', 'cusip': '000000000'}), 'JP3102000001')
        self.assertEqual(security_identifier({'isin': 'US0378331005'}), '037833100')
        self.assertIsNone(security_identifier({'isin': 'US0378331005', 'cusip': '123456789'}))
        self.assertEqual(series_map({'fields': ['cik','seriesId','classId','symbol'],
                                    'data': [[1,'S000000001','C1','AAA'], [2,'S000000002','C2','AAA']]}), {})
        issue = {'as_of': '2026-09-30'}
        body = b"""<all><cik>0000123456</cik><periodOfReport>09-30-2026</periodOfReport>
          <filingManager><name>Example</name></filingManager><summaryPage><tableEntryTotal>12</tableEntryTotal>
          <tableValueTotal>1234</tableValueTotal></summaryPage></all>"""
        self.assertEqual(manager_report(body, issue, 'stamp', 123456)['reported_usd'], 1234)
        with self.assertRaises(ValueError):
            manager_report(body, issue, 'stamp', 1)

    def test_earnings_keep_original_quarter_ignore_annual_and_restatement(self):
        first = {'start': '2026-01-01', 'end': '2026-03-31', 'filed': '2026-05-03',
                 'accn': '0000000001-26-000001', 'form': '10-Q', 'val': 100}
        amended = {**first, 'filed': '2026-05-04', 'accn': '0000000001-26-000002', 'val': 200}
        annual = {**amended, 'start': '2025-04-01', 'form': '10-K', 'val': 900}
        document = {'cik': 1, 'facts': {'us-gaap': {'NetIncomeLoss': {'units': {'USD': [first, amended, annual]}}}}}
        results = quarter_facts(document, 1, date(2026, 11, 27), START.isoformat())
        [observed] = results['net-income'][2]
        self.assertEqual((observed['value'], observed['published_date']), (100, '2026-05-03'))
        self.assertIsNone(observed['published_at'])

    def test_sec_fundamentals_stop_at_403_and_retain_dated_archive(self):
        class BlockedSec:
            def __init__(self):
                self.blocked = set()
                self.calls = 0

            def fetch(self, url, _ttl):
                self.calls += 1
                self.blocked.add('data.sec.gov')
                raise HTTPError(url, 403, 'Forbidden', {}, None)

        client = BlockedSec()
        series = collect_fundamentals(date(2026, 11, 29), client)
        self.assertEqual(client.calls, 1)
        self.assertEqual(len({item['group'] for item in series.values()}), 6)
        self.assertTrue(all(item['archived'] for item in series.values()))
        self.assertFalse(collect_fundamentals(date(2027, 1, 1), client))

    def test_forecast_archive_preserves_initial_version_and_missing_liquidity(self):
        with TemporaryDirectory() as folder:
            edition = {'date': '2026-11-25', 'first_seen': '2026-11-27T00:00:00Z', 'source': 'https://example.test',
                       'funds': {'SPY': [100, .8, 'ok', 0], 'QQQ': [4, .3, 'ok', 0]},
                       'first_values': {'SPY': [20, .3, 'ok', 0], 'QQQ': None}}
            [row] = archive_forecast({}, [edition], folder)
            self.assertEqual(row['funds'], {'SPY': [20, .3, 'ok', 0]})
            self.assertEqual(json.loads((Path(folder) / 'forecast-inputs.json').read_text())['sessions'], [row])
        data = equity_liquidity({'date': '2026-11-25', 'rows': [{'cusip': '123456789', 'estimated': -20.},
                                                                 {'cusip': '234567890', 'estimated': 20.}]}, {})
        self.assertEqual(data['allocation_concentration']['hhi'], .5)
        self.assertIsNone(data['rows'][0]['flow_to_turnover_pct'])
