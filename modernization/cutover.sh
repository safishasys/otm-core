#!/bin/bash
set -Eeuo pipefail
umask 077
cd /opt/mapmytree/live
exec 8>cutover.lock
flock -n 8
legacy(){ (cd ../deployment; docker compose "$@"); }
pg(){ docker compose exec -T db "$@"; }
test "$(docker compose ps -q db)" = "$(docker inspect -f '{{.Id}}' mapmytree-live-db-1)"
test "$(legacy ps -q db)" = "$(docker inspect -f '{{.Id}}' mapmytree-db-1)"
test ! -e before.caddy
grep -q "Restored tree, original photo, thumbnail" drill.log
grep -q "Backup restored and verified" scheduled.log
test "$(docker compose ps --format '{{.Health}}' | grep -c ^healthy)" = 7
cp ../deployment/Caddyfile before.caddy
cat >pause.caddy <<'EOF'
app.climatefrontiers.net, app.climatecareafrica.org {
    header Retry-After 300
    header Cache-Control no-store
    respond "Climate Care | MapMyTree is completing a scheduled upgrade." 503
}
EOF
cat >readonly.caddy <<'EOF'
app.climatefrontiers.net {
    header Retry-After 180
    respond "MapMyTree is moving to app.climatecareafrica.org" 503
}
app.climatecareafrica.org {
    encode gzip
    header -Server
    @writes not method GET HEAD OPTIONS
    respond @writes "Please retry shortly" 503
    reverse_proxy climate-gateway:80
}
EOF
sed -e 's/header Retry-After 180/redir https:\/\/app.climatecareafrica.org{uri} 302/' -e '/respond "MapMyTree is moving/d' -e '/@writes/d' readonly.caddy >public.caddy
for config in pause readonly public before; do
    legacy exec -T https caddy validate --adapter caddyfile --config - <"$config.caddy"
done
route(){
    cat "$1.caddy" >../deployment/Caddyfile
    legacy exec -T https caddy reload --config /etc/caddy/Caddyfile
}
rollback(){
    trap - ERR
    echo "Restoring legacy service"
    legacy start web worker
    route before
    exit 1
}
test "$(docker exec mapmytree-redis-1 redis-cli llen celery)" = 0
trap rollback ERR
echo "Entering maintenance"
route pause
legacy stop -t 90 web worker
test "$(docker exec mapmytree-redis-1 redis-cli llen celery)" = 0
bash ../deployment/backup.sh >snapshot
snap=$(cat snapshot)
mkdir frozen
cp -a "$snap" frozen/
echo "Frozen database and media backed up"
docker compose stop -t 60 climate-gateway web worker tiles eco
pg psql -U postgres -v ON_ERROR_STOP=1 -c "ALTER DATABASE ci RENAME TO rehearsal"
mv media rehearsal-media
sed '16c pg createdb -U postgres -O otm -T template0 ci' restore.sh >fresh.sh
bash fresh.sh
diff -qr ../media media
python3 media-access.py
bash migrate.sh
filter(){ grep -E '^(treemap_|importer_|exporter_|stormwater_|accounts\||coordinates\|)'; }
pg psql -XAt -v ON_ERROR_STOP=1 -U postgres ci <tables.sql >final-counts
cmp <(filter <source-counts) <(filter <final-counts)
echo "Final records, accounts, coordinates, photographs and media match"
bash enable.sh
docker compose exec -T worker celery -A opentreemap inspect ping | grep pong
curl -fsS -H "Host: app.climatecareafrica.org" http://127.0.0.1:8082/demo/map/ -o /dev/null
python3 live-backup.py
route readonly
curl -fsS https://app.climatecareafrica.org/demo/map/ -o /dev/null
echo "READONLY OK"
trap - ERR
