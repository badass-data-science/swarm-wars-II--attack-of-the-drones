"""Post-mission debrief (the browser's ui/Debrief.js).

Summary statistics, operator-workload metrics and timeline charts, computed from the run's telemetry with
pandas and drawn on the front end's 2D canvas.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

import numpy as np
import pandas as pd

from ..research.replay import control_activity
from .systems import Canvas, css

COL = {
    "hull": css("#7dffc4"),
    "shield": css("#79c9ff"),
    "g": css("#ffc04d"),
    "strain": css("#ff5040"),
    "red": css("#ff5040"),
    "blue": css("#7dffc4"),
    "attack": css("#ff7a5a"),
    "defend": css("#7dffc4"),
    "formUp": css("#79c9ff"),
    "recall": css("#ffc04d"),
    "screen": css("#c38cff"),
}
ORDERS = ("attack", "defend", "screen", "formUp", "recall")


def analyze(tel: Any, player_id: int, stats: dict[str, Any], recording: Any = None) -> dict[str, Any]:
    """Return the debrief data of a run.

    The player's time series (hull, shield, G, strain, hostile and drone counts), wing order segments,
    proposals and their resolution, control activity from the recording, and totals.
    """
    rows = []
    for s in tel.snapshots:
        me = next((x for x in s["ships"] if x["id"] == player_id), None)
        rows.append(
            {
                "t": s["t"],
                "hull": me["hull"] if me else 0,
                "shield": me["shield"] if me else 0,
                "g": me["g"] if me else 0,
                "strain": me.get("strain", 0) if me else 0,
                "red": int(np.count_nonzero([x["team"] == "red" for x in s["ships"]])),
                "drones": int(np.count_nonzero([x["kind"] == "drone" for x in s["ships"]])),
            }
        )
    series = pd.DataFrame(rows, columns=["t", "hull", "shield", "g", "strain", "red", "drones"])
    ev = pd.DataFrame(tel.events)
    for col in ("t", "type", "ship", "a", "b", "amount", "command", "how", "latency"):
        if col not in ev:
            ev[col] = np.nan
    t_end = float(series["t"].iloc[-1]) if len(series) else 0.0
    of = lambda kind: ev[ev["type"] == kind]  # noqa: E731
    cmds, autos = of("squadCommand"), of("squadAuto")
    orders = pd.concat([cmds.assign(by="operator"), autos.assign(by="auto")]).sort_values("t", kind="stable")
    segments = []
    cur, t0 = "defend", 0.0
    for t, command in zip(orders["t"], orders["command"]):
        segments.append((cur, t0, float(t)))
        cur, t0 = command, float(t)
    segments.append((cur, t0, t_end))
    seg = pd.DataFrame(segments, columns=["order", "t0", "t1"])
    order_time = (seg["t1"] - seg["t0"]).groupby(seg["order"], sort=False).sum().to_dict()
    me = ev["ship"] == player_id
    return {
        "T": t_end,
        "series": series,
        "cmds": cmds,
        "autos": autos,
        "segments": seg,
        "orderTime": order_time,
        "proposals": of("squadProposal"),
        "resolved": of("squadProposalResolved"),
        "glocs": int(((ev["type"] == "pilotGLOC") & me).sum()),
        "nearMisses": len(of("wingNearMiss")),
        "safetyDodges": len(of("wingSafety")),
        "collisions": int(
            ((ev["type"] == "shipsCollided") & ((ev["a"] == player_id) | (ev["b"] == player_id))).sum()
        ),
        "peakG": max(0.0, float(series["g"].max())) if len(series) else 0.0,
        "dmgTaken": float(ev.loc[(ev["type"] == "shipDamaged") & me, "amount"].fillna(0).sum()),
        "hasWing": bool((series["drones"] > 0).any()),
        "control": control_activity(recording.controls) if recording is not None else None,
        "stats": stats,
    }


def summary_rows(a: dict[str, Any]) -> list[tuple[str, str]]:
    """Return the debrief table as (label, value) rows, as the browser's buildDebrief."""
    st = a["stats"]
    acc = round(100 * st["hits"] / st["shots"]) if st["shots"] else 0
    mins = max(1 / 60, a["T"] / 60)
    dk = st.get("droneKills", 0)
    rows = [
        ("Mission time", f"{a['T']:.0f} s"),
        ("Score", str(st["score"])),
        ("Kills (you + wing)", f"{st['kills'] - dk} + {dk}"),
        ("Gun accuracy", f"{acc}%"),
        ("Damage taken", f"{a['dmgTaken']:.0f}"),
        ("Peak load", f"{a['peakG']:.1f} g"),
        ("G-LOC events", str(a["glocs"])),
    ]
    c = a["control"]
    if c:
        rows.append(
            (
                "Stick activity",
                f"{round(c['activity'] * 100)}% of time · RMS pitch {c['pitchRms']:g} roll {c['rollRms']:g} "
                f"yaw {c['yawRms']:g}",
            )
        )
        rows.append(
            (
                "Stick reversals /min",
                f"pitch {c['pitchRevPerMin']:g} · roll {c['rollRevPerMin']:g} · yaw {c['yawRevPerMin']:g}",
            )
        )
    if a["hasWing"]:
        rows.append(("Operator commands", f"{len(a['cmds'])} ({len(a['cmds']) / mins:.1f}/min)"))
        rows.append(("Autonomous decisions", str(len(a["autos"]))))
        if len(a["proposals"]):
            res = a["resolved"]
            cnt = res["how"].value_counts()
            rows.append(
                (
                    "Wing proposals",
                    f"{len(a['proposals'])}: approved {cnt.get('accepted', 0)}, vetoed "
                    f"{cnt.get('vetoed', 0)}, auto-executed {cnt.get('auto', 0)}, expired "
                    f"{cnt.get('expired', 0)}",
                )
            )
            lat = res["latency"].dropna()
            if len(lat):
                rows.append(("Mean response time", f"{lat.mean():.1f} s"))
        tot = float(np.sum(list(a["orderTime"].values()))) or 1
        rows.append(
            (
                "Wing near misses (< 25 m)",
                f"{a['nearMisses']} · safety dodges {a['safetyDodges']} · collisions with you (any ship) "
                f"{a['collisions']}",
            )
        )
        rows.append(
            (
                "Time per order",
                " · ".join(
                    f"{k} {round(100 * v / tot)}%" for k, v in a["orderTime"].items() if v / tot > 0.005
                ),
            )
        )
    return rows


