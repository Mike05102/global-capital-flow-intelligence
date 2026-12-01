const jp=document.documentElement.lang==='ja';
const t=(ja,en)=>jp?ja:en;
const root=new URL(document.body.dataset.root,location.href);
const locale=jp?'ja-JP':'en-US';
const regions=new Intl.DisplayNames(locale,{type:'region'});
const compact=new Intl.NumberFormat(locale,{notation:'compact',maximumFractionDigits:2,signDisplay:'exceptZero'});
const dayFormat=new Intl.DateTimeFormat(locale,{dateStyle:'medium',timeZone:'UTC'});
const reduced=matchMedia('(prefers-reduced-motion: reduce)');
const periods={latest:t('直近','Latest'),daily:t('日次','Daily'),weekly:t('週次','Weekly'),monthly:t('月次','Monthly'),quarterly:t('四半期','Quarterly')};
const measures={portfolio:t('公的証券取引','Official securities transactions'),etf:t('ETF','ETFs'),fund:t('投資ファンド','Investment funds'),
  positions:t('保有残高','Holdings'),valuation:t('評価額の変動','Valuation changes')};
const areas={all:t('収録地域','All covered markets'),US:t('米国','United States'),JP:t('日本','Japan'),TW:t('台湾','Taiwan'),U2:t('ユーロ圏','Euro area'),
  asia:t('アジア','Asia'),'north-america':t('北米','North America'),'latin-america':t('中南米','Latin America'),
  oceania:t('大洋州','Oceania'),europe:t('欧州','Europe'),'middle-east':t('中東','Middle East'),africa:t('アフリカ','Africa')};
const svgNS='http://www.w3.org/2000/svg';
const noData=t('この条件のデータは収録されていません。','No observations are available for these filters.');

