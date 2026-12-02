import csv
from datetime import date
from io import StringIO
import json
from unittest import TestCase

from gcfi.world_markets import (GDP_SERIES, WDI_SERIES, brazil, cbc_quarters, ecb, ecb_funds, ecb_partners,
                                frames, hong_kong, japan_portfolio, tpex_investor_transactions, wdi, with_gdp)
from gcfi.world_site import alternates, home

TODAY=date(2026,11,30)
RETRIEVED='2026-11-30T00:30:00+00:00'


class WorldMarketTests(TestCase):
    def test_tpex_investor_turnover_is_a_separate_monetary_series(self):
        raw=[{'Investor':group,'Date':'1151130','PurchaseAmount':'100','SaleAmount':'110','Net':'-10'}
             for group in ('外資及陸資合計','投信','自營商合計','　外資自營商')]
        rows=tpex_investor_transactions(json.dumps(raw).encode(),RETRIEVED,TODAY)
        self.assertEqual([row['instrument'] for row in rows],['foreign','funds','dealers'])
        self.assertTrue(all((r['kind'],r['currency'],r['frequency'])==('investor_turnover','TWD','daily') for r in rows))
        record,=rows[0]['points']
        self.assertEqual((record['observed_on'],record['buy'],record['sell'],record['value']),('2026-11-30',100,110,-10))
        raw[0]['Net']='10'
        with self.assertRaisesRegex(ValueError,'Inconsistent'):
            tpex_investor_transactions(json.dumps(raw).encode(),RETRIEVED,TODAY)

    def test_cbc_portfolio_directions_check_sums_and_provisional_flags(self):
        report='''PAYMENTS (By Quarter)
        Millions of U.S. dollars
        2025     2026
        r r r p
        Q4 Q1 Q2 Q3
        8 9 3 7 Portfolio investment：assets........
        6 8 2 5 Equity and investment fund shares........
        2 1 1 2 Debt securities........
        25 -6 10 -2 Portfolio investment liabilities........
        24 -4 10 1 Equity and investment fund shares........
        1 -2 0 -3 Debt securities........
        '''
        rows=cbc_quarters(report,RETRIEVED,TODAY)
        self.assertEqual(len(rows),6)
        inbound=next(row for row in rows if row['direction']=='inbound' and row['kind']=='portfolio')
        self.assertEqual([p['observed_on'] for p in inbound['points']],['2025-12-31','2026-03-31','2026-06-30','2026-09-30'])
        self.assertEqual(inbound['points'][-1]['value'],-2_000_000)
        self.assertTrue(inbound['points'][-1]['provisional'])
        self.assertFalse(inbound['points'][0]['provisional'])
        with self.assertRaisesRegex(ValueError,'does not reconcile'):
            cbc_quarters(report.replace('1 -2 0 -3','1 -2 0 -300'),RETRIEVED,TODAY)

    def test_ecb_bilateral_transactions_and_holdings_are_separate(self):
        base={'FREQ':'Q','ADJUSTMENT':'N','REF_AREA':'I10','COUNTERPART_AREA':'JP','REF_SECTOR':'S1',
              'COUNTERPART_SECTOR':'S1','FLOW_STOCK_ENTRY':'T','ACCOUNTING_ENTRY':'L','INT_ACC_ITEM':'FA',
              'FUNCTIONAL_CAT':'P','INSTR_ASSET':'F5','UNIT_MEASURE':'EUR','UNIT_MULT':'6','CONF_STATUS':'F',
              'VALUATION':'M','TIME_PERIOD':'2026-Q2','OBS_VALUE':'-4'}
        stream=StringIO()
        writer=csv.DictWriter(stream,fieldnames=base)
        writer.writeheader()
        writer.writerows([base,{**base,'FLOW_STOCK_ENTRY':'LE','OBS_VALUE':'120'},
                          {**base,'REF_AREA':'U2','OBS_VALUE':'456'},{**base,'TIME_PERIOD':'2026-Q4','OBS_VALUE':'789'}])
        result,=ecb_partners(stream.getvalue().encode(),RETRIEVED,TODAY)
        point,=result['points']
        self.assertEqual((result['market'],result['counterparty'],result['direction']),('U2','JP','inbound'))
        self.assertEqual((point['observed_on'],point['value'],point['holding_value']),('2026-06-30',-4_000_000,120_000_000))
        self.assertTrue(result['aggregate'])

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
                          {**base,'TIME_PERIOD':'2026-10','OBS_VALUE':''},
                          {**base,'FREQ':'Q','TIME_PERIOD':'2026-Q2','INSTR_ASSET':'F3','OBS_VALUE':'12'}])
        inbound,outbound,debt=ecb(stream.getvalue().encode(),RETRIEVED,TODAY)
        self.assertEqual((inbound['market'],inbound['currency'],inbound['direction']),('FR','EUR','inbound'))
        self.assertEqual((outbound['direction'],outbound['points'][0]['value']),('outbound',3_500_000))
        self.assertEqual(inbound['points'][0]['value'],-20_500_000)
        self.assertIsNone(inbound['points'][0]['published_on'])
        self.assertIsNone(inbound['points'][-1]['value'])
        self.assertEqual((debt['kind'],debt['frequency'],debt['points'][0]['observed_on'],debt['points'][0]['value']),
                         ('portfolio_debt','quarterly','2026-06-30',12_000_000))

    def test_hong_kong_uses_independent_frequency_direction_and_instrument(self):
        base={'BOP_COMPONENT':'PIL','freq':'Q','period':'202606','sv':'BOP','svDesc':'HK$ million','figure':154368.635,'sd_value':'@'}
        observations=[base,{**base,'BOP_COMPONENT':'PIAE','figure':-2},
                      {**base,'freq':'Y','period':'2025','figure':0},
                      {**base,'period':'202612','figure':100},{**base,'svDesc':'Percent','figure':100}]
        body=json.dumps({'header':{'status':{'code':0},'title':'BoP: financial account'},'dataSet':observations})
        q,e,y=hong_kong(body,RETRIEVED,TODAY)
        self.assertEqual((q['market'],q['currency'],q['direction']),('HK','HKD','inbound'))
        self.assertEqual([(p['observed_on'],p['value'],p['provisional']) for p in q['points']],
                         [('2026-06-30',154_368_635_000,True)])
        self.assertEqual((e['kind'],e['direction'],e['points'][0]['value']),('portfolio_equity','outbound',-2_000_000))
        self.assertEqual((y['frequency'],y['points'][0]['value']),('annual',0))

    def test_japan_quarter_requires_three_reported_months(self):
        table=StringIO()
        writer=csv.writer(table)
        writer.writerows([['6pi-1  Summary'], ['(100 million Yen)']])
        columns=(6,9,12,13,21,24,27,28)
        header=['']*29
        for i in columns:
            header[i]='Net'
        writer.writerow(header)
        for year,month,outbound,inbound in [('2025C.Y.','',10,10),('2026','1月',4,1),('', '2月',-3,''),('', '3月(P)',3,8)]:
            row=['']*29
            row[1:3]=[month,year]
            for i in columns:
                row[i]='1'
            row[13],row[28]=outbound,inbound
            writer.writerow(row)
        result=japan_portfolio(table.getvalue().encode(),RETRIEVED,TODAY)
        totals={r['direction']:r for r in result if r['frequency']=='quarterly' and r['kind']=='portfolio'}
        self.assertEqual(totals['outbound']['points'][0]['value'],400_000_000)
        self.assertEqual(totals['outbound']['method'],'three_official_months')
        self.assertTrue(totals['outbound']['points'][0]['provisional'])
        self.assertIsNone(totals['inbound']['points'][0]['value'])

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
        gdp=[{'pages':1,'sourceid':'2'},[{'country':{'id':'DE'},'date':'2025','indicator':{'id':GDP_SERIES},'value':50}]]
        paired=with_gdp(result,json.dumps(gdp),RETRIEVED)[0]
        self.assertEqual(paired['points'][-1]['gdp_ratio'],0)
        self.assertNotIn('gdp_ratio',paired['points'][0])

    def test_european_fund_domicile_and_issuance_are_separate_measures(self):
        base={'ADJUSTMENT':'N','IVF_ITEM':'L30','MATURITY_ORIG':'A','DATA_TYPE':'0','COUNT_AREA':'Z5',
              'BS_COUNT_SECTOR':'0000','CURRENCY_TRANS':'Z01','UNIT':'EUR','UNIT_MULT':'6','OBS_CONF':'F',
              'REF_AREA':'IE','FREQ':'Q','IVF_REP_SECTOR':'TE','TIME_PERIOD':'2026-Q2','OBS_VALUE':'23',
              'KEY':'IVF.example'}
        stream=StringIO()
        writer=csv.DictWriter(stream,fieldnames=base)
        writer.writeheader()
        writer.writerows([base,{**base,'IVF_REP_SECTOR':'T0'},{**base,'DATA_TYPE':'1'}])
        etf, funds=ecb_funds(stream.getvalue().encode(),RETRIEVED,TODAY)
        self.assertEqual((etf['kind'],funds['kind']),('etf_issuance','fund_issuance'))
        self.assertEqual((etf['market'],etf['population'],etf['frequency']),('IE','domicile','quarterly'))
        self.assertEqual((etf['points'][0]['observed_on'],etf['points'][0]['value']),('2026-06-30',23_000_000))

    def test_brazil_monthly_preserves_published_sign(self):
        rows=brazil(b'[{"data":"01/10/2026","valor":"-21.9"}]',RETRIEVED,TODAY,22906)
        self.assertEqual((rows[0]['market'],rows[0]['direction'],rows[0]['currency']),('BR','outbound','USD'))
        self.assertEqual((rows[0]['points'][0]['observed_on'],rows[0]['points'][0]['value']),('2026-10-31',-21_900_000))

    def test_exposure_and_matched_change_do_not_imply_local_investment(self):
        labels={'AAA':{'name':'First ETF','ja':'ファンドA','country_ja':'日本','theme':'semis','segment_ja':'半導体','region_ja':'アジア太平洋'},
                'BBB':{'name':'Second ETF','ja':'ファンドB','country_ja':'日本','theme':'semis','segment_ja':'半導体','region_ja':'アジア太平洋'}}
        def value(amount,quality='ok'):
            return [amount,0.1,quality]
        def session(day,funds):
            return {'date':day,'funds':funds,'retrieved_at':RETRIEVED,'source':'https://etfiq.com/'}
        payload={'labels':labels,'sessions':[session('2026-11-26',{'AAA':value(2),'BBB':value(99,'missing')}),
                                          session('2026-11-27',{'AAA':value(8),'BBB':value(-4)})]}
        overview, funds=frames(payload)
        country=overview[-1]['groups']['country'][0]
        self.assertEqual(country,['日本','JP',4,8,-4,6,1])
        self.assertEqual(overview[-1]['groups']['region'][0],['アジア太平洋','Asia Pacific',4,8,-4,6,1])
        self.assertEqual([r[3] for r in funds],[6,None])
        self.assertEqual(overview[-1]['sample'],2)
        prices={'dates':['2026-11-26','2026-11-27'],'rows':{'US:ETF:AAA':{'values':[0,[100,102]]}}}
        markup=home('en','en/',overview,None,'',prices=prices)
        self.assertIn('U.S.-listed ETFs',markup)
        self.assertIn('U.S. ETFs by exposure',markup)
        self.assertIn('+2.00%',markup)
        self.assertIn('Total return index, up to five sessions',markup)
        self.assertIn('class="neutral">—</strong>',markup)
        self.assertIn('hreflang="x-default"',alternates())
