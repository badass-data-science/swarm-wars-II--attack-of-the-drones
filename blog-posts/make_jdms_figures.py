"""Draw the journal manuscript's figures 1-7, with the original runs and the replication side by side.

Usage: python3 blog-posts/make_jdms_figures.py ORIGINAL_SMOKE RERUN_SMOKE OUT_DIR [--dpi N]
(two directories of lab outputs laid out as .smoke/<batch>/, and where figure-1.png ... figure-7.png go).
Figure 1, the architecture, is drawn by make_figures.py's function. Means and 95 % intervals are computed as there
(normal approximation), except figure 4's, which are those the analysis reports print.
"""

import argparse
import os
from collections import defaultdict

import make_figures
from make_figures import BLUE, INK, INK2, J, ORANGE, SURF, ci, plt, rows, zero

parser = argparse.ArgumentParser(description="Draw the journal manuscript's figures.")
parser.add_argument("original_smoke", help="lab outputs of the original runs")
parser.add_argument("rerun_smoke", help="lab outputs of the replication")
parser.add_argument("out_dir", help="where the figures go")
parser.add_argument("--dpi", type=int, default=300, help="resolution of the PNG files (default %(default)s)")
args = parser.parse_args()
OLD, NEW, OUT = args.original_smoke, args.rerun_smoke, args.out_dir
plt.rcParams["savefig.dpi"] = args.dpi
GRAY = "#767676"
RUNS = (("original run", OLD, GRAY, "white"), ("replication", NEW, BLUE, BLUE))


def cells(root, batch, prefix, key="sweep"):
    """Return {key value: {seed: row}} for the rows of one batch's files."""
    out = defaultdict(dict)
    for r in rows(os.path.join(root, batch), prefix):
        out[r[key]][r["seed"]] = r
    return out


def diff(a, b):
    """Return the mean and interval of J(10), a minus b, over their shared seeds (zeros if identical)."""
    d = [J(a[s]) - J(b[s]) for s in a if s in b]
    assert d
    return ci(d) if any(d) else (0.0, 0.0, 0.0)


def save(fig, n):
    """Write figure n at the chosen resolution."""
    fig.savefig(os.path.join(OUT, f"figure-{n}.png"), bbox_inches="tight", facecolor=SURF)
    plt.close(fig)


def paired_forest(n, items, xlabel, figsize=(7.4, 4.0)):
    """Draw [(label, original (mean, lo, hi), replication (mean, lo, hi))] as paired dots and intervals."""
    fig, ax = plt.subplots(figsize=figsize)
    for i, (_, *pair) in enumerate(items):
        y = len(items) - 1 - i
        for (name, _, col, face), (m, lo, hi), dy in zip(RUNS, pair, (0.17, -0.17)):
            ax.plot([lo, hi], [y + dy] * 2, color=col, lw=2, solid_capstyle="round")
            ax.plot([m], [y + dy], "o" if face != "white" else "s", color=col, mfc=face, mew=1.5, ms=6,
                    label=name if i == 0 else None)
            ax.annotate(f"{m:+.1f}".replace("-", "−"), (hi, y + dy), xytext=(5, 0),
                        textcoords="offset points", va="center", fontsize=7.8, color=INK)
    ax.set_yticks(range(len(items)))
    ax.set_yticklabels([it[0] for it in items][::-1], fontsize=8.6, color=INK)
    ax.grid(axis="y", visible=False)
    zero(ax, vertical=True)
    lo, hi = ax.get_xlim()
    ax.set_xlim(lo, hi + 0.08 * (hi - lo))
    ax.set_xlabel(xlabel)
    ax.legend(frameon=False, fontsize=8.4, loc="lower center", bbox_to_anchor=(0.4, 1.0), ncols=2)
    save(fig, n)


def tempo():
    """Figure 2: cost of moving the first screen order, one panel per run."""
    fig, axes = plt.subplots(1, 2, figsize=(8.6, 3.9), sharey=True)
    for ax, (name, root, _, _) in zip(axes, RUNS):
        for tau, col, mark, lab in ((0, BLUE, "o", "no re-tasking delay"), (2, ORANGE, "s", "2 s re-tasking delay")):
            by = defaultdict(dict)
            for r in rows(os.path.join(root, "ooda"), f"t1_tau{tau}_"):
                by[r["seed"]][r["dt"]] = r
            seeds = [s for s, v in by.items() if None in v and v[None]["t0"] is not None and 0 in v]
            dts = sorted(k for k in by[seeds[0]] if k is not None)
            stats = [ci([J(by[s][t]) - J(by[s][0]) for s in seeds if t in by[s]]) if t else (0, 0, 0) for t in dts]
            ax.fill_between(dts, [s[1] for s in stats], [s[2] for s in stats], color=col, alpha=0.13, lw=0)
            ax.plot(dts, [s[0] for s in stats], color=col, lw=2, marker=mark, ms=5, label=lab)
        zero(ax)
        ax.set_title(name.capitalize())
        ax.set_xlabel("Shift of the first screen order, Δt (s)")
    axes[0].set_ylabel("ΔJ(10) vs no shift (higher = worse)")
    axes[0].legend(frameon=False, loc="upper left", fontsize=8.4)
    save(fig, 2)


