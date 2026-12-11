#!/usr/bin/env bash
# Run a Swarm Lab experiment headless and print per-cell summaries (JSON).
# Usage: scripts/lab.sh "drones=0,4,8&orders=defend&seeds=4&raiders=6"
set -euo pipefail
cd "$(dirname "$0")/.."
PORT=${PORT:-$(python3 scripts/free_port.py 8767)}  # its own port, or a free one if another run holds it
CHROME=$(command -v chromium || command -v chromium-browser || command -v google-chrome)
python3 -m http.server "$PORT" --bind 127.0.0.1 >/dev/null 2>&1 &
SRV=$!
trap 'kill $SRV 2>/dev/null; wait $SRV 2>/dev/null || true' EXIT  # wait, so the next run finds the port free
sleep 0.7
DOM=$($CHROME --headless=new --no-sandbox --virtual-time-budget=600000 --dump-dom "http://127.0.0.1:$PORT/lab/index.html?auto&${1:-}" 2>/dev/null)
# LAB_TRIALS=path: also save per-trial rows (seed, outcome, damage, drones lost, …) as JSON.
if [ -n "${LAB_TRIALS:-}" ]; then echo "$DOM" | grep -o '<pre id="labtrials"[^>]*>[^<]*' | sed 's/<pre[^>]*>//' > "$LAB_TRIALS"; fi
# LAB_OUT=dir: save labresult.json, labpaired.json and labtrials.json (what python -m swarmwars.lab --out writes).
if [ -n "${LAB_OUT:-}" ]; then
  mkdir -p "$LAB_OUT"
  for id in labresult labpaired labtrials; do
    txt=$(echo "$DOM" | grep -o "<pre id=\"$id\"[^>]*>[^<]*" | sed 's/<pre[^>]*>//' || true)
    if [ -n "$txt" ]; then printf '%s' "$txt" | python3 -c 'import html,sys; sys.stdout.write(html.unescape(sys.stdin.read()))' > "$LAB_OUT/$id.json"; fi
  done
fi
echo "$DOM" | grep -o '<pre id="labpaired"[^>]*>[^<]*' | sed 's/<pre[^>]*>//' | python3 -c "
import json,sys
raw=sys.stdin.read()
if raw.strip():
  print('-- paired vs baseline (McNemar exact; Δ = cond − base, 95% t-CI)')
  # An interval with too few pairs is null in the JSON; print it as nan, as the Python lab does.
  for r in json.loads(raw, object_hook=lambda d: {k: float('nan') if v is None else v for k, v in d.items()}):
    dt=r['dTime']; dd=r['dLeaderDamage']
    print(f\"  {r['cell']:<34} pairs={r['n']} wins b/c={r['aOnlyWins']}/{r['bOnlyWins']} p={r['pMcNemar']:.3f} survival b/c={r['aOnlySurv']}/{r['bOnlySurv']} p={r['pSurvival']:.3f}  dTime={dt['mean']:+.1f}s [{dt['lo']:+.1f},{dt['hi']:+.1f}]  dDmg={dd['mean']:+.1f} [{dd['lo']:+.1f},{dd['hi']:+.1f}]\" + (f\"  dContacts={r['dContacts']['mean']:+.2f} [{r['dContacts']['lo']:+.2f},{r['dContacts']['hi']:+.2f}] dNear={r['dNearMisses']['mean']:+.1f} [{r['dNearMisses']['lo']:+.1f},{r['dNearMisses']['hi']:+.1f}]\" if 'dContacts' in r else '') + (f\"  dDronesLost={r['dDronesLost']['mean']:+.2f} [{r['dDronesLost']['lo']:+.2f},{r['dDronesLost']['hi']:+.2f}]\" if 'dDronesLost' in r else ''))
" || true
echo "$DOM" | grep -o '<pre id="labresult"[^>]*>[^<]*' | sed 's/<pre[^>]*>//' | python3 -c "
import json,sys
rows=json.loads(sys.stdin.read() or '[]')
for r in rows:
  print(f\"{('sweep='+str(r['sweep'])+' ') if r.get('sweep') is not None else ''}drones={r['drones']:>2} {r['order']:<7} {r.get('comms','ideal'):<9} n={r['n']} win={r['winRate']:.0%} [{r['winCI'][0]:.0%}-{r['winCI'][1]:.0%}] loss={r['lossRate']:.0%} [{r['lossCI'][0]:.0%}-{r['lossCI'][1]:.0%}] tWin={r['timeToWin'] if r['timeToWin'] is not None else float('nan'):.1f}s dronesLost={r['dronesLost']:.1f} leaderDmg={r['leaderDamage']:.0f} droneKillShare={r['droneKillShare']:.0%} glocs={r['glocs']:.2f} accB={r.get('accBlue',0):.1%} accR={r.get('accRed',0):.1%} autoSw={r.get('autoDecisions',0):.1f} props={r.get('proposals',0):.1f} contacts={r.get('contacts',0):.2f} ({r.get('contactTrials',0):.0%} of fights) near={r.get('nearMisses',0):.1f} safety={r.get('safetyOverrides',0):.1f} hold={r.get('holdFires',0):.0f} rammed={r.get('rammed',0):.2f}\")
"
