"""The Swarm Lab from the command line (port of lab/lab.js): a grid of cells × seeds, run in parallel.

    python -m swarmwars.lab "drones=0,4,8&orders=defend&seeds=4&raiders=6" [--jobs N] [--out DIR]

The query language is the browser lab's (see README "Swarm Lab"): drones, orders, comms, seeds,
raiders, locusts, rskill, lskill, maxTime, sweepParam, sweepValues, set=key:value,…, seedBase, seedStride,
seedOrder, ooda, mech, and the modes branchOverrides (branchArms), openLoop (olArms), tempoShift and
criticality. It prints the summary the browser lab printed. With --out DIR it also writes labresult.json,
labpaired.json and labtrials.json: the same text the browser lab leaves in its hidden elements, byte for byte.

From Python, ``run_lab(query)`` returns those three as Python objects (``Lab.trials`` holds full results).
"""

from __future__ import annotations

import argparse
import os
import re
import sys
import time
from collections.abc import Callable, Iterable
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any
from urllib.parse import parse_qsl

from . import paths
from .core import npmath
from .core.jsnum import js_json, js_str, to_fixed, u32
from .research.experiment import DEFAULTS, SWEEPABLE, paired_compare, run_trial, summarize

FORM_DEFAULTS = {
    "drones": "0,4,8,12",
    "orders": "defend,attack,formUp",
    "comms": "ideal",
    "seeds": "8",
    "raiders": "6",
    "locusts": "0",
    "rskill": "0.6",
    "lskill": "0.6",
    "maxTime": "180",
    "sweepParam": "",
    "sweepValues": "",
}

_FLOAT = re.compile(r"\s*([+-]?(?:Infinity|(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?))")
_INT = re.compile(r"\s*([+-]?\d+)")


def parse_float(s: str) -> float:
    """Return JavaScript's parseFloat(s): the longest numeric prefix, NaN if there is none."""
    m = _FLOAT.match(s)
    return float(m.group(1).replace("Infinity", "inf")) if m else npmath.NAN


def parse_int(s: str) -> float:
    """Return JavaScript's parseInt(s, 10) (NaN if there is no leading integer)."""
    m = _INT.match(s)
    return int(m.group(1)) if m else npmath.NAN


