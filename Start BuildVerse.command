#!/bin/zsh
set -e
cd "${0:A:h}"
if [[ "$(uname -sm)" != 'Darwin arm64' ]]; then
  echo "BuildVerse currently requires an Apple Silicon Mac."
  exit 1
fi
if [[ ! -x engines/seeded || ! -x engines/bin/node || ! -f engines/fribbels/.leaderboard-build/runLeaderboard.js ]]; then
  echo "Installing the simulation engines. This takes several minutes on first launch."
  bash setup-engines.sh
elif ! cmp -s run.ts engines/fribbels/src/buildverse.ts || [[ run.ts -nt engines/fribbels/.leaderboard-build/runLeaderboard.js ]]; then
  bash build-engine.sh
fi
if [[ seeded.go -nt engines/seeded ]]; then
  bash build-seeded.sh
fi
exec python3 server.py --open
