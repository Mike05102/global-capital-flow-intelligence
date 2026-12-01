const $ = (id) => document.getElementById(id);
const num = new Intl.NumberFormat('ja-JP', {maximumFractionDigits: 2});
const scaled = new Intl.NumberFormat('ja-JP', {maximumFractionDigits: 1});
const motion = matchMedia('(prefers-reduced-motion: reduce)');
export const signed = (n) => n == null ? '欠測' : `${n > 0 ? '+' : ''}${num.format(n)}`;
let conversion = 1;
let yen = false;
export function useCurrency(rate) {
  yen = rate !== 1;
  conversion = rate;
}
export function money(n, sign=true, inYen=false) {
  if (!Number.isFinite(n)) return '欠測';
  const value = Math.abs(n);
  const prefix = n < 0 ? '−' : sign && n > 0 ? '+' : '';
  const unit = inYen ? '円' : '米ドル';
  if (value >= 100e6) return `${prefix}${scaled.format(value / 100e6)}億${unit}`;
  if (value < 1e4) return `${prefix}${num.format(value)}${unit}`;
  return `${prefix}${scaled.format(value / 1e4)}万${unit}`;
}
export const cash = (n, sign=true) => money(n == null ? null : n*conversion,sign,yen);
const el = (tag, value, cls) => {
  const node = document.createElement(tag);
  if (value != null) node.textContent = value;
  if (cls) node.className = cls;
  return node;
};
const direction = (value) => value > 0 ? 'positive' : value < 0 ? 'negative' : '';
const usable = (row) => row?.[2] === 'ok' && Number.isFinite(row[0]);
export const amount = (row) => usable(row) ? row[0] : null;
export const flowAt = (edition, profile) => edition == null ? profile ?? null : amount(edition);
export const description = (ticker, labels) => `${ticker}（${labels[ticker]?.ja ?? '投資対象未確認'}）`;
export const aumRange = (row,minimum=.02) => {
  const value = amount(row), rate = row?.[1];
  if (!value || !Number.isFinite(rate) || Math.abs(rate) < minimum || Math.sign(value) !== Math.sign(rate)) return null;
  const numerator = 100*Math.abs(value);
  const rounded = Math.abs(rate);
  return [numerator/rounded,numerator/(rounded+.005),numerator/(rounded-.005)];
};
export const aum = (row) => aumRange(row)?.[0] ?? null;
export const WINDOW_DAYS=[7,28,91,182,364];

export function fundTimeline(data,sessions,end,ticker) {
  const calendar=[...new Set([...(data.context?.calendar ?? []),...sessions.keys()])].filter((day) => day<=end).sort();
  const standard = data.profiles[ticker]?.daily_single_session ? data.profiles[ticker].daily : [];
  const tape = new Map([...(data.supplemental?.[ticker]?.daily ?? []),...standard]);
  const verified = data.context?.verified_fund_flows?.[ticker]?.values ?? {};
  const values=calendar.map((day) => flowAt(sessions.get(day)?.funds[ticker],verified[day] ?? tape.get(day)));
  return {calendar,values};
}

export function windowMetrics(days, flows) {
  const latest = flows.at(-1);
  const previous = flows.at(-2);
  const currentDay = days.at(-1);
  if (!currentDay) return {previous:null, change:null, streak:null, ratios:{}, typical:null};
  const delta = latest == null || previous == null ? null : latest-previous;
  let streak = latest == null ? null : 0;
  if (latest) {
    for (const value of [...flows].reverse()) {
      if (!value || Math.sign(value)!==Math.sign(latest)) break;
      streak += Math.sign(latest);
    }
  }
  const reference = flows.slice(-21,-1);
  let typical = null;
  if (reference.length===20 && reference.every(Number.isFinite)) {
    const sorted=reference.map(Math.abs).sort((a,b) => a-b);
    const median=(sorted[9]+sorted[10])/2;
    if (median>0 && latest!=null) typical=Math.abs(latest)/median;
  }
  const dayMs=86400000;
  const end=Date.parse(currentDay), first=Date.parse(days[0]);
  const ratios=Object.fromEntries(WINDOW_DAYS.map((distance) => {
    const cutoff=end-distance*dayMs;
    const window=flows.filter((_,i) => Date.parse(days[i])>cutoff);
    const result=first<=cutoff && window.length && window.every(Number.isFinite)
      ? window.reduce((total,n) => total+n,0) : null;
    return [distance,result];
  }));
  return {previous,change:delta,streak,ratios,typical};
}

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

