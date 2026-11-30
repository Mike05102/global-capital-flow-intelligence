/* Loaded only into an approved commercial artifact. Consent is opt-in on each browser. */
const init = document.querySelector('script[data-analytics]');
const identity = init?.dataset.analytics;
const key='gcfi-analytics-consent-v1';
let consent;
try { consent=localStorage.getItem(key); } catch { /* Disabled storage means no persistent consent. */ }
const controls=document.createElement('details');
controls.className='distribution-privacy';
const title=document.createElement('summary');
title.textContent='アクセス計測設定';
const message=document.createElement('p');
message.textContent='許可すると Google Analytics が閲覧、流入元、再訪、共有操作を計測します。金融情報は設定にかかわらず閲覧できます。';
const allow=document.createElement('button');
allow.textContent='計測を許可';
const stop=document.createElement('button');
stop.textContent='許可しない';
controls.append(title,message,allow,stop);
document.body.append(controls);
let installed=false;
let config;
if (identity && /^G-[A-Z0-9]{6,14}$/.test(identity)) {
  const gaDisable='ga-disable-'+identity;
  function set(value) {
    consent=value;
    try { localStorage.setItem(key,value); } catch { /* Current page still honors the selection. */ }
    connect();
  }
  function connect() {
    const enabled=consent==='allow';
    window[gaDisable]=!enabled;
    allow.disabled=enabled;
    stop.disabled=consent==='stop';
    if (installed) {
      config('consent','update',{analytics_storage:enabled ? 'granted' : 'denied'});
      return;
    }
    if (!enabled) return;
    installed=true;
    window.dataLayer=window.dataLayer || [];
    config=function(){window.dataLayer.push(arguments);};
    config('consent','default',{analytics_storage:'granted',ad_storage:'denied',ad_user_data:'denied',ad_personalization:'denied'});
    config('js',new Date());
    config('config',identity,{allow_google_signals:false,allow_ad_personalization_signals:false});
    const script=document.createElement('script');
    script.async=true;
    script.src='https://www.googletagmanager.com/gtag/js?id='+identity;
    document.head.append(script);
  }
  allow.onclick=()=>set('allow');
  stop.onclick=()=>set('stop');
  document.addEventListener('gcfi:share-action',event=>{
    if (consent==='allow' && config) config('event','gcfi_share_action',{method:event.detail});
  });
  connect();
}
