const get = (id) => document.getElementById(id);
const fmt = new Intl.NumberFormat('ja-JP', { maximumFractionDigits: 2 });
const integer = new Intl.NumberFormat('ja-JP', { maximumFractionDigits: 0 });
const clock = new Intl.DateTimeFormat('ja-JP', {
  dateStyle: 'medium', timeStyle: 'short', timeZone: 'Asia/Tokyo',
});
const safe = (value) => String(value ?? '').replace(/[&<>"']/g, (c) => (
  { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]
));
const signed = (value, format = fmt) => value == null ? '欠測' : `${value > 0 ? '+' : ''}${format.format(value)}`;
const pct = (value) => value == null ? '—' : `${fmt.format(value * 100)}%`;
const dec = (value) => value == null ? '—' : fmt.format(value);
const tone = (value) => value > 0 ? 'positive' : value < 0 ? 'negative' : '';
const yen = (value) => value == null ? '欠測' : `${signed(value / 1e8, integer)} 億円`;
const dollars = (value) => value == null ? '欠測' : `${signed(value / 1e6)} 百万 USD`;
const detailsCache = new Map();
let catalog = [];
let activePositionDate;
let currentPage = 0;
let detailRequest = 0;

async function json(path) {
  const response = await fetch(path, { cache: 'no-cache' });
  if (!response.ok) throw Error(`HTTP ${response.status}`);
  return response.json();
}

function series(id) {
  if (!detailsCache.has(id)) {
    if (detailsCache.size >= 25) detailsCache.delete(detailsCache.keys().next().value);
    detailsCache.set(id, json(`./series/${encodeURIComponent(id)}.json`).catch((error) => {
      detailsCache.delete(id);
      throw error;
    }));
  }
  return detailsCache.get(id);
}

const companies = {NVDA:'エヌビディア',MSFT:'マイクロソフト',AAPL:'アップル',AMZN:'アマゾン',GOOG:'アルファベット',
  GOOGL:'アルファベット',META:'メタ',TSLA:'テスラ',AMD:'アドバンスト・マイクロ・デバイセズ',AVGO:'ブロードコム',
  JPM:'JPモルガン・チェース',XOM:'エクソンモービル',INTC:'インテル',QCOM:'クアルコム',PLTR:'パランティア',
  MU:'マイクロン・テクノロジー',KO:'コカ・コーラ',WMT:'ウォルマート',COST:'コストコ',UNH:'ユナイテッドヘルス'};
const futures = [
  ['S&P 500','米国大型株指数'],['NASDAQ','米国ナスダック株指数'],['RUSSELL 2000','米国小型株指数'],
  ['CANADIAN DOLLAR','カナダドル'],['AUSTRALIAN DOLLAR','豪ドル'],['NEW ZEALAND DOLLAR','NZドル'],
  ['BRITISH POUND','英ポンド'],['SWISS FRANC','スイスフラン'],['JAPANESE YEN','日本円'],
  ['MEXICAN PESO','メキシコペソ'],['EURO FX','ユーロ'],['BITCOIN','ビットコイン'],['ETHER','イーサリアム'],
  ['GOLD','金'],['SILVER','銀'],['COPPER','銅'],['CRUDE OIL','原油'],['NATURAL GAS','天然ガス'],
];
const referenceNames = {'eia-wti':'WTI（米国原油の現物価格）','eia-brent':'Brent（北海原油の現物価格）',
  'eia-henry':'Henry Hub（米国天然ガスの現物価格）','fed-gz-spread':'GZ（米社債信用スプレッド）',
  'fed-ebp':'EBP（米社債超過債券プレミアム）'};
function seriesLabel(item) {
  if (item.kind==='fx' || item.kind==='rate') return `${item.id}（${item.name}）`;
  if (item.kind==='fundamentals') {
    const code=item.group;
    return `${code}（${companies[code] ?? '日本語名未確認'}）${item.name.slice(code.length)}`;
  }
  if (item.kind==='position') {
    const instrument=item.name.split(' - ')[0], code=item.id.split('-')[1];
    const match=futures.find(([sample]) => instrument.includes(sample));
    return `${code}（${match ? match[1]+'先物' : '日本語名未確認・先物'}） · ${instrument}`;
  }
  return referenceNames[item.id] ?? item.name;
}

const link = (item, label = seriesLabel(item)) =>
  `<button type="button" class="table-link" data-id="${safe(item.id)}">${safe(label)}</button>`;
const url = (value, label) => value?.startsWith('https://')
  ? `<a href="${safe(value)}" target="_blank" rel="noopener noreferrer">${safe(label)}</a>` : '';
const table = (headers, rows, label) =>
  `<table aria-label="${safe(label)}"><thead><tr>${headers.map((h) => `<th scope="col">${h}</th>`).join('')}</tr></thead><tbody>${rows.map((row) => `<tr>${row.map((cell, i) => i ? `<td>${cell}</td>` : `<th scope="row">${cell}</th>`).join('')}</tr>`).join('')}</tbody></table>`;

