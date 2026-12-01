"""The bilingual home-page controls for the restored historical flow map."""


def atlas(ja):
    t=lambda a,b:a if ja else b
    modes=[('fund','ファンド','Funds'),('country','国','Countries'),('region','地域','Regions'),('sector','産業','Industries'),
           ('asset','資産','Assets'),('theme','投資テーマ','Themes'),('segment','サブセクター','Subsectors'),
           ('equity','個別株への推定配分','Estimated stock allocation'),('index','連動指数','Benchmarks'),
           ('strategy','投資戦略','Strategies'),('maturity','債券の満期','Bond maturities')]
    options=''.join(f'<option value="{key}">{t(j,e)}</option>' for key,j,e in modes)
    return f'''<section class="world-section atlas" id="flow-atlas">
<div class="section-title"><h2>{t('動的資金フローマップ','Interactive capital flow map')}</h2><span>{t('米国上場ETFの推定','U.S.-listed ETF estimates')}</span></div>
<div class="atlas-controls">
<label>{t('表示','View')} <select id="atlas-mode">{options}</select></label>
<label>{t('速度','Speed')} <select id="atlas-speed"><option value="1">1×</option><option value="2">2×</option><option value=".5">0.5×</option></select></label>
<button id="atlas-play" type="button" aria-pressed="false">{t('再生','Play')}</button>
<label class="atlas-slider">{t('観測日','Observation date')} <input id="atlas-day" type="range" min="0" max="0" value="0" disabled></label>
<output id="atlas-date" for="atlas-day"></output></div>
<details class="atlas-range"><summary>{t('再生期間を指定','Set playback dates')}</summary>
<div class="atlas-controls"><label>{t('開始','From')} <select id="atlas-start"></select></label><label>{t('終了','Through')} <select id="atlas-end"></select></label></div></details>
<div id="fund-map"><canvas id="fund-map-canvas" aria-hidden="true"></canvas><div id="fund-map-nodes" aria-label="{t('マップ内の銘柄・分類','Funds and categories in the map')}"></div>
<span id="map-pool">{t('仮想プール','Virtual pool')}</span></div>
<p class="atlas-legend"><span class="negative">{t('赤＝流出','Red: outflow')}</span><span class="positive">{t('緑＝流入','Green: inflow')}</span></p>
<p class="caption" id="atlas-method">{t('線幅は推定フロー額。円の面積は推定起点純資産。小さい点は純資産の欠測。仮想プールとの破線は模式図です。', 'Line width represents estimated flow. Circle area represents estimated starting assets. A dot means assets are unavailable. Dashed lines connect to a virtual pool.')}</p>
<div id="atlas-detail" class="market-detail" role="status"></div>
<p id="atlas-state" class="caption" role="status"></p></section>'''


def trends(ja):
    a='資金フローの時系列' if ja else 'Capital flow history'
    trend='マップやランキングで対象を選べます。' if ja else 'Select a fund or category on the map or in the rankings.'
    return f'''<section class="world-section" id="atlas-history"><div class="section-title"><h2>{a}</h2></div>
<p id="atlas-history-note" class="caption">{trend}</p><div id="atlas-history-chart"></div></section>'''
