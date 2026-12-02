"""Check that the revision and data assets are served by GitHub Pages."""
import json
from hashlib import sha256
import os
import time
import re
from urllib.error import URLError
from urllib.parse import urljoin
from urllib.request import Request, urlopen

from gcfi import distribution, fund_directory, independent_flows, priority_etf, rotation, world_site


def verify_world_home(home, fetch, etfs):
    briefing = json.loads(fetch('world-briefing.json'))
    markets = json.loads(fetch('world-markets.json'))
    funds = json.loads(fetch('world-funds.json'))
    edition = etfs['sessions'][-1]['date']
    names=('motion-screen','regional-flows','asset-rotation','top-five','world-film') if b'id="motion-screen"' in home else ('world-film','top-five')
    atlas=b'id="flow-atlas"' in home
    order=world_site.HOME_ORDER if atlas else (*names,'shift','markets','sectors','funds','details')
    english = fetch('en/')
    positions=([page.find(f'id="{name}"'.encode()) for name in order] for page in ((home,english) if atlas else (home,)))
    if (any(parts[0]<0 or parts!=sorted(set(parts)) for parts in positions)
            or briefing['sessions'][-1]['date']!=edition or funds['as_of']!=edition
            or len(funds['rows'])!=briefing['sessions'][-1]['sample']
            or markets['schema']!='gcfi-world-markets-v1'
            or not any(feed['series'] for key,feed in markets['feeds'].items() if key!='existing')
            or b'<html lang="en">' not in english or b'id="world-film"' not in english
            or b'hreflang="en"' not in home or b'hreflang="ja"' not in english
            or distribution.SEARCH_ORIGIN.encode()+b'en/' not in fetch('world-sitemap.xml')):
        raise ValueError('Published bilingual world market homepage is incomplete')
    if b'id="market-counts"' in home:
        relationship=json.loads(fetch('flow-price.json'))
        rates=json.loads(fetch('world-fx.json'))['rates']
        quarterly={row['market'] for feed in markets['feeds'].values() for row in feed['series']
                   if row['kind']=='portfolio' and row['frequency']=='quarterly' and row['direction']=='inbound'
                   and not row.get('aggregate') and any(p['value'] is not None for p in row['points'])}
        if (len(quarterly)<20 or relationship['as_of']!=edition or 'SOXX' not in relationship['series']
                or not {'EUR','JPY'}.issubset(rates)
                or any(b'id="flow-price-panel"' not in fetch(path) for path in ('analysis/','en/analysis/'))):
            raise ValueError('Comparable markets, exchange rates, or ETF relationship study missing from the release')
    if b'id="motion-screen"' in home:
        rotation.verify(json.loads(fetch(rotation.FILE)),edition,json.loads(fetch(rotation.REPLAY)) if atlas else None)
        for root in ('','en/'):
            for route,kind in [('regional-flows/','regional'),('asset-rotation/','assets')]:
                if f'data-flow-panel="{kind}"'.encode() not in fetch(root+route):
                    raise ValueError('Missing bilingual flow detail route')
        media=json.loads(fetch('media/flow-overview.json'))
        if (media['duration'],media['fps'],media['width'],media['height'],set(media['files']))!=(24,30,1920,1080,{'ja','en'}):
            raise ValueError('Bilingual flow overview media metadata is incomplete')
        for record in media['files'].values():
            data=fetch(record['path'])
            if b'ftyp' not in data[:64] or sha256(data).hexdigest()!=record['sha256']:
                raise ValueError('Bilingual flow overview media hash mismatch')
    if b'id="terminal-pulse"' in home:
        if b'id="terminal-pulse"' not in english or any(b'id="fund-directory"' not in fetch(path) for path in ('funds/','en/funds/')):
            raise ValueError('Bilingual fund directory route is missing')
        fund_directory.verify(json.loads(fetch(fund_directory.FILE)),json.loads(fetch(fund_directory.PRICES)),
                              etfs,json.loads(fetch('taiwan-market.json')))
    if independent_flows.ROUTE.encode() in home:
        independent = json.loads(fetch(independent_flows.FILE))
        expected = independent_flows.document(etfs, json.loads(fetch(priority_etf.FILE)), markets,
                                              json.loads(fetch('taiwan-market.json')))
        if (independent != expected or any(b'id="independent-flows"' not in fetch(prefix+independent_flows.ROUTE)
                                           for prefix in ('','en/'))):
            raise ValueError('Published independent ETF flows fail to reconcile')


