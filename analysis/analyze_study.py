#!/usr/bin/env python3
"""Analyze Swarm Wars II study bundles (starfighter-study-*.json; the file prefix predates the rename).

pandas, NumPy and SciPy. Produces:
  * trials.csv              one row per participant x trial (tidy/long format)
  * participant_means.csv   one row per participant x condition
and prints per-condition descriptive statistics with 95% CIs, plus
within-subject main effects of the 2x2 factors (autonomy, comms) computed on
participant-level differences (paired t).

Usage:  python3 analysis/analyze_study.py path/to/bundles/*.json [-o outdir]
Replays inside the bundles can be re-simulated in the game (scripts/play_py.sh --replay, or
scripts/counterfactuals.py open-loop) to derive new metrics; this script uses the stored per-trial results.
"""

import argparse
import json
import math
import os
from collections.abc import Iterable

import numpy as np
import pandas as pd
from scipy import stats

from statkit import as_array, mean, mean_ci


def tcrit(df: int) -> float:
    """Return the two-sided 95% Student t critical value for df degrees of freedom (NaN for df < 1)."""
    return float("nan") if df <= 0 else float(stats.t.ppf(0.975, df))


def ci(xs: Iterable[float]) -> tuple[float, float, float, int]:
    """Return the mean, 95% t interval and n of the non-NaN values in xs: (mean, low, high, n).

    The interval is NaN for n < 2 (no spread to estimate).
    """
    x = as_array(xs)
    x = x[~np.isnan(x)]
    return (*mean_ci(x, lambda n: tcrit(n - 1)), x.size)


METRICS = [  # per-trial results stored in each trial's result
    "survived",
    "time",
    "kills",
    "droneKills",
    "damageTaken",
    "hullEnd",
    "accuracy",
    "glocs",
    "commands",
    "commandsPerMin",
    "autoDecisions",
    "dronesLost",
    "wingNearMisses",
    "wingContacts",
]
TLX = ["mental", "physical", "temporal", "performance", "effort", "frustration", "raw"]
"""NASA-TLX workload subscales and their unweighted mean (raw TLX)."""
CTL = ["activity", "pitchRms", "rollRms", "pitchRevPerMin", "rollRevPerMin"]
"""Control-activity measures of the pilot's stick inputs (result.control)."""


def load(paths: list[str]) -> pd.DataFrame:
    """Return study bundles flattened to one row per (participant, trial).

    Columns: participant, protocol, position, condition and its factors (autonomy, comms), seed, simulation
    version, the outcome METRICS, workload (tlx_*), control activity (ctl_*), the stated drone value and the
    comment. Files that are not study bundles are skipped with a message. The cells keep the values as
    stored (None where a field is missing; survived as 1 or 0).
    """
    rows = []
    for p in paths:
        with open(p) as f:
            b = json.load(f)
        if b.get("kind") != "starfighter-study":
            print(f"skip {p}: not a study bundle")
            continue
        for t in b["trials"]:
            r = {
                "participant": b["participant"],
                "protocol": b["protocol"]["name"],
                "position": t["index"] + 1,
                "condition": t["condition"]["id"],
                "autonomy": t["condition"]["autonomy"],
                "comms": t["condition"]["comms"],
                "seed": t["seed"],
                "simVersion": b.get("simVersion", "unversioned"),
            }
            for m in METRICS:
                v = t["result"].get(m)
                r[m] = (1 if v else 0) if m == "survived" else v
            for k in TLX:
                r[f"tlx_{k}"] = (t.get("tlx") or {}).get(k)
            ctl = t["result"].get("control") or {}
            for k in CTL:
                r[f"ctl_{k}"] = ctl.get(k)
            # Stated λ: pilot damage points one drone is worth (None = not answered).
            r["droneValue"] = t.get("droneValue")
            r["comment"] = t.get("comment", "")
            rows.append(r)
    return pd.DataFrame(rows, dtype=object)


