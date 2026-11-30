from datetime import date
import unittest
from unittest.mock import patch

from gcfi.long_history import accepted
from gcfi.probe_etf import needs_release
from gcfi.starter import overview, source_publication


class StarterTests(unittest.TestCase):
    def test_comparison_keeps_explicit_missing_and_identifies_saved_data(self):
        newer, older = '2026-11-25', '2026-11-24'
        confirmed = {'AAA':[200,1,'ok'], 'BBB':[100,1,'ok'], 'CCC':[20,.01,'ok']}
        previous = {'AAA':[None,None,'held'], 'CCC':[40,.1,'ok']}
        data = {'state':'partial','source_state':'stale',
                'labels':{ticker:{'ja':'株式ETF','region_ja':'北米'} for ticker in confirmed},
                'sessions':[{'date':older,'funds':previous}, {'date':newer,'funds':confirmed,
                            'retrieved_at':newer+'T22:00:00+00:00','source':'ETFIQ'}]}
        supplement = {'AAA':{'daily':[[older,1]]},'BBB':{'daily':[[older,40]]}}
        result = overview(data,[older,newer],supplement)
        self.assertEqual(result['assets'],{'same_day':2,'previous_only':1,'wide_interval_only':0})
        self.assertEqual(result['comparison'][0]['sample'],2)
        self.assertEqual(result['comparison'][0]['change'],40)
        self.assertFalse(result['latest_available'])
        self.assertIsNone(result['published_at'])

    def test_future_and_unverified_publication_fields_are_not_used(self):
        self.assertIsNone(source_publication({'asOf':'2026-11-25','lastModified':'2026-11-25'},'2026-11-25'))
        self.assertIsNone(source_publication({'publishedAt':'2100-01-01T00:00:00+00:00'},'2026-11-25'))
        self.assertIsNone(source_publication({'publishedAt':'2026-11-24T00:00:00+00:00'},'2026-11-25'))
        self.assertIsNone(source_publication({'publishedAt':'2026-11-25T00:00:00'},'2026-11-25'))

    def test_license_and_observation_cutoff_for_supplements(self):
        row = {'source':'https://etfiq.com/data/flows/funds/qqq.json','retrieved_at':'2026-11-28T22:10:00+00:00',
               'daily':[['2026-11-25',0],['2026-11-26',400]]}
        self.assertEqual(accepted('QQQ',row,'2026-11-25')['daily'],[('2026-11-25',0)])
        self.assertIsNone(accepted('QQQM',row,'2026-11-25'))

    @patch('gcfi.probe_etf.published_editions',return_value=(None,None,{},{}))
    def test_failed_probe_does_not_publish_a_replacement(self,_editions):
        self.assertFalse(needs_release(date(2026,11,29)))


if __name__ == '__main__':
    unittest.main()
