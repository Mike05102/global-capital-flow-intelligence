import { parseFund, runFund } from './etf-analysis.mjs';

const funds = {
  1306: ['日本', '株式 / TOPIX'],
  1309: ['中国', '株式 / 大型株'],
  '200A': ['日本', '半導体'],
  '346A': ['米国', '半導体・製造装置'],
  1615: ['日本', '金融 / 銀行'],
  1618: ['日本', 'エネルギー / 資源'],
  1621: ['日本', '医療 / 医薬品'],
  1623: ['日本', '素材 / 鉄鋼・非鉄'],
  1627: ['日本', '公益 / 電力・ガス'],
  2510: ['日本', '債券 / 国内債'],
  2511: ['日本除く先進国', '債券 / 国債'],
  1328: ['グローバル', '貴金属 / 金'],
};
const $ = (id) => document.getElementById(id);
const percent = (n) => n == null ? '—' : `${(n * 100).toFixed(2)}%`;
const amount = (n) => n == null ? '—' : `${(n / 1e8).toLocaleString('ja-JP', { maximumFractionDigits: 2 })} 億円`;
const safe = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const table = (name, headings, rows) => `<table aria-label="${safe(name)}"><thead><tr>${headings.map((heading) =>
  `<th scope="col">${safe(heading)}</th>`).join('')}</tr></thead><tbody>${rows.map((row) =>
  `<tr>${row.map((cell, index) => index === 0 ? `<th scope="row">${cell}</th>` : `<td>${cell}</td>`).join('')}</tr>`).join('')}</tbody></table>`;
const description = (code) => `${code}（${funds[code]?.[1].replaceAll(' / ', '・') ?? '投資対象未確認'} ETF）`;
const issuer = (code) => `https://nextfunds.jp/lineup/${code}/`;
const source = (code) => `<a href="${issuer(code)}" target="_blank" rel="noopener noreferrer">${safe(description(code))} 公式情報</a>`;
const loaded = new Map();
const checks = new Map();
const motion = matchMedia('(prefers-reduced-motion: reduce)');
let days = [];
let displayed = [];
let scale = 1;
let timer;
let frame;
let generation = 0;

$('etf-catalog').innerHTML = table('対応 ETF と公式情報', ['銘柄', '地域', '分類'],
  Object.entries(funds).sort(([a], [b]) => a.localeCompare(b)).map(([code, [area, group]]) =>
    [source(code), safe(area), safe(group)]));

function renderReport() {
  const fund = loaded.get($('etf-fund').value);
  if (!fund) return;
  if (!checks.has(fund.code)) checks.set(fund.code, runFund(fund.rows));
  const results = checks.get(fund.code);
  const compare = results.flatMap((row) => ['baseline', 'combined'].map((key) => {
    const stats = row[key];
    return [`${row.horizon} 日`, key === 'baseline' ? 'モメンタム' : 'モメンタム ＋ フロー',
      stats?.n ?? '—', percent(stats?.win), stats ? stats.ci.map(percent).join(' ～ ') : '—',
      percent(stats?.expected), percent(stats?.up), percent(stats?.down),
      key === 'combined' ? percent(row.paired?.delta) : '—',
      key === 'combined' ? row.paired?.adjusted?.toFixed(3) ?? '—' : '—',
      row.start ? `${safe(row.start)} ～ ${safe(row.end)}` : '—'];
  }));
  const rules = results.filter((row) => row.rule).map(({ horizon, rule }) => {
    const regime = { all: '全環境', quiet: '低変動', volatile: '高変動' }[rule.regime];
    return [`${horizon} 日`, rule.direction > 0 ? '上昇' : '下落',
      `${rule.direction > 0 ? '≥' : '≤'} ${percent(rule.mt)}`,
      `${rule.flowSide > 0 ? '≥' : '≤'} ${percent(rule.ft)}`, regime];
  });
  const correlations = results.map((row) => [`${row.horizon} 日`, ...row.correlation.map((cell) =>
    cell.r == null ? '—' : `${cell.r.toFixed(3)}（n=${cell.n}）`)]);
  $('etf-results').innerHTML = `<p class="note">${source(fund.code)} · データ期間 ${safe(fund.rows[0].date)} ～ ${safe(fund.rows.at(-1).date)}。過去の初回公表時刻、取引所価格と約定条件は未確認です。</p>
    <div class="table-scroll">${table('ETF 独立期間のモデル比較', ['保有期間', '条件', '発生回数', '勝率', '95% CI',
      '平均損益', '上昇割合', '下落割合', '追加価値／機会', '補正 p', '独立期間'], compare)}</div>
    <p class="note">下落方向の勝率と損益は対称な仮想計算です。追加価値は同一の独立期間で、非発生時をゼロとする機会当たりの差。両モデル16件未満の場合、差と p 値は未評価です。補正 p は銘柄内の期間に Holm 補正を適用します。</p>
    <h3 class="spaced">開発期間で探索したフロー併用条件</h3><div class="table-scroll">${table('ETF 条件探索', ['保有期間', '方向', '20日 NAV モメンタム', '流入率', '変動環境'], rules)}</div>
    <h3 class="spaced">フローの先行相関</h3><div class="table-scroll">${table('ETF 先行相関', ['保有期間', '2日前の流入率', '4日前の流入率', '7日前の流入率'], correlations)}</div>`;
}

