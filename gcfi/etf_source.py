"""Validate the licensed daily ETFIQ input before archival or release polling."""
from datetime import date, datetime
import json
import math
import re

from gcfi.starter import source_publication
from gcfi.data import download

ORIGIN = 'https://etfiq.com'
LICENSE = ORIGIN + '/license/'
METHOD = ORIGIN + '/methodology/flows'
ARCHIVE = ORIGIN + '/data/flows/daily/'
LIVE = ('https://mike05102.github.io/global-capital-flow-intelligence/'
        'etf-open.json')
CREDIT = {'name': 'ETFIQ', 'page': ORIGIN + '/flows/', 'license': LICENSE, 'method': METHOD}
TICKER = re.compile(r'[A-Z0-9][A-Z0-9.-]{0,11}')

COUNTRIES = {
    'EWJ': '日本', 'DXJ': '日本', 'FLJP': '日本', 'BBJP': '日本',
    'MCHI': '中国', 'FXI': '中国', 'KWEB': '中国', 'ASHR': '中国',
    'EWT': '台湾', 'FLTW': '台湾', 'INDA': 'インド', 'INDY': 'インド', 'FLIN': 'インド',
    'VGK': '欧州', 'IEV': '欧州', 'FEZ': 'ユーロ圏', 'EZU': 'ユーロ圏',
    'EEM': '新興国', 'IEMG': '新興国', 'VWO': '新興国', 'SPEM': '新興国',
    'SPY': '米国', 'VOO': '米国', 'IVV': '米国', 'VTI': '米国', 'RSP': '米国',
    'EWZ': 'ブラジル', 'EWW': 'メキシコ', 'EWY': '韓国', 'EWC': 'カナダ',
}
KNOWN_THEMES = {
    'XLF': 'finance', 'KBE': 'banks', 'KRE': 'banks', 'KIE': 'insurance',
    'XLU': 'utilities', 'VPU': 'utilities', 'XLE': 'energy', 'XOP': 'oil-gas',
    'XLB': 'materials', 'XLV': 'health', 'IHI': 'medical-devices',
    'BOTZ': 'robotics', 'ROBO': 'robotics', 'ITA': 'defense', 'PPA': 'defense',
    'GLD': 'gold', 'IAU': 'gold', 'SLV': 'silver', 'IBIT': 'bitcoin', 'FBTC': 'bitcoin',
    'ETHA': 'ether', 'TLT': 'treasury', 'IEF': 'treasury', 'HYG': 'high-yield',
    'LQD': 'investment-grade', 'BND': 'aggregate-bonds', 'AGG': 'aggregate-bonds',
}


def computed(doc):
    citation = doc.get('cite', {})
    if (citation.get('publisher'), citation.get('class'), citation.get('license')) != (
            'ETFIQ', 'ETFIQ-computed', LICENSE):
        raise ValueError('ETFIQ attribution or classification changed')


def finite(value):
    if type(value) not in (int, float) or not math.isfinite(value):
        return None
    return value


def catalogue(doc, today):
    computed(doc)
    dates={}
    for row in doc['editions']:
        day=row['date']
        url=ARCHIVE+day+'.json'
        if date.fromisoformat(day)>today or row['json']!=url or day in dates:
            raise ValueError('Invalid ETFIQ dated-edition catalogue')
        dates[day]=url
    if not dates or max(dates)!=doc['asOf']:
        raise ValueError('Missing latest dated ETFIQ edition')
    return dates


def daily_snapshot(doc, source, retrieved, today):
    computed(doc)
    day = date.fromisoformat(doc['asOf'])
    ts = datetime.fromisoformat(retrieved)
    if day > today or ts.tzinfo is None or doc.get('basis') != 'daily' or doc.get('window', {}).get('days') != 1:
        raise ValueError('Unexpected ETFIQ observation period')
    output, labels = {}, {}
    for raw in doc['funds']:
        ticker = raw['ticker']
        if not TICKER.fullmatch(ticker) or ticker in output or raw.get('basis') != 'daily':
            raise ValueError(f'Invalid or duplicate ETF ticker {ticker}')
        status = raw.get('status')
        flow, rate = finite(raw.get('flowUsd')), finite(raw.get('flowPctOfStartNetAssets'))
        reversal = finite(raw.get('roundTripUsd'))
        if raw.get('held') or status == 'held':
            status, flow, rate, reversal = 'held', None, None, None
        elif status == 'spans-sessions':
            status, flow, rate, reversal = 'multi', None, None, None
        elif status != 'ok' or flow is None:
            status, flow, rate, reversal = 'missing', None, None, None
        # Keep only fields ETFIQ identifies as its calculations or labels. In
        # particular do not store source NAV, holdings, or reported net assets.
        output[ticker] = [flow, rate, status, reversal]
        labels[ticker] = {
            'name': str(raw.get('name') or ticker)[:200],
            'issuer': str(raw.get('issuer') or '')[:100],
            'category': str(raw.get('category') or '')[:55],
            'theme': str(KNOWN_THEMES.get(ticker) or raw.get('theme') or '')[:55],
            'region': COUNTRIES.get(ticker),
        }
    if len(output) < 300:
        raise ValueError('Unexpected reduction in ETFIQ coverage')
    return {'date': day.isoformat(), 'first_seen': retrieved, 'retrieved_at': retrieved, 'source': source,
            'published_at':source_publication(doc,day.isoformat()),
            'funds': output}, labels


def published_editions(today, ttl=0):
    latest_url=ARCHIVE+'latest.json'
    selected=alias=None
    dates={}
    checks={}
    for key,url in (('latest',latest_url),('index',ARCHIVE)):
        try:
            body,received,outcome=download(url,ttl,timeout=10,max_attempts=1,with_outcome=True)
            doc=json.loads(body)
            if key=='latest':
                row,labels=daily_snapshot(doc,url,received,today)
                alias=selected=(row,labels,outcome)
            else:
                dates=catalogue(doc,today)
            checks[key]={'status':outcome,'date':doc['asOf']}
        except (OSError,ValueError,KeyError,TypeError) as error:
            print(f'ETFIQ {key}: {error}')
            checks[key]={'status':'unavailable','date':None}
    newest=max(dates,default=None)
    if newest and (not selected or newest>selected[0]['date']):
        try:
            body,received,outcome=download(dates[newest],ttl,timeout=10,max_attempts=1,with_outcome=True)
            row,labels=daily_snapshot(json.loads(body),dates[newest],received,today)
            if row['date']!=newest:
                raise ValueError('ETFIQ archive date disagrees with index')
            selected=(row,labels,outcome)
            checks['dated']={'status':outcome,'date':newest}
        except (OSError,ValueError,KeyError,TypeError) as error:
            print(f'ETFIQ dated edition {newest}: {error}')
            checks['newer_unread']=newest
    return selected,alias,dates,checks
