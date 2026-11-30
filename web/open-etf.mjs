import {amount, aumRange, cash, description, fundTimeline, homeOverview, useCurrency, windowMetrics, WINDOW_DAYS} from './etf-overview.mjs';
import {isFavorite, supplyThemes, toggleSaved} from './starter.mjs';

const $ = (id) => document.getElementById(id);
const fmt = new Intl.NumberFormat('ja-JP', { maximumFractionDigits: 2 });
const timeFormat = new Intl.DateTimeFormat('ja-JP', { dateStyle: 'medium', timeStyle: 'short', timeZone: 'Asia/Tokyo' });
const safe = (value) => String(value ?? '').replace(/[&<>"']/g, (x) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[x]));
const usd = (n) => n == null ? '—' : `${fmt.format(n / 1e6)} 百万 USD`;
const pct = (n) => n == null ? '—' : `${fmt.format(n)}%`;
const tones = (v) => v > 0 ? 'positive' : v < 0 ? 'negative' : '';
const labels = {
  Stocks: '株式', Bonds: '債券', Commodities: '商品', Allocation: '複合資産',
  equity: '株式', bond: '債券', commodity: '商品', crypto: '暗号資産',
  stocks: '株式', bonds: '債券', commodities: '商品', allocation: '複合資産',
  'us-stocks': '米国株', 'sector-stocks': '業種株', 'international-stocks': '国際株',
  core: 'コア', themes: 'テーマ', leverage: 'レバレッジ', buffer: '下値保護型', income: 'インカム',
  semis: '半導体', ai: 'AI', 'ai-infra': 'AI インフラ', robotics: 'ロボット', banks: '銀行',
  finance: '金融', insurance: '保険', utilities: '公益・電力', energy: 'エネルギー',
  'oil-gas': '石油・ガス', materials: '素材', health: '医療', 'medical-devices': '医療機器',
  biotech: 'バイオ', defense: '防衛', gold: '金', silver: '銀', bitcoin: 'ビットコイン',
  ether: 'イーサリアム', treasury: '米国債', 'high-yield': 'ハイイールド債',
  'investment-grade': '投資適格債', 'aggregate-bonds': '総合債券', 'natural-resources': '天然資源',
};
const groupName = (key) => labels[key] ?? key;
const statusName = { ok: '推定', held: '提供元が確認中', multi: '複数取引日分', missing: '欠測' };
const table = (name, heads, rows) => `<table aria-label="${safe(name)}"><thead><tr>
  ${heads.map((h) => `<th scope="col">${safe(h)}</th>`).join('')}</tr></thead><tbody>${rows.map((row) =>
  `<tr>${row.map((cell, i) => i ? `<td>${cell}</td>` : `<th scope="row">${cell}</th>`).join('')}</tr>`).join('')}</tbody></table>`;
const canvas = $('open-network');
const motion = matchMedia('(prefers-reduced-motion: reduce)');
const pageSize = 25;
const japanMappings = {
  SPY: ['2558', 'S&P 500 指数', '同じ参照指数'],
  IVV: ['2558', 'S&P 500 指数', '同じ参照指数'],
  VOO: ['2558', 'S&P 500 指数', '同じ参照指数'],
  QQQ: ['1545', 'Nasdaq-100 指数', '同じ参照指数'],
  QQQM: ['1545', 'Nasdaq-100 指数', '同じ参照指数'],
  SOXX: ['346A', '米国半導体・製造装置', '近いテーマ・指数は異なる'],
  SMH: ['346A', '米国半導体・製造装置', '近いテーマ・指数は異なる'],
};
let data;
let index;
let page = 0;
let frame;
let timer;
let paths = [];
let scale = 1;
const scales = new Map();
const exposureCache = new Map();
let activeExposure;
let home;
let heatFilter;
let drill=[];
let pendingStarter;
let picked;
let matching=[];
const groupKey = {region:'region_ja',country:'country_ja',sector:'sector_ja',segment:'segment_ja',asset:'asset_ja',strategy:'strategy_ja',maturity:'maturity_ja'};
const describe = (ticker) => description(ticker,data.labels);

function applyStarter({fund,key,name}) {
  if (!home) return;
  pause();
  index=data.sessions.length-1;
  $('open-time').value=index;
  $('open-search').value=fund ?? '';
  heatFilter=key ? {key,name} : undefined;
  drill=[];
  $('open-group').value=key ? name : '';
  page=0;
  render();
  if(fund) home.selectFund(fund,true);
  else $('flow-ranking').scrollIntoView({behavior:motion.matches ? 'auto' : 'smooth'});
}
document.addEventListener('gcfi:starter-select',({detail}) => {
  if (home) applyStarter(detail);
  else pendingStarter=detail;
});

function drawSankey(ctx, width, height, time) {
  const midpoint = width/2;
  const ends = { in: paths.filter(({row}) => row[0] > 0), out: paths.filter(({row}) => row[0] < 0) };
  const max = Math.max(1, ...paths.map(({row}) => Math.abs(row[0])));
  ctx.font = '600 12px system-ui';
  ctx.fillStyle = '#a9bcd4';
  ctx.fillText('推定解約', Math.max(8, midpoint - 88), 22);
  ctx.fillText('推定設定', midpoint + 29, 22);
  for (const [direction, items] of Object.entries(ends)) {
    const incoming = direction === 'in';
    const color = incoming ? '#5aebc2' : '#ff9c92';
    const central = incoming ? midpoint+18 : midpoint-18;
    const edge = incoming ? width-57 : 57;
    const bend = (central+edge)/2;
    const centerY = height/2+12;
    ctx.fillStyle = color;
    if (items.length) ctx.fillRect(central-2, centerY-40, 4, 80);
    items.forEach(({ticker, row}, i) => {
      const strength = Math.abs(row[0])/max;
      const outerY = 34+(i+.5)*(height-45)/items.length;
      const innerY = centerY + (i-(items.length-1)/2)*11;
      ctx.lineWidth = Math.max(1, 19*strength);
      ctx.strokeStyle = color;
      ctx.shadowBlur = 6;
      ctx.shadowColor = color;
      ctx.setLineDash([5, 4]);
      ctx.beginPath();
      ctx.moveTo(edge, outerY);
      ctx.bezierCurveTo(bend, outerY, bend, innerY, central, innerY);
      ctx.stroke();
      ctx.shadowBlur = 0;
      ctx.setLineDash([]);
      const run = motion.matches ? .55 : (time*(.0001 + strength*.0003)+i*.18)%1;
      const t = incoming ? 1-run : run;
      const u = 1-t;
      ctx.beginPath();
      ctx.arc(u**3*edge + 3*t*u*bend + t**3*central,
        (u**3+3*u*u*t)*outerY+(3*u*t*t+t**3)*innerY, 2.2, 0, 2*Math.PI);
      ctx.fill();
      ctx.fillText(ticker, incoming ? edge+5 : 8, outerY+4, 49);
    });
  }
}

function draw(time) {
  const { width: w, height: h, top, bottom } = canvas.getBoundingClientRect();
  if (!w || !h || canvas.hidden) return;
  const dpi = Math.min(devicePixelRatio || 1, 2);
  if (canvas.width !== Math.round(w * dpi) || canvas.height !== Math.round(h * dpi)) {
    canvas.width = Math.round(w * dpi);
    canvas.height = Math.round(h * dpi);
  }
  const ctx = canvas.getContext('2d');
  ctx.setTransform(dpi, 0, 0, dpi, 0, 0);
  ctx.clearRect(0, 0, w, h);
  if ($('open-mode').value === 'sankey') {
    drawSankey(ctx, w, h, time);
    if (paths.length && !motion.matches && !document.hidden && top < innerHeight && bottom > 0) {
      frame = requestAnimationFrame(draw);
    }
    return;
  }
  ctx.font = '600 12px system-ui';
  ctx.fillStyle = '#a9bcd4';
  ctx.fillText(paths.length ? ($('open-mode').value === 'equity' ? 'ETF の保有比率で配分' : '設定・交換') : '表示できる推定フローはありません。', 10, 24);
  const x0 = 24;
  const x1 = w - 84;
  const m = (x0 + x1) / 2;
  for (const [i, { ticker, row }] of paths.entries()) {
    const value = row[0];
    const y0 = h / 2;
    const y1 = 34 + (i + .5) * (h - 42) / paths.length;
    const strength = Math.abs(value) / scale;
    const color = value > 0 ? '#5aebc2' : '#ff9c92';
    ctx.strokeStyle = color;
    ctx.shadowColor = color;
    ctx.shadowBlur = 6;
    ctx.lineWidth = Math.max(1, 14 * strength);
    ctx.setLineDash([6, 4]);
    ctx.beginPath();
    ctx.moveTo(x0, y0);
    ctx.bezierCurveTo(m, y0, m, y1, x1, y1);
    ctx.stroke();
    ctx.shadowBlur = 0;
    ctx.setLineDash([]);
    ctx.fillStyle = color;
    const particles = motion.matches ? 1 : 3;
    for (let j = 0; j < particles; j++) {
      const phase = motion.matches ? .55 : (time * (.0001 + strength * .0003) + j / particles) % 1;
      const t = value > 0 ? phase : 1 - phase;
      const u = 1 - t;
      ctx.beginPath();
      ctx.arc(u ** 3 * x0 + 3 * u * t * m + t ** 3 * x1,
        (u ** 3 + 3 * u * u * t) * y0 + (3 * u * t * t + t ** 3) * y1, 2, 0, 2 * Math.PI);
      ctx.fill();
    }
    ctx.fillText(ticker, x1 + 8, y1 + 4, Math.max(30, w - x1 - 12));
  }
  if (paths.length && !motion.matches && !document.hidden && top < innerHeight && bottom > 0) frame = requestAnimationFrame(draw);
}

function redraw() {
  cancelAnimationFrame(frame);
  frame = requestAnimationFrame(draw);
}

new ResizeObserver(redraw).observe(canvas);
new IntersectionObserver(redraw).observe(canvas);
document.addEventListener('visibilitychange', redraw);
motion.addEventListener('change', redraw);

function heat(n) {
  if (n == null) return '—';
  return `<span class="etf-heat ${tones(n)}" style="--shade:${Math.min(1, Math.abs(n) / 2)}">${pct(n)}</span>`;
}

function render() {
  const session = data.sessions[index];
  const all = Object.entries(session.funds);
  const available = all.filter(([, row]) => row[2] === 'ok');
  const flow = available.length ? available.reduce((total, [, row]) => total + row[0], 0) : null;
  const meta = data.labels;
  const mode = $('open-mode').value;
  const query = $('open-search').value.toLowerCase().trim();
  const group = $('open-group').value;
  const order = $('open-order').value;
  const yen = $('flow-currency').value==='JPY';
  const rateAt=(series) => Object.keys(series ?? {}).filter((day) => day<=session.date &&
    Date.parse(session.date)-Date.parse(day)<=7*86400000).sort().at(-1);
  const fed=rateAt(data.context?.fx), ecb=rateAt(data.context?.ecb_fx);
  const useEcb=ecb && (!fed || ecb>fed);
  const reference=useEcb ? ecb : fed;
  const rate=useEcb ? data.context.ecb_fx[ecb] : data.context?.fx?.[fed];
  useCurrency(yen ? rate ?? NaN : 1);
  const currency = yen ? reference ? `参考円換算 ${reference} の1米ドル=${fmt.format(rate)}円（${useEcb ? 'ECB対ユーロ参考値から算出' : 'FRB H.10'}）。同じレートで比較。`
    : 'この日付に近い為替参照値は欠測。' : '米ドル建て。';
  const publication=session.published_at ? timeFormat.format(new Date(session.published_at))+' JST' : '未確認';
  $('flow-currency-note').textContent = `観測日 ${session.date} · 公表 ${publication} · 取得 ${timeFormat.format(new Date(session.retrieved_at))} JST · ${currency}`;
  const matched = all.map(([ticker, row]) => ({ ticker, row, metadata: meta[ticker] })).filter(({ ticker, metadata }) =>
    (heatFilter ? (heatFilter.key!=='maturity_ja' || metadata.asset_ja==='債券') &&
        (metadata[heatFilter.key] ?? '分類未確認')===heatFilter.name
      : !group || [metadata.geography_ja,metadata.region_ja,metadata.country_ja,metadata.sector_ja,metadata.asset_ja,
        metadata.segment_ja,metadata.strategy_ja,metadata.maturity_ja].includes(group))
    && drill.every(({key,name}) => (metadata[key] ?? '分類未確認')===name)
    && `${ticker} ${metadata.name} ${metadata.ja} ${metadata.issuer} ${metadata.segment_ja ?? ''}`.toLowerCase().includes(query));
  const magnitude = ({ row }) => row[0] == null ? -Infinity : order === 'rate' ? row[1] ?? -Infinity
    : order === 'in' ? row[0] : order === 'out' ? -row[0] : Math.abs(row[0]);
  matched.sort((a, b) => magnitude(b) - magnitude(a) || a.ticker.localeCompare(b.ticker));
  matching=matched;
  const entries = matched.filter(({ row }) => row[2] === 'ok');
  const projection = (date) => (data.lookthrough_network?.[date] ?? [])
    .map(([ticker, amount]) => ({ ticker, row: [amount] }));
  const localEntries=heatFilter || drill.length ? entries : available.map(([ticker,row]) => ({ticker,row,metadata:meta[ticker]}));
  const diagram = mode === 'equity' ? projection(session.date) : ['fund', 'sankey'].includes(mode)
    ? localEntries.map((item) => ({...item,display:describe(item.ticker)})) : groupRows(localEntries, mode);
  const ordered = diagram.sort((a, b) => b.row[0] - a.row[0]);
  if (!scales.has(mode)) {
    let largest = 1;
    for (const edition of data.sessions) {
      const funds = Object.entries(edition.funds).filter(([, row]) => row[2] === 'ok')
        .map(([ticker, row]) => ({ ticker, row, metadata: data.labels[ticker] }));
      for (const { row } of mode === 'equity' ? projection(edition.date) : ['fund', 'sankey'].includes(mode) ? funds : groupRows(funds, mode)) {
        largest = Math.max(largest, Math.abs(row[0]));
      }
    }
    scales.set(mode, largest);
  }
  scale = scales.get(mode);
  paths = [...ordered.filter(({ row }) => row[0] > 0).slice(0, 6),
    ...ordered.filter(({ row }) => row[0] < 0).slice(-6).reverse()];
  const key = $('map-alternative-key');
  key.hidden = mode === 'fund';
  key.replaceChildren(...(key.hidden ? [] : paths.map(({ticker,display,row}) => {
    const linked=Boolean(groupKey[mode] || mode==='sankey');
    const item=document.createElement(linked ? 'button' : 'span');
    item.textContent=(display ?? ticker)+' ';
    const value=document.createElement('strong');
    value.className=tones(row[0]);
    value.textContent=cash(row[0]);
    item.append(value);
    if(linked) item.addEventListener('click',() => {
      if(mode==='sankey') return home.selectFund(ticker,true,true);
      const next={region:'sector',country:'sector',sector:'segment',segment:'fund'}[mode];
      drill=drill.filter((entry) => entry.key!==groupKey[mode]);
      drill.push({key:groupKey[mode],name:ticker});
      if (next) $('open-mode').value=next;
      page=0;
      render();
    });
    return item;
  })));
  const scope=$('map-scope');
  scope.hidden=drill.length===0;
  scope.textContent=drill.length ? drill.map(({name}) => name).join(' › ')+' · 絞り込み解除' : '';
  $('open-day').value = session.date;
  const summary = [
    ['推定純設定・交換', cash(flow), session.date],
    ['推定流入合計', cash(available.length ? available.reduce((sum,[,row]) => sum+Math.max(0,row[0]),0) : null), `推定値あり ${fmt.format(available.length)} 銘柄`],
    ['推定流出合計', cash(available.length ? available.reduce((sum,[,row]) => sum+Math.min(0,row[0]),0) : null), `欠測・除外 ${fmt.format(all.length-available.length)} 銘柄`],
    ['市場全体の日次収録', `${data.sessions.length} 日`, `公開一覧 ${data.published_dates?.length ?? '—'} 日`],
  ];
  $('open-summary').innerHTML = summary.map(([label, value, description]) =>
    `<div class="metric"><span>${safe(label)}</span><strong>${safe(value)}</strong><span>${safe(description)}</span></div>`).join('');
  const pages = Math.max(1, Math.ceil(matched.length / pageSize));
  page = Math.min(page, pages - 1);
  $('open-filter-note').textContent = `${fmt.format(matched.length)} 銘柄 · ${heatFilter ? heatFilter.name+'で絞り込み · ' : ''}前回は直前の取引日。累積は期間内の取引日すべてに金額がある場合に表示します。`;
  $('open-page').textContent = `${page + 1} / ${pages}`;
  $('open-prev').disabled = page === 0;
  $('open-next').disabled = page >= pages - 1;
  const sessions = new Map(data.sessions.slice(0,index+1).map((item) => [item.date,item]));
  $('open-results').innerHTML = table('世界 ETF フローランキング',
    ['ファンド', 'ファンド規模（概算）', '今回', '前回', '変化量', '流入率', '平常比', '連続流入出', ...WINDOW_DAYS.map((days) => `${days/7}週間`), 'データ状態'],
    matched.slice(page * pageSize, (page + 1) * pageSize).map(({ ticker, metadata, row }) => {
      const current = amount(row);
      const {calendar,values}=fundTimeline(data,sessions,session.date,ticker);
      const {previous,change,typical,streak,ratios}=windowMetrics(calendar,values);
      const ratio = typical==null ? '欠測' : `${fmt.format(typical)}倍`;
      const assets=aumRange(row);
      const range=assets && Math.abs(row[1])<.05 ? `<small class="aum-bounds">${cash(assets[1],false)}〜${cash(assets[2],false)}</small>` : '';
      const older=!assets && data.sessions.slice(0,index).findLast((entry) => Date.parse(session.date)-Date.parse(entry.date)<=28*86400000 && aumRange(entry.funds[ticker]));
      const wide=!assets && !older ? aumRange(row,.01) : null;
      const size=older ? `${cash(aumRange(older.funds[ticker])[0],false)}<small class="aum-bounds">参考 ${older.date}</small>` :
        wide && (!yen || Number.isFinite(rate)) ? `${cash(wide[1],false)}〜${cash(wide[2],false)}<small class="aum-bounds">丸めによる幅・参考のみ</small>` : cash(assets?.[0],false)+range;
      const streakText=streak==null ? '欠測' : streak===0 ? '0日' : `${streak>0?'流入':'流出'} ${Math.abs(streak)}日`;
      return [`<button type="button" class="table-link" title="${safe(metadata.name)}" data-open-ticker="${safe(ticker)}">${safe(describe(ticker))}</button>`,
        size, `<span class="${tones(current)}">${cash(current)}</span>`, cash(previous),
        cash(change), heat(row[1]), ratio, streakText, ...WINDOW_DAYS.map((days) => `<span class="${tones(ratios[days])}">${cash(ratios[days])}</span>`),
        statusName[row[2]] ?? '欠測'];
    }));
  markPicked();
  home.update(index,available.map(([ticker,row]) => ({ticker,row,metadata:meta[ticker]})),mode,entries,heatFilter,drill.length || heatFilter ? localEntries : null);
  if ($('detail-analysis').open || mode==='equity') renderExposure(session.date);
  redraw();
}
function markPicked() {
  for(const button of $('open-results').querySelectorAll('[data-open-ticker]')) {
    button.closest('tr').classList.toggle('map-picked',picked===button.dataset.openTicker);
  }
}
function syncRanking(ticker,fromMap) {
  picked=ticker;
  const at=matching.findIndex((entry) => entry.ticker===ticker);
  if (fromMap && at<0 && data.sessions[index].funds[ticker]) {
    $('open-search').value=ticker;
    $('open-group').value='';
    heatFilter=undefined;
    drill=[];
    page=0;
    render();
    return;
  }
  if (at>=0 && Math.floor(at/pageSize)!==page) {
    page=Math.floor(at/pageSize);
    render();
    return;
  }
  markPicked();
}

function groupRows(funds, mode) {
  const groups = new Map();
  for (const { row, metadata } of funds) {
    if (mode==='maturity' && metadata.asset_ja!=='債券') continue;
    const key = mode==='index' ? (metadata.index ? `${metadata.index}（${metadata.index_ja ?? '連動指数'}）` : '分類未確認')
      : metadata[groupKey[mode]] ?? '分類未確認';
    groups.set(key, (groups.get(key) ?? 0) + row[0]);
  }
  return [...groups].map(([ticker, flow]) => ({ ticker, row: [flow] }));
}

function researchSummaries() {
  const coverage = data.forecast_coverage;
  const offsets = data.offsets ?? [];
  $('open-offsets').innerHTML = `<div class="section-head"><h2>同じ指数内の反対方向のフロー</h2><span class="badge amber">同時発生</span></div>
    ${coverage ? `<p class="note">予測判定 NO TRADE · 収録 ${coverage.observed_dates} 日 · 初回公表時刻を検証できた日 ${coverage.initial_publication_verified_dates} 日 · 約定可能価格 ${data.backtest?.verified_executable_prices ?? 0} 件。</p>` : ''}
    <p class="note">最新日の確認済み指数グループ。一方の流入と他方の流出が同時に観測された金額の小さい方を表示します。名義間の移動は未確認です。</p>
    <div class="table-scroll">${table('同じ指数内のフロー', ['指数', '推定総流入', '推定総流出', '重なる金額'],
      offsets.map((group) => [safe(group.index), usd(group.in), usd(-group.out), usd(group.overlap)]))}</div>`;
}

async function renderExposure(day) {
  const panel = $('open-lookthrough');
  let exposure = exposureCache.get(day);
  if (!exposure) {
    activeExposure = null;
    panel.textContent = `推定配分を取得中 · ${day}`;
    try {
      const response = await fetch(`./lookthrough/${encodeURIComponent(day)}.json`, {cache: 'no-cache'});
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      exposure = await response.json();
      if (exposure.date !== day) throw new Error('対象日が一致しません');
      if (exposureCache.size >= 8) exposureCache.delete(exposureCache.keys().next().value);
      exposureCache.set(day, exposure);
    } catch (error) {
      if (data.sessions[index].date === day) panel.textContent = `推定配分を取得できません · ${day}`;
      return;
    }
    if (data.sessions[index].date !== day) return;
  }
  activeExposure = exposure;
  const holdings = exposure?.rows ?? [];
  const concentration = exposure?.allocation_concentration;
  $('open-lookthrough').innerHTML = `<div class="section-head"><h2>ETF フローの個別株への波及</h2><span class="badge amber">推定配分</span></div>
    <p class="note">対象日 ${safe(exposure?.date ?? '欠測')} · SEC の受理済み保有比率 × ETF 日次推定フロー。実際の株式取引や価格への因果効果は未確認です。</p>
    ${concentration ? `<p class="note">上位5銘柄の集中度 ${pct(100 * concentration.top5_share)} · 対象 ${holdings.length} 銘柄 · HHI ${fmt.format(concentration.hhi * 10000)}（10,000点換算、純配分の絶対額で集計）</p>` : ''}
    ${holdings.length ? `<div class="table-scroll">${table('個別株への推定配分', ['会社', '証券識別子', '推定配分', '平均売買代金比'],
      holdings.slice(0, 25).map((row) => [`<button type="button" class="table-link" data-equity="${safe(row.security_id)}">${safe(row.display ?? row.name)}</button>`,
        safe(row.security_id), usd(row.estimated), pct(row.flow_to_turnover_pct)]))}</div>` : '<p class="note">条件を満たす公開保有明細がありません。</p>'}
    <p class="note">${(exposure?.sources ?? []).map((row) =>
      `<a href="${safe(row.source)}">${safe(describe(row.ticker))} SEC 明細</a> ${safe(row.as_of)}（対象日） ${safe(row.accepted)}（受理 UTC） · 識別子不明で除外 ${row.unidentified_rows} 件`).join(' ｜ ')}</p>`;
}

function selectEquity(event) {
  const trigger = event.target.closest('[data-equity]');
  if (!trigger) return;
  const exposure = activeExposure;
  if (!exposure) return;
  const row = exposure.rows.find((item) => item.security_id === trigger.dataset.equity);
  const panel = $('open-detail');
  panel.hidden = false;
  panel.innerHTML = `<div class="section-head"><h2 tabindex="-1" id="open-detail-title">${safe(row.display ?? row.name)}</h2>
    <button type="button" id="open-close">閉じる</button></div>
    <p class="note">${safe(exposure.date)} · ${safe(row.security_id)} · 推定配分 ${usd(row.estimated)} · 監視対象</p>
    <p class="note">平均売買代金（直前20日） ${usd(row.avg_turnover_usd)} · 平均売買代金比 ${pct(row.flow_to_turnover_pct)} · 時価総額 ${usd(row.market_cap_usd)} · 直近の日次価格変化 ${pct(row.prior_return_pct)}</p>
    <div class="table-scroll">${table('ETF 別の推定寄与', ['ETF', '開示比率', '推定配分'], row.contributions.map((part) =>
      [safe(describe(part.ticker)), pct(part.weight_pct), usd(part.estimated)]))}</div>`;
  $('open-detail-title').focus();
  $('open-close').addEventListener('click', () => { panel.hidden = true; trigger.focus(); });
}

function renderBacktest() {
  const report = data.backtest;
  if (!report) return;
  const tested = report.results.filter((row) => row.status === 'evaluated');
  const forward = report.prospective;
  const stamp = (value) => value ? timeFormat.format(new Date(value)) + ' JST' : '—';
  const feed = { fetched: '取得済み', not_modified: '変更なし', cache: 'キャッシュを照合',
    stale: '取得障害・保存済み', unavailable: '取得不能' };
  $('open-backtest').innerHTML = `<div class="section-head"><h2>ETF 予測の独立検証</h2><span class="badge amber">${safe(report.status)}</span></div>
    <p class="note">価格のみ・価格＋出来高・フロー追加を同じ期間で比較 · 対象 ${report.horizons.join('・')} 営業日 · 適格データのある登録銘柄 ${report.registered} · 独立検証 ${tested.length} 件</p>
    ${tested.length ? `<div class="table-scroll">${table('独立期間の比較', ['ETF', '営業日', '件数', '勝率（95% CI）', '期待収益', '価格のみとの差', '出来高モデルとの差', '補正 p'],
      tested.map((row) => [safe(describe(row.ticker)), row.horizon, row.augmented.sample,
        row.augmented.sample ? `${pct(100 * row.augmented.win_rate)}（${row.augmented.wilson95.map((x) => pct(100 * x)).join('–')}）` : '—',
        row.augmented.sample ? pct(100 * row.augmented.expected_return) : '—', pct(100 * row.paired_mean), pct(100 * row.volume_paired_mean), safe(row.adjusted_p)]))}</div>`
      : '<p class="note">公表時刻付き初回フロー、約定価格、円換算用の執行可能レートがそろった検証データはありません。</p>'}
    ${forward ? `<h3>初回観測時刻による前向き検証</h3>
      <p class="note">対象日 ${safe(forward.latest_period ?? '欠測')} · 初回観測 ${safe(stamp(forward.latest_first_observed))}
      · 最終照合 ${safe(stamp(forward.checked_at))} · ${safe(feed[forward.feed])}</p>
      <p class="note">前向き観測 ${forward.days} 日 · 改定 ${forward.revisions} 回 · 照合 ${forward.polls} 回
      · 予測登録 ${forward.forecasts} 件 · 確定 ${forward.settled} 件 · 評価 ${forward.evaluated} 件</p>
      <p class="note">${forward.market_feeds ? '事前登録した予測のみを評価します。' : '約定価格と執行可能な為替データの適格登録は0件です。'}
      · <a href="./prospective-etf.json">観測・検証の記録</a></p>` : ''}`;
}

function renderManagers() {
  const sec = data.sec;
  if (!sec) return;
  const index = new Map([...sec.manager_index, ...sec.manager_reports].map((r) => [r.accession, r]));
  const records = [...index.values()].sort((a, b) => b.accepted.localeCompare(a.accepted));
  $('open-sec').innerHTML = `<div class="section-head"><h2>機関投資家の報告 · SEC 13F</h2><span class="badge">${sec.status === 'ok' ? '取得済み' : '取得先の一部に障害'}</span></div>
    <p class="note">保有報告の対象日と SEC 受理時刻を掲載。対象証券の保有額は資金フローと区別します。報告外資産、空売り、期間内の実際の取引は確認できません。</p>
    ${records.length ? `<div class="table-scroll">${table('機関投資家の 13F 報告', ['運用者', '対象日', '受理（UTC）', '報告額', '件数'],
      records.map((r) => [`<a href="${safe(r.source)}">${safe(r.manager)} · ${safe(r.form)}</a>`, safe(r.as_of), safe(r.accepted),
        usd(r.reported_usd), safe(r.table_entries ?? '—')]))}</div>` : '<p class="note">有効な提出記録を取得できませんでした。</p>'}
    <p class="note"><a href="https://www.jpx.co.jp/markets/statistics-equities/investor-type/index.html">JPX 投資部門別売買の原典</a> · <a href="https://www.jpx.co.jp/english/term-of-use/index.html">JPX 利用条件</a></p>`;
}

function showFund(ticker) {
  const info = data.labels[ticker];
  if (!info) return;
  pause();
  $('detail-analysis').open = true;
  home.selectFund(ticker);
  const rows = data.sessions.flatMap((session) => session.funds[ticker] ?
    [[session.date, ...session.funds[ticker], session.first_seen]] : []).reverse();
  const profile = data.profiles[ticker];
  const link = `https://etfiq.com/funds/${encodeURIComponent(ticker.toLowerCase())}`;
  const metrics = data.metrics?.[ticker];
  const reported = (data.sec?.reported_assets ?? []).filter((row) => row.ticker===ticker && row.net_assets_usd>0);
  const japan = japanMappings[ticker];
  const attributes = [info.market, info.geography_ja, info.asset_ja, info.sector_ja, info.strategy_ja, info.segment_ja, info.maturity_ja, info.index,
    info.leverage == null ? null : `${info.leverage}×`].filter(Boolean).map(groupName).map(safe).join(' · ');
  const brokerRows = Object.values(data.brokers ?? {}).map((entry) => {
    const found = entry.available?.includes(ticker);
    const status = entry.status === 'ok' ? found ? '現物リスト掲載' : 'この資料では未確認'
      : found ? '保存済みの掲載記録・現在の取得失敗' : '取得失敗・未確認';
    const checked = entry.retrieved_at ? timeFormat.format(new Date(entry.retrieved_at)) + ' JST' : '—';
    return [`<a href="${safe(entry.url)}">${safe(entry.name)}</a>`, safe(entry.scope), status,
      safe(entry.as_of ?? '日付記載なし'), safe(checked)];
  });
  const panel = $('open-detail');
  panel.hidden = false;
  panel.innerHTML = `<div class="section-head"><h2 tabindex="-1" id="open-detail-title">${safe(describe(ticker))}</h2>
    <button type="button" id="open-close">閉じる</button></div>
    <p class="note">${safe(info.name)} · ${attributes || '分類未確認'} · <a href="https://etfiq.com/data/categories.json">分類資料</a></p>
    ${info.segment_basis ? `<p class="note">主テーマ ${safe(info.segment_ja)} · 分類根拠 ${safe(info.segment_basis)}${info.related_themes?.length ? ` · 関連テーマ ${safe(info.related_themes.join('、'))}（集計は主テーマのみ）` : ''}</p>` : ''}
    ${reported.length ? `<h3>SEC公表の純資産</h3><p class="note">届出ファンド全体の純資産です。ETFクラス単独の時価や日次マップの概算とは別に表示します。</p>
    <div class="table-scroll">${table('SEC届出純資産',['対象日','純資産','受理時刻','出典'],
      reported.map((record) => [safe(record.as_of),usd(record.net_assets_usd),safe(record.accepted),
        `<a href="${safe(record.source)}">N-PORT（ファンド届出）</a>`]))}</div>` : ''}
    ${metrics ? `<h3>最新日の集計</h3><div class="table-scroll">${table('推定フローの集計', ['1 日', '5 日', '20 日', '60 日', '連続符号', '流入率前日差', '20日 Z'],
      [[...['1', '5', '20', '60'].map((days) => usd(metrics.windows[days])),
        `${metrics.streak} 日`, metrics.acceleration == null ? '—' : `${fmt.format(metrics.acceleration)} pt`,
        metrics.z == null ? '—' : fmt.format(metrics.z)]])}</div>` : ''}
    <p class="note">日数は市場の収録済み日付に基づきます。推定値が不足する窓、取引所価格との乖離は欠測です。</p>
    ${japan ? `<p class="note">東証での監視候補 <a href="https://www.jpx.co.jp/equities/products/etfs/issues/01-08.html">${japan[0]}（${safe(japan[1])} ETF）</a>
      ｜ ${safe(japan[1])}（${safe(japan[2])}）。国内上場商品の為替や手数料は参照元で確認できます。</p>` : ''}
    ${brokerRows.length ? `<h3>日本の証券会社の現物取扱情報</h3>
      <div class="table-scroll">${table('国内証券会社の現物取扱確認',
      ['証券会社', '資料の対象', '照合結果', '資料日', '取得時刻'], brokerRows)}</div>
      <p class="note">公開資料との照合結果です。口座ごとの注文可否や規制は証券会社で確認してください。</p>` : ''}
    <p class="note">監視対象 · 初回公表時刻と約定可能価格は未確認。取得記録は GCFI が配信資料を取得した時刻です。</p>
    <div class="table-scroll">${table('ファンドの収録履歴', ['対象日', '推定純設定', '流入率', '往復取引額', '状態', '初回取得（UTC）'],
      rows.slice(0, 20).map(([day, flow, rate, status, reversal, first]) =>
        [safe(day), usd(flow), pct(rate), usd(reversal), statusName[status] ?? '欠測', safe(first)]))}</div>
    ${profile?.monthly?.length ? `<h3 class="spaced">SEC N-PORT ベースの月次フロー（ETFIQ 集計）</h3>
    <div class="table-scroll">${table('N-PORT 届出の月次フロー', ['対象月', '届出集計', '提出日', 'アクセッション'],
      profile.monthly.slice(-12).reverse().map(([month, flow, filed, accession]) =>
        [safe(month), usd(flow), safe(filed), safe(accession)]))}</div>` : ''}
    <p class="note"><a href="${link}">ETFIQ のファンドページ</a>${profile ? ` · <a href="${safe(profile.source)}">出典ファイル</a> · 収録済み補足日次データ ${profile.daily.length} 日` : ''}</p>`;
  $('open-detail-title').focus();
  $('open-close').addEventListener('click', () => { panel.hidden = true; });
}

function pause() {
  clearInterval(timer);
  timer = undefined;
  $('open-play').textContent = '再生';
}

async function init() {
  try {
    const [response,context] = await Promise.all([fetch('./etf-open.json', {cache:'no-cache'}),
      fetch('./flow-context.json',{cache:'no-cache'}).then((r) => r.ok ? r.json() : null).catch(() => null)]);
    if (!response.ok) throw Error('ETF data unavailable');
    data = await response.json();
    data.context = context;
    if (!data.sessions.length) throw Error('ETF data missing');
    index = data.sessions.length - 1;
    home = homeOverview(data,showFund,(selected) => {
      heatFilter=selected;
      drill=[];
      $('open-group').value=selected?.name && Array.from($('open-group').options).some((o) => o.value===selected.name) ? selected.name : '';
      page=0;
      render();
    }, syncRanking, {isFavorite,toggleSaved});
    const latest = data.sessions[index];
    const age = Math.floor((Date.now() - Date.parse(latest.date)) / 86400000);
    const quality = ['stale','unavailable'].includes(data.source_state) || data.state === 'stale' ? ' · 取得失敗、前回データを表示'
      : data.state === 'partial' ? ' · 一部の履歴を未取得' : '';
    $('open-state').textContent = `収録済みの最終観測日 ${latest.date} ｜ 取得 ${timeFormat.format(new Date(latest.retrieved_at))} JST${quality}${age > 4 ? ' ｜ 観測日から5日以上経過' : ''}`;
    const keys = [...new Set(Object.values(data.labels).flatMap((item) => [item.geography_ja,item.region_ja,item.country_ja,
      item.sector_ja,item.asset_ja,item.segment_ja,item.strategy_ja,item.maturity_ja]).filter(Boolean))];
    keys.sort((a, b) => groupName(a).localeCompare(groupName(b), 'ja'));
    $('open-group').innerHTML = '<option value="">全分類</option>' +
      keys.map((key) => `<option value="${safe(key)}">${safe(groupName(key))}</option>`).join('');
    supplyThemes(Object.values(data.labels).map((item) => item.segment_ja));
    $('map-scope').addEventListener('click',() => {drill=[]; page=0; render();});
    $('open-time').max = index;
    $('open-time').value = index;
    $('open-market').hidden = false;
    $('open-time').addEventListener('input', () => { pause(); index = Number($('open-time').value); page = 0; render(); });
    $('open-play').addEventListener('click', () => {
      if (timer) { pause(); return; }
      if (index === data.sessions.length - 1) index = 0;
      $('open-time').value = index;
      render();
      if (data.sessions.length < 2) return;
      $('open-play').textContent = '停止';
      timer = setInterval(() => {
        index++;
        $('open-time').value = index;
        render();
        if (index === data.sessions.length - 1) pause();
      }, 600);
    });
    ['open-group', 'open-order', 'open-search', 'open-mode'].forEach((id) =>
      $(id).addEventListener(id === 'open-search' ? 'input' : 'change', () => {
        if (id==='open-group') {heatFilter=undefined; drill=[];}
        page=0;
        render();
      }));
    $('flow-currency').addEventListener('change',render);
    $('open-prev').addEventListener('click', () => { page--; render(); });
    $('open-next').addEventListener('click', () => { page++; render(); });
    $('open-results').addEventListener('click', (event) => {
      const button = event.target.closest('button[data-open-ticker]');
      if (button) showFund(button.dataset.openTicker);
    });
    $('open-lookthrough').addEventListener('click', selectEquity);
    $('detail-analysis').addEventListener('toggle', () => {
      if ($('detail-analysis').open) renderExposure(data.sessions[index].date);
    });
    researchSummaries();
    renderBacktest();
    renderManagers();
    render();
    if (pendingStarter) applyStarter(pendingStarter);
    fetch('./flow-history.json',{cache:'no-cache'}).then((r) => r.ok ? r.json() : null).then((payload) => {
      if(payload?.as_of!==latest.date) return;
      data.supplemental=payload.history;
      render();
    }).catch(() => {});
  } catch {
    $('open-state').textContent = '自動 ETF データを読み込めませんでした。';
  }
}

init();
