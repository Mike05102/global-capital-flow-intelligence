"""Public portfolio transactions and ETF measurements with separate scopes."""
import calendar
import csv
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
from io import BytesIO, StringIO, TextIOWrapper
import json
from math import fsum
from statistics import median
import re
from subprocess import SubprocessError, run
from tempfile import NamedTemporaryFile
import xml.etree.ElementTree as xml
from zipfile import BadZipFile, ZipFile

from gcfi.data import MOF_LICENSE, MOF_RELEASE, TIC_RELEASE, TIC_TERMS, download, number, utc_now
from gcfi.flow_dashboard import valid_flow
from gcfi.market_calendar import closed_at
from gcfi.mmf import STATS as MMF_REPORT
from gcfi.names import THEMES
from gcfi.taiwan import local_date
from gcfi.tpex_flows import ASSETS as TPEX_ASSETS

FILE = 'world-markets.json'
PRIMARY = 'https://global-capital-flow-intelligence.pages.dev/'
ECB_AREAS = 'U2 DE FR IT ES NL BE AT PT FI GR IE LU SK SI HR LT LV EE CY MT BG'.split()
ECB_KEY = 'M+Q.N.' + '+'.join(ECB_AREAS) + '.W1.S1.S1.T.L+A.FA.P.F+F5._Z.EUR._T.M.N.ALL'
ECB_DATA = 'https://data-api.ecb.europa.eu/service/data/BPS/' + ECB_KEY + '?format=csvdata&startPeriod=2020-01'
ECB_DEBT_DATA = 'https://data-api.ecb.europa.eu/service/data/BPS/M+Q.N.' + '+'.join(ECB_AREAS) + '.W1.S1.S1.T.L+A.FA.P.F3.T.EUR._T.M.N.ALL?format=csvdata&startPeriod=2020-01'
ECB_PAGE = 'https://data.ecb.europa.eu/data/datasets/BPS'
ECB_TERMS = 'https://www.ecb.europa.eu/services/using-our-site/disclaimer/html/index.en.html'
ECB_PARTNERS = 'US JP GB CN CA AU CH HK BR KR IN SA MX NO SE DK TR ID ZA'.split()
ECB_PARTNER_DATA = ('https://data-api.ecb.europa.eu/service/data/BPS/Q.N.I10.' + '+'.join(ECB_PARTNERS)
                    + '.S1.S1.T+LE.A+L.FA.P.F5._Z.EUR._T.M.N.ALL?format=csvdata&startPeriod=2022-Q1')
OECD_DATA = ('https://sdmx.oecd.org/public/rest/v1/data/OECD.SDD.TPS,DSD_BOP@DF_BOP,1.0/'
             '.WXD.FA_P_F.A+L.T.M+Q.USD_EXC.N?startPeriod=2020-01&format=csvfile')
OECD_PAGE = 'https://data-explorer.oecd.org/vis?df%5Bag%5D=OECD.SDD.TPS&df%5Bid%5D=DSD_BOP%40DF_BOP&df%5Bvs%5D=1.0'
OECD_TERMS = 'https://www.oecd.org/en/about/terms-conditions.html'
OECD_MARKETS = dict(zip('ARG AUS AUT BEL BRA CAN CHE CHL CHN COL CRI CZE DEU DNK ESP EST FIN FRA GBR GRC HUN IDN IND IRL ISL ISR ITA JPN KOR LTU LUX LVA MEX NLD NOR NZL POL PRT RUS SAU SVK SVN SWE TUR USA ZAF'.split(),
                        'AR AU AT BE BR CA CH CL CN CO CR CZ DE DK ES EE FI FR GB GR HU ID IN IE IS IL IT JP KR LT LU LV MX NL NO NZ PL PT RU SA SK SI SE TR US ZA'.split()))
IVF_AREAS = 'U2 DE FR IE LU NL AT ES IT FI BE'.split()
IVF_PAGE = 'https://data.ecb.europa.eu/data/datasets/IVF'
IVF_ETF_DATA = ('https://data-api.ecb.europa.eu/service/data/IVF/M+Q.'
                'U2+DE+FR+IE+LU+NL+AT+ES+IT+FI+BE+PT.N.TE.L30.A.1+2+3+4.Z5.0000.Z01.E'
                '?format=csvdata&startPeriod=2020-01')
IVF_ETF_TYPES = {
    '1': ('etf_outstanding', 'balance', 'ETF受益証券の残高', 'ETF shares outstanding value'),
    '2': ('etf_gross_issues', 'net', 'ETFの総発行', 'ETF gross issuance'),
    '3': ('etf_redemptions', 'net', 'ETFの解約', 'ETF redemptions'),
    '4': ('etf_transactions', 'net', 'ETFの金融取引', 'ETF financial transactions'),
}
FED_ETF_PAGE = 'https://fred.stlouisfed.org/series/BOGZ1FU564090005Q'
FED_ETF_TERMS = 'https://www.federalreserve.gov/disclaimer.htm'
FED_ETF_ID = 'BOGZ1FU564090005Q'
FED_ETF_DATA = ('https://fred.stlouisfed.org/graph/fredgraph.csv?id=' + FED_ETF_ID + '&cosd=2016-01-01')
TPEX_INVESTORS_DATA = 'https://www.tpex.org.tw/openapi/v1/tpex_3insti_summary'
TPEX_INVESTORS_TERMS = 'https://data.gov.tw/dataset/11743'
IVF_DATA = ('https://data-api.ecb.europa.eu/service/data/IVF/M+Q.' + '+'.join(IVF_AREAS)
            + '.N.T0+TE+10+20+50.L30.A.0.Z5.0000.Z01.E?format=csvdata&lastNObservations=20')
IVF_NAMES = {'T0':('投資ファンド全体','All investment funds'), 'TE':('ETF','Exchange-traded funds'),
             '10':('株式ファンド','Equity funds'), '20':('債券ファンド','Bond funds'), '50':('ヘッジファンド','Hedge funds')}
CA_DATA = 'https://www150.statcan.gc.ca/n1/tbl/csv/36100028-eng.zip'
CA_PAGE = 'https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3610002801'
CA_TERMS = 'https://www.statcan.gc.ca/en/terms-conditions/open-licence'
CA_QUARTER = 'https://www150.statcan.gc.ca/n1/tbl/csv/36100472-eng.zip'
CA_QUARTER_PAGE = 'https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3610047201'
CA_PORTFOLIO = {'Canadian portfolio investment':('outbound','portfolio'),
                'Canadian portfolio investment, foreign debt securities':('outbound','portfolio_debt'),
                'Canadian portfolio investment, foreign equity and investment fund shares':('outbound','portfolio_equity'),
                'Foreign portfolio investment':('inbound','portfolio'),
                'Foreign portfolio investment, Canadian debt securities':('inbound','portfolio_debt'),
                'Foreign portfolio investment, Canadian equity and investment fund shares':('inbound','portfolio_equity')}
CA_PARTNERS = {'United States':'US','United Kingdom':'GB','Japan':'JP'}
BR_API = 'https://api.bcb.gov.br/dados/serie/bcdata.sgs.{}/dados?formato=json&dataInicial=01%2F01%2F{}'
BR_TERMS = 'https://opendatacommons.org/licenses/odbl/1-0/'
BR_SERIES = {22924:('inbound','https://opendata.bcb.gov.br/dataset/22924-portfolio-investment---net-incurrence-of-liabilities---monthly---net'),
             22906:('outbound','https://opendata.bcb.gov.br/dataset/22906-portfolio-investment---net-acquisition-of-financial-assets---monthly---net')}
ABS_ORIGIN = 'https://www.abs.gov.au'
ABS_TOPIC = '/statistics/economy/international-trade/balance-payments-and-international-investment-position-australia/'
ABS_DATA = ABS_ORIGIN + ABS_TOPIC + 'latest-release'
ABS_TERMS = ABS_ORIGIN + '/about/copyright-and-intellectual-property'
ONS_ORIGIN = 'https://www.ons.gov.uk'
ONS_TOPIC = '/economy/nationalaccounts/balanceofpayments/datasets/balanceofpaymentsstatisticalbulletintables'
ONS_TERMS = 'https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/'
JP_BOP = 'https://www.mof.go.jp/policy/international_policy/reference/balance_of_payments/bp_trend/bppi/pi/6pi-{}.csv'
JP_BOP_PAGE = 'https://www.mof.go.jp/english/policy/international_policy/reference/balance_of_payments/ebppi.htm'
JP_INVESTORS = {12:('deposits','預金取扱機関','Deposit-taking corporations'),
                21:('government','一般政府','General government'),
                36:('securities','金融商品取引業者','Financial instruments firms'),
                39:('life','生命保険会社','Life insurance companies'),
                42:('nonlife','損害保険会社','Non-life insurance companies'),
                45:('asset-management','投資信託委託会社・運用会社','Investment trust and asset managers'),
                48:('other','非金融法人・家計等','Nonfinancial corporations, households and others')}
