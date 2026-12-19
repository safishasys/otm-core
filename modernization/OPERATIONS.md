# Climate Care production operations

The production Compose project lives in /opt/mapmytree/live. Its .env selects the database, candidate, Esri, mail and edge overlays. Use docker compose from that directory. Staging remains in /opt/mapmytree/modern. The legacy project in /opt/mapmytree/deployment still owns Caddy, its certificate volumes and the shared edge network. Do not tear that project down.

## Monitoring

Check docker compose ps, docker compose exec -T worker celery -A opentreemap inspect ping, and the public homepage, /demo/map/ and /accounts/login/. Check the web, worker, gateway and tile logs locally for errors. Keep credentials and request parameters out of incident reports.

## Backups

The deployment user's crontab runs /usr/bin/python3 /opt/mapmytree/live/live-backup.py daily at 02:45 server time. Check scheduled.log and the newest backups/day-*/verified marker. A successful run verifies archive contents and checksums and restores the database to a disposable database. Keep seven daily copies and four Sunday copies. These backups share the server and do not protect against loss of the VPS. The legacy 02:15 backup remains separate. The frozen legacy backup is also retained under live/frozen/day-2026-12-19-064922.

Before planned changes, pause writes and drain jobs to obtain a consistent database and media pair. Restore to a new database and an empty directory, verify SHA256SUMS and restore media with tar --acls. Compare account IDs, password fingerprints, geometry, attachments, sequences, jobs and indexes. Keep environment and private files protected separately.

## Traffic and rollback

Caddy uses a single-file bind mount. Preserve the inode of deployment/Caddyfile when applying a validated configuration. Validate with caddy validate and reload with caddy reload in the legacy https container. Files in live include public.caddy for normal traffic, readonly.caddy for a temporary method restriction, pause.caddy for maintenance and before.caddy for the pre-launch routes.

1. Apply pause.caddy. Confirm both domains return 503. Drain background work, stop modern web and worker, then take a fresh modern backup. Keep both databases and media trees intact.
2. Prefer restoring the last compatible modern build against a clone of the latest modern data. The recovery drill verified new trees, photos, thumbnails and completed jobs across restore.
3. For legacy fallback, reconcile every change since the frozen snapshot on a separate legacy clone, including deletions, user changes, uploads and job state. No automated reverse migration exists. Keep maintenance active if parity cannot be verified. Never point users at stale legacy data.
4. After verification, start the selected stack, verify its private upstream, reload the matching Caddy configuration and check public HTTPS, map, login and workers. The legacy route requires the legacy web and worker services and a working proxy upstream.
5. Do not rerun the one-time cutover script or the staging restore scripts on live data.
