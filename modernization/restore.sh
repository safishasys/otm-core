#!/bin/bash
set -euo pipefail
cd /opt/mapmytree/modern
snap=$(realpath "$(cat snapshot)")
[[ $snap == /opt/mapmytree/backups/day-* ]]
(cd "$snap"; sha256sum -c SHA256SUMS)
umask 077
if [[ ! -f postgres.env ]]; then
  echo "POSTGRES_PASSWORD=$(openssl rand -hex 32)" > postgres.env
  printf 'OTM_DB_PASSWORD=%s\nDJANGO_SECRET=%s\n' "$(openssl rand -hex 32)" "$(openssl rand -hex 48)" > web.env
fi
source web.env
docker compose up -d --wait db redis
pg(){ docker compose exec -T db "$@"; }
until pg pg_isready -h 127.0.0.1 -U postgres; do sleep 2; done
printf "CREATE ROLE otm LOGIN PASSWORD '%s';\nCREATE DATABASE ci OWNER otm TEMPLATE template0;\n" "$OTM_DB_PASSWORD" | pg psql -v ON_ERROR_STOP=1 -U postgres
pg pg_restore -l <"$snap/ci.dump" | sed '/ SCHEMA - public /d' | pg sh -c 'cat >/tmp/restore.list'
pg pg_restore -L /tmp/restore.list -e -O -x --single-transaction -U postgres -d ci <"$snap/ci.dump"
pg psql -v ON_ERROR_STOP=1 -U postgres ci <<'SQL'
GRANT ALL ON ALL TABLES IN SCHEMA public TO otm;
GRANT ALL ON ALL SEQUENCES IN SCHEMA public TO otm;
SELECT version(),postgis_full_version();
SQL
tar xzf "$snap/media.tgz"
mkdir -p static
bash compare.sh
