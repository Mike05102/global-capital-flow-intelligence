from pathlib import Path
from tempfile import TemporaryDirectory
import json
import shutil
import unittest

from gcfi import commercial, distribution
from gcfi.etf_source import CREDIT

SOURCE = 'https://etfiq.com/data/flows/daily/latest.json'
AS_OF = '2026-11-25'


def sample():
    labels = {
        'SPY': {'name':'S&P 500 ETF','ja':'米国大型株ETF','country_ja':'米国'},
        'SOXX': {'name':'iShares Semiconductor ETF','ja':'米国半導体株ETF','sector_ja':'情報技術'},
        'A': {'name':'Japan A','ja':'日本株ETF','country_ja':'日本'},
        'B': {'name':'Japan B','ja':'日本株ETF','country_ja':'日本'},
        'C': {'name':'Japan C','ja':'日本株ETF','country_ja':'日本'},
        'D': {'name':'Japan D','ja':'日本株ETF','country_ja':'日本'},
    }
    days = ['2026-11-20','2026-11-23','2026-11-24',AS_OF]
    values = [
        {'SPY':[1,None,'ok'],'SOXX':[2,None,'ok'],'A':[10,None,'ok'],'B':[20,None,'ok'],'C':[30,None,'ok']},
        {'SPY':[2,None,'ok'],'SOXX':[3,None,'ok'],'A':[12,None,'ok'],'B':[22,None,'ok'],'C':[31,None,'ok']},
        {'SPY':[3,None,'ok'],'SOXX':[4,None,'ok'],'A':[13,None,'ok'],'B':[25,None,'ok'],'C':[33,None,'ok']},
        {'SPY':[4,None,'ok'],'SOXX':[10,None,'multi'],'A':[14,None,'ok'],'B':[25,None,'ok'],
         'C':[999,None,'held'],'D':[21,None,'ok']},
    ]
    return {'credit':CREDIT, 'source_state':'not_modified','labels':labels,
            'sessions':[{'date':day,'source':SOURCE,'retrieved_at':day+'T21:00:00+00:00','funds':funds}
                        for day,funds in zip(days,values,strict=True)]}


class DiscoveryTests(unittest.TestCase):
    def test_cohort_dates_and_eligibility(self):
        data=sample()
        rows={row['id']:row for row in distribution.compile_catalog(data)}
        japan=rows['country/japan']
        self.assertEqual(japan['latest']['usd'],60)
        self.assertEqual(japan['comparison']['sample'],2)
        self.assertEqual(japan['comparison']['change_usd'],1)
        fund=rows['fund/soxx']
        self.assertEqual(fund['latest']['observed_on'],'2026-11-24')
        self.assertIsNone(fund['history'][-1]['usd'])
        self.assertNotIn('country/us',rows)
        data['credit']={}
        with self.assertRaises(ValueError):
            distribution.compile_catalog(data)

    def test_embeds_and_feeds_are_attributed(self):
        data=sample()
        with TemporaryDirectory() as scratch:
            root=Path(scratch)
            shutil.copy('web/index.html',root/'index.html')
            distribution.export(root,data)
            distribution.validate_release(data,lambda name:(root/name).read_bytes(),deep=True)
            markup=(root/'flows/fund/soxx/index.html').read_text()
            self.assertIn('2026-11-24',markup)
            self.assertIn('公開に必要な観測がそろっていません',markup)
            self.assertNotIn('pagead2.googlesyndication.com',markup)


    def test_preserves_the_observation_date_of_retained_media(self):
        data = sample()
        with TemporaryDirectory() as scratch:
            root = Path(scratch)
            shutil.copy('web/index.html', root/'index.html')
            media = root/'media'
            media.mkdir()
            (media/'x-video.mp4').touch()
            manifest = {'status': 'ready', 'as_of': '2026-11-24',
                        'files': {'x-video': {'path': 'x-video.mp4', 'duration': 40}}}
            (media/'index.json').write_text(json.dumps(manifest))
            distribution.export(root, data)
            distribution.validate_release(data, lambda name: (root/name).read_bytes(), with_media=True)
            social = json.loads((root/'social.json').read_text())
            self.assertEqual(social['observed_on'], AS_OF)
            self.assertEqual(social['videos']['x-video']['as_of'], '2026-11-24')
            manifest['as_of'] = '2026-11-26'
            (media/'index.json').write_text(json.dumps(manifest))
            with self.assertRaisesRegex(ValueError, 'Social video links'):
                distribution.validate_release(data, lambda name: (root/name).read_bytes(), with_media=True)


class CommercialTests(unittest.TestCase):
    def test_approval_and_host_restrictions(self):
        for url in ('http://example.com','https://mike05102.github.io','https://x.test/foo','https://x.test?foo=bar'):
            with self.assertRaises(ValueError):
                commercial.host_base(url)
        with self.assertRaises(ValueError):
            commercial.approved({'placements':[]})
        with self.assertRaises(ValueError):
            commercial.approved({'owner_approved':True,'placements':[
                {'label':'example','kind':'rakuten','approved':True,'approval_ref':'review','url':'https://x.test/'}]})

    def test_preview_no_index_and_approved_designation(self):
        with TemporaryDirectory() as scratch:
            root=Path(scratch)
            source=root/'source'
            source.mkdir()
            (source/'social.json').write_text('{}')
            (source/'snapshot.json').write_text('{}')
            content=f'<head><link rel="canonical" href="{commercial.PUBLIC}"></head><main></main>'
            (source/'index.html').write_text(content)
            preview=root/'preview'
            commercial.prepare(source,preview,'https://gcfi.pages.dev')
            self.assertIn('noindex', (preview/'_headers').read_text())
            self.assertIn(commercial.PUBLIC,(preview/'index.html').read_text())
            self.assertFalse((preview/'ads.txt').exists())
            released=root/'commercial'
            approval={'owner_approved':True, 'placements':[{'label':'Example reading',
                    'kind':'rakuten','approved':True,'approval_ref':'fixture',
                    'url':'https://hb.afl.rakuten.co.jp/example/'}]}
            commercial.prepare(source,released,'https://gcfi.pages.dev',config=approval,activate=True)
            html=(released/'index.html').read_text()
            self.assertIn('https://gcfi.pages.dev/',html)
            self.assertIn('rel="sponsored noreferrer noopener"',html)
            self.assertNotIn('sponsored',(source/'index.html').read_text())
