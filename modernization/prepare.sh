#!/bin/bash
# Assemble a clean staging release. Keep runtime and database state separate.
set -euo pipefail
cd /opt/mapmytree/modern
test -s provider.py
test -f overlay/opentreemap/treemap/models.py
test -f ../deployment/local_settings.py
release=$(mktemp -d "$PWD/release.XXXXXXXX")
tar xzf "$HOME/mapmytree-stage/source.tgz" -C "$release"
test -f "$release/opentreemap/manage.py"
mkdir -p "$release/static"
cp -r overlay/opentreemap/. "$release/opentreemap/"
cp -r overlay/assets/. "$release/assets/"
cp tiles.py staging_urls.py "$release/opentreemap/"
touch "$release/opentreemap/provider.py"
settings="$release/opentreemap/opentreemap/settings/local_settings.py"
cp ../deployment/local_settings.py "$settings"
sed -i 's/app.climatefrontiers.net/app.climatecareafrica.org/g' "$settings"
printf '\nDEFAULT_AUTO_FIELD = "django.db.models.AutoField"\nALLOWED_HOSTS = ["localhost", "127.0.0.1", "app.climatecareafrica.org"]\n' >> "$settings"
chmod 755 "$release"
echo "$release"
