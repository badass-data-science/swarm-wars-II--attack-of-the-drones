#!/usr/bin/env bash
# Full verification suite. Run before every commit that touches src/.
set -uo pipefail
cd "$(dirname "$0")/.."
fail=0
step() { echo "== $1"; }
step "unit tests";            scripts/test.sh | tail -1 | grep -q ', 0 failed' && echo ok || { echo FAIL; fail=1; }
step "combat boot";           out=$(scripts/smoke.sh "&wing=4&presim=8" | head -1); echo "$out"; echo "$out" | grep -q '"errors":\[\]' || fail=1
step "flight school boot";    out=$(scripts/smoke.sh "&school&presim=2" | head -1); echo "$out"; echo "$out" | grep -q '"errors":\[\]' || fail=1
step "replay determinism";    out=$(scripts/smoke.sh "&wing=8&comms=degraded&autonomy=adaptive&presim=40&replaycheck" | head -1); echo "$out"; echo "$out" | grep -q '"replayVerified":true' || fail=1
step "autopilot student (Flight School completable)"; scripts/devtest.sh school >/dev/null && echo ok || { scripts/devtest.sh school; fail=1; }
step "study session (4 trials, TLX, bundle replay determinism)"; scripts/devtest.sh study | grep -q '"replayVerified": true' && echo ok || { echo FAIL; fail=1; }
step "LOA study protocol";     scripts/devtest.sh studyLOA | grep -q '"replayVerified": true' && echo ok || { echo FAIL; fail=1; }
step "counterfactual branch replays deterministically"; scripts/devtest.sh branch | grep -q '"replayVerified": true' && echo ok || { echo FAIL; fail=1; }
step "spectated trial == headless lab trial"; scripts/devtest.sh spectateEquiv | grep -q '"allEqual": true' && echo ok || { echo FAIL; fail=1; }
step "swarm lab runs";        scripts/lab.sh "drones=4&orders=defend,screen&seeds=2&raiders=1&locusts=4&maxTime=30" | grep -q "drones= 4 screen" && echo ok || { echo FAIL; fail=1; }
[ $fail = 0 ] && echo "ALL CHECKS PASSED" || { echo "CHECKS FAILED"; exit 1; }
