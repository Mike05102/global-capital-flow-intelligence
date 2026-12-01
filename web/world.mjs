import {LATEST, marketObservations, coverage, comparisonPoints, rangeStart, reportingArea} from './market-measure.mjs';

const jp = document.documentElement.lang === 'ja';
const t = (ja, en) => jp ? ja : en;
const locale = jp ? 'ja-JP' : 'en-US';
const $ = (id) => document.getElementById(id);
const root = new URL(document.body.dataset.root, location.href);
const region = new Intl.DisplayNames(locale, {type:'region', fallback:'code'});
const compact = new Map();
const number = new Intl.NumberFormat(locale,{maximumFractionDigits:1});
const reduced = matchMedia('(prefers-reduced-motion: reduce)');
const text = {
  country:t('投資対象国','Investment exposure'),sector:t('産業','Industry'),subsector:t('サブセクター','Subsector'),
  theme:t('投資テーマ','Theme'),asset:t('資産','Asset'),manager:t('運用会社','Manager'),equity:t('個別株への推定配分','Estimated stock exposure'),
  listing:t('現地上場ETF','Locally listed ETFs'),portfolio:t('国際証券投資','Cross-border investment'),
  trades:t('投資主体別売買','Institutional trading'),quarter:t('ファンドの資産取引','Fund asset transactions'),
  coverage:t('収録状況','Coverage'),daily:t('日次','Daily'),weekly:t('週次','Weekly'),monthly:t('月次','Monthly'),
  quarterly:t('四半期','Quarterly'),annual:t('年次','Annual'),inbound:t('対内','Inbound'),outbound:t('対外','Outbound'),
  net:t('純取引','Net'),balance:t('残高','Balance'),observed:t('観測済み','Observed'),missing:t('未収録','Unavailable'),
  portfolio_equity:t('株式・ファンド持分','Portfolio equity'),portfolio_debt:t('債券・債務証券','Portfolio debt'),
  long_term_portfolio:t('長期証券投資','Long-term securities'),
  etf_subscriptions:t('ETF純設定推定','Estimated ETF subscriptions'),institutional_trades:t('投資主体の純売買','Institutional net trading'),
  etf_issuance:t('ETFの純発行','ETF net issuance'),fund_issuance:t('投資ファンドの純発行','Investment fund net issuance'),
  fund_asset_transactions:t('ファンドの資産取引','Fund asset transactions'),in:t('流入','Inflow'),out:t('流出','Outflow'),
  portfolio_partner:t('相手国・地域別の証券投資','Portfolio investment by partner geography'),
  portfolio_investor:t('投資主体別の対外証券投資','Outbound portfolio investment by investor type'),
  mmf_flow:t('MMF純設定','MMF net subscriptions'),mmf_assets:t('MMF純資産','MMF net assets'),
  no:t('この条件に該当する観測はありません。','No observation matches these filters.'),error:t('最新データを読み込めませんでした。静的ページで出典を確認できます。','Data could not load. Sources remain available on the static pages.'),
};

function element(tag, content, klass) {
  const node = document.createElement(tag);
  if (content !== undefined) node.textContent = content;
  if (klass) node.className = klass;
  return node;
}

function redrawOnResize(canvas, redraw) {
  let frame=0;
  const observer=new ResizeObserver(()=>{
    cancelAnimationFrame(frame);
    frame=requestAnimationFrame(redraw);
  });
  observer.observe(canvas);
}

function labelRegion(code) {
  return code === 'U2' ? t('ユーロ圏','Euro area') : region.of(code);
}

function localDate(day) {
  if (!day) return '—';
  return new Intl.DateTimeFormat(locale,{dateStyle:'medium',timeZone:'UTC'}).format(new Date(day+'T00:00:00Z'));
}

function cash(value, currency='USD') {
  if (value === null || value === undefined) return '—';
  if (currency === 'UNITS') return `${value>0?'+':''}${number.format(value)} ${t('口','units')}`;
  if (!compact.has(currency)) compact.set(currency,new Intl.NumberFormat(locale,{
    style:'currency',currency,currencyDisplay:'code',notation:'compact',maximumFractionDigits:2,signDisplay:'exceptZero',
  }));
  return compact.get(currency).format(value);
}

function identity(row) {
  return `${row[0]} · ${jp ? (row[5] || '投資対象未確認') : row[1]}`;
}

function groupName(row, key) {
  if (key === 'country' && /^[A-Z]{2}$/.test(row[1])) return labelRegion(row[1]);
  return row[jp ? 0 : 1];
}

function read(path) {
  return fetch(new URL(path,root), {cache:'no-cache'}).then((response) => {
    if (!response.ok) throw new Error(response.status);
    return response.json();
  });
}

function button(label,onClick) {
  const node=element('button',label);
  node.type='button';
  node.addEventListener('click',onClick);
  return node;
}

function tabs(target, keys, active, pick) {
  target.replaceChildren(...keys.map((key)=>{
    const node=button(text[key] || key,()=>pick(key));
    node.setAttribute('aria-pressed',String(key===active));
    return node;
  }));
}

function setOptions(node, keys, format, previous) {
  node.replaceChildren(...keys.map((key)=>new Option(format(key),key)));
  node.value=keys.includes(previous)?previous:keys[0]||'';
  node.disabled=!keys.length;
}

function lineRow(name,value,ceiling,onClick,currency='USD',note) {
  const row = onClick ? button('', onClick) : element('div');
  row.className='rank-line';
  const desc=element('span',name,'rank-label');
  if (note) desc.append(element('small',note));
  const amount=element('strong',cash(value,currency),value===null?'neutral':value>=0?'positive':'negative');
  const track=element('span',undefined,'mini-track');
  const fill=element('i',undefined,value>=0?'up':'down');
  fill.style.setProperty('--width',`${Math.min(100,100*Math.abs(value || 0)/ceiling)}%`);
  track.append(fill);
  row.append(desc,amount,track);
  return row;
}

function balanceChart(container, rows, currency, title, scale=null) {
  const area=element('div',undefined,'balance-chart');
  area.setAttribute('role','img');
  area.setAttribute('aria-label',title);
  const observed=rows.filter((r)=>r[1]!==null);
  scale??=Math.max(1,...observed.map((r)=>Math.abs(r[1])));
  for (const [date,value] of rows) {
    const wrap=element('span',undefined,'balance-column');
    wrap.title=`${date} ${currency==='ratio'?percent(value):cash(value,currency)}`;
    const bar=element('i',undefined,value===null?'empty':value>=0?'up':'down');
    bar.style.height=value===null?'2px':`${Math.max(1,Math.abs(value)/scale*47)}%`;
    wrap.append(bar);
    area.append(wrap);
  }
  container.append(area);
  if (rows.length) {
    const dates=element('div',undefined,'date-range');
    dates.append(element('span',localDate(rows[0][0])),element('span',localDate(rows.at(-1)[0])));
    container.append(dates);
  }
}

function valuesTable(box, headers, rows) {
  const wrapper=element('div',undefined,'world-scroll');
  const table=element('table');
  const heading=table.createTHead().insertRow();
  for (const title of headers) heading.append(element('th',title));
  const body=table.createTBody();
  for (const values of rows) {
    const line=body.insertRow();
    for (const value of values) line.insertCell().textContent=value??'—';
  }
  wrapper.append(table);
  box.append(wrapper);
}

function installLanguage() {
  let preferred;
  try { preferred=localStorage.getItem('gcfi-language'); } catch { /* Storage is optional. */ }
  for (const link of document.querySelectorAll('[data-language]')) {
    link.addEventListener('click',()=>{
      try { localStorage.setItem('gcfi-language',link.dataset.language); } catch { /* Navigating still works. */ }
    });
    const target=new URL(link.href);
    target.search=location.search;
    target.hash=location.hash;
    link.href=target;
  }
  if (!$('flow-film')) return false;
  const explicit=new URL(location.href).searchParams.get('lang');
  if (explicit==='ja' || explicit==='en') preferred=explicit;
  if (jp && /^#(?:open-|detail-analysis|world-etf|flow-(?:ranking|trends|heatmap|summary)|market-start)/.test(location.hash)) {
    location.replace(new URL(`analysis.html${location.search}${location.hash}`,root));
    return true;
  }
  if (jp && (preferred || navigator.language || '').toLowerCase().startsWith('en')) {
    location.replace(new URL(`en/${location.search}${location.hash}`,root));
    return true;
  }
  return false;
}

