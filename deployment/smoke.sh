#!/bin/bash
set -euo pipefail
cd /opt/mapmytree/deployment
pg(){ docker compose exec -T db "$@"; }
name=smoke_$$
pg createdb -U postgres -O otm -T template0 "$name"
trap 'pg dropdb -U postgres "$name"' EXIT
pg pg_restore -U postgres -e -O -x -d "$name" <"$1/ci.dump"
pg psql -U postgres -d "$name" -c 'GRANT ALL ON ALL TABLES IN SCHEMA public TO otm; GRANT ALL ON ALL SEQUENCES IN SCHEMA public TO otm;'
docker compose run --no-deps --rm -T -e TEST_DB="$name" web python -u - <smoke.py
