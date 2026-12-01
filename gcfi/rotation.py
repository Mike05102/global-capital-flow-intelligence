"""Source-separated regional transactions and changes in fund subscriptions."""
from collections import defaultdict
from datetime import date, timedelta
from math import fsum
import re
from subprocess import run, SubprocessError
from tempfile import NamedTemporaryFile

from gcfi.data import MOF_LICENSE, download, number
from gcfi.distribution import SOURCES
from gcfi.flow_dashboard import valid_flow
from gcfi.market_calendar import closed_at

FILE = 'flow-rotation.json'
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
    rows=[]
    for day in sorted(set(observed),reverse=True)[:2]:
        source=MOF.format(day[:7].replace('-',''))
        try:
            data,retrieved=download(source,43200,timeout=12,max_attempts=1,stale_on_error=86400*30)
            with NamedTemporaryFile(suffix='.pdf') as file:
                file.write(data)
                file.flush()
                result=run(['pdftotext','-f','5','-l','6','-layout',file.name,'-'],capture_output=True,check=True,timeout=12)
            rows.extend(parse_japan(result.stdout.decode(),day,retrieved,source))
        except (OSError,ValueError,SubprocessError) as error:
            print(f'MOF partner statistics {day}: {error}', flush=True)
    return rows


def route_frame(records, code, frequency, currency, source, origin, terms, granularity):
    if not records:
        return None
    day=max(row['observed_on'] for row in records)
    current=[]
    for row in records:
        if row['observed_on']!=day or row['value'] is None:
            continue
        partner=row['counterparty']
        value=row['value']
        a,b=(row['market'],partner) if row['direction']=='outbound' else (partner,row['market'])
        start,end=(a,b) if value>=0 else (b,a)
        previous=max((item for item in records if item['counterparty']==partner and
                      item['direction']==row['direction'] and item['observed_on']<day),
                     key=lambda item:item['observed_on'],default=None)
        current.append({**row,'from':start,'to':end,'source_from':a,'source_to':b,
                        'previous':previous['value'] if previous else None,'previous_day':previous['observed_on'] if previous else None})
    return {'key':code,'measure':'portfolio','frequency':frequency,'currency':currency,'day':day,
            'source':source,'url':origin,'terms':terms,'type':'official','view':'routes','granularity':granularity,
            'rows':sorted(current,key=lambda row:-abs(row['value']))}


def regional(markets, japanese):
    ca=markets['feeds'].get('ca_q',{})
    canada=[{'market':'CA','counterparty':row['counterparty'],'direction':row['direction'],**p} for row in ca.get('series',[])
            if row['kind']=='portfolio_partner' for p in row['points'][-2:] if p['value'] is not None]
    frames=[route_frame([row for row in japanese if row['granularity']==level],f'jp-{level}','monthly','JPY',
                        'MOF / Bank of Japan','https://www.mof.go.jp/english/policy/international_policy/reference/balance_of_payments/release_period.htm',
                        MOF_LICENSE,level) for level in ('region','country')]
    frames.append(route_frame(canada,'ca-country','quarterly','CAD','Statistics Canada',
                              'https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3610047201',
                              'https://www.statcan.gc.ca/en/terms-conditions/open-licence','country'))
    configs=[('portfolio',freq,'portfolio') for freq in ('weekly','monthly','quarterly')]
    configs.extend([('fund_issuance','monthly','fund'),('etf_issuance','monthly','etf')])
    for kind,freq,measure in configs:
        rows=[]
        for key,feed in markets['feeds'].items():
            for row in feed['series']:
                expected={'portfolio_equity','portfolio_debt'} if freq=='weekly' else {kind}
                if row['kind'] not in expected or row['frequency']!=freq or row.get('aggregate'):
                    continue
                if kind in ('fund_issuance','etf_issuance') and row.get('instrument') not in ('T0','TE'):
                    continue
                last=next((p for p in reversed(row['points']) if p['value'] is not None),None)
                if last:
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
    for ticker,label in etfs['labels'].items():
        key=classification(label)
        if key is None:
            continue
        latest_flows=[valid_flow(editions[day][ticker]) if ticker in editions[day] else None for day in required]
        if None in latest_flows:
            continue
        value=fsum(latest_flows)
        by_group[key].append(value)
        earlier=[valid_flow(editions[day][ticker]) if day in editions and ticker in editions[day] else None for day in previous]
        if len(earlier)==size and None not in earlier:
            matched[key].append(value-fsum(earlier))
    result=[row(asset,fsum(value),fsum(matched[asset]) if matched[asset] else None,sample=len(value),matched=len(matched[asset]))
            for asset,value in by_group.items()]
    return {'key':'etf-day' if size==1 else 'etf-week','area':'US','frequency':'daily' if size==1 else 'weekly',
            'day':required[-1],'start':required[0],'currency':'USD','type':'estimated','source':'ETFIQ',
            'url':SOURCES['method'],'terms':SOURCES['license'],'rows':sorted(result,key=lambda a:-abs(a['value']))}


