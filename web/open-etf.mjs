const $ = (id) => document.getElementById(id);
const fmt = new Intl.NumberFormat('ja-JP', { maximumFractionDigits: 2 });
const timeFormat = new Intl.DateTimeFormat('ja-JP', { dateStyle: 'medium', timeStyle: 'short', timeZone: 'Asia/Tokyo' });
const safe = (value) => String(value ?? '').replace(/[&<>"']/g, (x) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[x]));
const usd = (n) => n == null ? '—' : `${fmt.format(n / 1e6)} 百万 USD`;
const pct = (n) => n == null ? '—' : `${fmt.format(n)}%`;
const tones = (v) => v > 0 ? 'positive' : v < 0 ? 'negative' : '';
const labels = {
  Stocks: '株式', Bonds: '債券', Commodities: '商品', Allocation: '複合資産',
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
let data;
let index;
let page = 0;
let frame;
let timer;
let paths = [];
let scale = 1;

function draw(time) {
  const { width: w, height: h, top, bottom } = canvas.getBoundingClientRect();
  if (!w || !h) return;
  const dpi = Math.min(devicePixelRatio || 1, 2);
  if (canvas.width !== Math.round(w * dpi) || canvas.height !== Math.round(h * dpi)) {
    canvas.width = Math.round(w * dpi);
    canvas.height = Math.round(h * dpi);
  }
  const ctx = canvas.getContext('2d');
  ctx.setTransform(dpi, 0, 0, dpi, 0, 0);
  ctx.clearRect(0, 0, w, h);
  ctx.font = '600 12px system-ui';
  ctx.fillStyle = '#a9bcd4';
  ctx.fillText(paths.length ? '設定・交換' : '表示できる推定フローはありません。', 10, 24);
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
    ctx.fillText(ticker, x1 + 11, y1 + 4);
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
  const previous = data.sessions[index - 1];
  const all = Object.entries(session.funds);
  const available = all.filter(([, row]) => row[2] === 'ok');
  const flow = available.reduce((total, [, row]) => total + row[0], 0);
  const meta = data.labels;
  const query = $('open-search').value.toLowerCase().trim();
  const group = $('open-group').value;
  const order = $('open-order').value;
  const matched = all.map(([ticker, row]) => ({ ticker, row, metadata: meta[ticker] })).filter(({ ticker, metadata }) =>
    (!group || [metadata.category, metadata.theme, metadata.region].includes(group))
    && `${ticker} ${metadata.name} ${metadata.issuer}`.toLowerCase().includes(query));
  const magnitude = ({ row }) => row[0] == null ? -Infinity : order === 'rate' ? row[1] ?? -Infinity
    : order === 'in' ? row[0] : order === 'out' ? -row[0] : Math.abs(row[0]);
  matched.sort((a, b) => magnitude(b) - magnitude(a) || a.ticker.localeCompare(b.ticker));
  const ordered = [...matched].filter(({ row }) => row[2] === 'ok').sort((a, b) => b.row[0] - a.row[0]);
  paths = [...ordered.filter(({ row }) => row[0] > 0).slice(0, 6),
    ...ordered.filter(({ row }) => row[0] < 0).slice(-6).reverse()];
  $('open-day').value = session.date;
  const top = [...available].sort((a, b) => b[1][0] - a[1][0])[0];
  const summary = [
    ['推定純設定・交換', usd(flow), session.date],
    ['日次推定を確認', `${fmt.format(available.length)} 銘柄`, `除外・欠測 ${fmt.format(all.length - available.length)}`],
    ['最大の推定流入', top?.[1][0] > 0 ? top[0] : '—', top?.[1][0] > 0 ? usd(top[1][0]) : ''],
    ['収録済みの対象日', `${data.sessions.length} 日`, '手動入力不要'],
  ];
  $('open-summary').innerHTML = summary.map(([label, value, description]) =>
    `<div class="metric"><span>${safe(label)}</span><strong>${safe(value)}</strong><span>${safe(description)}</span></div>`).join('');
  const pages = Math.max(1, Math.ceil(matched.length / pageSize));
  page = Math.min(page, pages - 1);
  $('open-filter-note').textContent = `${fmt.format(matched.length)} 銘柄 · ETFIQ 算出値。流入率の差は前収録日比（ポイント）。`;
  $('open-page').textContent = `${page + 1} / ${pages}`;
  $('open-prev').disabled = page === 0;
  $('open-next').disabled = page >= pages - 1;
  $('open-results').innerHTML = table('世界 ETF フローランキング',
    ['コード', 'ファンド', '分類', '推定純設定・交換', '流入率', '流入率の差', '収録5日累計', 'データ状態'],
    matched.slice(page * pageSize, (page + 1) * pageSize).map(({ ticker, metadata, row }) => {
      const before = previous?.funds[ticker]?.[1];
      const recent = data.sessions.slice(Math.max(0, index - 4), index + 1);
      const amounts = recent.map((edition) => edition.funds[ticker]?.[0]);
      const trailing = amounts.length === 5 && amounts.every((n) => n != null)
        ? amounts.reduce((total, n) => total + n, 0) : null;
      const change = before == null || row[1] == null ? null : row[1] - before;
      const taxonomy = [metadata.region, metadata.theme, metadata.category].filter(Boolean).map(groupName).join(' · ');
      return [`<button type="button" class="table-link" data-open-ticker="${safe(ticker)}">${safe(ticker)}</button>`,
        safe(metadata.name), safe(taxonomy || '未分類'), `<span class="${tones(row[0])}">${usd(row[0])}</span>`,
        heat(row[1]), heat(change), usd(trailing), statusName[row[2]] ?? '欠測'];
    }));
  redraw();
}

function showFund(ticker) {
  const info = data.labels[ticker];
  if (!info) return;
  const rows = data.sessions.flatMap((session) => session.funds[ticker] ?
    [[session.date, ...session.funds[ticker], session.first_seen]] : []).reverse();
  const profile = data.profiles[ticker];
  const link = `https://etfiq.com/funds/${encodeURIComponent(ticker.toLowerCase())}`;
  const panel = $('open-detail');
  panel.hidden = false;
  panel.innerHTML = `<div class="section-head"><h2 tabindex="-1" id="open-detail-title">${safe(ticker)} · ${safe(info.name)}</h2>
    <button type="button" id="open-close">閉じる</button></div>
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
    const response = await fetch('./etf-open.json', { cache: 'no-cache' });
    if (!response.ok) throw Error('ETF data unavailable');
    data = await response.json();
    if (!data.sessions.length) throw Error('ETF data missing');
    index = data.sessions.length - 1;
    const latest = data.sessions[index];
    const age = Math.floor((Date.now() - Date.parse(latest.date)) / 86400000);
    const quality = data.state === 'stale' ? ' · 取得失敗、前回データを表示'
      : data.state === 'partial' ? ' · 一部の履歴を未取得' : '';
    $('open-state').textContent = `最新対象日 ${latest.date} ｜ 取得 ${timeFormat.format(new Date(latest.retrieved_at))} JST${quality}${age > 4 ? ' ｜ 更新遅延' : ''}`;
    const keys = [...new Set(Object.values(data.labels).flatMap((item) => [item.category, item.theme, item.region]).filter(Boolean))];
    keys.sort((a, b) => groupName(a).localeCompare(groupName(b), 'ja'));
    $('open-group').innerHTML = '<option value="">全分類</option>' +
      keys.map((key) => `<option value="${safe(key)}">${safe(groupName(key))}</option>`).join('');
    $('open-time').max = index;
    $('open-time').value = index;
    for (const session of data.sessions) {
      for (const row of Object.values(session.funds)) scale = Math.max(scale, Math.abs(row[0] ?? 0));
    }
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
    ['open-group', 'open-order', 'open-search'].forEach((id) =>
      $(id).addEventListener(id === 'open-search' ? 'input' : 'change', () => { page = 0; render(); }));
    $('open-prev').addEventListener('click', () => { page--; render(); });
    $('open-next').addEventListener('click', () => { page++; render(); });
    $('open-results').addEventListener('click', (event) => {
      const button = event.target.closest('button[data-open-ticker]');
      if (button) showFund(button.dataset.openTicker);
    });
    render();
  } catch {
    $('open-state').textContent = '自動 ETF データを読み込めませんでした。';
  }
}

init();
