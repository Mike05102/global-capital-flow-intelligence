"""Public portfolio transactions and ETF measurements with separate scopes."""
import calendar
import csv
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
from io import BytesIO, StringIO, TextIOWrapper
import json
from math import fsum
import re
import xml.etree.ElementTree as xml
from zipfile import BadZipFile, ZipFile

from gcfi.data import MOF_LICENSE, MOF_RELEASE, TIC_RELEASE, download, number, utc_now
from gcfi.flow_dashboard import valid_flow
from gcfi.names import THEMES

FILE = 'world-markets.json'
PRIMARY = 'https://global-capital-flow-intelligence.pages.dev/'
ECB_AREAS = 'U2 DE FR IT ES NL BE AT PT FI GR IE LU SK SI HR LT LV EE CY MT BG'.split()
ECB_KEY = 'M.N.' + '+'.join(ECB_AREAS) + '.W1.S1.S1.T.L+A.FA.P.F._Z.EUR._T.M.N.ALL'
ECB_DATA = 'https://data-api.ecb.europa.eu/service/data/BPS/' + ECB_KEY + '?format=csvdata&lastNObservations=30'
ECB_PAGE = 'https://data.ecb.europa.eu/data/datasets/BPS'
ECB_TERMS = 'https://www.ecb.europa.eu/services/using-our-site/disclaimer/html/index.en.html'
IVF_AREAS = 'U2 DE FR IE LU NL AT ES IT FI BE'.split()
IVF_PAGE = 'https://data.ecb.europa.eu/data/datasets/IVF'
IVF_DATA = ('https://data-api.ecb.europa.eu/service/data/IVF/M+Q.' + '+'.join(IVF_AREAS)
            + '.N.T0+TE+10+20+50.L30.A.0.Z5.0000.Z01.E?format=csvdata&lastNObservations=20')
IVF_NAMES = {'T0':('投資ファンド全体','All investment funds'), 'TE':('ETF','Exchange-traded funds'),
             '10':('株式ファンド','Equity funds'), '20':('債券ファンド','Bond funds'), '50':('ヘッジファンド','Hedge funds')}
CA_DATA = 'https://www150.statcan.gc.ca/n1/tbl/csv/36100028-eng.zip'
CA_PAGE = 'https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3610002801'
CA_TERMS = 'https://www.statcan.gc.ca/en/terms-conditions/open-licence'
BR_API = 'https://api.bcb.gov.br/dados/serie/bcdata.sgs.{}/dados?formato=json&dataInicial=01%2F01%2F{}'
BR_TERMS = 'https://opendatacommons.org/licenses/odbl/1-0/'
BR_SERIES = {22924:('inbound','https://opendata.bcb.gov.br/dataset/22924-portfolio-investment---net-incurrence-of-liabilities---monthly---net'),
             22906:('outbound','https://opendata.bcb.gov.br/dataset/22906-portfolio-investment---net-acquisition-of-financial-assets---monthly---net')}
ABS_ORIGIN = 'https://www.abs.gov.au'
ABS_TOPIC = '/statistics/economy/international-trade/balance-payments-and-international-investment-position-australia/'
ABS_DATA = ABS_ORIGIN + ABS_TOPIC + 'latest-release'
ABS_TERMS = ABS_ORIGIN + '/about/copyright-and-intellectual-property'
WDI_SERIES = 'BX.PEF.TOTL.CD.WD'
WDI_PAGE = 'https://data.worldbank.org/indicator/' + WDI_SERIES
WDI_API = 'https://api.worldbank.org/v2/'
WDI_TERMS = 'https://creativecommons.org/licenses/by/4.0/'
REQUIRED = 'US JP CN HK TW KR IN SG GB DE FR CH CA AU BR AE SA IL QA'.split()


def period(month):
    year, month = map(int, month.split('-'))
    return date(year, month, calendar.monthrange(year, month)[1]).isoformat()


def point(end, value, retrieved, source, published=None):
    return {'observed_on': end, 'value': value, 'retrieved_at': retrieved,
            'published_on': published, 'published_at': None, 'source_url': source}


