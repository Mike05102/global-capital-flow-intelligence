import tempfile
import unittest
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import Mock, patch
from urllib.error import HTTPError

from gcfi import prospective
from gcfi.backtest import HORIZONS, MIN_TRAIN, Opportunity, session_features
from gcfi.credit import credit_rows
from gcfi.data import download
from gcfi.pink_sheet import INDICATORS, monthly_rows

OPEN = datetime(2026, 11, 30, 14, 30, tzinfo=timezone.utc)
URL = 'https://etfiq.com/data/flows/daily/latest.json'


class ProspectiveTest(unittest.TestCase):
    def setUp(self):
        self.started = OPEN - timedelta(days=1)
        self.tape = prospective.empty_tape(self.started.isoformat())
        self.current = {'date': '2026-11-25', 'source': URL, 'retrieved_at': '2026-11-26T00:00:00Z',
                        'funds': {'SPY': [100., .2, 'ok', 0.], 'NOT-ENROLLED': [10., .1, 'ok', 0.]}}

    def record(self, hour, outcome='fetched'):
        prospective.record(self.tape, self.current, (self.started+timedelta(hours=hour)).isoformat(),
                           outcome, URL, ['SPY'])

    def test_records_first_and_revisions_without_rewriting_or_replaying_archive(self):
        self.record(0)
        self.record(1, 'not_modified')
        self.current['funds']['SPY'] = [200., .3, 'ok', 0.]
        self.record(2, 'stale')
        self.assertEqual(prospective.first_editions(self.tape)[0]['funds']['SPY'][0], 100)
        self.record(3)
        self.record(3)
        prospective.validate(self.tape, URL)
        self.assertEqual(self.tape['polls'], 4)
        self.assertEqual(list(self.tape['observations']), ['2026-11-25'])
        self.assertIsNone(prospective.version_at(self.tape, '2026-11-25', self.started-timedelta(seconds=1)))
        self.assertEqual(prospective.version_at(self.tape, '2026-11-25', self.started)['funds']['SPY'][0], 100)
        self.assertEqual(prospective.version_at(self.tape, '2026-11-25', OPEN)['funds']['SPY'][0], 200)
        initial = prospective.first_editions(self.tape)[0]
        self.assertEqual(initial['first_seen'], self.started.isoformat())
        self.assertNotIn('NOT-ENROLLED', initial['funds'])

    def test_observed_features_do_not_relax_the_historical_route(self):
        bars, publications = [], {}
        for offset in range(21, 0, -1):
            close_time = OPEN-timedelta(days=offset, hours=-7)
            d = close_time.date().isoformat()
            pubs = {'first_seen': close_time.isoformat(), 'funds': {'SPY': [10., .2, 'ok']},
                    'first_values': {'SPY': [8., .1, 'ok']}}
            publications[d] = pubs
            bars.append({'date': d, 'close': 200-offset, 'close_available_at': close_time.isoformat(),
                         'volume': 1000})
        cutoff = OPEN-timedelta(minutes=22)
        self.assertIsNone(session_features('SPY', bars, publications, cutoff, 'publication'))
        self.assertEqual(session_features('SPY', bars, publications, cutoff, 'observed')[1][0], .1)
        publications[bars[-1]['date']]['first_seen'] = OPEN.isoformat()
        self.assertIsNone(session_features('SPY', bars, publications, cutoff, 'observed'))

    def test_case_is_frozen_ahead_of_open_and_outcome_only_filled_once(self):
        stamp = OPEN-timedelta(hours=2)
        self.tape['started_at'] = (stamp-timedelta(days=2)).isoformat()
        older = Opportunity(OPEN-timedelta(days=5), OPEN-timedelta(days=4), stamp-timedelta(days=1),
                            (0.,)*5, (.1,)*5, .012, .005, 'up')
        calendar = [{'date': (OPEN-timedelta(days=i)).date().isoformat(),
                     'open_at': (OPEN-timedelta(days=i)).isoformat()} for i in range(21, -2, -1)]
        market = {'SPY': {'bars': calendar[:21], 'calendar': calendar[21:],
                          'currency': 'JPY', 'entry_cost_bps': 0, 'exit_cost_bps': 0}}
        training = {h: [older]*MIN_TRAIN for h in HORIZONS}
        with (patch('gcfi.prospective.instrument_trials', return_value=training),
              patch('gcfi.prospective.session_features', return_value=((0.,)*5, (.1,)*5, 'up'))):
            prospective.advance(self.tape, market, OPEN-timedelta(minutes=10), ['SPY'])
            self.assertFalse(self.tape['cases'])
            prospective.advance(self.tape, market, stamp, ['SPY'])
            prospective.advance(self.tape, market, stamp+timedelta(minutes=1), ['SPY'])
        self.assertEqual(len(self.tape['cases']), len(HORIZONS))
        day = self.tape['cases'][0]
        self.assertEqual(day['decision_at'], stamp.isoformat())
        self.assertIsNone(day['outcome'])
        arrived = OPEN+timedelta(days=1, minutes=1)
        realized = Opportunity(OPEN, OPEN+timedelta(days=1), arrived,
                               (100.,)*5, (0.,)*5, -.01, -.02, 'down')
        late = {h: [] for h in HORIZONS} | {1: [realized]}
        market['SPY']['bars'] = calendar
        with patch('gcfi.prospective.instrument_trials', return_value=late):
            prospective.advance(self.tape, market, arrived-timedelta(seconds=1), ['SPY'])
            self.assertIsNone(day['outcome'])
            out = prospective.advance(self.tape, market, arrived, ['SPY'])
        self.assertEqual(day['outcome']['long'], -.01)
        self.assertEqual(day['regime'], 'up')
        self.assertEqual(out[0]['status'], 'insufficient')
        self.assertEqual(out[0]['settled'], 1)

    def test_http_protocol_labels_conditional_replay_and_rate_limit(self):
        with tempfile.TemporaryDirectory() as temp:
            meta = Mock()
            meta.headers = {'ETag': '"valid"'}
            meta.read.return_value = b'observation'
            response = Mock()
            response.__enter__ = Mock(return_value=meta)
            response.__exit__ = Mock(return_value=False)
            missing = HTTPError(URL, 304, 'Not Modified', {}, None)
            limited = HTTPError(URL, 429, 'Retry later', {'Retry-After': '3600'}, None)
            with patch('gcfi.data.urlopen', side_effect=[response, missing, limited]) as acquire:
                options = {'cache': Path(temp), 'stale_on_error': 600, 'with_outcome': True}
                fetched = download(URL, **options)
                cached = download(URL, 600, **options)
                checked = download(URL, **options)
                recovered = download(URL, **options)
            self.assertEqual([row[2] for row in [fetched, cached, checked, recovered]],
                             ['fetched', 'cache', 'not_modified', 'stale'])
            self.assertTrue(all(row[:2] == fetched[:2] for row in (cached, checked, recovered)))
            self.assertEqual(acquire.call_args_list[1].args[0].get_header('If-none-match'), '"valid"')
            self.assertEqual(acquire.call_count, 3)

    def test_credit_retains_negative_premium_and_full_month_period(self):
        records = ['date,gz_spread,ebp,est_prob']
        for year in range(2000, 2011):
            records.extend(f'{year}-{month:02}-01,1.2,-0.25,0.9' for month in range(1, 13))
        rows = credit_rows('\n'.join(records).encode(), date(2026, 11, 29), OPEN.isoformat())
        self.assertEqual(rows['ebp'][1]['period_end'], '2000-02-29')
        self.assertEqual(rows['ebp'][1]['value'], -.25)
        self.assertIsNone(rows['ebp'][1]['published_date'])

    def test_monthly_commodity_columns_are_distinct_from_annual_and_missing(self):
        text = '\n'.join([
            'World Bank Commodities Price Data (The Pink Sheet)       November 3, 2026',
            'Annual Averages Quarterly Averages Monthly Averages',
            'Jan-Dec Jul-Sep August September October',
            '2025 2026 2026 2026 2026',
            *(f'{name}   {config[2]}     900   700   1,500  ..  22.4' for name, config in INDICATORS.items()),
        ])
        rows = monthly_rows(text, date(2026, 11, 1), 'https://example.test/report', OPEN.isoformat(),
                            date(2026, 11, 29))
        self.assertEqual(len(rows), 7)
        self.assertEqual([row['price'] for row in rows['gold']], [1500., None, 22.4])
        self.assertEqual(rows['gold'][-1]['published_date'], '2026-11-03')
