const jp=document.documentElement.lang==='ja';
const t=(ja,en)=>jp?ja:en;
const root=new URL(document.body.dataset.root,location.href);
const locale=jp?'ja-JP':'en-US';
const regions=new Intl.DisplayNames(locale,{type:'region'});
const compact=new Intl.NumberFormat(locale,{notation:'compact',maximumFractionDigits:2,signDisplay:'exceptZero'});
const dayFormat=new Intl.DateTimeFormat(locale,{dateStyle:'medium',timeZone:'UTC'});
const reduced=matchMedia('(prefers-reduced-motion: reduce)');
const periods={latest:t('直近','Latest'),daily:t('日次','Daily'),weekly:t('週次','Weekly'),monthly:t('月次','Monthly'),quarterly:t('四半期','Quarterly')};
const measures={portfolio:t('公的証券投資','Official portfolio investment'),etf:t('ETF','ETFs'),fund:t('投資ファンド','Investment funds')};
const areas={all:t('収録地域','All covered markets'),US:t('米国','United States'),JP:t('日本','Japan'),U2:t('ユーロ圏','Euro area'),
  asia:t('アジア','Asia'),'north-america':t('北米','North America'),'latin-america':t('中南米','Latin America'),
  oceania:t('大洋州','Oceania'),europe:t('欧州','Europe'),'middle-east':t('中東','Middle East'),africa:t('アフリカ','Africa')};
const svgNS='http://www.w3.org/2000/svg';
const noData=t('この条件のデータは収録されていません。','No observations are available for these filters.');

const date=(day)=>day?dayFormat.format(new Date(day+'T00:00:00Z')):'—';
const area=(id)=>areas[id]||regions.of(id);
const amount=(value,unit)=>Number.isFinite(value)?`${compact.format(value)} ${unit}`:'—';
const name=(row)=>jp?row.ja:row.en;
const tone=(value)=>value>0?'in':value<0?'out':'flat';