function headline(flows, count) {
  const first = flows[0].latest;
  const cards = flows.filter((item) => item.id.endsWith('equity')).reverse().map((item) => {
    const value = item.latest.net_flow;
    return `<button class="metric" data-id="${safe(item.id)}"><span>${safe(item.name)}</span>
      <strong class="${tone(value)}">${yen(value)}</strong><span>${safe(item.latest.period_end)} まで</span></button>`;
  });
  get('summary').innerHTML = cards.join('') +
    `<div class="metric"><span>公表日</span><strong>${safe(first.published_date ?? '不明')}</strong><span>財務省の最新版</span></div>
    <div class="metric"><span>収録系列</span><strong>${integer.format(count)}</strong><span>公的統計の観測系列</span></div>`;
  get('flow-period').textContent = `${first.period_start} ～ ${first.period_end} ｜ 円換算`;
}

function ranking(flows) {
  const window = get('window').value;
  const ranked = flows.map((item) => [item, item.statistics.windows[window]])
    .sort(([, a], [, b]) => (b ?? -Infinity) - (a ?? -Infinity));
  const max = Math.max(1, ...ranked.map(([, value]) => Math.abs(value ?? 0)));
  get('ranking').innerHTML = ranked.map(([item, value]) =>
    `<button class="rank-item" data-id="${safe(item.id)}"><span>${safe(item.name)}</span>
    <strong class="${tone(value)}">${yen(value)}</strong><span class="track">
    <i class="${tone(value)}" style="width:${100 * Math.abs(value ?? 0) / max}%"></i></span></button>`).join('');
}

function ticRanking() {
  const direction = Number(get('tic-direction').value);
  const assetChoices = direction === 1
    ? { total: '合計', treas: '米国債', agcy: '米政府機関債', corp: '米社債など', eqty: '米株式' }
    : { total: '合計', govt_bond: '外国政府債', corp_bond: '外国社債', eqty: '外国株式' };
  const asset = Object.hasOwn(assetChoices, get('tic-asset').value) ? get('tic-asset').value : 'total';
  get('tic-asset').innerHTML = Object.entries(assetChoices).map(([id, label]) =>
    `<option value="${id}"${id === asset ? ' selected' : ''}>${label}</option>`).join('');
  const geography = get('tic-geography').value;
  const order = get('tic-order').value;
  const group = catalog.filter((item) => item.kind === 'tic' && item.table === direction &&
    item.asset === asset && item.geography === geography);
  const month = group.map((item) => item.latest.period_end).sort().at(-1);
  const measure = (value) => order === 'absolute' ? Math.abs(value) : order === 'in' ? value : -value;
  const ranking = group.filter(({ latest }) => latest.period_end === month && latest.net_flow != null)
    .filter(({ latest }) => order === 'absolute' || measure(latest.net_flow) > 0)
    .sort((a, b) => measure(b.latest.net_flow) - measure(a.latest.net_flow)).slice(0, 10);
  const max = Math.max(1, ...ranking.map((item) => Math.abs(item.latest.net_flow)));
  get('tic-note').textContent = month ? `${month.slice(0, 7)} 対象 · 単位は百万米ドル` : '該当する観測がありません。';
  get('tic-ranked').innerHTML = ranking.length ? ranking.map((item) => `<button class="rank-item" data-id="${safe(item.id)}">
    <span>${safe(item.name)}</span><strong class="${tone(item.latest.net_flow)}">${dollars(item.latest.net_flow)}</strong>
    <span class="track"><i class="${tone(item.latest.net_flow)}" style="width:${100 * Math.abs(item.latest.net_flow) / max}%"></i></span></button>`).join('')
    : '<p class="note">表示できる取引額がありません。</p>';
}

async function heatmap(flows) {
  const histories = await Promise.all(flows.map((item) => series(item.id)));
  const dates = [...new Set(histories.flatMap(({ rows }) => rows.slice(-10).map((row) => row.period_end)))].sort().slice(-10);
  const byDate = histories.map(({ rows }) => new Map(rows.slice(-10).map((row) => [row.period_end, row.net_flow])));
  const max = Math.max(1, ...byDate.flatMap((values) => dates.map((day) => Math.abs(values.get(day) ?? 0))));
  get('heat').innerHTML = `<table aria-label="資産別フローヒートマップ"><thead><tr><th scope="col">証券種別</th>${dates.map((day) => `<th scope="col" title="${safe(day)}">${safe(day.slice(5))}</th>`).join('')}</tr></thead>
    <tbody>${flows.map((item, index) => `<tr><th scope="row">${link(item)}</th>${dates.map((day) => {
      const value = byDate[index].get(day);
      const color = value > 0 ? '34,192,137' : '227,78,106';
      const alpha = .08 + Math.abs(value ?? 0) / max * .27;
      return `<td class="heat-cell ${tone(value)}" style="background:rgba(${color},${alpha})">${signed(value == null ? null : value / 1e8, integer)}</td>`;
    }).join('')}</tr>`).join('')}</tbody></table>`;
}

