#!/bin/bash
set -eu
cd "$HOME/mapmytree-stage"
build() {
  if [ ! -d "$1" ]; then git clone "https://github.com/OpenTreeMap/$1"; fi
  git -C "$1" checkout --detach "$2"
  docker build -f "/opt/mapmytree/deployment/Dockerfile.$3" -t "mapmytree-$3:local" "$1"
}
build otm-ecoservice 043deffec7d91d6f25852b36674acee2b93176b0 eco >eco.log 2>&1 &
pid=$!
build otm-tiler f0b625e65af73fe72d216234861cb2c775ece5b1 tiles >tiles.log 2>&1
wait "$pid"
