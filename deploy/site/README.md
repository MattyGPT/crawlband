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
