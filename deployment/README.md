# MapMyTree at app.climatefrontiers.net

Set `MAPMYTREE_SSH_TARGET` locally to the SSH destination before using the SSH commands or browser fixture. Keep server credentials outside the repository.

The public site is https://app.climatefrontiers.net/ and the inventory is at https://app.climatefrontiers.net/demo/map/. The DNS A record points to the deployment server. Caddy handles the HTTP redirect and automatic HTTPS renewal on TCP ports 80 and 443. Preserve the certificates volume. Existing application permissions apply without a separate proxy password. The legacy stack remains unsupported and needs security upgrades.

Run `python deployment/browser.py --public` from the PC to test the public map. To temporarily withdraw public access, run `docker compose stop https` in the VPS deployment directory. Running `docker compose up -d` will publish it again.

Use PowerShell on the deployment workstation to open the tunnel. Keep the terminal running.

```powershell
ssh -N -o ExitOnForwardFailure=yes -L 127.0.0.1:8080:127.0.0.1:8080 "$MAPMYTREE_SSH_TARGET"
```

Open http://127.0.0.1:8080/demo/map/ for local diagnostics. Use the HTTPS domain for login because session and CSRF cookies require secure transport. The source had no Django staff account. The admin login page is at /admin/. Outbound email is disabled.

## Operations

SSH as the deployment user and run commands from /opt/mapmytree/deployment. Docker group access is root-equivalent.

```bash
docker compose ps
docker compose logs --tail 50 web worker tiles eco
docker compose stop
docker compose up -d --wait --wait-timeout 180
```

Never use down -v. PostgreSQL, queues and media persist across container replacement. Sensitive files live under ../config and ~/mapmytree-stage. Keep a separately encrypted copy of these files and backups outside the VPS. No off-site transfer is configured.

## Releases

Commit the intended changes first. Use the existing local Node 4.8 Docker image and compatible node_modules. Refresh assets/js/shim/reverse.js with collectstatic_js_reverse in the local Django environment if URL definitions change. Run ./deployment/deploy.ps1 from PowerShell. This sends a Git HEAD archive with production assets. Server configuration is managed separately. Pending migrations stop the rollout for review. The initial database was restored as postgres with table and sequence grants to otm. Run reviewed schema changes as the database owner and renew grants before deploying.

The active image is mapmytree-app:current. For code rollback after a release, run `bash release.sh rollback`. The previous image is retained locally. Static assets use content hashes. The script keeps the database and media independent of code deployments.

## Backups and recovery

Cron runs backup.sh at 02:15 server time. Check ../logs/backup.log and disk usage weekly. Retention is seven daily sets and four Sunday sets. Run these commands to take and verify a backup.

```bash
set -e
snapshot=$(bash backup.sh)
bash verify.sh "$snapshot"
bash smoke.sh "$snapshot"
```

The verifier restores in an isolated disposable PostGIS container. The smoke test uses a disposable database and temporary media. It expects the original demo map and an empty planting site. A separate Celery worker uses Redis databases 13 and 14 for import validation and species export.

For recovery, select a verified backup directory as snapshot. Pause writes, preserve the current database and media, restore the selected copy into a fresh database, and switch names only after a successful restore. Run from the deployment directory in Bash.

```bash
set -eu
: "${snapshot:?set snapshot to the absolute backup directory}"
bash verify.sh "$snapshot"
docker compose stop proxy web worker tiles eco
bash backup.sh
pg(){ docker compose exec -T db "$@"; }
stamp=$(date +%s)
pg createdb -U postgres -T template0 -O otm "restore_$stamp"
pg pg_restore -U postgres -e -O -x -d "restore_$stamp" <"$snapshot/ci.dump"
pg psql -U postgres -v ON_ERROR_STOP=1 -d "restore_$stamp" -c 'GRANT ALL ON ALL TABLES IN SCHEMA public TO otm; GRANT ALL ON ALL SEQUENCES IN SCHEMA public TO otm;'
pg psql -U postgres -c "ALTER DATABASE ci RENAME TO preserved_$stamp"
pg psql -U postgres -c "ALTER DATABASE restore_$stamp RENAME TO ci"
mv ../media "../media-preserved-$stamp"
tar xzf "$snapshot/media.tgz" -C ..
docker compose up -d --force-recreate --wait --wait-timeout 180 web worker eco tiles proxy
```

If the switch fails, keep writers stopped and use the preserved database and media names to reverse it. Review pending Redis jobs before resuming after a point-in-time restore.

## Initial build

bootstrap.sh is for a new Ubuntu host. The original runtime and GIS images are preserved in images.gz. Load with docker load -i after checking SHA256SUMS in ~/mapmytree-stage. services.sh builds the pinned supporting services. initialize.sh is for first setup only and expects the original source.tgz, bundle.tgz, google.py, ci.dump and media.tgz in that directory. The ignored local tmp/vps-snapshot directory contains private data and local-only settings. Never publish these files.
