const root = new URL('./',import.meta.url);
const japanese=document.documentElement.lang!=='en';
const t=(ja,en)=>japanese?ja:en;
const displayName=(row)=>japanese?row.name:(row.name_en||row.name);
const localKey='gcfi-discovery-watch-v1';
const existingKey='gcfi-starter-preferences-v1';
const tokenKey='gcfi-discovery-observed-v1';
const activityKey='gcfi-device-shares-v1';

function load(key,fallback) {
  try { return JSON.parse(localStorage.getItem(key)) ?? fallback; }
  catch { return fallback; }
}
function store(key,value) {
  try { localStorage.setItem(key,JSON.stringify(value)); return true; }
  catch { return false; }
}
const format = new Intl.NumberFormat(japanese?'ja-JP':'en-US',{maximumFractionDigits:2});
const money = (value) => Number.isFinite(value) ? `${value>0 ? '+' : ''}${format.format(value/1e6)} ${t('百万米ドル','million USD')}` : t('欠測','Unavailable');
const feedback = document.querySelector('[data-feedback]');
const watch = document.querySelector('[data-watch]');
const checkStatus = document.querySelector('[data-watch-status]');
const buttonStates = [...document.querySelectorAll('[data-save]')];
const savedIds = load(localKey,[]);
const ids = new Set(Array.isArray(savedIds) ? savedIds : []);
let catalog;
let busy = false;
let lastCheck = 0;

