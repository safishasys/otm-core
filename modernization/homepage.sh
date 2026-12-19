#!/bin/bash
set -euo pipefail
cd /opt/mapmytree/modern
mkdir -p landing-build
cp routes.py misc.py landing.html landing-build/
cat >landing-build/Dockerfile <<'EOF'
FROM mapmytree-app:current
COPY routes.py /app/opentreemap/treemap/routes.py
COPY misc.py /app/opentreemap/treemap/views/misc.py
COPY landing.html /app/opentreemap/treemap/templates/treemap/landing.html
EOF
docker build -t mapmytree-app:landing landing-build
cd ../deployment
exec 8>../logs/release.lock
flock -n 8
bash backup.sh
docker tag mapmytree-app:current mapmytree-app:before-landing
RELEASE=landing docker compose run -d --no-deps --name landing-candidate web
probe(){
  for i in {1..30}; do
    if docker compose exec -T proxy wget -qO- --header='Host: localhost' "http://$1:8000/" | grep 'Explore Map' >/dev/null; then return 0; fi
    sleep 2
  done
  return 1
}
probe landing-candidate
cp nginx.conf ../modern/nginx-before-landing.conf
route(){
  sed "s/set \$django web:8000/set \$django $1:8000/" ../modern/nginx-before-landing.conf >nginx.conf
  docker compose exec -T proxy nginx -t
  docker compose exec -T proxy nginx -s reload
}
route landing-candidate
sleep 5
docker tag mapmytree-app:landing mapmytree-app:current
docker compose up -d --no-deps --wait web
probe web
route web
sleep 6
curl -fsS http://127.0.0.1:8080/ | grep 'Explore Map'
docker stop landing-candidate
docker rm landing-candidate
