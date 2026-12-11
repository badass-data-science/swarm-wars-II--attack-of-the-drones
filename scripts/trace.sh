#!/usr/bin/env bash
# Record reference traces from the JavaScript simulation for the Python port (tests/trace/).
# Writes python/tests/golden/trace.json.gz (gzipped JSON); the Python tests (scripts/pytest.sh) replay the
# same inputs and require identical numbers. Re-run after any change to a ported JS module.
set -euo pipefail
cd "$(dirname "$0")/.."
PORT=${PORT:-$(python3 scripts/free_port.py 8768)}  # its own port, or a free one if another run holds it
OUT=${1:-python/tests/golden/trace.json.gz}
QUERY=${2:-}   # e.g. "swarmSeed=11&ticks=60": every ship every tick of one swarm run (diagnosis)
CHROME=$(command -v chromium || command -v chromium-browser || command -v google-chrome)
python3 -m http.server "$PORT" --bind 127.0.0.1 >/dev/null 2>&1 &
SRV=$!
trap 'kill $SRV 2>/dev/null; wait $SRV 2>/dev/null || true' EXIT  # wait, so the next run finds the port free
sleep 0.7
DOM=$($CHROME --headless=new --no-sandbox --virtual-time-budget=60000 --dump-dom "http://127.0.0.1:$PORT/tests/trace/index.html?$QUERY" 2>/dev/null)
echo "$DOM" | grep -o '<pre id="trace">[^<]*' | sed 's/<pre id="trace">//' | python3 -c "
import gzip, html, json, sys
raw = html.unescape(sys.stdin.read())
if not raw.strip():
    sys.exit('NO TRACE (module load error?)')
d = json.loads(raw)
if 'error' in d:
    sys.exit('trace page failed: ' + d['error'])
with gzip.open(sys.argv[1], 'wt', compresslevel=9) as f:
    json.dump(d, f, separators=(',', ':'))
print(f\"wrote {sys.argv[1]} (simVersion {d.get('simVersion')})\")
" "$OUT"
