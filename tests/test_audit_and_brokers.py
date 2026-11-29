import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError

from gcfi.audit import STATUS, read_table, validate
from gcfi.brokers import MONEX, RAKUTEN, collect_brokers, monex_cash, rakuten_cash


class AuditTest(unittest.TestCase):
    def test_all_fixed_groups_are_traced(self):
        totals = validate(Path.cwd())
        self.assertGreaterEqual(sum(totals.values()), 44)
        self.assertGreater(totals['一部'], 0)

    def test_duplicate_or_missing_status_fields_are_rejected(self):
        row = '| G01-01 | 一部 | path | source | data | check | live | issue | evidence |'
        with self.assertRaises(ValueError):
            read_table(row + '\n' + row, STATUS)
        with self.assertRaises(ValueError):
            read_table('| G01-01 | 一部 |', STATUS)


class BrokerTest(unittest.TestCase):
    def setUp(self):
        rows = ['2026年11月27日'] + [f'X{i},Name,名前,NYSE,ETF' for i in range(30)]
        self.monex = ('\n'.join(rows + ['SPY,Name,名前,NYSE,ETF', 'SOXX,Name,名前,NYSE,Common Stock'])).encode('cp932')
        anchors = ''.join(f'<tr><td><a href="/web/market/search/us_search/quote.html?ric={t}.P">{t}</a></td></tr>'
                          for t in ('SPY', 'QQQ', 'VOO', 'VTI', 'IVV'))
        self.rakuten = ('<table><tr><th>コード</th><th>経費率</th></tr>' + anchors +
                        '</table><a href="/web/market/search/us_search/quote.html?ric=SOXX.P">SOXX</a>').encode()

    def test_distinguishes_exact_cash_tickers_and_excludes_outside_table(self):
        listed, stamp = monex_cash(self.monex)
        self.assertEqual(stamp, '2026-11-27')
        self.assertIn('SPY', listed)
        self.assertNotIn('SOXX', listed)
        listed, stamp = rakuten_cash(self.rakuten)
        self.assertIsNone(stamp)
        self.assertEqual(listed, {'SPY', 'QQQ', 'VOO', 'VTI', 'IVV'})

    def test_preserves_previous_retrieval_when_broker_is_unavailable(self):
        retrieved = '2026-11-28T08:00:00+00:00'
        old = {'rakuten': {'available': ['QQQ'], 'retrieved_at': retrieved}}

        def acquire(url, _ttl):
            if url == MONEX:
                return self.monex, retrieved
            raise HTTPError(RAKUTEN, 503, 'unavailable', None, None)

        with patch('gcfi.brokers.download', side_effect=acquire):
            result = collect_brokers({'QQQ', 'SPY'}, old, date(2026, 11, 28))
        self.assertEqual(result['monex']['available'], ['SPY'])
        self.assertEqual(result['rakuten']['status'], 'unavailable')
        self.assertEqual(result['rakuten']['retrieved_at'], retrieved)
        self.assertEqual(result['rakuten']['available'], ['QQQ'])

    def test_monex_403_uses_only_recent_dated_evidence(self):
        import json
        from datetime import datetime, timedelta

        with Path('data/monex-cash-evidence.json').open() as source:
            saved = json.load(source)
        day = datetime.fromisoformat(saved['retrieved_at']).date()
        unavailable = HTTPError(MONEX, 403, 'forbidden', None, None)
        with patch('gcfi.brokers.download', side_effect=unavailable):
            current = collect_brokers({'QQQ', 'SOXX'}, {}, day)
            expired = collect_brokers({'QQQ', 'SOXX'}, {}, day + timedelta(days=31))
        self.assertEqual(current['monex']['status'], 'unavailable')
        self.assertEqual(current['monex']['available'], ['QQQ'])
        self.assertEqual(current['monex']['as_of'], saved['as_of'])
        self.assertEqual(expired['monex']['available'], [])
