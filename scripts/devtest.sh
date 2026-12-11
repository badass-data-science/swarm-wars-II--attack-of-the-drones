#!/usr/bin/env bash
# Run a scripted gameplay test (tests/devtests.js) in headless Chromium.
# Usage: scripts/devtest.sh school
set -euo pipefail
cd "$(dirname "$0")/.."
PORT=${PORT:-$(python3 scripts/free_port.py 8769)}  # its own port, or a free one if another run holds it
CHROME=$(command -v chromium || command -v chromium-browser || command -v google-chrome)
python3 -m http.server "$PORT" --bind 127.0.0.1 >/dev/null 2>&1 &
SRV=$!
trap 'kill $SRV 2>/dev/null; wait $SRV 2>/dev/null || true' EXIT  # wait, so the next run finds the port free
sleep 0.7
$CHROME --headless=new --no-sandbox --use-angle=swiftshader --enable-unsafe-swiftshader --window-size=800,450 --virtual-time-budget=600000 --dump-dom "http://127.0.0.1:$PORT/index.html?nobloom&seed=7&devtest=${1:-school}" 2>/dev/null \
  | grep -o '<pre id="devtest">[^<]*' | sed 's/<pre id="devtest">//' | python3 -c "
import json,sys
r=json.loads(sys.stdin.read() or 'null')
if isinstance(r,list):
  for x in r: print(('PASS' if x['ok'] else 'FAIL'), f\"{x['lesson']:<30} {x['t']:>6}s\", '' if x['ok'] else x)
  sys.exit(0 if all(x['ok'] for x in r) else 1)
print(json.dumps(r, indent=1)); sys.exit(0 if isinstance(r, dict) and not r.get('error') else 2)
"
