"""Bilingual first-view content for the flow overview and detail panels."""
from html import escape as h

REGIONS = {'asia':('アジア','Asia'),'north-america':('北米','North America'),
           'latin-america':('中南米','Latin America'),'oceania':('大洋州','Oceania'),
           'europe':('欧州','Europe'),'middle-east':('中東','Middle East'),'africa':('アフリカ','Africa')}
NAMES = {'JP':('日本','Japan'),'CA':('カナダ','Canada'),'US':('米国','United States'),
         'GB':('英国','United Kingdom'), **REGIONS}
ROUTES = {
    'regional':('regional-flows/','地域間の資金移動','Capital flows between regions'),
    'assets':('asset-rotation/','資産間のローテーション','How money is shifting across assets'),
}


def money(value, currency, ja):
    if ja:
        return f'{abs(value)/1e8:,.2f}'.rstrip('0').rstrip('.')+{'USD':'億米ドル','JPY':'億円','CAD':'億カナダドル'}.get(currency,'億'+currency)
    scale,unit=(1e9,'bn') if abs(value)>=1e9 else (1e6,'m')
    return f'{currency} {abs(value)/scale:,.2f}'.rstrip('0').rstrip('.')+' '+unit


def leaders(frame):
    return (next((row for row in frame['rows'] if row['value']>0),None),
            next((row for row in frame['rows'] if row['value']<0),None)) if frame else (None,None)


def hero(board, ja):
    t=lambda j,e:j if ja else e
    etf=next((f for f in board['assets'] if f['key']=='etf-week'),None) or next((f for f in board['assets'] if f['key']=='etf-day'),None)
    routes=next((f for f in board['regional'] if f['key']=='jp-region'),None) or next((f for f in board['regional'] if f['view']=='routes'),None)
    incoming,outgoing=leaders(etf)
    index=0 if ja else 1
    if incoming and outgoing:
        a,b=incoming['ja' if ja else 'en'],outgoing['ja' if ja else 'en']
        lead=t(f'{a}にお金が集まり、{b}からお金が離れました。',f'Money moved into {a.lower()} while {b.lower()} saw outflows.')
    else:
        lead=t('直近の資金の動きを確認。','See the latest reported changes in capital flows.')
    scope=(t('米国上場ETFの推定 · 直近5営業日','U.S.-listed ETF estimates · latest 5 sessions') if etf['key']=='etf-week'
           else t('米国上場ETFの推定 · 日次','U.S.-listed ETF estimates · daily')) if etf else ''
    stamp=f'{etf["day"]} · {scope}' if etf else ''
    connected=next((r for r in routes['rows'] if r['value'] and r['from'] in NAMES and r['to'] in NAMES),None) if routes else None
    if connected:
        a,b=(NAMES[connected[key]][index] for key in ('from','to'))
        label=t('相手を確認できる証券取引','Securities transactions with a reported counterpart')
        action=t('純買い','Net buying') if connected['value']>0 else t('純売り','Net selling')
        short=f'<p class="motion-route-note">{h(label)} · {h(routes["day"])}<br><strong>{h(a)} → {h(b)}</strong> <span>{action} {money(connected["value"],routes["currency"],ja)}</span></p>'
    else:
        short=''
    cards=[]
    for item,label,tone in [(incoming,t('お金が集まった','Money flowed in'),'in'),
                             (outgoing,t('お金が離れた','Money flowed out'),'out')]:
        if item:
            name=item['ja' if ja else 'en']
            cards.append(f'<div data-tone="{tone}"><small>{label}</small><b>{h(name)}</b><strong>{money(item["value"],etf["currency"],ja)}</strong></div>')
    cuts=''.join(f'<button type="button" data-cut="{i}" aria-pressed="{str(i==0).lower()}">{label}</button>'
                 for i,label in enumerate([t('資産の動き','Assets'),t('地域間','Regions'),t('流入・流出上位','Top flows')]))
    return f'''<div class="motion-overview" data-flow-overview>
<p class="motion-headline">{h(lead)}</p><p class="motion-stamp">{h(stamp)}</p>
<div class="motion-signals">{''.join(cards)}</div>{short}
<div id="motion-screen" class="motion-screen" aria-live="off"></div>
<div class="motion-toolbar" hidden><div class="motion-cuts" role="group" aria-label="{t('場面','Scenes')}">{cuts}</div>
<button id="motion-play" type="button" aria-pressed="false">{t('再生','Play')}</button></div>
<div class="motion-progress" aria-hidden="true"><i></i></div>
<p class="motion-silent">{t('24秒・音声なし','24 seconds · silent')}</p>
</div>'''


def media(ja,root):
    title='日本語の24秒ダイジェスト' if ja else 'English 24-second overview'
    download='MP4を保存' if ja else 'Download MP4'
    video=root+f'media/flow-overview-{"ja" if ja else "en"}.mp4'
    return f'''<details class="motion-download"><summary>{title}</summary>
<video controls muted loop playsinline preload="none"><source src="{video}" type="video/mp4"></video>
<a href="{video}" download>{download}</a></details>'''


def panel(kind, path, ja, *, home=False):
    url,j,e=ROUTES[kind]
    t=lambda j,e:j if ja else e
    title=j if ja else e
    if kind=='regional':
        desc=t('相手国・地域まで公表された証券取引を動く線で表示します。太い線ほど同じ統計内で金額が大きくなります。',
               'Moving lines show securities transactions with a reported partner. A thicker line means a larger amount within that release.')
    else:
        desc=t('お金が集まった資産を右、お金が離れた資産を左に表示します。別々に集計された資産の増減を、同じ期間内で比べられます。',
               'Green bars on the right show where money came in. Red bars on the left show where money went out. Compare independently measured asset flows over the same period.')
    heading=f'<h2>{title}</h2>' if home else f'<h1>{title}</h1>'
    link=f'<a class="motion-more-link" href="{path}">{t("詳しく見る","Explore this view")}</a>' if home else ''
    return f'''<section class="motion-panel" id="{'regional-flows' if kind=='regional' else 'asset-rotation'}" data-flow-panel="{kind}">
<div class="motion-panel-title">{heading}{link}</div><p class="motion-help">{desc}</p>
<div class="motion-filters" hidden></div><div class="motion-data" aria-live="polite"></div>
<noscript><a href="{path}">{t('統計と出典','Statistics and sources')}</a></noscript></section>'''
