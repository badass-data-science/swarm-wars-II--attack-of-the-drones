#!/usr/bin/env python3
"""Regenerate the golden outputs in tests/golden/ from the current Python simulation.

The golden files pin the simulation's results so that an unintended change fails the tests. Each holds
recorded inputs and the outputs they produced; this script keeps the inputs and recomputes the outputs:

  trace   trace.json.gz: every simulation module on fixed inputs (tests/test_equivalence.py)
  runs    runs.json.gz: game runs flown live again from each run's logged pilot input, their replays,
          counterfactual replays and telemetry, study sessions and the seed / fly-again / branch sequence
          (tests/test_game.py)
  lab     lab.json.gz: the Swarm Lab's printed summary and JSON outputs on 65 fixed designs
          (tests/test_lab_golden.py)

Run it only for a change meant to alter results, after validating that change statistically with the lab
(AGENTS.md, "Validating behaviour changes"), and say so in the commit, the CHANGELOG and
docs/RESEARCH_NOTES.md. The files carry the simulation fingerprint they were made with
(research/version.py CANON, which this script updates); the tests read them with the current fingerprint
in its place.

A game run's recording is the pilot's controls as the live game turned the logged input into them, so a run
and its replays are regenerated together, and repeated until nothing changes (a branch replays the recording
it branches from). The script then checks that a second pass reproduces every file.

    scripts/rebaseline.py [trace] [runs] [lab]     (default: all three)
"""

from __future__ import annotations

import argparse
import gzip
import importlib
import json
import re
import sys
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(REPO / "src"), str(REPO)]
importlib.import_module("tests")  # first: puts NumPy on its portable code paths (tests/__init__.py)

from swarmwars.core import npmath  # noqa: E402
from swarmwars.core.jsnum import js_json  # noqa: E402
from swarmwars.core.rng import Rng, stream_seed  # noqa: E402
from swarmwars.research.version import sim_version  # noqa: E402

GOLDEN = REPO / "tests" / "golden"
VERSION_PY = REPO / "src" / "swarmwars" / "research" / "version.py"


def load(name: str) -> dict[str, Any]:
    """Return a golden file's data, with its recorded fingerprint replaced by the current one."""
    from swarmwars.research.version import from_golden

    return json.loads(from_golden(gzip.decompress((GOLDEN / name).read_bytes()).decode()))


def save(name: str, data: dict[str, Any]) -> None:
    """Write a golden file (compact JSON, gzip with a fixed timestamp so equal data gives equal bytes)."""
    text = js_json(data)
    (GOLDEN / name).write_bytes(gzip.compress(text.encode(), mtime=0))


# ------------------------------------------------------------------------------------------------- trace
def _flight(run: dict[str, Any]) -> dict[str, Any]:
    """Return a flight-model run's rows and events."""
    from tests import test_equivalence as te

    rows, events = te.flight_run(
        run["name"],
        run["seed"],
        run["assist"],
        run["pilot"],
        ticks=run["rows"][-1][0] + 1,
        every=run["rows"][1][0] - run["rows"][0][0],
    )
    return {**run, "rows": rows, "events": [list(e) for e in events]}


def _combat(run: dict[str, Any]) -> dict[str, Any]:
    """Return a 40 s fight's record."""
    from tests import test_equivalence as te

    return {**run, **te.combat_run(run["seed"], asteroids=run["asteroids"], ticks=run["ticks"])}


def _swarm(run: dict[str, Any]) -> dict[str, Any]:
    """Return a wing fight's record."""
    from tests import test_equivalence as te

    return {**run, **te.swarm_run(run["seed"], te._swarm_cfg(run["seed"]))}


def _lab(i: int) -> dict[str, Any]:
    """Return lab case i's options and outputs (JSON text)."""
    from tests import test_equivalence as te

    opts, rows = te.lab_case(*te.LAB_CASES[i])
    return {"opts": js_json(opts), **rows}


def trace(old: dict[str, Any]) -> dict[str, Any]:
    """Return the trace with every output recomputed (the same draws and order as test_equivalence)."""
    from swarmwars.core.mathutil import clamp, damp_factor, lerp, segment_sphere, smoothstep
    from swarmwars.core.vec import Vec3
    from tests import test_equivalence as te

    t = dict(old)
    rng = []
    for case in old["rng"]:
        r = Rng(case["seed"])
        v = Vec3()
        rng.append(
            {
                "seed": case["seed"],
                "initialSeed": r.initial_seed,
                "next": [r.next() for _ in range(40)],
                "range": [r.range(-250, 900) for _ in range(10)],
                "int": [r.randint(-3, 7) for _ in range(20)],
                "sign": [r.sign() for _ in range(10)],
                "unit": [r.unit_vector(v).to_list() for _ in range(40)],
            }
        )
    t["rng"] = rng
    streams = []
    for case in old["stream"]:
        r = Rng(stream_seed(Rng(case["seed"]).initial_seed, case["key"]))
        streams.append({**case, "initialSeed": r.initial_seed, "next": [r.next(), r.next(), r.next()]})
    t["stream"] = streams
    r = Rng(99)
    rows = []
    for _ in range(300):
        a, b, u = r.range(-50, 50), r.range(-50, 50), r.range(-0.5, 1.5)
        p0 = Vec3(r.range(-20, 20), r.range(-20, 20), r.range(-20, 20))
        p1 = Vec3(r.range(-20, 20), r.range(-20, 20), r.range(-20, 20))
        c = Vec3(r.range(-10, 10), r.range(-10, 10), r.range(-10, 10))
        rad = r.range(0.5, 12)
        rows.append(
            [
                clamp(a, -10, 10),
                lerp(a, b, u),
                damp_factor(abs(a), abs(u) / 60),
                smoothstep(-20, 30, a),
                segment_sphere(p0, p1, c, rad),
            ]
        )
    t["math"] = rows
    fns = [te.fmt_distance, te.fmt_speed, te.fmt_accel, te.fmt_g, te.fmt_mass, te.fmt_force, te.fmt_angle]
    t["units"] = [[row[0], *(f(float(row[0])) for f in fns)] for row in old["units"]]
    t["libm"] = te.libm_rows()
    t["atan2Hard"] = [
        [y, x, te.hexbits(npmath.atan2(te.unhex(y), te.unhex(x)))] for y, x, _ in old["atan2Hard"]
    ]
    t["labels"] = [
        [gp, b, long, axis, te.pad_style(gp), te.binding_label(gp, b, long=long, axis=axis)]
        for gp, b, long, axis, _, _ in old["labels"]
    ]
    keys = {v: k for k, v in te._PARAM_KEYS.items()}
    ours = te.flight_params_cases()
    t["params"] = {n: {keys[k]: v for k, v in asdict(ours[n]).items()} for n in old["params"]}
    with ProcessPoolExecutor() as ex:
        t["flight"] = list(ex.map(_flight, old["flight"]))
        t["combat"] = list(ex.map(_combat, old["combat"]))
        t["swarm"] = list(ex.map(_swarm, old["swarm"]))
        t["lab"] = list(ex.map(_lab, range(len(te.LAB_CASES))))
    t["simVersion"] = sim_version()
    return t