function film(data, onChange) {
  const canvas=$('flow-film');
  const context=canvas.getContext('2d');
  const target=$('film-lists');
  const controls=$('film-stages');
  const playback=$('film-play');
  const dates=$('film-date');
  const order=['country','sector','theme','fund'];
  let phase=0, record=data.sessions.at(-1), playing=false, elapsed=0, raf=0, clock=0, drawing=false, sizes={};
  let sides=[[],[]];

  function resize() {
    const {width,height}=canvas.getBoundingClientRect();
    const density=Math.min(1.6,devicePixelRatio || 1);
    const w=Math.max(1,Math.round(width*density)), h=Math.max(1,Math.round(height*density));
    if (canvas.width!==w||canvas.height!==h) {canvas.width=w;canvas.height=h;}
    if (context) context.setTransform(density,0,0,density,0,0);
    sizes={width,height};
    draw(0);
  }

  function scene() {
    const key=order[phase];
    const rows=key==='fund' ? record.leaders.map((r)=>[identity(r),r[2]]) : record.groups[key].map((r)=>[groupName(r,key),r[2]]);
    sides=[rows.filter((r)=>r[1]<0).sort((a,b)=>a[1]-b[1]).slice(0,3),
           rows.filter((r)=>r[1]>0).sort((a,b)=>b[1]-a[1]).slice(0,3)];
    target.replaceChildren(...sides.map((rows,index)=>{
      const col=element('ul',undefined,index?'positive':'negative');
      for (const [name,value] of rows) {
        const gap=element('li');
        gap.append(element('span',name),element('b',cash(value)));
        col.append(gap);
      }
      if (!rows.length) col.append(element('li',t('該当なし','None observed')));
      return col;
    }));
    for (const b of controls.children) b.setAttribute('aria-pressed',String(b.dataset.stage===key));
    draw(elapsed);
  }

  function draw(time) {
    if (!context || !sizes.width) return;
    const {width:w,height:h}=sizes;
    const center=w/2, middle=h*.5;
    context.clearRect(0,0,w,h);
    const ceiling=Math.max(1,...sides.flat().map((row)=>Math.abs(row[1])));
    for (let s=0;s<2;s++) {
      const polarity=s?1:-1;
      const x=center+polarity*w*.29;
      const tone=s?'82,235,174':'255,101,118';
      sides[s].forEach((row,i)=>{
        const y=h*(.25+i*.235);
        const share=Math.abs(row[1])/ceiling;
        const radius=Math.sqrt(share)*Math.min(42,w*.067);
        const gradient=context.createRadialGradient(x,y,0,x,y,Math.max(2,radius*2.4));
        gradient.addColorStop(0,`rgba(${tone},.31)`);
        gradient.addColorStop(1,`rgba(${tone},0)`);
        context.fillStyle=gradient;
        context.beginPath();context.arc(x,y,Math.max(2,radius*2.4),0,Math.PI*2);context.fill();
        context.strokeStyle=`rgba(${tone},.45)`;
        context.lineWidth=.7+share*6;
        context.beginPath();context.moveTo(center,middle);context.quadraticCurveTo(center,y,x,y);context.stroke();
        context.lineWidth=1.15;
        context.beginPath();context.arc(x,y,Math.max(2,radius),0,Math.PI*2);context.stroke();
        for (let n=0;n<3+Math.round(share*12);n++) {
          const position=(time*(.21+share*.47)+n*.139+i*.18)%1;
          const p=s?position:1-position;
          const bx=center+(x-center)*p*p;
          const by=middle+(y-middle)*(2*p-p*p);
          context.beginPath();context.fillStyle=`rgba(${tone},.78)`;
          context.arc(bx,by,share>0.5?2:1.15,0,Math.PI*2);context.fill();
        }
      });
    }
    context.beginPath();context.lineWidth=1.4;context.strokeStyle='rgba(155,212,248,.63)';
    context.arc(center,middle,10,0,Math.PI*2);context.stroke();
  }

  function tick(now) {
    if (!playing || !drawing || document.hidden) { raf=0;clock=0;return; }
    const delta=clock?Math.min(.15,(now-clock)/1000):0;
    elapsed+=delta;
    clock=now;
    if (elapsed>=24) { elapsed=24; toggle(false); return; }
    const next=Math.min(3,Math.floor(elapsed/6));
    if (next!==phase) {phase=next;scene();}
    $('film-progress').style.width=`${elapsed/24*100}%`;
    draw(elapsed);
    raf=requestAnimationFrame(tick);
  }

  function toggle(value) {
    playing=value;
    playback.textContent=value?t('停止','Pause'):elapsed>=24?t('もう一度','Replay'):t('再生','Play');
    playback.setAttribute('aria-pressed',String(value));
    if (value && !raf) raf=requestAnimationFrame(tick);
    if (!value) {cancelAnimationFrame(raf);raf=0;clock=0;}
  }

  playback.addEventListener('click',()=>{
    if (elapsed>=24) { elapsed=0;phase=0;scene(); }
    toggle(!playing);
  });
  controls.addEventListener('click',(event)=>{
    const key=event.target.dataset.stage;
    if (!key) return;
    phase=order.indexOf(key);elapsed=phase*6;
    scene();
  });
  setOptions(dates,data.sessions.map((row)=>row.date).reverse(),localDate,record.date);
  dates.addEventListener('change',()=>{
    record=data.sessions.find((row)=>row.date===dates.value);
    elapsed=0;phase=0;scene();onChange(record);
  });
  redrawOnResize(canvas,resize);
  new IntersectionObserver((entries)=>{
    drawing=entries[0].isIntersecting;
    if (drawing && playing && !raf) raf=requestAnimationFrame(tick);
  }).observe(canvas);
  document.addEventListener('visibilitychange',()=>{
    if (playing && !document.hidden && drawing && !raf) raf=requestAnimationFrame(tick);
  });
  reduced.addEventListener('change',()=>{ if (reduced.matches) toggle(false); });
  scene();onChange(record);toggle(!reduced.matches);
}

const marketKinds = {
  'etf-month':['monthly','etf_issuance'],'etf-quarter':['quarterly','etf_issuance'],'fund-month':['monthly','fund_issuance'],
  listing:['daily','etf_subscriptions'],trades:['daily','institutional_trades'],quarter:['quarterly','fund_asset_transactions'],
  'official-month':['monthly','portfolio'],'official-quarter':['quarterly','portfolio'],'official-equity':['annual','portfolio_equity'],
  'japan-week':['weekly','portfolio_equity'],'us-month':['monthly','long_term_portfolio'],
  'equity-month':['monthly','portfolio_equity'],'equity-quarter':['quarterly','portfolio_equity'],
  'debt-month':['monthly','portfolio_debt'],'debt-quarter':['quarterly','portfolio_debt'],
  'official-annual':['annual','portfolio'],'debt-annual':['annual','portfolio_debt'],
  'japan-debt':['weekly','portfolio_debt'],'tic-partner':['monthly','portfolio_partner'],
  'ca-partner':['quarterly','portfolio_partner'],'oecd-quarter':['quarterly','portfolio'],
  'mmf-flow':['monthly','mmf_flow'],'mmf-assets':['monthly','mmf_assets'],
  'japan-investor':['monthly','portfolio_investor'],
};
Object.assign(text, {'etf-month':t('欧州籍ETF · 月次','European ETF · monthly'),
  'etf-quarter':t('欧州籍ETF · 四半期','European ETF · quarterly'),'fund-month':t('欧州投資ファンド · 月次','European funds · monthly'), 'official-month':t('証券投資 · 月次','Portfolio · monthly'), 'official-quarter':t('証券投資 · 四半期','Portfolio · quarterly'), 'official-equity':t('株式投資 · 年次','Equity · annual'),
  'japan-week':t('日本の証券投資 · 週次','Japan portfolio · weekly'),'us-month':t('米国の長期証券 · 月次','U.S. long-term · monthly'),
  'official-annual':t('証券投資 · 年次','Portfolio · annual'),
  'equity-month':t('株式 · 月次','Equity · monthly'),'equity-quarter':t('株式 · 四半期','Equity · quarterly'),
  'debt-month':t('債券 · 月次','Debt · monthly'),'debt-quarter':t('債券 · 四半期','Debt · quarterly'),
  'debt-annual':t('債券 · 年次','Debt · annual'),'japan-debt':t('日本の債券 · 週次','Japan debt · weekly'),
  'tic-partner':t('米国の長期証券 · 相手地域','U.S. long-term · counterpart areas'),
  'ca-partner':t('カナダ証券投資 · 相手国','Canada portfolio · partner countries'),
  'oecd-quarter':t('OECD証券投資 · 四半期・米ドル','OECD portfolio · quarterly, USD'),
  'japan-investor':t('日本の投資主体 · 月次','Japanese investors · monthly'),
  'mmf-flow':t('米国MMF · 純設定','U.S. MMF · net subscriptions'),'mmf-assets':t('米国MMF · 純資産','U.S. MMF · net assets')});

