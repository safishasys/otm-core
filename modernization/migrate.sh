#!/bin/bash
set -euo pipefail
cd /opt/mapmytree/modern
test "$(docker compose ps -q db)" = "$(docker inspect -f '{{.Id}}' mapmytree-modern-db-1)"
umask 077
docker compose exec -T db pg_dump -U postgres -Fc ci >"pre-django-$(date -u +%Y%m%dT%H%M%SZ).dump"
docker run --rm -i --network mapmytree-modern_default --env-file postgres.env --env-file web.env -v "$PWD/app:/app:ro" -v "$PWD/provider.py:/app/opentreemap/provider.py:ro" modern-gis python - <<'PY'
import os
os.environ['DJANGO_SETTINGS_MODULE']='opentreemap.settings'
from django.conf import settings
db = settings.DATABASES['default']
assert db['HOST']=='db' and db['NAME']=='ci'
db.update(USER='postgres',PASSWORD=os.environ['POSTGRES_PASSWORD'])
import django
django.setup()
from django.core.management import call_command
call_command('migrate',interactive=False)
PY
docker compose exec -T db psql -v ON_ERROR_STOP=1 -U postgres ci -c 'GRANT SELECT,INSERT,UPDATE,DELETE ON ALL TABLES IN SCHEMA public TO otm; GRANT USAGE,SELECT ON ALL SEQUENCES IN SCHEMA public TO otm;'
