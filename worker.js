/* ==========================================================================
   CrawlBand First-Party Cloudflare Worker (worker.js)
   Privacy-respecting, cookie-less event ingestion -> Workers Analytics Engine.
   Static routes are served directly from Cloudflare Edge Assets; only /api/*
   invokes this Worker (see wrangler.jsonc run_worker_first).
   ========================================================================== */

const ALLOWED_EVENTS = new Set([
  'pageview',
  'game_boot',
  'sprint_select',
  'download_click',
  'install_copy',
  'catalog_tab',
  'pwa_install',
  'save_export',
  'toggle_tiles',
  'toggle_audio',
  'toggle_juice',
  'combat_preview',
  'webtiles_launch',
  'spectate_click',
  'morgue_view',
  'ladder_tab',
  'game_switch',
]);

const ALLOWED_DEVICES = new Set(['desktop', 'mobile', 'tablet']);
const ALLOWED_SURFACES = new Set(['browser', 'pwa']);
const MAX_BODY_BYTES = 2048;

const NO_STORE_HEADERS = {
  'Cache-Control': 'no-store',
  'X-Content-Type-Options': 'nosniff',
};

function noContent() {
  return new Response(null, { status: 204, headers: NO_STORE_HEADERS });
}

function jsonResponse(data, status = 200) {
  return new Response(JSON.stringify(data), {
    status,
    headers: {
      ...NO_STORE_HEADERS,
      'Content-Type': 'application/json; charset=utf-8',
    },
  });
}

function isAllowedOrigin(request) {
  const fetchSite = (request.headers.get('Sec-Fetch-Site') || '').toLowerCase();
  if (fetchSite && fetchSite !== 'same-origin' && fetchSite !== 'none') {
    return false;
  }

  const origin = request.headers.get('Origin');
  if (!origin) return true;

  let originHost;
  let reqHost;
  try {
    originHost = new URL(origin).hostname.toLowerCase();
    reqHost = new URL(request.url).hostname.toLowerCase();
  } catch {
    return false;
  }

  if (originHost === reqHost) return true;
  if (originHost === 'crawlband.org' || originHost === 'www.crawlband.org') return true;
  if (originHost === 'frogcrawl.crawlband.org') return true;
  if (originHost === 'crawlband.mgarland.workers.dev') return true;
  if (originHost.endsWith('.crawlband.mgarland.workers.dev')) return true;
  return false;
}

function cleanToken(val, fallback, maxLen = 64) {
  if (typeof val !== 'string') return fallback;
  const cleaned = val
    .trim()
    .toLowerCase()
    .replace(/[^a-z0-9_/:.-]/g, '')
    .slice(0, maxLen);
  return cleaned || fallback;
}

function cleanRefHost(val) {
  if (typeof val !== 'string') return 'direct';
  let s = val.trim().toLowerCase();
  if (!s) return 'direct';
  if (s.includes('://')) {
    try {
      s = new URL(s).hostname.toLowerCase();
    } catch {
      return 'direct';
    }
  }
  s = s.split('/')[0].split('?')[0].split('#')[0];
  return cleanToken(s, 'direct', 64);
}

function cleanCountry(request) {
  const raw = request.cf && typeof request.cf.country === 'string' ? request.cf.country : '';
  const cc = raw.trim().toUpperCase().replace(/[^A-Z]/g, '').slice(0, 2);
  return cc.length === 2 ? cc : 'XX';
}

function cleanMetric(val) {
  if (typeof val !== 'number' || !Number.isFinite(val)) return 0;
  const n = Math.round(val);
  if (n < 0) return 0;
  if (n > 60000) return 60000;
  return n;
}

