#!/bin/bash
set -euo pipefail
umask 077
cd /opt/mapmytree/deployment
exec 9>../backups/.lock
flock -n 9
root=/opt/mapmytree/backups
stamp=$(date -u +%F-%H%M%S)
work=$root/.partial-$stamp
mkdir "$work"
docker compose exec -T db pg_dump -U postgres -Fc -O -x ci >"$work/ci.dump"
docker compose exec -T db pg_restore -l <"$work/ci.dump" >/dev/null
tar czf "$work/media.tgz" -C .. media
(cd "$work"; sha256sum ci.dump media.tgz >SHA256SUMS)
mv "$work" "$root/day-$stamp"
cd "$root"
if [[ $(date -u +%u) == 7 && ! -d week-${stamp:0:10} ]]; then
  cp -al "day-$stamp" "week-${stamp:0:10}"
fi
prune(){
  local list=("$1"-20??-??-??*)
  while (( ${#list[@]} > $2 )); do
    local dir=${list[0]}
    [[ -d "$dir" && ! -L "$dir" ]] || exit 1
    rm -- "$dir/ci.dump" "$dir/media.tgz" "$dir/SHA256SUMS"
    rmdir "$dir"
    list=("${list[@]:1}")
  done
}
prune day 7
prune week 4
echo "$root/day-$stamp"
