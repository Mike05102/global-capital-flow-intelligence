import {fundMap, amount, aumRange} from './etf-overview.mjs';

const $=(id)=>document.getElementById(id);
const jp=document.documentElement.lang==='ja';
const t=(ja,en)=>jp?ja:en;
const base=new URL(document.body.dataset.root,location.href);
const dollars=new Intl.NumberFormat(jp?'ja-JP':'en-US',{notation:'compact',maximumFractionDigits:2,signDisplay:'exceptZero'});
const count=new Intl.NumberFormat(jp?'ja-JP':'en-US');
const tone=(value)=>value===null?'neutral':value<0?'negative':'positive';
const cash=(value,signed=true)=>Number.isFinite(value)?`${signed?dollars.format(value):dollars.format(value).replace(/^\+/,'')} USD`:'—';
const names={国債:'Government bonds',債券:'Fixed income',株式:'Equities',商品:'Commodities',暗号資産:'Crypto assets',複合資産:'Multi-asset',
  米国:'United States',日本:'Japan',中国:'China',香港:'Hong Kong',台湾:'Taiwan',韓国:'South Korea',インド:'India',カナダ:'Canada',英国:'United Kingdom',
  ドイツ:'Germany',ブラジル:'Brazil',メキシコ:'Mexico',全世界:'Global',欧州:'Europe',北米:'North America',中南米:'Latin America',
  アジア:'Asia',先進国:'Developed markets',新興国:'Emerging markets',アジア太平洋:'Asia-Pacific',半導体:'Semiconductors',
  情報技術:'Technology',金融:'Financials',医療:'Health care',公益:'Utilities',エネルギー:'Energy',資本財:'Industrials',素材:'Materials',
  不動産:'Real estate',生活必需品:'Consumer staples',一般消費財:'Consumer discretionary',通信:'Communication services',
  金:'Gold',銀:'Silver',原子力:'Nuclear energy',債券全般:'Broad bonds',情報なし:'Unclassified'};
const sourceKeys={country:['country_ja','country'],region:['region_ja','region'],sector:['sector_ja','sector'],asset:['asset_ja','asset'],
  theme:['theme','theme'],segment:['segment_ja','segment'],index:['index','index'],strategy:['strategy_ja','strategy'],maturity:['maturity_ja','maturity']};
const sections={fund:t('ファンド','Fund'),country:t('国','Country'),region:t('地域','Region'),sector:t('産業','Industry'),asset:t('資産','Asset'),
  equity:t('個別株への推定配分','Estimated stock allocation'),theme:t('投資テーマ','Theme'),segment:t('サブセクター','Subsector'),
  index:t('連動指数','Benchmark'),strategy:t('投資戦略','Strategy'),maturity:t('債券の満期','Bond maturity')};

