#!/usr/bin/env bash
# BinDB installer (Arch Linux). Usage: sudo ./install.sh [--tunnel] [--skip-health]
#   --tunnel       skip Caddy (you're using Cloudflare Tunnel)
#   --skip-health  skip the post-install fix-db.sh pass
set -euo pipefail
cd "$(dirname "$0")"
TUNNEL=0; HEALTH=1
for a in "$@"; do case "$a" in --tunnel) TUNNEL=1;; --skip-health) HEALTH=0;; -h|--help) sed -n '2,4p' "$0"; exit 0;; *) echo "unknown flag $a"; exit 1;; esac; done

[ "$EUID" -eq 0 ] || { echo "run as root: sudo $0"; exit 1; }
command -v pacman >/dev/null || { echo "this installer is for Arch (pacman not found)"; exit 1; }
for f in static/pages/index.html static/pages/view.html static/js/core.js static/css/style.css static/css/anim.css systemd/bindb-prod.service systemd/bindb-dev.service systemd/bindb.target app.py requirements.txt Caddyfile configure-bindb.sh reconf-db.sh fix-db.sh; do
  [ -f "$f" ] || { echo "missing $f"; exit 1; }; done
chmod +x ./*.sh

echo "### [1/3] configure"
TUNNEL=$TUNNEL ./configure-bindb.sh

if [ "$HEALTH" = 1 ]; then echo "### [2/3] health check"; ./fix-db.sh; fi

echo "### [3/3] verify"
sleep 2
for p in 8080 8081; do
  code=$(curl -s -o /dev/null -w '%{http_code}' "http://127.0.0.1:$p/" || true)
  echo "127.0.0.1:$p -> HTTP $code"
done
install -m 755 reconf-db.sh /usr/local/bin/bindb-reconf-db
install -m 755 fix-db.sh /usr/local/bin/bindb-fix-db

cat <<MSG

BinDB installed.
  prod: 127.0.0.1:8080 (bindb.online, api.bindb.online)
  dev:  127.0.0.1:8081 (dev.bindb.online)
  logs: journalctl -u bindb-prod -f
  ctl:  systemctl status|restart bindb.target   (or bindb-prod / bindb-dev)
  fix:  sudo bindb-fix-db      reset DB creds: sudo bindb-reconf-db
  admin: the FIRST account registered via POST /v1/register becomes admin; panel at /admin
$([ "$TUNNEL" = 1 ] && echo "  tunnel: point cloudflared ingress at 8080/8081 (see README)" || echo "  DNS: A records for @, api, dev -> this server; ports 80/443 open")
MSG
