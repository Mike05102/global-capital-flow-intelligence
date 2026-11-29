"""Japanese descriptions tied to source identities and verified classifications."""
import re

# These overrides apply only to US-listed funds in the ETFIQ universe.
FUNDS = {
    'IHI': '米国医療機器株ETF', 'XHE': '米国医療機器株ETF',
    'XLV': '米国ヘルスケア株ETF', 'XLF': '米国金融株ETF', 'XLE': '米国エネルギー株ETF',
    'QQQ': 'NASDAQ100 ETF', 'QQQM': 'NASDAQ100 ETF', 'SOXX': '米国半導体株ETF',
    'SMH': '米国上場の半導体株ETF', 'SOXL': '半導体株・日次3倍ETF',
    'SOXS': '半導体株・日次逆3倍ETF', 'TLT': '米国20年超国債ETF',
    'IEF': '米国7〜10年国債ETF', 'SGOV': '米国0〜3か月国債ETF',
    'BIL': '米国1〜3か月国債ETF', 'SHV': '米国短期国債ETF',
    'EFA': '米国・カナダを除く先進国株ETF', 'IEFA': '米国・カナダを除く先進国株ETF',
    'IDEV': '米国を除く先進国株ETF', 'IXUS': '米国を除く世界株ETF',
    'ACWI': '先進国・新興国株ETF', 'RSP': 'S&P 500均等加重ETF',
    'IVE': 'S&P 500割安株ETF', 'FVD': '米国配当株ETF', 'DYNF': '米国株ファクターETF',
    'SPXL': 'S&P 500・日次3倍ETF', 'SQQQ': 'NASDAQ100・日次逆3倍ETF',
    'TQQQ': 'NASDAQ100・日次3倍ETF', 'XLK': '米国情報技術株ETF',
    'GLD': '金価格連動ETF', 'IAU': '金価格連動ETF', 'SLV': '銀価格連動ETF',
    'IBIT': 'ビットコイン現物ETF', 'ETHA': 'イーサリアム現物ETF',
    'FBTC': 'ビットコイン現物ETF', 'EWJ': '日本株ETF', 'DXJ': '日本株・為替ヘッジETF',
    'EWT': '台湾株ETF', 'FLTW': '台湾株ETF', 'EWY': '韓国株ETF',
    'INDA': 'インド株ETF', 'VTI': '米国株式市場全体ETF',
    'TSLL': 'テスラ株・日次2倍ETF', 'NVDL': 'エヌビディア株・日次2倍ETF',
    'ASTN': 'ASTスペースモバイル株・日次逆2倍ETF', 'COPZ': '銅鉱山株・日次2倍ETF',
    'KEEX': 'キール・インフラストラクチャー株・日次2倍ETF',
    'RCAX': 'レッドキャット株・日次2倍ETF', 'RKLZ': 'ロケット・ラボ株・日次逆2倍ETF',
    'STSM': '台湾積体電路製造の米国預託株・日次逆2倍ETF',
}
for code in ('SPY', 'IVV', 'VOO', 'SPYM', 'SPLG'):
    FUNDS[code] = 'S&P 500（米国大型株）ETF'
for code in ('IWM', 'VTWO'):
    FUNDS[code] = '米国小型株ETF'

