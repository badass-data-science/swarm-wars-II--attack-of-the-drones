"""Publication figures for Swarm Lab results (matplotlib), shared by the lab notebook, scripts and papers.

Every plot takes the trials frame (``analysis.trials_frame`` / ``Lab.frame()``), so a paper's figure is drawn
by the same code used to explore. Figures are made for print:

* sizes are journal column widths: ``SINGLE`` (89 mm) and ``DOUBLE`` (183 mm), with 7–9 pt type at that size;
* ``save`` writes vector PDF / SVG with TrueType (Type 42) fonts embedded, which journals accept and which
  stay
  editable, and raster PNG / TIFF at 600 dpi (``dpi=1200`` for pure line art, as some journals ask);
* colours carry the condition (fixed order, a colour-vision-deficiency-checked palette; the no-drone baseline
  is
  grey), and every condition is also named on an axis or in a label, so nothing relies on colour alone.

Use ``with style():`` (or the functions here, which apply it) so screen previews match the saved files.
"""

from __future__ import annotations

import contextlib
from collections.abc import Iterator, Sequence
from pathlib import Path
from typing import Any

import matplotlib as mpl
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.axes import Axes
from matplotlib.figure import Figure

from .analysis import cell_name, compare, rates

MM = 1 / 25.4
SINGLE = 89 * MM  # one journal column (inches)
ONE_HALF = 120 * MM
DOUBLE = 183 * MM  # full page width
PRINT_DPI = 600

# Categorical slots (fixed order, validated for colour-vision deficiency on white); the baseline is neutral
# grey.
PALETTE = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
BASELINE = "#8a8a8a"
OTHER = "#bdbdbd"
INK = "#191919"
INK2 = "#666666"
GRID = "#e3e3e3"

RC: dict[str, Any] = {
    "figure.dpi": 150,  # screen preview; files use savefig.dpi
    "savefig.dpi": PRINT_DPI,
    "savefig.bbox": "tight",
    "savefig.pad_inches": 0.02,
    "pdf.fonttype": 42,
    "ps.fonttype": 42,
    "svg.fonttype": "none",  # SVG text stays text
    "font.family": "sans-serif",
    "font.sans-serif": ["Arial", "Helvetica", "Liberation Sans", "DejaVu Sans"],
    "font.size": 8,
    "axes.titlesize": 8,
    "axes.labelsize": 8,
    "xtick.labelsize": 7,
    "ytick.labelsize": 7,
    "legend.fontsize": 7,
    "axes.linewidth": 0.6,
    "axes.edgecolor": INK2,
    "axes.labelcolor": INK,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.grid": True,
    "grid.color": GRID,
    "grid.linewidth": 0.5,
    "axes.axisbelow": True,
    "xtick.color": INK2,
    "ytick.color": INK2,
    "xtick.major.width": 0.6,
    "ytick.major.width": 0.6,
    "xtick.major.size": 2.5,
    "ytick.major.size": 2.5,
    "lines.linewidth": 1.2,
    "lines.markersize": 4,
    "legend.frameon": False,
    "text.color": INK,
}


@contextlib.contextmanager
def style() -> Iterator[None]:
    """Apply the print style (rcParams) inside the block."""
    with mpl.rc_context(RC):
        yield


def save(
    fig: Figure, path: str | Path, formats: Sequence[str] = ("pdf", "png"), dpi: int = PRINT_DPI
) -> list[Path]:
    """Write the figure as path.<fmt> for each format (pdf/svg vector with embedded fonts; png/tiff at `dpi`).

    Return the files written.
    """
    base = Path(path)
    if base.suffix.lstrip(".") in ("pdf", "svg", "png", "tif", "tiff", "eps"):
        formats, base = (base.suffix.lstrip("."),), base.with_suffix("")
    base.parent.mkdir(parents=True, exist_ok=True)
    out = []
    with style():
        for f in formats:
            p = base.with_suffix("." + f)
            kw: dict[str, Any] = {"dpi": dpi}
            if f in ("tif", "tiff"):
                kw["pil_kwargs"] = {"compression": "tiff_lzw"}
            fig.savefig(p, **kw)
            out.append(p)
    return out


def condition(df: pd.DataFrame) -> pd.Series:
    """Return each trial's condition (drones, order, comms; the sweep value left out), as a name."""
    drones = df["cellDrones"] if "cellDrones" in df else df["drones"]
    return pd.Series(
        [cell_name(int(d), o, c) for d, o, c in zip(drones, df["order"], df["comms"])], index=df.index
    )


def colors(df: pd.DataFrame) -> dict[str, str]:
    """Return a colour per condition: the baseline (0 drones) grey, the rest palette slots in order.

    Slots go in order of appearance (fixed, never cycled): a ninth condition and beyond are light grey.
    """
    out: dict[str, str] = {}
    i = 0
    for name in dict.fromkeys(condition(df)):
        if name.startswith("0 drones"):
            out[name] = BASELINE
        else:
            out[name] = PALETTE[i] if i < len(PALETTE) else OTHER
            i += 1
    return out


