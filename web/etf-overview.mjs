const $ = (id) => document.getElementById(id);
const num = new Intl.NumberFormat('ja-JP', {maximumFractionDigits: 2});
const scaled = new Intl.NumberFormat('ja-JP', {maximumFractionDigits: 1});
const motion = matchMedia('(prefers-reduced-motion: reduce)');
export const signed = (n) => n == null ? '欠測' : `${n > 0 ? '+' : ''}${num.format(n)}`;
export const cash = (n, sign = true) => {
  if (!Number.isFinite(n)) return '欠測';
  const value = Math.abs(n);
  const prefix = n < 0 ? '−' : sign && n > 0 ? '+' : '';
  if (value >= 100e6) return `${prefix}${scaled.format(value / 100e6)}億米ドル`;
  if (value < 1e4) return `${prefix}${num.format(value)}米ドル`;
  return `${prefix}${scaled.format(value / 1e4)}万米ドル`;
};
const el = (tag, value, cls) => {
  const node = document.createElement(tag);
  if (value != null) node.textContent = value;
  if (cls) node.className = cls;
  return node;
};
const direction = (value) => value > 0 ? 'positive' : value < 0 ? 'negative' : '';
const usable = (row) => row?.[2] === 'ok' && Number.isFinite(row[0]);
export const amount = (row) => usable(row) ? row[0] : null;
export const description = (ticker, labels) => `${ticker}（${labels[ticker]?.ja ?? '投資対象未確認'}）`;
export const aum = (row) => {
  const value = amount(row), rate = row?.[1];
  // ETFIQ publishes the computed percentage to two decimal places.
  // Smaller rates can imply more than ~10% rounding error.
  if (!value || !Number.isFinite(rate) || Math.abs(rate) < .05 || Math.sign(value) !== Math.sign(rate)) return null;
  return value * 100 / rate;
};

export function aggregation(entries, key) {
  const groups = new Map();
  for (const {row, metadata} of entries) {
    const name = metadata[key] ?? '分類未確認';
    const group = groups.get(name) ?? {name, in: 0, out: 0, count: 0};
    if (row[0] > 0) group.in += row[0];
    if (row[0] < 0) group.out += row[0];
    group.count++;
    groups.set(name, group);
  }
  return [...groups.values()].map((group) => ({...group, net: group.in+group.out}));
}

function headingRow(values, tag = 'td') {
  const row = el('tr');
  values.forEach((cell) => {
    const node = el(tag, cell);
    if (tag === 'th') node.scope = 'col';
    row.append(node);
  });
  return row;
}

function gridTable(label, headings) {
  const table = el('table');
  table.setAttribute('aria-label', label);
  table.createTHead().append(headingRow(headings, 'th'));
  return table;
}

function summary(entries) {
  const sections = [
    ['主要資産', 'asset_ja'], ['投資対象地域', 'region_ja'], ['主要産業', 'sector_ja'],
  ].map(([title,key]) => {
    const block = el('section', null, 'flow-summary-card');
    const tbody = gridTable(title, ['分類', '流入', '流出']).createTBody();
    const values = aggregation(entries, key).filter((group) => group.name !== '分類未確認');
    values.sort((a,b) => (b.in-b.out)-(a.in-a.out));
    for (const group of values.slice(0,4)) {
      const row = headingRow([group.name,cash(group.in),cash(group.out)]);
      row.cells[1].className = direction(group.in);
      row.cells[2].className = direction(group.out);
      tbody.append(row);
    }
    if (!values.length) tbody.append(headingRow(['分類未確認', '欠測', '欠測']));
    block.append(el('h3',title),tbody.closest('table'));
    return block;
  });
  $('flow-group-summary').replaceChildren(...sections);
}

function heat(entries) {
  const groups = aggregation(entries,$('flow-heat-group').value);
  const unknown = groups.find((group) => group.name === '分類未確認');
  const sorted = groups.filter((group) => group !== unknown).sort((a,b) => Math.abs(b.net)-Math.abs(a.net));
  const max = Math.max(1,...sorted.map((group) => Math.abs(group.net)));
  if (unknown) sorted.push(unknown);
  const cards = sorted.map((group) => {
    const card = el('div',null,`brief-cell ${direction(group.net)}`);
    card.style.setProperty('--amount',Math.min(1,Math.abs(group.net)/max));
    card.append(el('span',group.name),el('strong',cash(group.net)),el('span',`${num.format(group.count)} ファンド`));
    return card;
  });
  $('flow-heat-grid').replaceChildren(...(cards.length ? cards : [el('p','該当データがありません。','note')]));
}

