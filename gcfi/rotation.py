"""Source-separated regional transactions and changes in fund subscriptions."""
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from math import fsum
import re
from subprocess import run, SubprocessError
from tempfile import NamedTemporaryFile

from gcfi.data import MOF_LICENSE, TIC_RELEASE, TIC_TERMS, download, number
from gcfi.distribution import SOURCES
from gcfi.flow_dashboard import aum_range, valid_flow
from gcfi.market_calendar import closed_at
from gcfi.tpex_flows import ASSETS as TPEX_ASSETS

FILE = 'flow-rotation.json'
REPLAY = 'flow-replay.json'
MOF = 'https://www.mof.go.jp/policy/international_policy/reference/balance_of_payments/preliminary/bppi{}.pdf'
JP_COUNTRIES = {'中華人民共和国':'CN','香港':'HK','台湾':'TW','大韓民国':'KR','シンガポール':'SG','インド':'IN',
                'アメリカ合衆国':'US','カナダ':'CA','メキシコ':'MX','ブラジル':'BR','オーストラリア':'AU',
                'ニュージーランド':'NZ','ドイツ':'DE','英国':'GB','フランス':'FR','オランダ':'NL','イタリア':'IT',
                'ベルギー':'BE','ルクセンブルク':'LU','スイス':'CH','スウェーデン':'SE','スペイン':'ES',
                'アイルランド':'IE','オーストリア':'AT','サウジアラビア':'SA','アラブ首長国連邦':'AE'}
JP_REGIONS = {'アジア':'asia','北米':'north-america','中南米':'latin-america','大洋州':'oceania',
              '欧州':'europe','中東':'middle-east','アフリカ':'africa'}
EN_PARTNERS = {'P.R.China':'CN','Hong Kong':'HK','Taiwan':'TW','R.Korea':'KR','Singapore':'SG','India':'IN',
               'U.S.A.':'US','Canada':'CA','Mexico':'MX','Brazil':'BR','Australia':'AU','New Zealand':'NZ',
               'Germany':'DE','U.K.':'GB','France':'FR','Netherlands':'NL','Italy':'IT','Belgium':'BE',
               'Luxembourg':'LU','Switzerland':'CH','Sweden':'SE','Spain':'ES','Ireland':'IE','Austria':'AT',
               'Saudi Arabia':'SA','U.A.E.':'AE','Asia':'asia','North America':'north-america',
               'Central and South America':'latin-america','Oceania':'oceania','Europe':'europe',
               'Middle East':'middle-east','Africa':'africa'}
PDF_GLYPHS = str.maketrans('㻜㻝㻞㻟㻠㻡㻢㻣㻤㻥㻘䠉䇷㻌', '0123456789,-― ')
ASSETS = {
    'equity':('株式','Equities'),'government':('国債','Government bonds'),'corporate':('社債','Corporate bonds'),
    'other_bonds':('その他の債券ETF','Other bond ETFs'),'gold':('金','Gold'),'commodities':('金以外の商品','Other commodities'),
    'crypto':('暗号資産','Crypto assets'),'reit':('不動産・REIT','Real estate & REITs'),'mixed':('複合資産','Multi-asset'),
    'mmf':('MMF（短期運用ファンド）','Money market funds'),'all':('投資ファンド全体','All investment funds'),
}
MMF_CLASSES = {'government':('政府系MMF','Government MMFs'),'prime':('プライムMMF','Prime MMFs'),
               'exempt':('非課税MMF','Tax-exempt MMFs')}


