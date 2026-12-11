#!/usr/bin/env bash
# The Swarm Lab notebook (python/notebooks/swarm_lab.ipynb) in JupyterLab: the lab page's form, tables, ▶ watch
# buttons and publication figures. Needs python/requirements.txt + requirements-notebook.txt (through uv if missing).
# Extra args go to `jupyter lab` (e.g. --no-browser --port 8890).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
export PYTHONPATH="$ROOT/python${PYTHONPATH:+:$PYTHONPATH}"
NB="$ROOT/python/notebooks/swarm_lab.ipynb"
if python3 -c 'import gmpy2, numpy, pandas, scipy, matplotlib, ipywidgets, jupyterlab' 2>/dev/null; then
  exec python3 -m jupyter lab "$NB" "$@"
elif command -v uv >/dev/null; then
  exec uv run --quiet --no-project --with-requirements "$ROOT/python/requirements.txt" \
    --with-requirements "$ROOT/python/requirements-notebook.txt" jupyter lab "$NB" "$@"
else
  echo "dependencies missing: pip install -r python/requirements.txt -r python/requirements-notebook.txt (or install uv)"; exit 2
fi
