"""Restore a verified staging dump, add synthetic records, then recover them."""
import os
from pathlib import Path
import secrets
import subprocess
import tempfile

base = Path('/opt/mapmytree/modern')
os.chdir(base)
os.environ['COMPOSE_FILE'] = 'compose.yaml:candidate.yaml'
verified = sorted(base.glob('backups/*/verified'))[-1].parent
compose = ['docker', 'compose']


def run(*args, **kwargs):
    return subprocess.run(args, check=True, **kwargs)


def pg(*args, **kwargs):
    run(*compose, 'exec', '-T', 'db', *args, **kwargs)


def exercise(db, directory, mode):
    with open('smoke.py', 'rb') as script:
        run(*compose, 'run', '--no-deps', '--rm', '-T',
            '-e', 'TEST_DB=' + db, '-e', 'DRILL=' + mode,
            '-v', f'{directory}:/tmp/recovery-media', 'web',
            'python', '-u', '-', stdin=script)


def main():
    run('sha256sum', '-c', 'SHA256SUMS', cwd=verified)
    created = []
    with tempfile.TemporaryDirectory(dir=base, prefix='drill-') as work:
        work = Path(work)
        dump = verified / 'db.dump'
        media = verified / 'media.tar.gz'
        try:
            for mode in ('write', 'verify'):
                db = 'smoke_' + secrets.token_hex(8)
                pg('createdb', '-U', 'postgres', '-T', 'template0', db)
                created.append(db)
                with dump.open('rb') as stream:
                    pg('pg_restore', '-e', '-U', 'postgres', '-d', db, stdin=stream)
                destination = work / mode
                destination.mkdir()
                run('tar', '-xzf', media, '-C', destination)
                if mode == 'verify':
                    run('diff', '-qr', work / 'write/media', destination / 'media')
                exercise(db, destination / 'media', mode)
                if mode == 'write':
                    dump = work / 'after.dump'
                    media = work / 'after.tgz'
                    with dump.open('wb') as stream:
                        pg('pg_dump', '-Fc', '-U', 'postgres', db, stdout=stream)
                    run('tar', '-czf', media, '-C', destination, 'media')
        finally:
            for db in created:
                pg('dropdb', '-U', 'postgres', '--force', db)


if __name__ == '__main__':
    main()
