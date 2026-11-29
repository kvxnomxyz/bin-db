#!/usr/bin/env bash
# Reset MariaDB creds for BinDB and rewrite /etc/bindb/env.
# sudo ./reconf-db.sh          -> new password, keep data
# sudo ./reconf-db.sh --wipe   -> also drop and recreate bindb + bindb_dev
set -euo pipefail
[ "$EUID" -eq 0 ] || { echo "run as root: sudo $0"; exit 1; }
ENVF=/etc/bindb/env
systemctl start mariadb
PW="$(openssl rand -hex 16)"
if [ "${1:-}" = "--wipe" ]; then
  read -rp "This DROPS bindb and bindb_dev. Type yes: " a; [ "$a" = yes ] || exit 1
  mariadb -e 'DROP DATABASE IF EXISTS bindb; DROP DATABASE IF EXISTS bindb_dev;'
fi
mariadb <<SQL
CREATE DATABASE IF NOT EXISTS bindb CHARACTER SET utf8mb4;
CREATE DATABASE IF NOT EXISTS bindb_dev CHARACTER SET utf8mb4;
CREATE USER IF NOT EXISTS 'bindb'@'localhost' IDENTIFIED BY '$PW';
ALTER USER 'bindb'@'localhost' IDENTIFIED BY '$PW';
GRANT ALL ON bindb.* TO 'bindb'@'localhost';
GRANT ALL ON bindb_dev.* TO 'bindb'@'localhost';
FLUSH PRIVILEGES;
SQL
install -d -m 750 -g bindb /etc/bindb
cat > "$ENVF" <<ENV
BINDB_MYSQL_USER=bindb
BINDB_MYSQL_PASS=$PW
BINDB_MYSQL_HOST=127.0.0.1
ENV
chmod 640 "$ENVF"; chgrp bindb "$ENVF"
systemctl restart bindb-prod bindb-dev
echo "creds rotated, services restarted"
