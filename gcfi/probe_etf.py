"""Check for a new ETF edition without building or publishing unchanged data."""
from datetime import datetime, timezone
import json
import os

from gcfi.data import download
from gcfi.etf_source import ARCHIVE, LIVE, daily_snapshot
from gcfi.starter import FILENAME, fingerprint


def needs_release(today):
    try:
        raw, retrieved, outcome = download(ARCHIVE+'latest.json',0,timeout=12,max_attempts=1,with_outcome=True)
        current,_ = daily_snapshot(json.loads(raw),ARCHIVE+'latest.json',retrieved,today)
    except (OSError, ValueError, KeyError) as error:
        print(f'ETF release probe unavailable: {error}. The full refresh will check the saved edition.')
        return False
    try:
        raw,_ = download(LIVE.rsplit('/',1)[0]+'/'+FILENAME,0,timeout=8,max_attempts=1)
        published = json.loads(raw)
        prior = published['date']
        signature = published['signature']
    except (OSError, ValueError, TypeError, KeyError) as error:
        print(f'Served ETF edition could not be compared: {error}')
        return False
    ready = current['date'] > prior or current['date'] == prior and fingerprint(current) != signature
    print(f'ETF probe {outcome}: source {current["date"]}, served {prior}, rebuild {ready}')
    return ready


if __name__ == '__main__':
    ready = needs_release(datetime.now(timezone.utc).date())
    with open(os.environ['GITHUB_OUTPUT'],'a') as output:
        print(f'ready={str(ready).lower()}',file=output)
