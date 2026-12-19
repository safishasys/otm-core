#!/bin/bash
set -euo pipefail
cd /opt/mapmytree/deployment
exec 8>../logs/release.lock
flock -n 8
activate(){
  docker tag "mapmytree-app:$1" mapmytree-app:current
  docker compose run --rm --no-deps web python manage.py collectstatic --noinput -v0
  docker compose up -d --wait --wait-timeout 180 web worker proxy
  curl -fsS http://127.0.0.1:8080/demo/map/ >/dev/null
}
if [[ $1 == rollback ]]; then activate previous; exit; fi
[[ $1 =~ ^[a-f0-9]{12}$ ]]
stage=$(mktemp -d ../release.XXXXXXXX)
mkdir "$stage/app"
tar xzf "$HOME/mapmytree-stage/$1.tgz" -C "$stage/app"
cp -r ../deployment "$stage/"
tar cf - -C "$stage" app deployment/Dockerfile deployment/local_settings.py deployment/staging_urls.py |
  docker build -t "mapmytree-app:$1" -f deployment/Dockerfile -
export RELEASE=$1
docker compose run --rm --no-deps web python manage.py check
docker compose run --rm --no-deps web python manage.py showmigrations >../logs/candidate
if grep -F '[ ]' ../logs/candidate; then echo 'Pending migrations require review'; exit 1; fi
unset RELEASE
bash backup.sh
docker tag mapmytree-app:current mapmytree-app:previous
trap 'trap - ERR; activate previous' ERR
set -E
activate "$1"
echo "$1" >../logs/current
