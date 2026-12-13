#!/usr/bin/env bash
# The Swarm Lab (python -m swarmwars.lab): the browser lab's query language and printed summary, trials run
# in parallel. Usage: scripts/lab_py.sh "drones=0,4,8&orders=defend&seeds=4" [--jobs N] [--out DIR]
# --out DIR writes labresult.json, labpaired.json and labtrials.json (in the browser lab's formats).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
export PYTHONPATH="$ROOT/python${PYTHONPATH:+:$PYTHONPATH}"
if python3 -c 'import gmpy2, numpy, pandas, scipy' 2>/dev/null; then
  exec python3 -m swarmwars.lab "$@"
elif command -v uv >/dev/null; then
  exec uv run --quiet --no-project --with-requirements "$ROOT/python/requirements.txt" python -m swarmwars.lab "$@"
else
  echo "dependencies missing: pip install -r python/requirements.txt (or install uv)"; exit 2
fi
