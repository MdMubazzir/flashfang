{% load static %}// Service worker: offline app shell + network-first pages
const VERSION = 'fc-v2';
const SHELL = [
  '{% static "cards/app.css" %}',
  '{% static "cards/app.js" %}',
  '{% static "cards/revise.js" %}',
  '{% static "cards/icons/icon-192.png" %}',
  '{% static "cards/icons/icon-512.png" %}',
];
const STATIC_PREFIX = '{% get_static_prefix %}';

// Shown from the phone while the Render server is waking up
const SPLASH = `<!doctype html><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>FlashFang</title>
<style>
body{margin:0;height:100vh;display:flex;flex-direction:column;align-items:center;justify-content:center;background:#141a2e;color:#fff;font-family:system-ui,sans-serif}
.spin{width:44px;height:44px;margin:24px;border:4px solid #fff3;border-top-color:#fff;border-radius:50%;animation:s 1s linear infinite}
@keyframes s{to{transform:rotate(360deg)}}
</style>
<h1>FlashFang</h1><div class="spin"></div><p>Getting your cards ready…</p>
<script>
async function check() {
  try {
    const r = await fetch('/health/', { cache: 'no-store' });
    if ((await r.text()) === 'flashfang-ok') return location.reload();
  } catch (e) {
    if (!navigator.onLine) return location.reload();
  }
  setTimeout(check, 3000);
}
check();
</scr` + `ipt>`;

// false = server is still waking. Throws if there is no network (offline cache takes over).
async function serverAwake() {
  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), 2500);
  try {
    const r = await fetch('/health/', { cache: 'no-store', signal: ctrl.signal });
    return (await r.text()) === 'flashfang-ok';
  } catch (err) {
    if (err.name === 'AbortError') return false;
    throw err;
  } finally {
    clearTimeout(timer);
  }
}

self.addEventListener('install', (e) => {
  e.waitUntil(caches.open(VERSION).then((c) => Promise.allSettled(SHELL.map((u) => c.add(u)))));
  self.skipWaiting();
});

self.addEventListener('activate', (e) => {
  e.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys.filter((k) => k !== VERSION).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener('fetch', (e) => {
  const req = e.request;
  const url = new URL(req.url);
  if (req.method !== 'GET' || url.origin !== location.origin) return;
  // API calls are handled by the page (it keeps its own offline copy); admin is never cached
  if (url.pathname.startsWith('/api/') || url.pathname.startsWith('/admin/') || url.pathname === '/health/') return;

  if (url.pathname.startsWith(STATIC_PREFIX)) {
    e.respondWith(caches.match(req).then((hit) => hit || fetch(req).then((res) => {
      if (res.ok) { const copy = res.clone(); caches.open(VERSION).then((c) => c.put(req, copy)); }
      return res;
    })));
    return;
  }

  const load = async () => {
    if (req.mode === 'navigate' && !(await serverAwake())) {
      return new Response(SPLASH, { headers: { 'Content-Type': 'text/html; charset=utf-8' } });
    }
    return fetch(req);
  };

  e.respondWith(
    load().then((res) => {
      if (res.ok && !res.redirected && !(req.mode === 'navigate' && res.url === '')) { const copy = res.clone(); caches.open(VERSION).then((c) => c.put(req, copy)); }
      return res;
    }).catch(async () =>
      (await caches.match(req, { ignoreSearch: req.mode === 'navigate' && url.pathname === '/revise/' })) ||
      (req.mode === 'navigate' && await caches.match('/')) ||
      new Response('You are offline and this page has not been opened before.', {
        status: 503, headers: { 'Content-Type': 'text/plain; charset=utf-8' },
      })
    )
  );
});