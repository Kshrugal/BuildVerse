#!/bin/sh
set -e
cd "$(dirname "$0")/engines/fribbels"
cp ../../run.ts src/buildverse.ts
sed "s@src/leaderboard/runLeaderboard.ts@src/buildverse.ts@; /'runPreFilterAnalysis'/d; /'workers\/profileWorkerThread'/d; s@import { defineConfig } from 'vite'@const defineConfig = x => x@" vite.leaderboard.config.ts > vite.buildverse.config.ts
../bin/node ../tools/node_modules/vite/bin/vite.js build --config vite.buildverse.config.ts --configLoader native
../bin/node .leaderboard-build/runLeaderboard.js weights > ../../hsr-weights.json
../bin/node .leaderboard-build/runLeaderboard.js mains > ../../hsr-mains.json
