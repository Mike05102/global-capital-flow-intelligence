"""Compare the publisher's daily estimate with the corresponding SEC series-month."""
import json
from datetime import date

from gcfi.data import download
from gcfi.etf_source import computed, finite
from gcfi.open_etf import fund_profile, profile_url

WATCH=('SPY','QQQ','SOXX','TLT','IHI','GLD')


def reconcile(doc,ticker,retrieved):
    computed(doc)
    item=doc.get('nportCheck')
    if not isinstance(item,dict):
        return None
    profile=fund_profile(doc,ticker,retrieved)
    period=item.get('m')
    values=[row for row in profile['monthly'] if row[0]==period and row[1]==item.get('nport')]
    daily=finite(item.get('daily'))
    if len(values)!=1 or daily is None:
        return None
    _,reported,filed,accession=values[0]
    if not date.fromisoformat(period+'-01') < date.fromisoformat(filed):
        return None
    return {'ticker':ticker,'month':period,'daily_estimate':daily,'reported_net':reported,
            'difference':daily-reported,'filed_date':filed,'retrieved_at':retrieved,
            'source':profile['source'],'accession':accession}


def collect_reconciliation(etfs):
    items=[]
    for code in WATCH:
        if code not in etfs['labels']:
            continue
        try:
            body,stamp=download(profile_url(code),24*3600,timeout=6,max_attempts=1)
            row=reconcile(json.loads(body),code,stamp)
            if row:
                items.append({**row,'name':etfs['labels'][code]['ja']})
        except (OSError,ValueError,KeyError,TypeError) as error:
            print(f'{code} monthly check: {error}')
    return items