WDI_SERIES = 'BX.PEF.TOTL.CD.WD'
WDI_PAGE = 'https://data.worldbank.org/indicator/' + WDI_SERIES
WDI_API = 'https://api.worldbank.org/v2/'
WDI_TERMS = 'https://creativecommons.org/licenses/by/4.0/'
GDP_SERIES = 'NY.GDP.MKTP.CD'
HK_DATA = 'https://www.censtatd.gov.hk/api/get.php?id=315-37004&lang=en&full_series=1'
HK_PAGE = 'https://www.censtatd.gov.hk/en/web_table.html?id=315-37004'
HK_TERMS = 'https://www.censtatd.gov.hk/en/page_31.html'
CBC_DATA = 'https://www.cbc.gov.tw/public/data/EBOOKXLS/169_BP02_A4L.pdf'
CBC_TERMS = 'https://www.cbc.gov.tw/en/cp-958-40419-F8209-2.html'
HKD_FX = 'https://fred.stlouisfed.org/graph/fredgraph.csv?id=DEXHKUS&cosd=2016-01-01'
ECB_HKD_FX = 'https://data-api.ecb.europa.eu/service/data/EXR/D.HKD+USD.EUR.SP00.A?format=csvdata&startPeriod=2016-01-01'
HK_MEASURES = {'PIA':('portfolio','outbound'),'PIL':('portfolio','inbound'),
               'PIAE':('portfolio_equity','outbound'),'PILE':('portfolio_equity','inbound'),
               'PIAD':('portfolio_debt','outbound'),'PILD':('portfolio_debt','inbound')}
TIC_PARTNERS = {'10804':'FR','11002':'DE','12688':'CH','13005':'GB','29998':'CA','30309':'BR',
                '41408':'CN','42005':'HK','42102':'IN','42609':'JP','43001':'KR','43109':'KW',
                '46019':'SG','46302':'TW','46604':'AE','60089':'AU','10189':'AT','10251':'BE',
                '11401':'IE','11509':'IT','11703':'LU','12106':'NL','12505':'ES','12602':'SE',
                '12807':'TR','31704':'MX','42218':'ID','42501':'IL','43605':'MY','44806':'PH','46418':'TH'}
MMF_NAMES = {'total':('米国MMF全体','All U.S. money market funds'), 'government':('政府系','Government'),
             'prime':('プライム','Prime'), 'exempt':('非課税','Tax-exempt'),
             'government-agency':('政府系・政府機関債等','Government / agency'),
             'government-treasury':('政府系・財務省証券','Government / Treasury'),
             'prime-institutional':('プライム・機関','Prime / institutional'), 'prime-retail':('プライム・個人','Prime / retail'),
             'exempt-institutional':('非課税・機関','Tax-exempt / institutional'), 'exempt-retail':('非課税・個人','Tax-exempt / retail')}
REQUIRED = 'US JP CN HK TW KR IN SG GB DE FR CH CA AU BR AE SA IL QA'.split()


def period(month):
    year, month = map(int, month.split('-'))
    return date(year, month, calendar.monthrange(year, month)[1]).isoformat()


def quarter_end(value):
    year, quarter = value.replace(' Q', '-Q').split('-Q')
    if quarter not in ('1','2','3','4'):
        raise ValueError('Invalid observation quarter')
    return period(f'{year}-{int(quarter)*3:02d}')


def point(end, value, retrieved, source, published=None):
    return {'observed_on': end, 'value': value, 'retrieved_at': retrieved,
            'published_on': published, 'published_at': None, 'source_url': source}


def series(market, kind, frequency, currency, direction, source, terms, points, **metadata):
    return {'market': market, 'kind': kind, 'frequency': frequency, 'currency': currency,
            'direction': direction, 'source': source, 'terms': terms, 'points': points, **metadata}


def ecb_partners(body, retrieved, today):
    grouped = defaultdict(dict)
    dimensions = {'FREQ':'Q','ADJUSTMENT':'N','REF_AREA':'I10','REF_SECTOR':'S1','COUNTERPART_SECTOR':'S1',
                  'INT_ACC_ITEM':'FA','FUNCTIONAL_CAT':'P','INSTR_ASSET':'F5','UNIT_MEASURE':'EUR',
                  'UNIT_MULT':'6','CONF_STATUS':'F','VALUATION':'M'}
    for obs in csv.DictReader(StringIO(body.decode('utf-8-sig'))):
        if any(obs.get(key)!=value for key,value in dimensions.items()):
            continue
        partner,entry,measure = (obs[key] for key in ('COUNTERPART_AREA','ACCOUNTING_ENTRY','FLOW_STOCK_ENTRY'))
        if partner not in ECB_PARTNERS or entry not in ('A','L') or measure not in ('T','LE'):
            continue
        day=quarter_end(obs['TIME_PERIOD'])
        value=number(obs['OBS_VALUE'])
        if day>today.isoformat() or value is None:
            continue
        observations=grouped[partner,entry]
        record=observations.setdefault(day,point(day,None,retrieved,ECB_PAGE))
        record['value' if measure=='T' else 'holding_value']=value*1_000_000
        key=obs.get('KEY','')
        if re.fullmatch(r'BPS\.[A-Z0-9_.]+',key):
            record['source_url' if measure=='T' else 'holding_source_url']=ECB_PAGE+'/'+key
    return [series('U2','portfolio_partner','quarterly','EUR','outbound' if entry=='A' else 'inbound',
                   'ECB',ECB_TERMS,[points[day] for day in sorted(points)],counterparty=partner,
                   population='ecb_ea21_equity',instrument='F5',aggregate=True)
            for (partner,entry),points in grouped.items()]


def oecd_portfolio(body, retrieved, today):
    groups = defaultdict(dict)
    standard = {'COUNTERPART_AREA':'WXD','MEASURE':'FA_P_F','FS_ENTRY':'T','UNIT_MEASURE':'USD_EXC',
                'ADJUSTMENT':'N','UNIT_MULT':'6'}
    for obs in csv.DictReader(StringIO(body.decode('utf-8-sig'))):
        if any(obs.get(key)!=value for key,value in standard.items()):
            continue
        market=OECD_MARKETS.get(obs['REF_AREA'])
        frequency=obs['FREQ']
        direction={'A':'outbound','L':'inbound'}.get(obs['ACCOUNTING_ENTRY'])
        if not market or frequency not in ('M','Q') or not direction:
            continue
        day=(period if frequency=='M' else quarter_end)(obs['TIME_PERIOD'])
        value=number(obs['OBS_VALUE'])
        if day>today.isoformat() or value is None:
            continue
        groups[market,frequency,direction][day]={**point(day,value*1_000_000,retrieved,OECD_PAGE),
                                               'provisional':obs.get('OBS_STATUS')=='P',
                                               'break_in_series':obs.get('OBS_STATUS')=='B'}
    return [series(market,'portfolio','monthly' if frequency=='M' else 'quarterly','USD',direction,
                   'OECD Balance of Payments',OECD_TERMS,[points[day] for day in sorted(points)],population='oecd_bpm6')
            for (market,frequency,direction),points in groups.items()]


