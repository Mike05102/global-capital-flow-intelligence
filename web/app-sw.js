/* Cache only the offline notice. Financial responses use the live network. */
const cacheName = `gcfi-offline-v1-${self.registration.scope}`;
const offline = new URL('offline.html',self.registration.scope).href;
self.addEventListener('install', event => {
  event.waitUntil(caches.open(cacheName).then(cache=>cache.add(new Request(offline,{cache:'reload'}))).then(()=>self.skipWaiting()));
});
self.addEventListener('activate', event => {
  event.waitUntil(self.clients.claim());
});
self.addEventListener('fetch', event => {
  if (event.request.mode!=='navigate' || !event.request.url.startsWith(self.registration.scope)) return;
  event.respondWith(fetch(event.request).catch(()=>caches.match(offline)));
});
