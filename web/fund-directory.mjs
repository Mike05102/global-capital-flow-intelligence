import {measure, orderRows, seriesWindow, windowFor} from './fund-directory-model.mjs';
import {japanLinks} from './japan-links.mjs';

const ja=document.documentElement.lang==='ja';
const t=(j,e)=>ja?j:e;
const locale=ja?'ja-JP':'en-US';
const text=new Intl.NumberFormat(locale,{maximumFractionDigits:2});
const compare=new Intl.Collator(locale,{numeric:true,sensitivity:'base'});
const root=new URL(document.body.dataset.root,location.href);
const $=(id)=>document.getElementById(`directory-${id}`);
const absent=t('欠測','Unavailable');
const venues={US:t('米国上場','U.S. listed'),TWSE:t('台湾証券取引所','Taiwan Stock Exchange'),TPEX:t('台湾店頭市場','Taipei Exchange')};
const labels={country:t('投資対象国','Investment country'),region:t('地域','Region'),industry:t('産業','Industry'),
              subsector:t('サブセクター','Subsector'),asset:t('資産','Asset'),theme:t('テーマ','Theme'),manager:t('運用会社','Manager')};
const SVG='http://www.w3.org/2000/svg';
const PAGE=24;
const saveKey='gcfi-starter-preferences-v1';
const sharedKey='gcfi-discovery-watch-v1';

function make(tag,value,cls) {
  const item=document.createElement(tag);
  if (value!==undefined) item.textContent=value;
  if (cls) item.className=cls;
  return item;
}
function href(title,source) {
  const link=make('a',title);link.href=source;return link;
}
function fetchData(name) {
  return fetch(new URL(name,root),{cache:'no-cache'}).then((response)=>{
    if(!response.ok) throw new Error(response.status);
    return response.json();
  });
}
function stored(key,fallback) {
  try {return JSON.parse(localStorage.getItem(key))??fallback;}
  catch {return fallback;}
}
function tone(value) {return value>0?'positive':value<0?'negative':'neutral';}
function cash(value,unit,compact=true,signed=true,withUnit=true) {
  if(!Number.isFinite(value)) return '—';
  const prefix=value<0?'−':value>0&&signed?'+':'';
  const amount=Math.abs(value);
  if (ja&&compact) {
    const currency=withUnit?(unit==='USD'?'米ドル':'台湾ドル'):'';
    if(amount>=1e8) return `${prefix}${text.format(amount/1e8)}億${currency}`;
    if(amount>=1e4) return `${prefix}${text.format(amount/1e4)}万${currency}`;
    return `${prefix}${text.format(amount)}${currency}`;
  }
  const scale=compact?[ [1e9,'B'],[1e6,'M'],[1e3,'K'] ].find(([v])=>amount>=v):null;
  return `${prefix}${text.format(scale?amount/scale[0]:amount)}${scale?.[1]||''}${withUnit?` ${unit}`:''}`;
}
const percent=(value)=>Number.isFinite(value)?`${value>0?'+':''}${text.format(value)}%`:'—';
const folded=(value)=>value.normalize('NFKC').toLocaleLowerCase(locale);

function svg(tag,attributes) {
  const item=document.createElementNS(SVG,tag);
  for(const [key,value] of Object.entries(attributes)) item.setAttribute(key,String(value));
  return item;
}

function miniChart(values,mode,title,dates) {
  const points=values.filter(Number.isFinite);
  if(!points.length) return make('span',t('履歴なし','No history'),'directory-no-chart');
  const chart=svg('svg',{viewBox:'0 0 120 36',role:'img',
    'aria-label':`${title} · ${dates.at(0)}–${dates.at(-1)} · ${points.length}/${values.length}`});
  if(mode==='flow') {
    const max=Math.max(1,...points.map(Math.abs));
    chart.append(svg('path',{d:'M0 18H120',class:'directory-chart-base'}));
    const step=120/values.length;
    for(const direction of ['positive','negative']) {
      const d=values.flatMap((value,i)=>{
        if(!Number.isFinite(value)||!value||tone(value)!==direction) return [];
        const x=(i+.5)*step, height=16*value/max;
        return `M${x.toFixed(2)} 18v${(-height).toFixed(2)}`;
      }).join('');
      chart.append(svg('path',{d,class:`directory-chart-bars ${direction}`,'stroke-width':Math.min(8,Math.max(.55,step*.72))}));
    }
  } else {
    const min=Math.min(...points),span=Math.max(...points)-min;
    let previous=false,d='';
    values.forEach((value,i)=>{
      if(!Number.isFinite(value)) {previous=false;return;}
      const x=3+114*(values.length===1?.5:i/(values.length-1));
      const y=span?32-28*(value-min)/span:18;
      d+=`${previous?'L':'M'}${x.toFixed(2)} ${y.toFixed(2)}`;
      if(!previous) chart.append(svg('circle',{cx:x,cy:y,r:1.4,class:'directory-chart-dot'}));
      previous=true;
    });
    chart.append(svg('path',{d,class:'directory-chart-price'}));
  }
  return chart;
}