function percent(value) {
  return Number.isFinite(value)?`${number.format(100*value)}%`:'—';
}

function marketTile(title, value, unit, detail, pick, tone, note) {
  const tile=button('',pick);
  tile.className='market-tile';
  tile.dataset.sign=value===null?'missing':value<0?'out':value>0?'in':'zero';
  tile.style.setProperty('--tint',`${.06+Math.max(0,Math.min(1,tone))*.18}`);
  tile.append(element('b',title),element('strong',cash(value,unit)),element('small',detail));
  if (note) tile.append(element('small',note));
  return tile;
}

function marketDetail(box,row,point,status) {
  box.replaceChildren();
  const last=point || row.points.findLast((item)=>item.value!==null);
  if (!last) {box.textContent=text.no;return;}
  const rows=row.points.filter((p)=>p.observed_on<=last.observed_on);
  box.append(element('h3',[labelRegion(reportingArea(row)),text[row.kind],(jp ? row.name_ja : row.name_en) || row.instrument].filter(Boolean).join(' · ')),
             element('p',`${text[row.frequency]} · ${text[row.direction]} · ${cash(last.value,row.currency)}`,'detail-number'));
  if (status==='stale' || row.status==='archived') box.append(element('p',t('取得障害時の保存済みデータ','Archived data after a source outage'),'caption'));
  if (row.population==='tic_slt') box.append(element('p',t('米国財務省の報告上の相手地域。最終投資家や資金の移動経路は確認できません。',
    'U.S. Treasury reporting geography. The ultimate investor and the route of the money are unknown.'),'caption'));
  if (last.provisional) box.append(element('p',t('暫定値','Provisional'),'caption'));
  if (row.method==='three_official_months') box.append(element('p',t('公式の月次純取引額が3か月揃った四半期のみ合計。','Quarterly total calculated from three published monthly net values.'),'caption'));
  if (row.estimated_scope==='debt_maturities_sum') box.append(element('p',t('公表された中長期債と短期債の純取引額を合計。','Sum of the published net amounts for long- and short-term debt.'),'caption'));
  if (row.method==='abs_assets_sign_reversed') box.append(element('p',t('対外は買い越しがプラスになるよう、ABS原表の符号を反転しました。','The ABS asset sign is reversed so that net purchases abroad are positive.'),'caption'));
  if (row.status==='estimated') box.append(element('p',t('発行済み口数の変化 × 当日の基準価額で推定。','Estimate: change in shares outstanding × same-day NAV.'),'caption'));
  const date=document.createElement('dl');
  date.className='metadata-grid';
  const age=Math.max(0,Math.floor((Date.now()-Date.parse(last.observed_on+'T00:00:00Z'))/86400000));
  for (const [key,value] of [[t('観測日','Observation'),localDate(last.observed_on)],[t('公表日','Publication date'),last.published_on||'—'],
    [t('公表日時','Publication time'),last.published_at||'—'],
    [t('取得日時','Retrieved'),last.retrieved_at||'—'],[t('観測からの経過日数','Days since observation'),number.format(age)],
    [t('出典','Source'),row.source]]) date.append(element('dt',key),element('dd',value));
  box.append(date);
  if (last.dataset_release_on) box.append(element('p',`${t('資料の公表日','Dataset release')} · ${localDate(last.dataset_release_on)}`,'caption'));
  balanceChart(box,rows.slice(-24).map((p)=>[p.observed_on,p.value]),row.currency,t('純取引額の履歴','Net transaction history'));
  const prev=rows.at(-2);
  const window=rows.slice(-4);
  const sum=window.length===4 && window.every((p)=>p.value!==null) ? window.reduce((r,p)=>r+p.value,0):null;
  const delta=`${t('前回差','Change')} ${cash(last.value===null || prev?.value==null ? null:last.value-prev.value,row.currency)}`;
  box.append(element('p',row.direction==='balance'?delta:`${delta} · ${t('直近4観測の累計','Total of the last four observations')} ${cash(sum,row.currency)}`,'caption'));
  const cite=element('a',t('原典','Original source'));
  cite.href=last.source_url;
  const terms=element('a',t('利用条件','Licence'));
  terms.href=row.terms;
  const links=element('div',undefined,'detail-links');
  links.append(cite,terms);
  if (row.ratio_source) {
    const gdp=element('a',t('GDPの出典','GDP source'));gdp.href=row.ratio_source.source_url;links.append(gdp);
  }
  box.append(links);
}

function geography(canvas) {
  const context=canvas.getContext('2d');
  let base, marked=[], hit=[];
  if (!context) return ()=>{};
  function draw() {
    if (!base) return;
    const {width,height}=canvas.getBoundingClientRect();
    if (!width || !height) return;
    const ratio=Math.min(1.5,devicePixelRatio||1);
    const w=Math.round(width*ratio), h=Math.round(height*ratio);
    if (canvas.width!==w || canvas.height!==h) {canvas.width=w;canvas.height=h;}
    context.setTransform(ratio,0,0,ratio,0,0);
    context.clearRect(0,0,width,height);
    const project=([lon,lat])=>[width*(lon+180)/360,height*(88-lat)/148];
    context.strokeStyle='#435a70';context.fillStyle='#1b3446';context.lineWidth=.42;
    for (const ring of base.land) {
      context.beginPath();
      ring.forEach((point,i)=>context[i?'lineTo':'moveTo'](...project(point)));
      context.closePath();context.fill();context.stroke();
    }
    hit=[];
    const unique=new Map();
    for (const marker of marked) {
      if (!unique.has(marker.market)||marker.strength>unique.get(marker.market).strength) unique.set(marker.market,marker);
    }
    for (const marker of [...unique.values()].sort((a,b)=>b.strength-a.strength)) {
      const centre=base.centres[marker.market];
      if (!centre) continue;
      const [x,y]=project(centre);
      const r=2.7+Math.sqrt(marker.strength)*(width<500?8:13);
      const color=marker.value>0?'#79ecbc':marker.value<0?'#ff8193':'#a1b8ca';
      context.globalAlpha=.3;
      context.fillStyle=color;context.beginPath();context.arc(x,y,r,0,2*Math.PI);context.fill();
      context.globalAlpha=.9;
      context.strokeStyle=color;context.lineWidth=1.1;context.stroke();
      context.globalAlpha=1;
      hit.push({x,y,r,choose:marker.choose});
    }
  }
  canvas.addEventListener('click',(event)=>{
    const {left,top}=canvas.getBoundingClientRect();
    const distance=(marker)=>Math.hypot(event.clientX-left-marker.x,event.clientY-top-marker.y);
    const marker=hit.filter((point)=>point.choose&&distance(point)<=point.r+6).sort((a,b)=>distance(a)-distance(b))[0];
    marker?.choose();
  });
  redrawOnResize(canvas,draw);
  read('world-geography.json').then((outline)=>{base=outline;draw();}).catch(()=>{canvas.hidden=true;});
  return (next)=>{marked=next;draw();};
}

