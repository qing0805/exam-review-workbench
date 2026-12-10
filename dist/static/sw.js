/* 清的期末复习工作台 - Service Worker（离线可用 + 可安装到桌面） */
const SC = '5MCIOOJZOB';
const CACHE = 'qing-fx-v38';
const ASSETS = [
  './?sharecode='+SC, './index.html?sharecode='+SC,
  './manifest.json?sharecode='+SC,
  './icon-180.png?sharecode='+SC,
  './icon-192.png?sharecode='+SC,
  './icon-512.png?sharecode='+SC
];

self.addEventListener('install', e => {
  self.skipWaiting();
  e.waitUntil(caches.open(CACHE).then(c => c.addAll(ASSETS).catch(()=>{})));
});

self.addEventListener('activate', e => {
  e.waitUntil(caches.keys().then(keys =>
    Promise.all(keys.filter(k => k !== CACHE).map(k => caches.delete(k)))
  ).then(()=>self.clients.claim()));
});

// 网络优先，失败回退缓存（API 请求不缓存）
// 同源静态资源若没带 sharecode，自动补上，避免网关返回「链接不完整」
self.addEventListener('fetch', e => {
  const orig = e.request;
  if (orig.method !== 'GET') return;
  const url = new URL(orig.url);
  if (url.pathname.indexOf('/api/') === 0) return;
  let req = orig;
  if (url.origin === self.location.origin && !url.searchParams.has('sharecode') && orig.mode !== 'navigate') {
    url.searchParams.set('sharecode', SC);
    try {
      req = new Request(url.toString(), {
        method: 'GET', headers: orig.headers, credentials: orig.credentials,
        cache: orig.cache, redirect: orig.redirect
      });
    } catch (err) { req = orig; }
  }
  e.respondWith(
    fetch(req).then(res => {
      const copy = res.clone();
      caches.open(CACHE).then(c => c.put(req, copy)).catch(()=>{});
      return res;
    }).catch(async () =>
      (await caches.match(req)) ||
      (await caches.match('./?sharecode='+SC)) ||
      (await caches.match('./index.html?sharecode='+SC))
    )
  );
});
