"""Independent daily observations with publication provenance."""
from concurrent.futures import ThreadPoolExecutor
import csv
import io
import json
from datetime import date, datetime, timedelta, timezone
from hashlib import sha256
from urllib.parse import urlencode
from xml.etree import ElementTree
from zoneinfo import ZoneInfo

from gcfi.data import download, number, utc_now

FILENAME='market-freshness.json'
ECB_DATA='https://www.ecb.europa.eu/stats/eurofxref/eurofxref-hist-90d.xml'
ECB_PAGE='https://www.ecb.europa.eu/stats/policy_and_exchange_rates/euro_reference_exchange_rates/html/index.en.html'
ECB_TERMS='https://www.ecb.europa.eu/stats/ecb_statistics/governance_and_quality_framework/html/usage_policy.en.html'
TREASURY_PAGE=('https://home.treasury.gov/resource-center/data-chart-center/interest-rates/'
               'TextView?type=daily_treasury_yield_curve')
TREASURY_DATA='https://home.treasury.gov/api/rates/daily_treasury_yield_curve/current.json'
TREASURY_TERMS='https://www.govinfo.gov/link/uscode/17/105'
BCB_PAGE='https://opendata.bcb.gov.br/dataset/american-dollar-bid-and-offer-daily-rates'
BCB_TERMS='https://opendatacommons.org/licenses/odbl/1-0/'
BCB_DATA=('https://olinda.bcb.gov.br/olinda/service/PTAX/version/v1/odata/'
          'DollarRatePeriod(dataInicial=@dataInicial,dataFinalCotacao=@dataFinalCotacao)?')
ETHER_PAGE='https://cryptokeyhole.com/ethereum-price-history/'
ETHER_TERMS='https://creativecommons.org/licenses/by/4.0/'
ETHER_DATA='https://cryptokeyhole.com/api/v1/series?metric=eth.PriceUSD&interval=24h&limit=14'
ECB_CODES=('USD','JPY','GBP','CHF','CNY','KRW','CAD','AUD','INR')
YIELD_FIELDS=('3 Mo','2 Yr','5 Yr','10 Yr','30 Yr')


def parse_ecb(body,today):
    result={}
    cube='{http://www.ecb.int/vocabulary/2002-08-01/eurofxref}Cube'
    root=ElementTree.fromstring(body)
    if root.findtext('{http://www.gesmes.org/xml/2002-08-01}Sender/{http://www.gesmes.org/xml/2002-08-01}name')!='European Central Bank':
        raise ValueError('ECB source identification changed')
    for row in root.findall(f'{cube}/{cube}'):
        day=row.attrib['time']
        if date.fromisoformat(day)>today or day in result:
            raise ValueError('Duplicate or future ECB rate')
        rates={item.attrib['currency']:number(item.attrib['rate']) for item in row}
        if not all(rates.get(code,0) and rates[code]>0 for code in ('USD','JPY')):
            continue
        result[day]={code:rates[code] for code in ECB_CODES if rates.get(code) and rates[code]>0}
    if len(result)<20:
        raise ValueError('Incomplete ECB reference-rate series')
    return result


def parse_treasury(body,today):
    rows=csv.DictReader(io.StringIO(body.decode('utf-8-sig')))
    if not set(('Date',*YIELD_FIELDS)).issubset(rows.fieldnames or ()):
        raise ValueError('Unexpected Treasury yield-curve header')
    result={}
    for row in rows:
        day=datetime.strptime(row['Date'],'%m/%d/%Y').date()
        if day>today or day.isoformat() in result:
            raise ValueError('Duplicate or future Treasury yield')
        values={key:val for key in YIELD_FIELDS if (val:=number(row[key])) is not None}
        if '10 Yr' in values:
            result[day.isoformat()]=values
    if not result:
        raise ValueError('Missing Treasury close')
    return result


def parse_treasury_current(body,today):
    doc=json.loads(body)
    if doc.get('complete') is not True or doc.get('rate_type')!='par_yield_curve':
        raise ValueError('Incomplete Treasury release')
    day=doc['effective_date']
    published=datetime.fromisoformat(doc['published_at'])
    if (published.tzinfo is None or not date.fromisoformat(day)<=published.date()<=today
            or datetime.strptime(doc['current']['Date'],'%m/%d/%Y').date().isoformat()!=day):
        raise ValueError('Treasury effective date or publication time disagrees')
    values={key:val for key in YIELD_FIELDS if (val:=number(doc['current'].get(key))) is not None}
    if '10 Yr' not in values:
        raise ValueError('Missing 10-year U.S. Treasury yield')
    return {day:values}, published.isoformat()


