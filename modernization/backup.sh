#!/bin/bash
# Run with writes paused for a consistent media snapshot.
set -euo pipefail
cd /opt/mapmytree/modern
umask 077
mkdir -p backups
dir=backups/$(date -u +%Y%m%dT%H%M%SZ)
mkdir "$dir"
pg(){ docker compose exec -T db "$@"; }
pg pg_dump -U postgres -Fc ci >"$dir/db.dump"
tar -czf "$dir/media.tar.gz" media
(cd "$dir" && sha256sum db.dump media.tar.gz >SHA256SUMS && sha256sum -c SHA256SUMS)
tar -tzf "$dir/media.tar.gz" >/dev/null
tar --compare --gzip --file="$dir/media.tar.gz"
name=restore_check_$$
pg createdb -U postgres -T template0 "$name"
trap 'pg dropdb -U postgres --force "$name"' EXIT
pg pg_restore -U postgres -e -d "$name" <"$dir/db.dump"
counts(){
 pg psql -XAt -v ON_ERROR_STOP=1 -U postgres "$1" <<'SQL'
SELECT format('SELECT %L, count(*) FROM public.%I',tablename,tablename)
FROM pg_tables WHERE schemaname='public' ORDER BY tablename
\gexec
SQL
}
counts ci >"$dir/source.counts"
counts "$name" >"$dir/restored.counts"
diff -u "$dir/source.counts" "$dir/restored.counts"
wc -l "$dir/restored.counts"
fingerprint(){
 pg psql -XAt -v ON_ERROR_STOP=1 -U postgres "$1" <<'SQL'
SET timezone = 'UTC';
SELECT format('SELECT %L, md5(string_agg(h, '''' ORDER BY h)) FROM
 (SELECT md5(to_jsonb(t)::text) h FROM public.%I t) rows',tablename,tablename)
FROM pg_tables WHERE schemaname='public' ORDER BY tablename
\gexec
SELECT sequencename, last_value, increment_by, cycle FROM pg_sequences
 WHERE schemaname='public' ORDER BY sequencename;
SELECT indexname, indexdef FROM pg_indexes
 WHERE schemaname='public' ORDER BY indexname;
SELECT count(*) FROM pg_index WHERE NOT indisvalid;
SQL
}
fingerprint ci >"$dir/source.metadata"
fingerprint "$name" >"$dir/restored.metadata"
cmp "$dir/source.metadata" "$dir/restored.metadata"
echo "Restored table contents, sequence positions, index definitions and media match"
touch "$dir/verified"
