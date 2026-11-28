"""Exercise the generated dashboard using iPhone-sized WebKit contexts."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

from playwright.sync_api import expect, sync_playwright


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, _format, *_args):
        pass


def check(base_url):
    with sync_playwright() as driver:
        browser = driver.webkit.launch()
        phone = driver.devices['iPhone 13']
        for orientation in ('portrait', 'landscape'):
            options = dict(phone)
            if orientation == 'landscape':
                width = phone['viewport']['width']
                height = phone['viewport']['height']
                options['viewport'] = {'width': height, 'height': width}
                options['screen'] = {'width': height, 'height': width}
            context = browser.new_context(**options, reduced_motion='reduce')
            page = context.new_page()
            errors = []
            page.on('pageerror', lambda error: errors.append(str(error)))
            page.goto(base_url)
            expect(page.locator('#trade')).to_have_text('NO TRADE')
            expect(page.get_by_role('table', name='資産別フローヒートマップ')).to_be_visible()
            assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth'), orientation
            page.locator('#window').select_option('1d')
            expect(page.locator('#ranking')).to_contain_text('欠測')
            page.locator('#window').select_option('4w')
            page.locator('#ranking button').first.tap()
            expect(page.get_by_role('dialog')).to_be_visible()
            expect(page.get_by_role('table', name='直近10件の観測値')).to_be_visible()
            page.get_by_role('button', name='閉じる').tap()
            page.locator('#tic-direction').select_option('1')
            page.locator('#tic-asset').select_option('treas')
            expect(page.locator('#tic-ranked button').first).to_be_visible()
            page.locator('#tic-ranked button').first.tap()
            expect(page.get_by_role('dialog')).to_contain_text('同月の保有残高')
            page.get_by_role('button', name='閉じる').tap()
            if page.get_by_role('table', name='米国 MMF の月次純設定額と純資産').count():
                expect(page.locator('#mmf-data')).to_contain_text('Prime 機関')
                page.locator('#mmf-data button').first.tap()
                expect(page.get_by_role('dialog')).to_contain_text('SEC 純資産原データ')
                page.get_by_role('button', name='閉じる').tap()
            page.locator('#kind').select_option('fx')
            page.locator('#search').fill('DEXJPUS')
            expect(page.locator('#monitor-results')).to_contain_text('米ドル／円')
            page.locator('#horizon').select_option('5')
            expect(page.get_by_role('table', name='独立検証の成績')).to_contain_text('Random Forest')
            expect(page.locator('#source-list')).to_contain_text('米財務省 TIC')
            assert not errors, errors
            context.close()
            print(f'iPhone 13 WebKit {orientation}: passed')
        browser.close()


if __name__ == '__main__':
    with ThreadingHTTPServer(('127.0.0.1', 0), partial(QuietHandler, directory=Path('dist'))) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            check(f'http://127.0.0.1:{server.server_port}/')
        finally:
            server.shutdown()
            thread.join()