async function handleEvent(request, env) {
  if (request.method !== 'POST') {
    return new Response('Method Not Allowed', { status: 405, headers: NO_STORE_HEADERS });
  }

  // Respect Global Privacy Control and Do Not Track headers unconditionally
  if (request.headers.get('Sec-GPC') === '1' || request.headers.get('DNT') === '1') {
    return noContent();
  }

  if (!isAllowedOrigin(request)) {
    return noContent();
  }

  const contentLength = Number(request.headers.get('Content-Length') || '0');
  if (Number.isFinite(contentLength) && contentLength > MAX_BODY_BYTES) {
    return noContent();
  }

  let bodyText;
  try {
    bodyText = await request.text();
  } catch {
    return noContent();
  }
  if (!bodyText || bodyText.length > MAX_BODY_BYTES) {
    return noContent();
  }

  let payload;
  try {
    payload = JSON.parse(bodyText);
  } catch {
    return noContent();
  }
  if (!payload || typeof payload !== 'object' || Array.isArray(payload)) {
    return noContent();
  }

  const eventName = cleanToken(payload.e, '', 32);
  if (!ALLOWED_EVENTS.has(eventName)) {
    return noContent();
  }

  const path = cleanToken(payload.p, '/', 64);
  const detail = cleanToken(payload.d, '', 64);
  const refHost = cleanRefHost(payload.r);
  const devRaw = cleanToken(payload.dev, 'desktop', 16);
  const dev = ALLOWED_DEVICES.has(devRaw) ? devRaw : 'desktop';
  const surfRaw = cleanToken(payload.surf, 'browser', 16);
  const surf = ALLOWED_SURFACES.has(surfRaw) ? surfRaw : 'browser';
  const country = cleanCountry(request);
  const metric = cleanMetric(payload.v);

  if (env && env.ANALYTICS && typeof env.ANALYTICS.writeDataPoint === 'function') {
    try {
      env.ANALYTICS.writeDataPoint({
        indexes: [eventName],
        blobs: [eventName, path, detail, refHost, dev, surf, country],
        doubles: [1, metric],
      });
    } catch {
      // Never fail client requests if analytics write is transiently unavailable
    }
  }

  return noContent();
}

const FROGCRAWL_LIVE_UPSTREAM = 'https://frogcrawl.crawlband.org/api/live-games.json';

async function handleFrogCrawlLive(request, ctx) {
  if (request.method !== 'GET' && request.method !== 'HEAD') {
    return new Response('Method Not Allowed', { status: 405, headers: NO_STORE_HEADERS });
  }

  const cache = typeof caches !== 'undefined' && caches.default ? caches.default : null;
  const cacheKey = new Request('https://crawlband.org/api/frogcrawl/live', { method: 'GET' });
  if (cache) {
    try {
      const hit = await cache.match(cacheKey);
      if (hit) return hit;
    } catch {
      // fall through to upstream fetch
    }
  }

  let body = {
    status: 'offline',
    server: 'frogcrawl.crawlband.org',
    message: 'FrogCrawl WebTiles server is staging for v0.1 launch.',
    games: [],
  };

  try {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 2500);
    const upstream = await fetch(FROGCRAWL_LIVE_UPSTREAM, {
      method: 'GET',
      headers: { Accept: 'application/json' },
      signal: controller.signal,
    });
    clearTimeout(timer);

    if (upstream && upstream.ok) {
      const data = await upstream.json();
      const rawGames = Array.isArray(data) ? data : (Array.isArray(data && data.games) ? data.games : []);
      body = {
        status: 'online',
        server: 'frogcrawl.crawlband.org',
        games: rawGames.slice(0, 32),
      };
    }
  } catch {
    // Graceful offline/staging fallback; never fail page rendering
  }

  const response = new Response(JSON.stringify(body), {
    status: 200,
    headers: {
      'Content-Type': 'application/json; charset=utf-8',
      'Cache-Control': 'public, max-age=10, stale-while-revalidate=30',
      'X-Content-Type-Options': 'nosniff',
    },
  });

  if (cache && ctx && typeof ctx.waitUntil === 'function') {
    ctx.waitUntil(cache.put(cacheKey, response.clone()).catch(() => {}));
  }
  return response;
}

export default {
  async fetch(request, env, ctx) {
    const url = new URL(request.url);

    if (url.pathname === '/api/health') {
      if (request.method !== 'GET' && request.method !== 'HEAD') {
        return new Response('Method Not Allowed', { status: 405, headers: NO_STORE_HEADERS });
      }
      const hasAnalytics = Boolean(
        env && env.ANALYTICS && typeof env.ANALYTICS.writeDataPoint === 'function'
      );
      return jsonResponse({ ok: true, analytics: hasAnalytics }, 200);
    }

    if (url.pathname === '/api/frogcrawl/live') {
      return handleFrogCrawlLive(request, ctx);
    }

    if (url.pathname === '/api/event') {
      return handleEvent(request, env);
    }

    if (url.pathname.startsWith('/api/')) {
      return jsonResponse({ error: 'not_found' }, 404);
    }

    if (env && env.ASSETS && typeof env.ASSETS.fetch === 'function') {
      return env.ASSETS.fetch(request);
    }
    return new Response('Not Found', { status: 404, headers: NO_STORE_HEADERS });
  },
};