function context(canvas) {
  const { width, height } = canvas.getBoundingClientRect();
  const ratio = Math.min(window.devicePixelRatio || 1, 2);
  canvas.width = Math.round(width * ratio);
  canvas.height = Math.round(height * ratio);
  const ctx = canvas.getContext('2d');
  ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
  return { ctx, width, height };
}

function network(flows, scale) {
  const canvas = get('flow-canvas');
  const reduced = matchMedia('(prefers-reduced-motion: reduce)');
  const palette = ['#50d8fb', '#4ee3ad', '#ffd186'];
  const max = scale ?? Math.max(1, ...flows.map((item) => Math.abs(item.latest.net_flow ?? 0)));
  get('flow-key').innerHTML = flows.map((item, index) => {
    const value = item.latest.net_flow;
    return `<button class="nowrap" data-id="${safe(item.id)}"><span class="dot" style="color:${palette[index % 3]}"></span>${safe(item.name)} <strong class="${tone(value)}">${yen(value)}</strong></button>`;
  }).join('');
  let frame;
  let surface;
  function draw(time) {
    const { ctx, width: w, height: h } = surface;
    ctx.clearRect(0, 0, w, h);
    const left = 19;
    const right = w - 19;
    const marker = h - 27;
    ctx.fillStyle = '#223a55';
    ctx.fillRect(left - 4, 36, 7, h - 68);
    ctx.fillRect(right - 3, 36, 7, h - 68);
    ctx.fillStyle = '#c6d9ed';
    ctx.font = '600 13px system-ui';
    ctx.textAlign = 'left';
    ctx.fillText('海外', left - 5, marker + 17);
    ctx.textAlign = 'right';
    ctx.fillText('日本', right + 5, marker + 17);
    ctx.textAlign = 'center';
    ctx.fillStyle = '#9bacc3';
    ctx.font = '12px system-ui';
    ctx.fillText('指定報告機関 · 週次純取引', w / 2, 17);
    flows.forEach((item, index) => {
      const value = item.latest.net_flow;
      if (!value) return;
      const y0 = 48 + index * (h - 94) / (flows.length - 1);
      const y1 = 46 + (index < 3 ? index + 3 : index - 3) * (h - 94) / (flows.length - 1);
      const strength = Math.abs(value) / max;
      const color = palette[index % 3];
      const delta = right - left;
      ctx.beginPath();
      ctx.moveTo(left, y0);
      ctx.bezierCurveTo(left + .45 * delta, y0, left + .55 * delta, y1, right, y1);
      ctx.strokeStyle = color;
      ctx.shadowColor = color;
      ctx.shadowBlur = 6;
      ctx.globalAlpha = .56;
      ctx.lineWidth = Math.max(1.25, 18 * strength);
      ctx.stroke();
      ctx.globalAlpha = 1;
      ctx.shadowBlur = 0;
      const toJapan = item.id.startsWith('in-') === (value > 0);
      const count = reduced.matches ? 1 : 4;
      for (let i = 0; i < count; i++) {
        const phase = reduced.matches ? .5 : (time * (.00014 + .00026 * strength) + i / count) % 1;
        const t = toJapan ? phase : 1 - phase;
        const u = 1 - t;
        const x = left + delta * (3 * u * u * t * .45 + 3 * u * t * t * .55 + t ** 3);
        const y = (u ** 3 + 3 * u * u * t) * y0 + (3 * u * t * t + t ** 3) * y1;
        ctx.fillStyle = color;
        ctx.beginPath();
        ctx.arc(x, y, 2 + strength, 0, Math.PI * 2);
        ctx.fill();
        if (reduced.matches) {
          ctx.beginPath();
          ctx.moveTo(x + (toJapan ? 5 : -5), y);
          ctx.lineTo(x, y - 4);
          ctx.lineTo(x, y + 4);
          ctx.fill();
        }
      }
    });
  }

  function loop(time) {
    draw(time);
    frame = requestAnimationFrame(loop);
  }
  const refresh = () => {
    cancelAnimationFrame(frame);
    surface = context(canvas);
    draw(0);
    if (!reduced.matches && !document.hidden && canvas.getBoundingClientRect().bottom > 0 &&
        canvas.getBoundingClientRect().top < innerHeight) frame = requestAnimationFrame(loop);
  };
  return observeNetwork(canvas, reduced, refresh, () => cancelAnimationFrame(frame));
}

