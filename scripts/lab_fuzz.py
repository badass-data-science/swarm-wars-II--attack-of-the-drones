#!/usr/bin/env python3
"""Compare the browser's and Python's Swarm Lab on random experiment designs (differential testing).

The hand-picked comparisons (`scripts/trace.sh`, the golden runs, the one query in `scripts/check.sh`) cover
the cases someone thought of. This draws random lab designs instead: drone counts, orders, comms, skills, a
sweep and a few fixed settings (`set=`) over every key of SWEEPABLE, each from a table of meaningful values.
Each design runs in both labs through `scripts/lab_compare.sh`, which requires byte-identical labresult,
labpaired and labtrials JSON and printed summary.

The draws come from `random.Random(seed)`, so a run is reproducible: `--seed S --count N` always tests the
same N designs, and `--only K` reruns design K alone. The script fails if VALUES stops covering SWEEPABLE
exactly (a key added to Experiment.js needs values here).

`--targeted` runs TARGETED instead: fixed designs that reach squad branches random draws rarely hit (the
map gate of split rules 5 and 6, the split gate's quota rebalancing, the drone-value narrow band), found by
measuring the Python port's coverage.

Usage: scripts/lab_fuzz.py [--seed S] [--count N] [--only K] [--targeted] [--out DIR]
"""

from __future__ import annotations

import argparse
import random
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# Values to draw for each SWEEPABLE key (src/research/Experiment.js): the defaults, the ends of the ranges the
# findings explored and the special values the labels name (0 = off, ≥ 1000 = no limit, < 0 = off, …).
VALUES: dict[str, list[float]] = {
    "loss": [0, 0.1, 0.3, 0.6],
    "latency": [0, 0.3, 1, 2],
    "range": [400, 800, 1200, 3000],
    "droneG": [6, 9, 12, 20],
    "drones": [0, 2, 4, 8, 12],
    "raiderSkill": [0.2, 0.5, 0.9],
    "locusts": [0, 8, 16, 32],
    "opLatency": [0.5, 2.5, 6],
    "opAccept": [0.3, 0.8, 1],
    "flak": [0, 1],
    "screenRange": [300, 600, 900],
    "screenSpacing": [60, 120, 200],
    "screenHold": [0, 500, 900],
    "screenContractAfter": [0, 5, 15],
    "swarmAxes": [1, 2, 3, 4],
    "swarmSpread": [60, 180, 360],
    "swarmRange": [800, 1500, 2500],
    "swarmStagger": [0, 3, 8],
    "screenSplit": [0, 1],
    "splitRule": [0, 1, 2, 3, 4, 5, 6],
    "splitFilter": [0, 1, 2, 3, 4, 5, 6, 7],
    "splitHorizon": [5, 15, 1000],
    "splitOverlap": [2, 6, 1000],
    "splitLate": [0, 3, 8],
    "splitNewContact": [0, 2, 4, 8],
    "splitNewAxis": [0, 30, 60],
    "contactRange": [1500, 2500, 4000],
    "screenPolicy": [0, 1, 2, 3],
    "switchOperator": [0, 1, 2, 3],
    "trackRange": [1500, 2500, 4000],
    "sensorDelay": [0, 0.5, 2],
    "splitMinN": [1, 4, 8],
    "droneValue": [0, 5, 15, 40],
    "valueBands": [3, 4],
    "droneValueThreshold": [5, 15, 40],
    "trackPeriod": [0, 0.5, 2],
    "trackNoise": [0, 20, 80],
    "openingHoldMode": [0, 1, 2, 3, 4],
    "defendTriggerExtra": [0, 200, 500],
    "forwardEscort": [0, 0.25, 0.5],
    "maxAxes": [2, 3, 4],
    "screenReserve": [0, 1, 2],
    "splitEarlyAt": [0.4, 0.6, 0.8],
    "swarmExit": [0, 300, 600],
    "openingHoldRange": [500, 1000, 2000],
    "openingHold": [0, 3, 6],
    "feintMode": [0, 1, 2, 3],
    "feint": [-1, 0, 3, 8],
    "splitCommit": [0, 1],
    "swarmSideShare": [0, 0.3, 0.5],
    "swarmMainShare": [0, 0.5, 0.7],
    "splitGate": [-1, 0, 2, 4],
    "safety": [0, 1],
    "safetyRadius": [40, 80, 150],
    "holdFire": [0, 1],
    "overrideHold": [0, 5, 20],
    "retaskDelay": [0, 1, 3],
    "adaptiveHold": [0, 1],
    "retaskLead": [0, 230, 400],
    "overrideOperator": [0, 1, 2, 3],
    "startOrder": [0, 1],
    "raiderDelay": [0, 5, 15],
    "swarmDelay": [0, 10, 25],
    "shipCollisions": [0, 1],
}

ORDERS = ["defend", "attack", "screen", "formUp", "recall", "auto", "autoScreen", "consent", "veto"]
COMMS = ["ideal", "degraded", "contested"]


def sweepable_keys() -> list[str]:
    """Return the SWEEPABLE keys of the Python lab (python/swarmwars/research/experiment.py), in order."""
    sys.path.insert(0, str(ROOT / "python"))
    from swarmwars.research.experiment import SWEEPABLE

    return list(SWEEPABLE)


