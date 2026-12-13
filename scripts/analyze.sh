#!/usr/bin/env bash
# Run an analysis script (analysis/<name>.py) with the scientific stack it needs (NumPy, SciPy, pandas: the
# package's analysis extra, pip install -e ".[analysis]"). Uses python3 if it has them, otherwise uv.
#   scripts/analyze.sh followups_s9 all .smoke/s9
#   scripts/analyze.sh analyze_study bundles/*.json -o out/
set -euo pipefail
cd "$(dirname "$0")/.."
[ $# -ge 1 ] || { sed -n '2,5p' "$0" | sed 's/^# \{0,1\}//'; exit 2; }
name=${1%.py}; name=${name#analysis/}; shift
if python3 -c 'import numpy, pandas, scipy' 2>/dev/null; then
  exec python3 "analysis/$name.py" "$@"
elif command -v uv >/dev/null; then
  exec uv run --quiet --no-project --with-editable ".[analysis]" python "analysis/$name.py" "$@"
else
  echo "dependencies missing: pip install -e '.[analysis]' (or install uv)"; exit 2
fi