function observeNetwork(canvas, motion, refresh, cancel, onIntersection = refresh) {
  let stopped = false;
  const update = () => { if (!stopped) refresh(); };
  const size = new ResizeObserver(update);
  const viewport = new IntersectionObserver((entries) => { if (!stopped) onIntersection(entries); });
  size.observe(canvas);
  viewport.observe(canvas);
  motion.addEventListener('change', update);
  document.addEventListener('visibilitychange', update);
  return () => {
    stopped = true;
    cancel();
    size.disconnect();
    viewport.disconnect();
    motion.removeEventListener('change', update);
    document.removeEventListener('visibilitychange', update);
  };
}

async function weeklyTimeline(flows) {
  let stop = network(flows);
  const histories = await Promise.all(flows.map((item) => series(item.id)));
  const indexes = histories.map(({ rows }) => new Map(rows.map((row) => [row.period_end, row])));
  const days = [...indexes[0].keys()].filter((day) => indexes.every((index) => index.has(day))).reverse();
  const select = get('flow-week');
  select.innerHTML = days.map((day) => `<option>${safe(day)}</option>`).join('');
  select.disabled = !days.length;
  const maximum = Math.max(1, ...histories.flatMap(({ rows }) => rows.map((row) => Math.abs(row.net_flow ?? 0))));
  const render = () => {
    const selected = flows.map((item, index) => ({ ...item, latest: indexes[index].get(select.value) }));
    const row = selected[0].latest;
    get('flow-period').textContent = `${row.period_start ?? row.period_end} ～ ${row.period_end} ｜ 全期間共通の線幅スケール`;
    stop();
    stop = network(selected, maximum);
  };
  select.addEventListener('change', render);
  if (days.length) render();
}

function liquidity(data) {
  const sources = data.sources.filter((source) => source.kind === 'liquidity');
  const items = new Map(catalog.filter((item) => item.kind === 'liquidity').map((item) => [item.source, item]));
  get('liquidity').innerHTML = table(['指標', '公表周期', '対象日', '米ドル', '公表版'],
    sources.map((source) => {
      const item = items.get(source.name);
      return [item ? link(item) : safe(source.name), safe(source.cadence), safe(item?.latest.period_end ?? '欠測'),
        item?.latest.value == null ? '欠測' : `${fmt.format(item.latest.value / 1e6)} 百万 USD`,
        safe(item?.latest.published_date ?? '—')];
    }), '米ドル流動性指標') + '<p class="note">月平均残高と営業日のオペ落札額。いずれも純設定額の集計には含めません。</p>';
}

function moneyFunds(data) {
  const items = catalog.filter((item) => item.kind === 'mmf');
  if (!items.length) {
    get('mmf-period').textContent = 'SEC MMF データを取得できませんでした。';
    return;
  }
  const latest = items[0].latest;
  const archiveNote = data.mmf_status === 'archive'
    ? ` · <span class="badge amber">保存済み公表値</span> 自動取得失敗 · 取得 ${safe(clock.format(new Date(latest.retrieved_at)))} JST` : '';
  get('mmf-period').innerHTML = `${safe(latest.period_start)} ～ ${safe(latest.period_end)} · ${url(items[0].source_page, 'SEC 純設定・解約統計')}${archiveNote}`;
  get('mmf-data').innerHTML = table(
    ['分類', '純設定額', '純資産', '対前月末純資産'],
    items.map((item) => [link(item), `<span class="${tone(item.latest.net_flow)}">${dollars(item.latest.net_flow)}</span>`,
      item.latest.aum == null ? '欠測' : `${fmt.format(item.latest.aum / 1e6)} 百万 USD`, pct(item.latest.flow_rate)]),
    '米国 MMF の月次純設定額と純資産');
  const history = data.mmf_rotation_history ?? {};
  const months = Object.keys(history).reverse();
  if (!months.length) return;
  const selector = get('rotation-month');
  selector.innerHTML = months.map((day) => `<option value="${safe(day)}">${safe(day.slice(0, 7))}</option>`).join('');
  get('mmf-rotation').hidden = false;
  const itemById = new Map(items.map((item) => [item.id, item]));
  const maximum = Math.max(1, ...Object.values(history).flat().map((path) => path.amount));
  let stop = () => {};
  const render = () => {
    stop();
    const paths = history[selector.value];
    get('rotation-canvas').hidden = !paths.length;
    get('rotation-data').innerHTML = paths.length
      ? table(['流出分類', '流入分類', '配分額（推定）'], [...paths].sort((a, b) => b.amount - a.amount)
        .map((path) => [link(itemById.get(path.from)), link(itemById.get(path.to)), dollars(path.amount)]), '推定ローテーション内訳')
      : '<p class="note">この月は有効な流出入の組み合わせがありません。</p>';
    if (paths.length) stop = drawRotations(paths, itemById, maximum);
  };
  selector.addEventListener('change', render);
  render();
}