def cbc_quarters(text, retrieved, today):
    """Parse the English BPM6 directions and check the component sums in published USD millions."""
    for page in text.split('\f'):
        if 'Millions of U.S. dollars' not in page or 'PAYMENTS (By Quarter)' not in page:
            continue
        lines=page.splitlines()
        headers=[i for i,line in enumerate(lines) if re.fullmatch(r'\s*(?:Q[1-4]\s*){4,16}',line)]
        if len(headers)!=1:
            continue
        i=headers[0]
        quarters=[int(q) for q in re.findall(r'Q([1-4])',lines[i])]
        marked=lines[i-1].split()
        flags=marked if len(marked)==len(quarters) and set(marked)<={'r','p'} else ['']*len(quarters)
        year_line=next((line for line in reversed(lines[max(0,i-3):i]) if re.fullmatch(r'\s*(?:20\d{2}\s*){1,5}',line)),None)
        if not year_line:
            continue
        years={int(year) for year in year_line.split()}
        final=max(years)*4+quarters[-1]-1
        periods=[divmod(value,4) for value in range(final-len(quarters)+1,final+1)]
        if {year for year,_ in periods}!=years or [q+1 for _,q in periods]!=quarters:
            raise ValueError('Unexpected CBC table periods')
        dates=[period(f'{year}-{(quarter+1)*3:02d}') for year,quarter in periods]
        rows=[]
        for direction,category in [('outbound','assets'),('inbound','liabilities')]:
            for j,line in enumerate(lines[:-2]):
                label=re.search(r'Portfolio investment\s*[:：]?\s*'+category+r'\.{3,}',line,re.IGNORECASE)
                if not label:
                    continue
                total=line[:label.start()].split()
                equity=lines[j+1].split('Equity and investment fund shares',1)
                debt=lines[j+2].split('Debt securities',1)
                if len(equity)!=2 or len(debt)!=2:
                    raise ValueError('Unexpected CBC portfolio breakdown')
                columns=[[number(value) for value in values] for values in (total,equity[0].split(),debt[0].split())]
                if any(len(vals)!=len(dates) for vals in columns):
                    raise ValueError('Invalid CBC column count')
                for net,stock,bond in zip(*columns):
                    if None not in (net,stock,bond) and abs(net-stock-bond)>2:
                        raise ValueError('CBC portfolio does not reconcile')
                for kind,values in zip(('portfolio','portfolio_equity','portfolio_debt'),columns):
                    points=[{**point(day,value*1_000_000 if value is not None else None,retrieved,CBC_DATA),
                             'provisional':flag=='p','revised':flag=='r'} for day,value,flag in zip(dates,values,flags)
                            if day<=today.isoformat()]
                    rows.append(series('TW',kind,'quarterly','USD',direction,'Central Bank of the Republic of China (Taiwan)',
                                       CBC_TERMS,points,population='cbc_bpm6'))
                break
        if len(rows)==6 and all(row['points'] for row in rows):
            return rows
    raise ValueError('CBC portfolio data not found')


def cbc(body, retrieved, today):
    if not body.startswith(b'%PDF'):
        raise ValueError('Invalid CBC file format')
    with NamedTemporaryFile(suffix='.pdf') as handle:
        handle.write(body)
        handle.flush()
        try:
            result=run(['pdftotext','-layout',handle.name,'-'],capture_output=True,check=True,timeout=12)
        except SubprocessError as error:
            raise ValueError('Unable to read CBC portfolio table') from error
    return cbc_quarters(result.stdout.decode('utf-8'),retrieved,today)


def ecb(body, retrieved, today):
    batches = defaultdict(dict)
    fixed = {'ADJUSTMENT':'N', 'COUNTERPART_AREA':'W1', 'REF_SECTOR':'S1', 'COUNTERPART_SECTOR':'S1',
             'FLOW_STOCK_ENTRY':'T', 'INT_ACC_ITEM':'FA', 'FUNCTIONAL_CAT':'P',
             'UNIT_MEASURE':'EUR', 'UNIT_MULT':'6', 'CONF_STATUS':'F'}
    for row in csv.DictReader(StringIO(body.decode('utf-8-sig'))):
        if any(row.get(key) != expected for key, expected in fixed.items()):
            continue
        market, entry, frequency, instrument = (row[k] for k in ('REF_AREA','ACCOUNTING_ENTRY','FREQ','INSTR_ASSET'))
        kind = {'F':'portfolio','F5':'portfolio_equity','F3':'portfolio_debt'}.get(instrument)
        maturity = 'T' if instrument=='F3' else '_Z'
        if (market not in ECB_AREAS or entry not in ('A','L') or frequency not in ('M','Q')
                or not kind or row.get('MATURITY',maturity)!=maturity):
            continue
        value = number(row['OBS_VALUE'])
        end = quarter_end(row['TIME_PERIOD']) if frequency=='Q' else period(row['TIME_PERIOD'])
        key = market, entry, 'quarterly' if frequency=='Q' else 'monthly', kind
        if end in batches[key]:
            raise ValueError('Duplicate ECB observation')
        if end <= today.isoformat():
            batches[key][end] = point(end, round(value * 1_000_000) if value is not None else None,
                                      retrieved, ECB_PAGE + '/' + row['KEY'])
    return [series(market, kind, frequency, 'EUR', 'inbound' if entry=='L' else 'outbound',
                   'ECB', ECB_TERMS, [rows[end] for end in sorted(rows)], aggregate=market=='U2')
            for (market, entry, frequency, kind), rows in batches.items() if any(row['value'] is not None for row in rows.values())]


def canada(body, retrieved, today):
    batches = defaultdict(list)
    with ZipFile(BytesIO(body)) as bundle:
        file = bundle.getinfo('36100028.csv')
        if file.file_size > 16 * 1024 * 1024:
            raise ValueError('Canadian statistical table exceeded the size limit')
        with TextIOWrapper(bundle.open(file), encoding='utf-8-sig') as stream:
            for row in csv.DictReader(stream):
                instrument = row['Type of instrument and issuer']
                if instrument not in ('Canadian securities','Foreign securities') or row['Summary of transactions'] != 'Net flows':
                    continue
                if (row['GEO'], row['UOM'], row['SCALAR_FACTOR']) != ('Canada', 'Dollars', 'millions'):
                    raise ValueError('Canada statistical unit changed')
                end = period(row['REF_DATE'])
                if end < date(today.year-10, 1, 1).isoformat() or end > today.isoformat():
                    continue
                value = number(row['VALUE']) if not row['SYMBOL'] else None
                direction = 'inbound' if instrument=='Canadian securities' else 'outbound'
                batches[direction].append(point(end, round(value*1e6) if value is not None else None, retrieved, CA_PAGE))
    return [series('CA','portfolio','monthly','CAD',direction,'Statistics Canada',CA_TERMS,
                   sorted(rows,key=lambda row:row['observed_on'])) for direction,rows in batches.items()]


def canada_quarter(body,retrieved,today):
    batches=defaultdict(dict)
    with ZipFile(BytesIO(body)) as bundle:
        table=bundle.getinfo('36100472.csv')
        if table.file_size>16*1024*1024:
            raise ValueError('Canadian quarterly table exceeded size limit')
        with TextIOWrapper(bundle.open(table),encoding='utf-8-sig') as stream:
            for row in csv.DictReader(stream):
                measure=CA_PORTFOLIO.get(row['Financial account'])
                geography=row['Countries or regions']
                if not measure or row['GEO']!='Canada' or row['SCALAR_FACTOR']!='millions' or row['UOM']!='Dollars':
                    continue
                direction,kind=measure
                counterparty=CA_PARTNERS.get(geography)
                if geography!='All countries' and (not counterparty or kind!='portfolio'):
                    continue
                year,first=map(int,row['REF_DATE'].split('-'))
                if first not in (1,4,7,10):
                    raise ValueError('Unexpected quarter start in Statistics Canada financial account')
                end=period(f'{year}-{first+2:02}')
                if end>today.isoformat():
                    continue
                key=direction,'portfolio_partner' if counterparty else kind,counterparty
                if end in batches[key]:
                    raise ValueError('Duplicate Statistics Canada quarterly observation')
                value=number(row['VALUE']) if not row['SYMBOL'] else None
                batches[key][end]=point(end,round(value*1e6) if value is not None else None,retrieved,CA_QUARTER_PAGE)
    rows=[]
    for (direction,kind,counterparty),points in batches.items():
        if any(p['value'] is not None for p in points.values()):
            meta={'counterparty':counterparty,'population':'statcan_quarterly'} if counterparty else {}
            rows.append(series('CA',kind,'quarterly','CAD',direction,'Statistics Canada',CA_TERMS,
                               [points[day] for day in sorted(points)],**meta))
    if sum(row['kind']!='portfolio_partner' for row in rows)!=6:
        raise ValueError('Statistics Canada quarterly coverage incomplete')
    return rows


