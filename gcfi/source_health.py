"""Source coverage, observation lag and bounded acquisition history."""
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path

from gcfi.data import download, utc_now, MOF_COLUMNS, MOF_LICENSE
from gcfi.etf_source import ARCHIVE, LICENSE, LIVE, ORIGIN, computed, finite
from gcfi.fresh_sources import FILENAME, currency_reference, independent, independent_sources
from gcfi.market_calendar import expected

CACHE=Path('.cache/source-health')
PUBLIC=LIVE.rsplit('/',1)[0]+'/'+FILENAME
SUCCESS={'fetched','not_modified'}
CFTC_SCHEDULE='https://www.cftc.gov/MarketReports/CommitmentsofTraders/ReleaseSchedule/index.htm'
MOF_SCHEDULE='https://www.mof.go.jp/english/policy/international_policy/reference/itn_transactions_in_securities/index.htm'
ISSUERS=ORIGIN+'/data/issuers-league.json'


def previous():
    try:
        body,_=download(PUBLIC,0,timeout=7,max_attempts=1)
        current=json.loads(body)
        return current if current.get('schema')==1 else {}
    except (OSError,ValueError,TypeError):
        return {}


def local(name):
    path=CACHE/name
    try:
        return json.loads(path.read_text())
    except (OSError,ValueError):
        return {}


def last_observation(key,items):
    item=items.get(key,{})
    return next((row for row in reversed(item.get('rows',[])) if row['status']=='observed'),{})


def polling(log,key,row):
    prior={checked:(state,obs) for checked,state,obs in log.get(key,[])}
    checked=row.get('checked_at')
    status=row['status']
    if checked and (status in SUCCESS or status in {'stale','unavailable'}):
        prior[checked]=(status,row.get('date'))
    return [[when,*values] for when,values in sorted(prior.items())[-48:]]