ASSETS = {
    'stocks': '株式', 'equity': '株式', 'bond': '債券', 'bonds': '債券',
    'commodities': '商品', 'commodity': '商品', 'crypto': '暗号資産', 'allocation': '複合資産',
}
THEMES = {
    'aggregate-bonds':'総合債券', 'agriculture':'農産物', 'ai':'人工知能', 'ai-infra':'AI基盤',
    'ai-labs':'AI研究開発', 'banks':'銀行', 'biotech':'バイオ', 'bitcoin':'ビットコイン',
    'blockchain':'ブロックチェーン', 'cannabis':'大麻関連', 'clean-energy':'クリーンエネルギー',
    'cloud':'クラウド', 'cooling':'冷却技術', 'copper':'銅', 'cyber':'サイバー防御', 'defense':'防衛',
    'digital-infra':'デジタル基盤', 'electrification':'電化', 'energy':'エネルギー',
    'energy-security':'エネルギー安全保障', 'energy-transition':'エネルギー転換',
    'entertainment':'娯楽', 'ether':'イーサリアム', 'ev':'電気自動車', 'finance':'金融',
    'fintech':'金融技術', 'gaming':'ゲーム', 'genomics':'ゲノム', 'gold':'金', 'health':'医療',
    'health-innovation':'医療技術革新', 'high-yield':'高利回り債', 'humanoid':'人型ロボット',
    'infrastructure':'インフラ', 'innovation':'技術革新', 'insurance':'保険', 'internet':'インターネット',
    'investment-grade':'投資適格債', 'lithium':'リチウム', 'longevity':'長寿・健康',
    'materials':'素材', 'medical-devices':'医療機器', 'memory':'メモリー半導体', 'metaverse':'仮想空間',
    'millennial':'ミレニアル世代', 'miners':'鉱山', 'nanotech':'ナノ技術', 'natural-resources':'天然資源',
    'nuclear':'原子力', 'oil-gas':'石油・ガス', 'pets':'ペット関連', 'photonics':'光技術',
    'quantum':'量子技術', 'rare-earth':'希土類', 'reshoring':'国内回帰', 'robotics':'ロボット',
    'semis':'半導体', 'silver':'銀', 'space':'宇宙', 'therapeutics':'治療薬', 'timber':'木材',
    'tokenisation':'資産のトークン化', 'transport':'輸送', 'travel':'旅行', 'treasury':'国債',
    'utilities':'公益・電力', 'water':'水資源',
}
SEGMENTS = {
    'aggressive':'積極運用', 'asia-ex-japan':'日本を除くアジア', 'bank-loan':'銀行ローン',
    'cash-ultrashort':'現金・超短期債', 'china-region':'中国地域株', 'commodities-broad':'総合商品',
    'commodities-currency':'通貨関連', 'commodities-focused':'特定商品', 'conservative':'保守運用',
    'convertibles':'転換社債', 'corporate':'社債', 'emerging-markets':'新興国株',
    'emerging-markets-bond':'新興国債券', 'emerging-markets-local':'新興国現地通貨建て債券',
    'europe':'欧州株', 'foreign-smid-blend':'国外中小型株', 'foreign-smid-value':'国外中小型割安株',
    'global':'世界分散', 'global-hedged':'世界・為替ヘッジ', 'global-smid':'世界中小型株',
    'government-intermediate':'中期国債', 'government-long':'長期国債',
    'government-mortgage':'政府系住宅ローン担保証券', 'government-short':'短期国債',
    'high-yield':'高利回り債', 'india':'インド株', 'inflation-protected':'物価連動債',
    'inflation-protected-short':'短期物価連動債', 'intermediate-core':'中期コア債券',
    'intermediate-core-plus':'中期コアプラス債券', 'japan':'日本株', 'latin-america':'中南米株',
    'long-term':'長期債券', 'moderate':'中立運用', 'moderately-aggressive':'やや積極運用',
    'moderately-conservative':'やや保守運用', 'multisector':'複数分野の債券',
    'multisector-flexible':'機動的な複数分野の債券', 'muni-high-yield':'高利回り地方債',
    'muni-single-state-short':'単一州の短期地方債', 'pacific-asia':'アジア太平洋株',
    'preferred':'優先証券', 'region-other':'その他の対象地域',
    'securitized-diversified':'分散型証券化商品', 'securitized-focused':'特化型証券化商品', 'short-term':'短期債券',
    'sector-communications':'通信', 'sector-consumer-cyclical':'一般消費財',
    'sector-consumer-defensive':'生活必需品', 'sector-energy':'エネルギー', 'sector-financial':'金融',
    'sector-health':'医療', 'sector-industrials':'資本財', 'sector-materials':'素材',
    'sector-real-estate':'不動産', 'sector-real-estate-global':'世界の不動産',
    'sector-technology':'情報技術', 'sector-utilities':'公益',
}
for geography, geo_ja in {'us':'米国', 'foreign':'国外', 'global':'世界'}.items():
    for cap, cap_ja in {'large':'大型', 'mid':'中型', 'small':'小型'}.items():
        for style, style_ja in {'blend':'', 'growth':'成長', 'value':'割安'}.items():
            SEGMENTS[f'{geography}-{cap}-{style}'] = f'{geo_ja}{cap_ja}{style_ja}株'