function metric(label,formatted,value,cls='',currency=null) {
  const box=make('span',undefined,`directory-metric ${cls}`);
  const display=make('b',formatted,tone(value));
  if(Number.isFinite(value)) display.dataset.value=value;
  else display.setAttribute('aria-label',absent);
  box.append(make('small',label),display);
  if(currency&&Number.isFinite(value)) box.append(make('span',currency,'directory-unit'));
  return box;
}

function japanPanel(row, loadBrokers) {
  const panel=make('section',undefined,'directory-japan');
  panel.append(make('h2',t('日本からの関連商品・取扱','Related investments and access from Japan')));
  const relationship={index:t('同じ参照指数','Same benchmark'),theme:t('近いテーマ・異なる指数','Similar theme, different index'),
    stock:t('関連する日本株・半導体製造装置','Related Japanese stock · semiconductor equipment'),
    gold:t('同じ資産分野・商品設計は異なる','Same asset class, different product structure'),
    hedged:t('同じ債券分野・為替ヘッジあり','Similar bond exposure, JPY hedged')};
  const matches=japanLinks[row.ticker]??[];
  if(matches.length) {
    const list=make('ul');
    for(const [code,local,english,basis,source] of matches) {
      const item=make('li');
      item.append(href(`${code}（${t(local,english)}）`,source),make('span',` · ${relationship[basis]}`));
      list.append(item);
    }
    panel.append(list);
  }
  const availability=make('ul');
  panel.append(availability);
  loadBrokers().then((records)=>{
    const labels={monex:t('マネックス証券','Monex Securities'),rakuten:t('楽天証券','Rakuten Securities')};
    for(const [broker,name] of Object.entries(labels)) {
      const record=records?.[broker];
      const listed=record?.available?.includes(row.ticker);
      const status=listed
        ? record.status==='ok'?t('現物取扱の掲載を確認','Cash ETF listing verified')
          :t('保存済み資料に掲載・現在未確認','Found in archived list; current status unverified')
        :t('取扱未確認','Listing unverified');
      const scope=broker==='rakuten'&&record?t('手数料無料の掲載分を照合','Commission-free subset checked'):'';
      const item=make('li');
      item.append(record?.url?href(name,record.url):make('span',name),
        make('span',' · '+[status,scope,record?.as_of?`${t('資料日','List date')} ${record.as_of}`:'',
          record?.retrieved_at?`${t('取得','Retrieved')} ${record.retrieved_at}`:''].filter(Boolean).join(' · ')));
      availability.append(item);
    }
  });
  return panel;
}

