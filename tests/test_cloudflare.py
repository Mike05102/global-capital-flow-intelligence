import hashlib
import io
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from zipfile import ZipFile

from gcfi import cloudflare, distribution
from test_distribution import sample


REVISION = 'a' * 40
RELEASE = {'revision': REVISION, 'built_at':'2026-11-30T00:00:00+00:00'}


class CloudflareTests(unittest.TestCase):
    def test_valid_release_becomes_ad_free_mirror(self):
        with TemporaryDirectory() as work:
            root = Path(work)
            source = root / 'release'
            source.mkdir()
            shutil.copy('web/index.html',source/'index.html')
            etfs = sample()
            distribution.write_json(source/'etf-open.json',etfs)
            distribution.write_json(source/'snapshot.json',RELEASE)
            distribution.write_json(source/'media/index.json',{'status':'ready','as_of':etfs['sessions'][-1]['date'],'files':{}})
            distribution.export(source,etfs)
            transfer = root / 'transfer'
            cloudflare.pack(source,transfer)
            index = cloudflare.read_json(transfer/'index.json')
            payload=b''.join((transfer/f'{part["sha256"]}.bin').read_bytes() for part in index['parts'])
            output = root/'preview'
            cloudflare.stage(index,io.BytesIO(payload),output)
            self.assertEqual(cloudflare.read_json(output/'snapshot.json'),RELEASE)
            self.assertTrue((output/'404.html').is_file())
            self.assertIn('X-Robots-Tag: noindex',(output/'_headers').read_text())
            self.assertIn(f'rel="canonical" href="{cloudflare.PUBLIC}"',(output/'index.html').read_text())
            self.assertFalse((output/distribution.GOOGLE_VERIFICATION_FILE).exists())
            self.assertTrue((source/distribution.GOOGLE_VERIFICATION_FILE).is_file())
            self.assertFalse((output/'ads.txt').exists())

    @patch('gcfi.cloudflare.download')
    def test_rejects_mixed_editions_and_corrupt_parts(self, download):
        data = b'known bytes'
        digest=hashlib.sha256(data).hexdigest()
        index={**RELEASE,'schema':1,'parts':[{'sha256':digest,'bytes':len(data)}]}
        download.side_effect=[json.dumps(index).encode()]
        with patch('gcfi.cloudflare.only_overlay_changes',return_value=False):
            with self.assertRaisesRegex(ValueError,'checked-out commit'):
                cloudflare.fetch_bundle('b' * 40)
        download.side_effect=[json.dumps(index).encode(),json.dumps({**RELEASE,'built_at':'later'}).encode()]
        with self.assertRaisesRegex(ValueError,'rolling out'):
            cloudflare.fetch_bundle(REVISION)
        download.side_effect=[json.dumps(index).encode(),json.dumps(RELEASE).encode(),data[:-1]+b'?']
        with self.assertRaisesRegex(ValueError,'checksum'):
            cloudflare.fetch_bundle(REVISION)

    @patch('gcfi.cloudflare.download')
    def test_missing_pages_export_uses_the_relay_for_the_same_edition(self, download):
        data = b'transferred release'
        digest = hashlib.sha256(data).hexdigest()
        manifest = json.dumps({**RELEASE,'schema':2,'parts':[{'sha256':digest,'bytes':len(data)}]}).encode()
        missing = HTTPError('https://example.org/index.json',404,'not found',{},None)
        download.side_effect = [missing,manifest,json.dumps(RELEASE).encode(),data]
        index,archive = cloudflare.fetch_bundle(REVISION)
        self.assertEqual(index['built_at'],RELEASE['built_at'])
        self.assertEqual(archive.read(),data)
        self.assertEqual([call.kwargs.get('origin') for call in download.call_args_list],
                         [None,cloudflare.RELAY,None,cloudflare.RELAY])
        download.side_effect = [missing,manifest,json.dumps({**RELEASE,'built_at':'later'}).encode()]
        with self.assertRaisesRegex(ValueError,'rolling out'):
            cloudflare.fetch_bundle(REVISION)

    def test_rejects_non_site_zip_members(self):
        payload=io.BytesIO()
        with ZipFile(payload,'w') as archive:
            archive.writestr('../outside.txt','test')
        with TemporaryDirectory() as work:
            with self.assertRaisesRegex(ValueError,'unsafe'):
                cloudflare.extract(payload,Path(work))

    @patch('gcfi.cloudflare.download')
    def test_direct_assets_must_match_the_export_fingerprint(self, download):
        data = b'video'
        info={'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()}
        download.return_value=data
        with TemporaryDirectory() as work:
            output=Path(work)
            cloudflare.fetch_direct({'media/vertical.mp4':info},output)
            self.assertEqual((output/'media/vertical.mp4').read_bytes(),data)
            download.return_value=b'other'
            with self.assertRaisesRegex(ValueError,'checksum'):
                cloudflare.fetch_direct({'media/vertical.mp4':info},output)

    @patch('gcfi.cloudflare.time.sleep')
    @patch('gcfi.cloudflare.download')
    def test_direct_asset_honors_a_bounded_retry_after(self, download, sleep):
        data=b'validated data'
        download.side_effect=[HTTPError('https://example.org/data',429,'rate limited',{'Retry-After':'3'},None),data]
        with TemporaryDirectory() as work:
            cloudflare.fetch_direct({'data.json':{'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()}},Path(work))
            self.assertEqual((Path(work)/'data.json').read_bytes(),data)
        sleep.assert_called_once_with(3)
