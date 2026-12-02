"""Coverage and provenance for estimates from public unit counts."""
from collections import Counter, defaultdict
from datetime import datetime, time
from html import escape as h

from gcfi.etf_source import finite
from gcfi.taiwan import CREDIT, TAIPEI
from gcfi.tpex_flows import ARCHIVE_TERMS
from gcfi.unit_flows import matched_errors

FILE = 'independent-flows.json'
ROUTE = 'independent-flows/'
WATCH = ('SPY','VOO','IVV','QQQ','VTI','SOXX','SMH','IHI','GLD','SLV','TLT','IEF','HYG','LQD',
         'IBIT','FBTC','XLE','XLF','XLK','XLV','EEM','EFA','EWJ','FXI','INDA')
ETF_KINDS = ('etf_gross_issues','etf_redemptions','etf_transactions','etf_outstanding')


def latest_point(row):
    return next((p for p in reversed(row['points']) if p['value'] is not None), None)


def observed_hours(point):
    # The market closes at 13:30 Taipei time on the observed trading date.
    end = datetime.combine(datetime.fromisoformat(point['observed_on']).date(), time(13,30), TAIPEI)
    seen = datetime.fromisoformat(point.get('first_seen_at') or point['retrieved_at'])
    hours = (seen-end).total_seconds()/3600
    return round(hours,2) if hours>=0 else None


def document(etfs, priority, markets, taiwan):
    feeds = markets['feeds']
    history = defaultdict(list)
    own = {}
    for row in feeds.get('existing',{}).get('series',[]):
        if (row['market'],row['kind'],row.get('method'))!=(
                'TW','etf_subscriptions','units_delta_x_close_nav'):
            continue
        ticker = row['instrument']
        for p in row['points']:
            if p['value'] is not None:
                history[p['observed_on']].append({'ticker':ticker,'name':row['name_ja'],**p})
                own[(f'TPEX:ETF:{ticker}',p['observed_on'],row['currency'])]=p['value']
    day = max(history,default=None)
    venue = taiwan.get('markets',{}).get('tpex',{})
    market_day = venue.get('date')
    registry = etfs['labels']
    references = {row['ticker']:row for row in priority.get('rows',[])}
    provider = {}
    ticker_dates = {}
    for session in etfs['sessions']:
        for ticker in WATCH:
            value,_,status,*_ = session['funds'].get(ticker,(None,None,'missing'))
            if status=='ok' and finite(value) is not None:
                provider[(f'US:ETF:{ticker}',session['date'],'USD')]=value
                ticker_dates[ticker]=max(session['date'],ticker_dates.get(ticker,''))
    latest_us=priority.get('latest_session')
    priority_rows=[]
    for ticker in WATCH:
        ref=references.get(ticker,{})
        external=ref.get('reference')
        priority_rows.append({'ticker':ticker,'name_ja':registry.get(ticker,{}).get('ja'),
                              'name_en':registry.get(ticker,{}).get('name'),
                              'etfiq_date':ticker_dates.get(ticker),
                              'other_reference_date':external['date'] if external else None,
                              'own_date':max((d for i,d,c in own if i==f'US:ETF:{ticker}' and c=='USD'),default=None)})
    covered=sum(bool(row['etfiq_date'] or row['other_reference_date'] or row['own_date']) for row in priority_rows)
    external_only=sum(bool(row['etfiq_date'] or row['other_reference_date']) and not row['own_date']
                      for row in priority_rows)
    eu=defaultdict(dict)
    for row in feeds.get('ivf_etf',{}).get('series',[]):
        for p in row['points']:
            if p['value'] is not None:
                eu[row['market'],row['frequency'],p['observed_on']][row['kind']]=p
    same_period=[]
    for frequency in ('monthly','quarterly'):
        regional_latest=max((d for market,f,d in eu if market=='U2' and f==frequency
                             and all(k in eu[market,f,d] for k in ETF_KINDS)),default=None)
        for (market,f,d),parts in sorted(eu.items()):
            if (f,d)!=(frequency,regional_latest) or not all(k in parts for k in ETF_KINDS):
                continue
            gross, redemption = (parts[k]['value'] for k in ETF_KINDS[:2])
            same_period.append({'market':market,'frequency':frequency,'date':d,
                                'gross_issues':gross,'redemptions':redemption,
                                'net_from_components':gross-redemption,
                                'financial_transactions':parts['etf_transactions']['value'],
                                'outstanding':parts['etf_outstanding']['value'],
                                'provisional':any(p['provisional'] for p in parts.values()),
                                'sources':{k:parts[k]['source_url'] for k in ETF_KINDS}})
    official_us=next(iter(feeds.get('fed_etf',{}).get('series',[])),None)
    # The separate secondary-market measure comes from the same public TPEx
    # dataset used by the stock dashboard. Positions and net issuance can differ.
    secondary=[{'ticker':ticker,'name':row['name'],'net_units':row['net'][0]}
               for ticker,row in venue.get('rows',{}).items() if row['type']=='ETF' and row['net'] is not None]
    secondary.sort(key=lambda row:(-abs(row['net_units']),row['ticker']))
    turnover=[]
    for row in feeds.get('tpex_investors',{}).get('series',[]):
        if p:=latest_point(row):
            turnover.append({'group':row['instrument'],'name_ja':row['name_ja'],'name_en':row['name_en'],
                             'terms':row['terms'],**p})
    return {'schema':'gcfi-unit-flows-v1',
            'us':{'latest_session':latest_us,'rows':priority_rows,
                  'latest_etfiq':sum(latest_us is not None and r['etfiq_date']==latest_us for r in priority_rows),
                  'latest_own':sum(latest_us is not None and r['own_date']==latest_us for r in priority_rows),
                  'available':covered,'external_only':external_only},
            'tpex':{'latest_session':market_day,'latest_observation':day,
                    'latest_covered':len(history.get(market_day,[])),
                    'instruments':len({instrument for instrument,_,_ in own}),
                    'counts':dict(sorted(Counter(d for _,d,_ in own).items())),
                    'latest_rows':sorted(history.get(day,[]),key=lambda row:(-abs(row['value']),row['ticker'])),
                    'within_24h_of_close':sum((hours:=observed_hours(p)) is not None and hours<=24
                                                  for p in history.get(market_day,[])),
                    'secondary':secondary[:12],'secondary_count':len(secondary),'investor_turnover':turnover},
            'comparison':matched_errors(own,provider),'ecb':same_period,
            'fed_etf_assets':latest_point(official_us) if official_us else None}