function candidates(sessions) {
  const current = Object.entries(sessions.at(-1).funds);
  const significant = (rows, polarity) => rows
    .filter(([,row]) => polarity*(amount(row) ?? 0)>0)
    .sort((a,b) => polarity*(b[1][0]-a[1][0]))
    .slice(0,10).map(([ticker]) => ticker);
  return {in:significant(current,1), out:significant(current,-1)};
}

function surface(canvas) {
  const {width:w,height:h} = canvas.getBoundingClientRect();
  const dpi = Math.min(2,devicePixelRatio || 1);
  if (canvas.width !== Math.round(w*dpi) || canvas.height !== Math.round(h*dpi)) {
    canvas.width = Math.round(w*dpi);
    canvas.height = Math.round(h*dpi);
  }
  const ctx = canvas.getContext('2d');
  ctx.setTransform(dpi,0,0,dpi,0,0);
  ctx.clearRect(0,0,w,h);
  return {ctx,w,h};
}

function circle(ctx,x,y,r) {
  ctx.beginPath();
  ctx.arc(x,y,Math.max(.5,r),0,2*Math.PI);
}

function fundMap(data, cohort, onSelect) {
  const canvas = $('fund-map-canvas');
  const nodes = $('fund-map-nodes');
  const root = $('fund-map');
  const all = [...cohort.out,...cohort.in];
  const observations = data.sessions.flatMap(({funds}) => all.map((ticker) => funds[ticker]));
  const assetsScale = Math.max(1,...observations.map((row) => aum(row) ?? 0));
  const flowScale = Math.max(1,...observations.map((row) => Math.abs(amount(row) ?? 0)));
  let entries = [], frame = 0, visible = false, edition, lastEdition;
  const narrow = () => root.clientWidth < 630;
  function redraw() {
    cancelAnimationFrame(frame);
    if (root.hidden || !edition) return;
    frame = requestAnimationFrame(draw);
  }
  function reflow() {
    if (!edition || root.hidden) return;
    const small = narrow();
    const columns = small ? [.21,.79] : [.115,.32,.68,.885];
    entries = columns.flatMap((x,col) => {
      const side = col < columns.length/2 ? cohort.out : cohort.in;
      const offset = small ? 0 : col%2*5;
      return side.slice(offset, offset+(small ? 6 : 5)).map((ticker,i,rows) => {
        const y = (i+.85)/(rows.length+.6);
        const row = edition.funds[ticker];
        const button = el('button', description(ticker,data.labels), 'fund-map-node');
        button.type = 'button';
        button.style.left = `${x*100}%`;
        button.style.top = `${y*100}%`;
        button.title = `${description(ticker,data.labels)} · ${cash(amount(row))} · 起点純資産 ${cash(aum(row),false)}`;
        button.addEventListener('click',() => onSelect(ticker));
        return {x,y,row,previous:lastEdition?.funds[ticker],button};
      });
    });
    nodes.replaceChildren(...entries.map(({button}) => button));
    redraw();
  }
  let changed = 0;
  function draw(time) {
    const {ctx,w,h} = surface(canvas);
    const small = narrow();
    const cx = w/2, cy = h/2;
    const maxRadius = small ? 24 : 33;
    const interpolation = motion.matches ? 1 : Math.min(1,(time-changed)/420);
    for (const {x,y,row,previous} of entries) {
      const px=x*w, py=y*h-maxRadius-4;
      const value=amount(row);
      const base=aum(row);
      const prior=aum(previous);
      const display=base != null && prior != null ? prior + (base-prior)*interpolation : base;
      const radius=display == null ? 2.3 : maxRadius*Math.sqrt(display/assetsScale);
      const power=Math.abs(value ?? 0)/flowScale;
      const color=value>0 ? '#4ee3ad' : value<0 ? '#ff8596' : '#7891ac';
      const bend=(px+cx)/2;
      if (value) {
        ctx.strokeStyle=color;
        ctx.globalAlpha=.25+.58*power;
        ctx.lineWidth=.65+7*power;
        ctx.setLineDash([4,5]);
        ctx.beginPath();
        ctx.moveTo(cx,cy);
        ctx.bezierCurveTo(bend,cy,bend,py,px,py);
        ctx.stroke();
        ctx.setLineDash([]);
        ctx.fillStyle=color;
        ctx.shadowColor=color;
        ctx.shadowBlur=8;
        const count=motion.matches ? 1 : 3+Math.round(power*7);
        for (let i=0; i<count; i++) {
          const phase=motion.matches ? .57 : (time*(.00016+.0005*power)+i/count)%1;
          const t=value>0 ? phase : 1-phase;
          const u=1-t;
          circle(ctx,u**3*cx+3*u*t*bend+t**3*px,(u**3+3*u*u*t)*cy+(3*u*t*t+t**3)*py,1.25+1.6*power);
          ctx.fill();
        }
        ctx.shadowBlur=0;
      }
      ctx.globalAlpha=1;
      if (display != null) {
        ctx.fillStyle='#102c40';
        ctx.strokeStyle='#648aa4';
        ctx.lineWidth=1;
        circle(ctx,px,py,radius);
        ctx.fill();
        ctx.stroke();
        if (value) {
          const progress = motion.matches ? 1 : .35+.65*((time/1300)%1);
          const modeled=Math.max(0,display+value*progress);
          const reaction=maxRadius*Math.sqrt(modeled/assetsScale);
          ctx.strokeStyle=color;
          ctx.shadowColor=color;
          ctx.shadowBlur=9;
          ctx.lineWidth=2;
          circle(ctx,px,py,reaction);
          ctx.stroke();
          ctx.shadowBlur=0;
        }
      } else {
        ctx.fillStyle=color;
        circle(ctx,px,py,radius);
        ctx.fill();
      }
    }
    if (visible && !motion.matches && !document.hidden && !root.hidden) frame=requestAnimationFrame(draw);
  }
  new ResizeObserver(reflow).observe(root);
  new IntersectionObserver(([entry]) => { visible=entry.isIntersecting; redraw(); }).observe(root);
  document.addEventListener('visibilitychange',redraw);
  motion.addEventListener('change',redraw);
  return (index) => {
    const next = data.sessions[index];
    if (next !== edition) {
      lastEdition=edition;
      edition=next;
      changed=performance.now();
    }
    reflow();
  };
}