def parse_ptax(body,today):
    document=json.loads(body,parse_float=str,parse_int=str)
    if not document.get('@odata.context','').endswith('#_DollarRatePeriod'):
        raise ValueError('Unexpected Banco Central do Brasil series')
    result={}
    for row in document['value']:
        quote=datetime.fromisoformat(row['dataHoraCotacao']).replace(tzinfo=ZoneInfo('America/Sao_Paulo'))
        day=quote.date().isoformat()
        bid,ask=number(row['cotacaoCompra']),number(row['cotacaoVenda'])
        if day in result or quote.date()>today or not bid or not ask or not 0<bid<=ask:
            raise ValueError('Invalid PTAX end-of-day rates')
        result[day]={'bid':bid,'ask':ask,'quoted_at':quote.isoformat()}
    if not result:
        raise ValueError('Missing PTAX end-of-day rates')
    return result


def parse_ether(body,today):
    document=json.loads(body)
    metric=document['metric']
    method=metric['method']
    if (document['interval']!='24h' or metric['id']!='eth.PriceUSD' or metric['unit']!='USD/ETH'
            or method['sourceName']!='CryptoKeyhole price index'
            or method['timestampConvention']!='utc_period_start_exclusive_end'):
        raise ValueError('Unverified Ether price index')
    result={}
    for point in document['points']:
        stamp=point['t']
        if type(stamp) is not int or stamp%86400:
            raise ValueError('Invalid Ether 24h timestamp')
        day=datetime.fromtimestamp(stamp,timezone.utc).date()
        # The observation date is the UTC candle's starting date. A date on or
        # after today's UTC calendar date has yet to finish.
        if point.get('finality')!='final' or day>=today or today-day>timedelta(days=14):
            continue
        value=number(point['v'])
        if not value or value<=0 or day.isoformat() in result:
            raise ValueError('Invalid final Ether price')
        result[day.isoformat()]={'USD':value}
    if not result:
        raise ValueError('No completed UTC day in the Ether index')
    return result


def independent_sources(today):
    args=urlencode({'@dataInicial':(today-timedelta(days=12)).strftime("'%m-%d-%Y'"),
                    '@dataFinalCotacao':today.strftime("'%m-%d-%Y'"),'$format':'json'},safe="@'$")
    return {'ecb':(ECB_DATA,ECB_PAGE,ECB_TERMS,parse_ecb),
            'treasury':(TREASURY_DATA,TREASURY_PAGE,TREASURY_TERMS,parse_treasury_current),
            'bcb-ptax':(BCB_DATA+args,BCB_PAGE,BCB_TERMS,parse_ptax),
            'ether-index':(ETHER_DATA,ETHER_PAGE,ETHER_TERMS,parse_ether)}


def observed_source(key,spec,today,saved=None):
    url,page,terms,parse=spec
    prior=saved or {}
    def identity(d):
        encoded=json.dumps(d,sort_keys=True,separators=(',',':'),allow_nan=False)
        return sha256(encoded.encode()).hexdigest()

    outcome='unavailable'
    observations=prior.get('rows',{})
    retrieved=prior.get('retrieved_at')
    released=prior.get('published_at')
    try:
        payload,stamp,outcome=download(url,0,timeout=9,max_attempts=1,with_outcome=True)
        loaded=parse(payload,today)
        published=None
        if isinstance(loaded,tuple):
            loaded,published=loaded
        if published and datetime.fromisoformat(published)>datetime.fromisoformat(stamp):
            raise ValueError('Publication time is later than retrieval')
        if observations and max(loaded)<max(observations):
            raise ValueError('Latest observation moved backwards')
        observations=observations | loaded
        retrieved=stamp
        released=published
    except (OSError, ValueError, KeyError, TypeError, ElementTree.ParseError) as error:
        print(f'{key} release: {error}')
        outcome='stale' if observations else 'unavailable'
    observations={day:value for day,value in sorted(observations.items())[-90:]}
    latest=max(observations,default=None)
    version=identity(observations) if observations else None
    return {'source':url,'page':page,'terms':terms,'status':outcome,'date':latest,'published_at':released,
            'retrieved_at':retrieved,'checked_at':utc_now(),'rows':observations,'signature':version}


def currency_reference(day,ecb,fed):
    observed=[(date.fromisoformat(d),v) for d,v in fed.items() if d<=day and v>0]
    market_day=date.fromisoformat(day)
    european=[(date.fromisoformat(d),r) for d,r in ecb.items() if d<=day]
    fed_day,fed_value=max(observed,default=(date.min,None))
    ecb_day,rates=max(european,default=(date.min,None))
    # On an equal date prefer the directly quoted pair. ECB ratios are timeshifted reference rates.
    if ecb_day>fed_day and market_day-ecb_day<=timedelta(days=7):
        return {'date':ecb_day.isoformat(),'rate':rates['JPY']/rates['USD'],'kind':'ecb'}
    if fed_value and market_day-fed_day<=timedelta(days=7):
        return {'date':fed_day.isoformat(),'rate':fed_value,'kind':'fred'}
    return None


def independent(today,previous):
    with ThreadPoolExecutor(max_workers=4) as pool:
        jobs={key:pool.submit(observed_source,key,spec,today,previous.get(key))
              for key,spec in independent_sources(today).items()}
        return {key:job.result() for key,job in jobs.items()}
