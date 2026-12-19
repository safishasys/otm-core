#!/bin/bash
set -eu
cd /opt/mapmytree/modern
install -m600 ../config/provider.py provider.py
mkdir -p media static
chmod 755 static media
sed 's/set \$django web:8000/set $django baseline:8000/' ../deployment/nginx.conf >preview.conf
preview(){ docker compose -f compose.yaml -f baseline.yaml "$@"; }
preview run --rm --no-deps baseline python manage.py collectstatic --noinput -v0
preview up -d baseline preview
sleep 4
curl -sS -o /dev/null -w '%{http_code}' http://127.0.0.1:8081/
