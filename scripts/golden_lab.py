#!/usr/bin/env python3
"""Record the browser Swarm Lab's output on fixed designs into python/tests/golden/lab.json.gz.

The Python lab's byte-for-byte equivalence with the browser's was checked live (scripts/lab_compare.sh on the
check.sh query, scripts/lab_fuzz.py on random and targeted designs). Before the JavaScript is retired, this
records what the browser printed and wrote for the same designs: the check.sh query, the four targeted designs
and the first COUNT random designs of seed 1. python/tests/test_lab_golden.py then requires the Python lab to
reproduce each design's labresult, labpaired and labtrials JSON and its printed summary exactly.

Usage: scripts/golden_lab.py [--count N] [--out python/tests/golden/lab.json.gz]
"""

from __future__ import annotations

import argparse
import gzip
import json
import os
import random
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import lab_fuzz  # noqa: E402

CHECK_QUERY = (
    "drones=0,4&orders=defend,autoScreen&seeds=3&raiders=4&locusts=12&maxTime=30"
    "&set=swarmAxes:2,swarmStagger:3"
)


def record(query: str) -> dict[str, str | None]:
    """Run query in the browser lab; return its printed summary and its three JSON outputs as text."""
    with tempfile.TemporaryDirectory(dir=ROOT / ".smoke") as d:
        r = subprocess.run(
            [str(ROOT / "scripts" / "lab.sh"), query],
            cwd=ROOT,
            capture_output=True,
            text=True,
            env={**os.environ, "LAB_OUT": d},
            check=True,
        )
        out: dict[str, str | None] = {"query": query, "summary": r.stdout}
        for k in ("labresult", "labpaired", "labtrials"):
            f = Path(d) / f"{k}.json"
            out[k] = f.read_text(encoding="utf-8") if f.exists() else None
        if not out["labtrials"]:
            raise RuntimeError(f"no trials from the browser lab: {query}")
        return out


def main() -> int:
    """Record every design and write the golden file."""
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--count", type=int, default=60, help="random designs of seed 1 to record (default 60)")
    ap.add_argument("--out", default=str(ROOT / "python" / "tests" / "golden" / "lab.json.gz"))
    a = ap.parse_args()
    rng = random.Random(1)
    queries = [CHECK_QUERY, *lab_fuzz.TARGETED, *(lab_fuzz.design(rng) for _ in range(a.count))]
    designs = []
    for k, q in enumerate(queries):
        designs.append(record(q))
        print(f"[{k}] {len(designs[-1]['labtrials'] or '')} bytes of trials  {q}", flush=True)
    with gzip.open(a.out, "wt", encoding="utf-8") as f:
        json.dump({"designs": designs}, f)
    print(f"{len(designs)} designs → {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
