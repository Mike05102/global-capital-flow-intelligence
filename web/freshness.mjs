import {money} from './etf-overview.mjs';

const $ = (id) => document.getElementById(id);
const fmt = new Intl.NumberFormat('ja-JP',{maximumFractionDigits:3});
const clock = new Intl.DateTimeFormat('ja-JP',{dateStyle:'medium',timeStyle:'short',timeZone:'Asia/Tokyo'});
const stamp = (value) => value && Number.isFinite(Date.parse(value)) ? clock.format(new Date(value))+' JST' : '未確認';
const labels={fetched:'取得成功',not_modified:'照合済み・変更なし',cache:'取得済みデータ',stale:'取得障害・保存版',
  unavailable:'取得できず',record:'収録記録'};
function node(tag,value,style) {
  const el=document.createElement(tag);
  if(value!=null) el.textContent=value;
  if(style) el.className=style;
  return el;
}
function link(href,text) {
  const el=node('a',text);
  el.href=href;
  return el;
}
function card(title,main,foot,source,stale) {
  const el=node('article',null,'starter-card');
  el.append(node('small',title),node('strong',main,stale ? 'warning' : ''),
    node('p',foot,'note'),link(source,'出典'));
  return el;
}
function grid(title,observed,left,right,entries) {
  const table=node('table');
  table.append(node('caption',title+' · '+(observed ?? '観測日未確認')));
  const line=table.createTHead().insertRow();
  line.append(node('th',left),node('th',right));
  const body=table.createTBody();
  for(const [name,value] of entries) {
    const row=body.insertRow();
    row.insertCell().textContent=name;
    row.insertCell().textContent=value;
  }
  return table;
}
function render(document) {
  const {references,series,indices}=document;
  const ecb=references.ecb;
  const value=ecb.rows[ecb.date];
  const treas=references.treasury, yields=treas.rows[treas.date];
  const price=indices.SPY;
  const provider=series.find(row=>row.key==='etfiq');
  const failed=record=>['stale','unavailable'].includes(record.status);
  const cards=[
    card('米ドル／円 · ECB参考換算',value ? fmt.format(value.JPY/value.USD)+' 円' : '欠測',
      [ecb.date,failed(ecb) ? labels[ecb.status] : null,'同日の対ユーロ参考値から算出'].filter(Boolean).join(' · '),ecb.page,failed(ecb)),
    card('米国債10年 · 米財務省',yields ? fmt.format(yields['10 Yr'])+'%' : '欠測',
      [treas.date,failed(treas) ? labels[treas.status] : null,'公表利回り'].filter(Boolean).join(' · '),treas.page,failed(treas)),
  ];
  const preferred=document.preferred_fx;
  const ptax=references['bcb-ptax'], ask=ptax?.rows[ptax.date]?.ask;
  if(ask!=null) cards.push(card('米ドル／レアル · ブラジル中銀',ask.toFixed(4)+' BRL/USD',
    ptax.date+' · PTAX終値・売値 · 取得 '+stamp(ptax.retrieved_at),ptax.page,failed(ptax)));
  const ether=references['ether-index'], eth=ether?.rows[ether.date]?.USD;
  if(eth!=null) cards.push(card('イーサリアム · CryptoKeyhole価格指数',fmt.format(eth)+' USD/ETH',
    ether.date+' · UTC日次終値 · 取得 '+stamp(ether.retrieved_at),ether.page,failed(ether)));
  if(preferred?.kind==='fred') cards.push(card('米ドル／円 · FRB直接参考値',
    fmt.format(preferred.rate)+' 円',preferred.date+' · ECBと同日またはより新しい観測',
    'https://www.federalreserve.gov/releases/h10/',false));
  if(price) cards.push(card(`SPY（${price.name}）`,fmt.format(price.value),`${price.date} · 分配込み総収益指数`,price.source,false));
  $('fresh-gauges').replaceChildren(...cards);
  const lag=provider.session_lag;
  const state=[provider.health,provider.date ? `米国ETF推定  ${provider.date} 観測` : '米国ETF推定 欠測'];
  if(provider.latest_expected) state.push(`直近の取引終了日 ${provider.latest_expected}`);
  if(lag>0) state.push(`${lag}営業日分の新しい日次版を未収録`);
  if(provider.first_missing_hours!=null) state.push('最初の未収録日の取引終了から '+fmt.format(provider.first_missing_hours)+'時間');
  if(provider.checks?.index?.date) state.push(`公表一覧の最終版 ${provider.checks.index.date}`);
  if(provider.checks?.newer_unread) state.push(`取得待ち ${provider.checks.newer_unread}`);
  $('fresh-state').textContent=state.join(' · ');
  $('fresh-state').classList.toggle('warning',lag>0 || failed(provider));
  const issuer=document.issuer_assets;
  if(issuer) $('fresh-assets').replaceChildren(
    `ETFIQの運用会社別純資産集計 ${fmt.format(issuer.funds)}本 · 観測 ${issuer.oldest}〜${issuer.newest} · ${issuer.status==='stale' ? '保存版 · ' : ''}`,
    link(issuer.source,'出典'));
  const currencies={USD:'米ドル',JPY:'日本円',GBP:'英ポンド',CHF:'スイスフラン',CNY:'中国人民元',
    KRW:'韓国ウォン',CAD:'カナダドル',AUD:'豪ドル',INR:'インドルピー'};
  const maturities={'3 Mo':'3か月','2 Yr':'2年','5 Yr':'5年','10 Yr':'10年','30 Yr':'30年'};
  $('fresh-detail').replaceChildren(
    grid('ECBの公表参考値',ecb.date,'通貨','1ユーロあたり',
      Object.entries(value ?? {}).map(([code,rate])=>[`${code}（${currencies[code]}）`,fmt.format(rate)])),
    grid('米財務省の公表利回り',treas.date,'残存期間','利回り',
      Object.entries(yields ?? {}).map(([code,rate])=>[maturities[code],fmt.format(rate)+'%'])),
  );
  const table=node('table');
  table.setAttribute('aria-label','情報源別の鮮度');
  const head=table.createTHead().insertRow();
  for(const title of ['情報源','観測・出表','公表','取得・照合','状態と遅延','更新頻度・次回','照合成功・利用条件']) head.append(node('th',title));
  const body=table.createTBody();
  for(const record of series) {
    const tr=body.insertRow();
    const source=tr.insertCell();
    source.append(link(record.source,record.name));
    const entries=[
      record.date ?? (record.report_date ? `出表 ${record.report_date}（観測日未確認）` : '未確認'),
      record.published_at ? stamp(record.published_at) : record.published_date ?? '未確認',
      `取得 ${stamp(record.retrieved_at)} · 照合 ${stamp(record.checked_at)}`,
      `${record.health} · ${labels[record.status] ?? '未確認'}${record.session_lag>0 ? ` · ${record.session_lag}営業日分` : ''}${record.age_days!=null ? ` · 観測から${record.age_days}暦日` : ''}${record.coverage!=null ? ` · ${fmt.format(record.coverage)}件` : ''}`,
      `${record.frequency} · ${record.normal} 次回 ${record.next_at ? stamp(record.next_at) : record.next_session ? record.next_session+'（対象営業日）' : '未確認'}`,
    ];
    for(const value of entries) tr.insertCell().textContent=value;
    const legal=tr.insertCell();
    legal.append(node('span',record.attempts ? `${record.successes}/${record.attempts}回（${Math.round(100*record.success_rate)}%） ` : '照合履歴なし '),
      link(record.terms,'利用条件'));
    if(record.alternative) legal.append(' · ',link(record.alternative.url,record.alternative.label));
  }
  $('fresh-sources').replaceChildren(table,node('p','取得成功率は記録された直近48照合まで。値が変わらない照合の履歴は次回の公開に反映します。','note'));
  const compare=document.reconciliation;
  const list=node('div');
  list.append(node('p','ETFIQが照合した対象月の推定日次合計と、SEC Form N-PORT届出から抽出した純設定額の差です。','note'));
  if(!compare.length) list.append(node('p','照合条件を満たす月次値は未収録です。','note'));
  for(const row of compare) {
    const line=node('p',`${row.ticker}（${row.name}） ${row.month} · 日次推定合計 ${money(row.daily_estimate)} · 届出 ${money(row.reported_net)} · 差 ${money(row.difference)} · `);
    line.append(link(row.source,`出典・届出 ${row.accession}`));
    list.append(line);
  }
  $('fresh-calibration').replaceChildren(list);
}

fetch('./market-freshness.json',{cache:'no-cache'}).then(response=>{
  if(!response.ok) throw new Error('Freshness data unavailable');
  return response.json();
}).then(render).catch(()=>{
  $('fresh-state').textContent='情報源別の鮮度を取得できませんでした。';
});