function el(tag,text,cls) {
  const node=document.createElement(tag);if(text!==undefined) node.textContent=text;if(cls) node.className=cls;return node;
}
function clean(value) {
  return (value||'').replace(/[-_]/g,' ').replace(/^./,ch=>ch.toUpperCase());
}
function definedName(meta,mode) {
  const [j,e]=sourceKeys[mode];
  const ja=meta[j];
  if(!ja) return null;
  const en=names[ja]||(!/[\u3000-\u9fff]/.test(meta[e]||'')&&clean(meta[e]))||(!/[\u3000-\u9fff]/.test(ja)&&clean(ja));
  return [ja,jp?clean(ja):en||t('分類未確認','Unclassified')];
}
function cohort(book) {
  const rows=Object.entries(book).filter(([,row])=>amount(row)!==null);
  return {in:rows.filter(([,row])=>row[0]>0).sort((a,b)=>b[1][0]-a[1][0]).slice(0,10).map(([k])=>k),
    out:rows.filter(([,row])=>row[0]<0).sort((a,b)=>a[1][0]-b[1][0]).slice(0,10).map(([k])=>k)};
}
function lookupAsset(row) {
  const estimate=aumRange(row);
  return estimate?estimate[0]:null;
}
function buildMode(raw,key) {
  const labels={};
  if(key==='fund') return {sessions:raw.sessions,describe:(id)=>`${id} · ${(jp?raw.labels[id]?.ja:raw.labels[id]?.name)||id}`,
    assets:lookupAsset,range:aumRange};
  const sessions=raw.sessions.map((edition)=>{
    const funds={};
    if(key==='equity') {
      for(const [label,value] of raw.lookthrough_network[edition.date]||[]) {
        labels[label]=jp?label:label.split('（')[0];
        funds[label]=[value,null,'ok',null,1,0];
      }
    } else {
      for(const [ticker,row] of Object.entries(edition.funds)) {
        const value=amount(row);
        const meta=raw.labels[ticker];
        if(value===null||!meta||key==='maturity'&&meta.asset!=='bonds') continue;
        const name=definedName(meta,key);
        if(!name) continue;
        const [id,label]=name;
        labels[id]=label;
        const group=funds[id] ||= [0,null,'ok',0,0,0];
        group[0]+=value;group[4]++;
        const aum=lookupAsset(row);
        if(aum!==null) {group[3]+=aum;group[5]++;}
      }
    }
    return {...edition,funds};
  });
  return {sessions,describe:(id)=>labels[id]||id,assets:(row)=>row?.[5]>0?row[3]:null,range:()=>null};
}

function miniHistory(parent,rows,pivot,caption) {
  parent.replaceChildren();
  const plot=el('div',undefined,'balance-chart atlas-chart');
  plot.setAttribute('role','img');plot.setAttribute('aria-label',caption);
  const scale=Math.max(1,...rows.flatMap(([,value])=>Number.isFinite(value)?[Math.abs(value)]:[]));
  for (const [day,value] of rows) {
    const wrap=el('span',undefined,'balance-column');
    wrap.title=`${day} · ${cash(value)}`;if(day===pivot) wrap.classList.add('atlas-pivot');
    const bar=el('i',undefined,value===null?'empty':value<0?'down':'up');
    bar.style.height=value===null?'2px':`${Math.max(1,Math.abs(value)/scale*46)}%`;
    wrap.append(bar);plot.append(wrap);
  }
  const dates=el('div',undefined,'date-range');dates.append(el('span',rows[0]?.[0]),el('span',rows.at(-1)?.[0]));
  parent.append(plot,dates);
}