def main() -> None:
    """Summarize study bundles (the command line).

    Prints per-condition means with 95% CIs, the within-subject main effects of each factor and paired
    differences against the baseline condition, and writes trials.csv and participant_means.csv to --outdir.
    """
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("bundles", nargs="+")
    ap.add_argument("-o", "--outdir", default=".")
    a = ap.parse_args()
    trials = load(a.bundles)
    if trials.empty:
        print("no data")
        return
    versions = sorted(trials["simVersion"].unique())
    print("simulation version(s):", ", ".join(versions))
    if len(versions) > 1:
        print(
            "WARNING: bundles come from different simulation versions;"
            " the same seed may not have produced the same scenario."
        )
    os.makedirs(a.outdir, exist_ok=True)
    trials.to_csv(os.path.join(a.outdir, "trials.csv"), index=False, lineterminator="\r\n")

    outcomes = METRICS + ["droneValue"] + [f"tlx_{k}" for k in TLX] + [f"ctl_{k}" for k in CTL]
    # participant x condition means of the answered values (each cell normally has one trial)
    values = trials[outcomes].apply(pd.to_numeric).astype(float)
    pm = (
        values.groupby([trials["participant"], trials["condition"]], sort=True)
        .agg(lambda v: mean(v.dropna()))
        .reset_index()
    )
    pm.to_csv(os.path.join(a.outdir, "participant_means.csv"), index=False, lineterminator="\r\n")

    parts = sorted(trials["participant"].unique())
    conds = sorted(trials["condition"].unique())
    print(f'{len(parts)} participants, {len(trials)} trials, conditions: {", ".join(conds)}\n')
    show = [
        "survived",
        "kills",
        "damageTaken",
        "commandsPerMin",
        "ctl_pitchRevPerMin",
        "tlx_raw",
        "droneValue",
    ]
    print(f'{"condition":<10}' + "".join(f"{m:>26}" for m in show))
    for c in conds:
        line = f"{c:<10}"
        for m in show:
            mu, lo, hi, n = ci(pm.loc[pm["condition"] == c, m])
            line += f"{mu:>10.2f} [{lo:>6.2f},{hi:>6.2f}]"
        print(line)

    # Within-subject main effects for a 2x2 autonomy x comms design: participant × condition tables per
    # metric, and each condition's factor levels.
    wide = {m: pm.pivot(index="participant", columns="condition", values=m) for m in show}
    meta = trials.drop_duplicates("condition", keep="last").set_index("condition")[["autonomy", "comms"]]

    def effect(metric: str, factor: str, a_level: str, b_level: str) -> tuple[float, float, float, int]:
        """Return the within-subject effect of one factor on `metric`: ci() of per-participant differences.

        For each participant: mean(metric at b_level) − mean(metric at a_level), each mean over the other
        factor's levels (missing cells skipped).
        """
        w = wide[metric]

        def level(lv: str) -> pd.DataFrame:
            """Return the participant × condition columns of w whose `factor` is at level lv."""
            return w[[c for c in w.columns if meta.loc[c, factor] == lv]]

        A = level(a_level).apply(lambda r: mean(r.dropna()), axis=1)
        B = level(b_level).apply(lambda r: mean(r.dropna()), axis=1)
        return ci((B - A).dropna())

    if len(parts) >= 2 and set(meta["autonomy"]) <= {"manual", "adaptive"}:
        print("\nWithin-subject main effects (B − A, participant-level paired; 95% t-CI):")
        for metric in show:
            for a_lv, b_lv, name in (("manual", "adaptive", "autonomy"), ("ideal", "contested", "comms")):
                mu, lo, hi, n = effect(metric, name, a_lv, b_lv)
                flag = " *" if not math.isnan(lo) and (lo > 0 or hi < 0) else ""
                print(
                    f"  {metric:<16} {name:<9} {b_lv:>9} − {a_lv:<8} {mu:+8.2f}"
                    f" [{lo:+.2f}, {hi:+.2f}] n={n}{flag}"
                )
    if len(parts) >= 2:
        base = conds[0]
        print(f"\nPaired differences vs {base} (participant-level, 95% t-CI):")
        for c in conds:
            if c == base:
                continue
            for metric in show:
                mu, lo, hi, n = ci((wide[metric][c] - wide[metric][base]).dropna())
                flag = " *" if not math.isnan(lo) and (lo > 0 or hi < 0) else ""
                print(f"  {c:<6} {metric:<16} {mu:+8.2f} [{lo:+.2f}, {hi:+.2f}] n={n}{flag}")
    print(f'\nWrote {os.path.join(a.outdir, "trials.csv")} and participant_means.csv')


if __name__ == "__main__":
    main()
