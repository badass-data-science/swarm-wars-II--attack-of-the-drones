"""Analysis of Swarm Lab results with pandas and SciPy.

The lab's own statistics (research/experiment.py: Wilson interval, McNemar exact, t-intervals from a table)
are kept byte-identical to the browser so lab output can be compared. This module is the analysis layer on
top: results as DataFrames, and paired comparisons with SciPy's exact distributions, a rank test and bootstrap
CIs.

    from swarmwars.lab import Lab
    from swarmwars import analysis as an

    lab = Lab('drones=0,8&orders=defend,autoScreen&seeds=32&locusts=24'); lab.run()
    df = an.trials_frame(lab.trials)               # one row per trial; 'cell' names the condition
    an.rates(df, 'win')                           # win rate per cell, Wilson 95% CI
    an.compare(df, 'leaderDamage')                 # every cell vs the first, paired by seed
    an.compare_rates(df, 'win')                    # exact McNemar on discordant pairs
    an.groups_frame(lab.trials)                    # per-locust-group diagnostics, long format

Seeds are common random numbers: trial `seed` is the same initial situation in every cell, so comparisons are
paired by seed.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from typing import Any

import numpy as np
import pandas as pd
from scipy import stats

from .core.jsnum import js_str

# Result fields that are per-event lists; they get their own frames instead of columns.
_LISTS = ("overrideLog", "leaderControls", "decisions", "raiderDeaths")


def cell_name(drones: int, order: str, comms: str, sweep: Any = None, sweep_param: str = "") -> str:
    """Return a condition's name as the lab prints it ("8 drones autoScreen/ideal screenRange=300")."""
    s = f"{drones} drones"
    if drones:
        s += f" {order}/{comms}"
    if sweep is not None and not (isinstance(sweep, float) and np.isnan(sweep)):
        s += f' {sweep_param or "sweep"}={js_str(sweep)}'
    return s


def trials_frame(trials: Iterable[dict[str, Any]], sweep_param: str = "") -> pd.DataFrame:
    """Return one row per trial of the lab results, with flattened and derived columns.

    Scalar result fields become columns; nested ones are flattened (shots_blue, wing_*, orderTime_*, ooda_*,
    diag_dmgRaider); wing order parameters are means over the 1 Hz samples; outcome flags (win, loss,
    survived) and `cell` (naming the condition) are added. Per-event lists are left out (see the *_frame
    functions); `nGroups` counts locust groups.
    """
    rows = []
    for t in trials:
        r: dict[str, Any] = {}
        for k, v in t.items():
            # Per-event lists (override log, leader controls, decisions, raider deaths) are not columns; the
            # *_frame functions give them in long format.
            if k in _LISTS:
                continue
            if k == "diag":
                r["diag_dmgRaider"] = v["dmgRaider"]
                r["diag_dmgOther"] = v["dmgOther"]
                r["nGroups"] = len(v["groups"])
            elif k == "wing":
                # Wing order parameters are stored as sums over the 1 Hz samples: divide by the sample count
                # for means.
                n = v["samples"]
                r["wing_samples"] = n
                for q in ("polarization", "milling", "dispersion", "nnd", "alive"):
                    r[f"wing_{q}"] = v[q] / n if n else np.nan
            # Any other nested record (shots, orderTime, ooda, …) becomes one column per field: <key>_<field>.
            elif isinstance(v, dict):
                for kk, vv in v.items():
                    r[f"{k}_{kk}"] = vv
            else:
                r[k] = v
        # Name the cell by its own wing size (cellDrones, set by the lab): when `drones` is the swept
        # parameter, the trial's `drones` field holds the swept value instead.
        drones = t.get("cellDrones", t["drones"])
        r["cellDrones"] = drones
        r["cell"] = cell_name(drones, t["order"], t["comms"], t.get("sweep"), sweep_param)
        r["win"] = t["outcome"] == "win"
        r["loss"] = t["outcome"] == "loss"
        r["survived"] = t["outcome"] != "loss"
        rows.append(r)
    df = pd.DataFrame(rows)
    if "cell" in df:
        # An ordered categorical keeps the cells in the lab's order (first appearance) in groupby and plots.
        df["cell"] = pd.Categorical(df["cell"], categories=list(dict.fromkeys(df["cell"])), ordered=True)
    return df