const date=(day)=>day?dayFormat.format(new Date(day+'T00:00:00Z')):'—';
const area=(id)=>areas[id]||regions.of(id);
const amount=(value,unit)=>Number.isFinite(value)?`${compact.format(value)} ${unit}`:'—';
const name=(row)=>jp?row.ja:row.en;
const tone=(value)=>value>0?'in':value<0?'out':'flat';
const ratio=new Intl.NumberFormat(locale,{style:'percent',maximumFractionDigits:2,signDisplay:'exceptZero'});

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
let replayData;
function playback(section,paint) {
  const disclosure=node('details',undefined,'motion-replay');
  disclosure.append(node('summary',t('過去のデータを再生','Replay history')));
  const controls=node('div',undefined,'motion-filters');
  const first=field(controls,t('開始','From'),[]),last=field(controls,t('終了','To'),[]);
  const speed=field(controls,t('速度','Speed'),[['.5','0.5×'],['1','1×'],['2','2×']]);speed.value='1';
  const status=node('output');
  const label=node('label',t('観測日','Observation date'));
  const slider=node('input');slider.type='range';slider.min=0;slider.value=0;label.append(slider,status);
  let frame,editions=[],timer=0,active=false;
  const toggle=button(t('再生','Play'),()=>timer?stop():run());
  controls.append(label,toggle);disclosure.append(controls);section.querySelector('.motion-data').before(disclosure);
  function stop() {
    clearTimeout(timer);timer=0;toggle.textContent=t('再生','Play');
  }
  function choose(index) {
    slider.value=index;status.value=date(editions[index].day);paint();
  }
  function run() {
    if(Number(slider.value)>=Number(last.value)) choose(Number(first.value));
    toggle.textContent=t('停止','Pause');
    function tick() {
      const next=Number(slider.value)+1;
      if(next>Number(last.value)) {stop();return;}
      choose(next);timer=setTimeout(tick,1250/Number(speed.value));
    }
    timer=setTimeout(tick,1250/Number(speed.value));
  }
  async function load() {
    stop();
    const selected=frame;
    if(!selected) return;
    if(disclosure.open) replayData ||= fetch(new URL('flow-replay.json',root)).then((r)=>r.ok?r.json():{}).catch(()=>({}));
    const source=disclosure.open?await replayData:{};
    if(selected!==frame) return;
    editions=[...(source[selected.key]||[]),selected];
    const dates=editions.map((item,i)=>[String(i),date(item.day)]);
    options(first,dates);options(last,dates,dates.at(-1)[0]);slider.max=editions.length-1;
    toggle.disabled=editions.length<2;
    controls.hidden=!disclosure.open;choose(editions.length-1);
  }
  disclosure.ontoggle=()=>{if(!disclosure.open) {stop();return;}load();};
  slider.oninput=()=>{stop();choose(Number(slider.value));};
  first.onchange=last.onchange=()=>{
    stop();
    if(Number(first.value)>Number(last.value)) {if(document.activeElement===first) last.value=first.value;else first.value=last.value;}
    slider.min=first.value;slider.max=last.value;choose(Math.max(Number(first.value),Math.min(Number(last.value),Number(slider.value))));
  };
  document.addEventListener('visibilitychange',()=>{if(document.hidden) stop();});
  return {
    set(value) {if(value===frame&&active) return;active=true;frame=value;stop();editions=[];slider.min=0;
      disclosure.hidden=!frame||frame.view==='unlinked';paint();if(frame) load();},
    current() {return frame&&{...frame,...editions[Number(slider.value)]};}
  };
}
function renderRoute(container,row,frame,scale,detail) {
  const wrapper=detail?button('',detail):node('div');
  wrapper.className='motion-edge';wrapper.dataset.tone=tone(row.value);
  const line=node('div',undefined,'motion-edge-line');
  const shape=attr('svg',{viewBox:'0 0 160 20',preserveAspectRatio:'none','aria-hidden':'true'});
  const share=Math.abs(row.value)/scale;
  const holdings=frame.view==='positions';
  shape.append(attr('path',{d:'M1 10 Q56 22 96 10 T153 10','stroke-width':1+4*share,
    'vector-effect':'non-scaling-stroke',class:'motion-path'}));
  shape.append(attr('circle',{cx:4,cy:10,r:holdings&&row.from===row.counterparty?1+7*Math.sqrt(share):3,class:'motion-endpoint'}),
    attr('circle',{cx:154,cy:10,r:holdings&&row.to===row.counterparty?1+7*Math.sqrt(share):3,class:'motion-endpoint'}));
  if(row.value&&!holdings) {
    const particles=attr('path',{d:'M1 10 Q56 22 96 10 T153 10',pathLength:100,'stroke-width':share>.5?2.4:1.5,
      'vector-effect':'non-scaling-stroke',class:'motion-particles'});
    particles.style.setProperty('--travel',`${2.8-share*1.7}s`);
    shape.append(particles,attr('path',{d:'M146 4 L154 10 L146 16',class:'motion-arrow'}));
  }
  line.append(shape);
  const callout=node('strong',amount(Math.abs(row.value),frame.currency));
  const action=holdings?t('保有残高','Holdings'):row.value>0?t('純買い','Net buying'):row.value<0?t('純売り','Net selling'):t('差引ゼロ','Net zero');
  if(holdings) wrapper.dataset.tone='flat';
  wrapper.setAttribute('aria-label',`${area(row.from)} ${row.value&&!holdings?'→':'·'} ${area(row.to)} · ${action} · ${callout.textContent}`);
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
    (row.sample===undefined?'':` · ${t('対象','Funds')} ${row.sample} · ${t('差分の対象','Matched')} ${row.matched}`)+
    (Number.isFinite(row.rate)?` · ${t('流入出率','Flow rate')} ${ratio.format(row.rate)}${row.rate_sample?` (${row.rate_sample})`:''}`:'')+
    (Number.isFinite(row.cumulative)?` · ${t('期間累計','Period total')} ${amount(row.cumulative,frame.currency)}`:'')));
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
    'tw-etf':t('台湾店頭上場ETFの推定 · 対象銘柄のみ','Taipei Exchange ETF estimates · covered funds'),
    'eu-funds':t('ユーロ圏籍ファンド · 純発行','Euro-area funds · net issuance'),'us-mmf':t('米国MMF · 純設定','U.S. money market funds · net subscriptions'),
    'jp-region':t('日本と相手地域','Japan and partner regions'),'jp-country':t('日本と相手国','Japan and partner countries'),
    'ca-country':t('カナダと相手国','Canada and partner countries'),
    'tic-us':t('米国と相手国 · 長期証券','U.S. and partners · long-term securities'),
    'ecb-ea':t('ユーロ圏21か国と相手国 · 株式・投資信託','Euro area 21 and partners · equity and fund shares')};
  for(const [key,label] of Object.entries({tic:t('米国 · 長期証券','U.S. · long-term securities'),ecb:t('ユーロ圏21か国 · 株式・投資信託','Euro area 21 · equity and fund shares')})) {
    for(const direction of ['inbound','outbound']) for(const measure of ['positions','valuation']) {
      labels[`${key}-${measure}-${direction}`]=`${label} · ${direction==='inbound'?t('対内','Inbound'):t('対外','Outbound')} · ${measures[measure]}`;
    }
  }
  return labels[frame.key]||t('各市場の最新公表値 · 相手先の内訳なし','Latest for each market · no partner breakdown');
}

