#!/usr/bin/env bash
# Full BinDB setup on Arch. Run from the bindb/ folder: sudo ./configure-bindb.sh
# TUNNEL=1 skips Caddy (use if you're on Cloudflare Tunnel).
set -euo pipefail
[ "$EUID" -eq 0 ] || { echo "run as root: sudo $0"; exit 1; }
SRC="$(cd "$(dirname "$0")" && pwd)"
APP=/opt/bindb; DATA=/var/lib/bindb; ENVF=/etc/bindb/env

echo "==> packages"
pacman -S --needed --noconfirm python python-pip mariadb sqlite $([ "${TUNNEL:-0}" = 1 ] || echo caddy)

echo "==> user + dirs"
id bindb &>/dev/null || useradd -r -m -d "$DATA" -s /usr/bin/nologin bindb
install -d -o bindb -g bindb "$APP" "$DATA"; install -d -m 750 -g bindb /etc/bindb

echo "==> app + venv"
install -m 644 -o bindb -g bindb "$SRC/app.py" "$SRC/requirements.txt" "$APP/"
rm -rf "$APP/static"; cp -r "$SRC/static" "$APP/static"; chown -R bindb:bindb "$APP/static"
sudo -u bindb python -m venv "$APP/.venv"
sudo -u bindb "$APP/.venv/bin/pip" install -q -r "$APP/requirements.txt"

echo "==> mariadb"
[ -d /var/lib/mysql/mysql ] || mariadb-install-db --user=mysql --basedir=/usr --datadir=/var/lib/mysql
systemctl enable --now mariadb
for i in {1..20}; do mariadb -e 'select 1' &>/dev/null && break; sleep 1; done
PW="$(openssl rand -hex 16)"
mariadb <<SQL
CREATE DATABASE IF NOT EXISTS bindb CHARACTER SET utf8mb4;
CREATE DATABASE IF NOT EXISTS bindb_dev CHARACTER SET utf8mb4;
CREATE USER IF NOT EXISTS 'bindb'@'localhost' IDENTIFIED BY '$PW';
ALTER USER 'bindb'@'localhost' IDENTIFIED BY '$PW';
GRANT ALL ON bindb.* TO 'bindb'@'localhost';
GRANT ALL ON bindb_dev.* TO 'bindb'@'localhost';
FLUSH PRIVILEGES;
SQL
cat > "$ENVF" <<ENV
BINDB_MYSQL_USER=bindb
BINDB_MYSQL_PASS=$PW
BINDB_MYSQL_HOST=127.0.0.1
ENV
chmod 640 "$ENVF"; chgrp bindb "$ENVF"

echo "==> systemd"
install -m 644 "$SRC"/systemd/bindb-prod.service "$SRC"/systemd/bindb-dev.service "$SRC"/systemd/bindb.target /etc/systemd/system/
systemctl daemon-reload
systemctl enable --now bindb.target bindb-prod bindb-dev

if [ "${TUNNEL:-0}" != 1 ]; then
  echo "==> caddy"
  install -m 644 "$SRC/Caddyfile" /etc/caddy/Caddyfile
  systemctl enable --now caddy; systemctl reload caddy
fi
echo "done. check: curl -I http://127.0.0.1:8080/  (logs: journalctl -u bindb-prod -f)"
