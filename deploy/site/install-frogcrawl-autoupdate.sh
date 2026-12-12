#!/usr/bin/env bash
# ==============================================================================
# 1-Command Systemd Installer for FrogCrawl WebTiles Auto-Updater
# (deploy/site/install-frogcrawl-autoupdate.sh)
# ==============================================================================

set -euo pipefail

if [ "$(id -u)" -ne 0 ]; then
    echo "Please run as root (e.g. sudo $0)" >&2
    exit 1
fi

DEPLOY_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SYSTEMD_SRC_DIR="${DEPLOY_DIR}/systemd"
UNIT_DEST_DIR="/etc/systemd/system"
UPDATER_SCRIPT="${DEPLOY_DIR}/frogcrawl-autoupdate.sh"

for req in \
    "${UPDATER_SCRIPT}" \
    "${SYSTEMD_SRC_DIR}/frogcrawl-autoupdate.service" \
    "${SYSTEMD_SRC_DIR}/frogcrawl-autoupdate.timer"; do
    if [ ! -f "${req}" ]; then
        echo "ERROR: Required file missing: ${req}" >&2
        exit 1
    fi
done

chmod 755 "${UPDATER_SCRIPT}"

# Install service unit, adapting paths automatically if repo is outside /opt/crawlband.
sed "s|/opt/crawlband/deploy/site|${DEPLOY_DIR}|g" \
    "${SYSTEMD_SRC_DIR}/frogcrawl-autoupdate.service" \
    > "${UNIT_DEST_DIR}/frogcrawl-autoupdate.service"
chmod 644 "${UNIT_DEST_DIR}/frogcrawl-autoupdate.service"

install -Dm644 \
    "${SYSTEMD_SRC_DIR}/frogcrawl-autoupdate.timer" \
    "${UNIT_DEST_DIR}/frogcrawl-autoupdate.timer"

systemctl daemon-reload
systemctl enable --now frogcrawl-autoupdate.timer

echo ""
echo "FrogCrawl auto-updater timer installed and enabled:"
systemctl list-timers frogcrawl-autoupdate.timer --no-pager
echo ""
echo "Useful commands:"
echo "  journalctl -u frogcrawl-autoupdate -n 50 --no-pager"
echo "  sudo systemctl start frogcrawl-autoupdate.service   # trigger check now"
echo "  sudo ${UPDATER_SCRIPT} --dry-run                    # dry-run without restart"
