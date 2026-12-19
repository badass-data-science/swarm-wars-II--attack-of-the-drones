#!/usr/bin/env python3
"""Re-simulate every trial of study bundles open-loop: unchanged, wing orders removed, every order held 5 s.

Prints one JSON array per bundle, all inside one array: the input of ``analysis/human_trust.py bundles``. Per
trial: participant, protocol, trial index, condition and its autonomy, the number of wing orders, the factual
result and the three re-simulations (damage, drones lost, survival and, unchanged, whether the replay
verified). The same rows the browser's study page wrote (src/main.js ?counterfactuals, before the JavaScript
was retired), from Game.counterfactual_replay.

Usage: scripts/counterfactuals.py bundle.json [more.json …] > counterfactuals.json
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent


def _needs_env() -> bool:
    """Return whether this interpreter lacks the simulation's dependencies (NumPy, SciPy)."""
    try:
        import numpy  # noqa: F401
        import scipy  # noqa: F401
    except ImportError:
        return True
    return False


def bundle_rows(b: dict[str, Any]) -> list[dict[str, Any]]:
    """Return the counterfactual rows of one study bundle (its trials that carry a replay)."""
    from swarmwars.core import npmath
    from swarmwars.game.game import Game

    g = Game(seed=1)
    rows = []
    for t in b["trials"]:
        if not t.get("replay"):
            continue

        def run(t: dict[str, Any] = t, **o: Any) -> dict[str, Any]:
            """Return a re-simulation of trial t with options o (damage, drones lost, survival, verified)."""
            r = g.counterfactual_replay(t["replay"], **o)
            row = {"damage": r["damageTaken"], "dronesLost": r["dronesLost"], "survived": r["survived"]}
            if "verified" in r:  # only an unchanged replay is verified (JSON.stringify dropped undefined)
                row["verified"] = r["verified"]
            return row

        res = t["result"]
        rows.append(
            {
                "participant": b["participant"],
                "protocol": b["protocol"]["name"],
                "index": t["index"],
                "condition": t["condition"]["id"],
                "autonomy": t["condition"]["autonomy"],
                "commands": npmath.count([a["type"].startswith("squad") for a in t["replay"]["actions"]]),
                "factual": {
                    "damage": res["damageTaken"],
                    "dronesLost": res["dronesLost"],
                    "survived": res["survived"],
                },
                "same": run(),
                "drop": run(drop_squad=True),
                "hold5": run(hold=5),
            }
        )
    return rows


def main(argv: list[str]) -> int:
    """Print the counterfactual rows of every bundle named in argv."""
    if not argv:
        print(__doc__.strip().splitlines()[-1], file=sys.stderr)
        return 2
    if _needs_env() and not os.environ.get("COUNTERFACTUALS_UV"):
        cmd = [
            "uv",
            "run",
            "--quiet",
            "--no-project",
            "--with-editable",
            f"{ROOT}[analysis]",
        ]
        env = {**os.environ, "COUNTERFACTUALS_UV": "1"}
        return subprocess.call([*cmd, "python", __file__, *argv], env=env)
    sys.path.insert(0, str(ROOT / "src"))
    from swarmwars.core.jsnum import js_json

    out = [bundle_rows(json.loads(Path(p).read_text(encoding="utf-8"))) for p in argv]
    print(js_json(out))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