for district, district_ja in {'california':'カリフォルニア州', 'new-york':'ニューヨーク州', 'national':'全米'}.items():
    for term, term_ja in {'short':'短期', 'intermediate':'中期', 'long':'長期'}.items():
        SEGMENTS[f'muni-{district}-{term}'] = f'{district_ja}{term_ja}地方債'

STRATEGIES = {
    'allocation':'資産配分', 'alternatives':'代替資産戦略', 'bond':'債券', 'buffer':'下値保護型',
    'commodities':'商品', 'commodity':'商品', 'company':'単一銘柄戦略', 'core':'中核指数',
    'country':'特定国・地域', 'crypto':'暗号資産', 'currency':'通貨', 'income':'収益分配戦略',
    'index':'指数戦略', 'index variant':'派生指数戦略', 'international-stocks':'国際株式',
    'leverage':'レバレッジ戦略', 'metal':'金属', 'municipal-bonds':'地方債',
    'sector':'業種別', 'sector-stocks':'業種別株式', 'taxable-bonds':'課税債券',
    'theme':'テーマ型', 'themes':'テーマ型', 'us large cap':'米国大型株',
    'us mid cap':'米国中型株', 'us small cap':'米国小型株', 'us-stocks':'米国株式',
}

REGION = {
    '米国':'北米', 'カナダ':'北米', 'メキシコ':'中南米', 'ブラジル':'中南米', '中南米':'中南米',
    '日本':'アジア太平洋', '台湾':'アジア太平洋', '韓国':'アジア太平洋', '中国':'アジア太平洋',
    '中国地域':'アジア太平洋', 'インド':'アジア太平洋', 'アジア太平洋':'アジア太平洋',
    '日本除くアジア太平洋':'アジア太平洋', '欧州':'欧州', 'ユーロ圏':'欧州',
    '新興国':'新興国横断', 'グローバル':'世界横断',
}
COUNTRIES = {'米国', 'カナダ', 'メキシコ', 'ブラジル', '日本', '台湾', '韓国', '中国', 'インド'}
INDICES = {
    's&p 500': '米国大型株指数', 'nasdaq-100': '米国ナスダック100指数',
    'russell 2000': '米国小型株指数', 'bloomberg u.s. aggregate bond': '米国総合債券指数',
}
EQUITIES = {
    'abbott laboratories': 'アボット・ラボラトリーズ', 'intuitive surgical': 'インテュイティブ・サージカル',
    'nvidia': 'エヌビディア', 'advanced micro devices': 'アドバンスト・マイクロ・デバイセズ',
    'broadcom': 'ブロードコム', 'apple': 'アップル', 'microsoft': 'マイクロソフト',
    'alphabet': 'アルファベット', 'amazon.com': 'アマゾン', 'meta platforms': 'メタ・プラットフォームズ',
    'tesla': 'テスラ', 'taiwan semiconductor manufacturing': '台湾積体電路製造',
    'palantir technologies': 'パランティア・テクノロジーズ', 'micron technology': 'マイクロン・テクノロジー',
    'intel': 'インテル', 'qualcomm': 'クアルコム', 'asml holding': 'ASMLホールディング',
    'eli lilly': 'イーライリリー', 'unitedhealth group': 'ユナイテッドヘルス・グループ',
    'exxon mobil': 'エクソンモービル', 'chevron': 'シェブロン', 'jpmorgan chase': 'JPモルガン・チェース',
    'visa': 'ビザ', 'mastercard': 'マスターカード', 'berkshire hathaway': 'バークシャー・ハサウェイ',
    'stryker': 'ストライカー', 'medtronic': 'メドトロニック', 'boston scientific': 'ボストン・サイエンティフィック',
}
INDICATORS = {
    'DEXJPUS': '米ドル／円', 'DGS10': '米国債10年金利', 'WTI': '米国原油の現物価格',
    'VIX': '米国株の予想変動率指数', 'SOFR': '米ドル翌日物担保付調達金利',
}
TOKENS = {
    r'semiconductor': '半導体株', r's&p 500': 'S&P 500連動', r'nasdaq[- ]?100': 'NASDAQ100連動',
    r'\btreasur(?:y|ies)\b|t-bill': '米国債', r'\bbitcoin\b': 'ビットコイン',
    r'\bethereum\b': 'イーサリアム', r'ultra[- ]short.*bond': '超短期債', r'\bmunicipal\b': '地方債',
    r'high[- ]yield.*bond': '高利回り債', r'corporate bond': '社債', r'medical (?:device|equipment)': '医療機器株',
    r'\bdividend\b': '配当戦略', r'covered call': 'カバードコール戦略',
    r'buffer(?:ed)?': '下値保護型', r'\bmoney market\b': '短期金融市場',
}
UNDERLYINGS = {'AAPL':'アップル','AMD':'アドバンスト・マイクロ・デバイセズ','AMZN':'アマゾン',
               'AVGO':'ブロードコム','COIN':'コインベース','GOOG':'アルファベット','GOOGL':'アルファベット',
               'META':'メタ','MSFT':'マイクロソフト','NVDA':'エヌビディア','PLTR':'パランティア',
               'TSLA':'テスラ','TSM':'台湾積体電路製造の米国預託株','MSTR':'ストラテジー'}