def ecb_funds(body, retrieved, today, *, details=False):
    batches = defaultdict(dict)
    fixed = {'ADJUSTMENT':'N','IVF_ITEM':'L30','MATURITY_ORIG':'A','COUNT_AREA':'Z5',
             'BS_COUNT_SECTOR':'0000','CURRENCY_TRANS':'Z01','UNIT':'EUR','UNIT_MULT':'6','OBS_CONF':'F'}
    for row in csv.DictReader(StringIO(body.decode('utf-8-sig'))):
        if any(row.get(key)!=value for key,value in fixed.items()):
            continue
        area,frequency,category,metric=(row[key] for key in ('REF_AREA','FREQ','IVF_REP_SECTOR','DATA_TYPE'))
        if frequency not in ('M','Q') or category not in IVF_NAMES:
            continue
        if details:
            if area not in (*IVF_AREAS,'PT') or category!='TE' or metric not in IVF_ETF_TYPES:
                continue
        elif area not in IVF_AREAS or metric!='0':
            continue
        month=row['TIME_PERIOD']
        if frequency=='Q':
            year,quarter=month.split('-Q')
            month=f'{year}-{3*int(quarter):02d}'
        end=period(month)
        value=number(row['OBS_VALUE'])
        batch=batches[area,frequency,category,metric]
        if end in batch:
            raise ValueError('Duplicate ECB fund issuance observation')
        if end<=today.isoformat():
            if details and value is not None and metric in ('1','2','3') and value < 0:
                # A negative gross value cannot be used for a creation/redemption comparison.
                value = None
            batch[end]={**point(end,round(value*1e6) if value is not None else None,retrieved,IVF_PAGE+'/'+row['KEY']),
                        'provisional':row.get('OBS_STATUS')=='P'}
    out=[]
    for (area,frequency,category,metric),observations in batches.items():
        if not any(row['value'] is not None for row in observations.values()):
            continue
        if details:
            kind,direction,ja,en=IVF_ETF_TYPES[metric]
        else:
            ja,en=IVF_NAMES[category]
            kind,direction=('etf_issuance' if category=='TE' else 'fund_issuance'),'net'
        out.append(series(area,kind,'monthly' if frequency=='M' else 'quarterly','EUR',direction,'ECB',ECB_TERMS,
                          [observations[end] for end in sorted(observations)],aggregate=area=='U2',
                          instrument=category,name_ja=ja,name_en=en,population='domicile',status='official'))
    return out


def ecb_etf_components(body, retrieved, today):
    return ecb_funds(body, retrieved, today, details=True)


def fed_etf_transactions(body, retrieved, today):
    """FRB's nonannualized transactions in ETF sector assets, in million USD."""
    rows=csv.DictReader(StringIO(body.decode('utf-8-sig')))
    if rows.fieldnames!=['observation_date',FED_ETF_ID]:
        raise ValueError('Unexpected Federal Reserve ETF asset transactions series')
    observations={}
    for row in rows:
        start=date.fromisoformat(row['observation_date'])
        if start.day!=1 or start.month not in (1,4,7,10):
            raise ValueError('Federal Reserve quarter start changed')
        end=period(start.replace(month=start.month+2).isoformat()[:7])
        if end in observations:
            raise ValueError('Duplicate Federal Reserve ETF quarter')
        if end<=today.isoformat():
            value=number(row[FED_ETF_ID])
            observations[end]=point(end,round(value*1e6) if value is not None else None,retrieved,FED_ETF_PAGE)
    if not any(row['value'] is not None for row in observations.values()):
        raise ValueError('Missing Federal Reserve ETF sector transactions')
    return [series('US','etf_asset_transactions','quarterly','USD','net','Federal Reserve Board',FED_ETF_TERMS,
                   [observations[day] for day in sorted(observations)],instrument=FED_ETF_ID,
                   name_ja='ETF部門の金融資産取引',name_en='ETF sector financial asset transactions',
                   population='financial_accounts_sector',status='official')]


def tpex_investor_transactions(body, retrieved, today):
    groups = {'外資及陸資合計':('foreign','外国・中国本土投資家','Foreign and mainland Chinese investors'),
              '投信':('funds','投資信託','Investment trusts'),
              '自營商合計':('dealers','証券会社自己取引','Securities dealers')}
    rows = {}
    for item in json.loads(body):
        group = item['Investor'].strip()
        if group not in groups:
            continue
        day = local_date(item['Date'])
        buy,sell,net = (int(item[field].replace(',','')) for field in ('PurchaseAmount','SaleAmount','Net'))
        if not day or day > today.isoformat() or min(buy,sell) < 0 or buy - sell != net or group in rows:
            raise ValueError('Inconsistent TPEx investor turnover')
        rows[group] = {**point(day,net,retrieved,TPEX_INVESTORS_DATA),'buy':buy,'sell':sell}
    if rows.keys() != groups.keys() or len({p['observed_on'] for p in rows.values()}) != 1:
        raise ValueError('Incomplete TPEx investor groups for the same session')
    return [series('TW','investor_turnover','daily','TWD','net','Taipei Exchange',TPEX_INVESTORS_TERMS,
                   [rows[group]],instrument=instrument,name_ja=ja,name_en=en,
                   population='tpex_secondary_market',status='official')
            for group,(instrument,ja,en) in groups.items()]


def wdi(body, countries, retrieved, today):
    meta, observations = json.loads(body)
    country_meta, members = json.loads(countries)
    if meta['pages'] != 1 or country_meta['pages'] != 1 or meta['sourceid'] != '2':
        raise ValueError('Incomplete World Development Indicators response')
    economies = {row['id']:row['iso2Code'] for row in members if row['region']['id'] != 'NA' and len(row['iso2Code'])==2}
    out = defaultdict(dict)
    for row in observations:
        country = economies.get(row['countryiso3code'])
        if not country or row['indicator']['id'] != WDI_SERIES:
            continue
        end = date(int(row['date']), 12, 31).isoformat()
        if end > today.isoformat():
            continue
        if end in out[country]:
            raise ValueError('Duplicate World Bank observation')
        out[country][end] = point(end, number(str(row['value'])), retrieved, WDI_PAGE + '?locations=' + country)
    return [series(country,'portfolio_equity','annual','USD','inbound','World Bank WDI / IMF',WDI_TERMS,
                   [rows[end] for end in sorted(rows)], dataset_updated_on=meta['lastupdated'])
            for country,rows in out.items() if any(row['value'] is not None for row in rows.values())]


def hong_kong(body, retrieved, today):
    payload=json.loads(body)
    if payload['header']['status']['code']!=0 or payload['header']['title']!='BoP: financial account':
        raise ValueError('Unexpected Hong Kong balance-of-payments table')
    batches=defaultdict(dict)
    for row in payload['dataSet']:
        code, freq, observed = row['BOP_COMPONENT'],row['freq'],row['period']
        if code not in HK_MEASURES or freq not in ('Q','Y') or row['sv']!='BOP' or row['svDesc']!='HK$ million':
            continue
        end=period(f'{observed[:4]}-{observed[4:]}' if freq=='Q' else f'{observed}-12')
        if (freq=='Q' and observed[4:] not in ('03','06','09','12')) or end>today.isoformat() or int(observed[:4])<today.year-10:
            continue
        kind,direction=HK_MEASURES[code]
        batch=batches[kind,direction,'quarterly' if freq=='Q' else 'annual']
        if end in batch:
            raise ValueError('Duplicate Hong Kong portfolio observation')
        figure=number(str(row.get('figure')))
        batch[end]={**point(end,round(figure*1e6) if figure is not None else None,retrieved,HK_PAGE),
                    'provisional':row.get('sd_value')=='@'}
    return [series('HK',kind,freq,'HKD',direction,'Hong Kong Census and Statistics Department',HK_TERMS,
                   [rows[day] for day in sorted(rows)]) for (kind,direction,freq),rows in batches.items()
            if any(row['value'] is not None for row in rows.values())]


def wdi_endpoint(indicator, today):
    return WDI_API+f'country/all/indicator/{indicator}?format=json&date={today.year-6}%3A{today.year}&per_page=5000'


