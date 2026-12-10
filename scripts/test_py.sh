#!/usr/bin/env bash
# Python port tests (python/tests): unit tests and bit-for-bit equivalence with the JavaScript
# reference trace. Stdlib only. SWARMWARS_TRACE=path compares with a fresh trace (scripts/trace.sh).
set -euo pipefail
cd "$(dirname "$0")/.."
python3 -m unittest discover -s python/tests -t python "$@"
