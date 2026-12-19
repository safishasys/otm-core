"""Daily database and media backup, including a disposable restore check."""
import datetime, fcntl, os, subprocess, shutil, re, secrets
from pathlib import Path
os.umask(0o077)
os.chdir("/opt/mapmytree/live")
root = Path("backups")
root.mkdir(exist_ok=True)
lock = (root/".lock").open("a")
fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
now = datetime.datetime.now(datetime.timezone.utc)
stamp = now.strftime("%Y%m%dT%H%M%SZ")
work = root/(".partial-"+stamp)
work.mkdir()
def run(*args, **kw):
    subprocess.run(args,check=True,**kw)
def pg(*args, **kw):
    run("docker","compose","exec","-T","db",*args,**kw)
with (work/"db.dump").open("wb") as out:
    pg("pg_dump","-U","postgres","-Fc","ci",stdout=out)
run("tar","--acls","-czf",work/"media.tgz","media")
run("tar","dzf",work/"media.tgz")
with (work/"SHA256SUMS").open("w") as out:
    run("sha256sum","db.dump","media.tgz",cwd=work,stdout=out)
run("sha256sum","-c","SHA256SUMS",cwd=work)
db = "verify_"+secrets.token_hex(8)
pg("createdb","-U","postgres","-T","template0",db)
try:
    with (work/"db.dump").open("rb") as src:
        pg("pg_restore","-U","postgres","-e","-d",db,stdin=src)
    pg("psql","-U","postgres","-At","-v","ON_ERROR_STOP=1",db,"-c",
       "select count(*) from treemap_user; select count(*) from treemap_treephoto; select 1/(1-sign(count(*))) from pg_index where not indisvalid")
finally:
    pg("dropdb","-U","postgres",db)
(work/"verified").touch()
day = root/("day-"+stamp)
work.rename(day)
if now.weekday()==6 and not list(root.glob("week-"+stamp[:8]+"*")):
    shutil.copytree(day,root/("week-"+stamp),copy_function=os.link)
for prefix,keep in (("day",7),("week",4)):
    valid = sorted(p for p in root.iterdir() if re.fullmatch(prefix+r"-\d{8}T\d{6}Z",p.name)
                   and not p.is_symlink() and (p/"verified").is_file())
    for path in valid[:-keep]:
        assert path.resolve().parent == root.resolve()
        shutil.rmtree(path)
print("Backup restored and verified",day)
