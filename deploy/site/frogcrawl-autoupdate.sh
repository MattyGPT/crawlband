#!/usr/bin/env bash
# ==============================================================================
# FrogCrawl Zero-Interruption Auto-Updater for Vultr WebTiles
# (deploy/site/frogcrawl-autoupdate.sh)
#
# Pulls ghcr.io/mattygpt/frogcrawl-webtiles:latest, optionally fast-forwards a
# clean /opt/crawlband checkout, verifies zero active WebTiles games before
# restarting (unless --force is passed), validates /healthz within 30s, and
# prunes dangling images cleanly.
# ==============================================================================

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DEFAULT_REPO_DIR="$(cd "${SCRIPT_DIR}/../.." && pwd)"

REPO_DIR="${FROGCRAWL_REPO_DIR:-${DEFAULT_REPO_DIR}}"
DEPLOY_DIR="${FROGCRAWL_DEPLOY_DIR:-${SCRIPT_DIR}}"
COMPOSE_FILE="${FROGCRAWL_COMPOSE_FILE:-${DEPLOY_DIR}/frogcrawl-compose.yml}"
NGINX_CONF="${FROGCRAWL_NGINX_CONF:-${DEPLOY_DIR}/frogcrawl-nginx.conf}"
IMAGE="${FROGCRAWL_IMAGE:-ghcr.io/mattygpt/frogcrawl-webtiles:latest}"
CONTAINER_NAME="${FROGCRAWL_CONTAINER_NAME:-frogcrawl-webtiles}"
LIVE_API_URL="${FROGCRAWL_LIVE_API_URL:-http://127.0.0.1:8090/api/live}"
HEALTHZ_URL="${FROGCRAWL_HEALTHZ_URL:-http://127.0.0.1:8090/healthz}"
LOCK_FILE="${FROGCRAWL_LOCK_FILE:-/var/lock/frogcrawl-autoupdate.lock}"
HEALTH_TIMEOUT_SEC="${FROGCRAWL_HEALTH_TIMEOUT_SEC:-30}"

FORCE=0
DRY_RUN=0

usage() {
    cat << 'EOF'
Usage: frogcrawl-autoupdate.sh [--force] [--dry-run] [--help]

Options:
  --force    Restart immediately even if active WebTiles games are in progress
             (or if /api/live cannot be reached).
  --dry-run  Check repo, image, and active games without restarting containers.
  --help     Show this help text.
EOF
}

log() {
    printf '[%s] [frogcrawl-autoupdate] %s\n' "$(date -u '+%Y-%m-%dT%H:%M:%SZ')" "$*"
}

parse_active_games_json() {
    python3 -c '
import json, sys
try:
    data = json.load(sys.stdin)
except Exception:
    sys.exit(2)
if not isinstance(data, dict):
    sys.exit(2)
games = data.get("games")
if not isinstance(games, list):
    sys.exit(2)
print(len(games))
'
}

file_hash() {
    if [ -f "$1" ]; then
        sha256sum "$1" | awk '{print $1}'
    else
        echo "missing"
    fi
}

query_active_games() {
    local body
    if ! body="$(curl -fsS --max-time 5 "${LIVE_API_URL}" 2>/dev/null)"; then
        return 1
    fi
    printf '%s' "${body}" | parse_active_games_json
}

detect_compose_profiles() {
    local profiles=()
    if [ -n "${FROGCRAWL_COMPOSE_PROFILES:-}" ]; then
        local p
        for p in ${FROGCRAWL_COMPOSE_PROFILES}; do
            profiles+=(--profile "${p}")
        done
    else
        # Enable tunnel profile when configured via .env or already running.
        if docker ps -a --format '{{.Names}}' 2>/dev/null | grep -qx 'frogcrawl-tunnel' \
            || { [ -f "${DEPLOY_DIR}/.env" ] && grep -Eq '^[[:space:]]*FROGCRAWL_TUNNEL_TOKEN=.+' "${DEPLOY_DIR}/.env"; }; then
            profiles+=(--profile tunnel)
        fi
        # Preserve backup sidecar if configured or already present.
        if docker ps -a --format '{{.Names}}' 2>/dev/null | grep -qx 'frogcrawl-backup' \
            || [ -f "${DEPLOY_DIR}/.env.frogcrawl-backup" ]; then
            profiles+=(--profile backup)
        fi
    fi
    if [ "${#profiles[@]}" -gt 0 ]; then
        printf '%s\n' "${profiles[@]}"
    fi
}

wait_for_healthz() {
    local deadline=$((SECONDS + HEALTH_TIMEOUT_SEC))
    while [ "${SECONDS}" -lt "${deadline}" ]; do
        if curl -fsS --max-time 3 "${HEALTHZ_URL}" >/dev/null 2>&1; then
            return 0
        fi
        sleep 2
    done
    return 1
}