def source_table(now,etfs,market,regions,references):
    latest=etfs['sessions'][-1] if etfs['sessions'] else {}
    etf={'key':'etfiq','name':'米国ETFの推定純設定・解約','date':latest.get('date'),
         'published_at':latest.get('published_at'),'retrieved_at':latest.get('retrieved_at'),
         'checked_at':etfs.get('checked_at'),'status':etfs.get('source_state','unavailable'),
         'source':latest.get('source') or ARCHIVE+'latest.json','terms':LICENSE,'frequency':'米国営業日','normal':'取引日夜間に更新。時刻の確約なし。',
         'checks':etfs.get('edition_checks',{}),
         'alternative':{'label':'SEC N-PORT（公表月次・集計範囲別）','url':'https://www.sec.gov/data-research/sec-markets-data/form-n-port-data-sets'},
         **expected('nyse',now,latest.get('date'))}
    series=[etf]
    for key,name,market_id,normal,alternate in (
        ('ecb','ECB 為替参考値','target','TARGET営業日 16時ごろ（欧州中部時間）','FRB H.10（週次公表）'),
        ('treasury','米財務省 国債利回り','nyse','米国営業日。市場の気配値は通常15時30分ごろ。','FRB H.15（公表系列）'),
    ):
        row=references[key]
        series.append({**{field:value for field,value in row.items() if field not in {'rows','signature','page'}},
                       **expected(market_id,now,row['date']),'key':key,'name':name,'frequency':'営業日','normal':normal,
                       'alternative':{'label':alternate,'url':('https://www.federalreserve.gov/releases/h10/' if key=='ecb' else
                                                              'https://www.federalreserve.gov/releases/h15/')}})
    for key,name,frequency,normal in (
        ('bcb-ptax','ブラジル中銀 PTAX 米ドル／レアル','ブラジル営業日','現地営業日の終値を公表。時刻は指標の算出時点。'),
        ('ether-index','CryptoKeyhole イーサリアム価格指数','毎日（UTC）','確定したUTC日次終値。観測対象の次の日の0時以降。'),
    ):
        if (row:=references.get(key)) is not None:
            series.append({**{field:value for field,value in row.items() if field not in {'rows','signature'}},
                           'key':key,'name':name,'frequency':frequency,'normal':normal})
    for key,name,freq,normal,page in (
        ('out-equity','日本の対外証券投資','週次','対象週の翌週に公表。祝日は公表日程を確認。',MOF_SCHEDULE),
        ('DEXJPUS','FRB 米ドル／円','日次観測を週次公表','通常は月曜日に前週分を公表。','https://www.federalreserve.gov/releases/h10/'),
        ('DGS10','FRB 米国債10年金利','営業日','H.15 公表。発表時刻は日付別に未確認。','https://www.federalreserve.gov/releases/h15/'),
    ):
        row=last_observation(key,market)
        series.append({'key':key,'name':name,'date':row.get('period_end'),'published_at':row.get('published_at'),
                       'published_date':row.get('published_date'),'retrieved_at':row.get('retrieved_at'),
                       'status':'record' if row else 'unavailable','source':page,
                       'terms':MOF_LICENSE if key=='out-equity' else 'https://fred.stlouisfed.org/legal/',
                       'frequency':freq,'normal':normal})
    for kind,name,frequency,normal,page in (
        ('position','CFTC 投資主体別先物建玉','週次','火曜時点を通常金曜15:30米東部時間に公表。祝日で変更。',CFTC_SCHEDULE),
        ('tic','米財務省 TIC 資本取引','月次','通常は対象月から約6週間。','https://home.treasury.gov/data/treasury-international-capital-tic-system'),
        ('mmf','SEC 米国MMF純設定','月次','月次届出の集計を公表。','https://www.sec.gov/data-research/statistics-data-visualizations/money-market-fund-statistics'),
    ):
        options=[last_observation(key,market) for key,value in market.items() if value['kind']==kind]
        row=max((v for v in options if v),key=lambda v:(v['period_end'],v.get('retrieved_at','')),default={})
        item={'key':kind,'name':name,'date':row.get('period_end'),'published_at':row.get('published_at'),
              'published_date':row.get('published_date'),'retrieved_at':row.get('retrieved_at'),
              'status':'record' if row else 'unavailable','source':page,'terms':page,'frequency':frequency,'normal':normal}
        if kind=='position' and now.year==2026:
            from gcfi.market_calendar import NEW_YORK
            target=next((stamp for day in ('2026-11-30','2026-12-04','2026-12-11','2026-12-18','2026-12-28')
                         if (stamp:=datetime.fromisoformat(day+'T15:30:00').replace(tzinfo=NEW_YORK))>now),None)
            item['next_at']=target.isoformat() if target else None
        series.append(item)
    for key,name,published,normal in (
        ('twse','台湾証券取引所 終値・出来高','営業日','取引終了後の集計。発表時刻は未確認。'),
        ('tpex','台湾店頭市場 終値・出来高','営業日','取引終了後の集計。発表時刻は未確認。'),
        ('institution','台湾店頭市場 投資主体別売買','営業日','取引終了後の投資主体別の売買差。'),
        ('nav','台湾投信・日次の基準価額','営業日','ファンドによって掲載日が分かれる。'),
        ('units','台湾ETF 発行単位のファンド台帳','月次目安','台帳の出表日。口数の観測日は未確認。'),
    ):
        meta=regions['source_status'].get(key,{})
        detail=regions['credit'][key]
        saved_day=regions['markets'].get(key,{}).get('date')
        saved_quote=regions.get('archive',{}).get(key,{}).get(saved_day,{})
        observation_date=meta.get('date') or saved_day
        series.append({'key':key,'name':name,'date':observation_date if key!='units' else None,
                       'report_date':meta.get('date') if key=='units' else None,
                       'retrieved_at':meta.get('received_at') or saved_quote.get('quotes_received_at'),
                       'checked_at':regions.get('checked_at'),
                       'status':meta.get('status','unavailable'),'published_at':None,'source':detail[3],
                       'terms':detail[2],'frequency':published,'normal':normal,'coverage':meta.get('coverage')})
    return series


def current_references(today,old):
    stamp=datetime.now(timezone.utc)
    submitted=local('probes.json')
    checked=submitted.get('checked_at')
    recent=submitted.get('references',{})
    if (checked and recent.keys()==independent_sources(today).keys()
            and timedelta(0)<=stamp-datetime.fromisoformat(checked)<=timedelta(minutes=30)):
        return recent
    return independent(today,old.get('references',{}))