def _cell_colors(df: pd.DataFrame) -> dict[str, str]:
    """Return the colour of each cell (a condition at one sweep value) from its condition."""
    cols = colors(df)
    first = df.assign(condition=condition(df)).drop_duplicates("cell")
    return {str(c): cols[k] for c, k in zip(first["cell"], first["condition"])}


def _fig(ax: Axes | None, size: tuple[float, float]) -> tuple[Figure, Axes]:
    """Return (figure, axes): the given axes' figure, or a new figure of `size` inches."""
    if ax is not None:
        return ax.figure, ax
    fig, ax = plt.subplots(figsize=size, layout="constrained")
    return fig, ax


def plot_rates(df: pd.DataFrame, event: str = "win", ax: Axes | None = None, level: float = 0.95) -> Figure:
    """Draw a dot plot of the rate of `event` (win, loss, survived) per cell.

    With Wilson intervals; cells from top to bottom.
    """
    with style():
        r = rates(df, event, "cell", level)
        fig, ax = _fig(ax, (SINGLE, 0.35 + 0.17 * len(r)))
        cc = _cell_colors(df)
        y = np.arange(len(r))[::-1]
        for yi, (_, row) in zip(y, r.iterrows()):
            col = cc[str(row["cell"])]
            ax.plot([row["lo"] * 100, row["hi"] * 100], [yi, yi], color=col, lw=1.2, solid_capstyle="round")
            ax.plot(row["rate"] * 100, yi, "o", color=col, mec="white", mew=0.6, ms=5)
            ax.annotate(
                f"{row['k']}/{row['n']}",
                (101, yi),
                va="center",
                fontsize=6,
                color=INK2,
                annotation_clip=False,
            )
        ax.set_yticks(y, [str(c) for c in r["cell"]])
        ax.set_xlim(-2, 100)
        ax.set_ylim(-0.6, len(r) - 0.4)
        ax.set_xlabel(f"{event} rate (%) · {int(level * 100)}% Wilson CI")
        ax.grid(axis="y", visible=False)
        return fig


def _sweep_ticks(ax: Axes, df: pd.DataFrame) -> None:
    """Put x ticks at the swept values (what was run), unless there are too many to label."""
    v = sorted(set(df["sweep"].dropna().astype(float)))
    if 1 < len(v) <= 8:
        ax.set_xticks(v, [f"{x:g}" for x in v])
        ax.grid(axis="x", visible=False)


def plot_sweep(
    df: pd.DataFrame,
    sweep_param: str,
    event: str = "win",
    label: str | None = None,
    ax: Axes | None = None,
    level: float = 0.95,
) -> Figure:
    """Rate of `event` against the swept parameter: one line per condition, its Wilson interval as a band."""
    with style():
        fig, ax = _fig(ax, (SINGLE, SINGLE * 0.72))
        d = df.assign(condition=condition(df))
        cols = colors(df)
        for name, g in d.groupby("condition", sort=False):
            r = rates(g, event, "sweep", level).sort_values("sweep")
            x = r["sweep"].to_numpy(dtype=float)
            col = cols[str(name)]
            ax.fill_between(x, r["lo"] * 100, r["hi"] * 100, color=col, alpha=0.15, lw=0)
            ax.plot(x, r["rate"] * 100, "-o", color=col, ms=3.5, mec="white", mew=0.5, label=str(name))
        ax.set_ylim(-2, 102)
        ax.set_xlabel(label or sweep_param)
        _sweep_ticks(ax, df)
        ax.set_ylabel(f"{event} rate (%)")
        if d["condition"].nunique() > 1:
            ax.legend(loc="best", handlelength=1.5)
        return fig


def plot_paired(
    df: pd.DataFrame,
    metric: str = "leaderDamage",
    label: str | None = None,
    ax: Axes | None = None,
    level: float = 0.95,
    interval: str = "t",
) -> Figure:
    """Draw a forest plot of paired differences (condition − baseline, matched by seed) in `metric`.

    Mean and its `interval` ('t' or 'boot' BCa) per condition against the first cell, with the zero line.
    """
    with style():
        c = compare(df, metric, "cell", level=level)
        fig, ax = _fig(ax, (SINGLE, 0.45 + 0.17 * max(1, len(c))))
        cc = _cell_colors(df)
        y = np.arange(len(c))[::-1]
        ax.axvline(0, color=INK2, lw=0.6)
        for yi, (_, row) in zip(y, c.iterrows()):
            col = cc[str(row["cell"])]
            lo, hi = row.get(f"{interval}_lo", np.nan), row.get(f"{interval}_hi", np.nan)
            if np.isfinite(lo):
                ax.plot([lo, hi], [yi, yi], color=col, lw=1.2, solid_capstyle="round")
            ax.plot(row["mean"], yi, "s", color=col, mec="white", mew=0.6, ms=4.5)
        ax.set_yticks(y, [str(x) for x in c["cell"]])
        ax.set_ylim(-0.6, len(c) - 0.4)
        base = c["baseline"].iloc[0] if len(c) else ""
        ax.set_xlabel(f"Δ {label or metric} vs {base} · {int(level * 100)}% CI")
        ax.grid(axis="y", visible=False)
        return fig


