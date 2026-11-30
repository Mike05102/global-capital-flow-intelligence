"""Check official publication windows before starting a full regional build."""
from datetime import date
import json
from urllib.parse import urlencode

from gcfi.data import MOF, download, parse_mof

CFTC_DATA='https://publicreporting.cftc.gov/resource/gpe5-46if.json'
TWSE='https://openapi.twse.com.tw/v1/exchangeReport/STOCK_DAY_ALL'
TPEX='https://www.tpex.org.tw/openapi/v1/tpex_mainboard_quotes'


def official_change(window, prior, today):
    records={row['key']:row for row in prior.get('series',[])}
    try:
        if window=='mof':
            body,received=download(MOF,0,timeout=8,max_attempts=1)
            marks=parse_mof(body,received)
            latest={code:[row['period_end'],row['net_flow']] for code,rows in marks.items()
                    if (row:=next((item for item in reversed(rows) if item['net_flow'] is not None),None))}
            if not latest or any(day>today.isoformat() for day,_ in latest.values()):
                raise ValueError('Invalid latest MOF periods')
            return latest!=prior.get('mof_latest')
        if window=='cftc':
            query=urlencode({'$select':'max(report_date_as_yyyy_mm_dd) AS latest'})
            body,_=download(CFTC_DATA+'?'+query,0,timeout=8,max_attempts=1)
            latest=date.fromisoformat(json.loads(body)[0]['latest'][:10])
            return latest<=today and latest.isoformat()>(records.get('position',{}).get('date') or '')
        if window=='taiwan':
            changed=False
            for key,url in (('twse',TWSE),('tpex',TPEX)):
                try:
                    body,_=download(url,0,timeout=8,max_attempts=1)
                    rows=json.loads(body)
                    candidates={r['Date'] for r in rows}
                    if not len(rows)>100 or len(candidates)!=1:
                        raise ValueError('Truncated or ambiguous Taiwan trading day')
                    raw=candidates.pop()
                    year=int(raw[:-4])+(1911 if len(raw)==7 else 0)
                    latest=date(year,int(raw[-4:-2]),int(raw[-2:]))
                    changed=changed or latest<=today and latest.isoformat()>(records.get(key,{}).get('date') or '')
                except (OSError,ValueError,KeyError,TypeError) as error:
                    print(f'{key} scheduled check: {error}')
            return changed
    except (OSError,ValueError,KeyError,TypeError,IndexError) as error:
        print(f'{window} official release check: {error}')
    return False