function regionalPanel(section,board) {
  const filters=section.querySelector('.motion-filters'), target=section.querySelector('.motion-data');
  const period=field(filters,t('期間','Period'),Object.entries(periods).filter(([key])=>key!=='daily'));
  const measure=field(filters,t('対象','Measure'),Object.entries(measures));
  const feed=field(filters,t('統計','Dataset'),[]);
  filters.hidden=false;
  let expanded=false;
  const timeline=playback(section,()=>paint(false));
  const selected=()=>board.regional.find((r)=>r.key===feed.value);
  function filter() {
    const candidates=board.regional.filter((f)=>f.measure===measure.value&&(period.value==='latest'||f.frequency===period.value));
    options(feed,candidates.map((f)=>[f.key,scopes(f)]),feed.value);
    expanded=false;timeline.set(selected());
  }
  function paint(focus) {
    target.replaceChildren();
    const frame=timeline.current();
    if (!frame) {target.textContent=noData;return;}
    const list=node('div',undefined,'motion-edge-list');
    const detail=node('div',undefined,'motion-detail');
    if(frame.view==='routes'||frame.view==='positions') {
      target.append(node('p',`${caption(frame)} · ${scopes(frame)}`,'motion-date'));
      const largest=frame.rows.find((row)=>row.value!==0);
      if(largest&&frame.view==='routes') {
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
      target.append(node('p',frame.view==='positions'
        ?t('相手先側の円の面積は公表された保有残高に応じて大きくなります。売買の方向は示しません。','Counterparty circles scale with reported holdings. The lines show holding relationships.')
        :t('緑＝純買い、赤＝純売り、灰＝差引ゼロ。純売りは買い方向を反転。線は公表上の相手先を表し、送金経路や最終保有者は特定できません。',
           'Green: net buying. Red: net selling, shown in the reverse direction. Grey: zero. Lines show reported counterparts. Exact payment routes and ultimate owners are unknown.'),'motion-help'));
      if(frame.key.startsWith('tic-')) target.append(node('p',t('米国TICの相手国は、取引仲介者や保管機関の所在地を含む場合があります。',
        'TIC counterpart countries may reflect the location of an intermediary or custodian.'),'motion-help'));
      source(target,frame);
    } else if(frame.view==='valuation') {
      target.append(node('p',`${caption(frame)} · ${scopes(frame)}`,'motion-date'),node('p',
        t('米国財務省が公表した保有証券の評価額変動です。取引額とは別の系列です。','U.S. Treasury valuation changes are separate from securities transactions.'),'motion-takeaway'));
      const chart=node('div',undefined,'motion-bars');
      const scale=Math.max(1,...frame.rows.map((r)=>Math.abs(r.value)));
      for(const row of frame.rows.slice(0,expanded?frame.rows.length:6)) assetBar(chart,{...row,ja:area(row.counterparty),en:area(row.counterparty),
        change:Number.isFinite(row.previous)?row.value-row.previous:null},frame,scale,true);
      target.append(chart);source(target,frame);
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
  feed.onchange=()=>{expanded=false;timeline.set(selected());};
  filter();
}

function assetPanel(section,board) {
  const filters=section.querySelector('.motion-filters'), target=section.querySelector('.motion-data');
  const region=field(filters,t('地域','Market'),Object.entries(areas).filter(([key])=>key==='all'||board.assets.some((frame)=>frame.area===key)));
  const period=field(filters,t('期間','Period'),Object.entries(periods).filter(([key])=>key!=='quarterly'));
  const feed=field(filters,t('統計','Dataset'),[]);
  const timeline=playback(section,paint);
  const select=()=>timeline.set(board.assets.find((f)=>f.key===feed.value));
  filters.hidden=false;
  function filter() {
    const frames=board.assets.filter((f)=>(region.value==='all'||f.area===region.value)&&(period.value==='latest'||f.frequency===period.value));
    const chosen=frames.some((f)=>f.key===feed.value)?feed.value:frames.find((f)=>f.key==='etf-week')?.key;
    options(feed,frames.map((f)=>[f.key,scopes(f)]),chosen);
    select();
  }
  function paint() {
    const frame=timeline.current();
    target.replaceChildren();
    if (!frame) {target.textContent=noData;return;}
    target.append(node('p',`${caption(frame)} · ${scopes(frame)}`,'motion-date'),
      node('p',assetText(frame),'motion-takeaway'));
    if(frame.market_day&&frame.day<frame.market_day) target.append(node('p',t(
      `取引データは ${date(frame.market_day)} まで収録。純設定は基準価額と口数が揃った ${date(frame.day)} の推定額を表示。`,
      `Trading data extend through ${date(frame.market_day)}. Net subscriptions use ${date(frame.day)}, when NAV and units were available.`),'motion-help'));
    const chart=node('div',undefined,'motion-bars');
    const scale=Math.max(1,...frame.rows.map((r)=>Math.abs(r.value)));
    for (const row of frame.rows) assetBar(chart,row,frame,scale,true);
    target.append(chart,node('p',t('同時期の増減比較です。資産を売った人と買った人が同じかは、このデータから分かりません。',
      'The chart compares changes over the same period. The data do not identify who shifted from one asset to another.'),'motion-help'));
    source(target,frame);
  }
  region.onchange=period.onchange=filter;feed.onchange=select;filter();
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