def plot_paired_sweep(
    df: pd.DataFrame,
    sweep_param: str,
    metric: str = "leaderDamage",
    label: str | None = None,
    sweep_label: str | None = None,
    ax: Axes | None = None,
    level: float = 0.95,
) -> Figure:
    """Plot the paired difference in `metric` against the swept parameter.

    At each sweep value, every condition minus the baseline condition (the first, usually 0 drones) at that
    same value, matched by seed; mean with t-interval.
    """
    with style():
        fig, ax = _fig(ax, (SINGLE, SINGLE * 0.72))
        d = df.assign(condition=condition(df))
        conds = list(dict.fromkeys(d["condition"]))
        cols = colors(df)
        rows = []
        for v, g in d.groupby("sweep", sort=True):
            c = compare(g, metric, "condition", baseline=conds[0], level=level)
            rows.append(c.assign(sweep=v))
        r = pd.concat(rows, ignore_index=True) if rows else pd.DataFrame()
        ax.axhline(0, color=INK2, lw=0.6)
        for name, g in r.groupby("condition", sort=False) if len(r) else []:
            g = g.sort_values("sweep")
            x = g["sweep"].to_numpy(dtype=float)
            col = cols[str(name)]
            if "t_lo" in g:
                ax.fill_between(x, g["t_lo"], g["t_hi"], color=col, alpha=0.15, lw=0)
            ax.plot(x, g["mean"], "-s", color=col, ms=3.5, mec="white", mew=0.5, label=str(name))
        ax.set_xlabel(sweep_label or sweep_param)
        _sweep_ticks(ax, df)
        ax.set_ylabel(f"Δ {label or metric} vs {conds[0]}")
        if len(r) and r["condition"].nunique() > 1:
            ax.legend(loc="best", handlelength=1.5)
        return fig


def plot_distribution(
    df: pd.DataFrame, metric: str = "time", label: str | None = None, ax: Axes | None = None
) -> Figure:
    """Every trial's `metric` per cell (points, deterministic jitter) with the median and quartiles."""
    with style():
        cells = list(df["cell"].cat.categories if hasattr(df["cell"], "cat") else dict.fromkeys(df["cell"]))
        fig, ax = _fig(ax, (SINGLE, 0.35 + 0.17 * len(cells)))
        cc = _cell_colors(df)
        y0 = np.arange(len(cells))[::-1]
        for yi, cell in zip(y0, cells):
            v = df.loc[df["cell"] == cell, metric].to_numpy(dtype=float)
            v = v[np.isfinite(v)]
            if not len(v):
                continue
            col = cc[str(cell)]
            jit = (np.arange(len(v)) * 0.618034 % 1 - 0.5) * 0.45  # golden-ratio jitter: reproducible, even
            ax.plot(v, yi + jit, "o", color=col, ms=2.5, alpha=0.65, mew=0)
            q1, med, q3 = np.percentile(v, [25, 50, 75])
            ax.plot([q1, q3], [yi, yi], color=INK, lw=0.8)
            ax.plot([med, med], [yi - 0.3, yi + 0.3], color=INK, lw=1.4)
        ax.set_yticks(y0, [str(c) for c in cells])
        ax.set_ylim(-0.6, len(cells) - 0.4)
        ax.set_xlabel(f"{label or metric} (points: trials; bar: median, line: IQR)")
        ax.grid(axis="y", visible=False)
        return fig


def lab_figure(df: pd.DataFrame, sweep_param: str = "", sweep_label: str | None = None) -> Figure:
    """Draw an overview of a Swarm Lab run at double-column width.

    Win and loss rates, and the paired differences in leader damage and drones lost against the baseline (the
    first cell; with a sweep, the first condition at each value).
    """
    with style():
        n = df["cell"].nunique()
        h = max(2.2, 0.5 + 0.17 * n)
        fig, axs = plt.subplots(2, 2, figsize=(DOUBLE, 2 * h), layout="constrained")
        if sweep_param:
            plot_sweep(df, sweep_param, "win", sweep_label, ax=axs[0, 0])
            plot_sweep(df, sweep_param, "loss", sweep_label, ax=axs[0, 1])
        else:
            plot_rates(df, "win", ax=axs[0, 0])
            plot_rates(df, "loss", ax=axs[0, 1])
            axs[0, 1].set_yticklabels([])
        if sweep_param and condition(df).nunique() > 1:
            plot_paired_sweep(df, sweep_param, "leaderDamage", "leader damage", sweep_label, ax=axs[1, 0])
            plot_paired_sweep(df, sweep_param, "dronesLost", "drones lost", sweep_label, ax=axs[1, 1])
        elif n > 1 and not sweep_param:
            plot_paired(df, "leaderDamage", "leader damage", ax=axs[1, 0])
            plot_paired(df, "dronesLost", "drones lost", ax=axs[1, 1])
            axs[1, 1].set_yticklabels([])
        else:
            axs[1, 0].set_visible(False)
            axs[1, 1].set_visible(False)
        for a, t in zip(axs.flat, "abcd"):
            a.set_title(t, loc="left", fontweight="bold")
        return fig