function heat(entries, selectGroup, selected) {
  const key=$('flow-heat-group').value;
  const groups=aggregation(key==='maturity_ja' ? entries.filter(({metadata}) => metadata.asset_ja==='債券') : entries,key);
  const unknown = groups.find((group) => group.name === '分類未確認');
  const sorted = groups.filter((group) => group !== unknown).sort((a,b) => Math.abs(b.net)-Math.abs(a.net));
  const max = Math.max(1,...sorted.map((group) => Math.abs(group.net)));
  if (unknown) sorted.push(unknown);
  const cards = sorted.map((group) => {
    const card = el('button',null,`brief-cell ${direction(group.net)}`);
    card.type='button';
    card.setAttribute('aria-pressed',String(selected?.name===group.name && selected.key===$('flow-heat-group').value));
    card.addEventListener('click',() => selectGroup($('flow-heat-group').value,group.name));
    card.style.setProperty('--amount',Math.min(1,Math.abs(group.net)/max));
    card.append(el('span',group.name),el('strong',cash(group.net)),el('span',`${num.format(group.count)} ファンド`));
    return card;
  });
  $('flow-heat-grid').replaceChildren(...(cards.length ? cards : [el('p','該当データがありません。','note')]));
}

function candidates(sessions, subset) {
  const current = subset ? subset.map(({ticker,row}) => [ticker,row]) : Object.entries(sessions.at(-1).funds);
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

export function fundMap(data, cohort, onSelect, {
  describe=(ticker)=>description(ticker,data.labels), formatter=cash,
  nav=aum, navRange=aumRange, flow=amount, assetLabel='起点純資産', rangeLabel='概算幅',
}={}) {
  const canvas = $('fund-map-canvas');
  const nodes = $('fund-map-nodes');
  const root = $('fund-map');
  let cohortIn=cohort, assetsScale, flowScale;
  function scaleFor(group) {
    const all=[...group.out,...group.in];
    const observations=data.sessions.flatMap(({funds}) => all.map((ticker) => funds[ticker]));
    assetsScale=Math.max(1,...observations.map((row) => nav(row) ?? 0));
    flowScale=Math.max(1,...observations.map((row) => Math.abs(flow(row) ?? 0)));
  }
  scaleFor(cohort);
  let entries = [], frame = 0, visible = false, edition, lastEdition, active;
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
      const side = col < columns.length/2 ? cohortIn.out : cohortIn.in;
      const offset = small ? 0 : col%2*5;
      return side.slice(offset, offset+(small ? 6 : 5)).map((ticker,i,rows) => {
        const y = (i+.85)/(rows.length+.6);
        const row = edition.funds[ticker];
        const button = el('button', describe(ticker), 'fund-map-node');
        button.dataset.key=ticker;
        button.type = 'button';
        button.style.left = `${x*100}%`;
        button.style.top = `${y*100}%`;
        button.setAttribute('aria-pressed',String(active===ticker));
        const estimated=navRange(row);
        const detail=estimated ? ` · ${rangeLabel} ${formatter(estimated[1],false)}–${formatter(estimated[2],false)}` : '';
        button.title = `${describe(ticker)} · ${formatter(flow(row))} · ${assetLabel} ${formatter(nav(row),false)}${detail}`;
        button.append(el('small',formatter(flow(row)),`node-amount ${direction(flow(row))}`));
        button.addEventListener('click',() => onSelect(ticker));
        return {x,y,row,ticker,previous:lastEdition?.funds[ticker],button};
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
    const maxRadius = small ? 21 : 28;
    const progress = motion.matches ? 1 : Math.max(0,Math.min(1,(time-changed)/560));
    const interpolation = progress*progress*(3-2*progress);
    for (const {x,y,row,previous} of entries) {
      const px=x*w, py=y*h-maxRadius-9;
      const value=flow(row);
      const base=nav(row);
      const prior=nav(previous);
      const display=base != null && prior != null ? prior + (base-prior)*interpolation : base;
      const radius=display == null ? 2.3 : maxRadius*Math.sqrt(display/assetsScale);
      const power=Math.abs(value ?? 0)/flowScale;
      const color=value>0 ? '#4ee3ad' : value<0 ? '#ff8596' : '#7891ac';
      const bend=(px+cx)/2;
      if (value) {
        ctx.strokeStyle=color;
        ctx.globalAlpha=.25+.58*power;
        ctx.lineWidth=.75+11*power;
        ctx.setLineDash([4,5]);
        ctx.beginPath();
        ctx.moveTo(cx,cy);
        ctx.bezierCurveTo(bend,cy,bend,py,px,py);
        ctx.stroke();
        ctx.setLineDash([]);
        ctx.fillStyle=color;
        ctx.shadowColor=color;
        ctx.shadowBlur=8;
        const count=motion.matches ? 1 : 2+Math.round(power*28);
        for (let i=0; i<count; i++) {
          const phase=motion.matches ? .57 : (time*(.00015+.00075*power)+i/count)%1;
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
          const modeled=Math.max(0,display+value*interpolation);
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
  canvas.addEventListener('pointerup',(event) => {
    const bounds=canvas.getBoundingClientRect();
    const radius=narrow() ? 21 : 28;
    const point=entries.find(({x,y}) => Math.hypot(event.clientX-bounds.left-x*bounds.width,
      event.clientY-bounds.top-y*bounds.height+radius+9)<=radius+6);
    if(point) onSelect(point.ticker);
  });
  new IntersectionObserver(([entry]) => { visible=entry.isIntersecting; redraw(); }).observe(root);
  document.addEventListener('visibilitychange',redraw);
  motion.addEventListener('change',redraw);
  return (index, ticker, group) => {
    if(group!==cohortIn) {
      cohortIn=group ?? cohort;
      scaleFor(cohortIn);
    }
    const next = data.sessions[index];
    if (next !== edition) {
      lastEdition=edition;
      edition=next;
      changed=performance.now();
    }
    active=ticker;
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

export function homeOverview(data, showFund, filterGroup, selectRow, bookmarks) {
  const cohort = candidates(data.sessions);
  const choices = [...new Set([...cohort.in,...cohort.out])];
  const select = $('flow-chart-fund');
  let ticker = choices[0] ?? Object.keys(data.sessions.at(-1).funds)[0];
  let index = data.sessions.length-1, entries = [], prices = {}, bars = [], mode = 'fund', selected, scoped;
  const clock = new Intl.DateTimeFormat('ja-JP',{dateStyle:'medium',timeStyle:'short',timeZone:'Asia/Tokyo'});
  let charts = [];
  const chartsResize = new ResizeObserver(() => {
    for (const {canvas,values,bars} of charts) drawChart(canvas,values,bars);
  });
  chartsResize.observe($('flow-charts'));
  function selectFund(next, scroll=false, fromMap=false) {
    if (!data.labels[next]) return;
    ticker=next;
    if (mode==='fund') updateMap(index,ticker,scoped ?? cohort);
    selectRow(next,fromMap);
    rankingBars();
    renderChart();
    if (scroll) {
      $('flow-trends').scrollIntoView({behavior:motion.matches ? 'auto' : 'smooth'});
      select.focus({preventScroll:true});
    }
  }
  const updateMap = fundMap(data,cohort,(fund) => selectFund(fund,true,true));
  function rankingBars() {
    const max=Math.max(1,...bars.map(({row}) => Math.abs(row[0])));
    $('flow-ranking-bars').replaceChildren(...bars.map(({ticker:code,row}) => {
      const button=el('button',null,'rank-item');
      button.type='button';
      button.setAttribute('aria-pressed',String(ticker===code));
      const track=el('span',null,'track');
      const fill=el('i',null,direction(row[0]));
      fill.style.width=`${100*Math.abs(row[0])/max}%`;
      track.append(fill);
      button.append(el('span',description(code,data.labels)),el('strong',cash(row[0]),direction(row[0])),track);
      button.addEventListener('click',() => selectFund(code,true));
      return button;
    }));
  }

  function selectGroup(key,name) {
    selected=selected?.key===key && selected?.name===name ? undefined : {key,name};
    filterGroup(selected);
    $('flow-ranking').scrollIntoView({behavior:motion.matches ? 'auto' : 'smooth'});
  }

  function renderReferences() {
    const kind=$('flow-reference-period').value;
    const selector=$('flow-reference-series'), before=selector.value;
    const list=(data.context?.references ?? []).filter((item) => item.frequency===kind);
    selector.replaceChildren(...list.map((item) => {
      const option=el('option',item.name);
      option.value=item.id;
      return option;
    }));
    const item=list.find((row) => row.id===before) ?? list[0];
    const note=$('flow-reference-note');
    const result=$('flow-reference-results');
    if (!item) {
      note.textContent='この公表頻度のデータは欠測です。';
      result.replaceChildren();
      return;
    }
    selector.value=item.id;
    const latest=item.values.filter(([,value]) => value!=null).at(-1)?.[0] ?? '欠測';
    note.textContent=`${item.basis} · 最新の観測 ${latest} · 公表 ${item.published_at ? clock.format(new Date(item.published_at))+' JST' : item.published_date ?? '未確認'} · 取得 ${clock.format(new Date(item.retrieved_at))} JST${item.archived ? ' · 確認済み保存版' : ''} · 異なる公表系列は合算しません。 `;
    const source=el('a','出典');
    source.href=item.source;
    note.append(source);
    const table=gridTable('公表系列の履歴',['対象期末',item.currency==='JPY' ? '純取引額（円）' : '公表額（米ドル）']);
    const body=table.createTBody();
    for (const [date,value] of item.values.slice(-16).reverse()) {
      body.append(headingRow([date,money(value,true,item.currency==='JPY')]));
    }
    result.replaceChildren(table);
  }
  function renderChart() {
    if (!ticker) return;
    const options = [...new Set([ticker,...choices])].map((code) => {
      const option=el('option',description(code,data.labels));
      option.value=code;
      return option;
    });
    select.replaceChildren(...options);
    select.value=ticker;
    const records=new Map(data.sessions.slice(0,index+1).map((session) => [session.date,session]));
    const end=data.sessions[index].date;
    const {calendar,values}=fundTimeline(data,records,end,ticker);
    const {ratios}=windowMetrics(calendar,values);
    const maxFlow=Math.max(1,...Object.values(ratios).filter(Number.isFinite).map(Math.abs));
    $('flow-window-chart').replaceChildren(...WINDOW_DAYS.map((days) => {
      const flow=ratios[days], width=50*Math.abs(flow ?? 0)/maxFlow;
      const row=el('div',null,'flow-window-row'), track=el('span',null,'flow-window-track');
      track.setAttribute('aria-hidden','true');
      if(Number.isFinite(flow)) {
        const fill=el('i',null,direction(flow));
        fill.style.width=`${width}%`;
        fill.style.left=`${flow<0 ? 50-width : 50}%`;
        track.append(fill);
      }
      row.append(el('span',`${days/7}週間`),track,el('strong',cash(flow),direction(flow)));
      return row;
    }));
    const price=prices[ticker]?.points ?? {};
    let running=0, complete=true, started=false;
    const points = calendar.map((date,i) => {
      const flow=values[i];
      started ||= flow!=null;
      complete &&= !started || flow!=null;
      if (complete) running+=flow;
      return {date,flow,cum:started && complete ? running : null,assets:aum(records.get(date)?.funds[ticker]),price:price[date] ?? null};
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
    note.textContent=`${description(ticker,data.labels)} · ${end}。横棒は各期間の累積。時系列の累積は最初に取得した値からで、途中に欠測があると以後は欠測です。価格の参考は分配込み総収益指数です。`;
    if (prices[ticker]?.source?.startsWith('https://etfiq.com/')) {
      const link=el('a','ETFIQ 総収益指数');
      link.href=prices[ticker].source;
      const freshest=Object.entries(price).at(-1);
      if(freshest?.[0]>end && index===data.sessions.length-1)
        note.append(` 参考指数の最終観測 ${freshest[0]} ${num.format(freshest[1])}。`);
      note.append(' ',link);
    }
    const detail=el('button', 'ファンド詳細へ', 'table-link');
    detail.type='button';
    detail.addEventListener('click',() => showFund(ticker));
    note.append(' ',detail);
    const favorite=el('button',bookmarks.isFavorite(ticker) ? 'お気に入りを解除' : 'お気に入りに登録','table-link');
    favorite.type='button';
    favorite.setAttribute('aria-pressed',String(bookmarks.isFavorite(ticker)));
    favorite.addEventListener('click',() => bookmarks.toggleSaved('funds',ticker,description(ticker,data.labels)));
    note.append(' ',favorite);
  }
  document.addEventListener('gcfi:bookmarks-changed',renderChart);
  select.addEventListener('change',() => selectFund(select.value));
  $('flow-heat-group').addEventListener('change',() => heat(entries,selectGroup,selected));
  $('flow-reference-period').addEventListener('change',renderReferences);
  $('flow-reference-series').addEventListener('change',renderReferences);
  renderReferences();
  fetch('./etf-chart.json',{cache:'no-cache'}).then((r) => r.ok ? r.json() : {}).then((document) => {
    prices=document.series ?? {};
    renderChart();
  }).catch(() => {});
  return {selectFund, update(next,funds,nextMode,ranked,filter,subset) {
    index=next;
    entries=funds;
    bars=ranked.slice(0,6);
    mode=nextMode;
    selected=filter;
    scoped=subset && candidates(data.sessions,subset);
    $('fund-map').hidden=mode!=='fund';
    $('open-network').hidden=mode==='fund';
    $('map-caption').textContent=mode==='fund'
      ? `${scoped ? '絞り込み内で対象日の流入・流出上位を表示します。' : '最新号の流入・流出上位を固定して再生します。'}塗り円の面積は日ごとの起点純資産（AUM）概算、色付きの輪はフロー分の演出です。小さい点はAUM欠測。仮想資金プールとの破線は模式図です。`
      : 'この分類の推定流出入を表示します。線は模式図で、表示対象間の直接経路は未確認です。';
    if (mode==='fund') updateMap(index,ticker,scoped ?? cohort);
    summary(entries);
    heat(entries,selectGroup,selected);
    rankingBars();
    renderChart();
  }};
}