def with_gdp(rows, body, retrieved):
    meta, data=json.loads(body)
    if meta['pages']!=1 or meta['sourceid']!='2':
        raise ValueError('Unverified World Bank GDP response')
    values={(item['country']['id'],item['date']):item['value'] for item in data
            if item['indicator']['id']==GDP_SERIES and type(item['value']) in (int,float) and item['value']>0}
    for row in rows:
        for item in row['points']:
            gdp=values.get((row['market'],item['observed_on'][:4]))
            if gdp and item['value'] is not None:
                item['gdp_ratio']=item['value']/gdp
    source={'source_url':'https://data.worldbank.org/indicator/'+GDP_SERIES,'retrieved_at':retrieved,'terms':WDI_TERMS}
    return [{**row,'ratio_source':source} if any('gdp_ratio' in item for item in row['points']) else row for row in rows]


def brazil(body, retrieved, today, code):
    direction,source=BR_SERIES[code]
    result={}
    for row in json.loads(body):
        observed=datetime.strptime(row['data'],'%d/%m/%Y').date()
        end=period(observed.isoformat()[:7])
        if end in result:
            raise ValueError('Duplicate Brazil portfolio observation')
        if end>today.isoformat():
            continue
        amount=number(row['valor'])
        result[end]=point(end,round(amount*1e6) if amount is not None else None,retrieved,source)
    if not any(row['value'] is not None for row in result.values()):
        raise ValueError('No eligible Brazil portfolio observations')
    return [series('BR','portfolio','monthly','USD',direction,'Banco Central do Brasil',BR_TERMS,
                   [result[end] for end in sorted(result)])]


def workbook_xml(bundle, path):
    if bundle.getinfo(path).file_size > 16 * 1024 * 1024:
        raise ValueError('Statistics workbook section exceeds size limit')
    return xml.fromstring(bundle.read(path))


def workbook_cells(bundle, sheet):
    names=[''.join(node.itertext()) for node in workbook_xml(bundle,'xl/sharedStrings.xml')]
    cells={}
    for cell in workbook_xml(bundle,sheet).findall('.//{*}c'):
        value=cell.findtext('{*}v')
        if value is not None:
            cells[cell.get('r')]=names[int(value)] if cell.get('t')=='s' else value
    return cells


def ons_workbook(body, source, checked, release, today):
    with ZipFile(BytesIO(body)) as bundle:
        workbook=workbook_xml(bundle,'xl/workbook.xml')
        namespaces='{http://schemas.openxmlformats.org/officeDocument/2006/relationships}'
        relationship=next(row.get(namespaces+'id') for row in workbook.findall('.//{*}sheet') if row.get('name')=='Table_J')
        links=workbook_xml(bundle,'xl/_rels/workbook.xml.rels')
        target=next(row.get('Target') for row in links if row.get('Id')==relationship)
        if not re.fullmatch(r'/?(?:xl/)?worksheets/sheet\d+\.xml',target):
            raise ValueError('ONS Table J workbook target changed')
        cells=workbook_cells(bundle,'xl/'+target.removeprefix('/').removeprefix('xl/'))
    headings={'outbound':('Table J.1, UK Investment Abroad (net acquisition of financial assets) (£ million)',
                          'Portfolio investment abroad,',('-HBVI','-XBMW','-HHZC')),
              'inbound':('Table J.2, Investment in the UK (net incurrence of liabilities) (£ million)',
                         'Portfolio investment in the UK,',('XBLW','XBLX','HHZF'))}
    rows=[]
    for direction,(title,label,ids) in headings.items():
        start=int(next(address[1:] for address,value in cells.items() if address.startswith('A') and value==title))
        for column,dimension,kind,identity in zip('FGH',('Equity and investment fund shares','Debt securities','Total'),
                                                 ('portfolio_equity','portfolio_debt','portfolio'),ids):
            if (cells.get(f'{column}{start+1}')!=f'{label}\n{dimension}'
                    or cells.get(f'{column}{start+2}','').strip()!=identity):
                raise ValueError('ONS Table J column does not match portfolio series metadata')
            observations=defaultdict(dict)
            index=start+3
            while re.fullmatch(r'\d{4}(?: Q[1-4])?',term:=cells.get(f'A{index}','')):
                frequency='quarterly' if ' Q' in term else 'annual'
                end=quarter_end(term.replace(' ','-')) if frequency=='quarterly' else term+'-12-31'
                if end in observations[frequency]:
                    raise ValueError('Duplicate ONS financial-account observation')
                amount=number(cells.get(f'{column}{index}'))
                if end<=today.isoformat():
                    observations[frequency][end]=point(end,round(amount*1e6) if amount is not None else None,
                                                       checked,source)
                index+=1
            for frequency,items in observations.items():
                points=[items[day] for day in sorted(items)]
                latest=next((row for row in reversed(points) if row['value'] is not None),None)
                if latest and release and latest['observed_on']<=release<=today.isoformat():
                    latest.update(dataset_release_on=release)
                if latest:
                    rows.append(series('GB',kind,frequency,'GBP',direction,'Office for National Statistics',ONS_TERMS,
                                       points,method='ons_table_j',source_table='J.1' if direction=='outbound' else 'J.2'))
    if len(rows)!=12:
        raise ValueError('Incomplete ONS Table J portfolio series')
    return rows


def united_kingdom(body, retrieved, today):
    catalogue=body.decode('utf-8')
    match=re.search(r'href="(/file\?uri='+re.escape(ONS_TOPIC)+r'/current/balanceofpayments\d{4}q[1-4]\.xlsx)"',catalogue,re.I)
    if not match:
        raise ValueError('ONS statistical bulletin workbook not found')
    release=re.search(r'"datePublished":\s*"(\d{4}-\d{2}-\d{2})T',catalogue)
    source=ONS_ORIGIN+match[1]
    workbook,checked=download(source,86400*2,timeout=15,max_attempts=1)
    return ons_workbook(workbook,source,checked,release[1] if release else None,today)


def jp_bop_dates(body, table, net_columns):
    try:
        decoded=body.decode('utf-8-sig')
    except UnicodeDecodeError:
        decoded=body.decode('cp932')
    rows=list(csv.reader(StringIO(decoded)))
    if not any(row and row[0].strip()=='(100 million Yen)' for row in rows[:15]) or not any(
        row and row[0].startswith(f'6pi-{table}  ') for row in rows[:15]
    ) or not any(len(row)>max(net_columns) and all(row[i].strip()=='Net' for i in net_columns) for row in rows[:28]):
        raise ValueError('Japanese balance-of-payments CSV header changed')
    year=None
    for row in rows:
        if len(row)<=max(net_columns):
            continue
        raw_year=row[2].strip()
        if annual:=re.fullmatch(r'(\d{4})C\.Y\.(\(P\))?',raw_year):
            yield 'annual',annual[1]+'-12-31',bool(annual[2]),row
            continue
        if re.fullmatch(r'\d{4}',raw_year):
            year=int(raw_year)
        month=re.fullmatch(r'(\d{1,2})月(\(P\))?',row[1].strip())
        if year and month:
            yield 'monthly',period(f'{year}-{int(month[1]):02}'),bool(month[2]),row


def japan_portfolio(body, retrieved, today):
    columns={'outbound':(6,9,12,13),'inbound':(21,24,27,28)}
    amounts=defaultdict(dict)
    source=JP_BOP.format(1)
    for freq,end,provisional,row in jp_bop_dates(body,1,(*columns['outbound'],*columns['inbound'])):
        if end>today.isoformat():
            continue
        for direction,fields in columns.items():
            equity,long,short,total=(number(row[col]) for col in fields)
            debt=long+short if long is not None and short is not None else None
            for kind,amount in [('portfolio_equity',equity),('portfolio_debt',debt),('portfolio',total)]:
                bucket=amounts[direction,kind,freq]
                if end in bucket:
                    raise ValueError('Duplicate Japanese balance-of-payments period')
                bucket[end]={**point(end,round(amount*1e8) if amount is not None else None,retrieved,source),
                             'provisional':provisional}
    rows=[]
    for (direction,kind,freq),points in amounts.items():
        metadata={'estimated_scope':'debt_maturities_sum'} if kind=='portfolio_debt' else {}
        rows.append(series('JP',kind,freq,'JPY',direction,'Japan Ministry of Finance / Bank of Japan',MOF_LICENSE,
                           [points[day] for day in sorted(points)],page=JP_BOP_PAGE,**metadata))
        if freq!='monthly':
            continue
        quarters=[]
        for day in sorted(points):
            year,month,_=map(int,day.split('-'))
            if month%3!=0:
                continue
            previous=[points.get(period(f'{year}-{m:02}')) for m in (month-2,month-1,month)]
            cumulative=sum(p['value'] for p in previous) if all(p and p['value'] is not None for p in previous) else None
            quarters.append({**point(day,cumulative,retrieved,source),
                             'provisional':any(p and p['provisional'] for p in previous)})
        rows.append(series('JP',kind,'quarterly','JPY',direction,'Japan Ministry of Finance / Bank of Japan',MOF_LICENSE,
                           quarters,page=JP_BOP_PAGE,method='three_official_months',**metadata))
    if len(rows)!=18:
        raise ValueError('Incomplete Japanese portfolio summary')
    return rows