function node(tag,value,cls) {
  const item=document.createElement(tag);
  if (value!==undefined) item.textContent=value;
  if (cls) item.className=cls;
  return item;
}
function link(label,url) {
  const item=node('a',label);item.href=url;return item;
}
function button(label,action) {
  const item=node('button',label);item.type='button';item.addEventListener('click',action);return item;
}
function options(select,rows,chosen) {
  select.replaceChildren(...rows.map(([key,label])=>new Option(label,key)));
  select.value=rows.some(([key])=>key===chosen)?chosen:rows[0]?.[0]||'';
}
function field(box,label,rows) {
  const pair=node('label',label);
  const select=node('select');options(select,rows);
  pair.append(select);box.append(pair);
  return select;
}
function attr(tag,attributes) {
  const item=document.createElementNS(svgNS,tag);
  for (const [key,value] of Object.entries(attributes)) item.setAttribute(key,String(value));
  return item;
}
function source(container,frame) {
  const foot=node('p',undefined,'motion-provenance');
  foot.append(node('span',frame.type==='estimated'?t('推定','Estimate'):t('公表値','Official data'),'motion-tag'));
  if (frame.url) foot.append(link(frame.source,frame.url),link(t('利用条件','Licence'),frame.terms));
  container.append(foot);
}
function caption(frame) {
  return [frame.start && frame.start!==frame.day?`${date(frame.start)} – ${date(frame.day)}`:date(frame.day),periods[frame.frequency]].join(' · ');
}
function renderRoute(container,row,frame,scale,detail) {
  const wrapper=detail?button('',detail):node('div');
  wrapper.className='motion-edge';wrapper.dataset.tone=tone(row.value);
  const line=node('div',undefined,'motion-edge-line');
  const shape=attr('svg',{viewBox:'0 0 160 20',preserveAspectRatio:'none','aria-hidden':'true'});
  const share=Math.abs(row.value)/scale;
  shape.append(attr('path',{d:'M1 10 Q56 22 96 10 T153 10','stroke-width':1+4*share,
    'vector-effect':'non-scaling-stroke',class:'motion-path'}));
  if(row.value) {
    const particles=attr('path',{d:'M1 10 Q56 22 96 10 T153 10',pathLength:100,'stroke-width':share>.5?2.4:1.5,
      'vector-effect':'non-scaling-stroke',class:'motion-particles'});
    particles.style.setProperty('--travel',`${2.8-share*1.7}s`);
    shape.append(particles,attr('path',{d:'M146 4 L154 10 L146 16',class:'motion-arrow'}));
  }
  line.append(shape);
  const callout=node('strong',amount(Math.abs(row.value),frame.currency));
  const action=row.value>0?t('純買い','Net buying'):row.value<0?t('純売り','Net selling'):t('差引ゼロ','Net zero');
  wrapper.setAttribute('aria-label',`${area(row.from)} ${row.value?'→':'·'} ${area(row.to)} · ${action} · ${callout.textContent}`);
  wrapper.append(node('b',area(row.from),'motion-node'),line,node('b',area(row.to),'motion-node'),
    node('small',action,'motion-trade'),callout);
  container.append(wrapper);
}
function assetBar(container,row,frame,scale,detail=false) {
  const item=node('div',undefined,'motion-bar-row');item.dataset.tone=tone(row.value);
  const label=node('b',name(row));
  const meter=node('div',undefined,'motion-bar');meter.setAttribute('aria-hidden','true');
  const fill=node('i');fill.style.width=`${50*Math.abs(row.value)/scale}%`;meter.append(fill);
  const figure=node('strong',amount(row.value,frame.currency));
  item.append(label,figure,meter);
  if(detail) item.append(node('small',`${t('前回差','Change')} ${amount(row.change,frame.currency)}`+
    (row.sample===undefined?'':` · ${t('対象','Funds')} ${row.sample} · ${t('差分の対象','Matched')} ${row.matched}`)));
  container.append(item);
}
function assetText(frame) {
  if(frame.key==='us-mmf') return t('米国MMFの種類別純設定。ほかの資産区分とは別の統計です。',
    'U.S. money market fund flows by type. This is a separate dataset from the other asset classes.');
  const gain=frame.rows.find((row)=>row.value>0);
  const loss=frame.rows.find((row)=>row.value<0);
  if (gain && loss) return t(`${name(gain)}にお金が集まり、同じ期間に${name(loss)}から離れました。`,
    `${name(gain)} drew inflows while ${name(loss).toLowerCase()} saw outflows over the same period.`);
  return t('この期間は、下のグラフで増減を確認できます。','See the breakdown below for this period.');
}
function scopes(frame) {
  const labels={'etf-day':t('米国上場ETFの推定 · 日次','U.S.-listed ETF estimates · daily'),'etf-week':t('米国上場ETFの推定 · 直近5営業日','U.S.-listed ETF estimates · latest 5 sessions'),
    'jp-bop':t('日本への証券投資 · 国際収支','Investment into Japan · balance of payments'),
    'eu-funds':t('ユーロ圏籍ファンド · 純発行','Euro-area funds · net issuance'),'us-mmf':t('米国MMF · 純設定','U.S. money market funds · net subscriptions'),
    'jp-region':t('日本と相手地域','Japan and partner regions'),'jp-country':t('日本と相手国','Japan and partner countries'),
    'ca-country':t('カナダと相手国','Canada and partner countries')};
  return labels[frame.key]||t('各市場の最新公表値 · 相手先の内訳なし','Latest for each market · no partner breakdown');
}