NAME_COUNTRIES = {'u.s.':'米国', 'united states':'米国', 'japan':'日本', 'india':'インド',
                  'taiwan':'台湾', 'south korea':'韓国', 'china':'中国', 'brazil':'ブラジル',
                  'mexico':'メキシコ', 'canada':'カナダ'}
NARROW_THEMES = {
    r'\b(?:memory (?:chip|semiconductor)|dram)\b': 'メモリー半導体',
    r'\bsemiconductor (?:manufacturing equipment|equipment)\b': '半導体製造装置',
    r'\bdata[ -]?cent(?:er|re)s?\b': 'データセンター',
    r'\b(?:electric (?:power|grid)|power (?:grid|generation))\b': '電力・送配電',
    r'\buranium\b': 'ウラン関連',
    r'\b(?:medical devices?|medical equipment)\b': '医療機器',
    r'\b(?:space (?:industry|economy|exploration)|space exploration)\b': '宇宙',
}


def describe_funds(labels):
    for code, item in labels.items():
        formal = item.get('name', '')
        asset = ASSETS.get(str(item.get('asset') or '').lower())
        theme = THEMES.get(item.get('theme'))
        segment = SEGMENTS.get(item.get('segment'))
        strategy = STRATEGIES.get(item.get('strategy'))
        geography = item.get('region')
        if item.get('strategy') == 'country' and not geography and not re.search(r'\bex\b|excluding', formal, re.I):
            geography = next((ja for word, ja in NAME_COUNTRIES.items()
                              if re.search(r'(?<!\w)'+re.escape(word)+r'(?!\w)',formal,re.I)),None)
        if not asset and item.get('strategy') in {'crypto', 'sector-stocks', 'commodities', 'taxable-bonds', 'municipal-bonds'}:
            asset = {'crypto':'暗号資産', 'sector-stocks':'株式','commodities':'商品',
                     'taxable-bonds':'債券','municipal-bonds':'債券'}[item['strategy']]
        explicit = next((ja for pattern, ja in TOKENS.items() if re.search(pattern,formal,re.I)),None)
        target = re.search(r'\b(?:Long|Short) ([A-Z][A-Z0-9.]+)\b',formal)
        if item.get('strategy') == 'company' and target and target[1] in UNDERLYINGS:
            explicit = UNDERLYINGS[target[1]]+'株'
        if not asset and (item.get('strategy') == 'company' or target and target[1] in UNDERLYINGS):
            asset = '株式'
        exact_theme = next((ja for pattern,ja in NARROW_THEMES.items() if re.search(pattern,formal,re.I)),None)
        sub = exact_theme or theme or (segment if (item.get('segment') or '').startswith('sector-') else None)
        theme_basis = '正式名称に明記' if exact_theme else '提供元テーマ' if theme else '提供元分類'
        maturity = None
        term = item.get('segment','') or ''
        if asset == '債券':
            if term == 'cash-ultrashort':
                maturity = '超短期・現金'
            elif 'intermediate' in term:
                maturity = '中期'
            elif term.endswith('-short') or term == 'short-term':
                maturity = '短期'
            elif term.endswith('-long') or term == 'long-term':
                maturity = '長期'
            explicit_term = re.search(r'\b(\d+)(?:\s*[-–]\s*(\d+)|\+)?\s*(Month|Year)\b',formal,re.I)
            if explicit_term:
                lower, upper, unit = explicit_term.groups()
                period = 'か月' if unit.casefold()=='month' else '年'
                maturity = f'{lower}〜{upper}{period}' if upper else f'{lower}{period}'+(
                    '超' if '+' in explicit_term[0] else '')
        if asset == '暗号資産':
            if re.search(r'\bfutures\b',formal,re.I):
                strategy = '暗号資産先物'
            elif code in {'IBIT','FBTC','GBTC','BITB','ARKB','ETHA','ETHW','FETH'} or re.search(r'\bspot\b',formal,re.I):
                strategy = '暗号資産現物'
        if asset == '商品' and not sub:
            commodity = re.search(r'\b(gold|silver|copper|oil|natural gas|wheat|corn|soybean|agriculture)\b',formal,re.I)
            if commodity:
                sub = {'oil':'原油','natural gas':'天然ガス','wheat':'小麦','corn':'トウモロコシ',
                       'soybean':'大豆'}.get(commodity[1].lower()) or THEMES[commodity[1].lower()]
        label = FUNDS.get(code)
        basis = '確認済み個別辞書' if label else '正式名称・提供元分類'
        if not label:
            label = exact_theme or explicit or theme or segment or strategy or asset
            if label:
                if theme and label == theme and asset == '株式':
                    label += '株'
                if item.get('strategy') == 'buffer' and label != STRATEGIES['buffer']:
                    label += '・下値保護型'
                factor = item.get('leverage')
                if factor is not None:
                    suffix = '逆' if factor < 0 else ''
                    label += f'・日次{suffix}{abs(factor):g}倍'
                label += 'ETF'
            else:
                label = '投資対象未確認'
                basis = '未確認'
        item.update(ja=label, ja_basis=basis, market='米国上場', country='米国',
                    instrument_id=f'US:ETF:{code}', asset_ja=asset,
                    country_ja=geography if geography in COUNTRIES else None,
                    region_ja=REGION.get(geography), geography_ja=geography,
                    sector_ja=item.get('sector'), segment_ja=sub or segment,
                    segment_basis=theme_basis if sub or segment else None,
                    related_themes=[theme] if theme and exact_theme and theme!=exact_theme else [],
                    strategy_ja=strategy, maturity_ja=maturity,
                    index_ja=INDICES.get(str(item.get('index') or '').casefold()))


def fund_label(code, labels=None):
    item = (labels or {}).get(code, {})
    name = item.get('ja') or FUNDS.get(code) or '投資対象未確認'
    return f'{code}（{name}）'


def equity_name(formal):
    normalized = str(formal).casefold()
    return next((ja for key, ja in EQUITIES.items()
                 if re.match(re.escape(key)+r'(?:[^\w]|$)', normalized)),None)


def equity_label(formal, ticker=None):
    name = equity_name(formal)
    return f'{ticker or formal}（{name or "日本語名未確認"}）'
