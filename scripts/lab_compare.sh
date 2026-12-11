#!/usr/bin/env bash
# Run a Swarm Lab query in the browser (scripts/lab.sh) and in Python (scripts/lab_py.sh) and require identical
# output: labresult.json, labpaired.json, labtrials.json and the printed summary. Exit 1 on any difference.
# Usage: scripts/lab_compare.sh "<query>" [outdir]   (outdir default .smoke/labcompare)
set -uo pipefail
cd "$(dirname "$0")/.."
Q=${1:?query}
D=${2:-.smoke/labcompare}
rm -rf "$D"; mkdir -p "$D"
LAB_OUT="$D/js" scripts/lab.sh "$Q" > "$D/js.txt" 2>&1 || { echo "FAIL: browser lab"; exit 1; }
scripts/lab_py.sh --quiet --out "$D/py" "$Q" > "$D/py.txt" 2>&1 || { echo "FAIL: Python lab"; cat "$D/py.txt"; exit 1; }
fail=0
for f in labresult labpaired labtrials; do
  if [ -f "$D/js/$f.json" ] || [ -f "$D/py/$f.json" ]; then
    if ! cmp -s "$D/js/$f.json" "$D/py/$f.json"; then echo "DIFFERS: $f.json ($D/js vs $D/py)"; fail=1; fi
  fi
done
[ -s "$D/js/labtrials.json" ] || { echo "FAIL: no trials from the browser lab"; fail=1; }
cmp -s "$D/js.txt" "$D/py.txt" || { echo "DIFFERS: printed summary"; fail=1; }
[ $fail = 0 ] && echo "identical ($(wc -c < "$D/js/labtrials.json") bytes of trials)"
exit $fail
