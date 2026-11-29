"""Licensed single-session flows, retained separately from the research universe."""
import json
from datetime import date, timedelta
from pathlib import Path
from time import sleep
from urllib.error import HTTPError

from gcfi.data import download, utc_now
from gcfi.etf_source import CREDIT, LIVE, ORIGIN, computed, finite
from gcfi.open_etf import fund_profile, profile_url

FILENAME = 'flow-history.json'
COVERAGE = f'{ORIGIN}/data/flows/index.json'
BASELINE = Path('data/public-etfiq-long-flows.json')
BATCH = 24
LIMIT = 650


def accepted(code, row, as_of):
    if row.get('source') != profile_url(code) or not row.get('retrieved_at'):
        return None
    try:
        ordered = {date.fromisoformat(day).isoformat(): value for day,value in row['daily']
                   if day <= as_of and finite(value) is not None}
    except (ValueError, KeyError, TypeError):
        return None
    if not ordered:
        return None
    return {'source':row['source'], 'retrieved_at':row['retrieved_at'],
            'daily':sorted(ordered.items())[-400:]}


def collect_long(etfs, today):
    if not etfs['sessions']:
        return {'credit':CREDIT,'as_of':None,'history':{},'attempted':{}}
    latest = etfs['sessions'][-1]
    as_of = latest['date']
    seed = json.loads(BASELINE.read_text()) if BASELINE.exists() else {}
    try:
        body,_ = download(LIVE.rsplit('/',1)[0]+'/'+FILENAME,0,timeout=5,max_attempts=1)
        previous = json.loads(body)
        if previous.get('credit') != CREDIT or previous.get('as_of','') > as_of:
            previous = {}
    except (OSError, ValueError, TypeError):
        previous = {}
    history = {}
    attempted = {code:stamp for code,stamp in previous.get('attempted',{}).items()
                 if code in etfs['labels'] and isinstance(stamp,str) and stamp >= (today-timedelta(days=45)).isoformat()}
    for code,row in (seed | previous.get('history',{})).items():
        if code in etfs['labels'] and (item := accepted(code,row,as_of)):
            history[code] = item
    # A deployment may be requested several times per day. Only one builds the nightly batch.
    checked = previous.get('batch_day')
    if checked != today.isoformat() and len(history) < LIMIT:
        try:
            body,_ = download(COVERAGE,24*3600,stale_on_error=7*86400,timeout=8,max_attempts=1)
            declared = json.loads(body)
            computed(declared)
            from_day = (date.fromisoformat(as_of)-timedelta(days=91)).isoformat()
            entries = sorted(
                (code for code,row in latest['funds'].items()
                 if row[2]=='ok' and code not in history and code not in attempted
                 and (oldest:=declared['funds'].get(code,{}).get('dailyFrom')) and oldest<=from_day),
                key=lambda code:(-abs(latest['funds'][code][0]),code))
            for code in entries[:min(BATCH,LIMIT-len(history))]:
                attempted[code]=today.isoformat()
                try:
                    body,stamp=download(profile_url(code),24*3600,timeout=6,max_attempts=1)
                    record = accepted(code,fund_profile(json.loads(body),code,stamp),as_of)
                    if record:
                        history[code]=record
                except (OSError, ValueError, KeyError) as error:
                    print(f'ETF individual history {code}: {type(error).__name__}')
                    if isinstance(error,HTTPError) and error.code in {403,429}:
                        break
                sleep(.4)
            checked=today.isoformat()
        except (OSError, ValueError, KeyError) as error:
            print(f'ETF history catalogue: {error}')
    return {'credit':CREDIT,'as_of':as_of,'history':history,'attempted':attempted,'batch_day':checked}


def write_long(output, etfs,today):
    source = collect_long(etfs,today)
    encoded = json.dumps(source,ensure_ascii=False,allow_nan=False,separators=(',',':'))
    if len(encoded.encode()) > 9*1024*1024:
        raise ValueError('ETF supplemental history exceeds the open-data size limit')
    (output/FILENAME).write_text(encoded)
    print(f'Daily fund supplements: {len(source["history"])}')
    return source['history']