function marketComparison(box) {
  const selection=new Map();
  const controls=element('div',undefined,'world-controls');
  const chips=element('div',undefined,'world-tabs');
  const chart=element('div');
  const note=element('p',undefined,'caption');
  note.setAttribute('role','status');
  let rates={},fxPromise;
  function control(name,tag='select') {
    const label=element('label',name), field=element(tag);
    if (tag==='input') field.type='date';
    field.addEventListener('change',paint);label.append(field);controls.append(label);
    return {label,field};
  }
  const period=control(t('比較期間','Comparison period')).field;
  const modes=control(t('指標','Measure')).field;
  const unit=control(t('通貨','Currency')).field;
  const start=control(t('開始日','Start date'),'input');
  const end=control(t('終了日','End date'),'input');
  const ranges={'1d':t('1日','1 day'),'1w':t('1週間','1 week'),1:t('1か月','1 month'),3:t('3か月','3 months'),
    6:t('半年','6 months'),12:t('1年','1 year'),36:t('3年','3 years'),60:t('5年','5 years'),all:t('全期間','All time'),custom:t('日付指定','Custom dates')};
  setOptions(period,['1d','1w','1','3','6','12','36','60','all','custom'],(key)=>ranges[key],'12');
  setOptions(unit,['local','USD','JPY'],(key)=>key==='local'?t('現地通貨','Local currency'):key);
  box.append(element('h3',t('同じ統計で市場を比較','Compare the same measure across markets')),chips,controls,note,chart);
  function paint() {
    const rows=[...selection.values()];
    box.hidden=!rows.length;
    if (!rows.length) return;
    const latest=rows.flatMap((row)=>row.points.map((p)=>p.observed_on)).sort().at(-1);
    const earliest=rows.flatMap((row)=>row.points.map((p)=>p.observed_on)).sort()[0];
    const keys=['amount',...(rows[0].direction==='balance'?[]:['cumulative']),...(rows.some((row)=>row.points.some((p)=>p.gdp_ratio!=null))?['gdp']:[])];
    const measure={amount:t('純額','Net amount'),cumulative:t('選択期間の累計','Cumulative over selected period'),gdp:t('年間GDP比','Share of annual GDP')};
    setOptions(modes,keys,(key)=>measure[key],modes.value);
    unit.disabled=modes.value==='gdp';
    start.label.hidden=end.label.hidden=period.value!=='custom';
    start.field.value ||= earliest;end.field.value ||= latest;
    const until=period.value==='custom'?end.field.value:latest;
    const since=period.value==='custom'?start.field.value:rangeStart(until,period.value);
    const graphs=since<=until?rows.map((row)=>{
      const currency=modes.value==='gdp'?'ratio':unit.value==='local'?row.currency:unit.value;
      return {row,currency,points:comparisonPoints(row,since,until,modes.value,currency,rates)};
    }):[];
    const dates=[...new Set(graphs.flatMap(({points})=>points.map(([day])=>day)))].sort();
    const scale=new Map();
    for (const {currency,points} of graphs) {
      scale.set(currency,Math.max(scale.get(currency)||0,...points.map(([,value])=>Math.abs(value??0))));
    }
    note.textContent=since>until?t('開始日が終了日より後です。','The start date is after the end date.'):
      modes.value==='gdp'?t('対内株式投資 ÷ 同年の名目GDP。世界銀行の両系列が揃う年のみ。','Net inbound equity flow divided by same-year nominal GDP. Both World Bank series must be available.'):
      t('同一通貨のグラフは共通目盛り。換算は観測日以前7日以内のFRB・ECB公表レートを使用し、欠測は空欄にします。',
        'Charts in the same currency share a scale. Conversion uses Federal Reserve or ECB rates from the observation date or the previous seven days. Missing values stay blank.');
    chips.replaceChildren(...[...selection].map(([key,row])=>button(`${labelRegion(reportingArea(row))} ×`,()=>{selection.delete(key);paint();})));
    chart.replaceChildren(...graphs.map(({row,currency,points})=>{
      const panel=element('div',undefined,'market-detail');
      const heading=`${labelRegion(reportingArea(row))} · ${measure[modes.value]}${currency==='ratio'?'':` · ${currency}`}`;
      const last=points.findLast(([,value])=>value!==null);
      panel.append(element('h4',heading));
      if (last) {
        panel.append(element('p',`${localDate(last[0])} · ${currency==='ratio'?percent(last[1]):cash(last[1],currency)}`,'caption'));
        const values=new Map(points);
        balanceChart(panel,dates.map((day)=>[day,values.get(day)??null]),currency,heading,scale.get(currency)||1);
      } else panel.append(element('p',text.no));
      return panel;
    }));
  }
  return {
    add(row) {
      const key=`${reportingArea(row)}:${row.source}`;
      if (!selection.has(key)&&selection.size===4) {
        note.textContent=t('最大4系列です。外す系列を選んでから追加してください。','Compare up to four series. Remove one before adding another.');
        box.scrollIntoView({block:'nearest'});return;
      }
      selection.set(key,row);paint();box.scrollIntoView({block:'nearest'});
      fxPromise ||= read('world-fx.json').then((data)=>{rates=data.rates;paint();}).catch(()=>{});
    },
    reset() {selection.clear();start.field.value=end.field.value='';paint();},
  };
}

