"""Exercise the generated dashboard using iPhone-sized WebKit contexts."""
import re
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

from playwright.sync_api import expect, sync_playwright

from browser_directory import check_directory


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, _format, *_args):
        pass


def check_distribution(context, base):
    page = context.new_page()
    page.goto(base+'flows/',wait_until='domcontentloaded')
    expect(page.get_by_role('heading',name='投資先・ファンドから探す')).to_be_visible()
    icon = context.request.get(base+'icons/app-192.png')
    assert icon.ok and icon.body().startswith(b'\x89PNG')
    page.get_by_role('link',name='日本',exact=True).tap()
    expect(page.get_by_role('heading',name='日本のETF資金フロー')).to_be_visible()
    expect(page.locator('link[rel="canonical"]')).to_have_attribute('href',re.compile('/flows/country/japan/$'))
    save = page.get_by_role('button',name='お気に入りに追加')
    save.tap()
    expect(page.get_by_role('button',name='お気に入りを解除')).to_have_attribute('aria-pressed','true')
    page.get_by_role('link',name='お気に入り',exact=True).tap()
    expect(page.locator('[data-watch]')).to_contain_text('日本')
    expect(page.locator('[data-watch-status]')).to_contain_text('更新の照合済み')
    page.evaluate("""() => {
      const key = 'gcfi-discovery-observed-v1';
      const previous = JSON.parse(localStorage.getItem(key));
      previous['country/japan'] += '|older edition';
      localStorage.setItem(key, JSON.stringify(previous));
    }""")
    page.get_by_role('button',name='更新を確認').tap()
    expect(page.locator('[data-watch-status]')).to_contain_text('更新あり')
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    embed = context.new_page()
    embed.set_content(f'<iframe title="外部埋め込み" src="{base}embed/country/japan/heatmap/" width="285"></iframe>')
    expect(embed.frame_locator('iframe').get_by_text('Powered by GCFI')).to_be_visible()
    expect(embed.frame_locator('iframe').get_by_role('link',name='ETFIQ')).to_be_visible()
    embed.close()
    page.goto(base+'share/',wait_until='domcontentloaded')
    expect(page.get_by_role('link',name='共有用画像を保存')).to_be_visible()
    expect(page.get_by_role('link',name='TikTok・YouTube Shorts向け縦型動画')).to_be_visible()
    assert context.request.get(base+'app.webmanifest').json()['scope']=='./'
    page.goto(base+'measurement/',wait_until='domcontentloaded')
    expect(page.get_by_role('spinbutton',name='Google検索表示回数')).to_have_attribute('placeholder','未計測')
    expect(page.locator('#measure-actions')).to_contain_text('記録はありません')
    page.close()


