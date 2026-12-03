"""Detect publication changes in the ETF edition and independent daily gauges."""
from datetime import datetime, timezone
import json
import os
import re
from subprocess import SubprocessError, run

from gcfi.data import download, utc_now
from gcfi.distribution import PUBLIC
from gcfi import priority_etf, tpex_flows, world_markets
from gcfi.etf_source import LIVE, priority_prices, published_editions
from gcfi.fresh_sources import independent
from gcfi.source_health import CACHE, polling, previous, local
from gcfi.starter import FILENAME, fingerprint
from gcfi.release_windows import official_change


def needs_release(today, selected=None):
    current=selected if selected is not None else published_editions(today)[0]
    if not current:
        return False
    try:
        raw,_=download(LIVE.rsplit('/',1)[0]+'/'+FILENAME,0,timeout=8,max_attempts=1)
        published=json.loads(raw)
        prior=published['date']
        signature=published['signature']
    except (OSError,ValueError,TypeError,KeyError) as error:
        print(f'Served ETF edition could not be compared: {error}')
        return False
    row,_,outcome=current
    ready=row['date']>prior or row['date']==prior and fingerprint(row)!=signature
    print(f'ETF probe {outcome}: source {row["date"]}, served {prior}, rebuild {ready}')
    return ready


def unpublished_application():
    """Retry a code release at the existing official-publication window after a quota deferral."""
    try:
        raw,_=download(PUBLIC+'snapshot.json',0,timeout=8,max_attempts=1)
        revision=json.loads(raw).get('revision')
        if not isinstance(revision,str) or not re.fullmatch(r'[0-9a-f]{40}',revision):
            return False
        diff=run(['git','diff','--quiet',revision,'HEAD','--','web','gcfi','data','requirements.txt'],
                 capture_output=True,timeout=6)
    except (OSError,ValueError,AttributeError,SubprocessError):
        return False
    return diff.returncode==1


def collect_probes(today):
    saved=local('probes.json')
    prior_priority=priority_etf.previous()
    official=prior_priority.get('feeds',{})
    priority=priority_etf.collect(today,official or saved.get('priority',{}))
    changed=priority_etf.publication_changed(priority,official)
    checked=utc_now()
    for key, feed in priority.items():
        print(f'CryptoKeyhole {key}: {feed["status"]} through {max(feed["days"], default=None)}')
    print(f'Priority ETF publication changed: {changed}')
    old=previous()
    prices=priority_prices(today,saved.get('priority_prices',{}))
    prior_indices=old.get('indices',{})
    price_changed=False
    for key,series in prices.items():
        day=series['as_of']
        served=prior_indices.get(key,{})
        prior_date=served.get('date') or ''
        price_changed |= day>prior_date or day==prior_date and series['points'][day]!=served.get('value')
    print(f'Priority ETF indices: { {key:row["as_of"] for key,row in prices.items()} }; changed={price_changed}')
    recorded={**saved,'priority':priority,'priority_checked_at':checked,'priority_prices':prices}
    past=saved.get('polls',old.get('polls',{}))
    refs=independent(today,saved.get('references') or old.get('references',{}))
    current,_,_,checks=published_editions(today)
    checked=utc_now()
    primary={'status':current[2] if current else 'unavailable','date':current[0]['date'] if current else None,
             'checked_at':checked,'checks':checks}
    log={**past}
    for key,row in {'etfiq':primary,**refs}.items():
        log[key]=polling(past,key,row)
    CACHE.mkdir(parents=True,exist_ok=True)
    (CACHE/'probes.json').write_text(json.dumps({**recorded,'checked_at':checked,'references':refs,'polls':log},
                                               ensure_ascii=False,allow_nan=False,separators=(',',':')))
    old_etf=next((row for row in old.get('series',[]) if row['key']=='etfiq'),{})
    etf_changed=bool(current) and needs_release(today,current)
    tier=lambda value: 'down' if value in {'stale','unavailable'} else 'up'
    state_changed=bool(old_etf) and (tier(primary['status'])!=tier(old_etf['status']) or
                  checks.get('newer_unread')!=old_etf.get('checks',{}).get('newer_unread'))
    old_refs=old.get('references',{})
    reference_change=any(ref['signature']!=old_refs.get(key,{}).get('signature') or
                         key in old_refs and tier(ref['status'])!=tier(old_refs[key]['status'])
                         for key,ref in refs.items())
    for key,ref in refs.items():
        print(f'{key} probe {ref["status"]}: {ref["date"]} ({len(ref["rows"])} observations)')
    windows={'17 6,7 * * 1-5':'taiwan','57 23 * * 3,4':'mof','37 19,20 * * 1,5':'cftc'}
    window=windows.get(os.environ.get('RELEASE_WINDOW'))
    regional=official_change(window,old,today) if window else False
    tpex=prior_priority.get('tpex_estimate',{})
    if window=='taiwan':
        regional=tpex_flows.units_changed(today,tpex) or regional
    if os.environ.get('RELEASE_WINDOW') in ('17 9 * * 1-5','17 11 * * 1-5'):
        nav=tpex_flows.nav_changed(today,tpex.get('nav_marks',{}),tpex.get('eligible_codes'))
        regional=regional or nav
        print(f'TPEx fund NAV release comparison: changed={nav}')
    if os.environ.get('RELEASE_WINDOW')=='17 11 * * 1-5':
        regional=world_markets.release_changed(today) or regional
    if os.environ.get('RELEASE_WINDOW')=='47 0,1 * 3,6,9,12 1-5':
        regional=world_markets.release_changed(today,only_australia=True)
    if window:
        print(f'{window} official release comparison: changed={regional}')
    return changed or price_changed or etf_changed or state_changed or reference_change or regional


if __name__=='__main__':
    pending_code=os.environ.get('RELEASE_WINDOW')=='17 11 * * 1-5' and unpublished_application()
    print(f'Application release pending: {pending_code}')
    today=datetime.now(timezone.utc).date()
    hourly=os.environ.get('RELEASE_WINDOW')=='41 * * * *'
    fresh=(needs_release(today) if hourly else collect_probes(today)) or pending_code
    if os.environ.get('PROBE_ONLY')=='true':
        fresh=False
    elif os.environ.get('CHECK_CHANGES')=='false':
        fresh=True
    with open(os.environ['GITHUB_OUTPUT'],'a') as output:
        print(f'ready={str(fresh).lower()}',file=output)
        print(f'application_update={str(pending_code).lower()}',file=output)