function drawRotations(paths, items, maximum) {
  const canvas = get('rotation-canvas');
  const left = [...new Set(paths.map((path) => path.from))];
  const right = [...new Set(paths.map((path) => path.to))];
  const motion = matchMedia('(prefers-reduced-motion: reduce)');
  let bounds;
  let frame;
  let visible = false;

  function draw(time) {
    const { ctx, width, height } = bounds;
    ctx.clearRect(0, 0, width, height);
    const x0 = width * .31;
    const x1 = width * .69;
    const y = (ids, id) => height * (ids.indexOf(id) + 1) / (ids.length + 1);
    for (const path of paths) {
      const y0 = y(left, path.from);
      const y1 = y(right, path.to);
      const fraction = path.amount / maximum;
      const midpoint = (x0 + x1) / 2;
      ctx.beginPath();
      ctx.moveTo(x0, y0);
      ctx.bezierCurveTo(midpoint, y0, midpoint, y1, x1, y1);
      ctx.strokeStyle = '#ffd186a8';
      ctx.lineWidth = Math.max(1, 9 * fraction);
      ctx.shadowColor = '#ffbc6277';
      ctx.shadowBlur = 8;
      ctx.setLineDash([5, 5]);
      ctx.stroke();
      ctx.setLineDash([]);
      ctx.shadowBlur = 0;
      const t = motion.matches ? .52 : (time * (.00012 + .00024 * fraction) + fraction) % 1;
      const u = 1 - t;
      const x = u ** 3 * x0 + 3 * u * t * midpoint + t ** 3 * x1;
      const py = (u ** 3 + 3 * u * u * t) * y0 + (3 * u * t * t + t ** 3) * y1;
      ctx.beginPath();
      ctx.fillStyle = '#ffe2b2';
      ctx.arc(x, py, 2 + fraction, 0, Math.PI * 2);
      ctx.fill();
    }
    ctx.fillStyle = '#eaf3ff';
    ctx.font = '600 12px system-ui';
    ctx.textBaseline = 'middle';
    ctx.textAlign = 'right';
    left.forEach((id) => ctx.fillText(items.get(id).name, x0 - 8, y(left, id), x0 - 10));
    ctx.textAlign = 'left';
    right.forEach((id) => ctx.fillText(items.get(id).name, x1 + 8, y(right, id), width - x1 - 10));
  }

  function loop(time) {
    draw(time);
    frame = requestAnimationFrame(loop);
  }

  function refresh() {
    cancelAnimationFrame(frame);
    bounds = context(canvas);
    draw(0);
    if (visible && !document.hidden && !motion.matches) frame = requestAnimationFrame(loop);
  }

  return observeNetwork(canvas, motion, refresh, () => cancelAnimationFrame(frame),
    ([entry]) => { visible = entry.isIntersecting; refresh(); });
}

function monitor() {
  const kind = get('kind').value;
  const query = get('search').value.normalize('NFKC').toLocaleLowerCase().trim().split(/\s+/);
  const active = kind === 'position' && get('active').checked;
  const matches = catalog.filter((item) => {
    if (item.kind !== kind || (active && item.latest.period_end !== activePositionDate)) return false;
    const text = `${item.id} ${item.name} ${item.group}`.normalize('NFKC').toLocaleLowerCase();
    return query.every((word) => text.includes(word));
  }).sort((a, b) => kind === 'position'
    ? (b.latest.open_interest ?? -1) - (a.latest.open_interest ?? -1) || a.name.localeCompare(b.name)
    : a.name.localeCompare(b.name, 'ja'));
  get('active-label').hidden = kind !== 'position';
  get('active-label').style.display = kind === 'position' ? '' : 'none';
  get('monitor-note').textContent = {
    position: 'ネット建玉は契約枚数。直前週との差は資金流入額として集計しません。',
    fx: 'FRB の日次参考値は週単位で公表されます。最新観測日の欠測は「欠測」と表示します。',
    fundamentals: 'SEC に提出された米国会計基準の四半期データ。公表日時は SEC 提出日と区別します。',
    commodity: '世界銀行 Pink Sheet の月次平均。USD/mt はトン当たり、USD/toz はトロイオンス当たり。',
    credit: 'FRB が算出・公表した月次指標。単位はパーセントポイント。',
    spot: 'EIA の日次現物参考値。原則週次で公表され、約定価格として扱いません。',
    rate: 'FRB による観測値。単位は年率 %。',
    flow: '財務省による指定報告機関の週次純取引額。',
    tic: '米財務省 TIC の月次純取引額。国・地域集計を合算しません。',
  }[kind];
  const perPage = 18;
  const totalPages = Math.max(1, Math.ceil(matches.length / perPage));
  currentPage = Math.min(currentPage, totalPages - 1);
  get('page-number').textContent = `${integer.format(matches.length)} 系列 · ${currentPage + 1} / ${totalPages}`;
  get('prev').disabled = currentPage < 1;
  get('next').disabled = currentPage >= totalPages - 1;
  const rows = matches.slice(currentPage * perPage, (currentPage + 1) * perPage).map((item) => {
    const latest = item.latest;
    const outcome = kind === 'flow' ? yen(latest.net_flow) : kind === 'tic' ? dollars(latest.net_flow) : kind === 'position'
      ? `${signed(latest.value, integer)} 枚` : dec(latest.price ?? latest.value);
    const extra = kind === 'position' ? signed(item.statistics.change, integer) : safe(item.unit);
    return [link(item), safe(item.group), outcome, extra, safe(latest.period_end)];
  });
  get('monitor-results').innerHTML = rows.length
    ? table(['名称', '区分', '最新値', kind === 'position' ? '前週差（枚）' : '単位', '対象日'], rows, '市場監視系列')
    : '<p class="note">条件に一致する系列がありません。</p>';
}

