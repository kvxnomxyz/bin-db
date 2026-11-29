#!/usr/bin/env bash
# Diagnose and repair BinDB storage: sudo ./fix-db.sh
set -uo pipefail
[ "$EUID" -eq 0 ] || { echo "run as root: sudo $0"; exit 1; }
ok(){ echo "[ok]   $*"; }; bad(){ echo "[fix]  $*"; }

# MariaDB datadir exists and is owned by mysql
[ -d /var/lib/mysql/mysql ] || { bad "initialising datadir"; mariadb-install-db --user=mysql --basedir=/usr --datadir=/var/lib/mysql; }
chown -R mysql:mysql /var/lib/mysql

# service up
if systemctl is-active --quiet mariadb; then ok "mariadb running"
else bad "starting mariadb"; systemctl reset-failed mariadb; systemctl start mariadb || { journalctl -u mariadb -n 30 --no-pager; exit 1; }; fi
for i in {1..20}; do mariadb -e 'select 1' &>/dev/null && break; sleep 1; done

# repair + upgrade tables
mariadb-upgrade 2>&1 | tail -2
mariadb-check --all-databases --auto-repair 2>&1 | grep -viE ' OK$' | head -20; ok "mariadb-check done"

# app user can log in?
set -a; . /etc/bindb/env 2>/dev/null; set +a
if mariadb -u"${BINDB_MYSQL_USER:-bindb}" -p"${BINDB_MYSQL_PASS:-}" -h127.0.0.1 -e 'select 1' &>/dev/null; then ok "bindb user login"
else bad "bindb login failed -> running reconf-db.sh"; "$(dirname "$0")/reconf-db.sh"; fi

# SQLite files
chown -R bindb:bindb /var/lib/bindb
for f in $(find /var/lib/bindb -name "*.sqlite"); do [ -e "$f" ] || continue
  r="$(python3 -c "import sqlite3,sys;print(sqlite3.connect(sys.argv[1]).execute('pragma integrity_check').fetchone()[0])" "$f" 2>&1)"
  if [ "$r" = ok ]; then ok "$f integrity"
  else bad "$f corrupt ($r) -> backing up and dumping"; cp "$f" "$f.bak.$(date +%s)"
    sqlite3 "$f" .recover 2>/dev/null | sqlite3 "$f.new" && mv "$f.new" "$f" && chown bindb:bindb "$f"; fi
done

systemctl restart bindb-prod bindb-dev 2>/dev/null; sleep 1
systemctl is-active bindb-prod bindb-dev