def parse_japan(body, day, retrieved, source):
    if date.fromisoformat(day).strftime('%B %Y') not in body:
        raise ValueError('Japanese partner table date disagrees with the release')
    values = []
    known = JP_COUNTRIES | JP_REGIONS
    partner_suffix=re.compile(r'(?<=[0-9―—–])\s+('+'|'.join(re.escape(name) for name in EN_PARTNERS)+r')\s*$')
    for page in body.split('\f'):
        direction = ('outbound' if 'Portfolio Investment Assets, Country Breakdown' in page else
                     'inbound' if 'Portfolio Investment Liabilities, Country Breakdown' in page else None)
        if not direction or 'Country Breakdown of Sovereign Bonds' in page or not any(
            unit in page for unit in ('(100 million yen)','㻔㻝㻜㻜㻌㼙㼕㼘㼘㼕㼛㼚㻌㼥㼑㼚㻕')
        ):
            continue
        for line in page.splitlines():
            match = re.match(r'^\s*('+'|'.join(known)+r')\s{2,}(.*)', line)
            if match:
                partner=known[match[1]]
                raw=match[2]
            elif english:=partner_suffix.search(decoded:=line.translate(PDF_GLYPHS)):
                partner=EN_PARTNERS[english[1]]
                raw=decoded[:english.start()]
            else:
                continue
            tokens = re.findall(r'[－−-]\s*[\d,]+|[\d,]+|[―—–]+',raw)
            if len(tokens)!=12:
                continue
            amount=number(tokens[2].replace(' ',''))
            if amount is None:
                continue
            values.append({'market':'JP','counterparty':partner,'direction':direction,
                           'granularity':'region' if partner in JP_REGIONS.values() else 'country',
                           'value':round(amount*1e8),'observed_on':day,'source_url':source,'retrieved_at':retrieved})
    keys={(row['counterparty'],row['direction']) for row in values}
    if len(values)!=len(keys) or len(keys)<12 or {row['direction'] for row in values}!={'inbound','outbound'}:
        raise ValueError('Incomplete or ambiguous Japanese partner statistics')
    return values


def japan_routes(markets):
    observed=[p['observed_on'] for row in markets['feeds'].get('jp_bop',{}).get('series',[])
              if row['frequency']=='monthly' and row['kind']=='portfolio' for p in row['points'] if p['value'] is not None]
    def collect(day):
        source=MOF.format(day[:7].replace('-',''))
        try:
            data,retrieved=download(source,43200,timeout=12,max_attempts=1,stale_on_error=86400*30)
            with NamedTemporaryFile(suffix='.pdf') as file:
                file.write(data)
                file.flush()
                result=run(['pdftotext','-f','5','-l','6','-layout',file.name,'-'],capture_output=True,check=True,timeout=12)
            return parse_japan(result.stdout.decode(),day,retrieved,source)
        except (OSError,ValueError,SubprocessError) as error:
            print(f'MOF partner statistics {day}: {error}', flush=True)
            return []
    with ThreadPoolExecutor(max_workers=3) as pool:
        return [row for rows in pool.map(collect,sorted(set(observed),reverse=True)[:8]) for row in rows]


def route_frame(records, code, frequency, currency, source, origin, terms, granularity, *, view='routes'):
    if not records:
        return None
    editions=defaultdict(list)
    previous={}
    for item in sorted(records,key=lambda row:row['observed_on']):
        value=item['value']
        if value is None:
            continue
        day,partner=item['observed_on'],item['counterparty']
        a,b=(item['market'],partner) if item['direction']=='outbound' else (partner,item['market'])
        start,end=(a,b) if value>=0 or view!='routes' else (b,a)
        key=partner,item['direction']
        prior=previous.get(key)
        editions[day].append({**item,'from':start,'to':end,'source_from':a,'source_to':b,
                              'previous':prior['value'] if prior else None,'previous_day':prior['observed_on'] if prior else None})
        previous[key]=item
    if not editions:
        return None
    days=sorted(editions)[-18:]
    history=[{'day':day,'rows':sorted(editions[day],key=lambda row:-abs(row['value']))} for day in days]
    return {'key':code,'measure':'portfolio','frequency':frequency,'currency':currency,'day':days[-1],
            'source':source,'url':origin,'terms':terms,'type':'official','view':view,'granularity':granularity,
            'rows':history[-1]['rows'],'history':history[:-1]}


