/* 오프라인에서도 앱이 열리게: 항상 새 파일을 먼저 받고, 인터넷이 없을 때만 저장해 둔 파일을 씀.
   인터넷이 아주 느리면(4초 넘게 답이 없으면) 저장해 둔 파일로 먼저 열고, 새 파일은 받아 두었다가 다음에 씀.
   가족 일정·날씨 같은 다른 주소의 데이터는 저장하지 않음 */
const CACHE = "family-calendar-v10";
const SLOW_MS = 4000;
self.addEventListener("install", e => { e.waitUntil(caches.open(CACHE).then(c => c.addAll(["./index.html", "./planner.html", "./manifest.webmanifest", "./assets/icon-192.png"])).then(() => self.skipWaiting())); });
self.addEventListener("activate", e => { e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k.startsWith("family-calendar-") && k !== CACHE).map(k => caches.delete(k)))).then(() => self.clients.claim())); });
self.addEventListener("fetch", e => {
  const u = new URL(e.request.url);
  if(e.request.method !== "GET" || u.origin !== location.origin || !/(\/|\.(html|js|webmanifest|png|jpg))$/.test(u.pathname)) return;
  const net = fetch(e.request, {cache:"no-cache"});
  const saved = net.then(r => { if(r.ok){ const c = r.clone(); return caches.open(CACHE).then(k => k.put(e.request, c)); } }).catch(() => {});
  e.waitUntil(saved);   // 저장해 둔 파일로 먼저 열어도 새 파일 저장은 끝까지 함
  const fallback = () => caches.match(e.request, {ignoreSearch:true}).then(r => r || (e.request.mode === "navigate" ? caches.match("./index.html") : null));
  e.respondWith(new Promise(resolve => {
    let done = false; const finish = r => { if(!done && r){ done = true; resolve(r); } };
    const timer = setTimeout(() => fallback().then(finish), SLOW_MS);
    net.then(r => { clearTimeout(timer); if(r.status < 500) finish(r); else fallback().then(c => finish(c || r)); })   // 서버 고장(5xx)이면 저장해 둔 파일
      .catch(() => { clearTimeout(timer); fallback().then(r => { finish(r); if(!done){ done = true; resolve(Response.error()); } }); });
  }));
});
self.addEventListener("notificationclick", e => { e.notification.close(); e.waitUntil(self.clients.matchAll({type:"window"}).then(l => l.length ? l[0].focus() : self.clients.openWindow("./index.html#home"))); });
