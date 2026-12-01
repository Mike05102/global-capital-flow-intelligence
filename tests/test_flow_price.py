from unittest import TestCase

from gcfi.flow_price import analogues, observations, session_dates


class FlowPriceTests(TestCase):
    def test_four_quadrants_zero_missing_and_reversal(self):
        days=['d0','d1','d2','d3','d4','d5','d6','d7','d8']
        flows=dict(zip(days,[1,2,-2,7,-3,0,None,4,4]))
        prices=dict(zip(days,[10,11,10,9,10,11,12,None,14]))
        rows=observations(days,flows,prices)
        self.assertEqual([row['quadrant'] for row in rows],[0,1,2,3,4,0,0,0,0])
        self.assertEqual([row['streak'] for row in rows],[1,2,-1,1,-1,0,None,1,2])
        self.assertIsNone(rows[-1]['return'])
        self.assertIsNone(rows[-2]['change'])
        self.assertTrue(rows[4]['reversal'])

    def test_reference_window_excludes_current_flow(self):
        days=list(range(22))
        flows={day:day+1 for day in days}
        flows[20]=210
        rows=observations(days,flows,{day:100+day for day in days})
        self.assertEqual(rows[20]['multiple'],20)
        self.assertGreater(rows[20]['z'],30)
        self.assertIsNone(rows[19]['multiple'])

    def test_windows_use_next_session_and_do_not_bridge_or_overlap(self):
        days=list('abcdefghijk')
        prices={day:100+i for i,day in enumerate(days) if day!='d'}
        records=[{'quadrant':3} for _ in days]
        result=analogues(days,records,prices,{day:110+i for i,day in enumerate(days)})['3']
        one=result[0]
        self.assertEqual([(row['entry'],row['exit']) for row in one['examples']],
                         [('b','c'),('e','f'),('g','h'),('i','j')])
        self.assertEqual(one['n'],4)
        self.assertIsNone(one['up_ci95'])
        self.assertGreater(one['benchmark_excess'],0)
        self.assertEqual(result[-1]['n'],0)

    def test_detects_missing_price_day_and_respects_market_holiday(self):
        benchmark={'2026-11-24':100,'2026-11-27':102}
        self.assertEqual(session_dates(benchmark,'2026-11-27'),['2026-11-24','2026-11-25','2026-11-27'])