function marketBoard(publicData,session) {
  const target=$('market-grid');
  const detail=$('market-detail');
  const selector=$('market-period');
  const direction=$('market-direction');
  const instrument=$('market-instrument');
  const search=$('market-search');
  const scopes=['official-month','official-quarter','oecd-quarter','official-annual','equity-month','equity-quarter','official-equity',
    'debt-month','debt-quarter','debt-annual','japan-week','japan-debt','japan-investor','us-month','tic-partner','ca-partner','listing',
    'etf-month','etf-quarter','fund-month','mmf-flow','mmf-assets','trades','quarter','coverage'];
  const series=Object.values(publicData.feeds).flatMap((feed)=>feed.series.map((row)=>({...row,feedStatus:feed.status})));
  let previousScope='official-month';
  let current=session;
  let marketLimit=36;
  const map=geography($('geo-market'));
  const compare=marketComparison($('market-compare'));
  const descriptions={
    'etf-month':t('ECB公表の純発行。ファンドの籍を集計し、上場する取引所や投資先とは別です。','ECB net issuance by fund domicile. Listing exchanges and investment destinations may differ.'),
    'etf-quarter':t('ECB公表の四半期純発行。国別系列とユーロ圏集計を加算しません。','ECB quarterly net issuance. National and euro area totals overlap.'),
    'fund-month':t('ECB公表の純発行。ファンド全体と株式・債券・ヘッジファンドの内訳には重複があります。','ECB net issuance. The fund total overlaps the equity, bond and hedge fund categories.'),
    'official-month':t('対内証券投資の純額。国・ユーロ圏集計は別々に表示し、通貨を足し合わせません。','Net acquisition of domestic securities by foreign investors. National and euro area series overlap, and currencies stay separate.'),
    'official-quarter':t('四半期の国際証券投資。対内と対外の方向を切り替えられます。','Quarterly portfolio investment, with separate inbound and outbound directions.'),
    'oecd-quarter':t('OECDの国際収支統計。季節調整前の証券投資額を同じ四半期・米ドルで比較できます。',
      'Compare unadjusted portfolio transactions in USD over the same quarter using the OECD balance of payments dataset.'),
    'official-equity':t('外国投資家による株式・ファンド持分の純流入。世界銀行の年次系列では同年のGDP比も比較できます。','Net foreign investment in equity and fund shares. World Bank annual series also support same-year GDP ratios.'),
    'japan-week':t('財務省の指定報告機関ベース。対内・対外の純取引を別々に表示。','Japanese Ministry of Finance designated-reporters measure. Inbound and outbound transactions appear separately.'),
    'japan-investor':t('日本の国際収支統計で居住者による外国証券の純買いを投資主体別に表示します。',
      'Net purchases of foreign securities by Japanese residents, shown by investor type in Japan’s balance of payments.'),
    'us-month':t('米財務省TICの長期証券取引。対米・対外の純取引を別々に表示。','U.S. Treasury TIC long-term securities transactions, with separate inbound and outbound series.'),
    'tic-partner':t('対米は米国証券の保有・取引報告地域、対外は外国証券の発行地域です。直接の移動経路は示しません。',
      'Inbound uses the reported geography for holdings or transactions in U.S. securities. Outbound uses the foreign issuer’s geography. No direct transfer routes are shown.'),
    'ca-partner':t('カナダ統計局の四半期金融勘定にある米国・英国・日本との相手国別純額です。',
      'Quarterly Statistics Canada financial-account transactions by partner country: the U.S., U.K. and Japan.'),
    'mmf-flow':t('SEC公表の米国MMFの申込額から解約額を引いた金額です。種類には重複があります。',
      'U.S. money market fund subscriptions less redemptions, as reported by the SEC. Categories overlap.'),
    'mmf-assets':t('月末時点の米国MMF純資産です。純設定と別の指標です。','Month-end net assets of U.S. money market funds. Net subscriptions are shown separately.'),
    listing:t('上場市場ごとのETF純設定・解約推定。米国の投資対象国別分類とは別です。','ETF subscription estimates by listing market. The investment-exposure classification is shown separately.'),
    trades:t('台湾取引所の投資主体別売買。単位は口数です。','Taiwan exchange institutional trading, measured in fund units.'),
    quarter:t('ファンドによる金融資産の純取得。ファンドの純設定額とは別です。','Net asset transactions by funds. A separate measure from ETF subscriptions.'),
    coverage:t('以下は収録済みの統計の種類。上場ETFの観測がない市場でも年次の公的統計がある場合があります。','An inventory by measurement. Annual official data may be available for markets without observed locally listed ETF flows.'),
  };
  function allowed() {
    const keys=marketKinds[previousScope];
    if(!keys) return [];
    const matches=series.filter((r)=>r.frequency===keys[0]&&r.kind===keys[1]&&(!direction.value||r.direction===direction.value)&&(!instrument.value||r.instrument===instrument.value));
    if(previousScope==='oecd-quarter') return matches.filter((r)=>r.population==='oecd_bpm6');
    if(!['official-month','official-quarter'].includes(previousScope)) return matches;
    const native=new Set(matches.filter((r)=>r.population!=='oecd_bpm6'&&r.points.some((p)=>p.value!==null)).map((r)=>`${r.market}:${r.direction}`));
    return matches.filter((r)=>r.population!=='oecd_bpm6'||!native.has(`${r.market}:${r.direction}`));
  }
  function pick(row,point) {
    marketDetail(detail,row,point,row.feedStatus);
    if (row.aggregate || row.frequency==='daily' || row.currency==='UNITS') return;
    const add=button(t('比較に追加','Add to comparison'),()=>{compare.add(row);});
    detail.append(add);
  }
  function paint() {
    const q=search.value.trim().toLocaleLowerCase(locale);
    const day=selector.value;
    const matches=(title)=>title.toLocaleLowerCase(locale).includes(q);
    if (previousScope==='coverage') {
      $('market-counts').textContent='';
      selector.disabled=true;
      const coverage=publicData.markets.map((key)=>[key,series.filter((s)=>s.market===key),key==='US']);
      const marketNames=coverage.filter(([key])=>matches(`${key} ${labelRegion(key)}`));
      map(marketNames.map(([market,rows,us])=>({market,value:rows.length+(us?1:0),strength:.24})));
      target.replaceChildren(...marketNames.slice(0,marketLimit).map(([key,present,us])=>{
        const observed=present.some((s)=>s.points.some((p)=>p.value!==null)) || us;
        const node=marketTile(labelRegion(key),null,'USD',observed?text.observed:text.missing,()=>{
          detail.replaceChildren(element('h3',labelRegion(key)));
          for (const row of present) {
            const last=row.points.findLast((p)=>p.value!==null);
            const link=button(`${text[row.kind]} · ${text[row.frequency]} · ${last?localDate(last.observed_on):text.missing}`,()=>marketDetail(detail,row,last,row.feedStatus));
            detail.append(link);
          }
        },0,observed?`${present.length+(us?1:0)} ${t('系列','series')}`:t('対象データなし','No eligible data'));
        return node;
      }));
      if (marketNames.length>marketLimit) target.append(button(t('さらに表示','Show more'),()=>{marketLimit+=36;paint();}));
      return;
    }
    const sources=allowed();
    const rows=marketObservations(sources,day).map(({row,point})=>{
      const title=[labelRegion(reportingArea(row)),(jp ? row.name_ja : row.name_en)||row.instrument,row.direction==='outbound'?text.outbound:null].filter(Boolean).join(' · ');
      return {row,point,title};
    });
    if (previousScope==='listing') rows.unshift({market:'US',title:t('米国上場ETF','U.S.-listed ETFs'),point:day===LATEST||day===current.date?{value:current.net,observed_on:current.date}:null, row:null});
    const matching=rows.filter(({title,point})=>matches(title)&&point?.value!=null);
    const statistics=coverage(sources,matching.slice(0,marketLimit));
    const count=$('market-counts');
    count.dataset.shown=statistics.shown;
    count.textContent=previousScope==='listing'?'':t(
      `表示 ${statistics.shown} / 収録 ${statistics.markets} 市場 · ${statistics.series}系列 · ${number.format(statistics.observations)}観測 · 最も新しい観測 ${localDate(statistics.latest)}`,
      `Showing ${statistics.shown} of ${statistics.markets} markets · ${statistics.series} series · ${number.format(statistics.observations)} observations · newest ${localDate(statistics.latest)}`);
    const unitMaximum={};
    for (const {row,point} of matching) unitMaximum[row?.currency||'USD']=Math.max(unitMaximum[row?.currency||'USD']||1,Math.abs(point.value));
    map(matching.map(({row,point,market})=>({market:row?reportingArea(row):market,value:point.value,
      strength:Math.abs(point.value)/unitMaximum[row?.currency||'USD'],
      choose:()=>{if(row) pick(row,point); else target.querySelector('button')?.click();}})));
    target.replaceChildren(...matching.slice(0,marketLimit).map(({row,point,title,market})=>{
      const tile=marketTile(title,point.value,row?.currency||'USD',localDate(point.observed_on),()=>{
      if (row) pick(row,point);
      else detail.replaceChildren(element('h3',title),element('p',`${text.etf_subscriptions} · ${cash(point.value)} · ETFIQ`));
      },Math.abs(point.value)/unitMaximum[row?.currency||'USD'],row?.feedStatus==='stale'||row?.status==='archived'?t('保存済み','Archived'):row?.source||'ETFIQ');
      tile.dataset.market=row?reportingArea(row):market;tile.dataset.observed=point.observed_on;
      return tile;
    }));
    if (!matching.length) target.append(element('p',text.no,'caption'));
    if (matching.length>marketLimit) {
      const more=button(t('さらに表示','Show more'),()=>{marketLimit+=36;paint();});
      more.classList.add('market-grid-more');target.append(more);
    }
  }
  function choose(key, selectedDirection, selectedInstrument) {
    previousScope=key;marketLimit=36;direction.value='';instrument.value='';
    tabs($('market-tabs'),scopes,key,(scope)=>choose(scope));
    const choices=[...new Set(allowed().map((row)=>row.direction))].sort();
    setOptions(direction,choices,(value)=>text[value],selectedDirection);
    $('market-direction-label').hidden=choices.length<2;
    const categories=new Map(allowed().filter((row)=>row.name_en).map((row)=>[row.instrument,jp?row.name_ja:row.name_en]));
    const first=new Set(['T0','total']);
    const unique=[...categories.keys()].sort((a,b)=>first.has(a)?-1:first.has(b)?1:a.localeCompare(b));
    setOptions(instrument,unique,(value)=>categories.get(value),selectedInstrument);
    $('market-instrument-label').hidden=unique.length<2;
    const periods=allowed().flatMap((s)=>s.points.filter((p)=>p.value!==null).map((p)=>p.observed_on));
    if (key==='listing') periods.push(current.date);
    const days=[...new Set(periods)].sort().reverse();
    setOptions(selector,days.length?[LATEST,...days]:[],(day)=>day===LATEST?t('各市場の最新','Latest per market'):localDate(day));
    $('market-scope').textContent=(descriptions[key]||t('国際収支の純取引額。対内・対外を別々に表示します。','Net balance-of-payments transactions, separated by direction.'))+' '+
      (key==='coverage'?'':t('「各市場の最新」では観測日が異なります。同じ期間を比べるには日付を選択してください。','Latest per market may show different dates. Select a date for a common-period comparison.'));
    compare.reset();
    detail.replaceChildren();paint();
  }
  search.addEventListener('input',()=>{marketLimit=36;paint();});
  selector.addEventListener('change',()=>{marketLimit=36;detail.replaceChildren();paint();});
  direction.addEventListener('change',()=>choose(previousScope,direction.value,instrument.value));
  instrument.addEventListener('change',()=>choose(previousScope,direction.value,instrument.value));
  const covered=new Set(series.filter((s)=>!s.aggregate&&s.points.some((p)=>p.value!==null)).map((s)=>s.market));
  covered.add('US');
  $('market-coverage').textContent=t(`${covered.size}の国・地域に収録あり`,`${covered.size} reporting economies`);
  choose(previousScope);
  return (edition)=>{current=edition;if (previousScope==='listing') choose('listing');};
}

