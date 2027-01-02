#!/bin/bash
# Build the Linux engines for the hosted image: gcsim with seeded draws, Node,
# and the Fribbels benchmark bundle. Output goes to $OUT in the runtime layout.
set -euo pipefail
SRC=${SRC:-/src}
WORK=${WORK:-/build}
OUT=${OUT:-/out}
GO_SHA=174b28eaedab04ef98bf14ee72d24122d14f66fcde618c76028b61d9f88fff91
NODE_SHA=714f352a7539c5ce09af15e440cbaadbe935bb23ba23fcee66b066d00a063822
rm -rf "$OUT/engines"
mkdir -p "$WORK" "$OUT/engines"
cd "$WORK"
checkout(){
  if [ ! -d "$1" ]; then
    git init -q "$1"
    git -C "$1" fetch -q --depth=1 "https://github.com/$2.git" "$3"
    git -C "$1" checkout -q --detach FETCH_HEAD
  fi
  test "$(git -C "$1" rev-parse HEAD)" = "$3"
}
[ -f go.tgz ] || curl -fsSL https://go.dev/dl/go1.27.5.linux-amd64.tar.gz -o go.tgz
echo "$GO_SHA  go.tgz" | sha256sum -c -
[ -x go/bin/go ] || tar xzf go.tgz
[ -f node.tgz ] || curl -fsSL https://nodejs.org/dist/v26.6.0/node-v26.6.0-linux-x64.tar.gz -o node.tgz
echo "$NODE_SHA  node.tgz" | sha256sum -c -
mkdir -p node && tar xzf node.tgz -C node --strip-components=1
export PATH="$WORK/node/bin:$WORK/go/bin:$PATH" GOTELEMETRY=off GOFLAGS=-mod=readonly CGO_ENABLED=0
checkout fribbels fribbels/hsr-optimizer 56c2d970d4a260047a5aa11bc257174734efb879
checkout gcsource genshinsim/gcsim f5fcd806d62a716db6ea22f5fe4c5b8bdfa7e451
mkdir -p deps tools
cp "$SRC"/locks/deps/*.json deps/
cp "$SRC"/locks/tools/*.json tools/
npm ci -s --prefix deps --ignore-scripts --legacy-peer-deps --omit=dev --no-audit --no-fund
npm ci -s --prefix tools --ignore-scripts --legacy-peer-deps --no-audit --no-fund
ln -sfn deps/node_modules node_modules
(cd gcsource && go build -trimpath -ldflags="-s -w" -o "$OUT/engines/seeded" "$SRC/seeded.go")
cd fribbels
cp "$SRC/run.ts" src/buildverse.ts
sed "s@src/leaderboard/runLeaderboard.ts@src/buildverse.ts@; /'runPreFilterAnalysis'/d; /'workers\/profileWorkerThread'/d; s@import { defineConfig } from 'vite'@const defineConfig = x => x@" vite.leaderboard.config.ts > vite.buildverse.config.ts
node ../tools/node_modules/vite/bin/vite.js build --config vite.buildverse.config.ts --configLoader native --logLevel warn
cd "$WORK"
# Runtime layout: only what combat.py, accounts.py, benchmark.py and server.py read.
mkdir -p "$OUT/engines/bin" "$OUT/engines/fribbels/src/data" "$OUT/engines/fribbels/src/lib/scoring" "$OUT/engines/fribbels/public/assets"
cp node/bin/node "$OUT/engines/bin/node"
mkdir -p "$OUT/engines/fribbels/.leaderboard-build"
cp fribbels/.leaderboard-build/runLeaderboard.js "$OUT/engines/fribbels/.leaderboard-build/"
cp fribbels/src/data/game_data.json "$OUT/engines/fribbels/src/data/"
cp fribbels/src/lib/scoring/dpsScore.ts "$OUT/engines/fribbels/src/lib/scoring/"
cp -r fribbels/public/assets/icon fribbels/public/assets/image "$OUT/engines/fribbels/public/assets/"
# Bare imports left in the bundle, plus their dependencies.
ROOTS=$(grep -oE "^import .* from \"[^\".][^\"]*\"" fribbels/.leaderboard-build/runLeaderboard.js | sed -E 's/.*from "([^"]+)"/\1/' | grep -v '^node:' | sed -E 's|^((@[^/]+/)?[^/]+).*|\1|' | sort -u)
node "$SRC/docker/runtime-modules.js" deps/node_modules "$OUT/engines/node_modules" $ROOTS
for d in ui/packages/ui/src/data pkg/shortcut scripts/golden/configs internal/characters; do
  mkdir -p "$OUT/engines/gcsource/$d" && cp -r gcsource/$d/. "$OUT/engines/gcsource/$d/"
done

cp fribbels/src/data/sample-save.json "$OUT/sample-save.json"
