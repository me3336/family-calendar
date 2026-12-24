/* 오프라인에서도 앱이 열리게: 항상 새 파일을 먼저 받고, 인터넷이 없을 때만 저장해 둔 파일을 씀.
   가족 일정·날씨 같은 다른 주소의 데이터는 저장하지 않음 */
const CACHE = "family-calendar-v7";
self.addEventListener("install", e => { e.waitUntil(caches.open(CACHE).then(c => c.addAll(["./index.html", "./planner.html", "./manifest.webmanifest", "./assets/icon-192.png"])).then(() => self.skipWaiting())); });
self.addEventListener("activate", e => { e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k.startsWith("family-calendar-") && k !== CACHE).map(k => caches.delete(k)))).then(() => self.clients.claim())); });
self.addEventListener("fetch", e => {
  const u = new URL(e.request.url);
  if(e.request.method !== "GET" || u.origin !== location.origin || !/(\/|\.(html|js|webmanifest|png|jpg))$/.test(u.pathname)) return;
  e.respondWith(fetch(e.request, {cache:"no-cache"}).then(r => { if(r.ok){ const c = r.clone(); e.waitUntil(caches.open(CACHE).then(k => k.put(e.request, c))); } return r; })
    .catch(() => caches.match(e.request, {ignoreSearch:true}).then(r => r || (e.request.mode === "navigate" ? caches.match("./index.html") : Response.error()))));
});
self.addEventListener("notificationclick", e => { e.notification.close(); e.waitUntil(self.clients.matchAll({type:"window"}).then(l => l.length ? l[0].focus() : self.clients.openWindow("./index.html#home"))); });
