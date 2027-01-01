#!/bin/bash
# Recreate the ignored local dependencies on an Apple Silicon Mac.
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p engines/{deps,tools}
cp locks/deps/*.json engines/deps/
cp locks/tools/*.json engines/tools/
cd engines
checkout(){
  if [ ! -d "$1" ]; then
    git init -q "$1"
    git -C "$1" fetch --depth=1 "https://github.com/$2.git" "$3"
    git -C "$1" checkout --detach FETCH_HEAD
  fi
  test "$(git -C "$1" rev-parse HEAD)" = "$3"
}
checkout fribbels fribbels/hsr-optimizer 56c2d970d4a260047a5aa11bc257174734efb879
checkout gcsource genshinsim/gcsim f5fcd806d62a716db6ea22f5fe4c5b8bdfa7e451
if [ ! -f gcsim ]; then
  curl -fLsS https://github.com/genshinsim/gcsim/releases/download/v2.52.1/gcsim_darwin_arm64 -o gcsim
fi
echo '87c71a668385045bbc82018226a1cd2e41793341c9add2bbf1cbef88f8607b47  gcsim' | shasum -a 256 -c -
chmod +x gcsim
if [ ! -f node.tgz ]; then
  curl -fLsS https://nodejs.org/dist/v26.6.0/node-v26.6.0-darwin-arm64.tar.gz -o node.tgz
fi
echo '75480cd43b6fcb35d8e772dd18983fbd9f691b2f03b1c94393206098e9944b5e  node.tgz' | shasum -a 256 -c -
tar xzf node.tgz --strip-components=1 node-v26.6.0-darwin-arm64/bin/node node-v26.6.0-darwin-arm64/lib/node_modules/npm
export PATH="$PWD/bin:$PATH"
node lib/node_modules/npm/bin/npm-cli.js ci --prefix deps --ignore-scripts --legacy-peer-deps --omit=dev --no-audit --no-fund
node lib/node_modules/npm/bin/npm-cli.js ci --prefix tools --ignore-scripts --legacy-peer-deps --no-audit --no-fund
test -e node_modules || ln -s deps/node_modules node_modules
cd ..
sh build-engine.sh
bash build-seeded.sh
python3 test_combat.py
