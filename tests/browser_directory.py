"""Directory checks at the explicitly supported viewport widths."""
from time import perf_counter

from playwright.sync_api import expect


def check_directory(browser, base):
    with browser.new_context() as context:
        response=context.request.get(base+'fund-directory.json')
        assert response.ok, 'Fund directory data missing'
        data=response.json()
        snapshot=context.request.get(base+'etf-open.json').json()['sessions'][-1]
        prices=context.request.get(base+'fund-directory-prices.json').json()
    ticker='SOXX'
    key=f'US:ETF:{ticker}'
    quoted=prices['rows'].get(key)
    count=len(data['rows'])
    assert count>=3000
    for width in (320,375,390,430,768,1440):
        for lang in ('ja','en'):
            mobile=width<=430
            viewport={'width':width,'height':850}
            with browser.new_context(viewport=viewport,screen=viewport,is_mobile=mobile,has_touch=mobile,
                                     locale='ja-JP' if lang=='ja' else 'en-US',reduced_motion='reduce') as context:
                page=context.new_page()
                errors=[]
                page.on('pageerror',lambda error:errors.append(str(error)))
                route=base+('' if lang=='ja' else 'en/')
                page.goto(route+'funds/',wait_until='domcontentloaded')
                expect(page.locator('#directory-rows details').first).to_be_visible(timeout=20000)
                assert page.locator('#directory-rows details').count()<=24
                assert page.evaluate('document.documentElement.scrollWidth <= document.documentElement.clientWidth'), (lang,width)
                search=page.locator('#directory-search')
                start=perf_counter()
                search.fill(ticker)
                row=page.locator(f'#directory-rows [data-fund="{key}"]')
                expect(row).to_be_visible(timeout=5000)
                assert (perf_counter()-start)*1000<5000
                flow=row.locator('.directory-flow b')
                original=snapshot['funds'][ticker]
                if original[2]=='ok':
                    assert float(flow.get_attribute('data-value'))==original[0]
                else:
                    expect(flow).to_have_text('—')
                toggle=page.locator('[data-directory-chart="price"]')
                (toggle.tap if mobile else toggle.click)()
                if quoted:
                    expect(row.locator('.directory-spark svg')).to_be_visible(timeout=15000)
                heading=row.locator('summary')
                (heading.tap if mobile else heading.click)()
                mark=row.locator('.directory-actions button')
                expect(mark).to_have_attribute('aria-pressed','false')
                (mark.tap if mobile else mark.click)()
                expect(mark).to_have_attribute('aria-pressed','true')
                page.locator('#directory-watch').check()
                expect(row).to_be_visible()
                page.locator('#directory-period').select_option('custom')
                page.locator('#directory-from').fill(snapshot['date'])
                page.locator('#directory-to').fill(snapshot['date'])
                if original[2]=='ok':
                    page.wait_for_function('([key,value]) => Number(document.querySelector(`[data-fund="${key}"] .directory-flow b`)?.dataset.value) === value',
                                           arg=[key,original[0]])
                classifier=page.locator('.directory-filter summary')
                (classifier.tap if mobile else classifier.click)()
                category=page.locator('[data-facet="industry"]')
                industry=next(f for f in data['rows'] if f['id']==key)['facets'][2]
                if industry:
                    category.select_option(industry[0]);expect(row).to_be_visible()
                if width==390:
                    for period in ('5d','1','3','6','ytd','12','1d'):
                        page.locator('#directory-period').select_option(period)
                        expect(row).to_be_visible()
                assert page.evaluate('document.documentElement.scrollWidth <= document.documentElement.clientWidth'), (lang,width,'expanded')
                assert page.locator('.terminal-nav a').count()>=9
                assert not errors,(lang,width,errors)
                print(f'Fund directory {lang} {width}px: passed',flush=True)