def japan_investors(body,retrieved,today):
    source=JP_BOP.format(2)
    points=defaultdict(list)
    for freq,end,provisional,row in jp_bop_dates(body,2,JP_INVESTORS):
        if freq=='monthly' and end<=today.isoformat():
            for column in JP_INVESTORS:
                value=number(row[column])
                points[column].append({**point(end,round(value*1e8) if value is not None else None,retrieved,source),
                                       'provisional':provisional})
    return [series('JP','portfolio_investor','monthly','JPY','outbound','Japan Ministry of Finance / Bank of Japan',MOF_LICENSE,
                   points[column],instrument=code,name_ja=ja,name_en=en,page=JP_BOP_PAGE)
            for column,(code,ja,en) in JP_INVESTORS.items() if points[column]]


def australia(body, retrieved, today):
    listing = body.decode('utf-8')
    match = re.search(r'href="('+re.escape(ABS_TOPIC)+r'[a-z]{3}-[0-9]{4}/5302013\.xlsx)"',listing)
    if not match:
        raise ValueError('ABS financial-account workbook not found')
    source = ABS_ORIGIN + match[1]
    workbook, checked = download(source,86400*2,timeout=15,max_attempts=1)
    release = re.search(r'<time datetime="(\d{4}-\d{2}-\d{2}T[0-9:]+Z)"',listing)
    with ZipFile(BytesIO(workbook)) as bundle:
        cells=workbook_cells(bundle,'xl/worksheets/sheet2.xml')
    rows=[]
    for kind,direction,series_id,sign in [('Assets','outbound','A3534590V',-1),('Liabilities','inbound','A3534576X',1)]:
        address=next((cell for cell,value in cells.items() if value==f'PORTFOLIO INVESTMENT, {kind} ;'),None)
        if not address or not address.endswith('1'):
            raise ValueError('ABS portfolio series title changed')
        column=address[:-1]
        if tuple(cells.get(column+key) for key in ('2','3','4','5','10'))!=('$ Millions','Original','FLOW','Quarter',series_id):
            raise ValueError('ABS portfolio series metadata changed')
        values=[]
        for cell,serial in cells.items():
            if not re.fullmatch(r'A\d+',cell) or int(cell[1:])<11 or not serial.isdigit():
                continue
            first=date(1899,12,30)+timedelta(days=int(serial))
            end=period(first.isoformat()[:7])
            if first.month not in (3,6,9,12) or end>today.isoformat() or first.year<today.year-10:
                continue
            amount=number(cells.get(column+cell[1:]))
            values.append(point(end,round(amount*1e6*sign) if amount is not None else None,checked,source))
        values.sort(key=lambda row:row['observed_on'])
        if not values:
            raise ValueError('ABS workbook produced no eligible observations')
        if release and values[-1]['observed_on'] <= release[1][:10] <= today.isoformat():
            values[-1].update(published_on=release[1][:10],published_at=release[1])
        rows.append(series('AU','portfolio','quarterly','AUD',direction,'Australian Bureau of Statistics',ABS_TERMS,
                           values,method='abs_assets_sign_reversed' if sign<0 else 'official_net_incurrence'))
    return rows


def previous_feeds():
    try:
        previous, _ = download(PRIMARY+FILE, timeout=5, max_attempts=1)
        return json.loads(previous).get('feeds', {})
    except (OSError, ValueError, AttributeError):
        return {}


def recent_marks(rows):
    return {tuple(row.get(k) for k in ('market','kind','frequency','direction','counterparty','instrument')):
            [(p['observed_on'],p['value'],p.get('provisional'),p.get('buy'),p.get('sell'))
             for p in row['points'] if p['value'] is not None][-4:]
            for row in rows}


def release_changed(today, only_australia=False):
    previous=previous_feeds()
    if not previous:
        return False

    def check(spec):
        key,source,parse=spec
        try:
            payload,retrieved=download(source,0,timeout=12,max_attempts=1)
            current=recent_marks(parse(payload,retrieved,today))
            prior=recent_marks(previous.get(key,{}).get('series',[]))
            changed=bool(current) and current!=prior
            print(f'Official release {key}: {len(current)} series, new or revised={changed}',flush=True)
            return changed
        except (OSError, BadZipFile, ValueError, TypeError, KeyError, IndexError, xml.ParseError, StopIteration) as error:
            print(f'Official release {key}: {error}',flush=True)
            return False

    feeds=[('ecb',ECB_DATA,ecb),('ecb_partners',ECB_PARTNER_DATA,ecb_partners),('ecb_debt',ECB_DEBT_DATA,ecb),('hk',HK_DATA,hong_kong),
           ('oecd',OECD_DATA,oecd_portfolio),
           ('cbc',CBC_DATA,cbc),
           ('ons',ONS_ORIGIN+ONS_TOPIC,united_kingdom),('jp_bop',JP_BOP.format(1),japan_portfolio),
           ('ivf_etf',IVF_ETF_DATA,ecb_etf_components),('fed_etf',FED_ETF_DATA,fed_etf_transactions),
           ('tpex_investors',TPEX_INVESTORS_DATA,tpex_investor_transactions),
           ('abs',ABS_DATA,australia),('ca_q',CA_QUARTER,canada_quarter)]
    feeds.extend((f'bcb_{code}',BR_API.format(code,today.year-5),
                  lambda body,stamp,day,code=code:brazil(body,stamp,day,code)) for code in BR_SERIES)
    if only_australia:
        return check(('abs',ABS_DATA,australia))
    with ThreadPoolExecutor(max_workers=3) as pool:
        return any(list(pool.map(check,feeds)))


def collect_official(today, prior=None):
    prior=previous_feeds() if prior is None else prior

    def collect(key, source, parser, ttl):
        try:
            body, retrieved, outcome = download(source, ttl, timeout=22, max_attempts=1, with_outcome=True,
                                                stale_on_error=86400*14)
            if key == 'wdi':
                countries, _ = download(WDI_API+'country?format=json&per_page=500', 86400*14, timeout=15, max_attempts=1)
                rows = parser(body,countries,retrieved,today)
                try:
                    gdp, stamp = download(wdi_endpoint(GDP_SERIES,today), 86400*6, timeout=15, max_attempts=1)
                    rows=with_gdp(rows,gdp,stamp)
                except (OSError,ValueError,KeyError,TypeError) as error:
                    print(f'World Bank GDP comparison unavailable: {error}',flush=True)
            else:
                rows = parser(body,retrieved,today)
            if not rows:
                raise ValueError('No eligible official series')
            if key in ('cbc','tpex_investors'):
                identity = lambda row: (row['kind'],row['direction'],row.get('instrument'))
                saved={identity(row):row['points'] for row in prior.get(key,{}).get('series',[])}
                for row in rows:
                    points={p['observed_on']:p for p in (*saved.get(identity(row),()),*row['points'])}
                    row['points']=[points[day] for day in sorted(points)[-(90 if key=='tpex_investors' else 40):]]
            return key, {'status':outcome,'series':rows}
        except (OSError, BadZipFile, ValueError, KeyError, TypeError, xml.ParseError, IndexError, StopIteration) as error:
            print(f'World markets {key}: {error}', flush=True)
            rows = prior.get(key,{}).get('series',[])
            return key, {'status':'stale' if rows else 'unavailable','series':rows}

    with ThreadPoolExecutor(max_workers=5) as pool:
        tasks = [pool.submit(collect,'ecb',ECB_DATA,ecb,43200), pool.submit(collect,'ca',CA_DATA,canada,43200),
                 pool.submit(collect,'ecb_partners',ECB_PARTNER_DATA,ecb_partners,43200),
                 pool.submit(collect,'oecd',OECD_DATA,oecd_portfolio,43200),
                 pool.submit(collect,'cbc',CBC_DATA,cbc,43200),
                 pool.submit(collect,'abs',ABS_DATA,australia,14400),
                 pool.submit(collect,'ca_q',CA_QUARTER,canada_quarter,43200),
                 pool.submit(collect,'ons',ONS_ORIGIN+ONS_TOPIC,united_kingdom,43200),
                 pool.submit(collect,'jp_bop',JP_BOP.format(1),japan_portfolio,43200),
                 pool.submit(collect,'jp_investors',JP_BOP.format(2),japan_investors,43200),
                 pool.submit(collect,'hk',HK_DATA,hong_kong,43200),
                 pool.submit(collect,'ecb_debt',ECB_DEBT_DATA,ecb,43200),
                 pool.submit(collect,'ivf',IVF_DATA,ecb_funds,43200),
                 pool.submit(collect,'ivf_etf',IVF_ETF_DATA,ecb_etf_components,43200),
                 pool.submit(collect,'fed_etf',FED_ETF_DATA,fed_etf_transactions,43200),
                 pool.submit(collect,'tpex_investors',TPEX_INVESTORS_DATA,tpex_investor_transactions,600),
                 pool.submit(collect,'wdi',wdi_endpoint(WDI_SERIES,today),wdi,86400*6)]
        for code in BR_SERIES:
            tasks.append(pool.submit(collect,f'bcb_{code}',BR_API.format(code,today.year-5),
                                     lambda body,stamp,day,code=code:brazil(body,stamp,day,code),43200))
        return dict(task.result() for task in tasks)