def table(headers, rows):
    titles=''.join(f'<th scope="col">{h(title)}</th>' for title in headers)
    fields=''.join('<tr><th scope="row">'+row[0]+'</th>'+
                   ''.join(f'<td>{value}</td>' for value in row[1:])+'</tr>' for row in rows)
    return f'<div class="world-scroll" tabindex="0"><table><thead><tr>{titles}</tr></thead><tbody>{fields}</tbody></table></div>'


def body(content, lang, market_names, *, ecb_terms, fed_terms):
    ja=lang=='ja'
    t=lambda j,e: j if ja else e
    tpex, us=content['tpex'],content['us']
    market_day=tpex['latest_session'] or '—'
    newest=tpex['latest_observation'] or '—'
    title=t('ETFの独自フローと公的統計','Independent ETF flows and official statistics')
    html=[f'<h1 id="independent-flows">{title}</h1>']
    html.append(f'<section><h2>{t("台湾店頭ETFの独自推定","GCFI estimates for Taipei Exchange ETFs")}</h2>'
                f'<p>{t("最終収録取引日","Latest recorded session")} <b>{market_day}</b> · {t("同日算出","Daily estimates")} '
                f'<b>{tpex["latest_covered"]}</b> · {t("取引終了後24時間以内に初回取得","First seen within 24 hours of close")} '
                f'<b>{tpex["within_24h_of_close"]}</b> · {t("最新推定対象日","Latest estimate")} {newest}</p>'
                f'<p>{t("発行口数の前営業日差に当日NAVを掛けます。分割・償還等を確認できない場合は欠測とします。",
                        "Each estimate uses the change in outstanding units and same-session NAV. Unverified splits and liquidations leave the estimate unavailable.")}</p>')
    own_rows=[]
    for row in tpex['latest_rows']:
        inputs=row.get('inputs',{})
        own_rows.append((h(f'{row["ticker"]} · {row["name"]}'),f'{row["value"]:+,.2f}',
                         f'{inputs["units"]-inputs["units_prior"]:+,}' if inputs else '—',
                         f'{inputs["nav"]:g}' if inputs else '—',
                         h(row.get('first_seen_at') or row['retrieved_at'] or '—')))
    html.append(table(t(('銘柄','独自推定 (TWD)','口数差','NAV (TWD)','初回取得 UTC'),
                        ('Fund','GCFI estimate (TWD)','Unit change','NAV (TWD)','First seen UTC')),own_rows))
    html.append(f'<p><a href="{ARCHIVE_TERMS}">TPEx · {t("口数","Units")}</a> · '
                f'<a href="{CREDIT["nav"][2]}">SITCA · NAV</a></p></section>')
    if turnover:=tpex['investor_turnover']:
        html.append(f'<section><h2>{t("台湾店頭市場の投資家別売買額","Taipei Exchange trading value by investor group")}</h2>'
                    f'<p>{turnover[0]["observed_on"]} · {t("市場全体の二次市場取引。純売買額は買付額から売付額を引いた金額です。",
                                                           "Transactions across the secondary market. Net purchases are the value bought less the value sold.")}</p>')
        html.append(table(t(('投資主体','買付 (TWD)','売付 (TWD)','純売買 (TWD)'),
                            ('Investor group','Purchases (TWD)','Sales (TWD)','Net (TWD)')),
                          [(h(p['name_ja' if ja else 'name_en']),f'{p["buy"]:,}',f'{p["sell"]:,}',f'{p["value"]:+,}')
                           for p in turnover]))
        html.append(f'<p><a href="{h(turnover[0]["terms"])}">TPEx · {t("出典・利用条件","Source and licence")}</a></p></section>')
    if tpex['secondary']:
        html.append(f'<section><h2>{t("台湾店頭市場の海外投資家売買","Foreign investor trading on the Taipei Exchange")}</h2>'
                    f'<p>{market_day} · {t("外資・中国本土投資家の純売買口数。絶対値上位12銘柄。",
                                           "Net units bought or sold by foreign and mainland Chinese investors. The 12 largest by absolute volume.")}</p>')
        html.append(table(t(('銘柄','純売買口数'),('Fund','Net units traded')),
                          [(h(f'{r["ticker"]} · {r["name"]}'),f'{r["net_units"]:+,}') for r in tpex['secondary']]))
        html.append(f'<p><a href="{CREDIT["institution"][2]}">TPEx · {t("出典・利用条件","Source and licence")}</a></p></section>')
    html.append(f'<section><h2>{t("米国の優先25本","25 priority U.S. ETFs")}</h2>'
                f'<p>{t("直近の取引日","Latest closed session")} {us["latest_session"] or "—"} · ETFIQ {us["latest_etfiq"]}/25 · '
                f'GCFI {us["latest_own"]}/25 · '
                f'{t("外部のみで収録","Covered by external sources only")} {us["external_only"]}/{us["available"]}</p>')
    html.append(table(t(('銘柄','ETFIQ対象日','外部参考値の対象日','GCFI対象日'),
                        ('Fund','ETFIQ observation','Other external observation','GCFI observation')),
                      [(h(' · '.join(filter(None,(r['ticker'],r['name_ja' if ja else 'name_en'])))),
                        r['etfiq_date'] or '—',r['other_reference_date'] or '—',r['own_date'] or '—') for r in us['rows']]))
    pairs=content['comparison']['pairs']
    html.append(f'<p>{t("ETFIQとの同一銘柄・営業日・通貨の比較標本","Same fund, session and currency pairs with ETFIQ")} {pairs} · '
                f'{t("平均絶対誤差","Mean absolute error")} '+
                (', '.join(f'{a["mean_absolute_error"]:,.2f} {c}' for c,a in content['comparison']['by_currency'].items()) if pairs else '—')+
                '</p></section>')
    if content['ecb']:
        html.append(f'<section><h2>{t("ECB公式のETF発行・解約","Official ECB ETF issuance and redemptions")}</h2>'
                    f'<p>{t("ファンドの所在地別、同一期間のユーロ建て集計です。純発行額と金融取引額を別々に表示します。",
                           "EUR aggregates by fund domicile for the same period. Financial transactions and net issuance are shown separately.")}</p>')
        for frequency, name in [('monthly',t('月次','Monthly')),('quarterly',t('四半期','Quarterly'))]:
            rows=[row for row in content['ecb'] if row['frequency']==frequency]
            if not rows:
                continue
            html.append(f'<h3>{name} · {rows[0]["date"]}</h3>')
            html.append(table(t(('地域','発行 (EUR)','解約 (EUR)','発行−解約 (EUR)','金融取引 (EUR)','残高 (EUR)'),
                                ('Domicile','Gross (EUR)','Redemptions (EUR)','Gross less redemptions (EUR)','Transactions (EUR)','Outstanding (EUR)')),
                              [(f'<a href="{h(r["sources"]["etf_gross_issues"])}">'+
                                h(market_names.get(r['market'],(r['market'],)*2)[0 if ja else 1])+'</a>'+
                                (' '+t('暫定','Provisional') if r['provisional'] else ''),
                                *(f'{r[k]:,}' for k in ('gross_issues','redemptions','net_from_components','financial_transactions','outstanding')))
                               for r in rows]))
        html.append(f'<p><a href="{ecb_terms}">ECB · {t("利用条件","Licence")}</a></p></section>')
    if point:=content['fed_etf_assets']:
        html.append(f'<section><h2>{t("米連邦準備制度・ETF部門の金融資産取引","Federal Reserve: ETF sector financial asset transactions")}</h2>'
                    f'<p>{point["observed_on"]} · {point["value"]:+,} USD · {t("四半期の資産側取引","Quarterly asset-side transactions")}</p>'
                    f'<p><a href="{h(point["source_url"])}">FRED</a> · <a href="{fed_terms}">{t("利用条件","Licence")}</a></p></section>')
    return ''.join(html)