function line(row, market, info, chartMode, saved, toggle, loadBrokers) {
  const card=make('details',undefined,'directory-row');card.dataset.fund=row.id;
  const summary=make('summary',undefined,'directory-grid');
  const name=make('span',undefined,'directory-ident');
  const seen=info.flowDay ? `${t('フロー','Flow')} ${info.flowDay}` : info.quote ? `${t('終値','Close')} ${info.quote.day}` :
    info.nav ? `NAV ${info.nav[0]}` : t('観測日未収録','Observation unavailable');
  const code=make('span',undefined,'directory-code');
  code.append(make('b',row.ticker),make('span',row.venue,'directory-venue-code'));
  name.append(code,make('strong',ja?(row.ja||row.name):row.name),
              make('small',`${venues[row.venue]} · ${seen}`,'directory-observed'));
  if(ja&&row.ja&&row.ja!==row.name) name.append(make('small',row.name,'directory-official'));
  const caption=chartMode==='flow'?t('推定純フロー','Estimated net flow'):row.quotes?t('終値','Close'):t('総収益指数','Total return index');
  const chart=make('span',undefined,`directory-spark ${chartMode==='price'?tone(info.change):''}`);
  chart.append(make('small',caption));
  const start=info.window.left,end=info.window.right;
  const {left:chartLeft,right:chartEnd}=chartMode==='flow'?info.window:info.priceWindow;
  const chartStart=chartLeft===chartEnd?Math.max(0,chartEnd-19):chartLeft;
  chart.append(miniChart(seriesWindow(chartMode==='flow'?row.flow:info.prices,chartStart,chartEnd),chartMode,caption,market.dates.slice(chartStart,chartEnd+1)));
  const amount=info.quote?.value??info.nav?.[1];
  summary.append(name,metric(t('純フロー','Net flow'),cash(info.total,market.currency,true,true,false),info.total,'directory-flow',market.currency),
    metric(t('純資産','Net assets'),cash(info.assets?.value,market.currency,true,false),info.assets?.value,'directory-assets'),
    metric(t('流入率','Flow rate'),percent(info.rate),info.rate,'directory-rate'),
    metric(t('騰落率','Return'),percent(info.change),info.change,'directory-return'),
    metric(t('価格・NAV','Price / NAV'),cash(amount,market.currency,false,false),amount,'directory-quote'),chart);
  card.append(summary);
  let rendered=false;
  card.addEventListener('toggle',()=>{
    if(!card.open||rendered) return;
    rendered=true;
    const body=make('div',undefined,'directory-detail');
    const list=make('dl');
    const set=(label,value)=>{list.append(make('dt',label),make('dd',value??absent));};
    set(t('正式名称','Reported name'),row.name);
    set(t('上場市場・最終観測','Venue and latest observation'),`${venues[row.venue]} · ${seen}`);
    set(t('投資対象の日本語説明','Japanese exposure description'),row.ja??t('投資対象未確認','Exposure description unverified'));
    row.facets.forEach((facet,i)=>set(Object.values(labels)[i],facet?.[ja?1:2]));
    set(t('期間の観測日','Period observations'),`${info.count}/${Math.max(0,end-start+1)}`);
    set(t('最後に収録されたフロー','Last recorded flow'),info.flowDay?`${cash(info.flowValue,market.currency)} · ${info.flowDay}`:null);
    set(t('最後に収録された価格・指数の日付','Last recorded price or index date'),info.priceDay);
    if(info.index) set(t('指数の取得日時','Index retrieved at'),info.index.retrieved_at);
    const qualified=info.lowerBound?'≥ ':'';
    set(t('連続流入・流出','Inflow / outflow streak'),info.streak===null?null:info.streak===0?t('0日','0 sessions'):
        `${info.streak>0?t('流入','Inflow'):t('流出','Outflow')} · ${qualified}${Math.abs(info.streak)} ${t('日','sessions')}`);
    set(t('平常比','Flow vs. typical'),info.anomaly===null?null:`${text.format(info.anomaly)}×`);
    if(info.reversal) {
      const {prior,current,priorDay,day}=info.reversal;
      set(t('方向転換','Flow reversal'),`${priorDay} ${cash(prior,market.currency)} → ${day} ${cash(current,market.currency)}`);
    }
    const assetsLabel={inferred:t('日次流入率からの起点純資産推定','Starting assets inferred from daily flow rate'),
                       reported:t('提出資料の純資産','Reported net assets'),units:t('同日のNAV×口数','Same-day NAV × units')};
    set(t('純資産の根拠','Net asset basis'),info.assets?`${assetsLabel[info.assets.kind]} · ${info.assets.day}`:null);
    set(t('純資産','Net assets'),info.assets?cash(info.assets.value,market.currency,true,false):null);
    set(t('流入率','Flow rate'),Number.isFinite(info.rate)?percent(info.rate):null);
    set(t('最終終値','Latest close'),info.quote?`${cash(info.quote.value,market.currency,false,false)} · ${info.quote.day}`:null);
    set(t('基準価額','NAV'),info.nav?`${cash(info.nav[1],market.currency,false,false)} · ${info.nav[0]}`:null);
    set(t('騰落率の種別','Return basis'),Number.isFinite(info.change)?(row.quotes?t('終値','Closing price'):t('分配込み指数','Total return index')):null);
    const stamp=market.publications[info.flowDay];
    if(stamp) {
      set(t('公表日時','Published at'),stamp[0]);set(t('取得日時','Retrieved at'),stamp[1]);
    }
    const sources=make('div',undefined,'directory-actions');
    const star=make('button');star.type='button';
    function mark() {
      const found=saved(row);
      star.textContent=found?t('★ お気に入りを解除','★ Remove from watchlist'):t('☆ お気に入りに追加','☆ Add to watchlist');
      star.setAttribute('aria-pressed',String(found));
    }
    star.onclick=()=>{toggle(row);mark();};mark();sources.append(star);
    if(row.venue==='US') {
      const scope=ja?'analysis/':'en/analysis/';
      sources.append(href(t('分析を開く','Open analysis'),new URL(`${scope}?ticker=${encodeURIComponent(row.ticker)}`,root)));
    }
    const links=[[t('フロー出典','Flow source'),stamp?.[2]||row.profile_source],
                 [t('純資産出典','Net assets source'),info.assets?.source],
                 [t('価格出典','Price source'),row.quote_source||info.index?.source],
                 [t('NAV出典','NAV source'),info.nav?.[2]],
                 [t('利用条件','Data terms'),row.quote_terms||info.index?.terms||market.credit?.license]];
    for(const [label,source] of links) if(source) sources.append(href(label,source));
    body.append(list);
    if(row.venue==='US') body.append(japanPanel(row,loadBrokers));
    body.append(sources);card.append(body);
  });
  return card;
}

