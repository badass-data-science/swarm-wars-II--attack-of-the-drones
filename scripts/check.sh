#!/usr/bin/env bash
# Full verification suite. Run before every commit; gate commits on its exit code:
#   if scripts/check.sh > .smoke/check.log 2>&1; then git commit …; fi
# The Python tests hold the simulation to the golden outputs the browser recorded before the JavaScript was
# retired (python/tests/golden/), fly the game's scripted gameplay checks, run the study protocols and the lab's
# harness identities; the steps after them exercise the command-line tools and, with a display, the renderer.
set -uo pipefail
cd "$(dirname "$0")/.."
mkdir -p .smoke
fail=0
step() { echo "== $1"; }
PY=(python3)
python3 -c 'import gmpy2, numpy, pandas, scipy' 2>/dev/null \
  || PY=(uv run --quiet --no-project --with-requirements python/requirements.txt python)

step "Python tests (unit, golden equivalence, gameplay, studies, lab identities, front-end controls)"
if out=$(scripts/test_py.sh 2>&1) && echo "$out" | tail -1 | grep -q '^OK'; then echo "$out" | tail -1; else echo "$out" | tail -40; echo FAIL; fail=1; fi

step "Swarm Lab from the command line"
scripts/lab_py.sh --quiet "drones=4&orders=defend,screen&seeds=2&raiders=1&locusts=4&maxTime=30" | grep -q "drones= 4 screen" \
  && echo ok || { echo FAIL; fail=1; }

step "counterfactual study replays from the command line (reproduce the stored trials)"
"${PY[@]}" -c "
import gzip, json
d = json.load(gzip.open('python/tests/golden/runs.json.gz', 'rt'))
json.dump(d['studies'][0]['bundle'], open('.smoke/cf_bundle.json', 'w'))" \
  && scripts/counterfactuals.py .smoke/cf_bundle.json > .smoke/cf.json \
  && python3 -c "
import json; rows = json.load(open('.smoke/cf.json'))[0]
assert rows and all(r['same']['verified'] is True and r['same']['damage'] == r['factual']['damage'] for r in rows)" \
  && echo ok || { echo FAIL; fail=1; }

step "analysis scripts compile"
python3 -m py_compile analysis/*.py && echo ok || { echo FAIL; fail=1; }

step "front end renders offscreen (Panda3D)"
if [ -z "${DISPLAY:-}" ]; then
  echo "SKIP: no display (OpenGL) here"
elif out=$(scripts/play_py.sh --offscreen --presim 30 --screenshot .smoke/py.png 2>&1) && [ -s .smoke/py.png ]; then
  echo "$out" | tail -1
  SWARMWARS_OFFSCREEN=1 scripts/test_py.sh -k test_session > .smoke/session.log 2>&1 && echo "study session screens ok" \
    || { cat .smoke/session.log; echo FAIL; fail=1; }
else
  echo "$out" | tail -5; echo FAIL; fail=1
fi

[ $fail = 0 ] && echo "ALL CHECKS PASSED" || { echo "CHECKS FAILED"; exit 1; }