def check_world(browser, options, base):
    for locale, title in [('ja-JP','世界の資金フロー'),('en-US','Global capital flows')]:
        context=browser.new_context(**options, locale=locale, reduced_motion='reduce')
        page=context.new_page()
        errors=[]
        page.on('pageerror',lambda error:errors.append(str(error)))
        page.goto(base)
        expect(page.get_by_role('heading',name=title)).to_be_visible()
        expect(page.locator('#terminal-pulse')).to_be_in_viewport()
        expect(page.locator('.quick-rank.in li').first).to_be_in_viewport()
        expect(page.locator('.quick-rank.out li').first).to_be_in_viewport()
        left, right = [page.locator(f'.quick-rank.{side}').bounding_box() for side in ('in','out')]
        assert left['y']==right['y'] and left['x']+left['width']<=right['x']
        expect(page.locator('.quick-funds li')).to_have_count(6)
        expect(page.locator('.quick-allocations li').first).to_be_visible()
        timing=page.locator('#source-timing')
        health=context.request.get(base+'market-freshness.json').json()
        flow=next(row for row in health['series'] if row['key']=='etfiq')
        expect(timing).to_contain_text(flow['date'])
        expect(timing).to_contain_text(flow['latest_expected'])
        timing.locator('summary').tap()
        expect(timing.locator('tbody tr')).to_have_count(8)
        ibi=timing.locator('tbody tr').filter(has=page.get_by_role('link',name='IBIT',exact=True))
        if 'IBIT' in health['indices']:
            expect(ibi.locator('td').nth(1)).to_contain_text(health['indices']['IBIT']['date'])
        independent=timing.get_by_role('link',name='独自算出の対象と公的発行統計' if locale=='ja-JP'
                                       else 'Independent estimate coverage and official issuance')
        expect(independent).to_be_visible()
        route=base+('en/' if locale=='en-US' else '')+'independent-flows/'
        supplement=context.new_page()
        supplement.goto(route,wait_until='domcontentloaded')
        expect(supplement.locator('#independent-flows')).to_be_visible()
        expect(supplement.get_by_role('rowheader',name=re.compile('^SPY'))).to_be_visible()
        assert supplement.evaluate('document.documentElement.scrollWidth <= innerWidth')
        supplement.close()
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        timing.locator('summary').tap()
        expect(page.locator('.motion-headline')).to_be_visible()
        expect(page.locator('.motion-signals > div')).to_have_count(2)
        expect(page.locator('#motion-play')).to_have_attribute('aria-pressed','false')
        page.locator('#motion-play').tap()
        expect(page.locator('#motion-play')).to_have_attribute('aria-pressed','true')
        page.locator('#motion-play').tap()
        page.locator('[data-cut="1"]').tap()
        expect(page.locator('#motion-screen svg').first).to_be_visible()
        atlas=page.locator('#flow-atlas')
        nodes=atlas.locator('.fund-map-node')
        expect(nodes.first).to_be_visible(timeout=20000)
        first=nodes.first
        key=first.get_attribute('data-key')
        coords=first.evaluate('(n) => [parseFloat(n.style.left),parseFloat(n.style.top)]')
        canvas=atlas.locator('canvas')
        size=canvas.bounding_box()
        canvas.tap(position={'x':size['width']*coords[0]/100,'y':size['height']*coords[1]/100-30})
        expect(atlas.locator('#atlas-detail h3')).to_contain_text(key)
        expect(page.locator('#atlas-history-note')).to_contain_text(key)
        for mode in ('country','region','sector','asset','theme','fund'):
            atlas.locator('#atlas-mode').select_option(mode)
            expect(nodes.first).to_be_visible()
        atlas.locator('#atlas-speed').select_option('2')
        slider=atlas.locator('#atlas-day')
        initial=slider.input_value()
        if int(initial)>0:
            slider.evaluate('(n)=>{n.value=Number(n.value)-1;n.dispatchEvent(new Event("input"));}')
            expect(slider).not_to_have_value(initial)
        atlas.locator('#atlas-play').tap()
        expect(atlas.locator('#atlas-play')).to_have_attribute('aria-pressed','true')
        atlas.locator('#atlas-play').tap()
        expect(atlas.locator('#atlas-play')).to_have_attribute('aria-pressed','false')
        page.locator('#top-rank button').first.tap()
        expect(page.locator('#atlas-history-chart .balance-column').first).to_be_visible()
        regional=page.locator('#regional-flows')
        expect(regional.locator('button.motion-edge')).to_have_count(6)
        regional.locator('button.motion-edge').first.tap()
        expect(regional.locator('.motion-detail a')).to_have_attribute('href',re.compile('^https://'))
        filters=regional.locator('.motion-filters').first.locator('select')
        filters.nth(2).select_option('tic-us')
        expect(regional.locator('.motion-arrow').first).to_be_visible()
        filters.nth(1).select_option('positions')
        expect(regional.locator('.motion-endpoint').first).to_be_visible()
        expect(regional.locator('.motion-arrow')).to_have_count(0)
        filters.nth(1).select_option('valuation')
        expect(regional.locator('.motion-bar-row').first).to_be_visible()
        expect(regional.locator('svg')).to_have_count(0)
        filters.nth(1).select_option('portfolio')
        filters.first.select_option('weekly')
        expect(regional.locator('.motion-unlinked').first).to_be_visible()
        expect(regional.locator('svg')).to_have_count(0)
        assets=page.locator('#asset-rotation')
        assert assets.locator('.motion-bar-row').count()>=6
        assets.locator('.motion-replay summary').tap()
        replay=assets.locator('.motion-replay')
        expect(replay.locator('input')).to_have_attribute('max',re.compile('[1-9]'))
        old=replay.locator('output').inner_text()
        replay.locator('input').evaluate('(n)=>{n.value=0;n.dispatchEvent(new Event("input"));}')
        expect(replay.locator('output')).not_to_have_text(old)
        assets.locator('select').first.select_option('JP')
        expect(assets.locator('.motion-bar-row')).to_have_count(2)
        if assets.locator('select').first.locator('option[value="TW"]').count():
            assets.locator('select').first.select_option('TW')
            expect(assets.locator('.motion-bar-row').first).to_be_visible()
        page.locator('#archive-film > summary').tap()
        expect(page.locator('#film-lists li').first).to_be_visible()
        expect(page.locator('#film-play')).to_have_attribute('aria-pressed','false')
        page.locator('#film-play').tap()
        expect(page.locator('#film-play')).to_have_attribute('aria-pressed','true')
        page.locator('#film-play').tap()
        page.locator('[data-stage="fund"]').tap()
        expect(page.locator('[data-stage="fund"]')).to_have_attribute('aria-pressed','true')
        dates=page.locator('#film-date option')
        if dates.count()>1:
            old=dates.nth(1).get_attribute('value')
            page.locator('#film-date').select_option(old)
            expect(page.locator('#film-date')).to_have_value(old)
        page.locator('#market-grid').scroll_into_view_if_needed()
        expect(page.locator('#market-coverage')).not_to_be_empty(timeout=20000)
        monthly=page.locator('#market-counts')
        expect(page.locator('#market-period')).to_have_value('latest')
        assert int(monthly.get_attribute('data-shown'))>=20, locale
        page.get_by_role('button',name='証券投資 · 四半期' if locale=='ja-JP' else 'Portfolio · quarterly',exact=True).tap()
        expect(page.locator('#market-period')).to_have_value('latest')
        assert int(monthly.get_attribute('data-shown'))>=20, locale
        current=context.request.get(base+'world-markets.json').json()
        partner_dates={row['market']:{p['observed_on'] for p in row['points'] if p['value'] is not None}
                       for feed in current['feeds'].values() for row in feed['series']
                       if row['market'] in ('DE','HK') and (row['kind'],row['frequency'],row['direction'])==('portfolio','quarterly','inbound')}
        day=max(partner_dates['DE'] & partner_dates['HK'])
        page.locator('#market-period').select_option(day)
        assert set(page.locator('#market-grid [data-observed]').evaluate_all('(rows) => rows.map((row) => row.dataset.observed)'))=={day}
        for code in ('DE','HK'):
            market=page.locator(f'#market-grid [data-market="{code}"]')
            if not market.count():
                page.locator('#market-grid').get_by_role('button',name='さらに表示' if locale=='ja-JP' else 'Show more',exact=True).tap()
            market.tap()
            page.get_by_role('button',name='比較に追加' if locale=='ja-JP' else 'Add to comparison').tap()
        expect(page.locator('#market-compare h4')).to_have_count(2)
        page.locator('#market-compare select').nth(2).select_option('USD')
        expect(page.locator('#market-compare h4').last).to_contain_text('USD')
        page.locator('#market-tabs button').last.tap()
        page.locator('#market-search').fill('TW')
        expect(page.locator('#market-grid button').first).to_be_visible()
        page.locator('#fund-search').fill('ZZZ_FUND_MISSING')
        expect(page.locator('#fund-list button')).to_have_count(0)
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'), locale
        page.locator('a[data-language]').first.tap()
        expect(page.get_by_role('heading',name='Global capital flows' if locale=='ja-JP' else '世界の資金フロー')).to_be_visible()
        if locale=='en-US' and context.request.get(base+'en/watch/').ok:
            page.goto(base+'en/flows/country/japan/')
            page.get_by_role('button',name='Add to watchlist').tap()
            page.goto(base+'en/watch/')
            expect(page.locator('[data-watch]')).to_contain_text('Japan')
        page.goto(base+('analysis/' if locale=='ja-JP' else 'en/analysis/')+'?ticker=SOXX')
        expect(page.locator('#flow-price-panel .quadrant-count')).to_have_count(4)
        expect(page.locator('#flow-price-panel canvas')).to_have_attribute('role','img')
        expect(page.locator('#flow-price-panel h3')).to_contain_text('SOXX')
        page.locator('#flow-price-panel select').nth(2).select_option('4')
        expect(page.locator('#flow-price-panel table').nth(1).locator('tbody tr')).to_have_count(6)
        rule=page.locator('#flow-price-panel select').nth(2)
        if rule.locator('option[value="large_in_down"]').count():
            rule.select_option('large_in_down')
            expect(page.locator('#flow-price-panel h3')).to_contain_text('SOXX')
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'), locale
        page.set_viewport_size({'width':320,'height':670})
        try:
            page.wait_for_function('document.documentElement.scrollWidth <= innerWidth',timeout=8000)
        except Exception:
            print(locale,page.evaluate("""() => ({
              width: innerWidth, scroll: document.documentElement.scrollWidth,
              offenders: [...document.querySelectorAll('main *')].filter(element =>
                !element.closest('.world-scroll') && element.getBoundingClientRect().right > innerWidth + 1
              ).slice(0,16).map(element => [element.tagName, element.id, element.className.baseVal || element.className])
            })"""),flush=True)
            raise
        assert not errors, (locale,errors)
        context.close()