def criticality():
    """Figure 3: cost of holding each type of decision 3 s."""
    names = (("formUp", "defend", "Form up → defend"), ("defend", "screen", "Defend → screen"),
             ("attack", "screen", "Attack → screen"), ("screen", "attack", "Screen → attack"),
             ("defend", "attack", "Defend → attack (opening)"))
    found = []
    for _, root, _, _ in RUNS:
        R = rows(os.path.join(root, "s4"), "s4d_")
        fact = {r["seed"]: r for r in R if r["k"] == 0}
        by = defaultdict(list)
        for r in R:
            if r["k"] > 0 and r["seed"] in fact:
                by[(r["from"], r["to"])].append(J(r) - J(fact[r["seed"]]))
        found.append(by)
    items = [(f"{lab}\n(n = {len(found[0][a, b])}; {len(found[1][a, b])})", ci(found[0][a, b]), ci(found[1][a, b]))
             for a, b, lab in names]
    paired_forest(3, items, "ΔJ(10) when the decision is held 3 s (higher = costlier delay)", (7.4, 4.4))


def adversary():
    """Figure 4: the four adversary adaptations (values from the analysis reports)."""
    paired_forest(4, [
        ("Re-route through the weakest disk", (-20.0, -25.4, -14.5), (-9.9, -14.0, -5.7)),
        ("Re-route through the gap", (-18.4, -25.5, -11.3), (-12.3, -19.6, -5.1)),
        ("Retarget from pilot to drones", (-4.8, -10.6, 0.9), (-11.1, -17.5, -4.7)),
        ("Split before the wing observes", (10.4, 3.8, 17.0), (5.3, -2.0, 12.6)),
    ], "ΔJ(10) for the defending wing vs no adaptation (negative = the adaptation backfires)", (7.4, 3.6))


def early_split():
    """Figure 5: arrival and pilot damage by locust group, one panel per run."""
    values = (  # (label, arrival s, damage, locusts) as followups_s7 prints them
        (("No split: last group", 19.36, 17.55, 16), ("Stayed", 18.56, 9.28, 8), ("Re-routed", 32.08, 13.61, 8)),
        (("No split: last group", 18.23, 18.45, 16), ("Stayed", 15.64, 10.86, 8), ("Re-routed", 29.56, 14.18, 8)),
    )
    fig, axes = plt.subplots(1, 2, figsize=(8.6, 3.6), sharey=True, sharex=True)
    for ax, (name, *_), pts in zip(axes, RUNS, values):
        for (lab, x, y, n), col, mark in zip(pts, (GRAY, BLUE, ORANGE), ("s", "o", "D")):
            ax.scatter([x], [y], s=n * 9, color=col, marker=mark, edgecolor=SURF, linewidth=1.5, zorder=3)
            ax.annotate(f"{lab} ({n})", (x, y), xytext=(0, 11), textcoords="offset points", ha="center",
                        fontsize=8.2, color=INK)
        ax.set_title(name.capitalize())
        ax.set_xlabel("Arrival of the group's first locust (s)")
    axes[0].set_xlim(10, 37)
    axes[0].set_ylim(5, 24)
    axes[0].set_ylabel("Pilot damage from the group (points)")
    save(fig, 5)


def transfer():
    """Figure 6: the opening hold in the lab and in the game's waves."""
    found = []
    for _, root, _, _ in RUNS:
        out = []
        for prefix in ("s6a_b", "s6a_g1_m1_", "s6a_g2_m1_"):
            c = cells(root, "s6", prefix)
            out.append(diff(c[6], c[0]))
        game = defaultdict(dict)
        for r in rows(os.path.join(root, "s7"), "s7a_game_"):
            game[r["h"], r["mode"]][r["seed"]] = r
        out += [diff(game[6, 1], game[0, 0]), diff(game[6, 2], game[0, 0])]
        found.append(out)
    labels = ("Lab: late swarm", "Lab: raiders only", "Lab: swarm from the start",
              "Game waves: default hold", "Game waves: hold on every wave")
    paired_forest(6, list(zip(labels, *found)), "ΔJ(10), 6 s hold vs none (lower = better)")


def dead_time():
    """Figure 7: dead-time compensation, one panel per run."""
    fig, axes = plt.subplots(1, 2, figsize=(8.6, 3.9), sharey=True)
    for ax, (name, root, _, _) in zip(axes, RUNS):
        c = cells(root, "s8", "s8c_")
        leads = sorted(c)
        stats = [diff(c[v], c[0]) if v else (0, 0, 0) for v in leads]
        xs = [2 * v for v in leads]
        ax.fill_between(xs, [s[1] for s in stats], [s[2] for s in stats], color=BLUE, alpha=0.13, lw=0)
        ax.plot(xs, [s[0] for s in stats], color=BLUE, lw=2, marker="o", ms=5, label="raised at every order")
        trig, none = cells(root, "s7", "s7c_trig_"), cells(root, "s7", "s7c_fwd_")
        m, lo, hi = diff(trig[700], none[0])
        ax.errorbar([700], [m], yerr=[[m - lo], [hi - m]], fmt="D", color=ORANGE, ms=7, lw=2, mec=SURF,
                    label="raised only while defending (other seeds)")
        zero(ax)
        ax.set_ylim(-115, 22)
        ax.set_title(name.capitalize())
        ax.set_xlabel("Screen trigger moved out by v·τ (m)")
    axes[0].set_ylabel("ΔJ(10) vs no compensation (lower = better)")
    axes[1].legend(frameon=False, fontsize=8.0, loc="upper right")
    save(fig, 7)


make_figures.OUT = OUT
make_figures.architecture("figure-1.png")
tempo()
criticality()
adversary()
early_split()
transfer()
dead_time()
