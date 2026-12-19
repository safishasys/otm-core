#!/bin/bash
# One-time, additive restoration release. Never copy staging data or settings secrets.
set -Eeuo pipefail
umask 077
cd /opt/mapmytree/live
exec 8>gis-release.lock
flock -n 8
src=/opt/mapmytree/modern
grep -q '^Ran 947 tests' "$src/checks/canopy-release.log"
grep -qx OK "$src/checks/canopy-release.log"
test "$(docker compose ps -q db)" = "$(docker inspect -f '{{.Id}}' mapmytree-live-db-1)"
test ! -e app/opentreemap/restoration
test "$(docker compose ps --format '{{.Health}}' | grep -c '^healthy')" = 7
cmp public.caddy ../deployment/Caddyfile
files=(opentreemap/settings/default_settings.py opentreemap/urls.py treemap/templates/treemap/landing.html)
rel=$(mktemp -d "$PWD/gis-release.XXXXXXXX")
echo "$rel"
mkdir "$rel/new"
tar -czf "$rel/old.tar.gz" -C app/opentreemap "${files[@]}"
tar -C "$src/app/opentreemap" --exclude='*.tmp' --exclude='__pycache__' -cf - restoration "${files[@]}" | tar -xf - -C "$rel/new"
edge(){
  cat "$1.caddy" >../deployment/Caddyfile
  docker exec mapmytree-https-1 caddy reload --config /etc/caddy/Caddyfile
}
pg(){ docker compose exec -T db psql -XAt -U postgres -v ON_ERROR_STOP=1 ci "$@"; }
counts(){
 pg -c 'select count(*) from treemap_user;select count(*) from treemap_tree;select count(*) from treemap_treephoto;select count(*) from treemap_mapfeature;'
 tail -2 tables.sql | pg
}
resume(){
 docker compose up -d --wait --wait-timeout 180 web worker tiles climate-gateway
}
rollback(){
 trap - ERR
 set +e
 echo "Rolling back application files. Retaining all database records."
 tar -xf "$rel/old.tar.gz" -C app/opentreemap
 docker compose restart web worker tiles
 resume && edge public
 exit 1
}
test "$(docker compose exec -T redis redis-cli llen celery)" = 0
trap rollback ERR
edge pause
docker compose stop -t 90 web worker tiles
counts >"$rel/before"
python3 live-backup.py >"$rel/backup.log"
dir=$(awk '/Backup restored and verified/{print $NF}' "$rel/backup.log")
test -f "$dir/verified"
cp -a "$dir" "$rel/backup"
(cd "$rel/backup" && sha256sum -c SHA256SUMS)
echo "Backup verified"
cp -a "$rel/new/restoration" app/opentreemap/
for f in "${files[@]}"; do cp "$rel/new/$f" "app/opentreemap/$f"; done
docker run --rm -i --network mapmytree-live_default --env-file postgres.env --env-file web.env \
 -v "$PWD/app:/app:ro" -v "$PWD/provider.py:/app/opentreemap/provider.py:ro" modern-gis python - <<'PY'
import os,django
os.environ['DJANGO_SETTINGS_MODULE']='opentreemap.settings'
from django.conf import settings
assert settings.DATABASES['default']['NAME']=='ci'
settings.DATABASES['default'].update(USER='postgres',PASSWORD=os.environ['POSTGRES_PASSWORD'])
django.setup()
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.core.management import call_command
plan=MigrationExecutor(connection).migration_plan([('restoration','0001_initial')])
assert [(m.app_label,m.name,reverse) for m,reverse in plan]==[('restoration','0001_initial',False)]
call_command('migrate','restoration',interactive=False)
PY
pg <<'SQL'
SELECT format('GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE public.%I TO otm',tablename)
FROM pg_tables WHERE schemaname='public' AND tablename ~ '^restoration_'
\gexec
SELECT format('GRANT USAGE, SELECT ON SEQUENCE public.%I TO otm',sequencename)
FROM pg_sequences WHERE schemaname='public' AND sequencename ~ '^restoration_'
\gexec
SQL
counts >"$rel/after"
cmp "$rel/before" "$rel/after"
echo "Inventory and account fingerprints match"
resume
docker compose exec -T web python manage.py check --deploy --fail-level WARNING
docker compose exec -T web python manage.py migrate --check
docker compose exec -T worker celery -A opentreemap inspect ping | grep pong
test "$(pg -c 'select count(*) from restoration_project')" = 0
test "$(pg -c 'select count(*) from restoration_owner')" = 0
for path in / /demo/map/ /restoration/ /restoration/?download=geojson; do
 curl -fsS --max-time 20 -H "Host: app.climatecareafrica.org" "http://127.0.0.1:8082$path" -o /dev/null
done
edge public
curl -fsS https://app.climatecareafrica.org/restoration/ -o /dev/null
trap - ERR
echo "GIS release live"