main() {
    while [ "$#" -gt 0 ]; do
        case "$1" in
            --force)
                FORCE=1
                ;;
            --dry-run)
                DRY_RUN=1
                ;;
            -h|--help)
                usage
                exit 0
                ;;
            *)
                echo "Unknown argument: $1" >&2
                usage >&2
                exit 2
                ;;
        esac
        shift
    done

    # Acquire exclusive non-blocking lock to prevent overlapping timer runs.
    mkdir -p "$(dirname "${LOCK_FILE}")"
    exec 9>"${LOCK_FILE}"
    if ! flock -n 9; then
        log "Another frogcrawl-autoupdate instance is already running; exiting cleanly."
        exit 0
    fi

    if [ ! -f "${COMPOSE_FILE}" ]; then
        log "ERROR: Compose file not found at ${COMPOSE_FILE}"
        exit 1
    fi

    # 1. Optional fast-forward of /opt/crawlband (only when working tree is clean).
    local compose_changed=0
    local nginx_changed=0
    if [ -d "${REPO_DIR}/.git" ] && command -v git >/dev/null 2>&1; then
        if [ -z "$(git -C "${REPO_DIR}" status --porcelain 2>/dev/null || true)" ]; then
            local compose_before nginx_before compose_after nginx_after
            compose_before="$(file_hash "${COMPOSE_FILE}")"
            nginx_before="$(file_hash "${NGINX_CONF}")"
            if git -C "${REPO_DIR}" pull --ff-only --quiet 2>/dev/null; then
                compose_after="$(file_hash "${COMPOSE_FILE}")"
                nginx_after="$(file_hash "${NGINX_CONF}")"
                if [ "${compose_before}" != "${compose_after}" ]; then
                    compose_changed=1
                    log "Detected updated frogcrawl-compose.yml after git pull --ff-only."
                fi
                if [ "${nginx_before}" != "${nginx_after}" ]; then
                    nginx_changed=1
                    log "Detected updated frogcrawl-nginx.conf after git pull --ff-only."
                fi
            else
                log "Warning: git pull --ff-only skipped or failed in ${REPO_DIR}; continuing with image check."
            fi
        else
            log "Repo ${REPO_DIR} has local modifications; skipping git pull --ff-only."
        fi
    fi

    # 2. Pull latest GHCR image quietly and compare against running container image ID.
    docker pull --quiet "${IMAGE}" >/dev/null
    local pulled_image running_image
    pulled_image="$(docker image inspect --format '{{.Id}}' "${IMAGE}")"
    running_image="$(docker inspect --format '{{.Image}}' "${CONTAINER_NAME}" 2>/dev/null || true)"

    local image_changed=0
    if [ "${pulled_image}" != "${running_image}" ]; then
        image_changed=1
    fi

    if [ "${image_changed}" -eq 0 ] && [ "${compose_changed}" -eq 0 ] && [ "${nginx_changed}" -eq 0 ]; then
        log "FrogCrawl is up to date (${pulled_image:0:19}); no restart needed."
        exit 0
    fi

    log "Update pending (image_changed=${image_changed}, compose_changed=${compose_changed}, nginx_changed=${nginx_changed})."

    # 3. Check for active WebTiles games before restarting (zero player interruption).
    if [ "${FORCE}" -eq 0 ] && [ -n "${running_image}" ]; then
        local active_games=""
        if active_games="$(query_active_games)"; then
            if [ "${active_games}" -gt 0 ]; then
                log "Deferring FrogCrawl update: ${active_games} active game(s) in progress"
                exit 0
            fi
            log "Verified 0 active games at ${LIVE_API_URL}; safe to apply update."
        else
            log "Deferring FrogCrawl update: could not verify active games at ${LIVE_API_URL} (use --force to override)."
            exit 0
        fi
    elif [ "${FORCE}" -eq 1 ]; then
        log "--force specified; bypassing active-game deferral check."
    else
        log "Container ${CONTAINER_NAME} is not currently running; proceeding to start stack."
    fi

    if [ "${DRY_RUN}" -eq 1 ]; then
        log "[dry-run] Would apply docker compose update and verify ${HEALTHZ_URL}."
        exit 0
    fi

    # 4. Apply docker compose update cleanly.
    local profile_args=()
    while IFS= read -r line; do
        [ -n "${line}" ] && profile_args+=("${line}")
    done < <(detect_compose_profiles)

    log "Applying update via docker compose -f ${COMPOSE_FILE} ${profile_args[*]:-} up -d"
    (
        cd "${DEPLOY_DIR}"
        docker compose -f "${COMPOSE_FILE}" "${profile_args[@]}" up -d
        if [ "${nginx_changed}" -eq 1 ]; then
            docker compose -f "${COMPOSE_FILE}" "${profile_args[@]}" up -d --force-recreate frogcrawl-nginx
        fi
    )

    # 5. Verify /healthz returns HTTP 200 within timeout.
    if ! wait_for_healthz; then
        log "ERROR: ${HEALTHZ_URL} did not return HTTP 200 within ${HEALTH_TIMEOUT_SEC}s!"
        exit 1
    fi
    log "Health check passed (${HEALTHZ_URL} -> HTTP 200)."

    # 6. Safely prune old dangling images so VPS disk never fills up.
    docker image prune -f >/dev/null
    log "FrogCrawl update complete (active image: ${pulled_image:0:19})."
}

if [[ "${BASH_SOURCE[0]}" == "$0" ]]; then
    main "$@"
fi
