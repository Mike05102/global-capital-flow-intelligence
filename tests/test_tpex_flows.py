import unittest

from gcfi import tpex_flows as tpex


class TPExFlowTests(unittest.TestCase):
    def test_exact_archive_date_and_units(self):
        body = {'date': '20261126', 'stat': 'ok', 'tables': [{
            'title': '上櫃股票行情', 'date': '115/11/26',
            'fields': ['代號', '發行股數', '收盤', '次日 參考價'],
            'data': [['00888', '10,000', '25.2', '25.2']],
        }]}
        self.assertEqual(tpex.past_units(body, '2026-11-26'), {'00888': [10000, 25.2, 25.2]})
        with self.assertRaises(ValueError):
            tpex.past_units(body, '2026-11-25')
        self.assertEqual(tpex.earlier_weekday('2026-11-30'), '2026-11-27')

    def test_uses_unit_change_and_same_day_nav(self):
        current = {'00888': {'close': 26, 'nav': ['2026-11-27', 26.3], 'units_observed': 11000},
                   '00877': {'close': 24, 'nav': ['2026-11-27', 24.4], 'units_observed': 10000},
                   '00887': {'close': 27, 'nav': ['2026-11-26', 26], 'units_observed': 11000}}
        previous = {'00888': [10000, 25, 25], '00877': [10000, 23, 23], '00887': [10000, 25, 25]}
        amounts = {row['ticker']: row['twd'] for row in tpex.calculate('2026-11-27', current, previous)}
        self.assertEqual(amounts, {'00877': 0, '00888': 26300})

    def test_skips_unresolved_capital_events(self):
        current = {'00888': {'close': 26, 'nav': ['2026-11-27', 27], 'units_observed': 20000}}
        for old in ([10000, 24, 24], [19000, 27, 26], [19000, 52, 52]):
            with self.subTest(old=old):
                self.assertEqual(tpex.calculate('2026-11-27', current, {'00888': old}), [])

    def test_delayed_nav_backfill_uses_exact_historical_date_for_other_listed_etfs(self):
        day='2026-11-30'
        snapshot={'00682U':[9000,11,11], '00940':[20000,20,20], '00608':[8000,8,8]}
        traded={'00682U':{'name':'ETF A'}, '00940':{'name':'ETF B'}, '00608':{'name':'ETF C'}}
        nav={'00682U':[day,10.5], '00940':['2026-12-01',20], '00608':[day,8.1]}
        quotes=tpex.archived_quotes(day,snapshot,traded,nav)
        self.assertEqual(set(quotes),{'00682U','00608'})
        prior={'00682U':[10000,11,11], '00608':[8000,8,8]}
        rows=tpex.calculate(day,quotes,prior)
        self.assertEqual({row['ticker']:row['twd'] for row in rows},{'00608':0.0,'00682U':-10500.0})
