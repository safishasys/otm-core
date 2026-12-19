#!/bin/bash
set -eu
cd /opt/mapmytree/modern
mkdir -p assets-build
docker run --rm --network mapmytree-modern_default --env-file web.env \
  -v "$PWD/app:/app:ro" -v "$PWD/provider.py:/app/opentreemap/provider.py:ro" \
  -v "$PWD/app/assets/js/shim:/app/assets/js/shim" modern-gis python manage.py collectstatic_js_reverse
for name in bootstrap fontello leaflet leaflet.draw; do
  file=app/assets/css/vendor/$name
  if [[ -f "$file.css" ]]; then mv "$file.css" "$file.scss"; fi
done
docker build -t modern-assets frontend
docker run --rm -v "$PWD/app/opentreemap:/build/opentreemap:ro" -v "$PWD/app/assets:/build/assets:ro" -v "$PWD/assets-build:/build/static" modern-assets
mkdir -p app/static
cp -r assets-build/. app/static/
