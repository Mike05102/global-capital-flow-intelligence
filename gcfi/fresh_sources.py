"""Independent ECB and U.S. Treasury observations with publication provenance."""
import csv
import io
import json
from datetime import date, datetime, timedelta, timezone
from hashlib import sha256
from xml.etree import ElementTree

from gcfi.data import download, number, utc_now

FILENAME='market-freshness.json'
ECB_DATA='https://www.ecb.europa.eu/stats/eurofxref/eurofxref-hist-90d.xml'
ECB_PAGE='https://www.ecb.europa.eu/stats/policy_and_exchange_rates/euro_reference_exchange_rates/html/index.en.html'
ECB_TERMS='https://www.ecb.europa.eu/stats/ecb_statistics/governance_and_quality_framework/html/usage_policy.en.html'
TREASURY_PAGE='https://home.treasury.gov/policy-issues/financing-the-government/interest-rate-statistics/'
TREASURY_CSV=('https://home.treasury.gov/resource-center/data-chart-center/interest-rates/'
              'daily-treasury-rates.csv/{year}/all?type=daily_treasury_yield_curve&field_tdr_date_value={year}&page&_format=csv')
TREASURY_TERMS='https://www.govinfo.gov/link/uscode/17/105'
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


def independent_sources(today):
    return {'ecb':(ECB_DATA,ECB_PAGE,ECB_TERMS,parse_ecb),
            'treasury':(TREASURY_CSV.format(year=today.year),TREASURY_PAGE,TREASURY_TERMS,parse_treasury)}


def observed_source(key,spec,today,saved=None):
    url,page,terms,parse=spec
    prior=saved or {}
    def identity(d):
        encoded=json.dumps(d,sort_keys=True,separators=(',',':'),allow_nan=False)
        return sha256(encoded.encode()).hexdigest()

    outcome='unavailable'
    observations=prior.get('rows',{})
    retrieved=prior.get('retrieved_at')
    try:
        payload,stamp,outcome=download(url,0,timeout=9,max_attempts=1,with_outcome=True)
        loaded=parse(payload,today)
        if observations and max(loaded)<max(observations):
            raise ValueError('Latest observation moved backwards')
        observations=observations | loaded
        retrieved=stamp
    except (OSError, ValueError, KeyError, TypeError, ElementTree.ParseError) as error:
        print(f'{key} release: {error}')
        outcome='stale' if observations else 'unavailable'
    observations={day:value for day,value in sorted(observations.items())[-90:]}
    latest=max(observations,default=None)
    version=identity(observations) if observations else None
    return {'source':url,'page':page,'terms':terms,'status':outcome,'date':latest,'published_at':None,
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
    return {key:observed_source(key,spec,today,previous.get(key)) for key,spec in independent_sources(today).items()}
