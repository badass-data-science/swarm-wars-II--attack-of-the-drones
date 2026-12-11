#!/usr/bin/env bash
# Play Swarm Wars II in a Panda3D window, driven by the Python simulation (trial build; python/swarmwars/frontend).
#   scripts/play_py.sh                         the main menu (controller, keyboard or mouse)
#   scripts/play_py.sh --seed 42               straight into combat with that seed
#   scripts/play_py.sh --school                Flight School
#   scripts/play_py.sh --autopilot             watch an AI pilot fly your ship
#   scripts/play_py.sh --replay FILE.json      watch a recording (browser or Python), verified at its end
#   scripts/play_py.sh --spectate 'QUERY'      watch a Swarm Lab trial (scripts/lab_py.sh --watch prints these)
#   scripts/play_py.sh --study 7 [--protocol NAME]   a research study session for participant 7
#   scripts/play_py.sh --help                  every option
# Needs python/requirements.txt and python/requirements-frontend.txt (Panda3D); without them, runs through uv.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
export PYTHONPATH="$ROOT/python${PYTHONPATH:+:$PYTHONPATH}"
if python3 -c 'import gmpy2, numpy, panda3d' 2>/dev/null; then
  exec python3 -m swarmwars.frontend.app "$@"
elif command -v uv >/dev/null; then
  exec uv run --quiet --no-project --with-requirements "$ROOT/python/requirements.txt" \
    --with-requirements "$ROOT/python/requirements-frontend.txt" python -m swarmwars.frontend.app "$@"
else
  echo "dependencies missing: pip install -r python/requirements.txt -r python/requirements-frontend.txt (or install uv)"; exit 2
fi
