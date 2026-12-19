#!/bin/bash
set -euo pipefail
cd /opt/mapmytree
stage=$HOME/mapmytree-stage
(cd "$stage"; sha256sum -c SHA256SUMS)
test ! -e config/postgres.env
test ! -e app/opentreemap
tar xzf "$stage/source.tgz" -C app
tar xzf "$stage/bundle.tgz" -C app
tar xzf "$stage/media.tgz" -C media
install -m600 "$stage/google.py" config/provider.py
umask 077
echo "POSTGRES_PASSWORD=$(openssl rand -hex 32)" >config/postgres.env
echo "DJANGO_SECRET=$(openssl rand -hex 48)" >config/web.env
password=$(openssl rand -hex 32)
printf 'OTM_DB_NAME=ci\nOTM_DB_USER=otm\nOTM_DB_HOST=db\nOTM_DB_PORT=5432\nOTM_DB_PASSWORD=%s\n' "$password" >config/database.env
umask 022
bash deployment/build.sh
cd deployment
docker compose up -d db redis
pg(){ docker compose exec -T db "$@"; }
until pg pg_isready -U postgres -h 127.0.0.1; do sleep 2; done
printf "CREATE ROLE otm LOGIN PASSWORD '%s';\nCREATE DATABASE ci OWNER otm TEMPLATE template0;\n" "$password" | pg psql -v ON_ERROR_STOP=1 -U postgres
pg pg_restore -U postgres -e -O -x -d ci <"$stage/ci.dump"
pg psql -U postgres -d ci -v ON_ERROR_STOP=1 <<'SQL'
GRANT ALL ON ALL TABLES IN SCHEMA public TO otm;
GRANT ALL ON ALL SEQUENCES IN SCHEMA public TO otm;
SELECT (SELECT count(*) FROM treemap_tree),(SELECT count(*) FROM treemap_plot),(SELECT count(*) FROM treemap_treephoto),(SELECT count(*) FROM treemap_user);
SQL
bash start.sh
