#!/usr/bin/env bash
# Python tests (python/tests): unit tests, the gameplay checks, the lab's harness identities, the front end's
# controls, and bit-for-bit equivalence with the reference outputs in python/tests/golden/. Needs
# python/requirements.txt and requirements-frontend.txt (gmpy2, NumPy, pandas, SciPy, Panda3D); without them in
# python3, runs through uv. Extra args go to unittest.
set -euo pipefail
cd "$(dirname "$0")/.."
if python3 -c 'import gmpy2, numpy, pandas, scipy, panda3d' 2>/dev/null; then
  python3 -m unittest discover -s python/tests -t python "$@"
elif command -v uv >/dev/null; then
  uv run --quiet --no-project --with-requirements python/requirements.txt \
    --with-requirements python/requirements-frontend.txt python -m unittest discover -s python/tests -t python "$@"
else
  echo "dependencies missing: pip install -r python/requirements.txt -r python/requirements-frontend.txt (or install uv)"; exit 2
fi
