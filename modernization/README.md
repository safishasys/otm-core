# MapMyTree staging operations

Set `MAPMYTREE_SSH_TARGET` locally to the SSH destination before using the SSH commands or browser fixture. Keep server credentials outside the repository.

Work as the deployment user in `/opt/mapmytree/modern`. All scripts target that directory and the
`mapmytree-modern` Compose project. Leave the parent deployment, Caddy, its
certificate volume and the production backup schedule alone.

## Access

Run `ssh -N -L 127.0.0.1:8081:127.0.0.1:8081 "$MAPMYTREE_SSH_TARGET"` and open
[staging](http://127.0.0.1:8081/). The public inventory is under Explore Map.
The staging mail backend is in memory. No invitation or reset email leaves it.
Google Maps uses the existing provider configuration. Never commit provider.py,
environment files, database dumps, media, or raw logs.

## Rebuilding the candidate

Copy this directory to the staging directory, keeping the existing app, media,
static, provider.py, postgres.env, web.env and volumes. Use LF for shell scripts.
The base is the existing `~/mapmytree-stage/source.tgz` from revision 17434fb2.
The overlay contains the changed Python, migrations, templates and JavaScript.
Do not rerun the historical conversion or baseline scripts over the candidate.

For a **new, empty project only**, point the file `snapshot` to a verified day
backup under `/opt/mapmytree/backups`. Run `bash restore.sh` before migrations.
It creates the role and database and compares the source using a disposable
legacy database. Keep the staging provider file readable by UID 1001 only.
The existing project already has a database. Code updates must skip restore.

```bash
cd /opt/mapmytree/modern
export COMPOSE_FILE=compose.yaml:candidate.yaml
if test -f private/esri.json; then export COMPOSE_FILE="$COMPOSE_FILE:esri.yaml"; fi
```

Build the runtime images without including secrets or backups in the context.
Use the existing ecosystem checkout at 043deffec7d91d6f25852b36674acee2b93176b0.

```bash
set -eo pipefail
tar cf - Dockerfile requirements.in requirements.lock | docker build -t modern-gis -
docker build -t modern-eco -f Dockerfile.eco "$HOME/mapmytree-stage/otm-ecoservice"
release=$(bash prepare.sh)
docker compose stop preview worker web tiles
previous="$PWD/previous-$(date -u +%Y%m%dT%H%M%SZ)"
if test -d app; then mv app "$previous"; fi
mv "$release" app
docker compose up -d --wait db redis eco
bash assets.sh
docker compose run --rm --no-deps web python manage.py migrate --plan
```

Review schema changes before running `bash migrate.sh`. This saves a dated
pre-migration dump. Run `bash candidate.sh` to check migrations, collect static
files and bring up the application. Run `docker compose ps` and review
`docker compose logs --tail 60 web worker eco tiles` locally.

## Verification

Run `bash regression.sh -v2` for disposable PostgreSQL tests, then
`bash smoke.sh` for a temporary copy with actual Redis and Celery jobs.
Run `docker compose exec -T web python - <navigation_check.py` to exercise
private and multiple public maps inside a rolled-back staging transaction.
On the PC, run `python modernization/preview_test.py` and
`python modernization/map_check.py` with the tunnel active.
Review skipped cases separately. The browser check fails on a Maps API error.

### Security and restore drills

Run the following commands as the deployment user from the staging directory. Run one at a
time. Reserve the recovery check for a period with no staging edits or jobs.

| Command | Purpose |
|---|---|
| `bash tls-check.sh` | Starts temporary Caddy, Nginx and Django containers. Checks local certificate trust, redirect, response headers, CSRF cookie and trust after Caddy restarts. |
| `bash migration-drill.sh` | Replays the audited snapshot and its migrations in a new database, then checks inventory against source-counts. Use the same snapshot and tables.sql as the initial comparison. |
| `bash backup.sh` | Restores a new backup temporarily and compares data, row counts, sequence positions, indexes and archived media. |
| `python3 restore-drill.py` | Loads the latest verified backup, writes synthetic data and restores it again. Uses separate media directories and disposable databases. |
| `bash recovery-check.sh` | Stops and recreates the seven staging containers, keeping the database and media. Rechecks fingerprints and HTTP endpoints. |

The certificate drill uses a temporary CA, trusted only by its curl process.
The isolated localhost settings exercise HSTS including subdomains and preload.
Do not reuse that policy on a public domain without explicit review. This does
not submit a domain for preload or attempt a real certificate renewal.

For initial Esri setup use `python3 esri-entry.py` in a private SSH terminal.
Both prompts are hidden. The client credentials live only in private/esri.json
(mode 600, directory 700). Keep this directory out of source and deployment
archives. The esri.yaml override mounts that file read-only into web. Include
this override whenever recreating the web container. The regression runner
mounts it separately into the disposable test container. Once configured, run
`bash regression.sh geocode.tests -v2` and confirm the authenticated test
reports ok, then repeat the full suite. Credentials must stay out of logs.
Address search uses temporary geocoding. Browser token retrieval is disabled.
Enter planting addresses manually. Stored geocoding requires separate rights.

### Approval and API behavior

Plot and tree creation still follows the existing permission rules. Backend
callers can request a deferred insert with `submit_for_review=True` when
authorized to create a record. A separate authorized reviewer must approve it.
The UI does not automatically enable this option. The user API accepts an
optional instance URL name in the instance query parameter to return the
authenticated user's reputation for an accessible map. Unscoped requests
retain the original response. Plot update responses include pending audit IDs
only for the submitting user when present.

## Restart and recovery

Use `docker compose stop` and `docker compose up -d --wait --wait-timeout 180`
for an orderly staging shutdown and startup. Do not remove volumes. A container
restart does not validate a VPS reboot.

For an isolated restart drill against the unchanged snapshot, use
`bash recovery-check.sh` after regression jobs finish. It checks coordinate
and account fingerprints against the original restore before stopping any
service, then runs the backup drill and checks both fingerprints again.

For a consistent staging backup, stop preview and drain workers before stopping
web, tiles and worker. Keep db running. Run `bash backup.sh` and verify the
timestamped directory has a verified marker. It restores a throwaway database
and compares row counts. Keep a protected copy of server configuration separately.
Restore into a new database and a new media directory first. Check SHA256SUMS,
inventory, account hashes and media before changing the active paths.

For a code-only rollback with a compatible schema, stop the application, move
the failed app directory aside and move the saved previous directory back to
app. Restore the corresponding image tags and assets, then run candidate.sh.
If the schema changed, preserve the current database and reconcile new writes
before selecting a restored database. Never restore an old dump over live data.

## Production gate

Keep the current public service until regression, browser, integration and
recovery checks pass. Verify real account login, external mail, Google billing,
provider credentials, GIS and benefit parity, TLS redirects, secure cookies,
HSTS, certificate renewal, reboot recovery and scheduled backup retention.
For cutover, freeze writes, drain tasks, capture final media and database,
repeat restore and migration into fresh volumes, verify counts and coordinates,
then change Caddy upstream. Keep the old stack offline for rollback. If a
rollback is needed after reopening writes, freeze again and preserve both
versions until every new record and photograph is accounted for.