function spotlight(rows, day, select) {
  const panel=make('section',undefined,'directory-spotlight');
  panel.id='directory-spotlight';
  panel.append(make('h2',`${t('注目の推定フロー · 米国上場ETF','U.S.-listed ETF flow highlights')} · ${day}`));
  const entries=rows.filter(({row,info})=>row.venue==='US'&&info.flowDay===day&&Number.isFinite(info.total));
  const cards=[
    [t('最大の流入','Largest inflow'),({info})=>info.total>0?info.total:0],
    [t('最大の流出','Largest outflow'),({info})=>info.total<0?-info.total:0],
    [t('平常比4倍以上','At least 4× typical'),({info})=>info.anomaly>=4?info.anomaly:0],
    [t('最大の方向転換','Largest reversal'),({info})=>info.reversal?Math.abs(info.reversal.current-info.reversal.prior):0],
  ];
  const grid=make('div');
  for(const [i,[label,score]] of cards.entries()) {
    const candidate=entries.reduce((best,entry)=>score(entry)>(best?score(best):0)?entry:best,null);
    const card=make(candidate?'button':'div');
    card.append(make('small',label));
    if(candidate) {
      const {row,info}=candidate;
      const description=i===2?`${text.format(info.anomaly)}× · `:i===3?`${cash(info.reversal.prior,'USD')} → `:'';
      card.type='button';
      card.onclick=()=>select(row.ticker);
      card.append(make('strong',`${row.ticker}（${t(row.ja||row.name,row.name)}）`),
                  make('span',description+cash(info.total,'USD'),tone(info.total)));
    } else card.append(make('span',t('該当データなし','No matching data')));
    grid.append(card);
  }
  panel.append(grid);
  return panel;
}