function element(tag,text) {
  const node=document.createElement(tag);
  if (text!=null) node.textContent=text;
  return node;
}
function announce(message) {
  if (feedback) feedback.textContent=message;
  else if (checkStatus) checkStatus.textContent=message;
}
function savedButton() {
  for (const button of buttonStates) {
    const saved=ids.has(button.dataset.save);
    button.setAttribute('aria-pressed',String(saved));
    button.textContent=saved ? t('お気に入りを解除','Remove from watchlist') : t('お気に入りに追加','Add to watchlist');
  }
}
function settings() {
  const existing=load(existingKey,{});
  const funds=new Set((existing.funds ?? []).map(item=>item.code));
  const themes=new Set((existing.themes ?? []).map(item=>item.code));
  return catalog.pages.filter(row=>ids.has(row.id) || funds.has(row.ticker) ||
    themes.has(row.name) || (row.id.startsWith('subsector/') && themes.has(row.classification)));
}
function render() {
  if (!watch) return;
  const selections=settings();
  const chosen=[];
  for (const item of selections) {
    const row=element('li');
    const link=element('a',displayName(item));
    link.href=new URL((japanese?'':'en/')+item.path,root);
    const latest=item.latest;
    const comparison=item.comparison;
    const note=element('p',`${latest.observed_on} · ${money(latest.usd)}${comparison.sample ? t(' · 前回差 ',' · Change ')+money(comparison.change_usd) : ''}`);
    note.className='note';
    row.append(link,note);
    if (['stale','unavailable','missing'].includes(item.source_state)) row.append(element('small',t('保存済みの観測','Archived observation')));
    if (ids.has(item.id)) {
      const remove=element('button',t('解除','Remove'));
      remove.type='button';
      remove.setAttribute('aria-label',t(item.name+'を解除','Remove '+displayName(item)));
      remove.onclick=()=>{ids.delete(item.id); store(localKey,[...ids]); render();};
      row.append(remove);
    }
    chosen.push(row);
  }
  watch.replaceChildren(...(chosen.length ? chosen : [element('li',t('お気に入りがありません。公開ページから追加できます。','Your watchlist is empty. Add items from the published reports.'))]));
}
function signature(item) {
  const current=item.latest;
  const archived=['stale','unavailable','missing'].includes(item.source_state);
  return [current.observed_on,current.usd,current.sample,item.comparison.change_usd,archived].join('|');
}
function changes() {
  const stored=load(tokenKey,{});
  const histories={};
  const selections=settings();
  const updated=[];
  for (const item of selections) {
    const mark=signature(item);
    if (stored[item.id] && stored[item.id]!==mark) updated.push(displayName(item));
    histories[item.id]=mark;
  }
  if (selections.length) store(tokenKey,histories);
  return updated;
}
function reportChanges(updated,manual) {
  if (updated.length && !watch) {
    const banner=element('p',t(`お気に入り ${updated.length}件に更新があります。 `,`${updated.length} watchlist items have updates. `));
    banner.className='distribution-alert';
    banner.setAttribute('role','status');
    const link=element('a',t('更新を見る','View updates'));
    link.href=new URL(japanese?'watch/':'en/watch/',root);
    banner.append(link);
    const old=document.querySelector('.distribution-alert');
    if (old) old.replaceWith(banner);
    else document.querySelector('main')?.prepend(banner);
  }
  if (checkStatus && (updated.length || manual || !checkStatus.textContent)) {
    checkStatus.textContent=updated.length ? t('更新あり　','Updates: ')+updated.slice(0,5).join(t('、',', ')) :
      t(`更新の照合済み · 米国ETFの観測日 ${catalog.observed_on}`,`Updates checked · U.S. ETF observation ${catalog.observed_on}`);
  }
}
async function refresh(manual=false) {
  if (busy || (!manual && Date.now()-lastCheck < 60_000)) return;
  if (!watch && !ids.size) {
    const prefs=load(existingKey,{});
    if (!prefs.funds?.length && !prefs.themes?.length) return;
  }
  busy=true;
  try {
    const response=await fetch(new URL('discovery.json',root),{cache:'no-cache'});
    if (!response.ok) throw Error('discovery index unavailable');
    catalog=await response.json();
    lastCheck=Date.now();
    render();
    reportChanges(changes(),manual);
  } catch {
    if (checkStatus) checkStatus.textContent=t('データを照合できませんでした。通信が戻ったら再試行できます。','Updates could not be checked. Try again when you are online.');
  } finally { busy=false; }
}
async function copy(value,input) {
  if (navigator.clipboard?.writeText) {
    try { await navigator.clipboard.writeText(value); return true; }
    catch { /* Select the content below for manual copying. */ }
  }
  if (input) {
    input.focus();
    input.select();
  }
  return false;
}
function activity(key) {
  const values=load(activityKey,{native:0,copiedLinks:0,intent:0});
  values[key]=(Number(values[key]) || 0)+1;
  store(activityKey,values);
  document.dispatchEvent(new CustomEvent('gcfi:share-action',{detail:key}));
}
for (const button of buttonStates) button.onclick=()=>{
  const id=button.dataset.save;
  if (!ids.has(id) && ids.size>=50) { announce(t('50件登録済みです。追加するには1件解除してください。','The watchlist holds 50 items. Remove one to add another.')); return; }
  if (ids.has(id)) ids.delete(id);
  else ids.add(id);
  const ok=store(localKey,[...ids]);
  savedButton();
  announce(ok ? (ids.has(id) ? t('この端末のお気に入りに追加しました。','Added to the watchlist on this device.') : t('お気に入りを解除しました。','Removed from the watchlist.')) :
    t('保存が使えないため、このページを開いている間だけ選択が有効です。','Storage is unavailable. Your choice lasts while this page is open.'));
  refresh(true);
};
for (const button of document.querySelectorAll('[data-copy]')) button.onclick=async()=>{
  const field=document.querySelector(button.dataset.copy);
  announce(await copy(field.value,field) ? t('コピーしました。','Copied.') : t('選択した部分をコピーしてください。','Copy the selected text.'));
};
for (const button of document.querySelectorAll('[data-share]')) button.onclick=async()=>{
  const url=button.dataset.share;
  if (navigator.share) {
    try { await navigator.share({title:button.dataset.title,url}); activity('native'); return; }
    catch(error) { if (error.name==='AbortError') return; }
  }
  if (await copy(url)) {
    activity('copiedLinks');
    announce(t('共有リンクをコピーしました。','Share link copied.'));
  } else if (feedback) {
    const field=element('input');
    field.type='url';
    field.readOnly=true;
    field.setAttribute('aria-label',t('共有リンク','Share link'));
    field.value=url;
    feedback.replaceChildren(document.createTextNode(t('リンクをコピーしてください。 ','Copy the link. ')),field);
    field.focus();
    field.select();
  }
};
for (const link of document.querySelectorAll('[data-intent="x"]')) link.addEventListener('click',()=>activity('intent'));
document.querySelector('[data-check]')?.addEventListener('click',()=>refresh(true));
savedButton();
refresh();
document.addEventListener('visibilitychange',()=>{if (!document.hidden) refresh();});
window.addEventListener('online',()=>refresh(true));
document.addEventListener('gcfi:bookmarks-changed',()=>refresh(true));
if (watch) setInterval(()=>{if (!document.hidden) refresh();},5*60_000);
if (document.body.dataset.distribution==='measurement') import('./measurement.mjs');
if (location.protocol==='https:' && 'serviceWorker' in navigator) {
  const registerOffline=()=>navigator.serviceWorker.getRegistration(root.href).then((registration)=>
    registration || navigator.serviceWorker.register(new URL('app-sw.js',root).href)
  ).catch(()=>{});
  if (document.readyState==='complete') registerOffline();
  else window.addEventListener('load',registerOffline,{once:true});
}
