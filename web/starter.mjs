import {money} from './etf-overview.mjs';

const $ = (id) => document.getElementById(id);
const number = new Intl.NumberFormat('ja-JP', {maximumFractionDigits:1});
const clock = new Intl.DateTimeFormat('ja-JP', {dateStyle:'medium',timeStyle:'short',timeZone:'Asia/Tokyo'});
const dims = {'地域':'region_ja','産業':'sector_ja','投資テーマ':'segment_ja','資産':'asset_ja'};
const cacheKey='gcfi-starter-preferences-v1';
let saved={funds:[],themes:[]};
let observations;
try {
  const previous=JSON.parse(localStorage.getItem(cacheKey));
  if (Array.isArray(previous?.funds) && Array.isArray(previous?.themes)) saved=previous;
} catch { /* The page also works with storage disabled. */ }

function el(tag,value,style) {
  const node=document.createElement(tag);
  if(value!=null) node.textContent=value;
  if(style) node.className=style;
  return node;
}
function button(text,action) {
  const node=el('button',text,'table-link');
  node.type='button';
  node.addEventListener('click',action);
  return node;
}
const tone=(n) => n>0 ? 'positive' : n<0 ? 'negative' : '';
const timestamp=(n) => n && Number.isFinite(Date.parse(n)) ? clock.format(new Date(n))+' JST' : '未確認';
function setMode(value) {
  $('mode-simple').setAttribute('aria-pressed',String(!value));
  $('mode-detailed').setAttribute('aria-pressed',String(value));
  document.body.classList.toggle('flow-detailed',value);
  $('detail-analysis').open=value;
}
const activate=(detail) => document.dispatchEvent(new CustomEvent('gcfi:starter-select',{detail}));
function renderSaved() {
  const rows=[];
  for (const [type,list] of Object.entries(saved)) {
    for (const item of list) {
      const row=el('div',null,'starter-list-item');
      const open=button(item.label,() => type==='funds' ? activate({fund:item.code}) : activate({key:'segment_ja',name:item.code}));
      const remove=button('解除',() => toggleSaved(type,item.code,item.label));
      remove.setAttribute('aria-label',item.label+'の登録を解除');
      row.append(open,remove);
      const fund=observations?.watch?.funds[item.code];
      const theme=observations?.watch?.themes[item.code];
      const span=type==='funds' ? fund : theme && [theme.current,theme.previous];
      if(span) row.append(el('small',`${observations.date} 今回 ${money(span[0])} · 前回 ${money(span[1])}`,'note'));
      else if(observations) row.append(el('small','前回と比較できる観測がありません。','note'));
      rows.push(row);
    }
  }
  $('starter-bookmarks').replaceChildren(...(rows.length ? rows : [el('p','まだ登録がありません。ファンドの時系列からも登録できます。','note')]));
}
export function isFavorite(code) {
  return saved.funds.some((item) => item.code===code);
}
export function toggleSaved(type,code,label) {
  if (!code || !label) return;
  const list=saved[type];
  const index=list.findIndex((item) => item.code===code);
  if(index===-1 && list.length>=50) {
    $('starter-storage').textContent='50件登録済みです。追加するには登録を1件解除してください。';
    return;
  }
  if(index===-1) list.push({code,label});
  else list.splice(index,1);
  try {
    localStorage.setItem(cacheKey,JSON.stringify(saved));
    $('starter-storage').textContent='このブラウザに保存しました。';
  } catch {
    $('starter-storage').textContent='このブラウザでは保存できないため、ページを開いている間だけ保持します。';
  }
  renderSaved();
  document.dispatchEvent(new Event('gcfi:bookmarks-changed'));
}
export function supplyThemes(themes) {
  const options=[...new Set(themes.filter(Boolean))].sort((a,b) => a.localeCompare(b,'ja'));
  $('starter-theme').replaceChildren(...options.map((name) => el('option',name)));
  $('starter-save-theme').disabled=options.length===0;
}
function article(title) {
  const box=el('article',null,'starter-card');
  box.append(el('h3',title));
  return box;
}
function show(payload) {
  observations=payload;
  renderSaved();
  const {date,count,net,leaders,fund_leaders,comparison,unusual}=payload;
  const archived=!payload.latest_available;
  const header=$('starter-time');
  const status=archived ? '取得障害のため保存済みデータを表示' : '提供元で確認できた観測';
  const daysOld=Math.max(0,Math.floor((Date.now()-Date.parse(date))/86400000));
  header.classList.toggle('warning',archived);
  header.textContent=`${status} · 観測日 ${date}（米国市場）${daysOld>=2 ? ` · 対象日から${daysOld}暦日経過` : ''} · 米国上場ETF ${number.format(count)}本の推定値`;
  const context=el('details');
  context.className='starter-timing';
  context.append(el('summary','公表・取得・最終更新の時刻'),el('p',`公表 ${timestamp(payload.published_at)} · 取得 ${timestamp(payload.retrieved_at)} · 最終照合 ${timestamp(payload.checked_at)} · ページ更新 ${timestamp(payload.built_at)}`,'note'));
  $('starter-funds').after(context);
  const lead=article('全体の動き');
  lead.append(el('strong',money(net),tone(net)),el('p',net>0 ? '流入が流出を上回りました。' : net<0 ? '流出が流入を上回りました。' : '流入と流出は同額でした。'));
  const assets=payload.assets;
  if(assets) lead.append(el('p',`ファンド規模の概算は同日の${number.format(assets.same_day)}本。別日参考値は${number.format(assets.previous_only)}本。${assets.wide_interval_only ? `丸めによる幅のみ ${number.format(assets.wide_interval_only)}本。` : ''}`,'note'));
  const cards=[lead];
  for (const [side,title] of [['in','資金が集まった先'],['out','資金が離れた先']]) {
    const box=article(title);
    for (const [category,key] of Object.entries(dims)) {
      const row=leaders[category]?.[side];
      if (!row) continue;
      const line=el('p',null,'starter-leader');
      line.append(el('small',category),button(row.name,() => activate({key,name:row.name})),el('strong',money(row.net),tone(row.net)));
      box.append(line);
    }
    if(box.children.length===1) box.append(el('p','該当する資金移動はありません。'));
    cards.push(box);
  }
  $('starter-headlines').replaceChildren(...cards);
  $('starter-funds').replaceChildren(...[['in','純流入が最大'],['out','純流出が最大']].map(([side,title]) => {
    const fund=fund_leaders[side];
    const card=article(title);
    if(fund) card.append(el('strong',money(fund.value),tone(fund.value)),button(fund.name,() => activate({fund:fund.code})));
    else card.append(el('small','該当するファンドはありません。'));
    return card;
  }));
  $('starter-ranks').replaceChildren(...[['in','推定流入 TOP5'],['out','推定流出 TOP5']].map(([side,title]) => {
    const box=article(title);
    const ranked=payload.fund_ranks?.[side] ?? [];
    for(const fund of ranked) {
      const line=el('div',null,'starter-rank-row');
      line.append(button(fund.name,() => activate({fund:fund.code})),el('strong',money(fund.value),tone(fund.value)));
      box.append(line);
    }
    if(!ranked.length) box.append(el('p','該当する観測はありません。','note'));
    return box;
  }));
  const move=payload.movement;
  if(move) {
    $('starter-movement-date').textContent=move.date ? `${move.date} と ${date} の両方で推定できたファンドを比較。` : '前回の観測は未確認。';
    const choices=[
      ['流入方向に最も動いた産業',move.sector_in,'sector_ja'],
      ['流出方向に最も動いた産業',move.sector_out,'sector_ja'],
      ['流入増加が最大の投資テーマ',move.theme,'segment_ja'],
    ];
    $('starter-rotation').replaceChildren(...choices.map(([title,row,key]) => {
      const box=article(title);
      if(row) box.append(button(row.name,() => activate({key,name:row.name})),el('p',`${money(row.previous)} → ${money(row.current)}`),
        el('strong',`前回比 ${money(row.change)}`,tone(row.change)),el('p',`比較できた ${number.format(row.count)} 本`,'note'));
      else box.append(el('p','該当する観測はありません。','note'));
      return box;
    }));
    $('starter-reversal-list').replaceChildren(...(move.reverse.length ? move.reverse.map((row) => {
      const line=el('div',null,'starter-list-item');
      line.append(button(row.name,() => activate({fund:row.code})),el('span',`${money(row.previous)} → ${money(row.current)}`,tone(row.current)));
      return line;
    }) : [el('p','両日で符号が逆のファンドは確認できませんでした。','note')]));
  }
  $('starter-changes').replaceChildren(...comparison.map(({label,date,change,sample,past,current}) => {
    const box=article(label);
    if(!sample) {
      box.append(el('p','比較できる観測がありません。'));
      return box;
    }
    const guide=change>0 ? '流入方向に変化' : change<0 ? '流出方向に変化' : '差なし';
    box.append(el('strong',money(change),tone(change)),el('p',guide),el('p',`${money(past)} → ${money(current)}`,'note'),
      el('small',`${date} · 共通${number.format(sample)}本`));
    return box;
  }));
  $('starter-anomalies').replaceChildren(...(unusual.length ? unusual.map(({code,name,flow,typical,multiple,sector}) => {
    const line=el('div',null,'starter-list-item');
    line.append(button(name,() => activate({fund:code})),el('span',`${sector ?? '産業未確認'} · 今回 ${money(flow)} · 通常の ${number.format(multiple)}倍（通常 ${money(typical,false)}）`,tone(flow)));
    return line;
  }) : [el('p','比較条件を満たす大きな動きは確認できませんでした。','note')]));
  const example=payload.period_example;
  if(example) {
    const spot=$('starter-horizon');
    spot.hidden=false;
    const values=['1','4','13'].map((weeks) => {
      const value=example.values[weeks];
      const item=el('span');
      item.append(el('small',`${weeks}週間`),el('strong',money(value),tone(value)));
      return item;
    });
    const line=el('div',null,'starter-horizon-values');
    line.append(...values);
    spot.replaceChildren(el('h3','期間によって資金の向きが変わった例'),
      button(example.name,() => activate({fund:example.ticker})),line);
  }
}

$('mode-simple').addEventListener('click',() => setMode(false));
$('mode-detailed').addEventListener('click',() => {setMode(true); $('detail-analysis').scrollIntoView();});
$('detail-analysis').addEventListener('toggle',() => {
  const open=$('detail-analysis').open;
  $('mode-simple').setAttribute('aria-pressed',String(!open));
  $('mode-detailed').setAttribute('aria-pressed',String(open));
  document.body.classList.toggle('flow-detailed',open);
});
$('starter-save-theme').addEventListener('click',() => {
  const theme=$('starter-theme').value;
  if(!saved.themes.some(({code}) => code===theme)) toggleSaved('themes',theme,`${theme}（投資テーマ）`);
});
renderSaved();

fetch('./market-start.json',{cache:'no-cache'}).then((response) => {
  if(!response.ok) throw new Error('Market briefing unavailable');
  return response.json();
}).then((payload) => {
  if(!payload?.date) throw new Error('No usable market observation');
  show(payload);
}).catch(() => { $('starter-time').textContent='概要を取得できません。下のマップで収録済みのデータを確認できます。'; });
