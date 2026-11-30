from datetime import date, datetime
import json
import unittest
from unittest.mock import patch

from gcfi.etf_source import ARCHIVE, LICENSE, published_editions
from gcfi.fresh_sources import currency_reference, parse_treasury
from gcfi.market_calendar import closed_at, expected
from gcfi.release_windows import official_change


class FreshnessTests(unittest.TestCase):
    def test_nyse_thanksgiving_and_early_close_are_distinct(self):
        self.assertIsNone(closed_at(date(2026,11,26),'nyse'))
        self.assertEqual(closed_at(date(2026,11,27),'nyse').hour,13)
        status=expected('nyse',datetime.fromisoformat('2026-11-30T01:00:00+00:00'),'2026-11-25')
        self.assertEqual(status['latest_expected'],'2026-11-27')
        self.assertEqual(status['session_lag'],1)
        self.assertTrue(status['closed_today'])

    def test_currency_reference_rejects_future_data_and_prefers_fresher_close(self):
        fed={'2026-11-20':150.,'2026-11-30':163.}
        rates={'2026-11-27':{'JPY':160.,'USD':1.0}}
        self.assertEqual(currency_reference('2026-11-27',rates,fed),{'date':'2026-11-27','rate':160.,'kind':'ecb'})
        self.assertEqual(currency_reference('2026-11-26',rates,fed)['kind'],'fred')
        self.assertIsNone(currency_reference('2026-11-27',{}, {'2026-11-16':150.}))

    def test_treasury_missing_is_not_zero_and_future_period_rejected(self):
        data=b'Date,3 Mo,2 Yr,5 Yr,10 Yr,30 Yr\n11/27/2026,4.3,,4.7,4.9,5.3\n'
        self.assertNotIn('2 Yr',parse_treasury(data,date(2026,11,30))['2026-11-27'])
        with self.assertRaises(ValueError):
            parse_treasury(data,date(2026,11,26))

    @patch('gcfi.release_windows.download',return_value=(b'[{"latest":"2026-11-17T00:00:00"}]',''))
    def test_weekly_release_probe_compares_observation_not_check_time(self,_fetch):
        prior={'series':[{'key':'position','date':'2026-11-17'}]}
        self.assertFalse(official_change('cftc',prior,date(2026,11,30)))
        prior['series'][0]['date']='2026-11-10'
        self.assertTrue(official_change('cftc',prior,date(2026,11,30)))

    @patch('gcfi.etf_source.daily_snapshot')
    @patch('gcfi.etf_source.download')
    def test_dated_publication_precedes_stale_alias(self, fetch, parse):
        newer='2026-11-27'
        older='2026-11-25'
        credit={'publisher':'ETFIQ','class':'ETFIQ-computed','license':LICENSE}
        archive={'cite':credit,'asOf':newer,'editions':[{'date':newer,'json':ARCHIVE+newer+'.json'}]}
        now='2026-11-30T01:00:00+00:00'
        fetch.side_effect=[(json.dumps(doc).encode(),now,'fetched') for doc in ({'asOf':older},archive,{'asOf':newer})]
        parse.side_effect=[({'date':day},{}) for day in (older,newer)]
        selected,alias,dates,_=published_editions(date(2026,11,30))
        self.assertEqual(selected[0]['date'],newer)
        self.assertEqual(alias[0]['date'],older)
        self.assertEqual(dates[newer],ARCHIVE+newer+'.json')


if __name__=='__main__':
    unittest.main()
