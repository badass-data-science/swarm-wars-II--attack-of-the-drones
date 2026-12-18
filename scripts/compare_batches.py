#!/usr/bin/env python3
"""Compare rerun Swarm Lab batches with the saved originals statistically, condition by condition.

For every trials file present in both directories of a SAVED RERUN pair (the same path under each), compare
each cell's win and loss rates, mean time, leader damage and drones lost, and paired effects against the
file's first cell (``swarmwars.batchcompare``, which explains the tests), then print the p-values' summary
per kind of test. If nothing but the random numbers changed, about 5 % fall below 0.05 and
Benjamini-Hochberg at 5 % flags none. Exit status 1 if it flags any.

``scripts/reproduce.py run`` does the same for the batches it reruns; this script compares directories laid
out like the saved data (``.smoke/<batch>/<file>.json``), for example NumPy-era reruns copied there.

    scripts/compare_batches.py SAVED RERUN [SAVED RERUN …] [--json OUT.json]
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from swarmwars.batchcompare import compare_rows, format_summary, is_trials, summary  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    """Compare each SAVED / RERUN pair of directories and print the summary; return 1 if BH flags any."""
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("dirs", nargs="+", help="SAVED RERUN pairs of directories")
    ap.add_argument("--json", help="write every test to this file")
    a = ap.parse_args(argv)
    if len(a.dirs) % 2:
        ap.error("give SAVED RERUN pairs")
    tests: list[dict[str, Any]] = []
    files = 0
    for saved, rerun in zip(a.dirs[::2], a.dirs[1::2]):
        for f in sorted(Path(rerun).rglob("*.json")):
            orig = Path(saved) / f.relative_to(rerun)
            if not orig.exists():
                continue
            old, new = json.loads(orig.read_text()), json.loads(f.read_text())
            if not (is_trials(old) and is_trials(new)):
                continue
            files += 1
            tests += [{"file": str(orig), **t, "cell": list(t["cell"])} for t in compare_rows(old, new)]
    print(f"{files} trials files, {len(tests)} tests")
    print(format_summary(tests))
    if a.json:
        Path(a.json).write_text(json.dumps(tests))
    flagged = summary(tests)[-1][4] if tests else 0
    return 1 if flagged else 0


if __name__ == "__main__":
    sys.exit(main())
