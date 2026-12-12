#!/usr/bin/env bash
# Record reference game runs for the Python port (tests/devtests.js goldenRuns): recordings flown in the real
# game, their replays' results and telemetry. Writes python/tests/golden/runs.json.gz (or $1); the Python tests
# (python/tests/test_game.py) replay the recordings and require identical results. Re-run after changing a
# ported module of the game layer (Game.js simulation side, Waves.js, Telemetry.js, Replay.js).
set -euo pipefail
cd "$(dirname "$0")/.."
PORT=${PORT:-$(python3 scripts/free_port.py 8770)}  # its own port, or a free one if another run holds it
OUT=${1:-python/tests/golden/runs.json.gz}
CHROME=$(command -v chromium || command -v chromium-browser || command -v google-chrome)
python3 -m http.server "$PORT" --bind 127.0.0.1 >/dev/null 2>&1 &
SRV=$!
trap 'kill $SRV 2>/dev/null; wait $SRV 2>/dev/null || true' EXIT  # wait, so the next run finds the port free
sleep 0.7
$CHROME --headless=new --no-sandbox --use-angle=swiftshader --enable-unsafe-swiftshader --window-size=400,225 --virtual-time-budget=900000 --dump-dom "http://127.0.0.1:$PORT/index.html?nobloom&seed=7&devtest=goldenRuns" 2>/dev/null \
  | grep -o '<pre id="devtest">[^<]*' | sed 's/<pre id="devtest">//' | python3 -c "
import gzip, html, json, sys
raw = html.unescape(sys.stdin.read())
if not raw.strip():
    sys.exit('NO OUTPUT (page or module load error?)')
d = json.loads(raw)
if 'error' in d:
    sys.exit('goldenRuns failed: ' + d['error'])
with gzip.open(sys.argv[1], 'wt', compresslevel=9) as f:
    json.dump(d, f, separators=(',', ':'))
print(f\"wrote {sys.argv[1]}: {len(d['runs'])} runs, replays verified: {[r['same']['verified'] for r in d['runs']]}\")
" "$OUT"