def _events(trials: Iterable[dict[str, Any]], key: str) -> pd.DataFrame:
    """Return the per-event list `key` of every trial in long format, with the trial's seed and cell."""
    rows = []
    for t in trials:
        cell = cell_name(t.get("cellDrones", t["drones"]), t["order"], t["comms"], t.get("sweep"))
        for i, e in enumerate(t.get(key) or []):
            rows.append({"seed": t["seed"], "cell": cell, "i": i, **e})
    return pd.DataFrame(rows)


def groups_frame(trials: Iterable[dict[str, Any]]) -> pd.DataFrame:
    """Return the per-locust-group diagnostics: one row per trial and group k.

    Columns: size, spawn/seen/cover/arrival times, cover (mean screening drones on the group's bearing while
    inbound), damage, hits and how its locusts died.
    """
    rows = []
    for t in trials:
        cell = cell_name(t.get("cellDrones", t["drones"]), t["order"], t["comms"], t.get("sweep"))
        for k, g in enumerate(t["diag"]["groups"]):
            row = {"seed": t["seed"], "cell": cell, "k": k, **g}
            # Mean screening drones on the group's bearing while it was inbound: a running sum over coverN
            # samples.
            row["cover"] = g["coverSum"] / g["coverN"] if g["coverN"] else np.nan
            rows.append(row)
    return pd.DataFrame(rows)


def decisions_frame(trials: Iterable[dict[str, Any]]) -> pd.DataFrame:
    """Return every automation decision (t, from, to) of every trial."""
    return _events(trials, "decisions")


def raider_deaths_frame(trials: Iterable[dict[str, Any]]) -> pd.DataFrame:
    """Return where and when raiders died (t, distance d from the leader, killed by a drone)."""
    return _events(trials, "raiderDeaths")


def overrides_frame(trials: Iterable[dict[str, Any]]) -> pd.DataFrame:
    """Return every operator override (simulated operators) of every trial."""
    return _events(trials, "overrideLog")


def wilson_ci(k: int, n: int, level: float = 0.95) -> tuple[float, float]:
    """Return the Wilson score interval for k successes in n trials (SciPy)."""
    if not n:
        return (np.nan, np.nan)
    ci = stats.binomtest(int(k), int(n)).proportion_ci(confidence_level=level, method="wilson")
    return float(ci.low), float(ci.high)


def rates(df: pd.DataFrame, event: str = "win", by: str = "cell", level: float = 0.95) -> pd.DataFrame:
    """Return per group: n, k (trials where the boolean column `event` holds), rate and Wilson CI."""
    out = []
    for key, g in df.groupby(by, observed=True, sort=False):
        k, n = int(g[event].sum()), len(g)
        lo, hi = wilson_ci(k, n, level)
        out.append({by: key, "n": n, "k": k, "rate": k / n if n else np.nan, "lo": lo, "hi": hi})
    return pd.DataFrame(out)


def _pairs(df: pd.DataFrame, column: str, by: str, baseline: Any) -> tuple[Any, pd.DataFrame]:
    """Return (baseline label, seed × condition table of `column`)."""
    # One row per seed, one column per condition; each (seed, condition) holds a single trial, so "first" just
    # picks it.
    wide = df.pivot_table(index="seed", columns=by, values=column, aggfunc="first", observed=True)
    # Columns in the lab's order, so the default baseline is the first condition run.
    labels = (
        list(df[by].cat.categories)
        if isinstance(df[by].dtype, pd.CategoricalDtype)
        else list(dict.fromkeys(df[by]))
    )
    labels = [x for x in labels if x in wide.columns]
    base = labels[0] if baseline is None else baseline
    return base, wide[labels]