function axes(canvas, xValues, yValues, xLabel, plot) {
  const { ctx, width, height } = context(canvas);
  if (!xValues.length || !yValues.length) return;
  const low = Math.min(...yValues);
  const high = Math.max(...yValues);
  const firstX = Math.min(...xValues);
  const lastX = Math.max(...xValues);
  const pad = { top: 13, right: 14, bottom: 37, left: Math.min(100, Math.max(48, fmt.format(high).length * 7)) };
  const xl = width - pad.left - pad.right;
  const yl = height - pad.top - pad.bottom;
  const x = (value) => pad.left + (value - firstX) / ((lastX - firstX) || 1) * xl;
  const y = (value) => pad.top + ((high - value) / ((high - low) || 1)) * yl;
  ctx.font = '11px system-ui';
  for (let i = 0; i <= 4; i++) {
    const py = pad.top + i * yl / 4;
    ctx.beginPath();
    ctx.moveTo(pad.left, py);
    ctx.lineTo(width - pad.right, py);
    ctx.strokeStyle = '#263953';
    ctx.stroke();
    ctx.fillStyle = '#a7bad2';
    ctx.textAlign = 'right';
    ctx.fillText(fmt.format(high - i * (high - low) / 4), pad.left - 4, py + 4);
  }
  ctx.textAlign = 'left';
  ctx.fillText(xLabel, pad.left, height - 10, xl);
  plot({ ctx, x, y });
}

function observePlot(canvas, draw) {
  const observer = new ResizeObserver(() => {
    if (!canvas.isConnected) observer.disconnect();
    else if (canvas.clientWidth > 0) draw();
  });
  observer.observe(canvas);
}

