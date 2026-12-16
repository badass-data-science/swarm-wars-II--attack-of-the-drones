"""The Swarm Lab against its golden output (golden/lab.json.gz).

The designs are those scripts/golden_lab.py (removed with the JavaScript) recorded from the browser lab: the
former check.sh query, the four targeted designs of scripts/lab_fuzz.py and the first 60 random designs of
seed 1. Until 2026-12-16 the Python lab reproduced the browser's output byte for byte; since the move to
NumPy and SciPy the outputs are the Python lab's own (scripts/rebaseline.py), compared to a tolerance
(tests/canon.py).
"""

from __future__ import annotations

import gzip
import json
import unittest
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any

from swarmwars.core.jsnum import js_json
from swarmwars.lab import Lab, summary_lines

from .canon import first_difference, text_difference

GOLDEN = Path(__file__).parent / "golden" / "lab.json.gz"


def run_design(query: str) -> dict[str, str | None]:
    """Run query in the Python lab (one process); return its summary and JSON outputs as text, as recorded."""
    out = Lab(query, 1).run()
    got: dict[str, str | None] = {"summary": "".join(f"{line}\n" for line in summary_lines(out))}
    for k in ("labresult", "labpaired", "labtrials"):
        got[k] = js_json(out[k]) if k in out else None
    return got


class TestLabGolden(unittest.TestCase):
    """Every recorded design reproduces its golden output."""

    def test_designs(self) -> None:
        """The lab's output agrees with the golden output on every recorded design."""
        with gzip.open(GOLDEN, "rt", encoding="utf-8") as f:
            designs: list[dict[str, Any]] = json.load(f)["designs"]
        self.assertGreaterEqual(len(designs), 60)
        with ProcessPoolExecutor() as ex:
            results = list(ex.map(run_design, [d["query"] for d in designs]))
        for d, got in zip(designs, results):
            for k in ("summary", "labresult", "labpaired", "labtrials"):
                with self.subTest(query=d["query"], output=k):
                    self.assertEqual(got[k] is None, d[k] is None)
                    want, have = d[k], got[k]
                    if want is not None and have is not None:
                        diff = text_difference if k == "summary" else first_difference
                        msg = diff(want, have)
                        if msg:
                            self.fail(msg)


if __name__ == "__main__":
    unittest.main()
