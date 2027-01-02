#!/bin/bash
set -eu
cd "$(dirname "$0")"
python3 -c 'import ast,pathlib; [ast.parse(f.read_text(),filename=str(f)) for f in pathlib.Path(".").glob("*.py")]'
for script in public/*.js; do engines/bin/node --check "$script"; done
engines/bin/node test.js
for script in *.sh; do bash -n "$script"; done
python3 -m unittest -v test_runtime test_parity test_rank test_combat test_concurrency test_simcache
