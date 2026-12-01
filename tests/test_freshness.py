from datetime import date, datetime, timezone
import json
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

from gcfi.etf_source import ARCHIVE, LICENSE, published_editions
from gcfi.fresh_sources import currency_reference, parse_ether, parse_ptax, parse_treasury, parse_treasury_current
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

    def test_elapsed_time_is_from_first_missing_close_and_respects_refresh_target(self):
        checked=datetime.fromisoformat('2026-12-01T21:30:00+00:00')
        stale=expected('nyse',checked,'2026-11-27')
        self.assertEqual(stale['first_missing_session_closed_at'],'2026-11-30T16:00:00-05:00')
        self.assertEqual(stale['first_missing_hours'],24.5)
        self.assertTrue(stale['over_24h'])
        recent=expected('nyse',checked,'2026-11-30')
        self.assertEqual(recent['latest_expected'],'2026-12-01')
        self.assertEqual(recent['first_missing_hours'],0.5)
        self.assertFalse(recent['over_24h'])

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

    def test_treasury_keeps_effective_and_published_timestamps_distinct(self):
        data={'complete':True,'rate_type':'par_yield_curve','effective_date':'2026-12-01',
              'published_at':'2026-12-01T20:46:43Z','current':{'Date':'12/01/2026','10 Yr':'5.06','2 Yr':''}}
        self.assertEqual(parse_treasury_current(json.dumps(data),date(2026,12,1)),
                         ({'2026-12-01':{'10 Yr':5.06}},'2026-12-01T20:46:43+00:00'))
        data['current']['Date']='11/30/2026'
        with self.assertRaises(ValueError):
            parse_treasury_current(json.dumps(data),date(2026,12,1))

    def test_ptax_validates_currency_quotes_and_preserves_quote_time(self):
        document={'@odata.context':'https://www.bcb.gov.br/$metadata#_DollarRatePeriod',
                  'value':[{'dataHoraCotacao':'2026-12-01 13:08:23','cotacaoCompra':5.568,'cotacaoVenda':5.5686}]}
        day='2026-12-01'
        row=parse_ptax(json.dumps(document),date.fromisoformat(day))[day]
        self.assertEqual(row,{'bid':5.568,'ask':5.5686,'quoted_at':'2026-12-01T13:08:23-03:00'})
        document['value'][0]['cotacaoCompra']=5.6
        with self.assertRaises(ValueError):
            parse_ptax(json.dumps(document),date.fromisoformat(day))

    def test_ether_includes_only_completed_utc_candles(self):
        def stamp(day):
            return int(datetime(2026,12,day,tzinfo=timezone.utc).timestamp())
        doc={'interval':'24h','metric':{'id':'eth.PriceUSD','unit':'USD/ETH','method':{
                  'sourceName':'CryptoKeyhole price index','timestampConvention':'utc_period_start_exclusive_end'}},
             'points':[{'t':stamp(1),'v':'1200','finality':'final'},
                       {'t':stamp(2),'v':'1300','finality':'partial'},
                       {'t':stamp(3),'v':'1400','finality':'final'}]}
        self.assertEqual(parse_ether(json.dumps(doc),date(2026,12,3)),{'2026-12-01':{'USD':1200}})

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
        selected,alias,dates,_=published_editions(date(2026,11,30),now=datetime.fromisoformat(now))
        self.assertEqual(selected[0]['date'],newer)
        self.assertEqual(alias[0]['date'],older)
        self.assertEqual(dates[newer],ARCHIVE+newer+'.json')

    @patch('gcfi.etf_source.daily_snapshot')
    @patch('gcfi.etf_source.download')
    def test_direct_dated_edition_outpaces_stale_catalogue_or_remains_missing(self,fetch,parse):
        earlier='2026-11-27'
        later='2026-11-30'
        stamp='2026-11-30T22:00:00+00:00'
        credit={'publisher':'ETFIQ','class':'ETFIQ-computed','license':LICENSE}
        source=[{'asOf':earlier},{'cite':credit,'asOf':earlier,'editions':[{'date':earlier,'json':ARCHIVE+earlier+'.json'}]}]
        ready=[(json.dumps(doc).encode(),stamp,'fetched') for doc in (*source,{'asOf':later})]
        parse.side_effect=lambda doc,*_: ({'date':doc['asOf']},{})
        fetch.side_effect=ready
        selected,_,_,checks=published_editions(date.fromisoformat(later),now=datetime.fromisoformat(stamp))
        self.assertEqual(selected[0]['date'],later)
        self.assertEqual(checks['direct']['status'],'fetched')
        fetch.side_effect=[*ready[:2],HTTPError(ARCHIVE+later+'.json',404,'',{},None),OSError('CSV unavailable')]
        selected,_,_,checks=published_editions(date.fromisoformat(later),now=datetime.fromisoformat(stamp))
        self.assertEqual(selected[0]['date'],earlier)
        self.assertEqual(checks['direct']['status'],'not_published')


if __name__=='__main__':
    unittest.main()
