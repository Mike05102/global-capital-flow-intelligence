from datetime import date
from fractions import Fraction
from unittest import TestCase

from gcfi import unit_flows, world_markets


class UnitFlowTests(TestCase):
    def setUp(self):
        self.prev=date(2026,11,27)
        self.day=date(2026,11,30)
        self.prior=unit_flows.Units('US:ETF:TEST',self.prev,'USD',200)
        self.current=unit_flows.Units('US:ETF:TEST',self.day,'USD',420)

    def test_verified_split_adjusts_units_without_changing_nav(self):
        event=unit_flows.Split(self.current.instrument,self.day,Fraction(2,1))
        self.assertEqual(unit_flows.estimate(self.prior,self.current,self.prev,'24.11',self.day,'USD',split=event),
                         {'prior_units_adjusted':400,'net_units':20,'amount':482.20})

    def test_different_sessions_currencies_and_unsettled_events_are_missing(self):
        args=(self.prior,self.current,self.prev,'24.11')
        self.assertIsNone(unit_flows.estimate(*args,self.day,'JPY'))
        self.assertIsNone(unit_flows.estimate(*args,self.prev,'USD'))
        self.assertIsNone(unit_flows.estimate(*args,self.day,'USD',event_unresolved=True))
        wrong=unit_flows.Split('US:ETF:OTHER',self.day,Fraction(2,1))
        self.assertIsNone(unit_flows.estimate(*args,self.day,'USD',split=wrong))
        unverified_cash=unit_flows.Split(self.current.instrument,self.day,Fraction(1,7))
        self.assertIsNone(unit_flows.estimate(*args,self.day,'USD',split=unverified_cash))
        self.assertIsNone(unit_flows.estimate(self.prior,self.current,date(2026,11,26),'24.11',self.day,'USD'))

    def test_reference_errors_match_share_class_day_and_currency(self):
        key=('US:ETF:TEST','2026-11-30','USD')
        own={key:100,('TPEX:ETF:TEST',key[1],'USD'):12,(key[0],key[1],'TWD'):12,(key[0],'2026-11-27','USD'):11}
        external={key:80}
        self.assertEqual(unit_flows.matched_errors(own,external),
                         {'pairs':1,'by_currency':{'USD':{'pairs':1,'mean_error':20,
                                                        'mean_absolute_error':20,'same_direction':1}}})
        self.assertEqual(unit_flows.matched_errors(own,{}),{'pairs':0,'by_currency':{}})

    def test_unchanged_and_stale_records_do_not_replace_first_seen_revision(self):
        def item(value,stamp,state='fetched'):
            p={'observed_on':'2026-11-30','value':value,'inputs':{'units':value},'retrieved_at':stamp,
               'source_state':state}
            return {'kind':'etf_subscriptions','market':'TW','instrument':'TEST','points':[p]}
        day='2026-12-01'
        first=item(1,day+'T08:00:00+00:00')
        revised=item(2,day+'T09:00:00+00:00')
        archived=item(3,day+'T11:00:00+00:00','stale')
        history=world_markets.merge_exchange_history([first],[])
        history=world_markets.merge_exchange_history([revised],history)
        history=world_markets.merge_exchange_history([archived],history)
        history=world_markets.merge_exchange_history([item(2,day+'T13:00:00+00:00')],history)
        point=history[0]['points'][0]
        self.assertEqual(point['value'],2)
        self.assertEqual(point['first_seen_at'],day+'T08:00:00+00:00')
        self.assertEqual(point['retrieved_at'],day+'T09:00:00+00:00')
        self.assertEqual([rev['value'] for rev in point['revisions']],[1])