function fundDescription(row, frame) {
  const target=$('fund-detail');
  if (!target) return;
  target.replaceChildren(element('h3',identity(row)),element('p',`${cash(row[2])} · ${localDate(frame.date)}`,'detail-number'));
  const comparison=row[3]===null?'—':cash(row[3]);
  const rate=row[4]===null?'—':`${number.format(row[4])}%`;
  target.append(element('p',`${t('前回差','Change')} ${comparison} · ${text.in} ${t('率','rate')} ${rate}`,'caption'));
  const windows=Object.entries(row[6]||{}).filter(([days])=>Number(days)>1);
  if (windows.length) valuesTable(target,[t('取引日数','Sessions'),t('累積フロー','Cumulative flows')],windows.map(([days,value])=>[days,cash(value)]));
  const link=element('a',t('履歴・価格指数を詳しく見る','Explore fund history and returns'));
  link.href=new URL(`${jp?'':'en/'}analysis/?ticker=${encodeURIComponent(row[0])}`,root);
  target.append(link);
}

function groupBoard(record) {
  const scope=['sector','subsector','theme','asset','country','manager','equity'];
  let current=record, selected='sector';
  const box=$('group-map');
  const note=$('group-note');
  function choose(key) {
    selected=key;
    tabs($('group-tabs'),scope,key,choose);
    const rows=key==='equity'?current.equity.map(([name,amount])=>[jp?name:name.split('（')[0],amount,null,null,null,null]):
      current.groups[key].slice(0,18).map((r)=>[groupName(r,key),...r.slice(2)]);
    const scale=Math.max(1,...rows.map((r)=>Math.abs(r[1])));
    const messages={equity:t('一部ETFの保有比率を使った配分推定。株式市場で発生した売買と区別します。','Estimated allocations from the available funds’ reported holdings. This differs from actual stock trades.'),
      country:t('米国上場ETFを投資対象国で分類した推定額です。各国の市場統計は上の「世界各国の資金フロー」で確認できます。','U.S.-listed ETF estimates grouped by investment exposure. Use the market panel for local market statistics.')};
    const message=messages[key]||t('日次の推定純設定額。各分類軸は独立して集計しています。','Daily estimates of net subscriptions. Each classification is aggregated independently.');
    note.textContent=`${localDate(current.date)} · ${message}`;
    box.replaceChildren(...rows.map(([name,amount,ins,outs,change,comparable])=>marketTile(name,amount,'USD',localDate(current.date),()=>{
      if (ins===null) {note.textContent=`${name} · ${cash(amount)} · ${message}`;return;}
      note.textContent=`${name} · ${text.in} ${cash(ins)} · ${text.out} ${cash(outs)} · ${t('同一ファンドの前回差','Matched-fund change')} ${cash(change)} (${comparable})`;
    },Math.abs(amount)/scale)));
    if (!rows.length) box.append(element('p',text.no));
  }
  choose(selected);
  return (next)=>{current=next;choose(selected);};
}

async function loadMain() {
  const briefing=await read('world-briefing.json');
  let frame=briefing.sessions.at(-1);
  let fullFunds=null, funding=null, limit=12, updateMarkets=()=>{};
  const ranking=$('top-rank');
  const target=$('fund-list');
  const search=$('fund-search');
  const order=$('fund-order');
  const more=$('fund-more');
  const updateGroups=groupBoard(frame);
  function rankSelection(row) {
    fundDescription(row,frame);
    document.dispatchEvent(new CustomEvent('gcfi:rank-fund',{detail:row[0]}));
    $('atlas-history')?.scrollIntoView({behavior:'instant'});
  }

  function paintFunds() {
    const q=search.value.trim().toLocaleLowerCase(locale);
    const current=fullFunds?.as_of===frame.date?fullFunds.rows:frame.leaders;
    const sort={absolute:(a,b)=>Math.abs(b[2])-Math.abs(a[2]),in:(a,b)=>b[2]-a[2],out:(a,b)=>a[2]-b[2],
      rate:(a,b)=>(b[4]??-Infinity)-(a[4]??-Infinity)}[order.value];
    const rows=current.filter((r)=>[r[0],r[1],r[5]].some((label)=>label && label.toLocaleLowerCase(locale).includes(q))).sort(sort);
    const scale=Math.max(1,...rows.slice(0,limit).map((r)=>Math.abs(r[2])));
    target.replaceChildren(...rows.slice(0,limit).map((r)=>lineRow(identity(r),r[2],scale,()=>rankSelection(r),'USD',
      r[3]===null?null:`${t('前回差','Change')} ${cash(r[3])}`)));
    if (!rows.length) target.append(element('p',text.no));
    $('fund-count').textContent=frame.date===briefing.sessions.at(-1).date?`${number.format(frame.sample)} ${t('本','funds')}`:
      t('過去日の流入・流出上位','Historical leaders');
    more.hidden=rows.length<=limit;
  }
  function loadFunds() {
    if (!funding) funding=read('world-funds.json').then((data)=>{fullFunds=data;paintFunds();}).catch(()=>{
      funding=null;$('world-state').textContent=text.error;
    });
  }
  const observe=new IntersectionObserver((items)=>{
    if (items.at(0).isIntersecting) {loadFunds();observe.disconnect();}
  },{rootMargin:'300px'});
  observe.observe($('funds'));
  search.addEventListener('input',()=>{limit=12;if (!fullFunds) loadFunds();paintFunds();});
  order.addEventListener('change',()=>{limit=12;paintFunds();});
  more.addEventListener('click',()=>{limit+=24;paintFunds();});

  function edition(record) {
    frame=record;limit=12;
    updateGroups(record);
    updateMarkets(record);
    const old=['stale','unavailable','missing'].includes(briefing.status);
    const scope=t(`米国上場ETF ${number.format(record.sample)}本 · 純設定・解約の推定`,
      `${number.format(record.sample)} U.S.-listed ETFs · estimated net subscriptions`);
    $('overview-date').textContent=`${localDate(record.date)} · ${scope}${old?t(' · 保存済み',' · archived'):''}`;
    $('rank-date').textContent=localDate(record.date);
    $('shift-date').textContent=localDate(record.date);
    const scale=Math.max(1,...record.leaders.map((r)=>Math.abs(r[2])));
    ranking.replaceChildren(...['in','out'].map((side)=>{
      const section=element('article',undefined,`rank-card ${side==='in'?'inbound':'outbound'}`);
      section.append(element('h3',side==='in'?t('流入上位','Largest inflows'):t('流出上位','Largest outflows')));
      const rows=record.leaders.filter((r)=>side==='in'?r[2]>0:r[2]<0);
      for (const row of rows) section.append(lineRow(identity(row),row[2],scale,()=>rankSelection(row)));
      if (!rows.length) section.append(element('p',text.no));
      return section;
    }));
    const themes=record.groups.theme.filter((row)=>row[2]>0).sort((a,b)=>b[2]-a[2]).slice(0,5);
    if (themes.length) {
      const card=element('article',undefined,'rank-card');
      card.append(element('h3',t('お金が集まったテーマ TOP 5','Top five investment themes by inflow')));
      for (const row of themes) card.append(lineRow(groupName(row,'theme'),row[2],themes[0][2]));
      ranking.append(card);
    }
    const shifts=$('shift-list');
    const changed=Math.max(1,...record.change.map((r)=>Math.abs(r[3])));
    shifts.replaceChildren(...record.change.map((r)=>lineRow(identity(r),r[3],changed,()=>{
      fundDescription(r,frame);$('funds').scrollIntoView({behavior:'instant'});
    },'USD',`${t('前回','Previous')} ${cash(r[2]-r[3])} → ${t('今回','Current')} ${cash(r[2])}`)));
    if (!record.change.length) shifts.append(element('p',text.no));
    const unusual=$('anomaly-list');
    if(unusual) {
      const events=record.anomalies||[];
      const max=Math.max(1,...events.map(({fund})=>Math.abs(fund[2])));
      unusual.replaceChildren(...events.map(({fund,multiple,baseline,sample})=>lineRow(identity(fund),fund[2],max,
        ()=>document.dispatchEvent(new CustomEvent('gcfi:rank-fund',{detail:fund[0]})),'USD',
        `${number.format(multiple)}× · ${t('平常値','Typical')} ${cash(baseline)} · ${sample} ${t('営業日','sessions')}`)));
      if(!events.length) unusual.append(element('p',text.no,'caption'));
    }
    $('fund-detail').replaceChildren();paintFunds();
  }
  film(briefing,(record)=>{
    edition(record);
    document.dispatchEvent(new CustomEvent('gcfi:film-day',{detail:record.date}));
  });
  document.addEventListener('gcfi:atlas-day',({detail:day})=>{
    const record=briefing.sessions.find((item)=>item.date===day);
    if (record&&record.date!==frame.date) {
      $('film-date').value=day;
      $('film-date').dispatchEvent(new Event('change'));
    }
  });
  document.addEventListener('gcfi:atlas-fund',({detail:key})=>{
    const row=frame.leaders.find((item)=>item[0]===key)||fullFunds?.rows.find((item)=>item[0]===key);
    if(row && (frame.leaders.includes(row)||fullFunds?.as_of===frame.date)) fundDescription(row,frame);
    for(const card of ranking.querySelectorAll('.rank-line')) {
      card.classList.toggle('atlas-picked',card.textContent.startsWith(key+' ·'));
    }
  });
  const priceVisible=new IntersectionObserver(([entry])=>{
    if(!entry.isIntersecting) return;
    priceVisible.disconnect();
    read('flow-price.json').then((result)=>renderFlowPrice(result)).catch(()=>{$('flow-price-result').textContent=text.error;});
  },{rootMargin:'350px'});
  if ($('home-price')) priceVisible.observe($('home-price'));
  const marketVisible=new IntersectionObserver((items)=>{
    if (!items.at(0).isIntersecting) return;
    marketVisible.disconnect();
    read('world-markets.json').then((data)=>{updateMarkets=marketBoard(data,frame);}).catch(()=>{
      $('market-scope').textContent=text.error;
    });
  },{rootMargin:'350px'});
  marketVisible.observe($('markets'));
}

