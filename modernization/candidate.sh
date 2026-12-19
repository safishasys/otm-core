#!/bin/bash
set -euo pipefail
cd /opt/mapmytree/modern
export COMPOSE_FILE=compose.yaml:candidate.yaml
if test -f private/esri.json; then export COMPOSE_FILE="$COMPOSE_FILE:esri.yaml"; fi
cp tiles.py app/opentreemap/
docker compose run --rm -T --no-deps web python manage.py check
docker compose run --rm -T --no-deps web python manage.py migrate --check
docker compose run --rm -T --no-deps web python manage.py collectstatic --noinput -v0
docker compose up -d --wait --wait-timeout 180 web worker eco tiles preview
docker compose restart web worker tiles
docker compose up -d --wait --wait-timeout 180 web worker eco tiles preview
