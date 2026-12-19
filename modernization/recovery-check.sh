#!/bin/bash
# Stop staging only, verify a restore and confirm that all services recover.
set -euo pipefail
cd /opt/mapmytree/modern
export COMPOSE_FILE=compose.yaml:candidate.yaml
if test -f private/esri.json; then export COMPOSE_FILE="$COMPOSE_FILE:esri.yaml"; fi
test "$(docker compose ps -q db)" = "$(docker inspect -f '{{.Id}}' mapmytree-modern-db-1)"
test "$(docker compose port preview 80)" = 127.0.0.1:8081
resume() {
    docker compose up -d --wait --wait-timeout 180
}
integrity() {
    tail -2 tables.sql | docker compose exec -T db psql -v ON_ERROR_STOP=1 -XAt -U postgres ci |
        cmp - <(tail -2 source-counts)
}
grep -q "^select 'coordinates'" tables.sql
grep -q "^select 'accounts'" tables.sql
integrity
trap resume EXIT
docker compose stop preview tiles web
docker compose stop -t 90 worker eco
bash backup.sh
docker compose stop db redis
docker compose up -d --force-recreate --wait --wait-timeout 180
resume
trap - EXIT
integrity
curl --fail --silent http://127.0.0.1:8081/ | grep -q 'Explore Map'
curl --fail --silent --output /dev/null http://127.0.0.1:8081/demo/map/
docker compose exec -T web python manage.py migrate --check
docker compose ps --format '{{.Service}} {{.Health}}'
