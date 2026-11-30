"""A compact market briefing with comparable populations and explicit dates."""
import hashlib
import json
from datetime import date, datetime, timedelta, timezone
from math import fsum
from statistics import median

from gcfi.data import utc_now
from gcfi.flow_dashboard import aum_range, valid_flow, summarize
from gcfi.names import fund_label

FILENAME = 'market-start.json'


def fingerprint(session):
    raw = json.dumps(session['funds'], sort_keys=True,separators=(',',':'),allow_nan=False)
    return hashlib.sha256(raw.encode()).hexdigest()


def source_publication(document, as_of):
    # HTTP Last-Modified and data dates are not publication timestamps.
    value = document.get('publishedAt')
    if not isinstance(value,str):
        return None
    try:
        stamp = datetime.fromisoformat(value.replace('Z','+00:00'))
    except ValueError:
        return None
    return value if stamp.tzinfo and as_of <= stamp.date().isoformat() and stamp <= datetime.now(timezone.utc) else None


def overview(etfs, calendar, histories, period_example=None):
    sessions = etfs['sessions']
    if not sessions:
        return None
    latest = sessions[-1]
    as_of = latest['date']
    by_date = {row['date']:row['funds'] for row in sessions}
    days = sorted(set(by_date) | set(calendar))
    current = {code:value for code,row in latest['funds'].items() if (value:=valid_flow(row)) is not None}
    if not current:
        return None
    tapes = {code:dict(record['daily']) for code,record in histories.items()}

    def value_at(code, day):
        entry = by_date.get(day,{}).get(code)
        return valid_flow(entry) if entry is not None else tapes.get(code,{}).get(day)

    def match_prior(name, day):
        points = {code:value for code in current if day and (value:=value_at(code,day)) is not None}
        return {'label':name,'date':day,'sample':len(points),
                'current':fsum(current[code] for code in points) if points else None,
                'past':fsum(points.values()) if points else None,
                'change':fsum(current[code]-amount for code,amount in points.items()) if points else None}

    past = [day for day in days if day < as_of]
    target = date.fromisoformat(as_of)
    same_day_assets = {code for code,row in latest['funds'].items() if aum_range(row)}
    asset_cutoff = (target-timedelta(days=28)).isoformat()
    nearby_assets = {code for session in sessions[:-1] if session['date']>=asset_cutoff
                     for code,row in session['funds'].items() if code in latest['funds'] and aum_range(row)}
    broad_assets={code for code,row in latest['funds'].items() if aum_range(row,.01)}-same_day_assets-nearby_assets
    comparison = [match_prior('前回',past[-1] if past else None)]
    for label,distance in (('1週間前',7),('4週間前',28)):
        end = (target-timedelta(days=distance)).isoformat()
        day = next((day for day in reversed(past) if day<=end),None)
        comparison.append(match_prior(label,day))
    labels = etfs['labels']
    leaders = {}
    for dim,label in (('region_ja','地域'),('sector_ja','産業'),('segment_ja','投資テーマ'),('asset_ja','資産')):
        rows = [row for row in summarize(current,labels,dim) if row['name']!='分類未確認']
        leaders[label] = {'in':max((row for row in rows if row['net']>0),key=lambda row:row['net'],default=None),
                          'out':min((row for row in rows if row['net']<0),key=lambda row:row['net'],default=None)}
    unusual = []
    if len(past)>=20:
        for code,flow in current.items():
            recent = [value_at(code,day) for day in past[-20:]]
            if abs(flow)<10_000_000 or None in recent:
                continue
            typical = median(abs(amount) for amount in recent)
            if typical>=1_000_000 and abs(flow)/typical>=3:
                unusual.append({'code':code,'name':fund_label(code,labels),'flow':flow,'typical':typical,
                                'multiple':abs(flow)/typical,'sector':labels[code].get('sector_ja')})
    unusual.sort(key=lambda row:(-row['multiple'],-abs(row['flow']),row['code']))
    previous_day=comparison[0]['date']
    prior={code:value_at(code,previous_day) if previous_day else None for code in current}
    rank={}
    for side,sign in (('in',1),('out',-1)):
        codes=sorted((code for code in current if current[code]*sign>0),key=lambda code:(-sign*current[code],code))[:5]
        rank[side]=[{'code':code,'name':fund_label(code,labels),'value':current[code]} for code in codes]
    fund_leaders={side:rows[0] if rows else None for side,rows in rank.items()}

    def group_changes(dim):
        groups={}
        for code,old in prior.items():
            group=labels[code].get(dim)
            if group and old is not None:
                groups.setdefault(group,[]).append((current[code],old))
        return sorted(({'name':group,'count':len(entries),'current':fsum(a for a,_ in entries),
                        'previous':fsum(b for _,b in entries),'change':fsum(a-b for a,b in entries)}
                       for group,entries in groups.items()),key=lambda row:(-abs(row['change']),row['name']))

    sectors=group_changes('sector_ja')
    themes=group_changes('segment_ja')
    reversals=sorted((code for code,old in prior.items() if old and current[code]*old<0),
                     key=lambda code:(-abs(current[code]-prior[code]),code))[:5]
    tag=lambda code: {'code':code,'name':fund_label(code,labels),'current':current[code],
                      'previous':prior[code],'change':current[code]-prior[code]}
    movement={'date':previous_day,
              'sector_in':next((row for row in sectors if row['change']>0),None),
              'sector_out':next((row for row in sectors if row['change']<0),None),
              'theme':next((row for row in themes if row['current']>0 and row['change']>0),None),
              'reverse':[tag(code) for code in reversals]}
    state=etfs.get('source_state',etfs['state'])
    periods=period_example['values'].values() if period_example else ()
    rotation=period_example if any(value<0 for value in periods) and any(value>0 for value in periods) else None
    return {'date':as_of,'signature':fingerprint(latest),'retrieved_at':latest['retrieved_at'],
            'published_at':latest.get('published_at'),'first_seen':latest.get('first_seen'),
            'checked_at':etfs.get('checked_at'),'source_state':state,
            'latest_available':state not in {'stale','missing','unavailable'},'built_at':utc_now(),'source':latest['source'],'count':len(current),
            'assets':{'same_day':len(same_day_assets),'previous_only':len(nearby_assets-same_day_assets),
                      'wide_interval_only':len(broad_assets)},
            'net':fsum(current.values()),'leaders':leaders,'fund_leaders':fund_leaders,'comparison':comparison,
            'unusual':unusual[:12],'period_example':rotation,'fund_ranks':rank,'movement':movement,
            'watch':{'funds':{code:[amount,prior[code]] for code,amount in current.items()},
                     'themes':{row['name']:row for row in themes}}}