def series(market, kind, frequency, currency, direction, source, terms, points, **metadata):
    return {'market': market, 'kind': kind, 'frequency': frequency, 'currency': currency,
            'direction': direction, 'source': source, 'terms': terms, 'points': points, **metadata}


def ecb(body, retrieved, today):
    batches = defaultdict(dict)
    fixed = {'FREQ':'M', 'ADJUSTMENT':'N', 'COUNTERPART_AREA':'W1', 'REF_SECTOR':'S1', 'COUNTERPART_SECTOR':'S1',
             'FLOW_STOCK_ENTRY':'T', 'INT_ACC_ITEM':'FA', 'FUNCTIONAL_CAT':'P', 'INSTR_ASSET':'F',
             'UNIT_MEASURE':'EUR', 'UNIT_MULT':'6', 'CONF_STATUS':'F'}
    for row in csv.DictReader(StringIO(body.decode('utf-8-sig'))):
        if any(row.get(key) != expected for key, expected in fixed.items()):
            continue
        market, entry = row['REF_AREA'], row['ACCOUNTING_ENTRY']
        if market not in ECB_AREAS or entry not in ('A', 'L'):
            continue
        value = number(row['OBS_VALUE'])
        end = period(row['TIME_PERIOD'])
        key = market, entry
        if end in batches[key]:
            raise ValueError('Duplicate ECB observation')
        if end <= today.isoformat():
            batches[key][end] = point(end, round(value * 1_000_000) if value is not None else None,
                                      retrieved, ECB_PAGE + '/' + row['KEY'])
    return [series(market, 'portfolio', 'monthly', 'EUR', 'inbound' if entry=='L' else 'outbound',
                   'ECB', ECB_TERMS, [rows[end] for end in sorted(rows)], aggregate=market=='U2')
            for (market, entry), rows in batches.items() if any(row['value'] is not None for row in rows.values())]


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


def ecb_funds(body, retrieved, today):
    batches = defaultdict(dict)
    fixed = {'ADJUSTMENT':'N','IVF_ITEM':'L30','MATURITY_ORIG':'A','DATA_TYPE':'0','COUNT_AREA':'Z5',
             'BS_COUNT_SECTOR':'0000','CURRENCY_TRANS':'Z01','UNIT':'EUR','UNIT_MULT':'6','OBS_CONF':'F'}
    for row in csv.DictReader(StringIO(body.decode('utf-8-sig'))):
        if any(row.get(key)!=value for key,value in fixed.items()):
            continue
        area,frequency,category=row['REF_AREA'],row['FREQ'],row['IVF_REP_SECTOR']
        if area not in IVF_AREAS or frequency not in ('M','Q') or category not in IVF_NAMES:
            continue
        month=row['TIME_PERIOD']
        if frequency=='Q':
            year,quarter=month.split('-Q')
            month=f'{year}-{3*int(quarter):02d}'
        end=period(month)
        value=number(row['OBS_VALUE'])
        batch=batches[area,frequency,category]
        if end in batch:
            raise ValueError('Duplicate ECB fund issuance observation')
        if end<=today.isoformat():
            batch[end]=point(end,round(value*1e6) if value is not None else None,retrieved,IVF_PAGE+'/'+row['KEY'])
    out=[]
    for (area,frequency,category),observations in batches.items():
        if not any(row['value'] is not None for row in observations.values()):
            continue
        ja,en=IVF_NAMES[category]
        kind='etf_issuance' if category=='TE' else 'fund_issuance'
        out.append(series(area,kind,'monthly' if frequency=='M' else 'quarterly','EUR','net','ECB',ECB_TERMS,
                          [observations[end] for end in sorted(observations)],aggregate=area=='U2',
                          instrument=category,name_ja=ja,name_en=en,population='domicile',status='official'))
    return out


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