# -------------------------------------------------------------------------------------------------- runs
def _run(run: dict[str, Any]) -> dict[str, Any]:
    """Return a game run flown live again from its logged input, with its replays and telemetry."""
    from tests import test_game as tg

    live = tg.refly_run(run)
    rec = {
        "version": run["recording"]["version"],
        "header": {**json.loads(live["header"]), "createdAt": run["recording"]["header"].get("createdAt")},
        "controls": json.loads(live["controls"]),
        "actions": json.loads(live["actions"]),
        "endTick": json.loads(live["end"]),
        "endHash": live["endHash"],
    }
    out = {**run, "recording": rec, "live": json.loads(live["live"])}
    if "hud" in live:
        out["input"] = {**run["input"], "hud": json.loads(live["hud"])}
    rep = tg.replay_run(out)
    out["same"] = json.loads(rep["same"])
    out["telemetry"] = json.loads(rep["telemetry"])
    out["replayPlayerId"] = 0  # replay_run's telemetry has ship ids relative to the player's already
    for key in ("drop", "hold5"):
        if key in run:
            out[key] = json.loads(rep[key])
    return out


def _study(session: dict[str, Any]) -> dict[str, Any]:
    """Return a study session run live again, with its new bundle."""
    from tests import test_game as tg

    return {**session, "bundle": json.loads(tg.run_study(session))}


def runs(old: dict[str, Any]) -> dict[str, Any]:
    """Return the game-runs file with every output recomputed, repeated until it no longer changes."""
    from tests import test_game as tg

    d = dict(old)
    for _ in range(4):
        before = js_json(d)
        with ProcessPoolExecutor() as ex:
            d["runs"] = list(ex.map(_run, d["runs"]))
            d["studies"] = list(ex.map(_study, d["studies"]))
        ref = d["replays"]
        py = tg.run_replays(ref)
        d["replays"] = {
            **ref,
            **{k: json.loads(py[k]) for k in ("firstRec", "againRec", "branchRec")},
            "nextSeed": py["nextSeed"],
            "branched": py["branched"],
            "branchVerified": py["branchVerified"],
        }
        d["simVersion"] = sim_version()["id"]
        if js_json(d) == before:
            return d
    raise RuntimeError("the game runs did not settle in 4 passes")


# --------------------------------------------------------------------------------------------------- lab
def lab(old: dict[str, Any]) -> dict[str, Any]:
    """Return the lab file with every design's outputs recomputed."""
    from tests.test_lab_golden import run_design

    with ProcessPoolExecutor() as ex:
        got = list(ex.map(run_design, [d["query"] for d in old["designs"]]))
    return {**old, "designs": [{"query": d["query"], **g} for d, g in zip(old["designs"], got)]}


def set_canon(fingerprint: str) -> None:
    """Record the fingerprint the golden files now carry (research/version.py CANON)."""
    src = VERSION_PY.read_text()
    new = re.sub(r'^CANON = "[^"]*"', f'CANON = "{fingerprint}"', src, flags=re.M)
    if new == src and f'CANON = "{fingerprint}"' not in src:
        raise RuntimeError("research/version.py has no CANON line")
    VERSION_PY.write_text(new)


PARTS = {"trace": ("trace.json.gz", trace), "runs": ("runs.json.gz", runs), "lab": ("lab.json.gz", lab)}


def main(argv: list[str] | None = None) -> int:
    """Regenerate the named golden files (all by default), then check a second pass reproduces them."""
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("parts", nargs="*", help="files to regenerate: trace, runs, lab (default: all)")
    a = ap.parse_args(argv)
    names = a.parts or list(PARTS)
    for n in names:
        if n not in PARTS:
            ap.error(f"unknown part {n!r} (trace, runs, lab)")
    for name in names:
        file, fn = PARTS[name]
        print(f"{name}: regenerating {file} …", flush=True)
        save(file, fn(load(file)))
    set_canon(sim_version()["id"])
    for name in names:
        file, fn = PARTS[name]
        again = js_json(fn(load(file)))
        same = again == js_json(load(file))
        print(f"{name}: a second pass {'reproduces' if same else 'DOES NOT reproduce'} {file}")
        if not same:
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
