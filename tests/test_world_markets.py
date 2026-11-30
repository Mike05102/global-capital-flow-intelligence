import csv
from datetime import date
from io import StringIO
import json
from unittest import TestCase

from gcfi.world_markets import ecb, frames, wdi, WDI_SERIES
from gcfi.world_site import alternates, home

TODAY=date(2026,11,30)
RETRIEVED='2026-11-30T00:30:00+00:00'


class WorldMarketTests(TestCase):
    def test_ecb_inbound_and_outbound_with_separate_periods(self):
        base={'FREQ':'M','ADJUSTMENT':'N','COUNTERPART_AREA':'W1','REF_SECTOR':'S1','COUNTERPART_SECTOR':'S1',
              'FLOW_STOCK_ENTRY':'T','INT_ACC_ITEM':'FA','FUNCTIONAL_CAT':'P','INSTR_ASSET':'F','REF_AREA':'FR',
              'UNIT_MEASURE':'EUR','UNIT_MULT':'6','CONF_STATUS':'F','TIME_PERIOD':'2026-09','ACCOUNTING_ENTRY':'L',
              'KEY':'BPS.example','OBS_VALUE':'-20.5'}
        stream=StringIO()
        output=csv.DictWriter(stream,fieldnames=base)
        output.writeheader()
        output.writerows([base,{**base,'ACCOUNTING_ENTRY':'A','OBS_VALUE':'3.5'},
                          {**base,'REF_AREA':'DE','CONF_STATUS':'C'},
                          {**base,'TIME_PERIOD':'2026-10','OBS_VALUE':''}])
        inbound,outbound=ecb(stream.getvalue().encode(),RETRIEVED,TODAY)
        self.assertEqual((inbound['market'],inbound['currency'],inbound['direction']),('FR','EUR','inbound'))
        self.assertEqual((outbound['direction'],outbound['points'][0]['value']),('outbound',3_500_000))
        self.assertEqual(inbound['points'][0]['value'],-20_500_000)
        self.assertIsNone(inbound['points'][0]['published_on'])
        self.assertIsNone(inbound['points'][-1]['value'])

    def test_world_bank_excludes_aggregates_without_filling_missing(self):
        def economy(iso3,iso2,region):
            return {'id':iso3,'iso2Code':iso2,'region':{'id':region}}
        def row(iso3,year,value):
            return {'countryiso3code':iso3,'indicator':{'id':WDI_SERIES},'date':year,'value':value}
        countries=[{'pages':1},[economy('DEU','DE','ECS'),economy('WLD','1W','NA')]]
        records=[{'pages':1,'sourceid':'2','lastupdated':'2026-06-01'},
                 [row('DEU',2025,0),row('DEU',2024,None),row('WLD',2025,10)]]
        result=wdi(json.dumps(records),json.dumps(countries),RETRIEVED,TODAY)
        self.assertEqual([(r['market'],r['frequency']) for r in result],[('DE','annual')])
        self.assertEqual([p['value'] for p in result[0]['points']],[None,0])
        self.assertEqual(result[0]['dataset_updated_on'],'2026-06-01')
        self.assertIsNone(result[0]['points'][-1]['published_on'])

    def test_exposure_and_matched_change_do_not_imply_local_investment(self):
        labels={'AAA':{'name':'First ETF','ja':'ファンドA','country_ja':'日本','theme':'semis','segment_ja':'半導体'},
                'BBB':{'name':'Second ETF','ja':'ファンドB','country_ja':'日本','theme':'semis','segment_ja':'半導体'}}
        def value(amount,quality='ok'):
            return [amount,0.1,quality]
        def session(day,funds):
            return {'date':day,'funds':funds,'retrieved_at':RETRIEVED,'source':'https://etfiq.com/'}
        payload={'labels':labels,'sessions':[session('2026-11-26',{'AAA':value(2),'BBB':value(99,'missing')}),
                                          session('2026-11-27',{'AAA':value(8),'BBB':value(-4)})]}
        overview, funds=frames(payload)
        country=overview[-1]['groups']['country'][0]
        self.assertEqual(country,['日本','JP',4,8,-4,6,1])
        self.assertEqual([r[3] for r in funds],[6,None])
        self.assertEqual(overview[-1]['sample'],2)
        self.assertIn('U.S.-listed ETFs',home('en','en/',overview,None,''))
        self.assertIn('hreflang="x-default"',alternates())
