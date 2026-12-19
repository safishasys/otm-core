#!/bin/bash
set -eu
cd /opt/mapmytree/modern
docker build -t modern-tests - < Dockerfile.tests
id=$(docker run -d --rm --network mapmytree-modern_default --env-file postgres.env postgis/postgis:17-3.5@sha256:01a6a70e41e6c4467c8f55f6063555ed72db2d6662cd0d571040d42eadaeb6f6)
trap 'docker stop "$id" >/dev/null' EXIT
for i in {1..50}; do
  if docker exec "$id" pg_isready -h 127.0.0.1 -U postgres >/dev/null; then break; fi
  sleep 1
done
docker exec "$id" psql -U postgres template1 -v ON_ERROR_STOP=1 -c 'create extension if not exists postgis; create extension if not exists hstore;'
host=$(docker inspect --format '{{.Name}}' "$id")
esri=()
if [[ -f private/esri.json ]]; then
  esri=(-v "$PWD/private/esri.json:/run/secrets/esri.json:ro")
fi
docker run --rm -i "${esri[@]}" --network mapmytree-modern_default -e TEST_HOST="${host#/}" --env-file postgres.env --env-file web.env -v "$PWD/static:/srv/static:ro" -v "$PWD/app:/app:ro" -v "$PWD/provider.py:/app/opentreemap/provider.py:ro" modern-tests python - "$@" <<'PY'
import os,sys,tempfile
os.environ['DJANGO_SETTINGS_MODULE']='opentreemap.settings'
from django.conf import settings
settings.DATABASES['default'].update(HOST=os.environ['TEST_HOST'],USER='postgres',PASSWORD=os.environ['POSTGRES_PASSWORD'])
settings.MEDIA_ROOT=tempfile.mkdtemp()
settings.CELERY_TASK_ALWAYS_EAGER=True
settings.CELERY_BROKER_URL='memory://'
settings.CELERY_RESULT_BACKEND='cache+memory://'
from django.core.management import execute_from_command_line
execute_from_command_line(['manage.py','test','--noinput',*sys.argv[1:]])
PY