function regionalPanel(section,board) {
  const filters=section.querySelector('.motion-filters'), target=section.querySelector('.motion-data');
  const period=field(filters,t('期間','Period'),Object.entries(periods).filter(([key])=>key!=='daily'));
  const measure=field(filters,t('対象','Measure'),Object.entries(measures));
  const feed=field(filters,t('統計','Dataset'),[]);
  filters.hidden=false;
  let expanded=false;
  function filter() {
    const candidates=board.regional.filter((f)=>f.measure===measure.value&&(period.value==='latest'||f.frequency===period.value));
    options(feed,candidates.map((f)=>[f.key,scopes(f)]),feed.value);
    expanded=false;paint(false);
  }
  function paint(focus) {
    target.replaceChildren();
    const frame=board.regional.find((r)=>r.key===feed.value);
    if (!frame) {target.textContent=noData;return;}
    const list=node('div',undefined,'motion-edge-list');
    const detail=node('div',undefined,'motion-detail');
    if(frame.view==='routes') {
      target.append(node('p',`${caption(frame)} · ${scopes(frame)}`,'motion-date'));
      const largest=frame.rows.find((row)=>row.value!==0);
      if(largest) {
        const from=area(largest.from),to=area(largest.to),money=amount(Math.abs(largest.value),frame.currency);
        target.append(node('p',t(`公表された最大の純取引は ${from} → ${to}（${money}）。`,
          `The largest reported net transaction was ${from} → ${to} (${money}).`),'motion-takeaway'));
      }
      const scale=Math.max(1,...frame.rows.map((r)=>Math.abs(r.value)));
      for (const row of frame.rows.slice(0,expanded?frame.rows.length:6)) {
        renderRoute(list,row,frame,scale,()=>{
          detail.replaceChildren(node('strong',`${area(row.source_from)} · ${area(row.source_to)}`),
            node('p',`${date(row.observed_on)} · ${row.direction==='inbound'?t('対内投資','Inbound investment'):t('対外投資','Outbound investment')} · ${amount(row.value,frame.currency)}`),
            node('p',`${t('前回','Previous period')} ${date(row.previous_day)} · ${amount(row.previous,frame.currency)}`),
            link(t('この数値の原典','Source for this figure'),row.source_url));
        });
      }
      target.append(list,detail);
      target.append(node('p',t('緑＝純買い、赤＝純売り、灰＝差引ゼロ。純売りは買い方向を反転。線は公表上の相手先を表し、送金経路や最終保有者は特定できません。',
        'Green: net buying. Red: net selling, shown in the reverse direction. Grey: zero. Lines show reported counterparts. Exact payment routes and ultimate owners are unknown.'),'motion-help'));
      source(target,frame);
    } else {
      target.append(node('p',t('各市場の純額を表示。観測日や通貨は市場ごとに異なります。',
        'Net amounts by market. Observation dates and currencies can differ.'),'motion-date'));
      for (const row of frame.rows.slice(0,expanded?frame.rows.length:6)) {
        const rootRow=node('div',undefined,'motion-unlinked');rootRow.dataset.tone=tone(row.value);
        const direction=row.direction==='inbound'?t('対内','Inbound'):row.direction==='outbound'?t('対外','Outbound'):t('純額','Net');
        rootRow.append(node('b',`${area(row.market)} · ${direction}`),node('strong',amount(row.value,row.currency)),
          node('small',[date(row.observed_on),jp?row.name_ja:row.instrument,row.stale?t('保存値','Archived'):null].filter(Boolean).join(' · ')),
          link(row.source,row.source_url));
        list.append(rootRow);
      }
      target.append(list);
    }
    if(frame.rows.length>6) {
      const more=button(expanded?t('折りたたむ','Show fewer'):t('すべて表示','Show all'),()=>{expanded=!expanded;paint(true);});
      more.setAttribute('aria-expanded',String(expanded));target.append(more);
      if(focus) more.focus({preventScroll:true});
    }
  }
  period.onchange=measure.onchange=filter;
  feed.onchange=()=>{expanded=false;paint(false);};
  filter();
}

function assetPanel(section,board) {
  const filters=section.querySelector('.motion-filters'), target=section.querySelector('.motion-data');
  const region=field(filters,t('地域','Market'),Object.entries(areas).filter(([key])=>['all','US','JP','U2'].includes(key)));
  const period=field(filters,t('期間','Period'),Object.entries(periods).filter(([key])=>key!=='quarterly'));
  const feed=field(filters,t('統計','Dataset'),[]);
  filters.hidden=false;
  function filter() {
    const frames=board.assets.filter((f)=>(region.value==='all'||f.area===region.value)&&(period.value==='latest'||f.frequency===period.value));
    const chosen=frames.some((f)=>f.key===feed.value)?feed.value:frames.find((f)=>f.key==='etf-week')?.key;
    options(feed,frames.map((f)=>[f.key,scopes(f)]),chosen);
    paint();
  }
  function paint() {
    const frame=board.assets.find((f)=>f.key===feed.value);
    target.replaceChildren();
    if (!frame) {target.textContent=noData;return;}
    target.append(node('p',`${caption(frame)} · ${scopes(frame)}`,'motion-date'),
      node('p',assetText(frame),'motion-takeaway'));
    const chart=node('div',undefined,'motion-bars');
    const scale=Math.max(1,...frame.rows.map((r)=>Math.abs(r.value)));
    for (const row of frame.rows) assetBar(chart,row,frame,scale,true);
    target.append(chart,node('p',t('同時期の増減比較です。資産を売った人と買った人が同じかは、このデータから分かりません。',
      'The chart compares changes over the same period. The data do not identify who shifted from one asset to another.'),'motion-help'));
    source(target,frame);
  }
  region.onchange=period.onchange=filter;feed.onchange=paint;filter();
}