def regional(markets, japanese):
    ca=markets['feeds'].get('ca_q',{})
    canada=[{'market':'CA','counterparty':row['counterparty'],'direction':row['direction'],**p} for row in ca.get('series',[])
            if row['kind']=='portfolio_partner' for p in row['points'][-18:] if p['value'] is not None]
    frames=[route_frame([row for row in japanese if row['granularity']==level],f'jp-{level}','monthly','JPY',
                        'MOF / Bank of Japan','https://www.mof.go.jp/english/policy/international_policy/reference/balance_of_payments/release_period.htm',
                        MOF_LICENSE,level) for level in ('region','country')]
    frames.append(route_frame(canada,'ca-country','quarterly','CAD','Statistics Canada',
                              'https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3610047201',
                              'https://www.statcan.gc.ca/en/terms-conditions/open-licence','country'))
    tic=[{'market':'US','counterparty':row['counterparty'],'direction':row['direction'],**p}
         for row in markets['feeds'].get('existing',{}).get('series',[]) if row.get('population')=='tic_slt'
         for p in row['points'][-18:]]
    if tic:
        frames.append(route_frame(tic,'tic-us','monthly','USD','U.S. Treasury TIC',TIC_RELEASE,TIC_TERMS,'country'))
        for view,field in [('positions','holding_value'),('valuation','valuation_change')]:
            for direction in ('inbound','outbound'):
                records=[{**item,'value':item[field]} for item in tic if item['direction']==direction and item.get(field) is not None]
                frame=route_frame(records,f'tic-{view}-{direction}','monthly','USD','U.S. Treasury TIC',TIC_RELEASE,TIC_TERMS,'country',view=view)
                if frame:
                    frame['measure']=view
                    frames.append(frame)
    euro_feed=markets['feeds'].get('ecb_partners',{}).get('series',[])
    if euro_feed:
        first=euro_feed[0]
        rows=[{'market':'U2','counterparty':item['counterparty'],'direction':item['direction'],**p}
              for item in euro_feed for p in item['points'][-18:]]
        source='https://data.ecb.europa.eu/data/datasets/BPS'
        frames.append(route_frame(rows,'ecb-ea','quarterly','EUR',first['source'],source,first['terms'],'country'))
        for direction in ('inbound','outbound'):
            holdings=[{**p,'value':p['holding_value'],'source_url':p.get('holding_source_url',source)}
                      for p in rows if p['direction']==direction and 'holding_value' in p]
            frame=route_frame(holdings,'ecb-positions-'+direction,'quarterly','EUR',first['source'],source,first['terms'],'country',view='positions')
            if frame:
                frame['measure']='positions'
                frames.append(frame)
    configs=[('portfolio',freq,'portfolio') for freq in ('weekly','monthly','quarterly')]
    configs.extend([('fund_issuance','monthly','fund'),('etf_issuance','monthly','etf')])
    for kind,freq,measure in configs:
        rows=[]
        seen=set()
        for key,feed in sorted(markets['feeds'].items(),key=lambda item:item[0]=='oecd'):
            for row in feed['series']:
                expected={'portfolio_equity','portfolio_debt'} if freq=='weekly' else {kind}
                if row['kind'] not in expected or row['frequency']!=freq or row.get('aggregate'):
                    continue
                if kind in ('fund_issuance','etf_issuance') and row.get('instrument') not in ('T0','TE'):
                    continue
                last=next((p for p in reversed(row['points']) if p['value'] is not None),None)
                identity=(row['market'],row['direction'],row['kind'],row.get('instrument'))
                if last and identity not in seen:
                    seen.add(identity)
                    rows.append({**last,'market':row['market'],'direction':row['direction'],'kind':row['kind'],
                                 'currency':row['currency'],'instrument':row.get('name_en'),
                                 'name_ja':row.get('name_ja'),'stale':feed['status']=='stale','source':row['source']})
        if rows:
            rows.sort(key=lambda row:(row['observed_on'],row['market']),reverse=True)
            frames.append({'key':f'{measure}-{freq}','measure':measure,'frequency':freq,'view':'unlinked',
                           'type':'official','day':max(row['observed_on'] for row in rows),'rows':rows})
    return [frame for frame in frames if frame and frame['rows']]


def classification(label):
    asset,theme,segment=label.get('asset'),label.get('theme') or '',label.get('segment') or ''
    if asset=='equity':
        return 'reit' if label.get('sector')=='不動産' or theme in ('reit','real-estate') else 'equity'
    if asset=='bonds':
        if segment.startswith(('government','treasury')) or theme=='treasury':
            return 'government'
        if segment.startswith('corporate'):
            return 'corporate'
        return 'other_bonds'
    if asset=='commodities':
        return 'gold' if theme=='gold' else 'commodities'
    return {'crypto':'crypto','allocation':'mixed','multi-asset':'mixed'}.get(asset)


def row(asset, value, change, names=ASSETS, **extra):
    ja,en=names[asset]
    return {'key':asset,'ja':ja,'en':en,'value':value,'change':change,**extra}


