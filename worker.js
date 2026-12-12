/* ==========================================================================
   CrawlBand First-Party Cloudflare Worker (worker.js)
   - Privacy-respecting, cookie-less event ingestion -> Workers Analytics Engine
   - Same-origin 10s edge-cached proxy for frogcrawl.crawlband.org live games
   - Unified Hall of Fame & Morgue API (/api/ladder, /api/morgues, /api/morgues/submit)
     with optional Cloudflare D1 (LADDER_DB) + R2 (MORGUES_BUCKET) persistence
     and zero-error graceful live-proxy fallback when unbound.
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
  'morgue_submit',
  'ladder_tab',
  'game_switch',
]);

const ALLOWED_DEVICES = new Set(['desktop', 'mobile', 'tablet']);
const ALLOWED_SURFACES = new Set(['browser', 'pwa']);
const MAX_BODY_BYTES = 2048;
const MAX_MORGUE_BYTES = 131072; // 128 KiB cap for dump submissions

const FROGCRAWL_LIVE_UPSTREAM = 'https://frogcrawl.crawlband.org/api/live-games.json';
const FROGCRAWL_MORGUES_BASE = 'https://frogcrawl.crawlband.org/morgues/';
const SAFE_MORGUE_PATH_RE = /^[A-Za-z0-9_./-]{1,160}\.txt$/;

const NO_STORE_HEADERS = {
  'Cache-Control': 'no-store',
  'X-Content-Type-Options': 'nosniff',
};

function noContent() {
  return new Response(null, { status: 204, headers: NO_STORE_HEADERS });
}

function jsonResponse(data, status = 200, extraHeaders = {}) {
  return new Response(JSON.stringify(data), {
    status,
    headers: {
      ...NO_STORE_HEADERS,
      'Content-Type': 'application/json; charset=utf-8',
      ...extraHeaders,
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

function cleanLabel(val, fallback = '', maxLen = 96) {
  if (typeof val !== 'string') return fallback;
  const cleaned = val.replace(/[\r\n\t]+/g, ' ').trim().slice(0, maxLen);
  return cleaned || fallback;
}

function cleanInt(val, fallback = 0, max = 2147483647) {
  const n = Number(val);
  if (!Number.isFinite(n)) return fallback;
  return Math.max(0, Math.min(max, Math.round(n)));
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

function hasD1(env) {
  return Boolean(env && env.LADDER_DB && typeof env.LADDER_DB.prepare === 'function');
}

function hasR2(env) {
  return Boolean(env && env.MORGUES_BUCKET && typeof env.MORGUES_BUCKET.get === 'function');
}

/* --------------------------------------------------------------------------
   Analytics Ingestion: POST /api/event
   -------------------------------------------------------------------------- */
async function handleEvent(request, env) {
  if (request.method !== 'POST') {
    return new Response('Method Not Allowed', { status: 405, headers: NO_STORE_HEADERS });
  }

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

/* --------------------------------------------------------------------------
   FrogCrawl Live WebTiles Feed: GET /api/frogcrawl/live (10s edge cache)
   -------------------------------------------------------------------------- */
async function fetchLiveGamesPayload() {
  let body = {
    status: 'offline',
    server: 'frogcrawl.crawlband.org',
    message: 'FrogCrawl WebTiles server is temporarily unreachable.',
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
    // Graceful offline fallback; never fail page rendering
  }
  return body;
}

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
      // fall through
    }
  }

  const body = await fetchLiveGamesPayload();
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

/* --------------------------------------------------------------------------
   Dump Parser (supports FrogCrawl/DCSS morgues AND CrawlBand character dumps)
   -------------------------------------------------------------------------- */
