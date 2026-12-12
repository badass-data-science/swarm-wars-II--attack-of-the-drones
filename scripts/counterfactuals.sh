#!/usr/bin/env bash
# Re-simulate every trial of study bundles open-loop: unchanged, wing orders removed,
# every order held 5 s. Writes one JSON array per bundle (input to analysis/human_trust.py).
# Usage: scripts/counterfactuals.sh bundle.json [more.json …] > counterfactuals.json
set -euo pipefail
cd "$(dirname "$0")/.."
PORT=${PORT:-$(python3 scripts/free_port.py 8771)}  # its own port, or a free one if another run holds it
CHROME=$(command -v chromium || command -v chromium-browser || command -v google-chrome)
mkdir -p .smoke/cf
python3 -m http.server "$PORT" --bind 127.0.0.1 >/dev/null 2>&1 &
SRV=$!
trap 'kill $SRV 2>/dev/null; wait $SRV 2>/dev/null || true' EXIT  # wait, so the next run finds the port free
sleep 0.7
echo "["
first=1
for b in "$@"; do
  name=$(basename "$b"); cp "$b" ".smoke/cf/$name"
  out=$($CHROME --headless=new --no-sandbox --use-angle=swiftshader --enable-unsafe-swiftshader --window-size=800,450 --virtual-time-budget=600000 --dump-dom "http://127.0.0.1:$PORT/index.html?nobloom&counterfactuals=$name" 2>/dev/null | grep -o '<pre id="counterfactuals">[^<]*' | sed 's/<pre id="counterfactuals">//')
  [ $first = 1 ] || echo ","; first=0
  echo "$out"
done
echo "]"