def verify_live(base, revision):
    if not re.fullmatch(r'[0-9a-f]{40}',revision):
        raise ValueError('Pass the full verified release revision')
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
            distribution.validate_release(etfs,fetch,base.rstrip('/')+'/',with_media=True)
            priority_etf.verify(json.loads(fetch(priority_etf.FILE)), etfs, taiwan)
            charts = json.loads(fetch('etf-chart.json'))['series']
            context = json.loads(fetch('flow-context.json'))
            beginner = json.loads(fetch('market-start.json'))
            histories = json.loads(fetch('flow-history.json'))
            fresh = json.loads(fetch('market-freshness.json'))
            home = fetch('')
            world = b'id="world-film"' in home
            if world:
                verify_world_home(home,fetch,etfs)
                gauge=next(row for row in fresh['series'] if row['key']=='etfiq')
                if 'over_24h' in gauge:
                    for localized in (home,fetch('en/')):
                        timing=localized.partition(b'id="source-timing"')[2].split(b'</section>',1)[0]
                        if (not timing or timing.count(b'<tr><th scope="row">')!=8
                                or any(day and day.encode() not in timing
                                       for day in (gauge['date'],gauge['latest_expected']))):
                            raise ValueError('Published priority ETF timing panel disagrees with the snapshot')
            page = fetch('analysis.html') if world else home
            sections = [page.find(f'id="{name}"'.encode()) for name in (
                'market-start', 'fund-map', 'flow-summary', 'flow-ranking', 'flow-trends', 'flow-heatmap', 'detail-analysis')]
            if (not charts or not etfs['labels'] or sections[0] < 0 or sections != sorted(set(sections))
                    or not context['calendar'] or context['date'] != etfs['sessions'][-1]['date']
                    or beginner['date']!=context['date'] or histories['as_of']!=context['date']
                    or next(row['date'] for row in fresh['series'] if row['key']=='etfiq')!=context['date']
                    or not {'ecb','treasury'} <= fresh['references'].keys() or b'id="market-freshness"' not in page
                    or b'id="priority-etfs"' not in page or b'priority-etf.json' not in fetch('priority-etf.mjs')
                    or set(beginner['fund_ranks'])!={'in','out'}
                    or len(beginner['comparison'])!=3 or not histories['history']
                    or any(not item.get('ja') for item in etfs['labels'].values())):
                raise ValueError('Published homepage or Japanese names are incomplete')
            briefing = json.loads(fetch('reports/index.json'))
            if (briefing['as_of'] != etfs['sessions'][-1]['date'] or briefing['trade_status'] != 'NO TRADE'
                    or not fetch('reports/x.png').startswith(b'\x89PNG')
                    or any(b'ETFIQ' not in fetch(file) for file in ('reports/note.md', 'reports/weekly.md'))):
                raise ValueError('Published briefing or attribution disagrees')
            media = json.loads(fetch('media/index.json'))
            storyboard = json.loads(fetch('media/story.json'))
            structure = json.loads(fetch('reports/structure.json'))
            structure_text = fetch('reports/structure.md')
            if (structure['schema']!='flow-structure-v1' or structure['as_of']!=briefing['as_of']
                    or structure['accepted'] or len(structure['hypotheses'])!=8 or
                    b'NO TRADE' not in structure_text or b'ETFIQ' not in structure_text):
                raise ValueError('Published structural analysis is unavailable or not research-only')
            research = json.loads(fetch('reports/research.json'))
            if (media['status'] != 'ready' or media['as_of'] != briefing['as_of'] or research['accepted'] != 0
                    or 'Kokoro-82M' not in media.get('voice','') or len(research['candidates']) != 120
                    or b'NO TRADE' not in fetch('reports/research.md')):
                raise ValueError('Published media or research disagrees with the briefing')
            if (media['story_protocol'] != 'market-map-v1' or briefing['market_video']['date'] != media['as_of']
                    or storyboard['market'] != media['subject'] or storyboard['as_of'] != media['as_of']):
                raise ValueError('Published video has an inconsistent editorial subject')
            for name in ('x-video', 'vertical', 'documentary'):
                record = media['files'][name]
                expected = (1080, 1920) if name == 'vertical' else (1920, 1080)
                if (record['width'], record['height'], record['fps']) != (*expected, 30):
                    raise ValueError('Published video resolution or frame rate is out of specification')
                url = urljoin(base.rstrip('/')+'/', f'media/{name}.mp4?revision={revision}')
                with urlopen(Request(url, headers={'Range':'bytes=0-31'}), timeout=15) as response:
                    if b'ftyp' not in response.read(32) or response.headers.get_content_type() != 'video/mp4':
                        raise ValueError('Published MP4 did not return an iPhone-compatible header')
                if (not fetch(f'media/{name}.vtt').startswith(b'WEBVTT') or record['bytes'] < 10000
                        or world and not fetch(f'media/{name}.en.vtt').startswith(b'WEBVTT')):
                    raise ValueError('Published video metadata or caption missing')
            recent = json.loads(fetch('prospective-etf.json'))
            report = etfs['backtest']['prospective']
            if (recent['checked_at'] != report['checked_at'] or len(recent['observations']) != report['days']
                    or len(recent['cases']) != report['forecasts'] or recent['schema'] != 1
                    or briefing['forward']['observations_checked_at'] != recent['checked_at']):
                raise ValueError('Published forward ETF inputs disagree')
            if etfs['credit']['name'] != 'ETFIQ' or set(etfs.get('brokers', {})) != {'monex', 'rakuten'} or b'open-market' not in page:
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
    verify_live(os.environ['PAGE_URL'], os.getenv('GCFI_PUBLIC_REVISION') or os.environ['GITHUB_SHA'])
