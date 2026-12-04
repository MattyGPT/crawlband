# Deploying crawlband.org on Cloudflare (Workers Static Assets or Pages)

`crawlband.org` is a zero-build-step static site under `site/` with auto-generated catalog data (`site/data/*.json`), bundled CC0 32x32 tile atlases (`site/assets/tiles/`), and pre-rendered offscreen screenshots (`site/assets/screenshots/`).

## Option A: Cloudflare Workers Static Assets (`wrangler.jsonc`, Zero-Config)

The repository root includes `wrangler.jsonc` configured for Cloudflare Workers Static Assets (`assets.directory = "./site"`, honoring `site/_headers` and `site/_redirects` natively):

1. Open **Cloudflare Dashboard -> Workers & Pages -> Create -> Import a repository** and select **`MattyGPT/crawlband`**.
2. Leave build command blank (or run `python3 scripts/build_catalog.py`), and click **Deploy** -- Cloudflare reads `wrangler.jsonc` automatically.
3. Under **Settings -> Domains & Routes**, add **`crawlband.org`** and **`www.crawlband.org`**.

## Option B: Cloudflare Pages Dashboard (5-Minute Setup)

1. Open **Cloudflare Dashboard -> Workers & Pages -> Create -> Pages -> Connect to Git**.
2. Select the repository **`MattyGPT/crawlband`**.
3. Configure build settings:
   - **Production branch**: `main`
   - **Framework preset**: `None`
   - **Build command**: *(leave blank -- `site/data/*.json` is committed in git, or optionally run `python3 scripts/build_catalog.py` to regenerate on every deploy)*
   - **Build output directory**: `site`
4. Click **Save and Deploy**. Cloudflare automatically honors `site/_headers` (CSP, security headers, immutable tile caching) and `site/_redirects` (clean `/catalog`, `/guide`, `/changes` URLs).

## Attaching `crawlband.org` Custom Domain

1. In your Pages project, open **Custom domains -> Set up a custom domain**.
2. Add **`crawlband.org`** (Cloudflare automatically creates the flattened apex `CNAME` record if the zone is on Cloudflare DNS).
3. Add **`www.crawlband.org`** and optionally add a Cloudflare Redirect Rule (`www.crawlband.org/*` -> `https://crawlband.org/$1`, HTTP 301) for a single canonical domain.
4. Under **SSL/TLS -> Edge Certificates**, ensure **Always Use HTTPS** and **Automatic HTTPS Rewrites** are enabled.

## Option B: Direct Wrangler CLI Deploy (Manual / CI)

```bash
npx wrangler pages deploy site --project-name=crawlband
```

## Milestone 6 (Web-Playable WASM) Readiness Notes

When Milestone 6 adds the Emscripten/SDL2 browser build under `site/play/`:
- If the WASM build uses single-threaded asyncify / Emscripten main loop (recommended for universal browser compatibility), no extra isolation headers are needed.
- If the WASM build enables pthreads (`SharedArrayBuffer`), add the following two headers scoped strictly to `/play/*` in `site/_headers`:
  ```
  /play/*
    Cross-Origin-Opener-Policy: same-origin
    Cross-Origin-Embedder-Policy: require-corp
  ```
- Also add `'wasm-unsafe-eval'` to `script-src` on `/play/*` in `site/_headers` so browsers can instantiate the `.wasm` module cleanly.