def australia(body, retrieved, today):
    listing = body.decode('utf-8')
    match = re.search(r'href="('+re.escape(ABS_TOPIC)+r'[a-z]{3}-[0-9]{4}/5302013\.xlsx)"',listing)
    if not match:
        raise ValueError('ABS financial-account workbook not found')
    source = ABS_ORIGIN + match[1]
    workbook, checked = download(source,86400*45,timeout=15,max_attempts=1)
    release = re.search(r'<time datetime="(\d{4}-\d{2}-\d{2}T[0-9:]+Z)"',listing)
    namespace = '{*}'
    def read_sheet(bundle, path):
        if bundle.getinfo(path).file_size > 16 * 1024 * 1024:
            raise ValueError('ABS workbook section exceeds the size limit')
        return xml.fromstring(bundle.read(path))

    with ZipFile(BytesIO(workbook)) as bundle:
        names=[''.join(node.itertext()) for node in read_sheet(bundle,'xl/sharedStrings.xml')]
        sheet=read_sheet(bundle,'xl/worksheets/sheet2.xml')
    cells={}
    for cell in sheet.findall('.//'+namespace+'c'):
        value=cell.findtext(namespace+'v')
        if value is not None:
            cells[cell.get('r')]=names[int(value)] if cell.get('t')=='s' else value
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


def collect_official(today, prior=None):
    prior=previous_feeds() if prior is None else prior

    def collect(key, source, parser, ttl):
        try:
            body, retrieved, outcome = download(source, ttl, timeout=22, max_attempts=1, with_outcome=True,
                                                stale_on_error=86400*14)
            if key == 'wdi':
                countries, _ = download(WDI_API+'country?format=json&per_page=500', 86400*14, timeout=15, max_attempts=1)
                rows = parser(body,countries,retrieved,today)
            else:
                rows = parser(body,retrieved,today)
            if not rows:
                raise ValueError('No eligible official series')
            return key, {'status':outcome,'series':rows}
        except (OSError, BadZipFile, ValueError, KeyError, TypeError, xml.ParseError, IndexError) as error:
            print(f'World markets {key}: {error}', flush=True)
            rows = prior.get(key,{}).get('series',[])
            return key, {'status':'stale' if rows else 'unavailable','series':rows}

    with ThreadPoolExecutor(max_workers=5) as pool:
        tasks = [pool.submit(collect,'ecb',ECB_DATA,ecb,43200), pool.submit(collect,'ca',CA_DATA,canada,43200),
                 pool.submit(collect,'abs',ABS_DATA,australia,43200),
                 pool.submit(collect,'ivf',IVF_DATA,ecb_funds,43200),
                 pool.submit(collect,'wdi',WDI_API+f'country/all/indicator/{WDI_SERIES}?format=json&date={today.year-6}%3A{today.year}&per_page=5000',wdi,86400*6)]
        for code in BR_SERIES:
            tasks.append(pool.submit(collect,f'bcb_{code}',BR_API.format(code,today.year-5),
                                     lambda body,stamp,day,code=code:brazil(body,stamp,day,code),43200))
        return dict(task.result() for task in tasks)


def archive(time_series):
    return [point(item['period_end'],item['net_flow'],item['retrieved_at'],item['source_url'],item.get('published_date'))
            for item in time_series[-78:]]


