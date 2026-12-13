#!/usr/bin/env bash
# Python tests (tests/): unit tests, the gameplay checks, the lab's harness identities, the front end's
# controls, and bit-for-bit equivalence with the reference outputs in tests/golden/. Needs the package's
# analysis and frontend extras (gmpy2, NumPy, pandas, SciPy, matplotlib, Panda3D: pip install -e ".[all]");
# without them in python3, runs through uv. Extra args go to unittest.
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONPATH="$PWD/src${PYTHONPATH:+:$PYTHONPATH}"
if python3 -c 'import gmpy2, numpy, pandas, scipy, matplotlib, panda3d' 2>/dev/null; then
  python3 -m unittest discover -s tests -t . "$@"
elif command -v uv >/dev/null; then
  uv run --quiet --no-project --with-editable ".[analysis,frontend]" python -m unittest discover -s tests -t . "$@"
else
  echo "dependencies missing: pip install -e '.[all]' (or install uv)"; exit 2
fi