def archive(time_series):
    return [point(item['period_end'],item['net_flow'],item['retrieved_at'],item['source_url'],item.get('published_date'))
            for item in time_series[-78:]]


def existing(items, stage, priority):
    rows = []
    for prefix,direction in [('in','inbound'),('out','outbound')]:
        for instrument,ja,en in [('equity','株式・ファンド持分','Equity and fund shares'),
                                 ('long','中長期債','Long-term debt'),('short','短期債','Short-term debt')]:
            item=items.get(f'{prefix}-{instrument}')
            if item:
                rows.append(series('JP','portfolio_equity' if instrument=='equity' else 'portfolio_debt',
                                   'weekly','JPY',direction,'Japan Ministry of Finance',MOF_LICENSE,archive(item['rows']),
                                   population='designated_reporters',page=MOF_RELEASE,instrument=instrument,name_ja=ja,name_en=en))
    for table,direction in [('1','inbound'),('2','outbound')]:
        item=items.get(f'tic-{table}-99996-total')
        if item and item['name']=='Grand Total':
            rows.append(series('US','long_term_portfolio','monthly','USD',direction,'U.S. Treasury TIC',TIC_TERMS,
                               archive(item['rows'])))
        for code,market in TIC_PARTNERS.items():
            partner=items.get(f'tic-{table}-{code}-total')
            if partner and partner['geography']=='country':
                points=archive(partner['rows'])
                for point_row,original in zip(points,partner['rows'][-78:]):
                    point_row.update(holding_value=original['holding_value'],valuation_change=original.get('valuation_change'))
                if any(p['value'] is not None for p in points):
                    rows.append(series('US','portfolio_partner','monthly','USD',direction,'U.S. Treasury TIC',TIC_TERMS,
                                       points,counterparty=market,population='tic_slt',method='reported_tic_geography'))
    for category,(ja,en) in MMF_NAMES.items():
        item=items.get('mmf-'+category)
        if not item:
            continue
        flows=archive(item['rows'])
        balances=[point(r['period_end'],r['aum'],r['retrieved_at'],r['source_url'],r.get('published_date')) for r in item['rows'][-78:]]
        for kind,points in [('mmf_flow',flows),('mmf_assets',balances)]:
            if any(p['value'] is not None for p in points):
                rows.append(series('US',kind,'monthly','USD','net' if kind=='mmf_flow' else 'balance','SEC Form N-MFP',MMF_REPORT,
                                   points,instrument=category,name_ja=ja,name_en=en,
                                   status='archived' if item.get('archived') else 'official'))
    for data in json.loads((stage/'flow-context.json').read_bytes()).get('references',[]):
        if data.get('source','').startswith('https://fred.stlouisfed.org/series/BOGZ1FU'):
            points = [point(end,val,data['retrieved_at'],data['source']) for end,val in data['values'][-20:]]
            rows.append(series('US','fund_asset_transactions','quarterly', 'USD','net','Federal Reserve',
                               'https://www.federalreserve.gov/disclaimer.htm',points, instrument=data['id'],
                               name_ja=data['name'], status='archived' if data.get('archived') else 'official'))
    estimate = priority['tpex_estimate']
    editions = [estimate]
    if backfill := estimate.get('backfill'):
        editions.append({**estimate, **backfill, 'quote':estimate['archive'],
                         'date_received_at':estimate['prior_received_at']})
    tickers = sorted({row['ticker'] for edition in editions for row in edition['rows']})
    for ticker in tickers:
        findings = [(edition,row) for edition in editions for row in edition['rows'] if row['ticker']==ticker]
        findings.sort(key=lambda entry: entry[0]['date'])
        points = [{**point(e['date'],row['twd'],max(x for x in (e['nav_received_at'],
                           e['date_received_at'],e['prior_received_at']) if x),e['nav']),
                   'inputs':{'prior_day':e['prior_date'],'units_prior':row['units_prior'],
                             'units':row['units'],'nav':row['nav']},
                   'source_state':e['status']} for e,row in findings]
        sources = list(dict.fromkeys(url for e,_ in findings for url in (e['quote'],e['archive'],e['nav'])))
        rows.append(series('TW','etf_subscriptions','daily','TWD','net','TPEx / SITCA',estimate['nav_terms'],
                           points, instrument=ticker, status='estimated', method=estimate['method'],
                           asset=TPEX_ASSETS.get(ticker), name_ja=findings[-1][1]['name'],
                           name_en=f'TPEx ETF {ticker}',sources=sources))
    secondary = priority['exchange']
    for row in secondary['rows']:
        rows.append(series('TW','institutional_trades','daily','UNITS','net','Taipei Exchange',secondary['terms'],
                           [point(secondary['date'],row['units'],secondary['received_at'],secondary['source'])],
                           instrument=row['ticker'],status='archived' if secondary['archived'] else 'official'))
    return rows


def hkd_fx(today):
    def series_points(rows):
        return [[day,value] for day,value in sorted(rows.items()) if date.fromisoformat(day)<=today and value>0]

    try:
        payload,_=download(HKD_FX,86400,timeout=10,max_attempts=1,stale_on_error=86400*8)
        rows={row['observation_date']:1/amount for row in csv.DictReader(StringIO(payload.decode('utf-8-sig')))
              if (amount:=number(row.get('DEXHKUS'))) and amount>0}
        if len(rows)<1000:
            raise ValueError('Incomplete Federal Reserve HKD history')
        return {'source':'https://fred.stlouisfed.org/series/DEXHKUS','usd_per_unit':series_points(rows)}
    except (OSError, ValueError, TypeError, KeyError) as error:
        print(f'FRED HKD unavailable; checking ECB cross-rate: {error}',flush=True)
    try:
        payload,_=download(ECB_HKD_FX,86400,timeout=12,max_attempts=1,stale_on_error=86400*8)
        series={key:{} for key in ('HKD','USD')}
        for row in csv.DictReader(StringIO(payload.decode('utf-8-sig'))):
            currency=row['CURRENCY']
            amount=number(row['OBS_VALUE'])
            if currency in series and row['CURRENCY_DENOM']=='EUR' and amount and amount>0:
                series[currency][row['TIME_PERIOD']]=amount
        rows={day:series['USD'][day]/hkd for day,hkd in series['HKD'].items() if day in series['USD']}
        if len(rows)<1000:
            raise ValueError('Incomplete ECB HKD cross-rate history')
        return {'source':'https://data.ecb.europa.eu/data/datasets/EXR','usd_per_unit':series_points(rows)}
    except (OSError, ValueError, TypeError, KeyError) as error:
        print(f'ECB HKD cross-rate unavailable: {error}',flush=True)
        return None