def existing(items, stage, priority):
    rows = []
    for key,direction in [('in-equity','inbound'),('out-equity','outbound')]:
        if key in items:
            rows.append(series('JP','portfolio_equity','weekly','JPY',direction,'Japan Ministry of Finance',MOF_LICENSE,
                               archive(items[key]['rows']), population='designated_reporters', page=MOF_RELEASE))
    for key,direction in [('tic-1-99996-total','inbound'),('tic-2-99996-total','outbound')]:
        item=items.get(key)
        if item and item['name']=='Grand Total':
            rows.append(series('US','long_term_portfolio','monthly','USD',direction,'U.S. Treasury TIC',TIC_RELEASE,
                               archive(item['rows'])))
    for data in json.loads((stage/'flow-context.json').read_bytes()).get('references',[]):
        if data.get('source','').startswith('https://fred.stlouisfed.org/series/BOGZ1FU'):
            points = [point(end,val,data['retrieved_at'],data['source']) for end,val in data['values'][-20:]]
            rows.append(series('US','fund_asset_transactions','quarterly', 'USD','net','Federal Reserve',
                               'https://www.federalreserve.gov/disclaimer.htm',points, instrument=data['id'],
                               name_ja=data['name'], status='archived' if data.get('archived') else 'official'))
    estimate = priority['tpex_estimate']
    for row in estimate['rows']:
        rows.append(series('TW','etf_subscriptions','daily','TWD','net','TPEx / SITCA',estimate['nav_terms'],
                           [point(estimate['date'],row['twd'],max(x for x in (estimate['nav_received_at'],
                            estimate['date_received_at'],estimate['prior_received_at']) if x),estimate['nav'])],
                           instrument=row['ticker'], status='estimated', method=estimate['method'],
                           sources=[estimate['quote'],estimate['archive'],estimate['nav']]))
    secondary = priority['exchange']
    for row in secondary['rows']:
        rows.append(series('TW','institutional_trades','daily','UNITS','net','Taipei Exchange',secondary['terms'],
                           [point(secondary['date'],row['units'],secondary['received_at'],secondary['source'])],
                           instrument=row['ticker'],status='archived' if secondary['archived'] else 'official'))
    return rows


def export(stage, today, items, priority):
    prior=previous_feeds()
    feeds = collect_official(today,prior)
    new = existing(items,stage,priority)
    feeds['existing'] = {'status':'integrated','series':merge_exchange_history(new,prior.get('existing',{}).get('series',[]))}
    markets = sorted(set(REQUIRED) | {row['market'] for f in feeds.values() for row in f['series'] if not row.get('aggregate')})
    public = {'schema':'gcfi-world-markets-v1','checked_at':utc_now(),'markets':markets,'feeds':feeds}
    (stage/FILE).write_text(json.dumps(public, ensure_ascii=False, allow_nan=False, separators=(',',':')))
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
        observations.update({point['observed_on']:point for point in row['points']})
        retained[key]={**row,'points':[observations[day] for day in sorted(observations)[-90:]]}
    return others+list(retained.values())


REGION_CODES = dict(zip(('米国','カナダ','メキシコ','ブラジル','日本','台湾','韓国','中国','インド'),
                        ('US','CA','MX','BR','JP','TW','KR','CN','IN'), strict=True))
INDUSTRIES = {'情報技術':'Technology','医療':'Health care','金融':'Financials','公益':'Utilities',
              'エネルギー':'Energy','資本財':'Industrials','素材':'Materials','不動産':'Real estate',
              '生活必需品':'Consumer staples','一般消費財':'Consumer discretionary','通信':'Communication services'}
ASSETS = {'株式':'Equity','債券':'Fixed income','商品':'Commodities','暗号資産':'Crypto assets','複合資産':'Allocation'}


def frames(etfs):
    """Precompute the top groups and matched-cohort changes for each ETF session."""
    catalog=etfs['labels']
    last={}
    scopes={'country':('country_ja','country_ja'),'sector':('sector_ja','sector'),
            'subsector':('segment_ja','segment'),'theme':('theme','theme'),'asset':('asset_ja','asset'),
            'manager':('issuer','issuer')}
    result=[]
    latest_funds=[]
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
                en = REGION_CODES.get(ja,en) if dim=='country' else INDUSTRIES.get(ja,en) if dim=='sector' else ASSETS.get(ja,en) if dim=='asset' else en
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
        result.append({'date':session['date'],'source':session['source'],'published_at':session.get('published_at'),
                       'retrieved_at':session['retrieved_at'],'sample':len(funds),'net':fsum(value for value,_ in current.values()),
                       'groups':groups,'leaders':sample,'change':sorted((row for row in funds if row[3] is not None),
                                                                       key=lambda row:-abs(row[3]))[:5],
                       'equity':etfs.get('lookthrough_network',{}).get(session['date'],[])})
        last=current
    return result, latest_funds
