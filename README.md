# BinDB

Small JSON DBs + pastes + accounts + admin panel. First registered user becomes admin.

## Run
    python3 -m venv .venv && . .venv/bin/activate && pip install -r requirements.txt
    BINDB_DATA=prod.sqlite gunicorn -w 2 -b 127.0.0.1:8080 app:app
    BINDB_DATA=dev.sqlite  gunicorn -w 1 -b 127.0.0.1:8081 app:app   # dev.bindb.online

## Caddy (auto HTTPS)
    sudo cp Caddyfile /etc/caddy/Caddyfile && sudo systemctl reload caddy

DNS: A/AAAA records for `bindb.online`, `api`, `dev` -> your server.

## Use
    API=https://api.bindb.online
    TOKEN=$(curl -s $API/v1/register -H 'Content-Type: application/json' -d '{"username":"me","password":"changeme123"}' | python3 -c 'import sys,json;print(json.load(sys.stdin)["token"])')
    curl -s $API/v1/pastes -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' -d '{"content":"hello","visibility":"public"}'
    curl -s $API/v1/dbs -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' -d '{"name":"notes"}'
    curl -s -X PUT $API/v1/dbs/notes/greeting -H "Authorization: Bearer $TOKEN" -d '{"hi":"there"}'
    curl -s $API/v1/dbs/notes/greeting -H "Authorization: Bearer $TOKEN"

## One-shot install (Arch)
    unzip bindb.zip && cd bindb && sudo ./install.sh          # Caddy + HTTPS
    unzip bindb.zip && cd bindb && sudo ./install.sh --tunnel # Cloudflare Tunnel

Installs MariaDB (not yet used by app.py, which still uses SQLite), the app, systemd units (bindb-prod, bindb-dev, bindb.target),
and helper commands `bindb-fix-db` and `bindb-reconf-db`.
