import json
from datetime import date, datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from gcfi import priority_etf as priority


NOW = datetime(2026, 11, 30, 3, tzinfo=timezone.utc)
FIRST_SEEN = '2026-11-29T03:00:00+00:00'
CURRENT_SEEN = '2026-11-30T02:00:00+00:00'
CURRENT = '2026-11-27'
PRIOR = '2026-11-25'


def page(body='−1.2', scale='millions', day='27 Nov 2026'):
    return f'''<body>CC BY 4.0 <a href="/methodology/#licence">License</a>
    <div class="ef-unit ef-unit-usd"><table>
    <caption>Daily net flow by fund, in US$ {scale}</caption>
    <tr><th>Day</th><th><a>IBIT</a></th><th>FBTC</th><th>ARKB</th><th>BITB</th><th>Total</th></tr>
    <tr><td>{day}</td><td>{body}</td><td>0.0</td><td>…</td><td>·</td><td>partial</td></tr>
    <tr><td>25 Nov 2026</td><td>+3</td><td>n/a</td><td>new</td><td>–</td><td>x</td></tr>
    </table></div>
    <div class="ef-unit ef-unit-coin"><table><tr><td>27 Nov 2026</td><td>100</td></tr></table></div>
    </body>'''.encode()


class PriorityETFTests(unittest.TestCase):
    def test_scaled_usd_and_missing_rows(self):
        tickers, days = priority.parse(page(), NOW.date())
        self.assertEqual(tickers, ['IBIT', 'FBTC', 'ARKB', 'BITB'])
        self.assertEqual(days, {CURRENT: {'IBIT': -1_200_000, 'FBTC': 0}, PRIOR: {'IBIT': 3_000_000}})
        _, thousands = priority.parse(page(scale='thousands'), NOW.date())
        self.assertEqual(thousands[CURRENT]['IBIT'], -1_200)

    def test_reject_unlicensed_future_or_malformed_content(self):
        with self.assertRaises(ValueError):
            priority.parse(page().replace(b'CC BY 4.0', b'All rights reserved'), NOW.date())
        with self.assertRaises(ValueError):
            priority.parse(page(day='1 Dec 2026'), NOW.date())
        with self.assertRaises(ValueError):
            priority.parse(page(body='unknown'), NOW.date())

    @patch('gcfi.priority_etf.download')
    def test_revisions_and_recovery(self, download):
        download.return_value = page(), FIRST_SEEN, 'fetched'
        a = priority.fetch_group('bitcoin', NOW.date(), {})
        download.return_value = page(), CURRENT_SEEN, 'not_modified'
        b = priority.fetch_group('bitcoin', NOW.date(), a)
        self.assertFalse(priority.publication_changed({'bitcoin': b}, {'bitcoin': a}))
        download.return_value = page('5'), CURRENT_SEEN, 'fetched'
        c = priority.fetch_group('bitcoin', NOW.date(), b)
        self.assertEqual(c['days'][CURRENT]['IBIT'], {
            'usd': 5_000_000, 'first_seen_at': FIRST_SEEN, 'retrieved_at': CURRENT_SEEN})
        self.assertTrue(priority.publication_changed({'bitcoin': c}, {'bitcoin': a}))
        download.side_effect = TimeoutError('source offline')
        d = priority.fetch_group('bitcoin', NOW.date(), c)
        self.assertEqual(d['status'], 'stale')
        self.assertEqual(d['days'], c['days'])
        self.assertFalse(priority.publication_changed({'bitcoin': d}, {'bitcoin': d}))

    def test_as_of_status_and_comparison(self):
        source = 'https://example.com/2026.json'
        crypto = {'tickers': ['IBIT', 'FBTC', 'ARKB'], 'status': 'fetched',
                  'days': {CURRENT: {'IBIT': {'usd': 300}}, PRIOR: {'IBIT': {'usd': 200}}}}
        etfs = {'sessions': [
            {'date': PRIOR, 'source': source, 'retrieved_at': FIRST_SEEN,
             'funds': {'IBIT': [500, 0, 'ok'], 'SPY': [100, 0, 'ok']}},
            {'date': CURRENT, 'source': source, 'retrieved_at': CURRENT_SEEN,
             'funds': {'IBIT': [900, 0, 'multi'], 'VOO': [0, 0, 'ok']}},
        ]}
        values = priority.summarize({'bitcoin': crypto}, etfs, NOW)
        self.assertEqual(values['latest_session'], CURRENT)
        self.assertEqual(values['counts']['current_estimate'], 1)
        self.assertEqual(values['advanced'], 1)
        rows = {row['ticker']: row for row in values['rows']}
        self.assertEqual(rows['IBIT']['comparison'], {
            'date': PRIOR, 'etfiq_usd': 500, 'reference_usd': 200, 'difference': -300})
        self.assertEqual(rows['SPY']['state'], 'delayed')
        self.assertEqual(rows['ARKB']['state'], 'missing')
        crypto['status'] = 'stale'
        self.assertEqual(priority.summarize({'bitcoin': crypto}, etfs, NOW)['advanced'], 0)

    def test_exchange_units_are_secondary_transactions(self):
        open_source = ['operator', 'title', 'https://data.gov.tw/dataset/11856', 'https://example.com/']
        regional = {'credit': {'institution': open_source}, 'markets': {'tpex': {
            'date': CURRENT, 'rows': {'00679B': {'net': [1, -2, 3, 2]}, '00687B': {'net': None}}}}}
        exchange = priority.exchange(regional)
        self.assertEqual(exchange['date'], CURRENT)
        self.assertEqual(exchange['rows'], [{'ticker': '00679B', 'name': '元大・米国20年超国債ETF', 'units': 2}])