def issuer_assets(today,old):
    try:
        body,retrieved,outcome=download(ISSUERS,24*3600,timeout=8,max_attempts=1,with_outcome=True)
        data=json.loads(body)
        computed(data)
        days=data['netAssetsByDate']
        if not days or not max(days)<=data['asOf']<=today.isoformat() or any(finite(v) is None or v<0 for v in days.values()):
            raise ValueError('Invalid issuer assets dates')
        return {'source':ISSUERS,'terms':LICENSE,'as_of':data['asOf'],'flow_date':data['flowsAsOf'],
                'funds':data['etfsWithNetAssets'],'total':data['netAssets'],'oldest':min(days),'newest':max(days),
                'retrieved_at':retrieved,'status':outcome}
    except (OSError,ValueError,KeyError,TypeError) as error:
        print(f'ETFIQ issuer asset aggregates: {error}')
        fallback=old.get('issuer_assets')
        return {**fallback,'status':'stale'} if fallback else None


def export(output,today,market,regions,old,used,reconciliation):
    stamp=datetime.now(timezone.utc)
    submitted=local('probes.json')
    etfs=json.loads((output/'etf-open.json').read_text())
    rows=source_table(stamp,etfs,market,regions,used)
    context=json.loads((output/'flow-context.json').read_text())
    quarter=next((row for row in context.get('references',[]) if row['id']=='BOGZ1FU634090005Q'),None)
    if quarter:
        observed=next((day for day,value in reversed(quarter['values']) if value is not None),None)
        rows.append({'key':'z1','name':'FRB 金融勘定・MMF資産取引','date':observed,'published_at':None,
                     'retrieved_at':quarter['retrieved_at'],'status':'stale' if quarter['archived'] else 'record',
                     'source':'https://www.federalreserve.gov/releases/z1/','terms':quarter['terms'],
                     'frequency':'四半期','normal':'対象四半期終了後に公表。日付は公表予定表参照。'})
    existing={**old.get('polls',{}),**submitted.get('polls',{})}
    log={}
    for row in rows:
        key=row['key']
        log[key]=polling(existing,key,row)
        count=len(log[key])
        row['attempts']=count
        row['successes']=sum(status in SUCCESS for _,status,_ in log[key])
        row['success_rate']=row['successes']/count if count else None
        row['age_days']=(today-datetime.fromisoformat(row['date']).date()).days if row.get('date') else None
        lag=row.get('session_lag')
        if row['status'] in {'stale','unavailable'}:
            row['health']='取得障害' if row['date'] else '欠測・取得未確認'
        elif row.get('over_24h'):
            row['health']='24時間目標超過'
        elif lag is not None and lag>0:
            row['health']='公表待ち・遅延' if not row.get('checks',{}).get('newer_unread') else '公表済み版の取得待ち'
        elif row.get('closed_today'):
            row['health']='休場・直近営業日収録'
        elif row.get('date'):
            row['health']='収録済み'
        else:
            row['health']='観測日未確認'
    charts=json.loads((output/'etf-chart.json').read_text()).get('series',{})
    latest_charts={ticker:{'date':max(row['points']),'value':row['points'][max(row['points'])],
                           'name':etfs['labels'].get(ticker,{}).get('ja',ticker),'source':row['source'],
                           'retrieved_at':row.get('retrieved_at')}
                   for ticker,row in charts.items() if row['points']}
    fx=currency_reference(today.isoformat(),used['ecb']['rows'],context['fx'])
    mof_latest={key:[record['period_end'],record['net_flow']] for key,_,_ in MOF_COLUMNS
                if (record:=last_observation(key,market))}
    doc={'schema':1,'built_at':utc_now(),'series':rows,'polls':log,'references':used,'indices':latest_charts,
         'reconciliation':reconciliation,'issuer_assets':issuer_assets(today,old),'preferred_fx':fx,
         'mof_latest':mof_latest}
    (output/FILENAME).write_text(json.dumps(doc,ensure_ascii=False,allow_nan=False,separators=(',',':')))
    return doc