export function parseCharacterDump(text, hintGame) {
  const sample = String(text || '').slice(0, MAX_MORGUE_BYTES);
  const isFrog = hintGame === 'frogcrawl'
    || /FrogCrawl|Dungeon Crawl Stone Soup|Runes:\s*\d+\/|Turns:\s*\d+,\s*Time:/i.test(sample);
  const game = isFrog ? 'frogcrawl' : 'crawlband';

  const out = {
    game,
    version: '',
    world_preset: 'curated',
    mode: 'standard',
    sprint_name: '',
    player: 'Wanderer',
    species: '',
    background: '',
    personality: '',
    god: '',
    xl: 1,
    runes: 0,
    score: 0,
    turns: 0,
    duration_sec: 0,
    outcome: 'death',
    victory_tier: '',
    killer: '',
    branch: '',
    tainted: false,
    challenge: false,
  };

  // Detect Wizard / Explore / Overpowered-Modified / Sandbox taint across both games
  const isSandboxTainted = /\*WIZ\*|\*EXPLORE\*|Entered\s+(?:wizard|explore)\s+mode|\[\s*SANDBOX\b|Wizard\s+Mode\s*[:=]\s*ON|You\s+cheated\s+death/i.test(sample);
  const isModifiedTainted = /\*MOD\*|\[\s*MODIFIED\b|frog_mod_tier\s*[:=]\s*(?:modified_op|overpowered|sandbox|[23])\b/i.test(sample);
  const isChallengeTagged = /\[\s*CHALLENGE\b|frog_mod_tier\s*[:=]\s*(?:challenge|1)\b/i.test(sample);
  out.tainted = isSandboxTainted || isModifiedTainted;
  out.challenge = !out.tainted && isChallengeTagged;

  if (game === 'frogcrawl') {
    const verM = sample.match(/(?:FrogCrawl|Dungeon Crawl Stone Soup)[^\n]*version\s+([^\s(]+)/i);
    if (verM) out.version = cleanLabel(verM[1], '', 32);

    const scoreM = sample.match(/^(\d+)\s+([^\s(]+)\s+the\s+([^\n(]+?)\s*\(level\s+(\d+),\s*(-?\d+)\/\d+\s+HPs\)/im);
    if (scoreM) {
      out.score = cleanInt(scoreM[1]);
      out.player = cleanLabel(scoreM[2], 'Wanderer', 48);
      out.xl = cleanInt(scoreM[4], 1, 27);
    }

    const begM = sample.match(/Began as an?\s+([^\n]+?)\s+on\s+/i);
    if (begM) {
      const parts = begM[1].trim().split(/\s+/);
      if (parts.length >= 2) {
        out.background = cleanLabel(parts.slice(-1)[0], '', 48);
        out.species = cleanLabel(parts.slice(0, -1).join(' '), '', 48);
      } else {
        out.species = cleanLabel(begM[1], '', 48);
      }
    }

    const godM = sample.match(/Was (?:the Champion|a High Priest|a Believer|a Follower|an Initiate|a Worshipper|a Servant)\s+of\s+([^.\n]+)/i)
      || sample.match(/Worshipped\s+([^.\n]+)/i);
    if (godM) out.god = cleanLabel(godM[1], '', 48);

    const persM = sample.match(/Personality\s*[:=]\s*([A-Za-z-]+)/i);
    if (persM) out.personality = cleanLabel(persM[1], '', 32);

    const presetM = sample.match(/World(?:\s+Preset)?\s*[:=]\s*([A-Za-z_ -]+?)(?=\s*\||\s{2,}|[,;\n]|$)/i);
    if (presetM) out.world_preset = cleanToken(presetM[1].trim().replace(/\s+/g, '_'), 'curated', 24);

    const turnsM = sample.match(/Turns:\s*(\d+)/i) || sample.match(/\((\d+)\s+turns\)/i);
    if (turnsM) out.turns = cleanInt(turnsM[1]);

    const runesM = sample.match(/(\d+)\s+runes?\s+of\s+Zot/i) || sample.match(/Runes:\s*(\d+)\//i);
    if (runesM) out.runes = cleanInt(runesM[1], 0, 32);

    const placeM = sample.match(/on level\s+\d+\s+of\s+([^\n.(]+)/i) || sample.match(/in\s+(the\s+[A-Z][A-Za-z' -]+)/);
    if (placeM) out.branch = cleanLabel(placeM[1], '', 64);

    const sprintM = sample.match(/Sprint\s+[IVX]+:\s*"([^"]+)"/i);
    if (sprintM) {
      out.mode = 'sprint';
      out.sprint_name = cleanLabel(sprintM[1], '', 64);
    }

    if (/Chaos Ascended|Serpent Slayer/i.test(sample)) {
      out.outcome = 'win';
      out.mode = out.mode === 'sprint' ? 'sprint' : 'chaos';
      out.victory_tier = 'chaos_serpent_slayer';
    } else if (/Escaped with the Orb/i.test(sample)) {
      out.outcome = 'win';
      if (out.mode !== 'sprint') {
        out.mode = out.runes >= 15 ? 'extended' : 'standard';
      }
      out.victory_tier = out.runes >= 15 ? 'extended' : '3-rune';
    } else {
      const killM = sample.match(/(?:Slain|Killed|Blasted|Burned|Frozen|Poisoned|Smitten|Drained|Drowned|Succumbed)\s+by\s+([^\n(!]+)/i);
      if (killM) out.killer = cleanLabel(killM[1], '', 96);
    }
  } else {
    // CrawlBand / FrogComposband dump format
    const verM = sample.match(/\[CrawlBand\s+([^\]]+)\]/i);
    if (verM) out.version = cleanLabel(verM[1], 'v1.3.3', 32);

    const nameM = sample.match(/^\s*Name\s*:\s*([^\n]+)$/im);
    if (nameM) out.player = cleanLabel(nameM[1].split(/\s{2,}/)[0], 'Wanderer', 48);

    const raceM = sample.match(/^\s*Race\s*:\s*([^\n]+)$/im);
    if (raceM) out.species = cleanLabel(raceM[1].split(/\s{2,}/)[0], '', 48);

    const clsM = sample.match(/^\s*Class\s*:\s*([^\n]+)$/im);
    if (clsM) out.background = cleanLabel(clsM[1].split(/\s{2,}/)[0], '', 48);

    const persM = sample.match(/^\s*Personality\s*[:=]\s*([^\n]+)$/im);
    if (persM) out.personality = cleanLabel(persM[1].split(/\s{2,}/)[0], '', 32);

    const lvlM = sample.match(/\bLevel\s+(\d+)\b/i);
    if (lvlM) out.xl = cleanInt(lvlM[1], 1, 50);

    const turnM = sample.match(/Game\s+Turns\s+(\d+)/i) || sample.match(/Player\s+Turns\s+(\d+)/i);
    if (turnM) out.turns = cleanInt(turnM[1]);

    const scoreM = sample.match(/\bScore\s*[:=]?\s*(\d+)/i) || sample.match(/\bAU\s+(\d+)/i);
    if (scoreM) out.score = cleanInt(scoreM[1]);

    const sprintM = sample.match(/Sprint(?:\s+Mode)?:\s*([^\n]+)/i);
    if (sprintM) {
      out.mode = 'sprint';
      out.sprint_name = cleanLabel(sprintM[1], '', 64);
    }

    if (/You have won the game|Retired after winning|Chaos Winner|Serpent of Chaos.*defeated/i.test(sample)) {
      out.outcome = 'win';
      out.victory_tier = out.mode === 'sprint' ? 'sprint' : 'winner';
    } else {
      const killM = sample.match(/Killed by\s+([^\n.]+)/i) || sample.match(/Slain by\s+([^\n.]+)/i);
      if (killM) out.killer = cleanLabel(killM[1], '', 96);
    }
  }

  // Enforce strict sandbox/modified isolation: tainted runs NEVER enter standard rankings
  if (out.tainted) {
    out.mode = 'sandbox';
    if (out.outcome === 'win') {
      out.victory_tier = isSandboxTainted ? 'sandbox_win' : 'modified_win';
    }
  }

  return out;
}

/* --------------------------------------------------------------------------
   HMAC-SHA256 Signature Check for Verified FrogCrawl WebTiles Submissions
   -------------------------------------------------------------------------- */
async function verifyHmacSignature(secret, rawBody, headerVal) {
  if (!secret || !headerVal || typeof headerVal !== 'string') return false;
  const sigHex = headerVal.trim().toLowerCase().replace(/^sha256=/, '');
  if (!/^[0-9a-f]{64}$/.test(sigHex)) return false;

  const enc = new TextEncoder();
  const key = await crypto.subtle.importKey(
    'raw',
    enc.encode(secret),
    { name: 'HMAC', hash: 'SHA-256' },
    false,
    ['sign']
  );
  const macBuf = await crypto.subtle.sign('HMAC', key, enc.encode(rawBody));
  const expected = Array.from(new Uint8Array(macBuf))
    .map((b) => b.toString(16).padStart(2, '0'))
    .join('');

  if (expected.length !== sigHex.length) return false;
  let diff = 0;
  for (let i = 0; i < expected.length; i += 1) {
    diff |= expected.charCodeAt(i) ^ sigHex.charCodeAt(i);
  }
  return diff === 0;
}

/* --------------------------------------------------------------------------
   Unified Hall of Fame: GET /api/ladder
   -------------------------------------------------------------------------- */
async function handleLadder(request, env) {
  if (request.method !== 'GET' && request.method !== 'HEAD') {
    return new Response('Method Not Allowed', { status: 405, headers: NO_STORE_HEADERS });
  }

  const url = new URL(request.url);
  const game = cleanToken(url.searchParams.get('game'), 'frogcrawl', 16);
  const safeGame = game === 'crawlband' ? 'crawlband' : 'frogcrawl';
  const mode = cleanToken(url.searchParams.get('mode'), 'all', 16);
  const preset = cleanToken(url.searchParams.get('preset'), 'all', 24);
  const limit = Math.max(1, Math.min(100, cleanInt(url.searchParams.get('limit') || '50', 50, 100)));

  const d1Bound = hasD1(env);
  const r2Bound = hasR2(env);

  if (d1Bound) {
    try {
      const clauses = ['game = ?'];
      const binds = [safeGame];
      if (!mode || mode === 'all') {
        // Exclude modified/OP/sandbox/wizard runs from default standard Hall of Fame
        clauses.push("mode NOT IN ('sandbox', 'custom')");
      } else if (mode === 'sandbox' || mode === 'custom') {
        clauses.push("mode IN ('sandbox', 'custom')");
      } else {
        clauses.push('mode = ?');
        binds.push(mode);
      }
      if (safeGame === 'frogcrawl' && preset && preset !== 'all') {
        clauses.push('world_preset = ?');
        binds.push(preset);
      }
      binds.push(limit);

      const sql = `SELECT id, game, version, world_preset, mode, sprint_name, player,
        species, background, personality, god, xl, runes, score, turns, duration_sec,
        outcome, victory_tier, killer, branch, morgue_key, verified, created_at
        FROM runs
        WHERE ${clauses.join(' AND ')}
        ORDER BY CASE WHEN outcome = 'win' THEN 0 ELSE 1 END ASC, score DESC, turns ASC
        LIMIT ?`;
      const res = await env.LADDER_DB.prepare(sql).bind(...binds).all();
      const runs = Array.isArray(res && res.results) ? res.results : [];
      const live = safeGame === 'frogcrawl' ? await fetchLiveGamesPayload() : { status: 'local', games: [] };
      return jsonResponse(
        {
          ok: true,
          storage: 'd1',
          d1_bound: true,
          r2_bound: r2Bound,
          game: safeGame,
          mode,
          preset,
          runs,
          live_status: live.status,
          live_games: live.games || [],
        },
        200,
        { 'Cache-Control': 'public, max-age=15, stale-while-revalidate=30' }
      );
    } catch {
      // Fall through cleanly to graceful live-proxy mode
    }
  }

  const live = safeGame === 'frogcrawl' ? await fetchLiveGamesPayload() : { status: 'local', games: [] };
  return jsonResponse(
    {
      ok: true,
      storage: 'live-proxy',
      d1_bound: false,
      r2_bound: r2Bound,
      game: safeGame,
      mode,
      preset,
      runs: [],
      live_status: live.status,
      live_games: live.games || [],
      morgues_base: FROGCRAWL_MORGUES_BASE,
    },
    200,
    { 'Cache-Control': 'public, max-age=10, stale-while-revalidate=30' }
  );
}

/* --------------------------------------------------------------------------
   Morgue Archive & Same-Origin Proxy: GET /api/morgues
   -------------------------------------------------------------------------- */
async function handleMorgues(request, env) {
  if (request.method !== 'GET' && request.method !== 'HEAD') {
    return new Response('Method Not Allowed', { status: 405, headers: NO_STORE_HEADERS });
  }

  const url = new URL(request.url);
  const idParam = (url.searchParams.get('id') || '').trim();

  // Fetch a specific morgue text file (from R2 or safely proxied from frogcrawl.crawlband.org/morgues/)
  if (idParam) {
    const cleanKey = idParam.replace(/^\/+/, '');
    if (cleanKey.includes('..') || !SAFE_MORGUE_PATH_RE.test(cleanKey)) {
      return jsonResponse({ ok: false, error: 'invalid_morgue_id' }, 400);
    }

    if (hasR2(env)) {
      try {
        const obj = await env.MORGUES_BUCKET.get(cleanKey);
        if (obj) {
          const text = await obj.text();
          return jsonResponse(
            { ok: true, source: 'r2', id: cleanKey, parsed: parseCharacterDump(text), text },
            200,
            { 'Cache-Control': 'public, max-age=300' }
          );
        }
      } catch {
        // Fall through to live upstream check
      }
    }

    // Safe proxy from frogcrawl.crawlband.org/morgues/<cleanKey>
    try {
      const controller = new AbortController();
      const timer = setTimeout(() => controller.abort(), 3500);
      const upstream = await fetch(FROGCRAWL_MORGUES_BASE + cleanKey, {
        method: 'GET',
        headers: { Accept: 'text/plain' },
        signal: controller.signal,
      });
      clearTimeout(timer);

      if (upstream && upstream.ok) {
        const text = (await upstream.text()).slice(0, MAX_MORGUE_BYTES);
        return jsonResponse(
          { ok: true, source: 'frogcrawl-live', id: cleanKey, parsed: parseCharacterDump(text, 'frogcrawl'), text },
          200,
          { 'Cache-Control': 'public, max-age=300' }
        );
      }
    } catch {
      // Upstream unreachable or not found
    }

    return jsonResponse({ ok: false, error: 'morgue_not_found', id: cleanKey }, 404);
  }

  // List recent morgues
  const game = cleanToken(url.searchParams.get('game'), 'all', 16);
  const limit = Math.max(1, Math.min(50, cleanInt(url.searchParams.get('limit') || '25', 25, 50)));

  if (hasD1(env)) {
    try {
      const where = (game === 'frogcrawl' || game === 'crawlband') ? 'WHERE game = ?' : '';
      const binds = (game === 'frogcrawl' || game === 'crawlband') ? [game, limit] : [limit];
      const sql = `SELECT id, game, version, mode, player, species, background, personality,
        god, xl, runes, score, turns, outcome, victory_tier, killer, branch, morgue_key, verified, created_at
        FROM runs ${where}
        ORDER BY created_at DESC LIMIT ?`;
      const res = await env.LADDER_DB.prepare(sql).bind(...binds).all();
      return jsonResponse({
        ok: true,
        storage: 'd1',
        d1_bound: true,
        r2_bound: hasR2(env),
        morgues: Array.isArray(res && res.results) ? res.results : [],
      });
    } catch {
      // Fall through cleanly
    }
  }

  const live = await fetchLiveGamesPayload();
  return jsonResponse(
    {
      ok: true,
      storage: 'live-proxy',
      d1_bound: false,
      r2_bound: hasR2(env),
      morgues: [],
      live_games: live.games || [],
      live_base: FROGCRAWL_MORGUES_BASE,
    },
    200,
    { 'Cache-Control': 'public, max-age=15, stale-while-revalidate=30' }
  );
}

/* --------------------------------------------------------------------------
   Morgue Submission: POST /api/morgues/submit
   - Verified HMAC path for FrogCrawl WebTiles pusher (verified = 1)
   - Opt-in CrawlBand dump submission path (verified = 0, Origin-checked)
   -------------------------------------------------------------------------- */
async function handleMorgueSubmit(request, env) {
  if (request.method !== 'POST') {
    return new Response('Method Not Allowed', { status: 405, headers: NO_STORE_HEADERS });
  }

  const contentLength = Number(request.headers.get('Content-Length') || '0');
  if (Number.isFinite(contentLength) && contentLength > MAX_MORGUE_BYTES + 4096) {
    return jsonResponse({ ok: false, error: 'payload_too_large' }, 413);
  }

  let rawBody;
  try {
    rawBody = await request.text();
  } catch {
    return jsonResponse({ ok: false, error: 'invalid_body' }, 400);
  }
  if (!rawBody || rawBody.length > MAX_MORGUE_BYTES + 4096) {
    return jsonResponse({ ok: false, error: 'payload_too_large' }, 413);
  }

  const sigHeader = request.headers.get('X-FrogCrawl-Signature');
  const isHmacValid = await verifyHmacSignature(env && env.FROGCRAWL_INGEST_SECRET, rawBody, sigHeader);

  if (!isHmacValid && !isAllowedOrigin(request)) {
    return jsonResponse({ ok: false, error: 'forbidden_origin' }, 403);
  }

  let payload;
  try {
    payload = JSON.parse(rawBody);
  } catch {
    return jsonResponse({ ok: false, error: 'invalid_json' }, 400);
  }

  const dumpText = typeof payload.text === 'string' ? payload.text : '';
  if (!dumpText.trim() || dumpText.length > MAX_MORGUE_BYTES) {
    return jsonResponse({ ok: false, error: 'empty_or_oversized_dump' }, 400);
  }

  const hintGame = cleanToken(payload.game, '', 16);
  const parsed = parseCharacterDump(dumpText, hintGame);

  // Allow HMAC-verified FrogCrawl pusher to provide authoritative structured fields
  if (isHmacValid && payload.meta && typeof payload.meta === 'object') {
    const m = payload.meta;
    if (m.player) parsed.player = cleanLabel(m.player, parsed.player, 48);
    if (m.species) parsed.species = cleanLabel(m.species, parsed.species, 48);
    if (m.background) parsed.background = cleanLabel(m.background, parsed.background, 48);
    if (m.personality) parsed.personality = cleanLabel(m.personality, parsed.personality, 32);
    if (m.world_preset) parsed.world_preset = cleanToken(m.world_preset, parsed.world_preset, 24);
    if (m.god) parsed.god = cleanLabel(m.god, parsed.god, 48);
    if (m.xl !== undefined) parsed.xl = cleanInt(m.xl, parsed.xl, 50);
    if (m.runes !== undefined) parsed.runes = cleanInt(m.runes, parsed.runes, 32);
    if (m.score !== undefined) parsed.score = cleanInt(m.score, parsed.score);
    if (m.turns !== undefined) parsed.turns = cleanInt(m.turns, parsed.turns);
    if (m.outcome) parsed.outcome = cleanToken(m.outcome, parsed.outcome, 16);
    if (m.victory_tier) parsed.victory_tier = cleanToken(m.victory_tier, parsed.victory_tier, 32);
    const metaTier = String(m.frog_mod_tier || '').toLowerCase();
    if (metaTier === 'modified_op' || metaTier === 'overpowered' || metaTier === 'sandbox' || metaTier === '2' || metaTier === '3') {
      parsed.tainted = true;
    }
  }

  if (parsed.tainted) {
    parsed.mode = 'sandbox';
  }

  const verified = isHmacValid ? 1 : 0;
  const runId = crypto.randomUUID();
  const safePlayerSlug = cleanToken(parsed.player, 'wanderer', 32).replace(/[^a-z0-9_-]/g, '');
  const morgueKey = `${parsed.game}/${safePlayerSlug}-${runId.slice(0, 8)}.txt`;

  let persisted = false;
  if (hasR2(env)) {
    try {
      await env.MORGUES_BUCKET.put(morgueKey, dumpText, {
        httpMetadata: { contentType: 'text/plain; charset=utf-8' },
      });
    } catch {
      // Non-fatal if R2 write transiently fails
    }
  }

  if (hasD1(env)) {
    try {
      await env.LADDER_DB.prepare(
        `INSERT INTO runs (
          id, game, version, world_preset, mode, sprint_name, player,
          species, background, personality, god, xl, runes, score, turns,
          duration_sec, outcome, victory_tier, killer, branch, morgue_key, verified
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)`
      )
        .bind(
          runId,
          parsed.game,
          parsed.version,
          parsed.world_preset,
          parsed.mode,
          parsed.sprint_name,
          parsed.player,
          parsed.species,
          parsed.background,
          parsed.personality,
          parsed.god,
          parsed.xl,
          parsed.runes,
          parsed.score,
          parsed.turns,
          parsed.duration_sec,
          parsed.outcome,
          parsed.victory_tier,
          parsed.killer,
          parsed.branch,
          morgueKey,
          verified
        )
        .run();
      persisted = true;
    } catch {
      persisted = false;
    }
  }

  return jsonResponse({
    ok: true,
    id: runId,
    morgue_key: morgueKey,
    verified: Boolean(verified),
    persisted,
    storage: persisted ? 'd1' : 'preview-local',
    parsed,
    message: persisted
      ? 'Run recorded to the Hall of Fame!'
      : 'Dump parsed & validated cleanly (local preview mode — bind LADDER_DB + MORGUES_BUCKET in wrangler.jsonc to persist to the shared ladder).',
  });
}

/* --------------------------------------------------------------------------
   Main Fetch Router
   -------------------------------------------------------------------------- */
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
      return jsonResponse(
        {
          ok: true,
          analytics: hasAnalytics,
          ladder_db: hasD1(env),
          morgues_bucket: hasR2(env),
        },
        200
      );
    }

    if (url.pathname === '/api/frogcrawl/live') {
      return handleFrogCrawlLive(request, ctx);
    }

    if (url.pathname === '/api/ladder') {
      return handleLadder(request, env);
    }

    if (url.pathname === '/api/morgues') {
      return handleMorgues(request, env);
    }

    if (url.pathname === '/api/morgues/submit') {
      return handleMorgueSubmit(request, env);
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