def etf_period(etfs, size):
    sessions=etfs['sessions']
    if len(sessions)<size:
        return None
    latest=date.fromisoformat(sessions[-1]['date'])
    calendar_days=[]
    cursor=latest
    while len(calendar_days)<2*size and (latest-cursor).days<44:
        if closed_at(cursor,'nyse'):
            calendar_days.append(cursor.isoformat())
        cursor-=timedelta(days=1)
    required=list(reversed(calendar_days[:size]))
    previous=list(reversed(calendar_days[size:2*size]))
    editions={r['date']:r['funds'] for r in sessions}
    if len(required)!=size or any(day not in editions for day in required):
        return None
    by_group=defaultdict(list)
    matched=defaultdict(list)
    denominators=defaultdict(list)
    for ticker,label in etfs['labels'].items():
        key=classification(label)
        if key is None:
            continue
        latest_flows=[valid_flow(editions[day][ticker]) if ticker in editions[day] else None for day in required]
        if None in latest_flows:
            continue
        value=fsum(latest_flows)
        by_group[key].append(value)
        base=aum_range(editions[required[0]][ticker])
        if base:
            denominators[key].append((value,base[0]))
        earlier=[valid_flow(editions[day][ticker]) if day in editions and ticker in editions[day] else None for day in previous]
        if len(earlier)==size and None not in earlier:
            matched[key].append(value-fsum(earlier))
    result=[]
    for asset,value in by_group.items():
        bases=denominators[asset]
        rate=fsum(v for v,_ in bases)/fsum(a for _,a in bases) if bases else None
        result.append(row(asset,fsum(value),fsum(matched[asset]) if matched[asset] else None,sample=len(value),
                          matched=len(matched[asset]),rate=rate,rate_sample=len(bases),cumulative=fsum(value)))
    return {'key':'etf-day' if size==1 else 'etf-week','area':'US','frequency':'daily' if size==1 else 'weekly',
            'day':required[-1],'start':required[0],'currency':'USD','type':'estimated','source':'ETFIQ',
            'url':SOURCES['method'],'terms':SOURCES['license'],'rows':sorted(result,key=lambda a:-abs(a['value']))}


def official_asset_frame(code, area, source, candidates, names=ASSETS, balances=None):
    candidates={key:r for key,r in candidates.items() if any(p['value'] is not None for p in r['points'])}
    if not candidates:
        return None
    dates=[{p['observed_on'] for p in r['points'] if p['value'] is not None} for r in candidates.values()]
    common=set.intersection(*dates)
    if not common:
        return None
    balance_index={key:{p['observed_on']:p['value'] for p in item['points']} for key,item in (balances or {}).items()}
    history=[]
    for day in sorted(common)[-18:]:
        rows=[]
        for key,item in candidates.items():
            points=item['points']
            i=next(i for i,p in enumerate(points) if p['observed_on']==day)
            current=points[i]
            previous=points[i-1] if i else None
            diff=current['value']-previous['value'] if previous and previous['value'] is not None else None
            base=balance_index.get(key,{}).get(previous['observed_on']) if previous else None
            rows.append(row(key,current['value'],diff,names,rate=current['value']/base if base and base>0 else None,
                            cumulative=current['value']))
        history.append({'day':day,'start':day[:7]+'-01','rows':sorted(rows,key=lambda a:-abs(a['value']))})
    first=next(iter(candidates.values()))
    return {'key':code,'area':area,'frequency':first['frequency'],'currency':first['currency'],
            'type':'official','source':source,'url':first['points'][-1]['source_url'],'terms':first['terms'],
            **history[-1],'history':history[:-1]}


def historical_etf(etfs, window):
    latest=etf_period(etfs,window)
    if not latest:
        return None
    history=[]
    for n in range(len(etfs['sessions'])-window,max(0,len(etfs['sessions'])-18),-window):
        past=etf_period({**etfs,'sessions':etfs['sessions'][:n]},window)
        if past:
            history.append({key:past[key] for key in ('day','start','rows')})
    latest['history']=list(reversed(history))
    return latest


