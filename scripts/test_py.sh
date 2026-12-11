#!/usr/bin/env bash
# Python port tests (python/tests): unit tests and bit-for-bit equivalence with the JavaScript
# reference trace. Needs python/requirements.txt (gmpy2, NumPy, pandas, SciPy); without them in python3, runs through uv.
# SWARMWARS_TRACE=path compares with a fresh trace (scripts/trace.sh). Extra args go to unittest.
set -euo pipefail
cd "$(dirname "$0")/.."
if python3 -c 'import gmpy2, numpy, pandas, scipy' 2>/dev/null; then
  python3 -m unittest discover -s python/tests -t python "$@"
elif command -v uv >/dev/null; then
  uv run --quiet --no-project --with-requirements python/requirements.txt python -m unittest discover -s python/tests -t python "$@"
else
  echo "dependencies missing: pip install -r python/requirements.txt (or install uv)"; exit 2
fi