async function mount() {
  const data=await fetchData('fund-directory.json');
  const controls=$('controls'), search=$('search'), venue=$('venue'), period=$('period'), sort=$('sort');
  const from=$('from'), to=$('to'), sign=$('sign'), watch=$('watch'), result=$('rows');
  const parts=[...controls.querySelectorAll('[data-facet]')];
  sign.add(new Option(t('方向転換','Flow reversals'),'reversal'));
  let brokerData;
  const loadBrokers=()=>brokerData??=fetchData('fund-directory-brokers.json')
    .then((document)=>document.as_of===data.as_of?document.brokers:null).catch(()=>null);
  const preferences=stored(saveKey,{});
  const saved=new Map((preferences.funds??[]).map((item)=>[item.code,item.label]));
  const other=new Set(stored(sharedKey,[]));
  const marketKeys=Object.keys(data.venues);
  venue.replaceChildren(new Option(t('全市場','All venues'),''),...marketKeys.map((key)=>new Option(venues[key],key)));
  venue.disabled=false;
  venue.value='';
  const url=new URL(location.href);
  if(marketKeys.includes(url.searchParams.get('venue'))) venue.value=url.searchParams.get('venue');
  search.value=url.searchParams.get('q')||'';
  if(search.value&&!url.searchParams.has('venue')) venue.value='';
  const dates=marketKeys.flatMap((key)=>data.venues[key].dates).sort();
  from.min=to.min=dates[0];from.max=to.max=dates.at(-1);from.value=to.value=data.as_of;
  const entries=data.rows.map((row)=>({row,currency:data.venues[row.venue].currency,
    query:folded([row.ticker,row.name,row.ja,...row.facets.flatMap((item)=>item?.slice(1)||[]),
      ...(row.venue==='US'?(japanLinks[row.ticker]??[]).flatMap((item)=>item.slice(0,3)):[])].filter(Boolean).join(' '))}));
  parts.forEach((select,i)=>{
    const options=new Map(entries.flatMap(({row})=>row.facets[i]?[row.facets[i]]:[]).map(([id,j,e])=>[id,ja?j:e]));
    for(const [id,label] of [...options].sort((a,b)=>compare.compare(a[1],b[1]))) select.add(new Option(label,id));
    select.disabled=false;
  });
  $('stamps').replaceChildren(...marketKeys.map((key)=>{
    const market=data.venues[key];
    const flowDate=market.flow_latest&&market.flow_latest!==market.latest?` · ${t('フロー','Flow')} ${market.flow_latest}`:'';
    const indexDate=market.price_latest&&market.price_latest!==market.latest
      ? ` · ${t('指数','Index')} ${market.price_latest}`:'';
    const stale=market.state==='stale'?t(' · 保存済み',' · Archived'):'';
    const scope=indexDate?t('フロー ','Flow '):'';
    return make('span',`${venues[key]} · ${scope}${market.latest}${flowDate}${indexDate}${stale}`);
  }));
  const favoriteKey=(row)=>row.venue==='US'?row.ticker:row.id;
  const isSaved=(row)=>saved.has(favoriteKey(row))||row.venue==='US'&&other.has(`fund/${row.ticker.toLowerCase()}`);
  let page=0,frame=0,cached,cacheKey,chart='flow',indicators={},loading=true;
  function toggle(row) {
    const key=favoriteKey(row),related=`fund/${row.ticker.toLowerCase()}`;
    if(isSaved(row)) {saved.delete(key);if(row.venue==='US') other.delete(related);}
    else if(saved.size<50) saved.set(key,`${row.ticker}（${row.ja||row.name}）`);
    else { $('status').textContent=t('お気に入りは50件までです。','The watchlist holds up to 50 funds.');return; }
    try {
      localStorage.setItem(saveKey,JSON.stringify({...preferences,funds:[...saved].map(([code,label])=>({code,label}))}));
      localStorage.setItem(sharedKey,JSON.stringify([...other]));
    } catch { $('status').textContent=t('お気に入りはこの画面を開いている間だけ保持します。','The watchlist is available while this page is open.'); }
    if(watch.checked) queue(true);
  }
  function queue(reset=false) {
    if(reset) page=0;
    if(!frame) frame=requestAnimationFrame(()=>{frame=0;paint();});
  }
  function paint() {
    const range=period.value;
    $('dates').hidden=range!=='custom';
    if(range==='custom'&&(!from.value||!to.value||!from.checkValidity()||!to.checkValidity()||from.value>to.value)) {
      $('status').textContent=t('収録期間内で開始日と終了日を順に選んでください。','Choose start and end dates in order within the available history.');
      result.replaceChildren();$('pagination').hidden=true;return;
    }
    const key=[range,from.value,to.value,loading].join('|');
    if(cacheKey!==key) {
      const windows=Object.fromEntries(marketKeys.map((name)=>[name,windowFor(data.venues[name],range,from.value,to.value)]));
      const priceWindows=Object.fromEntries(marketKeys.map((name)=>{
        const venue=data.venues[name];
        return [name,windowFor(venue,range,from.value,to.value,venue.price_latest||venue.latest)];
      }));
      cached=entries.map((entry)=>{
        const name=entry.row.venue;
        return {...entry,info:measure(entry.row,data.venues[name],windows[name],indicators[entry.row.id],priceWindows[name])};
      });
      cacheKey=key;
    }
    if(range==='1d'&&!$('spotlight')&&data.venues.US) {
      controls.before(spotlight(cached,data.venues.US.latest,(ticker)=>{
        controls.reset();
        venue.value='US';search.value=ticker;
        search.dispatchEvent(new Event('input'));
      }));
    }
    const query=folded(search.value.trim()).split(/\s+/).filter(Boolean);
    const filters=parts.map((select)=>select.value);
    const visible=cached.filter(({row,info,query:token})=>{
      if(venue.value&&row.venue!==venue.value||watch.checked&&!isSaved(row)||!query.every((word)=>token.includes(word))) return false;
      if(filters.some((choice,i)=>choice&&row.facets[i]?.[0]!==choice)) return false;
      return sign.value==='in'?info.total>0:sign.value==='out'?info.total<0:sign.value==='anomaly'?info.anomaly>=4:
        sign.value==='reversal'?Boolean(info.reversal):true;
    });
    orderRows(visible,sort.value,compare);
    const pages=Math.max(1,Math.ceil(visible.length/PAGE));page=Math.min(page,pages-1);
    const expanded=new Set([...result.querySelectorAll('details[open]')].map((item)=>item.dataset.fund));
    result.replaceChildren(...visible.slice(page*PAGE,(page+1)*PAGE).map(({row,info})=>{
      const card=line(row,data.venues[row.venue],info,chart,isSaved,toggle,loadBrokers);
      card.open=expanded.has(row.id);
      return card;
    }));
    const measured=visible.reduce((n,row)=>n+Number(row.info.total!==null),0);
    $('status').textContent=t(`${text.format(visible.length)}本 · 選択期間のフロー ${text.format(measured)}本`,
      `${text.format(visible.length)} funds · ${text.format(measured)} with flows for this period`)+(loading?t(' · 価格指数を読み込み中',' · Loading return indices'):'');
    if(!visible.length) result.append(make('p',t('該当するファンドがありません。','No funds match these filters.'),'directory-empty'));
    $('pagination').hidden=pages<2;
    $('page').textContent=`${page+1} / ${pages}`;$('prev').disabled=page===0;$('next').disabled=page===pages-1;
  }
  controls.addEventListener('submit',(event)=>event.preventDefault());
  controls.addEventListener('change',()=>queue(true));
  search.addEventListener('input',()=>{
    queue(true);
    const alternate=document.querySelector('[data-language]');
    const target=new URL(alternate.href);
    if(search.value.trim()) target.searchParams.set('q',search.value.trim());
    else target.searchParams.delete('q');
    alternate.href=target;
  });
  for (const button of controls.querySelectorAll('[data-directory-chart]')) button.onclick=()=>{
    chart=button.dataset.directoryChart;
    controls.querySelectorAll('[data-directory-chart]').forEach((item)=>item.setAttribute('aria-pressed',String(item===button)));
    queue();
  };
  function turn(direction) {
    page+=direction;
    paint();
    result.scrollIntoView({block:'start',behavior:'instant'});
    result.querySelector('summary')?.focus({preventScroll:true});
  }
  $('prev').onclick=()=>turn(-1);$('next').onclick=()=>turn(1);
  paint();
  try {
    const prices=await fetchData('fund-directory-prices.json');
    if(prices.as_of!==data.as_of) throw new Error('Edition mismatch');
    indicators=prices.rows;
  } catch {
    const warning=make('p',t('総収益指数を取得できませんでした。フローと公表終値は引き続き確認できます。',
      'Return indices could not load. Flow data and available closing prices remain accessible.'),'caption');
    $('status').before(warning);
  }
  loading=false;queue();
}

mount().catch(()=>{
  $('status').textContent=t('一覧を読み込めませんでした。ページを再読み込みしてください。','The directory could not load. Reload to try again.');
});
