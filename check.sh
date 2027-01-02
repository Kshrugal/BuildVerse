#!/bin/bash
set -eu
cd "$(dirname "$0")"
python3 -m compileall -q -l .
for script in public/*.js; do engines/bin/node --check "$script"; done
engines/bin/node test.js
for script in *.sh; do bash -n "$script"; done
python3 -m unittest test_rank test_combat test_concurrency test_simcache