def official_asset_frame(code, area, source, candidates, names=ASSETS):
    candidates={key:r for key,r in candidates.items() if any(p['value'] is not None for p in r['points'])}
    if not candidates:
        return None
    dates=[{p['observed_on'] for p in r['points'] if p['value'] is not None} for r in candidates.values()]
    common=set.intersection(*dates)
    if not common:
        return None
    day=max(common)
    rows=[]
    for key,item in candidates.items():
        points=item['points']
        i=next(i for i,p in enumerate(points) if p['observed_on']==day)
        current=points[i]
        previous=points[i-1] if i else None
        diff=current['value']-previous['value'] if previous and previous['value'] is not None else None
        rows.append(row(key,current['value'],diff,names))
    first=next(iter(candidates.values()))
    return {'key':code,'area':area,'frequency':'monthly','day':day,'start':day[:7]+'-01','currency':first['currency'],
            'type':'official','source':source,'url':first['points'][-1]['source_url'],'terms':first['terms'],
            'rows':sorted(rows,key=lambda a:-abs(a['value']))}


def assets(markets, etfs):
    feeds=markets['feeds']
    jp={key:next((r for r in feeds.get('jp_bop',{}).get('series',[]) if r['frequency']=='monthly'
                  and r['direction']=='inbound' and r['kind']==kind),None)
        for key,kind in [('equity','portfolio_equity'),('other_bonds','portfolio_debt')]}
    europe={key:r for r in feeds.get('ivf',{}).get('series',[]) if r['market']=='U2' and r['frequency']=='monthly'
            and (key:={'10':'equity','20':'other_bonds'}.get(r.get('instrument')))}
    mmf={r['instrument']:r for r in feeds.get('existing',{}).get('series',[]) if r['kind']=='mmf_flow'
         and r['instrument'] in MMF_CLASSES}
    official_names=ASSETS|{'other_bonds':('債券','Bonds')}
    return [frame for frame in [etf_period(etfs,1),etf_period(etfs,5),
                                official_asset_frame('jp-bop','JP','MOF / Bank of Japan',{k:v for k,v in jp.items() if v},official_names),
                                official_asset_frame('eu-funds','U2','ECB',europe,official_names),
                                official_asset_frame('us-mmf','US','SEC Form N-MFP',mmf,MMF_CLASSES)]
            if frame and frame['rows']]


def document(etfs, markets, japanese=None):
    return {'schema':'gcfi-flow-rotation-v1','etf_date':etfs['sessions'][-1]['date'],
            'regional':regional(markets,japan_routes(markets) if japanese is None else japanese),
            'assets':assets(markets,etfs)}


def verify(board, edition):
    if board.get('schema')!='gcfi-flow-rotation-v1' or board.get('etf_date')!=edition or not board.get('leaders'):
        raise ValueError('Invalid flow overview edition')
    if not any(frame['view']=='routes' and frame['rows'] for frame in board['regional']):
        raise ValueError('No verifiable period with reported counterparties')
    for frame in board['regional']:
        for row in frame['rows']:
            if frame['view']=='routes':
                reported=(row['market'],row['counterparty']) if row['direction']=='outbound' else (row['counterparty'],row['market'])
                expected=reported if row['value']>=0 else reported[::-1]
                if (row['from'],row['to'])!=expected or row['observed_on']!=frame['day'] or not row['source_url'].startswith('https://'):
                    raise ValueError('Unverified regional route')
            elif 'from' in row or 'to' in row:
                raise ValueError('A single-market observation was assigned a route')
    if not any(len(frame['rows'])>=6 and frame['key'] in ('etf-day','etf-week') for frame in board['assets']):
        raise ValueError('Fewer than six observed asset classes')
