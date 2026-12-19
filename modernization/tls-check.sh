#!/bin/bash
set -euo pipefail
cd /opt/mapmytree/modern
umask 077
work=$(mktemp -d)
web=modern-tls-web-$$
edge=modern-tls-edge-$$
proxy=modern-tls-proxy-$$
cleanup() {
    docker rm -fv "$edge" "$proxy" "$web" >/dev/null 2>&1 || true
    rm -f "$work/Caddyfile" "$work/ca.crt" "$work/headers" "$work/nginx.conf"
    rmdir "$work"
}
trap cleanup EXIT
docker run -d --name "$web" --network mapmytree-modern_default --env-file web.env \
    -e DJANGO_SETTINGS_MODULE=tls_settings -v "$PWD/app:/app:ro" \
    -v "$PWD/provider.py:/app/opentreemap/provider.py:ro" \
    -e PYTHONPATH=/opt/tls -v "$PWD/tls_settings.py:/opt/tls/tls_settings.py:ro" \
    modern-gis gunicorn opentreemap.wsgi --bind 0.0.0.0:8000 >/dev/null
docker exec "$web" python manage.py check --deploy --fail-level WARNING
sed "s/web:8000/$web:8000/" nginx.conf >"$work/nginx.conf"
docker run -d --name "$proxy" --network mapmytree-modern_default \
    -v "$work/nginx.conf:/etc/nginx/conf.d/default.conf:ro" \
    -v "$PWD/static:/srv/static:ro" -v "$PWD/media:/srv/media:ro" \
    nginx@sha256:25a0ee122bb000ec1286aa01f6dd34c8e01fb1a2c730e723398c513093cdc2c8 >/dev/null
cat >"$work/Caddyfile" <<EOF
localhost {
  tls internal
  reverse_proxy $proxy:80
}
EOF
docker run -d --name "$edge" --network mapmytree-modern_default \
    -v "$work/Caddyfile:/etc/caddy/Caddyfile:ro" -v /data -v /config \
    -p 127.0.0.1::443 -p 127.0.0.1::80 \
    caddy@sha256:003a97808e781aa9f7e75cc2f43d34d461099031faf5e20faefb9f61126836f0 >/dev/null
port=$(docker port "$edge" 443/tcp | cut -d: -f2)
http=$(docker port "$edge" 80/tcp | cut -d: -f2)
for i in {1..30}; do
    if docker exec "$edge" cat /data/caddy/pki/authorities/local/root.crt >"$work/ca.crt" 2>/dev/null; then break; fi
    sleep 1
done
openssl x509 -in "$work/ca.crt" -noout -checkend 30
test "$(curl -4sS -o /dev/null -w '%{http_code}' "http://localhost:$http/")" = 308
curl -4fsS --retry 3 --cacert "$work/ca.crt" -D "$work/headers" -o /dev/null "https://localhost:$port/accounts/login/"
for header in '^HTTP/[^ ]+ 200' '^strict-transport-security: max-age=31536000; includeSubDomains; preload' \
    '^x-content-type-options: nosniff' '^x-frame-options: DENY' \
    '^referrer-policy: same-origin' '^set-cookie: csrftoken=.*; Secure'; do
    grep -Eiq "$header" "$work/headers" || { echo "Missing $header"; exit 1; }
done
echo 'TLS, redirect, HSTS, response headers and secure CSRF cookie passed'
docker restart "$edge" >/dev/null
port=$(docker port "$edge" 443/tcp | cut -d: -f2)
for path in / /demo/map/ /static/img/favicon.png; do
    for i in {1..20}; do
        status=$(curl -4s --max-time 8 --cacert "$work/ca.crt" \
          -o /dev/null -w '%{http_code}' "https://localhost:$port$path") || status=000
        if [[ "$status" == 200 ]]; then break; fi
        sleep 1
    done
    [[ "$status" == 200 ]] || { echo "$path returned $status"; exit 1; }
done
echo 'Original test CA still trusted after Caddy restart. Web, map and static files returned 200.'