def draw(cv: Canvas, a: dict[str, Any], x: float, y: float, w: float, avail: float = 1e9) -> float:
    """Draw the debrief table and charts from (x, y), w pixels wide; return the height used.

    The charts shrink to fit `avail` pixels of height.
    """
    y0 = y
    for k, v in summary_rows(a):
        cv.text(k, x, y + 8, css("#cfe9ff", 0.7), 12)
        cv.text(v, x + 230, y + 8, css("#e8fff5"), 12)
        y += 18
    s = a["series"]
    if len(s) < 2:
        return y - y0
    y += 10
    scale = max(
        0.55, min(1.0, (avail - (y - y0)) / (3 * 118 + (78 if a["hasWing"] else 0)))
    )  # chart scale to fit
    t_end = a["T"]
    t = s["t"].to_numpy(dtype=float)

    def chart(
        title: str, h: float, lines: Sequence[tuple[Any, float, float, Any]], ticks: bool = True
    ) -> tuple[Any, float, float, float]:
        """One chart box with a time axis; lines are (values, lo, hi, colour).

        Returns X(t), top, plot height, y.
        """
        nonlocal y
        px0, py0 = x + 34, y + 16
        plot_w, plot_h = w - 42, h - 34
        cv.fill_rect(x, y, w, h, css("#081018"))
        cv.rect(px0, py0, plot_w, plot_h, css("#7dffc4", 0.12))
        cv.text(title, px0, y + 8, css("#ffc04d"))
        step = 120 if t_end > 600 else 60 if t_end > 240 else 30 if t_end > 60 else 10
        for tk in range(0, int(t_end) + 1, step) if ticks else ():
            cv.text(f"{tk}s", px0 + tk / max(1, t_end) * plot_w - 8, y + h - 8, css("#cfe9ff", 0.5), 10)

        def to_x(tt: Any) -> Any:
            """Return the plot x pixel(s) for time(s) tt (s), the run's time scaled to the plot width."""
            return px0 + np.asarray(tt, dtype=float) / max(1e-6, t_end) * plot_w

        for vals, lo, hi, col in lines:
            v = np.clip(np.asarray(vals, dtype=float), lo, hi)
            cv.polyline(to_x(t), py0 + plot_h - (v - lo) / (hi - lo) * plot_h, col)
        y += h + 8
        return to_x, py0, plot_h, y

    chart(
        "HULL ─  SHIELD ─  (points)",
        110 * scale,
        [(s["shield"], 0, 100, COL["shield"]), (s["hull"], 0, 100, COL["hull"])],
    )
    chart(
        "LOAD (g) ─  PILOT STRAIN ─ (×10)",
        110 * scale,
        [(s["g"], 0, 10, COL["g"]), (s["strain"] * 10, 0, 10, COL["strain"])],
    )
    max_n = max(4, int(max(s["red"].max(), s["drones"].max())))
    lines = [(s["red"], 0, max_n, COL["red"])] + (
        [(s["drones"], 0, max_n, COL["blue"])] if a["hasWing"] else []
    )
    chart(f"HOSTILES ─  {'DRONES ─' if a['hasWing'] else ''}  (count)", 110 * scale, lines)
    if a["hasWing"]:
        to_x, top, plot_h, _ = chart(
            "WING ORDER  (▼ operator command  ▽ autonomous decision)", 78, [], ticks=False
        )
        for order, t0, t1 in a["segments"].itertuples(index=False):
            c = COL.get(order, css("#888888"))
            x0 = float(to_x(t0))
            cv.fill_rect(x0, top + 8, max(1.0, float(to_x(t1)) - x0), plot_h - 16, (*c[:3], 0.55))
        for frame, filled in ((a["cmds"], True), (a["autos"], False)):
            for tt in frame["t"]:
                mx = float(to_x(tt))
                cv.poly([(mx - 4, top), (mx + 4, top), (mx, top + 7)], css("#ffffff"), fill=filled)
        lx = x + 40
        for k in ORDERS:
            cv.fill_rect(lx, top + plot_h + 4, 8, 8, COL[k])
            cv.text(k, lx + 11, top + plot_h + 8, css("#cfe9ff"), 10)
            lx += 70
    return y - y0
