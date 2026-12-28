{% load static %}// Service worker: offline app shell + network-first pages
const VERSION = 'fc-v1';
const SHELL = [
  '{% static "cards/app.css" %}',
  '{% static "cards/app.js" %}',
  '{% static "cards/revise.js" %}',
  '{% static "cards/icons/icon-192.png" %}',
  '{% static "cards/icons/icon-512.png" %}',
];
const STATIC_PREFIX = '{% get_static_prefix %}';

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
  if (url.pathname.startsWith('/api/') || url.pathname.startsWith('/admin/')) return;

  if (url.pathname.startsWith(STATIC_PREFIX)) {
    e.respondWith(caches.match(req).then((hit) => hit || fetch(req).then((res) => {
      if (res.ok) { const copy = res.clone(); caches.open(VERSION).then((c) => c.put(req, copy)); }
      return res;
    })));
    return;
  }

  e.respondWith(
    fetch(req).then((res) => {
      if (res.ok && !res.redirected) { const copy = res.clone(); caches.open(VERSION).then((c) => c.put(req, copy)); }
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
