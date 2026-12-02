"""Build the fund directory from the public, licensed release ingredients."""
from collections import defaultdict
from math import isfinite
import json

from gcfi.etf_source import CREDIT, LICENSE
from gcfi.names import THEMES
from gcfi.taiwan import CREDIT as TAIWAN_SOURCES
from gcfi.tpex_flows import ASSETS as TPEX_ASSETS, WATCH as TPEX_NAMES
from gcfi.world_markets import ASSETS, ETF_REGIONS, INDUSTRIES, REGION_CODES

FILE = 'fund-directory.json'
PRICES = 'fund-directory-prices.json'
BROKERS = 'fund-directory-brokers.json'
HISTORY = 400
COUNTRIES = {'米国':'United States','カナダ':'Canada','メキシコ':'Mexico','ブラジル':'Brazil','日本':'Japan',
             '台湾':'Taiwan','韓国':'South Korea','中国':'China','インド':'India','豪州':'Australia'}
FIELDS = ('country','region','industry','subsector','asset','theme','manager')


def finite(value):
    return type(value) in (int, float) and isfinite(value)


def pack(days, values):
    indices = {day: i for i, day in enumerate(days)}
    eligible = {indices[day]:value for day,value in values.items() if day in indices and finite(value)}
    if not eligible:
        return []
    first, last = min(eligible), max(eligible)
    return [first,[eligible.get(i) for i in range(first,last+1)]]


def write(path, content):
    path.write_text(json.dumps(content,ensure_ascii=False,allow_nan=False,separators=(',',':')),encoding='utf-8')


def export_brokers(output, etfs):
    entries = etfs.get('brokers', {})
    fields = ('available','url','as_of','retrieved_at','status')
    write(output/BROKERS, {'as_of':etfs['sessions'][-1]['date'],
                           'brokers':{name:{key:entry.get(key) for key in fields} for name,entry in entries.items()}})


def export_prices(output, returns, as_of):
    """Export only ETFIQ's permitted calculated total-return index, with its attribution."""
    from gcfi.flow_price import session_dates

    price_as_of = max((max(feed['points']) for feed in returns.values() if feed['points']), default=None)
    end = max(filter(None, (price_as_of, as_of)), default=None)
    dates = session_dates(returns.get('SPY',{}).get('points',{}), end)[-HISTORY-1:] if end else []
    rows = {}
    for ticker, feed in returns.items():
        values = pack(dates,feed['points'])
        if values:
            rows[f'US:ETF:{ticker}']={'kind':'index','values':values,'source':feed['source'],'terms':LICENSE,
                                    'retrieved_at':feed.get('retrieved_at')}
    write(output/PRICES,{'as_of':as_of,'price_as_of':price_as_of,'dates':dates,'rows':rows})


def facets(meta):
    country, region, industry, sub, asset = (meta.get(key) for key in ('country_ja','region_ja','sector_ja','segment_ja','asset_ja'))
    theme, manager = meta.get('theme'),meta.get('issuer')
    segment = (theme if meta.get('segment_basis')=='提供元テーマ' else meta.get('segment')) or theme
    entries = ((country,COUNTRIES.get(country,country),REGION_CODES.get(country)),(region,ETF_REGIONS.get(region,region),None),
               (industry,INDUSTRIES.get(industry,industry),None),(sub,segment.replace('-',' ').title() if segment else sub,None),
               (asset,ASSETS.get(asset,asset),None),(THEMES.get(theme,sub or theme),theme.replace('-',' ').title() if theme else None,None),
               (manager,manager,None))
    return [([key or ja,ja,en or ja] if ja else None) for ja,en,key in entries]


def us_data(etfs, supplement, prices):
    sessions=etfs['sessions']
    end=sessions[-1]['date']
    dates=prices['dates'] or [item['date'] for item in sessions]
    by_code=defaultdict(dict)
    publications={}
    for edition in sessions:
        day=edition['date']
        publications[day]=[edition.get('published_at'),edition['retrieved_at'],edition['source']]
        for code,row in edition['funds'].items():
            by_code[code][day]=row
    assets=defaultdict(dict)
    for item in etfs.get('sec',{}).get('reported_assets',[]):
        code,day=item['ticker'],item['as_of']
        if day<=end and finite(item['net_assets_usd']) and item['net_assets_usd']>0:
            prior=assets[code].get(day)
            if not prior or prior[3]<item['accepted']:
                assets[code][day]=[day,item['net_assets_usd'],item['source'],item['accepted']]
    rows=[]
    for code,meta in etfs['labels'].items():
        profile=etfs.get('profiles',{}).get(code,{})
        long=supplement.get(code,{})
        historical={**dict(long.get('daily',[])),
                    **(dict(profile.get('daily',[])) if profile.get('daily_single_session') else {})}
        latest=by_code.get(code,{})
        flows={day:value for day,value in historical.items() if day not in latest}
        flows.update({day:row[0] for day,row in latest.items() if row[2]=='ok'})
        rates={day:row[1] for day,row in latest.items() if row[2]=='ok' and finite(row[0])}
        key=meta.get('instrument_id') or f'US:ETF:{code}'
        rows.append({'id':key,'ticker':code,'venue':'US','name':meta['name'],'ja':meta.get('ja'),
                     'facets':facets(meta),'flow':pack(dates,flows),'rate':pack(dates,rates),
                     'price':key in prices['rows'],'assets':sorted(assets[code].values()),
                     'profile_source':profile.get('source') or long.get('source')})
    return {'currency':'USD','dates':dates,'latest':end,'price_latest':prices.get('price_as_of') or end,
            'calendar':bool(prices['dates']),
            'state':etfs['source_state'],'publications':publications,'credit':CREDIT},rows