function renderFlowPrice(data,focus) {
  const box=$('flow-price-result');
  const byFund=data.series;
  const keys=Object.keys(byFund).sort();
  if (!keys.length) {box.textContent=text.no;return;}
  const labels=[t('横ばい','Flat'),t('流入・上昇','Inflow / up'),t('流出・下落','Outflow / down'),
    t('流入・下落','Inflow / down'),t('流出・上昇','Outflow / up')];
  const colors=['#b2bfce','#6ceabd','#ff889e','#fee09d','#87c9ff'];
  const rules={large_in_down:t('平常の2倍以上の流入と価格下落','Inflow ≥2× typical and price down'),
    large_out_up:t('平常の2倍以上の流出と価格上昇','Outflow ≥2× typical and price up'),
    outflow_reversal:t('3日以上の連続流出から流入に反転','Inflow after ≥3 outflow sessions'),
    shared_industry:t('同一産業で運用会社3社以上のETFに同時流入','Same-industry inflows across ≥3 fund sponsors'),
    abnormal:t('平常の4倍以上の資金流入出','Flow magnitude ≥4× typical'),
    window_reversal:t('直近5日とその前の20日で方向が逆','Opposite flow directions: 5 sessions vs. the preceding 20')};
  const name=(ticker)=>`${ticker} · ${(jp?byFund[ticker].name_ja:byFund[ticker].name_en)||t('名称未確認','Name unavailable')}`;
  const edition=element('select'), fund=element('select'), condition=element('select');
  const controls=element('div',undefined,'world-controls'), plot=element('canvas',undefined,'quadrant-chart');
  const cohorts=element('div',undefined,'quadrant-summary'), details=element('div');
  const intro=element('p',t('横軸はETFの純設定・解約推定額、縦軸は同日の分配金込み総収益率です。',
    'Horizontal axis: estimated net ETF subscriptions. Vertical axis: same-session total return.'),'caption');
  for (const [title,field] of [[t('観測日','Observation'),edition],[t('ファンド','Fund'),fund],[t('過去事例の条件','Historical case'),condition]]) {
    const label=element('label',title);label.append(field);controls.append(label);
    field.addEventListener('change',paint);
  }
  setOptions(edition,[...data.dates].reverse(),localDate);
  setOptions(fund,keys,name,focus||'SOXX');
  setOptions(condition,['3','4',...(data.rules||[])],(key)=>rules[key]||labels[key]);
  plot.setAttribute('role','img');
  box.replaceChildren(intro,controls,plot,cohorts,details);
  const ctx=plot.getContext('2d');
  let marks=[];
  function draw() {
    if (!ctx) return;
    const {width,height}=plot.getBoundingClientRect();
    if (!width||!height) return;
    const pixelRatio=Math.min(2,devicePixelRatio||1);
    const w=Math.round(width*pixelRatio), h=Math.round(height*pixelRatio);
    if (plot.width!==w||plot.height!==h) {plot.width=w;plot.height=h;}
    ctx.setTransform(pixelRatio,0,0,pixelRatio,0,0);
    ctx.clearRect(0,0,width,height);
    const xs=Math.max(1,...marks.map(({flow})=>Math.abs(flow))), ys=Math.max(.0001,...marks.map((row)=>Math.abs(row.return)));
    const midX=width/2,midY=height/2;
    ctx.strokeStyle='#4c6a88';ctx.beginPath();ctx.moveTo(midX,19);ctx.lineTo(midX,height-19);ctx.moveTo(16,midY);ctx.lineTo(width-16,midY);ctx.stroke();
    ctx.font='12px system-ui';ctx.fillStyle='#d2e2f4';ctx.textBaseline='top';
    ctx.fillText(labels[4],11,9);ctx.fillText(labels[1],midX+9,9);
    ctx.fillText(labels[2],11,height-20);ctx.fillText(labels[3],midX+9,height-20);
    for (const row of marks) {
      const active=row.ticker===fund.value;
      ctx.beginPath();ctx.fillStyle=colors[row.quadrant];ctx.globalAlpha=active?1:.72;
      ctx.arc(midX+row.flow/xs*(midX-20),midY-row.return/ys*(midY-28),active?7:3.5,0,Math.PI*2);ctx.fill();
    }
  }
  function paint() {
    marks=keys.flatMap((ticker)=>{
      const row=byFund[ticker].points.find((point)=>point.date===edition.value);
      return row?[{...row,ticker}]:[];
    });
    const counts=labels.map((_,i)=>marks.filter((row)=>row.quadrant===i).length);
    plot.setAttribute('aria-label',labels.slice(1).map((label,i)=>`${label} ${counts[i+1]}`).join(' · '));
    cohorts.replaceChildren(...labels.slice(1).map((label,i)=>{
      const group=element('div',undefined,'quadrant-count');group.style.setProperty('--signal',colors[i+1]);
      group.append(element('b',label),element('strong',number.format(counts[i+1])));
      for (const row of marks.filter((point)=>point.quadrant===i+1).sort((a,b)=>Math.abs(b.flow)-Math.abs(a.flow)).slice(0,2)) {
        group.append(button(`${name(row.ticker)} · ${cash(row.flow)}`,()=>{fund.value=row.ticker;paint();}));
      }
      return group;
    }));
    const info=byFund[fund.value], point=info.points.find((item)=>item.date===edition.value);
    const correlation=info.lead_lag.find((row)=>row.lag===0);
    details.replaceChildren(element('h3',name(fund.value)),element('p',point?`${labels[point.quadrant]} · ${cash(point.flow)} · ${percent(point.return)}`:text.no,'detail-number'));
    if (point) {
      const factor=point.multiple===null?'—':`${number.format(point.multiple)}×`;
      const z=point.z===null?'—':number.format(point.z);
      const streak=point.streak===null?'—':`${point.streak>0?'+':''}${point.streak}`;
      details.append(element('p',`${t('平常比','Flow vs. typical')} ${factor} · Z ${z} · ${t('連続日数','Streak')} ${streak} · ${t('前回差','Change')} ${cash(point.change)}${point.reversal?` · ${t('方向反転','Direction reversed')}`:''}`,'caption'));
    }
    const research=element('p',t(`一致データ ${info.matched}営業日。同日相関の標本 ${correlation.n}。遅れがプラスの場合は資金フローが先です。`,
      `${info.matched} matched sessions. ${correlation.n} pairs for contemporaneous correlation. Positive lag means flow comes first.`),'caption');
    const lag=element('details');lag.append(element('summary',t('先行・遅行相関','Lead and lag correlation')));
    valuesTable(lag,[t('遅れ（営業日）','Lag (sessions)'),'Pearson r',t('標本数','Pairs')],info.lead_lag.map((row)=>[row.lag,row.r?.toFixed(3),row.n]));
    details.append(research,lag,element('h4',t('過去の条件一致事例','Historical cases matching the condition')));
    details.append(element('p',t('各期間内は重複を除き、翌営業日の終値相当の総収益指数から集計。通常の比較対象は方向が一致した象限です。公表時点と売買費用を含まない記述統計です。',
      'Holding windows do not overlap within each horizon. Returns start from the next session’s closing index. The reference uses same-direction quadrants. Descriptive statistics exclude release timing and costs.'),'caption'));
    const studies=info.analogues[condition.value];
    const headers=[t('営業日','Sessions'),t('標本','Cases'),t('上昇／下落','Up / down'),t('平均／中央値','Mean / median'),
      t('上昇率95%区間','Up rate 95% interval'),t('方向一致の平均','Aligned mean'),t('SPY超過','Vs. SPY'),t('標本期間','Sample period')];
    if(studies) valuesTable(details,headers,studies.map((row)=>[row.days,row.n,`${percent(row.up)} / ${percent(row.down)}`,`${percent(row.mean)} / ${percent(row.median)}`,
      row.up_ci95?.map(percent).join(' – ')||'—',`${percent(row.aligned.mean)} (${row.aligned.n})`,percent(row.benchmark_excess),row.period?.join(' – ')]));
    if (!studies||studies.every((row)=>row.n<data.interval_min_n)) {
      details.append(element('p',t('信頼区間を表示するための標本数に達していません。','The sample is too small to report a confidence interval.'),'caption'));
    }
    const last=studies?.find((row)=>row.days===5);
    if (last?.examples.length) {
      const examples=element('details');examples.append(element('summary',t('最近の5営業日事例','Recent five-session cases')));
      valuesTable(examples,[t('事象日','Event'),t('比較期間','Measurement window'),t('収益率','Return'),'SPY'],
        last.examples.map((row)=>[row.event,`${row.entry} – ${row.exit}`,percent(row.return),percent(row.benchmark)]));
      details.append(examples);
    }
    const source=element('a','ETFIQ');source.href=info.source;details.append(source);
    if(data.rules?.length) details.append(element('p',t('平常は直前20営業日のフロー絶対額の中央値。上の条件探索は記述研究です。MMFと株式、海外投資家と現地株価の同時比較は、整合する履歴を確認後に追加します。',
      'Typical is the median absolute flow over the prior 20 sessions. The screens above are descriptive research. Money fund vs. equity flows and overseas investor flows vs. local returns require matched histories.'),'caption'));
    draw();
  }
  redrawOnResize(plot,draw);
  paint();
}

