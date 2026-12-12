# CrawlBand Self-Hosted Vultr VPS + Cloudflare Tunnel Bundle

This directory packages `crawlband.org` as a hardened, non-root, read-only Nginx container bound strictly to loopback (`127.0.0.1:8088`) behind a Cloudflare Tunnel (`cloudflared`), matching the zero-public-port security posture used across your Vultr VPS services.

## Security Hardening Built In

- **Non-root UID `10001`** (`nginxinc/nginx-unprivileged:1.27-alpine`)
- **Read-only root filesystem** (`read_only: true`, ephemeral `noexec,nosuid` `tmpfs` mounts for `/tmp`, `/var/cache/nginx`, `/var/run`)
- **Dropped Linux capabilities** (`cap_drop: [ALL]`, `no-new-privileges:true`)
- **Loopback-only origin binding** (`127.0.0.1:8088:8080` -- never directly exposed on the VPS public IP)
- **Zero secrets in git** (`CLOUDFLARED_TUNNEL_TOKEN` is supplied only via a local untracked `.env` file on the server)

## Quick Deploy on Vultr VPS

1. Clone or pull `MattyGPT/crawlband` on your Vultr host:
   ```bash
   git clone https://github.com/MattyGPT/crawlband.git /opt/crawlband
   cd /opt/crawlband/deploy/site
   ```
2. Build and start the static site container locally to verify:
   ```bash
   docker compose up -d --build
   curl -fsS http://127.0.0.1:8088/healthz
   ```
3. To expose via **Cloudflare Tunnel**:
   - In Cloudflare Zero Trust -> **Networks -> Tunnels**, create a tunnel and point `crawlband.org` (and `www.crawlband.org`) to `http://crawlband-site:8080`.
   - Create `/opt/crawlband/deploy/site/.env` (`chmod 600 .env`, never committed to git):
     ```bash
     CLOUDFLARED_TUNNEL_TOKEN=<your-cloudflare-tunnel-token>
     ```
   - Start both containers:
     ```bash
     docker compose --profile tunnel up -d --build
     ```

## Extending for Milestone 6 (Web-Playable WASM / Ladder)

Because this stack runs behind `cloudflared` and `nginx.conf`, adding Emscripten WASM under `site/play/` (or proxying a future WebSocket ladder service) requires only adding a `location ^~ /play/` block with `COOP`/`COEP` headers if threaded WASM is enabled.

## Activating the Unified Hall of Fame (Cloudflare D1 + R2)

`worker.js` serves `/api/ladder`, `/api/morgues`, and `/api/morgues/submit` with automatic graceful fallback (proxying live `frogcrawl.crawlband.org` games/morgues cleanly even when D1/R2 are unbound). To enable persistent Hall of Fame storage and R2 morgue archiving:

1. Create the D1 database and R2 bucket in Cloudflare:
   ```bash
   npx wrangler d1 create crawlband-ladder
   npx wrangler d1 execute crawlband-ladder --file=deploy/site/ladder_schema.sql --remote
   npx wrangler r2 bucket create crawlband-morgues
   ```
2. Add the bindings to `wrangler.jsonc`:
   ```jsonc
   "d1_databases": [
     { "binding": "LADDER_DB", "database_name": "crawlband-ladder", "database_id": "<your-d1-id>" }
   ],
   "r2_buckets": [
     { "binding": "MORGUES_BUCKET", "bucket_name": "crawlband-morgues" }
   ]
   ```
3. Set the HMAC ingestion secret for verified FrogCrawl WebTiles submissions:
   ```bash
   npx wrangler secret put FROGCRAWL_INGEST_SECRET
   ```
   Signed pushes send `X-FrogCrawl-Signature: sha256=<hex-hmac-sha256(body)>` to `POST https://crawlband.org/api/morgues/submit` (`verified = 1`). Opt-in CrawlBand character dumps submitted from `/play` or `/ladder` are parsed server-side and stored with `verified = 0`.

## Automated Zero-Interruption FrogCrawl Updates (Vultr)

To keep `frogcrawl-webtiles` automatically updated whenever a new `ghcr.io/mattygpt/frogcrawl-webtiles:latest` image (or clean `deploy/site/` config change) lands — **without ever disconnecting a player mid-run** — install the bundled 15-minute systemd timer:

```bash
cd /opt/crawlband/deploy/site
sudo ./install-frogcrawl-autoupdate.sh
```

What `frogcrawl-autoupdate.sh` does on every 15-minute tick (protected by `/var/lock/frogcrawl-autoupdate.lock`):
1. Fetches `/opt/crawlband` (`git -c safe.directory=... fetch`) when the working tree is clean, checking `HEAD..@{u}` for changes to `frogcrawl-compose.yml` or `frogcrawl-nginx.conf` without mutating the repo until update gates pass.
2. Quietly pulls `ghcr.io/mattygpt/frogcrawl-webtiles:latest` and compares its image ID to the running `frogcrawl-webtiles` container — exiting immediately with zero restart when already up to date.
3. Queries `http://127.0.0.1:8090/api/live` before restarting: if any active game is in progress (or the check fails), it logs `"Deferring FrogCrawl update: N active game(s) in progress"` and retries cleanly on the next tick (preserving pending config updates until applied).
4. When `0` active games are running (or `--force` is passed), fast-forwards the repo (`git merge --ff-only`), runs `docker compose -f frogcrawl-compose.yml up -d` (preserving active `--profile tunnel` / `--profile backup` sidecars), waits up to 30s for **both** `http://127.0.0.1:8090/healthz` (HTTP 200) and `http://127.0.0.1:8090/api/live` (valid WebTiles JSON), and runs `docker image prune -f`.

Monitoring & manual controls:
```bash
# Inspect auto-updater logs
journalctl -u frogcrawl-autoupdate -n 50 --no-pager

# Check timer schedule
systemctl list-timers frogcrawl-autoupdate.timer --no-pager

# Dry-run check or immediate forced rollout
sudo /opt/crawlband/deploy/site/frogcrawl-autoupdate.sh --dry-run
sudo /opt/crawlband/deploy/site/frogcrawl-autoupdate.sh --force
```