function drawChart(canvas, values, bars) {
  const {ctx,w,h} = surface(canvas);
  if (!w || !h) return;
  const valid = values.filter(Number.isFinite);
  if (!valid.length) return;
  const min = bars ? Math.min(0,...valid) : Math.min(...valid);
  const max = bars ? Math.max(0,...valid) : Math.max(...valid);
  const range = max-min || 1;
  const y = (value) => 8+(h-20)*(1-(value-min)/range);
  const step = (w-16)/Math.max(1,values.length);
  const x = (i) => 8+step*(i+.5);
  ctx.strokeStyle='#344b61';
  ctx.lineWidth=1;
  ctx.beginPath();
  ctx.moveTo(8,bars ? y(0) : h-12);
  ctx.lineTo(w-8,bars ? y(0) : h-12);
  ctx.stroke();
  let previous;
  values.forEach((value,i) => {
    if (!Number.isFinite(value)) { previous=null; return; }
    if (bars) {
      ctx.fillStyle=value>=0 ? '#4ee3ad' : '#ff8596';
      ctx.fillRect(x(i)-step*.32,Math.min(y(value),y(0)),Math.max(1,step*.64),Math.max(1,Math.abs(y(value)-y(0))));
    } else {
      ctx.strokeStyle='#50d8fb';
      ctx.fillStyle='#50d8fb';
      ctx.lineWidth=2;
      if (previous) {
        ctx.beginPath();
        ctx.moveTo(...previous);
        ctx.lineTo(x(i),y(value));
        ctx.stroke();
      }
      circle(ctx,x(i),y(value),2.1);
      ctx.fill();
      previous=[x(i),y(value)];
    }
  });
}