function color(value) {
  return value == null ? '' : value > 0 ? 'positive' : value < 0 ? 'negative' : '';
}

function renderDate() {
  const date = days[Number($('etf-time').value)];
  $('etf-day').value = date;
  displayed = [...loaded.values()].map((fund) => ({ fund, row: fund.byDate.get(date) }))
    .sort((a, b) => (b.row?.rate ?? -Infinity) - (a.row?.rate ?? -Infinity));
  const heat = (value) => value == null ? '—' : `<span class="etf-heat ${color(value)}" style="--shade:${Math.min(1, Math.abs(value) / .02)}">${percent(value)}</span>`;
  $('etf-ranking').innerHTML = table('ETF の推定流入率ランキング', ['コード', '対象', '推定純設定額',
    '流入率', '流入率の前日差', '分配込み NAV 前日比', '方向の乖離', '判定'], displayed.map(({ fund, row }) => [
    `<button class="table-link" data-fund="${fund.code}">${safe(description(fund.code))}</button>`,
    safe(funds[fund.code].join(' · ')), amount(row?.flow), heat(row?.rate), heat(row?.acceleration),
    heat(row?.navReturn),
    row?.rate == null || row.navReturn == null ? '—' : row.rate * row.navReturn < 0 ? '逆方向' : row.rate * row.navReturn > 0 ? '同方向' : '横ばいを含む',
    '監視',
  ]));
  requestDraw();
}

const canvas = $('etf-network');
function chart(time) {
  const rect = canvas.getBoundingClientRect();
  if (!rect.width || !rect.height) return;
  const dpi = Math.min(devicePixelRatio || 1, 2);
  const w = rect.width;
  const h = rect.height;
  if (canvas.width !== Math.round(w * dpi) || canvas.height !== Math.round(h * dpi)) {
    canvas.width = Math.round(w * dpi);
    canvas.height = Math.round(h * dpi);
  }
  const ctx = canvas.getContext('2d');
  ctx.setTransform(dpi, 0, 0, dpi, 0, 0);
  ctx.clearRect(0, 0, w, h);
  const visible = displayed.filter(({ row }) => row?.flow).slice(0, 12);
  ctx.font = '12px system-ui';
  ctx.fillStyle = '#a7bad2';
  ctx.fillText(visible.length ? '設定・交換' : 'この日に表示できる推定フローがありません', 8, 24);
  for (const [index, { fund, row }] of visible.entries()) {
    const x0 = 32;
    const x1 = w - 68;
    const y0 = h / 2;
    const y1 = 36 + (index + .5) * (h - 60) / visible.length;
    const middle = (x0 + x1) / 2;
    const ratio = Math.abs(row.flow) / scale;
    const hue = row.flow > 0 ? '#50d8fb' : '#ffd186';
    ctx.strokeStyle = hue;
    ctx.shadowColor = hue;
    ctx.shadowBlur = 5;
    ctx.lineWidth = Math.max(1, 16 * ratio);
    ctx.setLineDash([5, 4]);
    ctx.beginPath();
    ctx.moveTo(x0, y0);
    ctx.bezierCurveTo(middle, y0, middle, y1, x1, y1);
    ctx.stroke();
    ctx.shadowBlur = 0;
    ctx.setLineDash([]);
    const phase = motion.matches ? .45 : (time * (.00012 + .00028 * ratio)) % 1;
    const t = row.flow > 0 ? phase : 1 - phase;
    const u = 1 - t;
    ctx.fillStyle = hue;
    ctx.beginPath();
    ctx.arc(u ** 3 * x0 + 3 * u * t * middle + t ** 3 * x1,
      (u ** 3 + 3 * u * u * t) * y0 + (3 * u * t * t + t ** 3) * y1, 2.4, 0, Math.PI * 2);
    ctx.fill();
    ctx.fillText(description(fund.code), x1 + 10, y1 + 4);
  }
  if (visible.length && !motion.matches && !document.hidden && rect.bottom > 0 && rect.top < innerHeight) {
    frame = requestAnimationFrame(chart);
  }
}
function requestDraw() {
  cancelAnimationFrame(frame);
  frame = requestAnimationFrame(chart);
}
new ResizeObserver(requestDraw).observe(canvas);
new IntersectionObserver(requestDraw).observe(canvas);
motion.addEventListener('change', requestDraw);
document.addEventListener('visibilitychange', requestDraw);

