# CrawlBand First-Party Analytics (`crawlband.org`)

CrawlBand uses a **first-party Cloudflare Worker (`worker.js`) + Cloudflare Workers Analytics Engine** (`crawlband_events` dataset) for lightweight page, download, and browser-game telemetry — with **zero third-party scripts, zero cookies, zero IP storage, and zero impact on static asset latency**.

---

## Privacy Guarantees

- **Zero cookies, zero localStorage tracking IDs, zero fingerprinting:** Events are aggregate counters only; individual visitors are never linked across sessions.
- **Zero IP addresses stored:** Only Cloudflare's 2-letter country code (`request.cf.country`, e.g. `US`, `DE`, or `XX`) is recorded.
- **Zero player names, save filenames, or query strings:** Referrers are reduced strictly to hostname (`reddit.com`, `news.ycombinator.com`, or `direct`).
- **GPC & DNT honored automatically:** Both `site/js/analytics.js` (client) and `worker.js` (server) silently skip recording whenever `Sec-GPC: 1`, `DNT: 1`, `navigator.globalPrivacyControl`, or `navigator.doNotTrack === '1'` is set.
- **Strict CSP & Offline PWA safe:** All beacons go to first-party `POST /api/event` (`connect-src 'self'`), `site/sw.js` bypasses `/api/*`, and offline failures are silently ignored with zero console errors.
- **Zero static-file overhead:** `wrangler.jsonc` sets `"run_worker_first": ["/api/*"]`, so `/`, `/play`, `/wasm/*`, `/assets/*`, and `/data/*` remain 100% edge-served directly from Cloudflare Assets.

---

## Event Schema (`crawlband_events`)

Every `POST /api/event` writes a single Workers Analytics Engine data point:

| Field | Column | Meaning |
|---|---|---|
| `indexes[0]` | `index1` | Event name (`e`) for fast indexed filtering |
| `blobs[0]` | `blob1` | Event name (`pageview`, `game_boot`, `sprint_select`, `download_click`, `install_copy`, `catalog_tab`, `pwa_install`, `save_export`, `toggle_tiles`, `toggle_audio`, `toggle_juice`, `combat_preview`) |
| `blobs[1]` | `blob2` | Normalized page path (`/`, `/catalog`, `/guide`, `/changes`, `/play`) |
| `blobs[2]` | `blob3` | Event detail (e.g., `standard`, `pits`, `arch`, `macos`, `windows`, `races`, `tiles`, `ascii`, `on`, `off`) |
| `blobs[3]` | `blob4` | Referrer hostname only (`direct`, `reddit.com`, `github.com`, ...) |
| `blobs[4]` | `blob5` | Device class (`desktop`, `mobile`, `tablet`) |
| `blobs[5]` | `blob6` | Surface (`browser`, `pwa`) |
| `blobs[6]` | `blob7` | 2-letter country code from `request.cf.country` (`XX` if unknown) |
| `doubles[0]` | `double1` | Count weight (`1`) |
| `doubles[1]` | `double2` | Optional integer metric (`0..60000`, e.g. WASM boot duration in ms for `game_boot`) |

---

## Viewing Stats in the Cloudflare Dashboard

1. Open **Cloudflare Dashboard → Workers & Pages → Analytics Engine** (or **Workers & Pages → crawlband → Metrics / Analytics Engine**).
2. Select dataset **`crawlband_events`** and run any SQL query directly, for example:

```sql
-- Last 7 days pageviews by page
SELECT blob2 AS page, ROUND(SUM(_sample_interval)) AS views
FROM crawlband_events
WHERE timestamp >= NOW() - INTERVAL '7' DAY AND blob1 = 'pageview'
GROUP BY page
ORDER BY views DESC;

-- Last 7 days browser game & sprint boots + average boot time (ms)
SELECT blob3 AS mode,
       ROUND(SUM(_sample_interval)) AS boots,
       ROUND(SUM(double2 * _sample_interval) / SUM(_sample_interval)) AS avg_boot_ms
FROM crawlband_events
WHERE timestamp >= NOW() - INTERVAL '7' DAY AND blob1 = 'game_boot'
GROUP BY mode
ORDER BY boots DESC;

-- Last 7 days OS downloads & install.sh copies
SELECT blob1 AS action, blob3 AS target, ROUND(SUM(_sample_interval)) AS total
FROM crawlband_events
WHERE timestamp >= NOW() - INTERVAL '7' DAY
  AND blob1 IN ('download_click', 'install_copy')
GROUP BY action, target
ORDER BY total DESC;
```

---

## CLI Report (`scripts/analytics_report.py`)

To print all 8 summary tables right from your terminal:

1. In **Cloudflare Dashboard → My Profile → API Tokens → Create Token → Create Custom Token**:
   - Permission: **Account → Account Analytics → Read** (read-only, least privilege).
   - Account Resources: Include your account.
2. Export your Account ID and token and run:

```sh
export CLOUDFLARE_ACCOUNT_ID="your-account-id"
export CLOUDFLARE_API_TOKEN="your-readonly-token"

python3 scripts/analytics_report.py --days 7
python3 scripts/analytics_report.py --days 30 --json
```

### Health Check Endpoint

Verify that the Worker and Workers Analytics Engine binding are active in production:

```sh
curl -sS https://crawlband.org/api/health
# Expected: {"ok":true,"analytics":true}
```
