#!/usr/bin/env bash
# The Swarm Lab notebook (notebooks/swarm_lab.ipynb) in JupyterLab: the lab page's form, tables, ▶ watch
# buttons and publication figures. Needs the notebook extra (pip install -e ".[notebook]"; through uv if missing).
# Extra args go to `jupyter lab` (e.g. --no-browser --port 8890).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
export PYTHONPATH="$ROOT/src${PYTHONPATH:+:$PYTHONPATH}"
NB="$ROOT/notebooks/swarm_lab.ipynb"
if python3 -c 'import gmpy2, numpy, pandas, scipy, matplotlib, ipywidgets, jupyterlab' 2>/dev/null; then
  exec python3 -m jupyter lab "$NB" "$@"
elif command -v uv >/dev/null; then
  exec uv run --quiet --no-project --with-editable "$ROOT[notebook]" jupyter lab "$NB" "$@"
else
  echo "dependencies missing: pip install -e '.[notebook]' (or install uv)"; exit 2
fi