def taiwan_data(taiwan, world):
    estimates={row['instrument']:row for row in world['feeds'].get('existing',{}).get('series',[])
               if row['market']=='TW' and row['kind']=='etf_subscriptions'}
    venues,rows={},[]
    for market, snapshot in taiwan.get('markets',{}).items():
        if market not in ('twse','tpex') or not snapshot.get('date'):
            continue
        venue=market.upper()
        history=taiwan.get('archive',{}).get(market,{})
        reported=estimates if market=='tpex' else {}
        latest=snapshot['date']
        observed={p['observed_on'] for item in reported.values() for p in item['points'] if p['observed_on']<=latest}
        dates=sorted(observed | {day for day in history if day<=latest} | {latest})[-HISTORY:]
        provider,_,terms,source=TAIWAN_SOURCES[market]
        venues[venue]={'latest':latest,'dates':dates,'currency':'TWD','calendar':False,
                       'state':'stale' if snapshot.get('stale') else 'ok','flow_latest':max(observed,default=None),
                       'credit':provider,'publications':{}}
        nav_source=TAIWAN_SOURCES['nav'][3]
        for ticker,record in snapshot['rows'].items():
            if record.get('type')!='ETF':
                continue
            asset=TPEX_ASSETS.get(ticker)
            meta={'asset_ja':'株式' if asset=='equity' else '債券' if asset in ('government','corporate') else None}
            subs=reported.get(ticker,{})
            valid={p['observed_on']:p['value'] for p in subs.get('points',[]) if p['observed_on']<=latest}
            quotes={day:item['rows'][ticker][1] for day,item in history.items()
                    if day<=latest and ticker in item['rows']}
            quotes[latest]=record.get('close')
            nav=record.get('nav')
            nav=nav if nav and nav[0]<=latest and finite(nav[1]) and nav[1]>0 else None
            aum=[]
            if nav and nav[0]==latest and finite(record.get('units_observed')) and record['units_observed']>0:
                aum=[[latest,nav[1]*record['units_observed'],source,None]]
            rows.append({'id':f'{venue}:ETF:{ticker}','ticker':ticker,'venue':venue,'name':record['name'],
                         'ja':TPEX_NAMES.get(ticker) if market=='tpex' else None,'facets':facets(meta),
                         'flow':pack(dates,valid),'rate':[],'assets':aum,'derived_assets':bool(aum),
                         'profile_source':subs['points'][-1]['source_url'] if subs.get('points') else None,
                         'price':False,'quotes':pack(dates,quotes),'quote_source':source,'quote_terms':terms,
                         'nav':[nav[0],nav[1],nav_source] if nav else None})
    return venues,rows


def export(output, etfs, world):
    prices=json.loads((output/PRICES).read_bytes())
    history=json.loads((output/'flow-history.json').read_bytes())['history']
    taiwan=json.loads((output/'taiwan-market.json').read_bytes())
    us,rows=us_data(etfs,history,prices)
    local,regional=taiwan_data(taiwan,world)
    write(output/FILE,{'schema':1,'as_of':us['latest'],'venues':{'US':us,**local},'fields':FIELDS,'rows':rows+regional})
    export_brokers(output, etfs)


def verify(doc, prices, etfs, taiwan):
    latest=etfs['sessions'][-1]['date']
    expected={meta.get('instrument_id') or f'US:ETF:{code}' for code,meta in etfs['labels'].items()}
    venues={'TWSE','TPEX'}
    expected|={f'{market.upper()}:ETF:{code}' for market,frame in taiwan.get('markets',{}).items()
               if market.upper() in venues and frame.get('date') for code,row in frame['rows'].items() if row.get('type')=='ETF'}
    ids=[row['id'] for row in doc['rows']]
    if (doc['schema'],doc['as_of'],prices['as_of'])!=(1,latest,latest) or set(ids)!=expected or len(ids)!=len(expected):
        raise ValueError('Fund directory coverage or observation date mismatch')
    if prices['dates'] and prices['dates']!=doc['venues']['US']['dates']:
        raise ValueError('Fund directory calendars disagree')
    if prices.get('price_as_of') and (prices['price_as_of'] not in prices['dates']
            or doc['venues']['US'].get('price_latest')!=prices['price_as_of']):
        raise ValueError('Fund directory index observation date disagrees')
    current=etfs['sessions'][-1]['funds']
    for row in doc['rows']:
        dates=doc['venues'][row['venue']]['dates']
        if dates!=sorted(set(dates)) or len(row['facets'])!=len(FIELDS):
            raise ValueError('Invalid fund directory row')
        series=[row['flow'],row['rate'],row.get('quotes',[])]
        if row['price']:
            series.append(prices['rows'][row['id']]['values'])
        for data in filter(bool,series):
            first,values=data
            if first<0 or first+len(values)>len(dates) or any(x is not None and not finite(x) for x in values):
                raise ValueError('Invalid fund directory observations')
        if row['venue']=='US' and row['ticker'] in current:
            original=current[row['ticker']]
            index=dates.index(latest)
            def current_value(series):
                if series and 0<=index-series[0]<len(series[1]):
                    return series[1][index-series[0]]
                return None
            expected_values=tuple(original[:2]) if original[2]=='ok' else (None,None)
            if (current_value(row['flow']),current_value(row['rate']))!=expected_values:
                raise ValueError('Fund directory latest flow disagrees with ETFIQ snapshot')
