"""The Python Swarm Lab against the browser lab's recorded output (golden/lab.json.gz).

The browser lab was the reference; scripts/golden_lab.py (removed with the JavaScript) recorded what it
printed and wrote on fixed designs (the former check.sh query, the four targeted designs of
scripts/lab_fuzz.py and the first 60 random designs of seed 1). The Python lab must reproduce each design's
labresult, labpaired and labtrials JSON and its printed summary byte for byte, as scripts/lab_compare.sh
required while both labs existed.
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

GOLDEN = Path(__file__).parent / "golden" / "lab.json.gz"


def run_design(query: str) -> dict[str, str | None]:
    """Run query in the Python lab (one process); return its summary and JSON outputs as text, as recorded."""
    out = Lab(query, 1).run()
    got: dict[str, str | None] = {"summary": "".join(f"{line}\n" for line in summary_lines(out))}
    for k in ("labresult", "labpaired", "labtrials"):
        got[k] = js_json(out[k]) if k in out else None
    return got


class TestLabGolden(unittest.TestCase):
    """Every recorded design reproduces exactly."""

    def test_designs(self) -> None:
        """The Python lab's output equals the browser lab's on every recorded design."""
        with gzip.open(GOLDEN, "rt", encoding="utf-8") as f:
            designs: list[dict[str, Any]] = json.load(f)["designs"]
        self.assertGreaterEqual(len(designs), 60)
        with ProcessPoolExecutor() as ex:
            results = list(ex.map(run_design, [d["query"] for d in designs]))
        for d, got in zip(designs, results):
            for k in ("summary", "labresult", "labpaired", "labtrials"):
                with self.subTest(query=d["query"], output=k):
                    self.assertEqual(got[k], d[k])


if __name__ == "__main__":
    unittest.main()
