#!/bin/bash
set -euo pipefail
cd /opt/mapmytree/modern
export COMPOSE_FILE=compose.yaml:candidate.yaml
pg(){ docker compose exec -T db "$@"; }
name=smoke_$$
pg createdb -U postgres -O otm -T template0 "$name"
trap 'pg dropdb -U postgres --force "$name"' EXIT
pg pg_dump -U postgres -Fc -O -x ci | pg pg_restore -U postgres -e -O -x -d "$name"
pg psql -U postgres -d "$name" -v ON_ERROR_STOP=1 -c 'GRANT ALL ON ALL TABLES IN SCHEMA public TO otm; GRANT ALL ON ALL SEQUENCES IN SCHEMA public TO otm;'
docker compose run --no-deps --rm -T -e TEST_DB="$name" web python -u - <smoke.py