def default_jobs() -> int:
    """Return the default worker count: half the logical CPUs.

    That is the physical cores on a hyperthreaded machine: on a 14-core i9 with 28 threads, 28 workers were
    15% slower than 14.
    """
    return max(1, (os.cpu_count() or 2) // 2)


def _num(x: float) -> float | int:
    """Return an integral float as int (JavaScript numbers print and index the same either way)."""
    return int(x) if npmath.isfinite(x) and x == int(x) else x


class Lab:
    """One Swarm Lab run, configured from a query string."""

    def __init__(
        self, query: str, jobs: int | None = None, progress: Callable[[str], None] | None = None
    ) -> None:
        """Parse a lab query string (as the browser lab's URL) into the run's options and cells.

        jobs: worker processes (None: default_jobs()). progress: called with a status line as trials finish.
        """
        self.q: dict[str, str] = {}
        for k, v in parse_qsl(query.lstrip("?"), keep_blank_values=True):
            self.q.setdefault(k, v)  # URLSearchParams.get: the first value
        q = self.q
        sp = q.get("sweepParam", "")
        if sp and sp not in SWEEPABLE:
            raise ValueError(f"unknown sweepParam {sp}")
        # Form fields not in the query keep the lab page's defaults.
        form = {k: q.get(k, v) for k, v in FORM_DEFAULTS.items()}
        self.fixed: list[tuple[str, float]] = []
        # set=key:value,… holds SWEEPABLE keys fixed in every cell; unknown keys and non-numbers are dropped,
        # as the browser does.
        for kv in q.get("set", "").split(","):
            k, _, v = kv.partition(":")
            if k in SWEEPABLE and npmath.isfinite(parse_float(v)):
                self.fixed.append((k, _num(parse_float(v))))
        self.seed_base = int(parse_int(q["seedBase"])) if "seedBase" in q else 1000
        self.seed_stride = int(parse_int(q["seedStride"])) if "seedStride" in q else 1
        # parse_int gives NaN for junk, and NaN >= 0 is False, so bad drone counts are dropped.
        drones = [parse_int(x) for x in form["drones"].split(",")]
        self.d: dict[str, Any] = {
            "drones": [int(x) for x in drones if x >= 0],
            "orders": [x.strip() for x in form["orders"].split(",") if x.strip()],
            "comms": [x.strip() for x in form["comms"].split(",") if x.strip()],
            "seeds": int(parse_int(form["seeds"])),
            "raiders": _num(parse_int(form["raiders"])),
            "locusts": _num(parse_int(form["locusts"])),
            "raiderSkill": _num(parse_float(form["rskill"])),
            "leaderSkill": _num(parse_float(form["lskill"])),
            "maxTime": _num(parse_float(form["maxTime"])),
            "withAsteroids": True,
            "sweepParam": sp,
            "sweepValues": [
                _num(x) for x in map(parse_float, form["sweepValues"].split(",")) if npmath.isfinite(x)
            ],
        }
        self.jobs = jobs or default_jobs()
        self.progress = progress or (lambda s: None)
        self.trials: list[dict[str, Any]] = []
        self.out: dict[str, Any] = {}

    def frame(self) -> Any:
        """Return the trials of the last run() as a pandas DataFrame (analysis.trials_frame)."""
        from .analysis import trials_frame

        return trials_frame(self.trials, self.d["sweepParam"])

    # ---- design

    def seed_of(self, s: int) -> int:
        """Return the trial seed for seed index s (1-based)."""
        # u32: wrap to an unsigned 32-bit integer, as the JavaScript's `>>> 0`.
        return u32(self.seed_base + s * self.seed_stride)

    def seed_idx(self) -> list[int]:
        """Return the seed indices in run order."""
        a = list(range(1, self.d["seeds"] + 1))
        # seedOrder=reverse runs the same seeds backwards (a check that results do not depend on run order).
        return a[::-1] if self.q.get("seedOrder") == "reverse" else a

    def cells(self) -> list[dict[str, Any]]:
        """Return all cells: sweep value × drone count × order × comms (one order/comms cell for 0 drones)."""
        d = self.d
        out = []
        for sv in d["sweepValues"] if d["sweepParam"] and d["sweepValues"] else [None]:
            for drones in d["drones"]:
                # With 0 drones the order and comms cannot matter, so the baseline is a single cell.
                for order in d["orders"] if drones else d["orders"][:1]:
                    for comms in d["comms"] if drones else d["comms"][:1]:
                        out.append({"drones": drones, "order": order, "comms": comms, "sweep": sv})
        return out

    def watch_query(self, c: dict[str, Any]) -> str:
        """Return the spectate query for a cell's first seed.

        As lab.js watchURL; open it with scripts/play_py.sh --spectate (installed: swarmwars-play --spectate).
        """
        from urllib.parse import urlencode

        d = self.d
        q: dict[str, Any] = {
            # Always seed 1001, the first seed at the default seedBase, as lab.js watchURL does (even with
            # another seedBase).
            "seed": "1001",
            "drones": c["drones"],
            "order": c["order"],
            "comms": c["comms"],
            "raiders": d["raiders"],
            "locusts": d["locusts"],
            "rskill": d["raiderSkill"],
            "lskill": d["leaderSkill"],
            "maxTime": d["maxTime"],
        }
        for k, v in self.fixed:
            q[k] = v
        if c["sweep"] is not None and d["sweepParam"]:
            q[d["sweepParam"]] = c["sweep"]
        return urlencode({k: js_str(v) if isinstance(v, int | float) else v for k, v in q.items()})

    def trial_opts(self, cell: dict[str, Any], s: int) -> dict[str, Any]:
        """Return the trial options of a cell at seed index s, with ?set= and the sweep value applied."""
        d = self.d
        o: dict[str, Any] = {
            k: d[k] for k in ("raiders", "locusts", "raiderSkill", "leaderSkill", "maxTime", "withAsteroids")
        }
        o.update(
            {
                "drones": cell["drones"],
                "order": cell["order"],
                "comms": cell["comms"],
                "seed": self.seed_of(s),
            }
        )
        # Fixed settings first, then the cell's sweep value, so a sweep overrides a fixed value of the same
        # key.
        for k, v in self.fixed:
            SWEEPABLE[k]["apply"](o, v)
        if cell.get("sweep") is not None:
            SWEEPABLE[d["sweepParam"]]["apply"](o, cell["sweep"])
        # Pass on only the keys the trial understands (DEFAULTS), as the browser's createTrial reads them.
        return {k: v for k, v in o.items() if k in DEFAULTS}

    def base_case(self, s: int) -> dict[str, Any]:
        """Return the first cell (first drone count, order and comms) at seed index s, with ?set= applied."""
        d = self.d
        return self.trial_opts(
            {"drones": d["drones"][0], "order": d["orders"][0], "comms": d["comms"][0], "sweep": None}, s
        )

    def run_all(self, opts: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Run trials (in parallel with jobs > 1) and return their results in order."""
        # Trials are independent and deterministic, so running them in worker processes changes nothing but
        # speed; ex.map returns the results in submission order.
        if self.jobs <= 1 or len(opts) <= 1:
            out = []
            for i, o in enumerate(opts):
                out.append(run_trial(o))
                self.progress(f"trial {i + 1}/{len(opts)}")
            return out
        with ProcessPoolExecutor(max_workers=min(self.jobs, len(opts))) as ex:
            out = []
            for i, r in enumerate(ex.map(run_trial, opts, chunksize=1)):
                out.append(r)
                self.progress(f"trial {i + 1}/{len(opts)}")
            return out

    # ---- modes

    def run(self) -> dict[str, Any]:
        """Run the experiment; return {labresult?, labpaired?, labtrials} as Python objects."""
        q = self.q
        if "branchOverrides" in q:
            return self._branches()
        if "openLoop" in q:
            return self._open_loop()
        if "tempoShift" in q:
            return self._tempo()
        if "criticality" in q:
            return self._criticality()
        cells = self.cells()
        jobs = [(c, s) for c in cells for s in self.seed_idx()]
        results = self.run_all([self.trial_opts(c, s) for c, s in jobs])
        self.trials = [
            {**r, "sweep": c["sweep"], "cellDrones": c["drones"]} for (c, _), r in zip(jobs, results)
        ]
        self.out["labresult"] = [{**c, **summarize(self._cell_trials(c))} for c in cells]
        if len(cells) >= 2:
            base = self._cell_trials(cells[0])
            self.out["labpaired"] = [
                {"cell": self._cell_name(c), **paired_compare(base, self._cell_trials(c))} for c in cells[1:]
            ]
        self.out["labtrials"] = [self._trial_row(t) for t in self.trials]
        return self.out

    def _branches(self) -> dict[str, Any]:
        """branchOverrides: the factual run, then one re-run per override k and arm (branchArms)."""
        arms: list[Any] = [
            a if a == "suppress" else _num(parse_float(a))
            for a in self.q.get("branchArms", "suppress,5").split(",")
        ]
        seeds = self.seed_idx()
        bases = [self.base_case(s) for s in seeds]
        facts = self.run_all(bases)
        plan = [(i, ev, arm) for i, f in enumerate(facts) for ev in f["overrideLog"] for arm in arms]
        runs = self.run_all([{**bases[i], "overrideArms": {ev["k"]: arm}} for i, ev, arm in plan])
        rows: list[dict[str, Any]] = []
        for i, f in enumerate(facts):
            rows.append(
                {"seed": bases[i]["seed"], "k": -1, "arm": None, **_brief(f), "log": f["overrideLog"]}
            )
            rows.extend(
                {"seed": bases[i]["seed"], "k": ev["k"], "arm": arm, **_brief(r), "event": ev}
                for (j, ev, arm), r in zip(plan, runs)
                if j == i
            )
        self.out["labtrials"] = rows
        return self.out

    def _open_loop(self) -> dict[str, Any]:
        """openLoop: the factual run with the leader recorded, then open-loop replays per arm (olArms)."""
        arms: list[Any] = [
            a if a == "ignore" else _num(parse_float(a))
            for a in self.q.get("olArms", "ignore,5,20").split(",")
        ]
        seeds = self.seed_idx()
        bases = [self.base_case(s) for s in seeds]
        facts = self.run_all([{**b, "recordLeader": True} for b in bases])
        plan = []
        for i, f in enumerate(facts):
            script = [{"tick": e["tick"], "cmds": e["cmds"]} for e in f["overrideLog"]]
            for arm in arms:
                plan.append(
                    (
                        i,
                        arm,
                        {
                            **bases[i],
                            "overrideOperator": "none",
                            "leaderControls": f["leaderControls"],
                            "scriptedCommands": [] if arm == "ignore" else script,
                            "scriptedHold": None if arm == "ignore" else arm,
                        },
                    )
                )
        runs = self.run_all([p[2] for p in plan])
        rows: list[dict[str, Any]] = []
        for i, f in enumerate(facts):
            rows.append(
                {"seed": bases[i]["seed"], "arm": "factual", **_brief(f), "ticks": len(f["leaderControls"])}
            )
            rows.extend(
                {"seed": bases[i]["seed"], "arm": arm, **_brief(r)}
                for (j, arm, _), r in zip(plan, runs)
                if j == i
            )
        self.out["labtrials"] = rows
        return self.out

    def _tempo(self) -> dict[str, Any]:
        """tempoShift: the factual run, then the first screen decision moved by each Δt."""
        shifts = [
            _num(x)
            for x in map(parse_float, self.q.get("tempoShift", "-4,-2,0,2,4").split(","))
            if npmath.isfinite(x)
        ]
        seeds = self.seed_idx()
        bases = [self.base_case(s) for s in seeds]
        facts = self.run_all(bases)
        plan = [(i, dt) for i, f in enumerate(facts) if f["ooda"]["order"] is not None for dt in shifts]
        runs = self.run_all(
            [{**bases[i], "screenAt": max(0, facts[i]["ooda"]["order"] + dt)} for i, dt in plan]
        )
        rows: list[dict[str, Any]] = []
        for i, f in enumerate(facts):
            t0 = f["ooda"]["order"]
            rows.append(
                {
                    "seed": bases[i]["seed"],
                    "dt": None,
                    "t0": t0,
                    **_brief(f),
                    "ooda": f["ooda"],
                    "decisions": f["decisions"],
                }
            )
            rows.extend(
                {"seed": bases[i]["seed"], "dt": dt, "t0": t0, **_brief(r), "ooda": r["ooda"]}
                for (j, dt), r in zip(plan, runs)
                if j == i
            )
        self.out["labtrials"] = rows
        return self.out

    def _criticality(self) -> dict[str, Any]:
        """criticality=H: the factual run, then each automation decision k held back H s."""
        h = parse_float(self.q.get("criticality", ""))
        hold = _num(h) if npmath.isfinite(h) and h else 0
        seeds = self.seed_idx()
        bases = [self.base_case(s) for s in seeds]
        facts = self.run_all(bases)
        plan = [
            (i, k, f["decisions"][k - 1])
            for i, f in enumerate(facts)
            for k in range(1, len(f["decisions"]) + 1)
        ]
        runs = self.run_all(
            [{**bases[i], "delayDecision": {"k": k, "until": dk["t"] + hold}} for i, k, dk in plan]
        )
        rows: list[dict[str, Any]] = []
        for i, f in enumerate(facts):
            rows.append({"seed": bases[i]["seed"], "k": 0, **_brief(f), "decisions": f["decisions"]})
            rows.extend(
                {
                    "seed": bases[i]["seed"],
                    "k": k,
                    "from": dk["from"],
                    "to": dk["to"],
                    "tk": dk["t"],
                    "hold": hold,
                    **_brief(r),
                }
                for (j, k, dk), r in zip(plan, runs)
                if j == i
            )
        self.out["labtrials"] = rows
        return self.out

    # ---- rows

    def _cell_trials(self, c: dict[str, Any]) -> list[dict[str, Any]]:
        """Return the trials of one cell."""
        return [
            t
            for t in self.trials
            if t["cellDrones"] == c["drones"]
            and t["order"] == c["order"]
            and t["comms"] == c["comms"]
            and t["sweep"] == c["sweep"]
        ]

    def _cell_name(self, c: dict[str, Any]) -> str:
        """Return a cell's display name (as the browser lab's)."""
        s = f"{c['drones']} drones"
        if c["drones"]:
            s += f" {c['order']}/{c['comms']}"
        if c["sweep"] is not None:
            s += f" {self.d['sweepParam']}={js_str(c['sweep'])}"
        return s

    def _trial_row(self, t: dict[str, Any]) -> dict[str, Any]:
        """Return the compact per-trial row of #labtrials (field order is part of the format)."""
        q = self.q
        row = {
            "drones": t["cellDrones"],
            "order": t["order"],
            "comms": t["comms"],
            "sweep": t["sweep"],
            "seed": t["seed"],
            "outcome": t["outcome"],
            "time": _fx(t["time"], 2),
            "leaderDamage": _fx(t["leaderDamage"], 2),
            "dronesLost": t["dronesLost"],
            "raidersKilled": t["raidersKilled"],
            "killsByDrones": t["killsByDrones"],
            "overrides": t["overrides"],
            "orderChanges": t["orderChanges"],
            "retasks": t["retasks"],
            "autoDecisions": t["autoDecisions"],
            "orderTime": t["orderTime"],
            "holdEnd": t["holdEnd"],
            "holdInsist": t["holdInsist"],
            "holdNoise": t["holdNoise"],
            "killsByLeader": t["killsByLeader"],
            "policySwitches": t.get("policySwitches", _UNDEF),
            "wing": _wing_means(t["wing"]),
            "diag": _diag_row(t["diag"]),
            "ooda": t["ooda"] if "ooda" in q else _UNDEF,
            "feintAt": t["feintAt"] if t.get("feintAt") is not None else _UNDEF,
            "raiderDeaths": t["raiderDeaths"] if "mech" in q else _UNDEF,
            "forwardUpdates": t["forwardUpdates"] if "mech" in q else _UNDEF,
            "decisions": t["decisions"] if "mech" in q else _UNDEF,
            "newAxisUpdates": t.get("newAxisUpdates", _UNDEF),
        }
        return {k: v for k, v in row.items() if v is not _UNDEF}


_UNDEF: Any = object()  # a JavaScript undefined: the key is left out of the JSON


def _fx(x: float, digits: int) -> float:
    """Return ``+x.toFixed(digits)``."""
    return float(to_fixed(x, digits))


def _brief(r: dict[str, Any]) -> dict[str, Any]:
    """Return the few result fields the branch and open-loop modes keep per run."""
    return {
        "outcome": r["outcome"],
        "time": _fx(r["time"], 2),
        "leaderDamage": _fx(r["leaderDamage"], 2),
        "dronesLost": r["dronesLost"],
        "overrides": r["overrides"],
    }


def _wing_means(w: dict[str, Any]) -> dict[str, float] | None:
    """Return the mean wing order parameters over a trial's 1 Hz samples (None if never sampled)."""
    if not w["samples"]:
        return None
    n = w["samples"]
    return {
        "polarization": _fx(w["polarization"] / n, 3),
        "milling": _fx(w["milling"] / n, 3),
        "dispersion": _fx(w["dispersion"] / n, 1),
        "nnd": _fx(w["nnd"] / n, 1),
        "alive": _fx(w["alive"] / n, 2),
    }


def _diag_row(diag: dict[str, Any]) -> Any:
    """Return the rounded per-locust-group diagnostic of a trial (left out if there were no groups)."""
    if not diag or not diag["groups"]:
        return _UNDEF
    groups = []
    for g in diag["groups"]:
        x = {**g, "dmg": _fx(g["dmg"], 1)}
        cover = _fx(g["coverSum"] / g["coverN"], 2) if g["coverN"] else None
        del x["coverSum"], x["coverN"]
        x["cover"] = cover
        groups.append(x)
    return {"dmgRaider": _fx(diag["dmgRaider"], 1), "dmgOther": _fx(diag["dmgOther"], 1), "groups": groups}


def run_lab(query: str, jobs: int | None = None) -> dict[str, Any]:
    """Run a Swarm Lab query and return {labresult?, labpaired?, labtrials}."""
    return Lab(query, jobs).run()


def _pct(x: float) -> str:
    """Python's format(x, '.0%')."""
    return f"{x:.0%}"


def summary_lines(out: dict[str, Any]) -> Iterable[str]:
    """Yield the summary lines for a lab result (as the browser lab's scripts/lab.sh printed them)."""
    if out.get("labpaired"):
        yield "-- paired vs baseline (McNemar exact; Δ = cond − base, 95% t-CI)"
        for r in out["labpaired"]:
            dt, dd = _nan(r["dTime"]), _nan(r["dLeaderDamage"])
            s = (
                f"  {r['cell']:<34} pairs={r['n']} wins b/c={r['aOnlyWins']}/{r['bOnlyWins']} "
                f"p={r['pMcNemar']:.3f} survival b/c={r['aOnlySurv']}/{r['bOnlySurv']} "
                f"p={r['pSurvival']:.3f}  dTime={dt['mean']:+.1f}s [{dt['lo']:+.1f},{dt['hi']:+.1f}]  "
                f"dDmg={dd['mean']:+.1f} [{dd['lo']:+.1f},{dd['hi']:+.1f}]"
            )
            c, n, dl = _nan(r["dContacts"]), _nan(r["dNearMisses"]), _nan(r["dDronesLost"])
            s += (
                f"  dContacts={c['mean']:+.2f} [{c['lo']:+.2f},{c['hi']:+.2f}] dNear={n['mean']:+.1f} "
                f"[{n['lo']:+.1f},{n['hi']:+.1f}]  dDronesLost={dl['mean']:+.2f} "
                f"[{dl['lo']:+.2f},{dl['hi']:+.2f}]"
            )
            yield s
    for r in out.get("labresult", []):
        tw = (
            r["timeToWin"]
            if r["timeToWin"] is not None and not npmath.isnan(r["timeToWin"])
            else float("nan")
        )
        yield (
            f"{('sweep=' + js_str(r['sweep']) + ' ') if r.get('sweep') is not None else ''}"
            f"drones={r['drones']:>2} {r['order']:<7} {r.get('comms', 'ideal'):<9} n={r['n']} "
            f"win={_pct(r['winRate'])} [{_pct(r['winCI'][0])}-{_pct(r['winCI'][1])}] "
            f"loss={_pct(r['lossRate'])} [{_pct(r['lossCI'][0])}-{_pct(r['lossCI'][1])}] tWin={tw:.1f}s "
            f"dronesLost={r['dronesLost']:.1f} leaderDmg={r['leaderDamage']:.0f} "
            f"droneKillShare={_pct(r['droneKillShare'])} glocs={r['glocs']:.2f} "
            f"accB={r.get('accBlue', 0):.1%} accR={r.get('accRed', 0):.1%} "
            f"autoSw={r.get('autoDecisions', 0):.1f} props={r.get('proposals', 0):.1f} "
            f"contacts={r.get('contacts', 0):.2f} ({_pct(r.get('contactTrials', 0))} of fights) "
            f"near={r.get('nearMisses', 0):.1f} safety={r.get('safetyOverrides', 0):.1f} "
            f"hold={r.get('holdFires', 0):.0f} rammed={r.get('rammed', 0):.2f}"
        )


def _nan(d: dict[str, Any]) -> dict[str, float]:
    """Return a paired-difference record with None (JSON null) read as NaN.

    That is what the browser's JSON round trip gives.
    """
    return {k: npmath.NAN if v is None else v for k, v in d.items()}


def main(argv: list[str] | None = None) -> int:
    """Command-line entry point."""
    ap = argparse.ArgumentParser(prog="swarmwars-lab", description=__doc__.split("\n\n")[0])
    ap.add_argument(
        "query", nargs="?", default="", help='Swarm Lab query, e.g. "drones=0,4&orders=defend&seeds=4"'
    )
    ap.add_argument(
        "--jobs", "-j", type=int, default=None, help="worker processes (default: half the logical CPUs)"
    )
    ap.add_argument(
        "--out", type=Path, default=None, help="write labresult.json, labpaired.json, labtrials.json here"
    )
    ap.add_argument("--quiet", "-q", action="store_true", help="no progress on stderr")
    ap.add_argument(
        "--watch",
        action="store_true",
        help="also print, per condition, the command that watches its first seed in 3D (the lab page's ▶)",
    )
    a = ap.parse_args(argv)
    t0 = time.time()

    def progress(s: str) -> None:
        """Print a progress line in place on stderr (unless --quiet), with the elapsed time."""
        if not a.quiet:
            print(f"\r{s}  ({time.time() - t0:.1f} s)", end="", file=sys.stderr, flush=True)

    lab = Lab(a.query, a.jobs, progress)
    out = lab.run()
    if not a.quiet:
        print("  — done", file=sys.stderr)
    if a.out is not None:
        a.out.mkdir(parents=True, exist_ok=True)
        for k, v in out.items():
            (a.out / f"{k}.json").write_text(js_json(v), encoding="utf-8")
    for line in summary_lines(out):
        print(line)
    if a.watch:
        print("-- watch in 3D (first seed of each condition)")
        play = paths.play_command()
        for c in lab.cells():
            print(f"  {' '.join(play)} --spectate '{lab.watch_query(c)}'")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
