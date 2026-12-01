from datetime import date
from unittest import TestCase

from gcfi.rotation import classification, etf_period, parse_japan, route_frame, taiwan_etf


class RotationTests(TestCase):
    def test_stock_gold_and_bond_categories_do_not_double_count(self):
        self.assertEqual(classification({'asset':'equity','theme':'semis'}),'equity')
        self.assertEqual(classification({'asset':'equity','sector':'不動産'}),'reit')
        self.assertEqual(classification({'asset':'commodities','theme':'gold'}),'gold')
        self.assertEqual(classification({'asset':'bonds','segment':'government-long'}),'government')
        self.assertEqual(classification({'asset':'bonds','segment':'corporate'}),'corporate')
        self.assertIsNone(classification({'asset':'unknown'}))

    def test_signed_reported_pair_is_reversed_only_for_net_sale(self):
        common={'market':'JP','counterparty':'US','direction':'outbound','source_url':'https://example.org/'}
        data=[{**common,'value':3,'observed_on':'2026-08-31'}, {**common,'value':-7,'observed_on':'2026-09-30'}]
        frame=route_frame(data,'jp','monthly','JPY','MOF','https://example.org/','https://example.org/','country')
        route=frame['rows'][0]
        self.assertEqual((route['source_from'],route['source_to']),('JP','US'))
        self.assertEqual((route['from'],route['to'],route['value'],route['previous']),('US','JP',-7,3))
        self.assertEqual([r['day'] for r in frame['history']],['2026-08-31'])
        valuation=route_frame(data,'jp','monthly','JPY','MOF','https://example.org/','https://example.org/','country',view='valuation')
        self.assertEqual((valuation['rows'][0]['from'],valuation['rows'][0]['to']),('JP','US'))

    def test_windows_require_each_nyse_session_and_compare_matched_funds(self):
        dates=['2026-11-20','2026-11-23','2026-11-24','2026-11-25','2026-11-27']
        labels={'a':{'asset':'equity'},'b':{'asset':'bonds','segment':'government'}}
        sessions=[{'date':day,'funds':{'a':[1,0,'ok'],'b':[None,0,'missing']}} for day in dates]
        data={'labels':labels,'sessions':sessions}
        self.assertEqual(etf_period(data,5)['rows'][0]['value'],5)
        self.assertIsNone(etf_period(data,5)['rows'][0]['change'])
        self.assertIsNone(etf_period({**data,'sessions':sessions[1:]},5))
        self.assertEqual([r['key'] for r in etf_period(data,1)['rows']],['equity'])

    def test_rejects_a_mislabeled_publication_date(self):
        with self.assertRaisesRegex(ValueError,'date disagrees'):
            parse_japan('August 2026',date(2026,9,30).isoformat(),'2026-12-01','https://example.org/')

    def test_taiwan_keeps_verified_previous_estimate_and_current_market_date_separate(self):
        old={'market':'TW','kind':'etf_subscriptions','instrument':'00877','source':'TPEx / SITCA',
             'terms':'https://example.org/','points':[{'observed_on':'2026-11-30','value':-40,'source_url':'https://example.org/'}]}
        current={'market':'TW','kind':'institutional_trades','instrument':'00679B',
                 'points':[{'observed_on':'2026-12-01','value':100}]}
        frame=taiwan_etf({'series':[old,current]})
        self.assertEqual((frame['day'],frame['market_day'],frame['type']),('2026-11-30','2026-12-01','estimated'))
        self.assertEqual((frame['rows'][0]['key'],frame['rows'][0]['value']),('equity',-40))
