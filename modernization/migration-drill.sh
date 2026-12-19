#!/bin/bash
# Rehearse the original upgrade in a disposable database using the audited snapshot.
set -euo pipefail
cd /opt/mapmytree/modern
umask 077
snap=$(realpath "$(cat snapshot)")
[[ "$snap" == /opt/mapmytree/backups/day-* ]]
(cd "$snap" && sha256sum -c SHA256SUMS)
name=upgrade_$(openssl rand -hex 8)
pg(){ docker compose exec -T db "$@"; }
pg createdb -U postgres -T template0 "$name"
trap 'pg dropdb -U postgres --force "$name"' EXIT
pg pg_restore -l <"$snap/ci.dump" | sed '/ SCHEMA - public /d' |
    pg sh -c 'cat >"/tmp/$1.list"' sh "$name"
pg pg_restore -U postgres -L "/tmp/$name.list" -e -O -x --single-transaction -d "$name" <"$snap/ci.dump"
pg rm "/tmp/$name.list"
query(){ pg psql -v ON_ERROR_STOP=1 -XAt -U postgres "$name"; }
cmp <(grep -v '^spatial_ref_sys|' source-counts) <(query <tables.sql | grep -v '^spatial_ref_sys|')
echo 'Legacy snapshot counts and fingerprints match before migrations'
docker run --rm -i --network mapmytree-modern_default --env-file web.env \
  --env-file postgres.env -e DRILL_DB="$name" -v "$PWD/app:/app:ro" \
  -v "$PWD/provider.py:/app/opentreemap/provider.py:ro" modern-gis python - <<'PY'
import os, re, django
os.environ['DJANGO_SETTINGS_MODULE'] = 'opentreemap.settings'
from django.conf import settings
name = os.environ['DRILL_DB']
assert re.fullmatch('upgrade_[0-9a-f]{16}', name)
settings.DATABASES['default'].update(NAME=name, HOST='db', USER='postgres',
                                     PASSWORD=os.environ['POSTGRES_PASSWORD'])
django.setup()
from django.core.management import call_command
from django.db import connection
with connection.cursor() as cursor:
    cursor.execute('select current_database()')
    assert cursor.fetchone()[0] == name
call_command('migrate', interactive=False)
call_command('migrate', check_unapplied=True, interactive=False)
PY
filter_inventory(){ grep -E '^(treemap_|importer_|exporter_|stormwater_|accounts\||coordinates\|)' ; }
cmp <(filter_inventory <source-counts) <(query <tables.sql | filter_inventory)
echo 'Post-migration inventory, accounts, coordinates and audit counts match'
