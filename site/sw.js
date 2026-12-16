/* ==========================================================================
   CrawlBand Offline PWA Service Worker (site/sw.js)
   Precaches the complete client-side WebAssembly engine + play workstation
   so CrawlBand & all 8 Sprints run 100% offline on phone, tablet & desktop.
   ========================================================================== */

'use strict';

const ASSET_VER = '1.4.0';
const CACHE_NAME = 'crawlband-pwa-v' + ASSET_VER + '-r3';

const PRECACHE_URLS = [
  '/play',
  '/play.html',
  '/manifest.webmanifest',
  '/css/crawlband.css?v=' + ASSET_VER,
  '/js/analytics.js?v=' + ASSET_VER,
  '/js/audio.js?v=' + ASSET_VER,
  '/js/play.js?v=' + ASSET_VER,
  '/wasm/crawlband.js?v=' + ASSET_VER,
  '/wasm/crawlband.wasm?v=' + ASSET_VER,
  '/wasm/crawlband.data?v=' + ASSET_VER,
  '/data/sprints.json?v=' + ASSET_VER,
  '/assets/crawlband.svg',
  '/assets/icons/icon-192.png'
];

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) =>
      Promise.all(
        PRECACHE_URLS.map((url) =>
          cache.add(new Request(url, { cache: 'reload' })).catch((err) => {
            // Do not fail install if an optional route alias (e.g. /play on local http.server) 404s
            if (url === '/play' || url === '/play.html') return null;
            throw err;
          })
        )
      )
    ).then(() => self.skipWaiting())
  );
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(
        keys
          .filter((k) => k.startsWith('crawlband-pwa-') && k !== CACHE_NAME)
          .map((k) => caches.delete(k))
      )
    ).then(() => self.clients.claim())
  );
});

self.addEventListener('fetch', (event) => {
  const req = event.request;
  if (req.method !== 'GET') return;

  const url = new URL(req.url);
  if (url.origin !== self.location.origin) return;
  if (url.pathname.startsWith('/api/')) return;

  // Navigation requests (/play?sprint=..., /index.html, etc.):
  // network-first when online so fresh deploys load immediately, falling back to cache offline.
  if (req.mode === 'navigate') {
    event.respondWith(
      fetch(req)
        .then((res) => {
          if (res && res.ok) {
            const copy = res.clone();
            caches.open(CACHE_NAME).then((c) => c.put(req, copy)).catch(() => {});
          }
          return res;
        })
        .catch(() =>
          caches.match(req).then((hit) => {
            if (hit) return hit;
            if (url.pathname === '/play' || url.pathname === '/play.html') {
              return caches.match('/play').then((p) => p || caches.match('/play.html'));
            }
            return caches.match('/index.html');
          })
        )
    );
    return;
  }

  // Versioned WASM / JS / CSS / JSON / Icon assets: cache-first, updating cache on miss.
  event.respondWith(
    caches.match(req).then((cached) => {
      if (cached) return cached;
      return fetch(req).then((res) => {
        if (res && res.ok) {
          const copy = res.clone();
          caches.open(CACHE_NAME).then((c) => c.put(req, copy)).catch(() => {});
        }
        return res;
      });
    })
  );
});