def taiwan_etf(feed):
    estimates=[item for item in feed.get('series',[]) if item['kind']=='etf_subscriptions'
               and item['market']=='TW' and item['instrument'] in TPEX_ASSETS]
    if not estimates:
        return None
    candidates={p['observed_on'] for item in estimates for p in item['points'] if p['value'] is not None}
    if not candidates:
        return None
    first=estimates[0]
    prior={}
    history=[]
    for day in sorted(candidates)[-18:]:
        daily=defaultdict(dict)
        for item in estimates:
            for p in item['points']:
                if p['observed_on']==day and p['value'] is not None:
                    daily[TPEX_ASSETS[item['instrument']]][item['instrument']]=p['value']
        rows=[]
        for asset,current in daily.items():
            previous=prior.get(asset,{})
            matched=[current[key]-previous[key] for key in current.keys() & previous.keys()]
            value=fsum(current.values())
            rows.append(row(asset,value,fsum(matched) if matched else None,cumulative=value,
                            sample=len(current),matched=len(matched)))
        history.append({'day':day,'rows':sorted(rows,key=lambda item:-abs(item['value']))})
        prior=daily
    market_day=max((p['observed_on'] for s in feed.get('series',[]) if s['market']=='TW' and s['kind']=='institutional_trades'
                    for p in s['points']),default=None)
    return {'key':'tw-etf','area':'TW','frequency':'daily','currency':'TWD','type':'estimated',
            'market_day':market_day,'source':first['source'],
            'url':first['points'][-1]['source_url'],'terms':first['terms'],**history[-1],'history':history[:-1]}


def assets(markets, etfs):
    feeds=markets['feeds']
    jp={key:next((r for r in feeds.get('jp_bop',{}).get('series',[]) if r['frequency']=='monthly'
                  and r['direction']=='inbound' and r['kind']==kind),None)
        for key,kind in [('equity','portfolio_equity'),('other_bonds','portfolio_debt')]}
    europe={key:r for r in feeds.get('ivf',{}).get('series',[]) if r['market']=='U2' and r['frequency']=='monthly'
            and (key:={'10':'equity','20':'other_bonds'}.get(r.get('instrument')))}
    mmf={r['instrument']:r for r in feeds.get('existing',{}).get('series',[]) if r['kind']=='mmf_flow'
         and r['instrument'] in MMF_CLASSES}
    balances={r['instrument']:r for r in feeds.get('existing',{}).get('series',[]) if r['kind']=='mmf_assets'
              and r['instrument'] in MMF_CLASSES}
    official_names=ASSETS|{'other_bonds':('債券','Bonds')}
    return [frame for frame in [historical_etf(etfs,1),historical_etf(etfs,5),taiwan_etf(feeds.get('existing',{})),
                                official_asset_frame('jp-bop','JP','MOF / Bank of Japan',{k:v for k,v in jp.items() if v},official_names),
                                official_asset_frame('eu-funds','U2','ECB',europe,official_names),
                                official_asset_frame('us-mmf','US','SEC Form N-MFP',mmf,MMF_CLASSES,balances)]
            if frame and frame['rows']]


def document(etfs, markets, japanese=None):
    return {'schema':'gcfi-flow-rotation-v1','etf_date':etfs['sessions'][-1]['date'],
            'regional':regional(markets,japan_routes(markets) if japanese is None else japanese),
            'assets':assets(markets,etfs)}


def verify(board, edition, replay=None):
    if board.get('schema')!='gcfi-flow-rotation-v1' or board.get('etf_date')!=edition or not board.get('leaders'):
        raise ValueError('Invalid flow overview edition')
    if not any(frame['view']=='routes' and frame['rows'] for frame in board['regional']):
        raise ValueError('No verifiable period with reported counterparties')
    replay=replay or {}
    for frame in (*board['regional'],*board['assets']):
        editions=[*replay.get(frame['key'],frame.get('history',[])),frame]
        if [p['day'] for p in editions]!=sorted({p['day'] for p in editions}):
            raise ValueError('Unordered flow replay')
        if 'view' not in frame:
            continue
        for historical in editions:
            for row in historical['rows']:
                if frame['view'] in ('routes','positions','valuation'):
                    reported=(row['market'],row['counterparty']) if row['direction']=='outbound' else (row['counterparty'],row['market'])
                    expected=reported if row['value']>=0 or frame['view']!='routes' else reported[::-1]
                    if (row['from'],row['to'])!=expected or row['observed_on']!=historical['day'] or not row['source_url'].startswith('https://'):
                        raise ValueError('Unverified regional observation')
                elif 'from' in row or 'to' in row:
                    raise ValueError('A single-market observation was assigned a route')
    if not any(len(frame['rows'])>=6 and frame['key'] in ('etf-day','etf-week') for frame in board['assets']):
        raise ValueError('Fewer than six observed asset classes')