export function homeOverview(data, showFund) {
  const cohort = candidates(data.sessions);
  const choices = [...new Set([...cohort.in,...cohort.out])];
  const select = $('flow-chart-fund');
  let ticker = choices[0] ?? Object.keys(data.sessions.at(-1).funds)[0];
  let index = data.sessions.length-1, entries = [], prices = {};
  let charts = [];
  const chartsResize = new ResizeObserver(() => {
    for (const {canvas,values,bars} of charts) drawChart(canvas,values,bars);
  });
  chartsResize.observe($('flow-charts'));
  function selectFund(next, scroll=false) {
    if (!data.labels[next]) return;
    ticker=next;
    renderChart();
    if (scroll) {
      $('flow-trends').scrollIntoView({behavior:motion.matches ? 'auto' : 'smooth'});
      select.focus({preventScroll:true});
    }
  }
  const updateMap = fundMap(data,cohort,(fund) => selectFund(fund,true));
  function renderChart() {
    if (!ticker) return;
    const options = [...new Set([ticker,...choices])].map((code) => {
      const option=el('option',description(code,data.labels));
      option.value=code;
      return option;
    });
    select.replaceChildren(...options);
    select.value=ticker;
    const records=data.sessions.slice(0,index+1);
    const price=prices[ticker]?.points ?? {};
    let running=0, complete=true;
    const points = records.map(({date,funds}) => {
      const flow=amount(funds[ticker]);
      complete &&= flow!=null;
      if (complete) running+=flow;
      return {date,flow,cum:complete ? running : null,assets:aum(funds[ticker]),price:price[date] ?? null};
    }).slice(-32);
    const metrics = [
      ['flow','推定流入・流出',cash,true],['cum','収録開始からの累積フロー',cash,false],
      ['assets','起点純資産（AUM）概算',(v) => cash(v,false),false],['price','価格の参考・分配金込み総収益指数',signed,false],
    ];
    charts=metrics.map(([key,title,format,bars]) => {
      const panel=el('div',null,'flow-mini-chart');
      const canvas=el('canvas');
      canvas.setAttribute('aria-hidden','true');
      const value=points.at(-1)?.[key];
      const values=points.map((row) => row[key]);
      const readout=el('strong',value == null ? '欠測' : key==='price' ? num.format(value) : format(value));
      const axis=el('div',null,'flow-chart-axis');
      axis.append(el('span',points[0]?.date),el('span',points.at(-1)?.date));
      panel.append(el('h3',title),readout);
      if (values.some(Number.isFinite)) panel.append(canvas,axis);
      else panel.append(el('p','この期間に掲載可能な値がありません。','note'));
      return {canvas,values,bars,panel};
    });
    $('flow-charts').replaceChildren(...charts.map(({panel}) => panel));
    charts.forEach(({canvas,values,bars}) => canvas.isConnected && drawChart(canvas,values,bars));
    const table=gridTable('ファンドの時系列',['対象日',...metrics.map(([,title]) => title)]);
    const body=table.createTBody();
    for (const point of [...points].reverse()) {
      body.append(headingRow([point.date,...metrics.map(([key,,format]) =>
        point[key] == null ? '欠測' : key==='price' ? num.format(point[key]) : format(point[key]))]));
    }
    $('flow-history-table').replaceChildren(table);
    const note=$('flow-chart-note');
    note.textContent='累積は収録開始から。途中に欠測があると、以後の累積は欠測になります。価格の参考は分配込みで、取引所終値は未掲載です。';
    if (prices[ticker]?.source?.startsWith('https://etfiq.com/')) {
      const link=el('a','ETFIQ 総収益指数');
      link.href=prices[ticker].source;
      note.append(' ',link);
    }
    const detail=el('button', 'ファンド詳細へ', 'table-link');
    detail.type='button';
    detail.addEventListener('click',() => showFund(ticker));
    note.append(' ',detail);
  }
  select.addEventListener('change',() => selectFund(select.value));
  $('flow-heat-group').addEventListener('change',() => heat(entries));
  fetch('./etf-chart.json',{cache:'no-cache'}).then((r) => r.ok ? r.json() : {}).then((document) => {
    prices=document.series ?? {};
    renderChart();
  }).catch(() => {});
  return {selectFund, update(next,funds, mode) {
    index=next;
    entries=funds;
    $('fund-map').hidden=mode!=='fund';
    $('open-network').hidden=mode==='fund';
    $('map-caption').textContent=mode==='fund'
      ? '最新号の流入・流出上位を固定して再生します。円の面積は起点純資産（AUM）の概算、色付きの輪はフロー分を加減したときの面積、小さい点はAUM欠測。破線は仮想資金プールとの模式図で、ファンド間の直接移動は未確認です。'
      : 'この分類の推定流出入を表示します。線は模式図で、表示対象間の直接経路は未確認です。';
    if (mode==='fund') updateMap(index);
    summary(entries);
    heat(entries);
    renderChart();
  }};
}
