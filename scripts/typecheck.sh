#!/usr/bin/env bash
# Type-check the JavaScript with TypeScript's checker (tsc --checkJs, jsconfig.json; no build, no emit).
# The code is untyped, so tsc reports some complaints about it as it stands. Those are recorded in
# tests/tsc-baseline.txt (file, error code and message; line numbers stripped so edits elsewhere don't
# shift them). This script fails only on errors that are NOT in the baseline, i.e. new type errors.
#   scripts/typecheck.sh            check against the baseline
#   scripts/typecheck.sh --update   rewrite the baseline (after fixing errors, or deliberately accepting one)
# Needs tsc and @types/three on the path or in node_modules:
#   npm install --no-save typescript@5.6.3 @types/three@0.170.0
set -uo pipefail
cd "$(dirname "$0")/.."
# Prefer the pinned local install: the baseline's wording depends on the TypeScript version, and CI
# runners ship their own global tsc.
if [ -x node_modules/.bin/tsc ]; then TSC=node_modules/.bin/tsc; else TSC=$(command -v tsc) || { echo "tsc not found: npm install --no-save typescript@5.6.3 @types/three@0.170.0"; exit 2; }; fi
echo "$("$TSC" --version)"
BASE=tests/tsc-baseline.txt
cur=$("$TSC" -p jsconfig.json --pretty false 2>&1 | grep -E '^[^ ].*: error TS[0-9]+' | sed -E 's/\([0-9]+,[0-9]+\): /: /' | LC_ALL=C sort)
if [ "${1:-}" = "--update" ]; then printf '%s\n' "$cur" | sed '/^$/d' > "$BASE"; echo "baseline: $(wc -l < "$BASE") errors"; exit 0; fi
new=$(LC_ALL=C comm -13 <(LC_ALL=C sort "$BASE") <(printf '%s\n' "$cur" | sed '/^$/d'))
gone=$(LC_ALL=C comm -23 <(LC_ALL=C sort "$BASE") <(printf '%s\n' "$cur" | sed '/^$/d'))
total=$(printf '%s\n' "$cur" | sed '/^$/d' | wc -l)
echo "tsc: $total errors, baseline $(wc -l < "$BASE")"
[ -n "$gone" ] && { echo "Fixed since the baseline ($(printf '%s\n' "$gone" | wc -l)); run scripts/typecheck.sh --update to record:"; printf '  %s\n' "$gone"; }
if [ -n "$new" ]; then echo "NEW type errors (not in $BASE):"; printf '  %s\n' "$new"; exit 1; fi
echo "no new type errors"
