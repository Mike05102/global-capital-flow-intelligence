import {money} from './etf-overview.mjs';

const $ = (id) => document.getElementById(id);
const labels = {current_estimate:'最新日・純設定推定',current_reference:'最新日・保有変化の参考値',
  delayed:'直近営業日の値を未収録',missing:'利用できる観測なし'};
const ordering = Object.keys(labels);
const stamp = new Intl.DateTimeFormat('ja-JP',{dateStyle:'medium',timeStyle:'short',timeZone:'Asia/Tokyo'});
const integers = new Intl.NumberFormat('ja-JP');
const when = (value) => value && Number.isFinite(Date.parse(value)) ? stamp.format(new Date(value))+' JST' : '未確認';
const fullname = (row) => `${row.ticker}（${row.name}）`;
const tone = (n) => n < 0 ? 'negative' : n > 0 ? 'positive' : '';

function node(tag, text, classname) {
  const item = document.createElement(tag);
  if (text != null) item.textContent = text;
  if (classname) item.className = classname;
  return item;
}

function link(href, text) {
  const item = node('a',text);
  item.href = href;
  return item;
}

function nameButton(row) {
  if (!row.in_detail) return node('span',fullname(row));
  const button = node('button',fullname(row),'table-link');
  button.type = 'button';
  button.addEventListener('click',() => document.dispatchEvent(new CustomEvent('gcfi:starter-select',{detail:{fund:row.ticker}})));
  return button;
}

function valueCell(observation, source, reference) {
  const cell = node('td',observation ? null : '—');
  if (!observation) return cell;
  const value = observation.usd === 0 && reference ? '0（表示桁）' : money(observation.usd);
  cell.append(node('strong',value,tone(observation.usd)),
    node('small',observation.date),link(source,'出典'));
  cell.title = `取得 ${when(observation.retrieved_at)} · 公表 ${when(observation.published_at)}`;
  return cell;
}

