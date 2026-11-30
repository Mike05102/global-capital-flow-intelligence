const metrics={
  google_impressions:['Google検索表示回数','回','Google Search Console','https://search.google.com/search-console'],
  google_clicks:['Google検索クリック','回','Google Search Console','https://search.google.com/search-console'],
  bing_impressions:['Bing検索表示回数','回','Bing Webmaster Tools','https://www.bing.com/webmasters/'],
  bing_clicks:['Bing検索クリック','回','Bing Webmaster Tools','https://www.bing.com/webmasters/'],
  organic_sessions:['検索経由のセッション','回','Google Analytics','https://analytics.google.com/'],
  views:['ページ閲覧数','回','Google Analytics','https://analytics.google.com/'],
  returning:['再訪ユーザーの割合','%','Google Analytics','https://analytics.google.com/'],
  referral_sessions:['外部サイトからのセッション','回','Google Analytics','https://analytics.google.com/'],
  share_actions:['共有操作','回','Google Analytics','https://analytics.google.com/'],
  ads_revenue:['広告収益（円）','円','Google AdSense','https://www.google.com/adsense/'],
  rakuten_revenue:['楽天の承認済み成果報酬（円）','円','楽天アフィリエイト','https://affiliate.rakuten.co.jp/'],
  broker_revenue:['証券会社の承認済み成果報酬（円）','円','契約先の管理画面'],
  sponsor_revenue:['スポンサー入金（円）','円','入金記録'],
};
const key='gcfi-measurement-v1';
const form=document.getElementById('measure-form');
const state=document.getElementById('measure-state');
let records={};
let counts=null;
try {
  records=JSON.parse(localStorage.getItem(key)) || {};
  counts=JSON.parse(localStorage.getItem('gcfi-device-shares-v1'));
} catch { /* Optional local settings. */ }
document.getElementById('measure-actions').textContent=counts ?
  `共有メニュー ${counts.native||0}回 · リンクのコピー ${counts.copiedLinks||0}回 · Xの投稿画面 ${counts.intent||0}回` :
  'この端末の記録はありません。';
for (const [metric,[label,unit,source,url]] of Object.entries(metrics)) {
  const tr=document.getElementById('measure-fields').insertRow();
  const heading=document.createElement('th');
  heading.scope='row';
  heading.textContent=label;
  tr.append(heading);
  const input=document.createElement('input');
  input.type='number';
  input.name=metric;
  input.min=0;
  input.step=unit==='%' ? '0.01' : '1';
  if (unit==='%') input.max=100;
  input.placeholder='未計測';
  input.setAttribute('aria-label',label);
  tr.insertCell().append(input);
  tr.lastChild.append(' '+unit);
  const provenance=tr.insertCell();
  if (url) {
    const anchor=document.createElement('a');
    anchor.href=url;
    anchor.textContent=source;
    provenance.append(anchor);
  } else provenance.textContent=source;
}
const period=()=>form.elements.from.value+'_'+form.elements.to.value;
function loadPeriod() {
  const entry=records[period()] ?? {};
  for (const name of Object.keys(metrics)) form.elements[name].value=entry[name] ?? '';
  state.textContent=Object.keys(entry).length ? '保存した実測値を表示しています。' : '未計測の期間です。';
}
const recent=Object.keys(records).sort().at(-1);
if (recent) [form.elements.from.value,form.elements.to.value]=recent.split('_');
form.elements.from.addEventListener('change',loadPeriod);
form.elements.to.addEventListener('change',loadPeriod);
form.addEventListener('submit',event=>{
  event.preventDefault();
  if (form.elements.from.value>form.elements.to.value) {state.textContent='開始日と終了日を確認してください。'; return;}
  const result={};
  for (const name of Object.keys(metrics)) {
    const field=form.elements[name];
    if (field.value!=='' && field.validity.valid && Number.isFinite(field.valueAsNumber)) result[name]=field.valueAsNumber;
  }
  if (Object.keys(result).length) records[period()]=result;
  else delete records[period()];
  try {localStorage.setItem(key,JSON.stringify(records)); loadPeriod();}
  catch {state.textContent='このブラウザーでは保存できませんでした。CSVで記録を取得できます。';}
});
document.getElementById('measure-export').addEventListener('click',()=>{
  const lines=['from,to,metric,value,unit,source'];
  for (const [range,stats] of Object.entries(records).sort()) {
    for (const [name,value] of Object.entries(stats)) {
      if (name in metrics && typeof value==='number' && Number.isFinite(value))
        lines.push([...range.split('_'),name,value,metrics[name][1],metrics[name][2]].join(','));
    }
  }
  if (lines.length===1) {state.textContent='CSVに出力できる記録はありません。'; return;}
  const a=document.createElement('a');
  const url=URL.createObjectURL(new Blob(['\ufeff'+lines.join('\r\n')+'\r\n'],{type:'text/csv;charset=utf-8'}));
  a.href=url;
  a.download='gcfi-measurement.csv';
  a.click();
  setTimeout(()=>URL.revokeObjectURL(url),1000);
});
loadPeriod();