def check(base_url):
    with sync_playwright() as driver:
        browser = driver.webkit.launch()
        check_directory(browser,base_url)
        phone = driver.devices['iPhone 13']
        narrow=dict(phone,viewport={'width':320,'height':670},screen={'width':320,'height':670})
        with browser.new_context(**narrow,locale='en-US',reduced_motion='reduce') as context:
            page=context.new_page()
            page.goto(base_url+'en/')
            regional=page.locator('#regional-flows .motion-filters').first.locator('select')
            regional.nth(1).select_option('valuation')
            expect(regional.nth(2)).to_have_value('tic-valuation-inbound')
            assets=page.locator('#asset-rotation .motion-filters').first.locator('select')
            if assets.first.locator('option[value="TW"]').count():
                assets.first.select_option('TW')
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'), 'English flow filters overflow at 320px'
        for orientation in ('portrait', 'landscape'):
            options = dict(phone)
            if orientation == 'landscape':
                width = phone['viewport']['width']
                height = phone['viewport']['height']
                options['viewport'] = {'width': height, 'height': width}
                options['screen'] = {'width': height, 'height': width}
            check_world(browser,options,base_url)
            context = browser.new_context(**options, reduced_motion='reduce')
            page = context.new_page()
            errors = []
            page.on('pageerror', lambda error: errors.append(str(error)))
            page.goto(base_url+'analysis.html')
            expect(page.get_by_role('heading',name='お金はどこへ向かった？')).to_be_visible(timeout=5000)
            expect(page.locator('#mode-simple')).to_have_attribute('aria-pressed','true')
            expect(page.get_by_role('heading',name='資金が集まった先')).to_be_visible(timeout=30000)
            expect(page.get_by_role('heading',name='資金が離れた先')).to_be_visible()
            expect(page.locator('#starter-funds article').first).to_be_in_viewport(ratio=.15)
            expect(page.locator('#starter-funds article').last).to_be_in_viewport(ratio=.15)
            expect(page.locator('#fresh-state')).to_contain_text('米国ETF推定')
            expect(page.locator('#fresh-gauges')).to_contain_text('ECB参考換算')
            expect(page.locator('#priority-date')).to_contain_text('米国の直近取引終了日')
            page.locator('#priority-all summary').tap()
            expect(page.locator('#priority-all')).to_have_attribute('open','')
            expect(page.locator('#priority-table thead th').last).to_have_text('同日の2手法比較')
            page.locator('#priority-filter').select_option('pending')
            expect(page.locator('#priority-table [data-state^="current_"]')).to_have_count(0)
            page.locator('#priority-filter').select_option('current')
            expect(page.locator('#priority-table [data-state="delayed"]')).to_have_count(0)
            expect(page.locator('#priority-table [data-state="missing"]')).to_have_count(0)
            page.locator('#priority-all summary').tap()
            exchange_summary=page.locator('#priority-exchange > summary')
            exchange_summary.tap()
            expect(page.locator('#priority-exchange-data')).to_contain_text('投資主体別買い越し・売り越し')
            expect(page.locator('#priority-tpex-estimate')).to_contain_text('発行口数の前回差')
            delayed_nav=page.locator('#priority-tpex-estimate details')
            if delayed_nav.count():
                delayed_nav.locator('summary').tap()
                expect(delayed_nav).to_have_attribute('open','')
                expect(delayed_nav.get_by_role('link')).to_have_attribute('href',re.compile('^https://www.tpex.org.tw/'))
                delayed_nav.locator('summary').tap()
            exchange_summary.tap()
            expect(page.locator('#starter-ranks button')).to_have_count(10)
            expect(page.locator('#starter-rotation article')).to_have_count(3)
            expect(page.locator('#starter-changes article')).to_have_count(3)
            expect(page.locator('#starter-time')).to_contain_text('観測日')
            page.locator('#starter-glossary summary').tap()
            expect(page.locator('#starter-glossary')).to_contain_text('流入額から流出額を引いた金額')
            page.locator('#starter-glossary summary').tap()
            expect(page.get_by_role('heading',name='動的資金フローマップ')).to_be_visible()
            expect(page.locator('#detail-analysis')).not_to_have_attribute('open','')
            expect(page.get_by_text('NO TRADE',exact=True).first).not_to_be_visible()
            expect(page.locator('#map-pool')).to_have_text('仮想資金プール')
            nodes = page.locator('#fund-map-nodes button')
            expect(nodes.first).to_contain_text('（')
            assert nodes.count() >= 10
            nodes.first.tap()
            expect(page.locator('#flow-chart-fund option:checked')).to_contain_text('（')
            expect(page.locator('#flow-charts h3')).to_have_count(4)
            expect(page.locator('#flow-window-chart strong')).to_have_count(5)
            page.get_by_role('button',name='お気に入りに登録').tap()
            page.locator('#starter-saved summary').tap()
            expect(page.locator('#starter-bookmarks .starter-list-item')).to_have_count(1)
            page.locator('#starter-save-theme').tap()
            expect(page.locator('#starter-bookmarks .starter-list-item')).to_have_count(2)
            assert page.evaluate("JSON.parse(localStorage.getItem('gcfi-starter-preferences-v1')).themes.length") == 1
            page.locator('#starter-saved summary').tap()
            page.locator('#open-mode').select_option('region')
            page.locator('#map-alternative-key button').first.tap()
            expect(page.locator('#open-mode')).to_have_value('sector')
            expect(page.locator('#map-scope')).to_be_visible()
            page.locator('#map-scope').tap()
            page.locator('#open-mode').select_option('fund')
            page.locator('#open-order').select_option('in')
            nodes.first.tap()
            picked = page.locator('#flow-chart-fund').input_value()
            expect(page.locator(f'#open-results tr.map-picked [data-open-ticker="{picked}"]')).to_be_visible()
            page.locator('#open-order').select_option('absolute')
            expect(page.locator('#flow-ranking-bars button').first).to_be_visible()
            expect(page.get_by_role('columnheader',name='ファンド規模（概算）')).to_be_visible()
            expect(page.locator('#open-results tr').first).to_contain_text('平常比')
            expect(page.get_by_role('columnheader',name='13週間')).to_be_visible()
            page.locator('#flow-currency').select_option('JPY')
            expect(page.locator('#flow-currency-note')).to_contain_text('参考円換算')
            expect(page.locator('#fund-map-nodes .node-amount').first).to_contain_text('円')
            page.locator('#flow-currency').select_option('USD')
            for dimension in ('country_ja','region_ja','sector_ja','segment_ja','asset_ja','strategy_ja','maturity_ja'):
                page.locator('#flow-heat-group').select_option(dimension)
                expect(page.locator('#flow-heat-grid .brief-cell').first).to_be_visible()
            cell = page.locator('#flow-heat-grid button').first
            cell.tap()
            expect(page.locator('#open-filter-note')).to_contain_text('で絞り込み')
            cell.tap()
            expect(page.locator('#open-filter-note')).not_to_contain_text('で絞り込み')
            page.locator('#flow-period-details > summary').tap()
            page.locator('#flow-reference-period').select_option('四半期')
            expect(page.get_by_role('table',name='公表系列の履歴')).to_be_visible()
            page.locator('#flow-period-details > summary').tap()
            page.locator('#detail-analysis > summary').tap()
            expect(page.locator('#mode-detailed')).to_have_attribute('aria-pressed','true')
            expect(page.get_by_role('columnheader',name='52週間')).to_be_visible()
            expect(page.get_by_role('heading', name='世界の資金フロー通信')).to_be_visible()
            if page.locator('#brief-body').count():
                expect(page.get_by_role('link', name='X向け画像')).to_be_visible()
                page.locator('#brief-dimension').select_option('region')
                expect(page.locator('#brief-heat')).not_to_be_empty()
                first_rule = page.locator('#brief-patterns summary').first
                first_rule.tap()
                expect(page.locator('#brief-patterns details').first).to_contain_text('方向一致')
                expect(page.locator('#brief-image')).to_have_attribute('src', './reports/x.png')
                expect(page.get_by_role('link', name='パターン研究レポート')).to_be_visible()
                expect(page.locator('#brief-discovery')).to_contain_text('120 条件')
                expect(page.locator('#film-format')).to_be_enabled()
                expect(page.locator('#film-finding')).to_contain_text('米国上場ETF市場')
                media = context.request.get(base_url+'media/index.json').json()
                report = context.request.get(base_url+'reports/index.json').json()
                if report.get('market_video', {}).get('date') != media['as_of']:
                    expect(page.locator('#film-finding')).to_contain_text(media['as_of'])
                    expect(page.locator('#film-finding')).to_contain_text('収録版')
                    expect(page.locator('#film-finding')).not_to_contain_text('推定純流入')
                expect(page.get_by_role('table', name='構造仮説の独立比較').locator('tbody tr')).to_have_count(8)
                page.locator('#film-format').select_option('vertical')
                expect(page.locator('#film-player')).to_have_attribute('src', './media/vertical.mp4')
                expect(page.locator('#film-status')).to_contain_text('1080×1920')
                expect(page.locator('#film-download')).to_be_visible()
                page.locator('#film-format').select_option('documentary')
                expect(page.locator('#film-status')).to_contain_text('3分')
            expect(page.locator('#trade')).to_have_text('NO TRADE')
            expect(page.get_by_role('table', name='資産別フローヒートマップ')).to_be_visible()
            assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth'), orientation
            expect(page.locator('#flow-week')).to_be_enabled()
            before = page.locator('#flow-period').inner_text()
            page.locator('#flow-week').select_option(index=1)
            expect(page.locator('#flow-period')).not_to_have_text(before)
            expect(page.get_by_role('table', name='米ドル流動性指標')).to_be_visible()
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
                expect(page.locator('#rotation-month')).to_be_visible()
                page.locator('#rotation-month').select_option(index=1)
                expect(page.locator('#rotation-data')).not_to_be_empty()
                page.locator('#mmf-data button').first.tap()
                expect(page.get_by_role('dialog')).to_contain_text('SEC 純資産原データ')
                page.get_by_role('button', name='閉じる').tap()
            page.locator('#kind').select_option('fx')
            page.locator('#search').fill('DEXJPUS')
            expect(page.locator('#monitor-results')).to_contain_text('米ドル／円')
            page.locator('#search').fill('')
            page.locator('#kind').select_option('spot')
            if page.locator('#monitor-results button').count():
                page.locator('#monitor-results button').first.tap()
                expect(page.get_by_role('dialog')).to_contain_text('掲載版の公表日')
                page.get_by_role('button', name='閉じる').tap()
            page.locator('#horizon').select_option('5')
            expect(page.get_by_role('table', name='独立検証の成績')).to_contain_text('Random Forest')
            expect(page.locator('#source-list')).to_contain_text('米財務省 TIC')
            # Synthetic values test local file selection only. They are never built into the site.
            csv = ('1306,TEST ONLY\n'
                   'Date,ETF Net Asset (Total),Shares Outstanding,Net Asset Value (per Share),'
                   'ETF Net Asset Value (per Share) (Dividend-included)\n'
                   '20250106,1000,100,10,10\n20250107,1100,110,10,10\n')
            page.locator('#etf-files').set_input_files({'name': 'test-only.csv', 'mimeType': 'text/csv',
                                                       'buffer': csv.encode()})
            expect(page.get_by_role('table', name='ETF の推定流入率ランキング')).to_contain_text('10.00%')
            expect(page.get_by_role('table', name='ETF 独立期間のモデル比較')).to_be_visible()
            page.locator('#etf-play').tap()
            expect(page.locator('#etf-day')).to_have_js_property('value', '2025-01-07')
            if page.get_by_role('table', name='世界 ETF フローランキング').count():
                page.locator('#open-mode').select_option('sankey')
                expect(page.locator('#open-mode')).to_have_value('sankey')
                page.locator('#open-mode').select_option('sector')
                expect(page.locator('#open-mode')).to_have_value('sector')
                expect(page.get_by_role('heading', name='ETF フローの個別株への波及')).to_be_visible()
                expect(page.get_by_role('heading', name='ETF 予測の独立検証')).to_be_visible()
                expect(page.get_by_role('heading', name='初回観測時刻による前向き検証')).to_be_visible()
                expect(page.get_by_role('link', name='観測・検証の記録')).to_have_attribute('href', './prospective-etf.json')
                expect(page.get_by_role('table', name='機関投資家の 13F 報告')).to_contain_text('Bridgewater')
                page.locator('#open-mode').select_option('equity')
                equity = page.locator('#open-lookthrough [data-equity]')
                if equity.count():
                    equity.first.tap()
                    expect(page.get_by_role('table', name='ETF 別の推定寄与')).to_be_visible()
                    page.locator('#open-close').tap()
                page.locator('#open-mode').select_option('region')
                expect(page.locator('#open-mode')).to_have_value('region')
                page.locator('#open-search').fill('SOXX')
                expect(page.get_by_role('table', name='世界 ETF フローランキング')).to_contain_text('SOXX')
                page.locator('#open-results').get_by_role('button', name=re.compile(r'^SOXX（米国半導体株ETF）$')).tap()
                expect(page.get_by_role('table', name='ファンドの収録履歴')).to_be_visible()
                expect(page.get_by_role('table', name='推定フローの集計')).to_be_visible()
                broker = page.get_by_role('table', name='国内証券会社の現物取扱確認')
                expect(broker).to_contain_text('マネックス証券')
                expect(broker).to_contain_text('楽天証券')
                page.locator('#open-close').tap()
                await_days = page.locator('#open-time').get_attribute('max')
                if await_days and int(await_days) > 0:
                    newest = page.locator('#open-day').evaluate('(node) => node.value')
                    page.locator('#open-play').tap()
                    expect(page.locator('#open-day')).not_to_have_js_property('value', newest)
                    page.get_by_role('button', name='停止', exact=True).tap()
                    selected = page.locator('#open-day').evaluate('(node) => node.value')
                    expect(page.locator('#open-lookthrough')).to_contain_text(selected)
            assert not errors, errors
            check_distribution(context,base_url)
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