def compare(
    df: pd.DataFrame,
    metric: str,
    by: str = "cell",
    baseline: Any = None,
    level: float = 0.95,
    n_boot: int = 9999,
    seed: int = 0,
) -> pd.DataFrame:
    """Compare every condition with the baseline (default: the first) on a numeric metric, paired by seed.

    Per condition: pairs n; mean, median and SD of the differences (condition − baseline); a t-interval with
    the exact t quantile and the paired t-test p; the Wilcoxon signed-rank p (zero differences dropped, the
    usual choice when many fights tie at zero damage); and a bootstrap BCa interval for the mean difference
    (fixed `seed`, so the analysis reproduces).
    """
    base, wide = _pairs(df, metric, by, baseline)
    rng = np.random.default_rng(seed)
    out = []
    for c in wide.columns:
        if c == base:
            continue
        # Paired differences condition − baseline; seeds missing from either condition drop out.
        d = (wide[c] - wide[base]).dropna().to_numpy(dtype=float)
        n = len(d)
        row: dict[str, Any] = {
            by: c,
            "baseline": base,
            "metric": metric,
            "n": n,
            "mean": d.mean() if n else np.nan,
            "median": float(np.median(d)) if n else np.nan,
            "sd": d.std(ddof=1) if n > 1 else np.nan,
        }
        if n > 1:
            se = row["sd"] / np.sqrt(n)
            # Two-sided t interval of the mean difference with the exact Student t quantile (SciPy), not a
            # table.
            h = stats.t.ppf(0.5 + level / 2, n - 1) * se
            row.update(t_lo=row["mean"] - h, t_hi=row["mean"] + h)
            # With no spread the t-test is undefined: p = 1 if every difference is 0, else 0.
            row["p_t"] = (
                float(stats.ttest_1samp(d, 0.0).pvalue)
                if row["sd"] > 0
                else (1.0 if row["mean"] == 0 else 0.0)
            )
            # Wilcoxon signed-rank on the non-zero differences (Wilcoxon's original zero handling).
            nz = d[d != 0]
            row["p_wilcoxon"] = float(stats.wilcoxon(nz).pvalue) if len(nz) else 1.0
            # BCa bootstrap from the seeded generator, so the same call gives the same interval.
            if row["sd"] > 0:
                bs = stats.bootstrap(
                    (d,), np.mean, confidence_level=level, n_resamples=n_boot, method="BCa", random_state=rng
                )
                row.update(
                    boot_lo=float(bs.confidence_interval.low), boot_hi=float(bs.confidence_interval.high)
                )
            else:
                row.update(boot_lo=row["mean"], boot_hi=row["mean"])
        out.append(row)
    return pd.DataFrame(out)


def compare_rates(
    df: pd.DataFrame, event: str = "win", by: str = "cell", baseline: Any = None
) -> pd.DataFrame:
    """Compare a binary outcome of every condition with the baseline, paired by seed.

    The outcome is a boolean column. Reports the discordant pairs b (baseline only) and c (condition only),
    the exact McNemar p (two-sided binomial test of b in b + c) and the change in rate.
    """
    base, wide = _pairs(df.assign(**{event: df[event].astype(float)}), event, by, baseline)
    out = []
    for c in wide.columns:
        if c == base:
            continue
        pair = wide[[base, c]].dropna()
        # Booleans were pivoted as floats (NaN marks a missing pair); > 0.5 turns them back into booleans.
        x, y = pair[base].to_numpy() > 0.5, pair[c].to_numpy() > 0.5
        # Discordant pairs: b seeds where only the baseline had the event, cc where only the condition did.
        b, cc = int((x & ~y).sum()), int((~x & y).sum())
        # Exact McNemar: under H0 each discordant pair goes either way with probability 1/2.
        p = float(stats.binomtest(b, b + cc, 0.5).pvalue) if b + cc else 1.0
        out.append(
            {
                by: c,
                "baseline": base,
                "event": event,
                "n": len(pair),
                "baseOnly": b,
                "condOnly": cc,
                "p_mcnemar": p,
                "rateBase": x.mean() if len(pair) else np.nan,
                "rateCond": y.mean() if len(pair) else np.nan,
            }
        )
    return pd.DataFrame(out)


def summary(
    df: pd.DataFrame, metrics: Sequence[str] = ("leaderDamage", "dronesLost", "time"), by: str = "cell"
) -> pd.DataFrame:
    """Return per-condition means and SDs of the metrics, with win and loss rates."""
    g = df.groupby(by, observed=True, sort=False)
    out = g[list(metrics)].agg(["mean", "std"])
    out.columns = [f"{m}_{s}" for m, s in out.columns]
    out.insert(0, "n", g.size())
    out.insert(1, "winRate", g["win"].mean())
    out.insert(2, "lossRate", g["loss"].mean())
    return out.reset_index()