async function loadAnalysis() {
  const [etfs,prices]=await Promise.all([read('etf-open.json'),read('etf-chart.json')]);
  const field=$('analysis-ticker');
  const target=$('analysis-result');
  const focus=new URL(location.href).searchParams.get('ticker');
  read('flow-price.json').then((data)=>renderFlowPrice(data,focus?.toUpperCase())).catch(()=>{
    $('flow-price-result').textContent=text.error;
  });
  if (focus) field.value=focus;
  const recent=etfs.sessions.at(-1);
  const equity=etfs.lookthrough_network[recent.date]||[];
  const scale=Math.max(1,...equity.map((r)=>Math.abs(r[1])));
  const estimates=$('analysis-equity');
  estimates.replaceChildren(...equity.map(([name,amount])=>lineRow(jp?name:name.split('（')[0],amount,scale)));
  if (!equity.length) estimates.append(element('p',text.no));
  read('reports/index.json').then((report)=>renderResearch(report,etfs.backtest)).catch(()=>{
    $('analysis-research').textContent=text.error;
  });
  function show() {
    const ticker=field.value.toUpperCase().trim();
    const meta=Object.hasOwn(etfs.labels,ticker)?etfs.labels[ticker]:null;
    if (!meta) {target.textContent=t('銘柄コードを確認してください。','Enter a listed ticker.');return;}
    const tape=new Map(etfs.profiles[ticker]?.daily||[]);
    for (const session of etfs.sessions) {
      const row=session.funds[ticker];
      if (row?.[2]==='ok' && row[0]!==null) tape.set(session.date,row[0]);
    }
    const history=[...tape.entries()].sort(([a],[b])=>a.localeCompare(b)).slice(-60);
    target.replaceChildren(element('h3',`${ticker} · ${jp?meta.ja:meta.name}`),
      element('p',t('ETFIQの純設定・解約推定、米ドル建て。','ETFIQ estimated net subscriptions and redemptions in U.S. dollars.')));
    if (history.length) balanceChart(target,history,'USD',t('ファンドの推定資金フロー','Estimated fund flows'));
    const index=prices.series[ticker];
    const extreme=history.at(-1);
    if (extreme) target.append(element('p',`${localDate(extreme[0])} · ${cash(extreme[1])}`,'detail-number'));
    if (!history.length) target.append(element('p',text.no));
    if (index) {
      const points=Object.entries(index.points).sort(([a],[b])=>a.localeCompare(b));
      const first=points[0]?.[1];
      const pointsByDate=new Map(points);
      target.append(element('h4',t('分配金込み総収益指数','Total return index')));
      valuesTable(target,[t('観測日','Observation'),t('指数','Index'),t('初回からの変化','Change since first observation'),t('同日の純設定推定','Same-day net subscriptions')],
        points.slice(-15).reverse().map(([day,value])=>[day,number.format(value),`${number.format(100*(value/first-1))}%`,cash(tape.get(day))]));
      const link=element('a','ETFIQ');link.href=index.source;target.append(link);
      if (!pointsByDate.size) target.append(element('p',text.no));
    } else target.append(element('p',t('総収益指数は未収録。','The total return index is unavailable.')));
    const records=etfs.backtest;
    target.append(element('p',t(`統計検証の約定可能価格 ${records?.verified_executable_prices ?? 0}件`,
      `Executable price records for statistical validation: ${records?.verified_executable_prices ?? 0}`),'caption'));
  }
  $('analysis-go').addEventListener('click',show);
  field.addEventListener('keydown',(event)=>{if (event.key==='Enter') show();});
  show();
}

function renderResearch(report,backtest) {
  const box=$('analysis-research');
  const percent=(value)=>Number.isFinite(value)?`${number.format(100*value)}%`:'—';
  const labels={rebound:'Rebound after a sharp decline',inflow:'Inflows before returns',rotation:'Sector rotation',
                concentration:'Concentrated estimated equity exposure',outflow:'Outflows before returns'};
  const prospective=backtest?.prospective;
  box.replaceChildren(element('p',t(
    `前向き検証の評価数 ${prospective?.evaluated ?? 0}件。有効性が未確認の条件は研究中です。`,
    `Prospective evaluations: ${prospective?.evaluated ?? 0}. Exploratory results need independent validation.`),'caption'));
  const columns=[t('事象日','Event'),t('比較開始','Start'),t('比較終了','End'),t('収益率','Return')];
  for (const pattern of report.patterns || []) {
    const details=element('details');
    details.append(element('summary',[jp?pattern.name:labels[pattern.key]||pattern.key,pattern.ticker,
      `${t('標本','Sample')} ${pattern.sample}`].filter(Boolean).join(' · ')));
    const interval=pattern.interval?.length===2?pattern.interval.map(percent).join(' – '):'—';
    details.append(element('p',`${t('方向一致率','Directional accuracy')} ${percent(pattern.win_rate)} · `+
      `${t('平均収益率','Mean return')} ${percent(pattern.mean_return)} · 95% CI ${interval}`));
    if (pattern.period) details.append(element('p',`${t('対象期間','Period')} ${pattern.period.join(' – ')}`,'caption'));
    if (pattern.failures?.length) {
      details.append(element('h4',t('期待方向と異なる事例','Examples that moved against the hypothesis')));
      valuesTable(details,columns,pattern.failures.map((item)=>[item.signal,item.entry,item.exit,percent(item.return)]));
    }
    box.append(details);
  }
}

if (!installLanguage()) {
  const loading=$('flow-film')?loadMain():$('analysis-ticker')?loadAnalysis():null;
  loading?.catch((error)=>{console.warn(error);$('world-state').textContent=text.error;});
}
