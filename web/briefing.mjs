const $ = (id) => document.getElementById(id);
const escape = (value) => String(value ?? '').replace(/[&<>"']/g, (char) =>
  ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[char]);
const formatter = new Intl.NumberFormat('ja-JP', { maximumFractionDigits: 2 });
const number = (x) => x == null ? '—' : formatter.format(x);
const percent = (x) => x == null ? '—' : `${number(x*100)}％`;
const amount = (x) => x == null ? '—' : `${x > 0 ? '+' : ''}${number(x/1e6)} 百万 USD`;
const state = {ok: '取得済み', partial: '一部取得', stale: '保存済み・取得障害', missing: '欠測'};
const dimensions = {region: '地域', sector: '業種', segment: 'サブセクター', strategy: '投資戦略'};
const groups = {
  'us-stocks': '米国株', 'international-stocks': '海外株', 'sector-stocks': 'セクター株',
  'aggregate-bonds': '総合債券', 'equity-income': '株式インカム', 'technology': 'テクノロジー',
  'treasury': '米国債', 'investment-grade': '投資適格債', core: 'コア', active: 'アクティブ',
  'buffer': '下値保護', leverage: 'レバレッジ', 'emerging-markets': '新興国'
};
let report;

function heatmap() {
  const dimension = $('brief-dimension').value;
  const block = report.groups[dimension];
  const max = Math.max(1, ...[...block.in, ...block.out].map(([, value]) => Math.abs(value)));
  $('brief-heat').innerHTML = [...block.in, ...block.out].map(([name, value]) =>
    `<div class="brief-cell ${value > 0 ? 'positive' : 'negative'}" style="--amount:${Math.abs(value)/max}">
      <span>${escape(groups[name] ?? name)}</span><strong>${escape(amount(value))}</strong></div>`).join('')
    || '<p class="note">この分類のフローは欠測です。</p>';
}

function patternRows() {
  $('brief-patterns').innerHTML = report.patterns.map(item => {
    const interval = item.interval?.map(percent).join(' – ') ?? '—';
    const examples = item.failures.map(({signal, return: value}) => `${signal}（${percent(value)}）`).join('、');
    const similar = item.examples.map(({signal, return: value}) => `${signal}（${percent(value)}）`).join('、');
    const peer = item.peer_source ? ` · <a href="${escape(item.peer_source)}">ETFIQ ${escape(report.fund_names?.[item.peer] ?? item.peer)} 総収益指数</a> · ${escape(item.peer_as_of)}` : '';
    const source = item.source ? `<p class="note"><a href="${escape(item.source)}">ETFIQ ${escape(report.fund_names?.[item.ticker] ?? item.ticker)} 総収益指数</a> · ${escape(item.source_as_of)}${peer}</p>` : '';
    return `<details class="brief-rule"><summary><strong>${escape(item.name)}</strong><span>${escape(item.status)} · 非重複 ${item.sample} 件</span></summary>
      <p class="note">${escape(item.rule)}。</p>
      <div class="brief-stats"><span>発生 ${item.occurrences} 件</span><span>方向一致 ${percent(item.win_rate)}</span>
      <span>95％区間 ${interval}</span><span>平均 ${percent(item.mean_return)}</span><span>条件なし ${percent(item.benchmark_return)}</span></div>
      <p class="note">検証期間 ${escape(item.period?.join(' 〜 ') ?? '—')} · 失敗例 ${escape(examples || '集計対象なし')}</p>
      <p class="note">直近の類似例 ${escape(similar || '集計対象なし')}。 ${escape(item.limitation)}。</p>${source}</details>`;
  }).join('');
}

async function assets() {
  const get = async (file) => {
    const response = await fetch(file, {cache: 'no-cache'});
    if (!response.ok) throw new Error('asset unavailable');
    return response.json();
  };
  await Promise.allSettled([
    get('./reports/structure.json').then((data) => {
      $('structure-overview').textContent = `${number(data.observations)} 条件点 · 採用 ${data.accepted} · ${data.split}から独立期間`;
      const rows = data.hypotheses.map((item) => {
        const h = item.holdout;
        const effect = h.effect_pp == null ? '欠測' : `${h.effect_pp > 0 ? '+' : ''}${number(h.effect_pp)} pp`;
        return `<tr><th scope="row">${escape(item.name)}</th><td>${h.n}</td><td>${h.pairs}</td><td>${escape(effect)}</td></tr>`;
      });
      $('structure-rows').innerHTML = rows.join('');
      $('structure-company').textContent = `企業配分の偏り ${data.company.coverage_days} 収録日を比較。企業の実売買と同業価格を結びつけた標本は不足しています。`;
    }),
    get('./reports/research.json').then((data) => {
      const evaluated = data.candidates.filter((item) => item.evaluation !== null).length;
      const dismissed = data.candidates.filter((item) => item.status === '棄却').length;
      $('brief-discovery').textContent = `候補探索 ${data.candidates.length} 条件 · 独立期間の集計 ${evaluated} 件 · 棄却 ${dismissed} 件 · 採用 ${data.accepted} 件`;
    }),
    get('./media/index.json').then((data) => {
      if (data.status !== 'ready' || data.as_of !== report.as_of) throw new Error('edition mismatch');
      if (report.episode && report.episode.fund === data.subject) {
        const {fund, name, display, amount, structure} = report.episode;
        const direction = amount < 0 ? '推定流出' : amount > 0 ? '推定流入' : '推定純設定ゼロ';
        const current = structure?.returns[fund]?.pp;
        const comparison = current == null ? '' : ` · 同日総収益 ${current > 0 ? '+' : ''}${number(current)}％`;
        $('film-finding').textContent = `${display ?? `${fund}（${name}）`}の${direction}${comparison}`;
      }
      const select = $('film-format');
      const player = $('film-player');
      const choose = () => {
        const key = select.value;
        const video = data.files[key];
        if (!video || video.path !== `${key}.mp4` || video.transcript !== `${key}.txt`) return;
        player.src = `./media/${key}.mp4`;
        player.poster = key === 'vertical' ? '' : './media/poster.jpg';
        player.classList.toggle('portrait', key === 'vertical');
        $('film-download').href = player.src;
        $('film-transcript').href = `./media/${key}.txt`;
        const duration = video.duration >= 60 ? `${video.duration / 60}分` : `${video.duration}秒`;
        const audio = data.fallback_sentences ? ` · 予備音声 ${data.fallback_sentences}文` : '';
        $('film-status').textContent = `${data.as_of} 対象 · ${video.width}×${video.height} · ${video.fps} fps · ${duration} · ${number(video.bytes / 1e6)} MB${audio}`;
      };
      select.addEventListener('change', choose);
      choose();
      select.disabled = false;
      $('film-body').hidden = false;
    }).catch(() => { $('film-status').textContent = 'この対象日の動画は公開準備中です。'; })
  ]);
}

async function init() {
  try {
    const response = await fetch('./reports/index.json', { cache: 'no-cache' });
    if (!response.ok) throw Error('briefing unavailable');
    report = await response.json();
    if (report.status !== 'ready') throw Error('briefing unavailable');
    $('brief-date').textContent = `対象日 ${report.as_of} · ${state[report.feed_state] ?? '確認中'} · ${report.coverage.toLocaleString('ja-JP')} 銘柄の推定フロー`;
    $('brief-net').textContent = amount(report.net_usd);
    $('brief-concentration').textContent = percent(report.top_inflow_share);
    $('brief-week').textContent = `${report.week.dates.length} 収録日`;
    $('brief-image').src = './reports/x.png';
    $('brief-dimension').addEventListener('change', heatmap);
    heatmap();
    patternRows();
    const study = report.forward;
    if (study) {
      const settled = study.cases.filter((item) => item.result !== null).length;
      $('brief-forward').textContent = `前向き参考研究 · 条件確認 ${Object.keys(study.reviewed_through).length} 種類 · 登録 ${study.cases.length} 件 · 結果確定 ${settled} 件`;
    }
    $('brief-body').hidden = false;
    await assets();
  } catch {
    $('brief-date').textContent = '最新レポートがありません。';
  }
}

init();
