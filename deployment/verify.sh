#!/bin/bash
set -euo pipefail
cd "$1"
sha256sum -c SHA256SUMS
tar tzf media.tgz >/dev/null
id=$(docker run -d --rm --network none -e POSTGRES_PASSWORD="$(openssl rand -hex 32)" postgis/postgis:9.5-2.5)
trap 'docker stop "$id" >/dev/null' EXIT
for i in {1..90}; do
  if docker exec "$id" pg_isready -h 127.0.0.1 -U postgres >/dev/null; then break; fi
  sleep 2
done
docker exec "$id" createdb -T template0 -U postgres verify
docker exec -i "$id" pg_restore -e -O -x -U postgres -d verify <ci.dump
docker exec "$id" psql -At -U postgres verify -c 'select (select count(*) from treemap_tree),(select count(*) from treemap_plot),(select count(*) from treemap_treephoto),(select count(*) from treemap_user)'
