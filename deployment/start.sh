#!/bin/bash
set -euo pipefail
cd /opt/mapmytree/deployment
manage(){ docker compose run --rm --no-deps web python manage.py "$@"; }
manage check
manage showmigrations >../logs/migrations
if grep -F '[ ]' ../logs/migrations; then exit 1; fi
manage collectstatic --noinput -v0
docker compose up -d web worker proxy
docker compose up -d eco tiles
