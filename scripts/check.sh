#!/usr/bin/env bash
# Full verification suite. Run before every commit that touches src/.
set -uo pipefail
cd "$(dirname "$0")/.."
fail=0
step() { echo "== $1"; }
step "unit tests";            scripts/test.sh | tail -1 | grep -q ', 0 failed' && echo ok || { echo FAIL; fail=1; }
step "Python port tests (python/)"; scripts/test_py.sh 2>&1 | tail -1 | grep -q '^OK' && echo ok || { scripts/test_py.sh; fail=1; }
step "Python port matches the JavaScript bit for bit (fresh trace)"; if ! scripts/trace.sh .smoke/trace.json.gz > /dev/null; then echo "FAIL: trace page"; fail=1; elif ! SWARMWARS_TRACE=.smoke/trace.json.gz scripts/test_py.sh -k test_libm > /dev/null 2>&1; then inexact=1; echo "SKIP: this browser's Math functions are not correctly rounded, so no bit-exact comparison ($( (command -v chromium || command -v chromium-browser || command -v google-chrome) | xargs -I{} {} --version 2>/dev/null))"; elif SWARMWARS_TRACE=.smoke/trace.json.gz scripts/test_py.sh -k test_equivalence 2>&1 | tail -1 | grep -q '^OK'; then echo ok; else echo "FAIL: a ported JavaScript module changed; port the change to python/ and re-run scripts/trace.sh"; fail=1; fi
step "Python game layer replays browser runs identically (fresh recordings)"; if [ -n "${inexact:-}" ]; then echo "SKIP: browser math not correctly rounded"; elif ! scripts/golden_runs.sh .smoke/runs.json.gz > /dev/null; then echo "FAIL: goldenRuns devtest"; fail=1; elif SWARMWARS_RUNS=.smoke/runs.json.gz scripts/test_py.sh -k TestGoldenRuns 2>&1 | tail -1 | grep -q '^OK'; then echo ok; else echo "FAIL: the Python game layer (game/, research/telemetry.py) no longer matches; port the change and re-run scripts/golden_runs.sh"; fail=1; fi
step "Python Swarm Lab output == browser Swarm Lab output (byte for byte)"; if [ -n "${inexact:-}" ]; then echo "SKIP: browser math not correctly rounded"; elif out=$(scripts/lab_compare.sh "drones=0,4&orders=defend,autoScreen&seeds=3&raiders=4&locusts=12&maxTime=30&set=swarmAxes:2,swarmStagger:3" 2>&1); then echo "$out"; else echo "$out"; echo "FAIL: the Python lab (python/swarmwars/lab.py, research/experiment.py) no longer matches lab/lab.js"; fail=1; fi
step "combat boot";           out=$(scripts/smoke.sh "&wing=4&presim=8" | head -1); echo "$out"; echo "$out" | grep -q '"errors":\[\]' || fail=1
step "flight school boot";    out=$(scripts/smoke.sh "&school&presim=2" | head -1); echo "$out"; echo "$out" | grep -q '"errors":\[\]' || fail=1
step "replay determinism";    out=$(scripts/smoke.sh "&wing=8&comms=degraded&autonomy=adaptive&presim=40&replaycheck" | head -1); echo "$out"; echo "$out" | grep -q '"replayVerified":true' || fail=1
step "autopilot student (Flight School completable)"; scripts/devtest.sh school >/dev/null && echo ok || { scripts/devtest.sh school; fail=1; }
step "study session (4 trials, TLX, bundle replay determinism)"; scripts/devtest.sh study > .smoke/study.json; grep -q '"replayVerified": true' .smoke/study.json && grep -q '"allDroneValue": true' .smoke/study.json && echo ok || { echo FAIL; fail=1; }
step "revealed drone-value protocol (choices, splits, replays)"; scripts/devtest.sh studyRevealed > .smoke/revealed.json; grep -q '"ok": true' .smoke/revealed.json && echo ok || { echo FAIL; fail=1; }
step "D-pad squad commands in every controller layout (combat and Flight School)"; scripts/devtest.sh squadDpad | grep -q '"ok": true' && echo ok || { scripts/devtest.sh squadDpad; fail=1; }
step "mid-fight policy switching (logged, replayed; ignored without the protocol)"; scripts/devtest.sh studyPolicySwitch | grep -q '"ok": true' && echo ok || { echo FAIL; fail=1; }
step "counterfactual study replays (open-loop, orders removed / held 5 s)"; scripts/devtest.sh studyCounterfactual | grep -q '"ok": true' && echo ok || { echo FAIL; fail=1; }
step "LOA study protocol";     scripts/devtest.sh studyLOA | grep -q '"replayVerified": true' && echo ok || { echo FAIL; fail=1; }
step "counterfactual branch replays deterministically"; scripts/devtest.sh branch | grep -q '"replayVerified": true' && echo ok || { echo FAIL; fail=1; }
step "spectated trial == headless lab trial"; scripts/devtest.sh spectateEquiv | grep -q '"allEqual": true' && echo ok || { echo FAIL; fail=1; }
step "Flight School ring course stays inside the training area"; scripts/devtest.sh schoolBounds | grep -q '^ "ok": true$' && echo ok || { scripts/devtest.sh schoolBounds; fail=1; }
step "seed + fly again reproduce the same fight"; scripts/devtest.sh seedRepeat | grep -q '"ok": true' && echo ok || { scripts/devtest.sh seedRepeat; fail=1; }
step "version fingerprint covers every simulation module"; missing=$(for f in src/core/*.js src/flight/*.js src/entities/*.js src/ai/*.js src/combat/*.js src/swarm/*.js; do grep -q "'$f'" src/research/version.js || echo "$f"; done); [ -z "$missing" ] && echo ok || { echo "FAIL: add to SIM_FILES in src/research/version.js: $missing"; fail=1; }
step "swarm lab runs";        scripts/lab.sh "drones=4&orders=defend,screen&seeds=2&raiders=1&locusts=4&maxTime=30" | grep -q "drones= 4 screen" && echo ok || { echo FAIL; fail=1; }
step "override branches reproduce the factual run (trust calibration)"; LAB_TRIALS=.smoke/branchcheck.json scripts/lab.sh "drones=8&orders=autoScreen&raiders=4&locusts=32&seeds=2&branchOverrides=1&branchArms=20&set=swarmDelay:25,overrideOperator:1,overrideHold:20,openingHold:0" > /dev/null; python3 -c "
import json; r = json.load(open('.smoke/branchcheck.json')); f = {x['seed']: x for x in r if x['k'] == -1}; b = [x for x in r if x['k'] >= 0]
assert b and all((x['leaderDamage'], x['dronesLost'], x['time'], x['outcome']) == (f[x['seed']]['leaderDamage'], f[x['seed']]['dronesLost'], f[x['seed']]['time'], f[x['seed']]['outcome']) for x in b)" && echo ok || { echo FAIL; fail=1; }
step "tempo shift of 0 s reproduces the factual run (value-of-tempo harness)"; LAB_TRIALS=.smoke/tempocheck.json scripts/lab.sh "drones=8&orders=autoScreen&raiders=4&locusts=32&seeds=2&maxTime=90&tempoShift=0&set=swarmDelay:25" > /dev/null; python3 -c "
import json; r = json.load(open('.smoke/tempocheck.json')); f = {x['seed']: x for x in r if x['dt'] is None}; z = [x for x in r if x['dt'] == 0]
assert z and all((x['leaderDamage'], x['dronesLost'], x['time'], x['ooda']['order']) == (f[x['seed']]['leaderDamage'], f[x['seed']]['dronesLost'], f[x['seed']]['time'], f[x['seed']]['ooda']['order']) for x in z)" && echo ok || { echo FAIL; fail=1; }
step "holding any automation decision for 0 s reproduces the factual run (decision-criticality harness)"; LAB_TRIALS=.smoke/critcheck.json scripts/lab.sh "drones=8&orders=autoScreen&raiders=4&locusts=32&seeds=2&maxTime=90&criticality=0&set=swarmDelay:25" > /dev/null; python3 -c "
import json; r = json.load(open('.smoke/critcheck.json')); f = {x['seed']: x for x in r if x['k'] == 0}; b = [x for x in r if x['k'] > 0]
assert b and all((x['leaderDamage'], x['dronesLost'], x['time']) == (f[x['seed']]['leaderDamage'], f[x['seed']]['dronesLost'], f[x['seed']]['time']) for x in b)" && echo ok || { echo FAIL; fail=1; }
step "an opening hold of 3 s equals holding the first decision 3 s (opening-hold rule)"; LAB_TRIALS=.smoke/ohcheck.json scripts/lab.sh "drones=8&orders=autoScreen&raiders=4&locusts=32&seeds=2&maxTime=60&sweepParam=openingHold&sweepValues=3&set=swarmDelay:25" > /dev/null; LAB_TRIALS=.smoke/ohcheck2.json scripts/lab.sh "drones=8&orders=autoScreen&raiders=4&locusts=32&seeds=2&maxTime=60&criticality=3&set=swarmDelay:25,openingHold:0" > /dev/null; python3 -c "
import json; a = {x['seed']: x for x in json.load(open('.smoke/ohcheck.json'))}; b = [x for x in json.load(open('.smoke/ohcheck2.json')) if x['k'] == 1 and x['to'] == 'attack']
assert b and all((x['leaderDamage'], x['dronesLost'], x['time']) == (a[x['seed']]['leaderDamage'], a[x['seed']]['dronesLost'], a[x['seed']]['time']) for x in b)" && echo ok || { echo FAIL; fail=1; }
[ $fail = 0 ] && echo "ALL CHECKS PASSED" || { echo "CHECKS FAILED"; exit 1; }