async function detail(id) {
  const request = ++detailRequest;
  const item = catalog.find((entry) => entry.id === id);
  if (!item) return;
  get('detail-title').textContent = seriesLabel(item);
  get('detail-body').innerHTML = '<p class="muted">取得中…</p>';
  if (!get('detail').open) get('detail').showModal();
  try {
    const { rows } = await series(id);
    if (request !== detailRequest || !get('detail').open) return;
    const latest = item.latest;
    const stats = item.statistics;
    const value = (row) => {
      if (['flow', 'tic', 'mmf'].includes(item.kind)) {
        return row.net_flow == null ? null : row.net_flow / (item.kind === 'flow' ? 1e8 : 1e6);
      }
      return row.price ?? row.value;
    };
    const displayUnit = item.kind === 'flow' ? '億円' : ['tic', 'mmf'].includes(item.kind) ? '百万 USD' : item.unit;
    const statsText = item.kind === 'fundamentals' ? `<p class="note">${safe(item.concept)} · SEC 提出 ${safe(latest.published_date)} · ${safe(latest.accession)}${item.archived ? ' · 保存済み公表値' : ''}</p>` : item.kind === 'spot' ? `<p class="note">掲載版の公表日 ${safe(item.source_edition)} · 日次値の初回公表時刻は未確認</p>` : item.kind === 'flow'
      ? `<p class="note">Z スコア ${dec(stats.zscore)} ｜ 前週からの増減 ${yen(stats.acceleration)} ｜ 連続流出入 ${stats.streak == null ? '欠測' : signed(stats.streak, integer) + '週'} ｜ 収録期間累積 ${yen(stats.cumulative)}</p>`
      : item.kind === 'position' ? `<p class="note">ネット建玉／総建玉 ${pct(stats.net_share)} ｜ 買い ${dec(latest.positions?.long)} 枚 ｜ 売り ${dec(latest.positions?.short)} 枚</p>`
      : item.kind === 'tic' ? `<p class="note">同月の保有残高 ${dollars(latest.holding_value)}。Form SLT の比較可能な純取引額は2023年2月以降です。</p>`
      : item.kind === 'mmf' ? `<p class="note">純資産 ${dollars(latest.aum)} ｜ 対前月末純資産 ${pct(latest.flow_rate)}
        ｜ ${url(latest.aum_source_url, 'SEC 純資産原データ')}</p>` : '';
    const latestObserved = [...rows].reverse().find((row) => value(row) != null);
    get('detail-body').innerHTML = `<p class="muted">${safe(item.group)} · ${safe(item.id)}</p>
      <div class="metadata"><span>対象 ${safe(latest.period_start)} ～ ${safe(latest.period_end)}</span><span>公表日 ${safe(latest.published_date ?? '不明')}</span>
      <span>取得 ${safe(clock.format(new Date(latest.retrieved_at)))} JST</span><span>最終観測 ${safe(latestObserved?.period_end ?? '欠測')}</span><span>${item.observed} / ${rows.length} 件を観測</span></div>
      <p>最新値 <strong>${safe(value(latest) == null ? '欠測' : fmt.format(value(latest)) + ' ' + displayUnit)}</strong> · ${latest.status === 'observed' ? '実測値' : '欠測'}</p>
      ${statsText}<label class="spaced">表示範囲 <select id="history-size"><option value="60">直近60観測枠</option><option value="260">直近260観測枠</option><option value="0">全期間</option></select></label>
      <canvas id="history-chart" class="detail-chart" role="img" aria-label="実測値の時系列グラフ"></canvas>
      <div class="table-scroll">${table(['対象日', `値（${safe(displayUnit)}）`, '区分'], rows.slice(-10).reverse().map((row) =>
        [safe(row.period_end), value(row) == null ? '欠測' : fmt.format(value(row)), row.status === 'observed' ? '実測' : '欠測']), '直近10件の観測値')}</div>
      <p class="note">出典 ${url(item.source_page, item.source)} · ${url(latest.source_url, '原データ')}${item.kind === 'mmf' ? '' : ' ／ 純資産・流入率は欠測'}</p>`;
    const canvas = get('history-chart');
    const draw = () => {
      const count = Number(get('history-size').value);
      const visible = count ? rows.slice(-count) : rows;
      const values = visible.map(value);
      const times = visible.map((row) => Date.parse(row.period_end) / 86400000);
      axes(canvas, times, values.filter((point) => point != null),
        `${visible[0].period_end} → ${visible.at(-1).period_end}  [${displayUnit}]`, ({ ctx, x, y }) => {
          ctx.beginPath();
          ctx.lineWidth = 1.6;
          ctx.strokeStyle = '#50d8fb';
          let continuous = false;
          values.forEach((point, index) => {
            if (point == null) {
              continuous = false;
              return;
            }
            if (continuous) ctx.lineTo(x(times[index]), y(point));
            else ctx.moveTo(x(times[index]), y(point));
            continuous = true;
          });
          ctx.stroke();
        });
    };
    get('history-size').addEventListener('change', draw);
    observePlot(canvas, draw);
  } catch {
    if (request === detailRequest) get('detail-body').innerHTML = '<p class="muted">系列を読み込めませんでした。閉じてから再試行してください。</p>';
  }
}

function sources(data) {
  get('source-list').innerHTML = data.sources.map((source) => {
    const items = catalog.filter((item) => item.source === source.name && item.kind === source.kind);
    if (source.unavailable || !items.length) {
      return `<article class="source"><h3>${safe(source.name)} <span class="badge amber">取得失敗</span></h3>
      <p>${safe(source.note)}</p>${url(source.terms, '公表元')}</article>`;
    }
    const newest = items.map((item) => item.latest_observed_period).filter(Boolean).sort().at(-1);
    const dates = [...new Set(items.map((item) => item.latest.retrieved_at))].sort();
    const latest = dates.at(-1);
    const age = newest ? Math.max(0, Math.floor((Date.now() - Date.parse(newest)) / 86400000)) : null;
    const freshness = age == null ? '欠測' : source.archived ? '保存済み公表値' : age > (source.stale_after_days ?? 65) ? '公表対象日の経過に注意' : '';
    const badge = freshness ? ` <span class="badge amber">${freshness}</span>` : '';
    return `<article class="source"><h3>${safe(source.name)} <span class="badge cyan">${safe(source.cadence)}</span>${badge}</h3>
    <p class="muted">最新対象日 ${safe(newest ?? "欠測")}${age == null ? "" : `（${age}日前）`} · 最終取得 ${safe(clock.format(new Date(latest)))} JST</p>
    <p>${safe(source.note)}</p><div>${url(items[0].source_page, '統計公開元')} · ${url(source.terms, '利用条件・資料')}</div></article>`;
  }).join('');
  get('missing').innerHTML = data.missing.map((item) => `<li>${safe(item)}</li>`).join('');
}