function render(doc) {
  const {latest_session: latest, counts, rows, feeds, exchange: market} = doc;
  $('priority-date').textContent = latest
    ? `米国の直近取引終了日 ${latest} · 最新日の純設定推定 ${counts.current_estimate}本、保有変化の参考値のみ ${counts.current_reference}本 · 最新日未収録 ${counts.delayed+counts.missing}本`
    : '直近営業日を確認できませんでした。各銘柄の観測日を表示します。';
  const eligible = rows.filter(row=>row.reference?.date===latest && ['fetched','not_modified'].includes(feeds[row.group]?.status)
    && row.reference.usd!==0);
  const leaders = [
    eligible.filter(row=>row.reference.usd<0).sort((a,b)=>a.reference.usd-b.reference.usd)[0],
    eligible.filter(row=>row.reference.usd>0).sort((a,b)=>b.reference.usd-a.reference.usd)[0],
  ].filter(Boolean);
  $('priority-leaders').replaceChildren(...leaders.map(row=>{
    const usd=row.reference.usd;
    const card=node('article',null,'starter-card');
    card.append(node('small',usd < 0 ? '保有減少が大きいETF' : '保有増加が大きいETF'),
      nameButton(row),node('strong',money(usd),tone(usd)),node('small',`${row.reference.date} · 保有変化の参考値`));
    return card;
  }));
  const ordered = [...rows].sort((a,b)=>ordering.indexOf(a.state)-ordering.indexOf(b.state) ||
    (Math.abs(b.reference?.usd ?? 0)-Math.abs(a.reference?.usd ?? 0)));
  const filter = $('priority-filter');
  function table() {
    const selected = ordered.filter(row=>filter.value==='all' ||
      (filter.value==='current' ? row.state.startsWith('current_') : !row.state.startsWith('current_')));
    $('priority-filter-count').textContent = `${selected.length} / ${rows.length}本`;
    const result = node('table');
    const head = result.createTHead().insertRow();
    for (const title of ['ファンド・収録状況','純設定・解約推定','保有変化の参考値','同日の2手法比較']) {
      const heading = node('th',title);
      heading.scope = 'col';
      head.append(heading);
    }
    const body = result.createTBody();
    for (const row of selected) {
      const tr = body.insertRow();
      const fund = tr.insertCell();
      fund.append(nameButton(row),node('small',labels[row.state],row.state.startsWith('current_')?'positive':'warning'));
      tr.dataset.state = row.state;
      const feed = feeds[row.group];
      const ref = valueCell(row.reference,feed?.source,true);
      if (feed?.status==='stale' && row.reference) ref.append(node('small','取得障害・保存版','warning'));
      tr.append(valueCell(row.estimate,row.estimate?.source,false),ref);
      const compare = tr.insertCell();
      if (row.comparison) {
        const value = row.comparison;
        compare.append(node('small',value.date),node('small',`純設定推定 ${money(value.etfiq_usd)}`),
          node('small',`保有変化 ${money(value.reference_usd)}`),node('small',`差 ${money(value.difference)}`));
      } else {
        compare.textContent = '—';
      }
    }
    $('priority-table').replaceChildren(result);
  }
  filter.onchange = table;
  table();
  const foot = $('priority-feeds');
  foot.replaceChildren(`照合 ${when(doc.checked_at)} · 日次表の公表時刻は未確認。 `,
    link(doc.terms,'出典 CryptoKeyhole・利用条件'),' · ',link(doc.license,'CC BY 4.0'));
  const exchange = $('priority-exchange-data');
  exchange.replaceChildren(market.date ? `観測日 ${market.date} · 取得 ${when(market.received_at)}` : '売買データは未収録です。');
  if (market.archived) exchange.append(' · 保存版');
  for (const row of market.rows) exchange.append(node('span',`${fullname(row)}  ${row.units>0 ? '+' : ''}${integers.format(row.units)}口`));
  exchange.append(node('span','台湾店頭市場の投資主体別買い越し・売り越し（口数）です。ETFの設定・解約額とは集計対象と単位が異なります。'),
    link(market.source,'TPEx公式データ'),' · ',link(market.terms,'利用条件'));
  const estimate = $('priority-tpex-estimate');
  const tpex = doc.tpex_estimate;
  estimate.replaceChildren(tpex.rows.length ?
    `対象日 ${tpex.date} · 比較日 ${tpex.prior_date} · ${tpex.rows.length}本` :
    '同じ日付の基準価額と、連続した営業日の発行口数がそろった銘柄はありません。');
  if (tpex.status==='stale') estimate.append(' · 取得障害・保存版');
  const twd = (value) => `${value>0 ? '+' : ''}${integers.format(value/10000)}万台湾ドル`;
  const show = (row,parent) => parent.append(node('span',
    `${fullname(row)}  ${twd(row.twd)}（発行口数差 ${integers.format(row.net_units)}口）`,tone(row.twd)));
  for (const row of tpex.rows) show(row,estimate);
  if (tpex.backfill?.rows.length) {
    const archive=node('details');
    archive.append(node('summary',`基準価額の遅延分を補完 · 対象 ${tpex.backfill.date} · ${tpex.backfill.rows.length}本`));
    for (const row of tpex.backfill.rows) show(row,archive);
    archive.append(link(tpex.backfill.archive,'比較日の公式データ'));
    estimate.append(archive);
  }
  estimate.append(node('span','発行口数の前回差に当日の基準価額を掛けた概算です。分割や権利調整の可能性がある日、日付のそろわない日を除外します。'),
    link(tpex.quote_terms,'TPEx発行口数・利用条件'),' · ',link(tpex.nav_terms,'SITCA基準価額・利用条件'));
  if (tpex.archive) estimate.append(' · ',link(tpex.archive,'前営業日の公式データ'));
}

fetch('./priority-etf.json',{cache:'no-cache'}).then(response=>{
  if (!response.ok) throw new Error('Priority edition unavailable');
  return response.json();
}).then(render).catch(()=>{
  $('priority-date').textContent='主要ETFの鮮度を取得できませんでした。';
});
