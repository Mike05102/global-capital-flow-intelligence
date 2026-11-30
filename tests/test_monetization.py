from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from gcfi.monetization import approved_link, configure_preview

AFFILIATE = ('<a href="https://hb.afl.rakuten.co.jp/hgc/test/?pc=foo&amp;link_type=text" '
             'target="_blank" style="word-wrap:break-word;" >資金フローの書籍</a>')
PUBLISHER = 'pub-0000000000000000'


class MonetizationTests(TestCase):
    def setUp(self):
        work = TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.site = Path(work.name)
        self.home = self.site / 'index.html'
        self.home.write_text('<html><head></head><body><footer>GCFI</footer></body></html>', encoding='utf-8')
        self.data = self.site / 'snapshot.json'
        self.data.write_bytes(b'{"test_fixture":true}')

    def prepare(self, variables):
        with patch.dict('os.environ', variables, clear=True):
            configure_preview(self.site)
        self.assertEqual(self.data.read_bytes(), b'{"test_fixture":true}')
        home = self.home.read_text(encoding='utf-8')
        self.assertNotIn('adsbygoogle', home)
        self.assertNotIn('googlesyndication', home)
        self.assertIn('./privacy/', home)
        return home

    def test_blank_settings_keep_site_free_of_advertising(self):
        home = self.prepare({})
        self.assertNotIn('google-adsense-account', home)
        self.assertFalse((self.site / 'ads.txt').exists())
        self.assertFalse((self.site / 'resources').exists())
        self.assertTrue((self.site / 'privacy' / 'index.html').is_file())

    def test_adsense_ownership_and_unchanged_rakuten_link(self):
        home = self.prepare({'GCFI_ADSENSE_PUBLISHER': 'ca-' + PUBLISHER,
                             'GCFI_RAKUTEN_APPROVED_HTML': AFFILIATE})
        self.assertIn(f'<meta name="google-adsense-account" content="ca-{PUBLISHER}">', home)
        self.assertEqual((self.site / 'ads.txt').read_text(encoding='ascii'),
                         f'google.com, {PUBLISHER}, DIRECT, f08c47fec0942fa0\n')
        self.assertIn('./resources/', home)
        self.assertNotIn(AFFILIATE, home)
        resources = (self.site / 'resources' / 'index.html').read_text(encoding='utf-8')
        self.assertIn(AFFILIATE, resources)
        self.assertIn('広告・PR', resources)
        self.assertIn('noindex,nofollow', resources)

    def test_invalid_optional_values_leave_market_edition_online(self):
        with patch('builtins.print') as info:
            home = self.prepare({'GCFI_ADSENSE_PUBLISHER': 'bad-publisher',
                                 'GCFI_RAKUTEN_APPROVED_HTML': '<script>bad-link</script>'})
        self.assertNotIn('google-adsense-account', home)
        self.assertFalse((self.site / 'ads.txt').exists())
        self.assertFalse((self.site / 'resources').exists())
        self.assertNotIn('bad-publisher', str(info.call_args_list))
        self.assertNotIn('bad-link', str(info.call_args_list))

    def test_only_one_official_text_link_is_allowed(self):
        self.assertEqual(approved_link(AFFILIATE + '\n'), AFFILIATE + '\n')
        for invalid in (AFFILIATE * 2, AFFILIATE.replace('https:', 'http:'),
                        AFFILIATE.replace('hb.afl.rakuten.co.jp', 'example.org'),
                        AFFILIATE.replace('hb.afl.rakuten.co.jp', 'hb.afl.rakuten.co.jp@example.org'),
                        AFFILIATE.replace('target=', 'onclick='),
                        AFFILIATE.replace('資金フローの書籍', '<img src=x>'),
                        AFFILIATE.replace('資金フローの書籍', ''),
                        AFFILIATE.replace('word-wrap:break-word;', 'display:none'),
                        AFFILIATE + '<!-- extra -->'):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                approved_link(invalid)


    def test_search_routes_on_verified_commercial_host(self):
        from gcfi.commercial import PUBLIC
        base = 'https://global-capital-flow-intelligence.pages.dev/'
        (self.site / '_headers').write_text('/*\n  X-Robots-Tag: noindex, follow\n')
        (self.site / 'sitemap.xml').write_text(
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"><url><loc>'
            + PUBLIC + '</loc></url></urlset>')
        self.home.write_text('<html><head><link rel="canonical" href="' + PUBLIC
                             + '"><meta name="robots" content="noindex,follow"></head>'
                             '<body><footer>GCFI</footer></body></html>')
        private = self.site / 'embed'
        private.mkdir()
        (private / 'index.html').write_text('<html><head></head></html>')
        home = self.prepare({'GCFI_ADSENSE_PUBLISHER': PUBLISHER})
        self.assertIn('href="' + base + '"', home)
        self.assertNotIn('noindex', home)
        self.assertIn(base, (self.site / 'sitemap.xml').read_text())
        self.assertNotIn('noindex', (self.site / '_headers').read_text())
        self.assertIn('noindex', (private / 'index.html').read_text())
