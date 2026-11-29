"""Check that the revision and data assets are served by GitHub Pages."""
import json
import os
import time
from urllib.error import URLError
from urllib.parse import urljoin
from urllib.request import urlopen


def verify_live(base, revision):
    def fetch(path):
        url = urljoin(base.rstrip('/') + '/', path) + f'?revision={revision}'
        with urlopen(url, timeout=10) as response:
            return response.read()

    for attempt in range(8):
        try:
            data = json.loads(fetch('snapshot.json'))
            if data['revision'] != revision:
                raise ValueError('Pages is still serving an earlier revision')
            flow = json.loads(fetch('series/out-equity.json'))
            taiwan = json.loads(fetch('taiwan-market.json'))
            if (data['taiwan']['markets'] != {key: venue['date'] for key, venue in taiwan['markets'].items()}
                    or taiwan['trade_status'] != 'NO TRADE'):
                raise ValueError('Published Taiwan market data disagrees')
            etfs = json.loads(fetch('etf-open.json'))
            briefing = json.loads(fetch('reports/index.json'))
            if (briefing['as_of'] != etfs['sessions'][-1]['date'] or briefing['trade_status'] != 'NO TRADE'
                    or not fetch('reports/x.png').startswith(b'\x89PNG')
                    or any(b'ETFIQ' not in fetch(file) for file in ('reports/note.md', 'reports/weekly.md'))):
                raise ValueError('Published briefing or attribution disagrees')
            recent = json.loads(fetch('prospective-etf.json'))
            report = etfs['backtest']['prospective']
            if (recent['checked_at'] != report['checked_at'] or len(recent['observations']) != report['days']
                    or len(recent['cases']) != report['forecasts'] or recent['schema'] != 1
                    or briefing['forward']['observations_checked_at'] != recent['checked_at']):
                raise ValueError('Published forward ETF inputs disagree')
            if etfs['credit']['name'] != 'ETFIQ' or set(etfs.get('brokers', {})) != {'monex', 'rakuten'} or b'open-market' not in fetch(''):
                raise ValueError('ETF dashboard or attribution is unavailable')
            if not flow['rows'] or b'GCFI' not in fetch('') or b'parseFund' not in fetch('etf-analysis.mjs'):
                raise ValueError('Published data or page is incomplete')
            print(f'Published {revision} with {len(data["catalog"])} series at {base}')
            return
        except (URLError, OSError, ValueError, KeyError):
            if attempt == 7:
                raise
            time.sleep(8)


if __name__ == '__main__':
    verify_live(os.environ['PAGE_URL'], os.environ['GITHUB_SHA'])
