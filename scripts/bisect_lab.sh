#!/usr/bin/env bash
# Find the first commit whose browser Swarm Lab no longer reproduces a saved batch file (bisection).
#
#   scripts/bisect_lab.sh DATA QUERY                 bisect the commits that touched src/, from the first one
#                                                    after DATA was written to the last browser commit
#   scripts/bisect_lab.sh DATA QUERY FROM [TO]       bisect FROM..TO instead (TO defaults to that commit)
#   scripts/bisect_lab.sh DATA QUERY --at COMMIT     one run at COMMIT: does it reproduce DATA?
#
# DATA is a saved per-trial file (LAB_TRIALS=DATA scripts/lab.sh QUERY) and QUERY its original query, as in
# lab/queries/ (without the default restores scripts/reproduce.py adds: each commit runs its own defaults).
# Each run checks out the commit in a temporary worktree under .smoke/ and runs that commit's scripts/lab.sh;
# rows are compared on the fields the saved rows carry, as scripts/reproduce.py does. Runs are cached in
# .smoke/bisect/ by file, query and commit, so a rerun only does new work. Bisection assumes one change: the
# first FROM commit should reproduce DATA, the last should not. "--at" on the commit that followed a batch
# tells whether it ran on code that was committed (scripts/reproduce.py, lab/queries/README.md).
# Only commits up to JS_LAST have a browser lab (later ones are Python only, and src/ then holds the Python
# package), so a range is cut off there.
#
# A browser-era tool: it needs Node and Chromium (the old commits' scripts/lab.sh), and it compares row for row
# with the browser lab, so it can only say where a batch stopped reproducing in the browser up to JS_LAST.
# Since 2026-12-16 the Python simulation uses NumPy's numerics and reproduces the batches statistically
# (scripts/reproduce.py run). When that check flags a batch, first look for a missing default restore (ERAS in
# scripts/reproduce.py), then rerun it at a3de28c, the last commit with the browser's numerics in Python, in
# a worktree of that commit: its scripts/reproduce.py run compares row for row (it needs gmpy2). Use this
# script only if that fails too.
set -uo pipefail
cd "$(dirname "$0")/.."
REPO=$PWD
[ $# -ge 2 ] || { sed -n '2,25p' "$0"; exit 2; }
DATA=$1 Q=$2
JS_LAST=3dd4889  # the last commit with the JavaScript (AGENTS.md)
[ -s "$DATA" ] || { echo "no saved file $DATA"; exit 2; }
tag=$(echo "$DATA" | tr '/.' '__')_$(echo "$Q" | md5sum | cut -c1-8)
mkdir -p .smoke/bisect

test_commit() {  # print "same" or "differs (k/N)" for commit $1
  local c out W
  c=$(git rev-parse --short "$1") || return 1
  out=$REPO/.smoke/bisect/${tag}_$c.json
  if [ ! -s "$out" ]; then
    W=$REPO/.smoke/wt_bisect_${tag}_$c
    git worktree add -q --detach "$W" "$c" 2>/dev/null
    (cd "$W" && LAB_TRIALS=$out PORT=$(python3 "$REPO/scripts/free_port.py" 8900) scripts/lab.sh "$Q" > "$out.txt" 2>&1)
    git worktree remove --force "$W"
  fi
  python3 - "$DATA" "$out" <<'PY'
import html, json, sys

def load(p):
    """Return the rows of a saved trials file (lab.sh writes them HTML-escaped)."""
    return json.loads(html.unescape(open(p, encoding="utf-8").read()))

def same(a, b):
    """Return whether b has a's value at every key a has, recursively (later versions add fields)."""
    if isinstance(a, dict):
        return isinstance(b, dict) and all(k in b and same(v, b[k]) for k, v in a.items())
    if isinstance(a, list):
        return isinstance(b, list) and len(a) == len(b) and all(map(same, a, b))
    return a == b

try:
    old, new = load(sys.argv[1]), load(sys.argv[2])
except (OSError, ValueError) as e:
    print(f"ERROR (no rows: {type(e).__name__})")
    sys.exit()
d = sum(not same(a, b) for a, b in zip(old, new)) + abs(len(old) - len(new))
print("same" if not d else f"differs ({d}/{len(old)})")
PY
}

after_js() {  # true if commit $1 comes after JS_LAST (and so has no browser lab)
  [ "$(git rev-parse "$1")" != "$(git rev-parse "$JS_LAST")" ] && git merge-base --is-ancestor "$JS_LAST" "$1"
}

if [ "${3:-}" = --at ]; then
  after_js "${4:?commit}" && { echo "$4 comes after $JS_LAST and has no browser lab"; exit 2; }
  echo "$4: $(test_commit "$4")"; exit
fi
TO=${4:-$JS_LAST}
if after_js "$TO"; then
  echo "commits after $JS_LAST have no browser lab: bisecting up to $JS_LAST instead of $TO"
  TO=$JS_LAST
fi
if [ -n "${3:-}" ]; then FROM=$3
else FROM=$(git log --reverse --format=%h --since="@$(stat -c %Y "$DATA")" "$TO" | head -1)
  [ -n "$FROM" ] || { echo "no commit after $DATA was written"; exit 2; }
fi
mapfile -t C < <(echo "$FROM"; git log --reverse --format=%h "$FROM..$TO" -- src/)
echo "${#C[@]} commits, $FROM to $TO"
r=$(test_commit "${C[0]}"); echo "first ${C[0]}: $r"
[ "$r" = same ] || { echo "the first commit does not reproduce $DATA: nothing to bisect"; exit 1; }
lo=0; hi=$((${#C[@]} - 1))
r=$(test_commit "${C[$hi]}"); echo "last ${C[$hi]}: $r"
[ "$r" != same ] || { echo "the last commit still reproduces $DATA"; exit 0; }
while [ $((hi - lo)) -gt 1 ]; do  # invariant: C[lo] reproduces, C[hi] does not
  mid=$(( (lo + hi) / 2 )); r=$(test_commit "${C[$mid]}"); echo "${C[$mid]}: $r"
  if [ "$r" = same ]; then lo=$mid; else hi=$mid; fi
done
echo "FIRST DIFFERING: ${C[$hi]} $(git log -1 --format='%ci %s' "${C[$hi]}")"