async function start() {
  const response=await fetch(new URL('etf-open.json',base),{cache:'no-cache'});
  if (!response.ok) throw Error(response.status);
  const raw=await response.json();
  const mode=$('atlas-mode'), slider=$('atlas-day'), date=$('atlas-date'), play=$('atlas-play'), speed=$('atlas-speed');
  const from=$('atlas-start'), until=$('atlas-end'), state=$('atlas-state');
  const detail=$('atlas-detail');
  let index=raw.sessions.length-1,current,selected,groups,timer=0;
  let series=buildMode(raw,'fund');
  const models=new Map([['fund',series]]);
  const mapData={sessions:raw.sessions};
  const paintMap=fundMap(mapData,cohort(raw.sessions.at(-1).funds),choose,{
    describe:(key)=>series.describe(key),formatter:cash,
    nav:(row)=>series.assets(row),navRange:(row)=>series.range(row),
    assetLabel:t('推定起点純資産','Estimated starting assets'),rangeLabel:t('概算幅','Estimated range'),
  });
  function limits() {
    const a=Number(from.value),b=Number(until.value);
    return [Math.min(a,b),Math.max(a,b)];
  }
  function playback(playing) {
    clearInterval(timer);timer=0;
    play.textContent=playing?t('停止','Pause'):t('再生','Play');play.setAttribute('aria-pressed',String(playing));
    if(!playing) return;
    const [a,b]=limits();
    if(index<a||index>=b) show(a);
    if(a===b) {playback(false);return;}
    timer=setInterval(()=>{
      if(index>=b) {playback(false);return;}
      show(index+1);
    },1100/Number(speed.value));
  }
  function show(pos,send=true) {
    index=pos;
    slider.value=index;
    const day=series.sessions[index].date;
    date.textContent=day;slider.setAttribute('aria-valuetext',day);
    paintMap(index,selected,groups);
    renderDetail();
    if(send) document.dispatchEvent(new CustomEvent('gcfi:atlas-day',{detail:day}));
  }
  function choose(key,send=true) {
    selected=key;paintMap(index,selected,groups);renderDetail();
    if(send&&current==='fund') document.dispatchEvent(new CustomEvent('gcfi:atlas-fund',{detail:key}));
  }
  function renderDetail() {
    detail.replaceChildren();
    if(!selected) {
      detail.append(el('p',t('円またはラベルを選ぶと、金額と時系列に移動できます。','Select a circle or label to inspect its flows over time.'),'caption'));
      return;
    }
    const edition=series.sessions[index],row=edition.funds[selected],value=amount(row),nav=series.assets(row);
    detail.append(el('h3',series.describe(selected)),el('p',`${edition.date} · ${cash(value)}`,`detail-number ${tone(value)}`));
    const fields=[`${t('起点純資産の推定','Estimated starting assets')} ${cash(nav,false)}`];
    if(current!=='fund'&&row?.[4]) fields.push(`${t('純資産推定の対象','Funds with estimated assets')} ${count.format(row[5])}/${count.format(row[4])}`);
    if(current==='equity') fields[0]=t('ETF保有比率に基づく推定配分','Estimated allocation based on ETF holdings');
    detail.append(el('p',fields.join(' · '),'caption'));
    const history=el('a',t('選択した時系列を見る','See the selected history'));history.href='#atlas-history';
    detail.append(history);
    if(current==='fund') {
      const study=el('a',t('価格・ファンド分析','Price and fund analysis'));
      study.href=new URL(`${jp?'':'en/'}analysis/?ticker=${encodeURIComponent(selected)}#flow-price-panel`,base);
      detail.append(study);
    }
    const label=`${sections[current]} · ${series.describe(selected)} · ${t('推定純額','Estimated net amount')}`;
    $('atlas-history-note').textContent=label;
    const [a,b]=limits();
    miniHistory($('atlas-history-chart'),series.sessions.slice(a,b+1).map((s)=>[s.date,amount(s.funds[selected])]),edition.date,label);
  }
  function setMode(next,keep=false) {
    current=next;
    mode.value=next;
    if(!models.has(next)) models.set(next,buildMode(raw,next));
    series=models.get(next);
    mapData.sessions=series.sessions;
    groups=cohort(series.sessions.at(-1).funds);
    if(!keep) selected=null;
    show(index,false);
    state.textContent=current==='fund'?'':t('分類の円は起点純資産を推定できる銘柄分の合計です。','A category circle sums estimated starting assets where available.');
  }
  slider.max=String(raw.sessions.length-1);
  slider.disabled=false;
  for(const select of [from,until]) select.replaceChildren(...raw.sessions.map((s,i)=>new Option(s.date,i)));
  from.value='0';until.value=slider.max;
  slider.oninput=()=>{playback(false);show(Number(slider.value));};
  mode.onchange=()=>{playback(false);setMode(mode.value);};
  [from,until].forEach((field)=>field.onchange=()=>{playback(false);renderDetail();});
  play.onclick=()=>playback(!timer);
  speed.onchange=()=>{if(timer) playback(true);};
  document.addEventListener('gcfi:rank-fund',({detail:key})=>{
    if(current!=='fund') setMode('fund');
    choose(key,false);
  });
  document.addEventListener('gcfi:film-day',({detail:day})=>{
    const item=series.sessions.findIndex((s)=>s.date===day);
    if(item>=0&&item!==index) {playback(false);show(item,false);}
  });
  setMode('fund');
  choose(groups.in[0]||groups.out[0],false);
}

start().catch(()=>{
  $('atlas-state').textContent=t('フローマップを読み込めませんでした。','The flow map could not be loaded.');
});