function stopPlayback() {
  clearInterval(timer);
  timer = undefined;
  $('etf-play').textContent = '再生';
}

$('etf-files').addEventListener('change', async (event) => {
  const current = ++generation;
  const files = [...event.target.files];
  event.target.value = '';
  stopPlayback();
  if (files.length > 20 || files.some((file) => file.size > 2_000_000)) {
    $('etf-status').textContent = '20銘柄まで、最大2 MBの CSV を選んでください。';
    return;
  }
  const errors = [];
  for (const file of files) {
    try {
      const buffer = await file.arrayBuffer();
      if (current !== generation) return;
      let text;
      try { text = new TextDecoder('utf-8', { fatal: true }).decode(buffer); }
      catch { text = new TextDecoder('shift_jis').decode(buffer); }
      const fund = parseFund(text);
      if (!Object.hasOwn(funds, fund.code)) throw Error('対応する東証 ETF 一覧に含まれない銘柄です。');
      fund.byDate = new Map(fund.rows.map((row) => [row.date, row]));
      loaded.set(fund.code, fund);
      checks.delete(fund.code);
    } catch (error) { errors.push(`${file.name} · ${error.message}`); }
  }
  $('etf-status').textContent = [`${loaded.size} 銘柄を端末内に読み込み済み`, ...errors].join(' ｜ ');
  if (!loaded.size) return;
  const all = [...loaded.values()].flatMap((fund) => fund.rows);
  days = [...new Set(all.map((row) => row.date))].sort();
  scale = all.reduce((max, row) => Math.max(max, Math.abs(row.flow ?? 0)), 1);
  $('etf-time').max = days.length - 1;
  $('etf-time').value = days.length - 1;
  $('etf-fund').innerHTML = [...loaded.values()].map((fund) =>
    `<option value="${fund.code}">${safe(description(fund.code))}</option>`).join('');
  $('etf-workspace').hidden = false;
  renderDate();
  renderReport();
});
$('etf-time').addEventListener('input', () => { stopPlayback(); renderDate(); });
$('etf-fund').addEventListener('change', renderReport);
$('etf-ranking').addEventListener('click', (event) => {
  const button = event.target.closest('button[data-fund]');
  if (!button) return;
  $('etf-fund').value = button.dataset.fund;
  renderReport();
  $('etf-fund').focus();
});
$('etf-play').addEventListener('click', () => {
  if (timer) { stopPlayback(); return; }
  const slider = $('etf-time');
  if (slider.value === slider.max) slider.value = Math.max(0, Number(slider.max) - 32);
  renderDate();
  $('etf-play').textContent = '停止';
  timer = setInterval(() => {
    slider.value = Number(slider.value) + 1;
    renderDate();
    if (slider.value === slider.max) stopPlayback();
  }, 350);
});
