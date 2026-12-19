#!/bin/bash
set -euo pipefail
cd /opt/mapmytree/modern
ref=$(docker run -d --rm --network none -e POSTGRES_PASSWORD="$(openssl rand -hex 32)" postgis/postgis:9.5-2.5)
trap 'docker stop "$ref" >/dev/null' EXIT
for i in {1..60}; do
  if docker exec "$ref" pg_isready -h 127.0.0.1 -U postgres >/dev/null; then break; fi
  sleep 2
done
docker exec "$ref" createdb -T template0 -U postgres ci
docker exec -i "$ref" pg_restore -e -O -x -U postgres -d ci <"$(cat snapshot)/ci.dump"
src(){ docker exec -i "$ref" psql -XAt -v ON_ERROR_STOP=1 -U postgres ci; }
dst(){ docker compose exec -T db psql -XAt -v ON_ERROR_STOP=1 -U postgres ci; }
src <../deployment/counts.sql >tables.sql
cat >>tables.sql <<'SQL'
select 'coordinates',md5(string_agg(id::text||encode(st_asewkb(the_geom_webmercator),'hex'),',' order by id)) from treemap_mapfeature;
select 'accounts',md5(string_agg(id::text||password,',' order by id)) from treemap_user;
SQL
src <tables.sql >source-counts
dst <tables.sql >restored-counts
diff -u <(grep -v '^spatial_ref_sys|' source-counts) <(grep -v '^spatial_ref_sys|' restored-counts)
dst <<<"select 1/count(*) from spatial_ref_sys where srid=3857;"
wc -l restored-counts
