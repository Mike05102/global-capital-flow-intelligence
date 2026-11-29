import unittest
from datetime import date
from unittest.mock import patch
from xml.etree import ElementTree

from gcfi.etf_holdings import filed_net_assets
from gcfi.flow_dashboard import QUARTERLY, aum_range, fed_quarterly, market_edition, parse_quarterly
from gcfi.video_market import SCENES, sections


class DashboardTests(unittest.TestCase):
    def test_rounding_range_and_filed_aum_keep_distinct_evidence(self):
        self.assertEqual(aum_range([60000,.02,'ok']),[300000000,240000000,400000000])
        self.assertIsNone(aum_range([0,0,'ok']))
        self.assertIsNone(aum_range([60000,.01,'ok']))
        self.assertIsNone(aum_range([60000,-.02,'ok']))
        xml=ElementTree.fromstring('<feed><fundInfo><netAssets>300000000</netAssets></fundInfo></feed>')
        self.assertEqual(filed_net_assets(xml),300000000)
        self.assertIsNone(filed_net_assets(ElementTree.fromstring('<feed/>')))

    def test_market_editions_compare_matched_funds_and_keep_missing_funds(self):
        first,last='2026-11-24','2026-11-25'
        data={'labels':{'IHI':{'region_ja':'北米','sector_ja':'医療'},
                        'QQQ':{'region_ja':'北米'},'SOXX':{}},
              'credit':{'page':'https://etfiq.com/flows/'},
              'sessions':[{'date':first,'source':'first','funds':{'IHI':[100,.2,'ok'],'QQQ':[0,0,'ok']}},
                          {'date':last,'source':'last','funds':{'IHI':[-10,-.2,'ok'],'QQQ':[20,.2,'ok'],
                                                               'SOXX':[60,.4,'ok']}}]}
        market=market_edition(data,[first,last])
        self.assertEqual(market['net'],70)
        self.assertEqual(market['change'],-90)
        self.assertEqual(market['change_n'],2)
        self.assertIsNone(market['tape'][0]['funds']['SOXX']['flow'])
        for detailed in (True,False):
            story=sections(market,detailed=detailed)
            self.assertEqual(tuple(c.key for c in story),SCENES)
            self.assertIn('仮想資金プール',story[1].beats[0].caption)
            self.assertTrue(all('NO TRADE' not in b.caption for c in story for b in c.beats))

    def test_quarterly_amounts_keep_date_missingness_and_native_unit(self):
        raw=['observation_date,'+','.join(QUARTERLY)]
        for year in range(2020,2024):
            for month in (1,4,7,10):
                raw.append(f'{year}-{month:02d}-01,'+','.join(['2']*len(QUARTERLY)))
        raw[-1]='2023-10-01,'+','.join(['.']+['3']*(len(QUARTERLY)-1))
        series=list(parse_quarterly(('\n'.join(raw)).encode(),date(2024,1,1)).values())
        self.assertEqual(series[0][-2],['2023-09-30',2000000])
        self.assertEqual(series[0][-1],['2023-12-31',None])
        self.assertEqual(series[-1][-1],['2023-12-31',3000000])

    @patch('gcfi.flow_dashboard.download',side_effect=TimeoutError('offline'))
    def test_quarterly_timeout_keeps_attributed_public_observations(self, _download):
        files = fed_quarterly(date(2026,11,29))
        self.assertEqual({item['id'] for item in files},set(QUARTERLY))
        self.assertTrue(all(item['archived'] and item['retrieved_at'] and item['values'] for item in files))