def export(stage, today, items, priority):
    prior=previous_feeds()
    feeds = collect_official(today,prior)
    new = existing(items,stage,priority)
    feeds['existing'] = {'status':'integrated','series':merge_exchange_history(new,prior.get('existing',{}).get('series',[]))}
    markets = sorted(set(REQUIRED) | {row['market'] for f in feeds.values() for row in f['series'] if not row.get('aggregate')})
    public = {'schema':'gcfi-world-markets-v1','checked_at':utc_now(),'markets':markets,'feeds':feeds}
    (stage/FILE).write_text(json.dumps(public, ensure_ascii=False, allow_nan=False, separators=(',',':')))
    exchange_rates={}
    for currency,(key,invert) in {'EUR':('DEXUSEU',False),'GBP':('DEXUSUK',False),'AUD':('DEXUSAL',False),
                                  'JPY':('DEXJPUS',True),'CAD':('DEXCAUS',True),'CHF':('DEXSZUS',True),
                                  'CNY':('DEXCHUS',True)}.items():
        item=items.get(key)
        if item:
            rows=[[row['period_end'],1/row['price'] if invert else row['price']] for row in item['rows']
                  if row.get('price') and row['price']>0]
            if rows:
                exchange_rates[currency]={'source':item['source_page'],'usd_per_unit':rows}
    if rate:=hkd_fx(today):
        exchange_rates['HKD']=rate
    (stage/'world-fx.json').write_text(json.dumps({'rates':exchange_rates},allow_nan=False,separators=(',',':')))
    print(f'World market statistics: {len(markets)} economies tracked, '
          f'{sum(len(feed["series"]) for feed in feeds.values())} series',flush=True)
    return public


def merge_exchange_history(current, previous):
    kinds={'etf_subscriptions','institutional_trades'}
    retained={}
    for row in previous:
        if row.get('market')=='TW' and row.get('kind') in kinds and row.get('instrument'):
            retained[(row['kind'],row['instrument'])]={**row,'status':'archived'}
    others=[]
    for row in current:
        if row['market']!='TW' or row['kind'] not in kinds:
            others.append(row)
            continue
        key=(row['kind'],row['instrument'])
        observations={point['observed_on']:point for point in retained.get(key,{}).get('points',[])}
        for record in row['points']:
            day=record['observed_on']
            existing=observations.get(day)
            if row['kind']!='etf_subscriptions':
                observations[day]=record
                continue
            if not existing:
                observations[day]={**record,'first_seen_at':record['retrieved_at'],'revisions':[]}
                continue
            first_seen=existing.get('first_seen_at',existing['retrieved_at'])
            changes=existing.get('revisions',[])
            if record.get('source_state')=='stale' or record['retrieved_at'] < existing['retrieved_at']:
                continue
            if (existing['value'],existing.get('inputs'))==(record['value'],record.get('inputs')):
                observations[day]={**record,'retrieved_at':existing['retrieved_at'],'first_seen_at':first_seen,
                                   'revisions':changes}
            else:
                if existing['value']!=record['value'] or existing.get('inputs'):
                    changes=[*changes,{key:existing.get(key) for key in ('value','inputs','retrieved_at')}][-5:]
                observations[day]={**record,'first_seen_at':first_seen,'revisions':changes}
        retained[key]={**row,'points':[observations[day] for day in sorted(observations)[-90:]]}
    return others+list(retained.values())


REGION_CODES = dict(zip(('米国','カナダ','メキシコ','ブラジル','日本','台湾','韓国','中国','インド'),
                        ('US','CA','MX','BR','JP','TW','KR','CN','IN'), strict=True))
INDUSTRIES = {'情報技術':'Technology','医療':'Health care','金融':'Financials','公益':'Utilities',
              'エネルギー':'Energy','資本財':'Industrials','素材':'Materials','不動産':'Real estate',
              '生活必需品':'Consumer staples','一般消費財':'Consumer discretionary','通信':'Communication services'}
ASSETS = {'株式':'Equity','債券':'Fixed income','商品':'Commodities','暗号資産':'Crypto assets','複合資産':'Allocation'}


ETF_REGIONS = {'北米':'North America','中南米':'Latin America','アジア太平洋':'Asia Pacific','欧州':'Europe',
               '新興国横断':'Emerging markets','世界横断':'Global'}


def frames(etfs):
    """Precompute the top groups and matched-cohort changes for each ETF session."""
    catalog=etfs['labels']
    last={}
    scopes={'country':('country_ja','country_ja'),'region':('region_ja','region_ja'),'sector':('sector_ja','sector'),
            'subsector':('segment_ja','segment'),'theme':('theme','theme'),'asset':('asset_ja','asset'),
            'manager':('issuer','issuer')}
    translations={'country':REGION_CODES,'region':ETF_REGIONS,'sector':INDUSTRIES,'asset':ASSETS}
    result=[]
    latest_funds=[]
    history={}
    for session in etfs['sessions'][-24:]:
        current={key:(value,obs[1]) for key,obs in session['funds'].items() if (value:=valid_flow(obs)) is not None}
        if not current:
            continue
        amounts=defaultdict(lambda:[0.,0.,0.,0.,0])
        funds=[]
        for key,(value,rate) in current.items():
            label=catalog[key]
            old=last.get(key,[None])[0]
            funds.append([key,label.get('name') or key,value,None if old is None else value-old,rate,label.get('ja'),
                          etfs.get('metrics',{}).get(key,{}).get('windows',{})])
            for dim,(j,e) in scopes.items():
                ja,en=label.get(j),label.get(e)
                if dim=='theme' and not en:
                    continue
                if dim=='theme':
                    ja=THEMES.get(en,label.get('segment_ja') or en)
                if dim=='subsector' and not en:
                    en=label.get('theme')
                if not ja and not en:
                    continue
                if dim in translations:
                    en=translations[dim].get(ja,en)
                if en:
                    en=en.replace('-',' ').capitalize() if dim in ('theme','subsector') else en
                row=amounts[dim,ja or en,en or ja]
                row[0]+=value
                row[1]+=max(value,0.)
                row[2]+=min(value,0.)
                if old is not None:
                    row[3]+=value-old
                    row[4]+=1
        groups = {dim:sorted(([ja,en,*row[:3],row[3] if row[4] else None,row[4]]
                      for (kind,ja,en),row in amounts.items() if dim==kind),key=lambda row:(-abs(row[2]),row[0]))
                  for dim in scopes}
        latest_funds=sorted(funds,key=lambda row:(-abs(row[2]),row[0]))
        sample=[row for row in sorted(funds,key=lambda row:row[2],reverse=True) if row[2]>0][:5]
        sample.extend([row for row in sorted(funds,key=lambda row:row[2]) if row[2]<0][:5])
        if session is not etfs['sessions'][-1]:
            for row in funds:
                row[6]={}
        preceding=[]
        end=date.fromisoformat(session['date'])
        for back in range(1,32):
            day=end-timedelta(days=back)
            if closed_at(day,'nyse'):
                preceding.append(history.get(day.isoformat(),{}))
            if len(preceding)==20:
                break
        outliers=[]
        for row in funds:
            sample_flow=[abs(known[row[0]][0]) for known in preceding if row[0] in known]
            if len(sample_flow)<10 or not (typical:=median(sample_flow)):
                continue
            multiple=abs(row[2])/typical
            if multiple>=4:
                outliers.append({'fund':row[:6],'multiple':multiple,'baseline':typical,'sample':len(sample_flow)})
        result.append({'date':session['date'],'source':session['source'],'published_at':session.get('published_at'),
                       'retrieved_at':session['retrieved_at'],'sample':len(funds),'net':fsum(value for value,_ in current.values()),
                       'gross_in':fsum(value for value,_ in current.values() if value>0),
                       'gross_out':fsum(value for value,_ in current.values() if value<0),
                       'groups':groups,'leaders':sample,'change':sorted((row for row in funds if row[3] is not None),
                                                                       key=lambda row:-abs(row[3]))[:5],
                       'anomalies':sorted(outliers,key=lambda item:-abs(item['fund'][2]))[:5],
                       'equity':etfs.get('lookthrough_network',{}).get(session['date'],[])})
        last=current
        history[session['date']]=current
    return result, latest_funds