async function initResearch() {
  const { research } = await series('DEXJPUS');
  get('research-reason').textContent = research.reason;
  const render = () => {
    const period = research.horizons.find(({ horizon }) => horizon === Number(get('horizon').value));
    if (!period.available) {
      get('research').innerHTML = `<p class="note">検証に必要なサンプルが不足しています。利用可能な非重複サンプル ${period.samples} 件。</p>`;
      return;
    }
    const rows = period.models.filter((model) => model.holdout).map(({ name, walk_forward, holdout: h }) =>
      [safe(name), h.samples, pct(h.win_rate), `${pct(h.ci95[0])} ～ ${pct(h.ci95[1])}`, pct(h.mean_return),
        pct(h.mean_win), pct(h.mean_loss), dec(h.profit_factor), pct(h.max_drawdown), dec(h.sharpe),
        pct(h.benchmark_excess), dec(h.holm_p), safe(`${h.start} ～ ${h.end}`), walk_forward.length]);
    const condition = period.condition;
    get('research').innerHTML = `<p class="note">期間は参考値の観測日数。最終20%を独立検証に使用。取引コスト仮定は往復 ${research.cost_bps} bps。比較対象は同期間の米ドル買い持ち。</p>
      <div class="table-scroll spaced">${table(['モデル', 'n', '勝率', '95% CI', '平均収益', '平均利益', '平均損失',
        'PF', '最大DD', 'Sharpe', '超過収益', 'Holm p', '独立検証期間', '時系列分割数'], rows, '独立検証の成績')}</div>
      <h3 class="spaced">先行相関・条件探索</h3>
      <div class="table-scroll">${table(['特徴量', 'Pearson', 'Spearman'], period.correlations.map((c) =>
        [safe(c.feature), dec(c.pearson), dec(c.spearman)]), '開発期間の先行相関')}</div>
      <canvas id="scatter" class="scatter" role="img" aria-label="5観測日リターンと将来リターンの散布図"></canvas>
      ${condition ? `<p class="note">開発期間で選んだ条件 · ${condition.rules.map((r) =>
        `${safe(r.feature)} ${safe(r.operator)} ${pct(r.threshold)}`).join(' かつ ')}。独立検証 ${condition.holdout_samples} 件、上昇割合 ${pct(condition.holdout_up_fraction)}。</p>` : ''}
      <p class="note">特徴量は14暦日遅らせています。参照値の初回公表履歴・改定、実約定、証拠金、短期金利・スワップは未検証です。現在の上昇確率と価格予測は出しません。</p>`;
    const canvas = get('scatter');
    const xValues = period.scatter.map(([x]) => x * 100);
    const yValues = period.scatter.map(([, y]) => y * 100);
    observePlot(canvas, () => axes(canvas, xValues, yValues,
      '横軸 5観測日リターン (%) · 縦軸 将来リターン (%)', ({ ctx, x, y }) => {
        ctx.fillStyle = '#50d8fb99';
        xValues.forEach((px, index) => {
          ctx.beginPath();
          ctx.arc(x(px), y(yValues[index]), 2.5, 0, Math.PI * 2);
          ctx.fill();
        });
      }));
  };
  get('horizon').addEventListener('change', render);
  render();
}

async function init() {
  try {
    const data = await json('./snapshot.json');
    catalog = data.catalog;
    const flows = catalog.filter((item) => item.kind === 'flow');
    activePositionDate = catalog.filter((item) => item.kind === 'position').map((item) => item.latest.period_end).sort().at(-1);
    get('build-status').textContent = `データ生成 ${clock.format(new Date(data.built_at))} JST · 出典ごとの鮮度は下部に掲載`;
    get('trade').textContent = data.trade_status;
    headline(flows, catalog.length);
    ranking(flows);
    ticRanking();
    moneyFunds(data);
    liquidity(data);
    ['tic-direction', 'tic-asset', 'tic-geography', 'tic-order'].forEach((id) => get(id).addEventListener('change', ticRanking));
    sources(data);
    monitor();
    get('window').addEventListener('change', () => ranking(flows));
    ['kind', 'search', 'active'].forEach((id) => {
      get(id).addEventListener(id === 'search' ? 'input' : 'change', () => {
        currentPage = 0;
        monitor();
      });
    });
    get('prev').addEventListener('click', () => { currentPage--; monitor(); });
    get('next').addEventListener('click', () => { currentPage++; monitor(); });
    document.addEventListener('click', (event) => {
      const button = event.target.closest('button[data-id]');
      if (button) detail(button.dataset.id);
    });
    const results = await Promise.allSettled([heatmap(flows), initResearch(), weeklyTimeline(flows)]);
    ['heat', 'research'].forEach((id, i) => {
      if (results[i].status === 'rejected') get(id).innerHTML = '<p class="note">データの読み込みに失敗しました。ページを再読み込みしてください。</p>';
    });
  } catch {
    get('build-status').textContent = 'データを読み込めませんでした。ページを再読み込みしてください。';
  }
}
init();