function overview(box,board) {
  const screen=box.querySelector('#motion-screen');
  const toolbar=box.querySelector('.motion-toolbar');
  const play=toolbar.querySelector('#motion-play');
  const progress=box.querySelector('.motion-progress i');
  const cuts=[...toolbar.querySelectorAll('[data-cut]')];
  const asset=board.assets.find((frame)=>frame.key==='etf-week')||board.assets.find((frame)=>frame.key==='etf-day');
  const regional=board.regional.find((frame)=>frame.key==='jp-region')||board.regional.find((frame)=>frame.view==='routes');
  let elapsed=0,last=0,index=0,visible=true,handle=0,playing=!reduced.matches;
  const length=24;
  toolbar.hidden=false;
  function paint() {
    index=Math.floor(elapsed/8);
    cuts.forEach((cut,i)=>cut.setAttribute('aria-pressed',String(i===index)));
    screen.replaceChildren();
    if(index===0&&asset) {
      screen.append(node('h2',t('資産の動き','How assets moved')),node('p',`${caption(asset)} · ${scopes(asset)}`,'motion-date'));
      const scale=Math.max(1,...asset.rows.map((r)=>Math.abs(r.value)));
      const leaders=[asset.rows.find((r)=>r.value>0),asset.rows.find((r)=>r.value<0)].filter(Boolean);
      for (const row of leaders) assetBar(screen,row,asset,scale);
    } else if(index===1&&regional) {
      screen.append(node('h2',t('地域間の証券取引','Securities flows between regions')),
        node('p',`${caption(regional)} · ${regional.source}`,'motion-date'));
      const list=node('div',undefined,'motion-edge-list');
      const scale=Math.max(1,...regional.rows.map((r)=>Math.abs(r.value)));
      for(const row of regional.rows.filter((row)=>row.value!==0).slice(0,2)) renderRoute(list,row,regional,scale);
      screen.append(list);
    } else if(index===2&&board.leaders.length) {
      const ranking=t('ファンドの流入・流出上位','Top fund inflow and outflow');
      screen.append(node('h2',ranking),
        node('p',`${date(board.etf_date)} · ${t('米国上場ETFの推定','U.S.-listed ETF estimates')}`,'motion-date'));
      const scale=Math.max(1,...board.leaders.map((r)=>Math.abs(r[2])));
      for (const entry of [board.leaders.find((r)=>r[2]>0),board.leaders.find((r)=>r[2]<0)].filter(Boolean)) {
        assetBar(screen,{ja:`${entry[0]} · ${entry[5]||entry[0]}`,en:`${entry[0]} · ${entry[1]}`,value:entry[2]},
          {currency:'USD'},scale);
      }
    } else {
      screen.append(node('h2',cuts[index].textContent),node('p',noData));
    }
  }
  function run() {
    if (playing&&visible&&!document.hidden&&!handle) handle=requestAnimationFrame(tick);
  }
  function tick(now) {
    handle=0;
    if (!playing||!visible||document.hidden) {last=0;return;}
    elapsed=(elapsed+(last?Math.min(.15,(now-last)/1000):0))%length;
    last=now;
    if (Math.floor(elapsed/8)!==index) paint();
    progress.style.width=`${elapsed/length*100}%`;
    run();
  }
  function setPlaying(value) {
    playing=value;
    play.textContent=value?t('停止','Pause'):t('再生','Play');
    play.setAttribute('aria-pressed',String(value));
    box.dataset.playing=String(value);
    if(!value) {cancelAnimationFrame(handle);handle=0;last=0;}
    run();
  }
  cuts.forEach((cut,i)=>cut.addEventListener('click',()=>{
    elapsed=i*8;last=0;progress.style.width=`${elapsed/length*100}%`;paint();
  }));
  play.addEventListener('click',()=>setPlaying(!playing));
  reduced.addEventListener('change',()=>setPlaying(!reduced.matches));
  document.addEventListener('visibilitychange',()=>{last=0;run();});
  new IntersectionObserver(([entry])=>{visible=entry.isIntersecting;last=0;run();}).observe(box);
  paint();setPlaying(playing);
}

async function mount() {
  const response=await fetch(new URL('flow-rotation.json',root),{cache:'no-cache'});
  if(!response.ok) throw new Error(response.status);
  const board=await response.json();
  for (const panel of document.querySelectorAll('[data-flow-panel]')) {
    if(panel.dataset.flowPanel==='regional') regionalPanel(panel,board);
    else assetPanel(panel,board);
  }
  const hero=document.querySelector('[data-flow-overview]');
  if(hero) overview(hero,board);
}
mount().catch(()=>{
  for(const box of document.querySelectorAll('.motion-data')) box.textContent=noData;
});
