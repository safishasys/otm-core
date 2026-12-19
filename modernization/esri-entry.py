"""Run directly on the staging VPS from a private SSH terminal."""
import getpass
import json
import os
from pathlib import Path
import sys
import tempfile
import warnings

if not sys.stdin.isatty() or not sys.stdout.isatty():
    raise SystemExit("Use an interactive terminal.")
warnings.simplefilter("error", getpass.GetPassWarning)
os.umask(0o077)
folder = Path("/opt/mapmytree/modern/private")
folder.mkdir(mode=0o700, exist_ok=True)
path = folder / "esri.json"
if path.exists():
    raise SystemExit("Staging credentials already exist. No changes made.")
print("MapMyTree staging | ArcGIS app authentication")
print("Paste each value and press Enter. Both inputs stay hidden.")
values = {}
for field, label in (("client_id", "Client ID"), ("client_secret", "Client Secret")):
    value = getpass.getpass(label + ": ").strip()
    if not value or not value.isprintable() or any(c.isspace() for c in value):
        raise SystemExit("Invalid input. No changes made.")
    values[field] = value
with tempfile.NamedTemporaryFile(mode="w", dir=folder) as temp:
    json.dump(values, temp)
    temp.flush()
    os.fsync(temp.fileno())
    os.link(temp.name, path)
print("Saved privately. You may close this terminal.")
