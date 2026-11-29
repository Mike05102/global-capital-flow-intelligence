const get = (id) => document.getElementById(id);
const safe = (value) => String(value ?? '').replace(/[&<>"']/g, (char) =>
  ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[char]);
const fmt = new Intl.NumberFormat('ja-JP', { maximumFractionDigits: 3 });
const num = (value) => value == null ? '—' : fmt.format(value);
let data;
const twseNames = {
  '2330':'台湾積体電路製造（TSMC）','2317':'鴻海精密工業','2454':'メディアテック',
  '2308':'デルタ電子','2303':'聯華電子（UMC）','3711':'日月光投資控股',
  '0050':'台湾大型株50 ETF','006208':'台湾大型株50 ETF','0056':'台湾高配当株ETF',
  '00878':'台湾のESG高配当株ETF','00919':'台湾高配当株ETF',
};
const tpexNames = {'00679B':'米国20年超国債ETF','00687B':'米国20年超国債ETF'};
function taiwanName(code,row) {
  const name=(get('tw-venue').value==='twse' ? twseNames : tpexNames)[code];
  return `${code}（${name ?? `${row.type ?? '台湾証券'}・日本語名未確認` }） · ${row.name}`;
}

function detail(code, row, venue) {
  const report = data.reference[code];
  const usd = venue.fx.twd_per_usd && row.turnover != null ? row.turnover/venue.fx.twd_per_usd : null;
  const yen = usd != null && venue.fx.jpy_per_usd ? usd*venue.fx.jpy_per_usd : null;
  const body = get('tw-detail');
  const columns = report?.lead.map(({horizon, n, pearson, spearman}) =>
    `<tr><th scope="row">${horizon}</th><td>${n}</td><td>${num(pearson)}</td><td>${num(spearman)}</td></tr>`) ?? [];
  body.innerHTML = `<h3>${safe(taiwanName(code,row))}</h3>
    <p class="note">取引日 ${safe(venue.date)} · 始値 ${num(row.open)} TWD · 終値 ${num(row.close)} TWD · 売買高 ${num(row.volume)} 株・口
    · 売買代金 ${num(row.turnover)} TWD · 日次参考換算 ${num(usd)} USD / ${num(yen)} 円</p>
    <p class="note">海外・大陸投資家 ${num(row.net?.[0])} · 投信 ${num(row.net?.[1])} · ディーラー ${num(row.net?.[2])} · 合計 ${num(row.net?.[3])} 株・口</p>
    <p class="note">NAV ${num(row.nav?.[1])} TWD（${safe(row.nav?.[0] ?? '欠測')}） · 発行口数 ${num(row.units?.[1])}（資料日 ${safe(row.units?.[0] ?? '欠測')}）。同一基準日の純設定額は未確認。</p>
    ${report ? `<h3>価格反応の参考調査</h3><p class="note">機関の純買越比率と前収録日比リターン・将来リターンをTWD建てで照合。係数は30件以上で表示します。同時相関 n=${report.same_day.n} · Pearson ${num(report.same_day.pearson)} · Spearman ${num(report.same_day.spearman)}。</p>
      <div class="table-scroll"><table aria-label="台湾の先行相関"><thead><tr><th>収録日</th><th>非重複 n</th><th>Pearson</th><th>Spearman</th></tr></thead><tbody>${columns.join('')}</tbody></table></div>` : ''}`;
  body.hidden = false;
}

function render() {
  const venue = data.markets[get('tw-venue').value];
  get('tw-detail').hidden = true;
  if (!venue) {
    get('tw-status').textContent = 'この市場のデータは欠測です。';
    get('tw-ranks').replaceChildren();
    return;
  }
  const type = get('tw-type').value;
  const query = get('tw-filter').value.trim().toLowerCase();
  const key = (row) => get('tw-order').value === 'turnover' ? row.turnover ?? -1 : Math.abs(row.net?.[3] ?? -0.5);
  const rows = Object.entries(venue.rows).filter(([code, row]) => (!type || row.type === type) &&
    (!query || `${code} ${row.name}`.toLowerCase().includes(query)));
  rows.sort((a, b) => key(b[1]) - key(a[1]) || a[0].localeCompare(b[0]));
  get('tw-status').textContent = `取引日 ${venue.date} · ${rows.length.toLocaleString('ja-JP')} 銘柄 · 1 USD = ${num(venue.fx.twd_per_usd)} TWD（参照）${venue.stale ? ' · 保存値' : ''}`;
  get('tw-ranks').innerHTML = `<table aria-label="台湾の株式とETFの市場データ"><thead><tr><th>コード・銘柄</th><th>種別</th><th>終値 TWD</th><th>売買高</th><th>売買代金 TWD</th><th>機関純買越</th><th>売買高比</th></tr></thead><tbody>
    ${rows.slice(0, 20).map(([code, row]) => {
      const flow = row.net?.[3];
      const ratio = flow != null && row.volume ? 100*flow/row.volume : null;
      return `<tr><th scope="row"><button type="button" class="table-link" data-code="${safe(code)}">${safe(taiwanName(code,row))}</button></th>
      <td>${safe(row.type)}</td><td>${num(row.close)}</td><td>${num(row.volume)}</td><td>${num(row.turnover)}</td>
      <td class="${flow > 0 ? 'positive' : flow < 0 ? 'negative' : ''}">${num(flow)}</td><td>${ratio == null ? '—' : `${num(ratio)}％`}</td></tr>`;
    }).join('')}</tbody></table>`;
  get('tw-ranks').onclick = (event) => {
    const code = event.target.closest('[data-code]')?.dataset.code;
    if (code) detail(code, venue.rows[code], venue);
  };
}

async function init() {
  try {
    const response = await fetch('./taiwan-market.json', { cache: 'no-cache' });
    if (!response.ok) throw Error('Taiwan data unavailable');
    data = await response.json();
    for (const id of ['tw-venue', 'tw-type', 'tw-filter', 'tw-order']) {
      get(id).addEventListener(id === 'tw-filter' ? 'input' : 'change', render);
    }
    get('tw-sources').innerHTML = Object.values(data.credit).map(([publisher, name, catalog]) =>
      `<li>${safe(publisher)} · <a href="${safe(catalog)}">${safe(name)}</a></li>`).join('')
      + `<li><a href="${safe(data.license)}">政府資料開放授權條款 第1版</a></li>`;
    get('tw-adr').innerHTML = `<h3>日本の証券会社の現物ADR掲載</h3>
      <p class="note">台湾の2330（台湾積体電路製造）に対応する米国上場のTSM（台湾積体電路製造の米国預託株）。台湾の値動き・取引条件とADRの価格・為替・発注条件は個別に扱います。</p>
      <ul>${Object.values(data.adr.brokers).map(row =>
        `<li><a href="${safe(row.source)}">${safe(row.broker)}</a> · ${row.status === 'listed' ? '公式一覧で掲載確認' : row.status === 'archived' ? '前回掲載を確認、最新未確認' : '未確認'}
        ${safe(row.as_of ?? row.retrieved_at?.slice(0, 10) ?? '')}</li>`).join('')}</ul>`;
    render();
  } catch {
    get('tw-status').textContent = '台湾の公式データを読み込めませんでした。';
  }
}

init();