def fmt(v: float) -> str:
    """Return v as the query writes it: integers without a decimal point."""
    return str(int(v)) if float(v).is_integer() else repr(v)


def design(rng: random.Random) -> str:
    """Return one random lab query (the browser lab's syntax, scripts/lab.sh).

    One or two drone counts, one or two orders, one comms model, 2 seeds from a random base, 0–4 raiders, a
    locust swarm, random skills and a 25–60 s time limit; half the designs sweep a random key over two of its
    values; three to six other keys are fixed with set=; occasionally the OODA and mechanism fields are added.
    """
    keys = sorted(VALUES)
    drones = sorted(rng.sample([0, 2, 4, 6, 8, 12], rng.choice([1, 2])))
    orders = rng.sample(ORDERS, rng.choice([1, 2]))
    q = {
        "drones": ",".join(map(str, drones)),
        "orders": ",".join(orders),
        "comms": rng.choice(COMMS),
        "seeds": "2",
        "seedBase": str(rng.randrange(1, 100000)),
        "raiders": str(rng.randrange(0, 5)),
        "locusts": str(rng.choice([0, 8, 16, 24, 32])),
        "rskill": fmt(rng.choice([0.3, 0.6, 0.9])),
        "lskill": fmt(rng.choice([0.3, 0.6, 0.9])),
        "maxTime": str(rng.choice([25, 40, 60])),
    }
    fixed = rng.sample(keys, rng.randrange(3, 7))
    if rng.random() < 0.5:
        sweep = rng.choice([k for k in keys if k not in fixed])
        q["sweepParam"] = sweep
        q["sweepValues"] = ",".join(fmt(v) for v in rng.sample(VALUES[sweep], 2))
    q["set"] = ",".join(f"{k}:{fmt(rng.choice(VALUES[k]))}" for k in fixed)
    if rng.random() < 0.25:
        q["ooda"] = "1"
    if rng.random() < 0.25:
        q["mech"] = "1"
    return "&".join(f"{k}={v}" for k, v in q.items())


TARGETED = [
    # map gate (splitRule 5/6): too few groups (2 axes) and too few drones (4) to split
    "drones=4,8&orders=autoScreen&raiders=2&locusts=32&seeds=2&maxTime=60&sweepParam=splitRule&sweepValues=5,6"
    "&set=swarmAxes:2",
    # map gate passing, latched and not
    "drones=8,12&orders=autoScreen&raiders=2&locusts=48&seeds=2&maxTime=60&sweepParam=splitRule&sweepValues=5,6"
    "&set=swarmAxes:3,swarmMainShare:0.5",
    # split gate 4 per disk with 6 and 10 drones: quotas rebalanced, or too thin to split
    "drones=6,10&orders=autoScreen&raiders=1&locusts=36&seeds=2&maxTime=60&sweepParam=splitRule&sweepValues=2"
    "&set=swarmAxes:3,swarmMainShare:0.6",
    # drone-value rule with the 2 s window band: λ in each band, the narrow one included
    "drones=12&orders=autoScreen&raiders=2&locusts=48&seeds=2&maxTime=60&sweepParam=droneValue"
    "&sweepValues=10,25,30,45&set=swarmAxes:3,valueBands:4",
]


def main() -> int:
    """Draw the designs, compare each in both labs, print one line per design; return 1 on any difference."""
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--seed", type=int, default=1, help="seed of the design draws (default 1)")
    ap.add_argument("--count", type=int, default=20, help="number of designs (default 20)")
    ap.add_argument("--only", type=int, default=None, help="run only design K (0-based) of the draw")
    ap.add_argument("--targeted", action="store_true", help="run the fixed TARGETED designs instead")
    ap.add_argument("--out", default=".smoke/labfuzz", help="output directory (default .smoke/labfuzz)")
    a = ap.parse_args()
    keys = sweepable_keys()
    if set(keys) != set(VALUES):
        missing, extra = set(keys) - set(VALUES), set(VALUES) - set(keys)
        print(f"VALUES does not match SWEEPABLE: missing {missing}, extra {extra}")
        return 2
    rng = random.Random(a.seed)
    queries = TARGETED if a.targeted else [design(rng) for _ in range(a.count)]
    failed = []
    t0 = time.time()
    for k, q in enumerate(queries):
        if a.only is not None and k != a.only:
            continue
        out = Path(a.out) / (f"targeted-{k}" if a.targeted else f"{a.seed}-{k}")
        r = subprocess.run(
            [str(ROOT / "scripts" / "lab_compare.sh"), q, str(out)], cwd=ROOT, capture_output=True, text=True
        )
        verdict = r.stdout.strip().splitlines()[-1] if r.stdout.strip() else r.stderr.strip()[-200:]
        print(
            f"[{k}] {'ok  ' if r.returncode == 0 else 'FAIL'} {verdict}  ({time.time() - t0:.0f} s)\n    {q}"
        )
        sys.stdout.flush()
        if r.returncode != 0:
            failed.append(k)
    print(
        f"{len(failed)} of {len(queries) if a.only is None else 1} designs differ"
        + (f": {failed}" if failed else "")
    )
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
