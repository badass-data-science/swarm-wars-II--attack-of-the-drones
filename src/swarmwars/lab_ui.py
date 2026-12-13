"""The Swarm Lab in a Jupyter notebook (replaces lab/index.html).

A form, a run button with progress, the results and paired-comparison tables, publication figures
(swarmwars.plots), a ▶ per condition that watches its first seed in 3D (scripts/play_py.sh --spectate) and
exports (CSV and JSON as the browser lab's, figures as PDF + 600 dpi PNG).

    from swarmwars.lab_ui import LabUI
    ui = LabUI('drones=0,4,8&orders=defend,screen&seeds=8')
    ui                      # shows the form; after a run: ui.lab, ui.out, ui.df for further analysis

The tables and exports are plain functions (results_table, paired_table, trials_csv, trials_json), usable
without widgets. The lab's numbers are the command line's (swarmwars.lab), byte for byte the browser's.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any
from urllib.parse import parse_qsl, urlencode

import pandas as pd

from . import paths
from .core.jsnum import js_json, js_str
from .lab import FORM_DEFAULTS, Lab
from .research.experiment import SWEEPABLE

CSV_COLUMNS = [
    "seed",
    "sweep",
    "drones",
    "order",
    "comms",
    "raiders",
    "locusts",
    "raiderSkill",
    "leaderSkill",
    "outcome",
    "time",
    "raidersKilled",
    "killsByLeader",
    "killsByDrones",
    "dronesLost",
    "leaderDamage",
    "droneDamage",
    "leaderHullEnd",
    "glocs",
    "maxLeaderStrain",
    "accuracyBlue",
    "accuracyRed",
    "firstKillTime",
    "autoDecisions",
    "msgsSent",
    "msgsLost",
]


def _pct(x: float) -> str:
    """Return a rate as a whole percentage ('—' if undefined)."""
    return f"{round(x * 100)}%" if x == x else "—"


def _f1(x: float | None) -> str:
    """Return a number with one decimal ('—' if undefined)."""
    return f"{x:.1f}" if x is not None and x == x and abs(x) != float("inf") else "—"


def results_table(lab: Lab, out: dict[str, Any]) -> pd.DataFrame:
    """Return the lab page's results table: one row per cell with trials.

    Columns: win rate with Wilson 95% CI, loss rate, time to win, drones lost, leader damage, drone kill
    share, G-LOCs.
    """
    d = lab.d
    sweep = bool(d["sweepParam"] and d["sweepValues"])
    rows = []
    for r in out.get("labresult", []):
        if not r["n"]:
            continue
        row: dict[str, Any] = {
            "drones": r["drones"],
            "order": r["order"] if r["drones"] else "—",
            "comms": r["comms"] if r["drones"] else "—",
        }
        if sweep:
            row[d["sweepParam"]] = r["sweep"]
        row.update(
            {
                "n": r["n"],
                "win": _pct(r["winRate"]),
                "95% CI": f"{_pct(r['winCI'][0])}–{_pct(r['winCI'][1])}",
                "loss": _pct(r["lossRate"]),
                "t-win (s)": f"{_f1(r['timeToWin'])} ± {_f1(r['timeToWinSd'])}",
                "drones lost": f"{_f1(r['dronesLost'])} ± {_f1(r['dronesLostSd'])}",
                "leader dmg": f"{_f1(r['leaderDamage'])} ± {_f1(r['leaderDamageSd'])}",
                "drone kill share": _pct(r["droneKillShare"]),
                "G-LOCs": _f1(r["glocs"]),
            }
        )
        rows.append(row)
    return pd.DataFrame(rows)


def paired_table(out: dict[str, Any]) -> pd.DataFrame:
    """Return the lab page's paired comparisons against the baseline cell.

    McNemar exact p for wins and survival, mean differences with 95% t-intervals; * marks p < 0.05.
    """

    def p(x: float) -> str:
        """Format a p-value to 3 decimals, starred below 0.05."""
        return ("<0.001" if x < 0.001 else f"{x:.3f}") + (" *" if x < 0.05 else "")

    def f(dd: dict[str, Any]) -> str:
        """Format a paired difference as "+mean [lo, hi]" (— when undefined)."""
        m = dd.get("mean")
        if m is None or m != m:
            return "—"
        return f"{'+' if m >= 0 else ''}{m:.1f} [{dd['lo']:.1f}, {dd['hi']:.1f}]"

    return pd.DataFrame(
        [
            {
                "condition": r["cell"],
                "pairs": r["n"],
                "wins only base / only cond": f"{r['aOnlyWins']} / {r['bOnlyWins']}",
                "McNemar p (wins)": p(r["pMcNemar"]),
                "survived only base / only cond": f"{r['aOnlySurv']} / {r['bOnlySurv']}",
                "McNemar p (survival)": p(r["pSurvival"]),
                "Δ time (s) [95% CI]": f(r["dTime"]),
                "Δ leader damage [95% CI]": f(r["dLeaderDamage"]),
            }
            for r in out.get("labpaired", [])
        ]
    )


def trials_csv(lab: Lab) -> str:
    """Return the trials as the lab page's CSV export.

    Same columns; missing fields are empty, as JavaScript's join leaves them.
    """

    def cell(t: dict[str, Any], c: str) -> str:
        """Format a trial field as the browser's CSV join does (empty for None, true/false)."""
        v = t.get(c)
        if v is None:
            return ""  # undefined and null join as empty
        if isinstance(v, bool):
            return "true" if v else "false"
        return js_str(v) if isinstance(v, int | float) else str(v)

    return "\n".join(
        [",".join(CSV_COLUMNS)] + [",".join(cell(t, c) for c in CSV_COLUMNS) for t in lab.trials]
    )


def trials_json(lab: Lab) -> str:
    """Return {design, trials} as the lab page's JSON export.

    NaN and infinities become null, as in JSON.stringify.
    """
    return json.dumps(
        json.loads(js_json({"design": lab.d, "trials": lab.trials})), indent=1, ensure_ascii=False
    )


def downloads() -> Path:
    """Where exports go: ~/Downloads if it exists, else paths.data_dir() (the checkout's .smoke/)."""
    return paths.downloads()


def watch(query: str) -> subprocess.Popen[bytes]:
    """Open the 3D front end spectating a trial (the lab page's ▶); returns the process."""
    # In a checkout, play_py.sh supplies Panda3D through uv if needed; installed, the kernel's Python runs it.
    cmd = paths.play_command() if paths.checkout() else [sys.executable, "-m", "swarmwars.frontend.app"]
    return subprocess.Popen([*cmd, "--spectate", query])


def _watch_handler(query: str) -> Callable[[Any], None]:
    """Return a button click handler that opens the 3D front end on `query` (bound now, not at click time)."""

    def on_click(_button: Any) -> None:
        """Spectate this trial in the 3D front end."""
        watch(query)

    return on_click


class LabUI:
    """The Swarm Lab form and results as ipywidgets (display the object in a notebook)."""

    def __init__(self, query: str = "", jobs: int | None = None) -> None:
        """Build the form, prefilled from a lab query string; jobs is the worker count (None: default)."""
        import ipywidgets as w

        q = dict(parse_qsl(query.lstrip("?"), keep_blank_values=True))
        form = {k: q.pop(k, v) for k, v in FORM_DEFAULTS.items()}
        self.jobs = jobs
        self.lab: Lab | None = None
        self.out: dict[str, Any] = {}
        self.df: pd.DataFrame | None = None
        self.fig: Any = None
        lay = w.Layout(width="230px")
        st = {"description_width": "110px"}
        self.fields: dict[str, Any] = {
            "drones": w.Text(form["drones"], description="drones", layout=lay, style=st),
            "orders": w.Text(form["orders"], description="orders", layout=lay, style=st),
            "comms": w.Text(form["comms"], description="comms", layout=lay, style=st),
            "seeds": w.Text(form["seeds"], description="seeds per cell", layout=lay, style=st),
            "raiders": w.Text(form["raiders"], description="raiders", layout=lay, style=st),
            "locusts": w.Text(form["locusts"], description="locusts", layout=lay, style=st),
            "rskill": w.Text(form["rskill"], description="raider skill", layout=lay, style=st),
            "lskill": w.Text(form["lskill"], description="leader skill", layout=lay, style=st),
            "maxTime": w.Text(form["maxTime"], description="max time (s)", layout=lay, style=st),
            "sweepParam": w.Dropdown(
                options=[("— none —", "")] + [(f"{k}: {v['label']}", k) for k, v in SWEEPABLE.items()],
                value=form["sweepParam"] if form["sweepParam"] in SWEEPABLE else "",
                description="sweep",
                layout=w.Layout(width="350px"),
                style=st,
            ),
            "sweepValues": w.Text(
                form["sweepValues"], description="sweep values", layout=w.Layout(width="350px"), style=st
            ),
        }
        self.extra = w.Text(
            urlencode(q, safe=",:"),
            description="more (query)",
            placeholder="set=droneG:20&seedBase=5000",
            layout=w.Layout(width="470px"),
            style=st,
        )
        self.query_label = w.HTML()
        for f in [*self.fields.values(), self.extra]:
            f.observe(lambda _: self._show_query(), "value")
        self.run_button = w.Button(description="Run", button_style="primary", icon="play")
        self.run_button.on_click(lambda _: self.run())
        self.progress = w.IntProgress(min=0, max=1, value=0, layout=w.Layout(width="300px"))
        self.status = w.Label()
        self.save_buttons = [
            w.Button(description=t, disabled=True) for t in ("Save figure", "Save CSV", "Save JSON")
        ]
        for b, fn in zip(self.save_buttons, (self.save_figure, self.save_csv, self.save_json)):
            b.on_click(lambda _, fn=fn: fn())
        self.results = w.Output()
        self.figure = w.Output()
        self.watches = w.VBox()
        self.paired = w.Output()
        keys = list(self.fields)
        self.widget = w.VBox(
            [
                w.HTML(
                    "<b>Swarm Lab</b>: a grid of conditions × seeds; every condition sees the same seeds "
                    "(paired)."
                ),
                w.HBox(
                    [
                        w.VBox([self.fields[k] for k in keys[0:3]]),
                        w.VBox([self.fields[k] for k in keys[3:6]]),
                        w.VBox([self.fields[k] for k in keys[6:9]]),
                    ]
                ),
                w.HBox([self.fields["sweepParam"], self.fields["sweepValues"]]),
                self.extra,
                self.query_label,
                w.HBox([self.run_button, self.progress, self.status]),
                w.HBox(self.save_buttons),
                self.results,
                self.figure,
                self.watches,
                self.paired,
            ]
        )
        self._show_query()

    def _ipython_display_(self) -> None:
        """Show the form (Jupyter display hook)."""
        from IPython.display import display

        display(self.widget)

    def query(self) -> str:
        """Return the lab query the form describes (as scripts/lab_py.sh takes it)."""
        q = {k: f.value for k, f in self.fields.items()}
        if not q["sweepParam"]:
            q.pop("sweepParam")
            q.pop("sweepValues")
        s = urlencode(q, safe=",:")
        return s + ("&" + self.extra.value.lstrip("&?") if self.extra.value.strip() else "")

    def _show_query(self) -> None:
        """Show the query (to rerun it from the command line)."""
        self.query_label.value = f'<code style="font-size:85%">scripts/lab_py.sh "{self.query()}"</code>'

    def run(self) -> dict[str, Any]:
        """Run the lab with the form's query and show tables, figure and watch buttons; return the result."""
        import ipywidgets as w
        import matplotlib.pyplot as plt
        from IPython.display import display

        from . import plots

        t0 = time.time()

        def progress(s: str) -> None:
            """Update the progress bar from "i/n" in s and show s with the elapsed time."""
            m = re.search(r"(\d+)/(\d+)", s)
            if m:
                self.progress.max, self.progress.value = int(m.group(2)), int(m.group(1))
            self.status.value = f"{s}  ({time.time() - t0:.0f} s)"

        self.run_button.disabled = True
        for b in self.save_buttons:
            b.disabled = True
        for o in (self.results, self.figure, self.paired):
            o.clear_output()
        self.watches.children = ()
        try:
            self.lab = lab = Lab(self.query(), self.jobs, progress)
            self.out = out = lab.run()
            self.df = lab.frame() if lab.trials else None
            self.status.value += "  — done"
        except Exception as e:
            self.status.value = f"error: {e}"
            raise
        finally:
            self.run_button.disabled = False
        if "labresult" in out:
            with self.results:
                display(results_table(lab, out).style.hide(axis="index"))
            if self.df is not None and len(self.df):
                d = lab.d
                sp = d["sweepParam"] if d["sweepValues"] else ""
                self.fig = plots.lab_figure(self.df, sp, SWEEPABLE[sp]["label"] if sp else None)
                with self.figure:
                    display(self.fig)
                plt.close(self.fig)
            buttons = []
            for c in lab.cells():
                b = w.Button(
                    description=f"▶ {lab._cell_name(c)}",
                    tooltip="watch seed 1001 of this condition in 3D",
                    layout=w.Layout(width="auto"),
                )
                b.on_click(_watch_handler(lab.watch_query(c)))
                buttons.append(b)
            self.watches.children = (
                w.HTML("Watch in 3D (first seed):"),
                w.HBox(buttons, layout=w.Layout(flex_flow="row wrap")),
            )
        if out.get("labpaired"):
            with self.paired:
                display(w.HTML(f"<b>Paired comparisons vs baseline: {lab._cell_name(lab.cells()[0])}</b>"))
                display(paired_table(out).style.hide(axis="index"))
        if lab.trials:
            for b in self.save_buttons:
                b.disabled = False
        return out

    def _save_path(self, kind: str, ext: str) -> Path:
        """Return a new export path in the downloads folder (browser names: swarmlab-<ms>.<ext>)."""
        return downloads() / f"swarmlab-{kind}{int(time.time() * 1000)}.{ext}"

    def save_figure(self, formats: tuple[str, ...] = ("pdf", "png")) -> list[Path]:
        """Save the overview figure for print (vector PDF, 600 dpi PNG); return the files."""
        from . import plots

        if self.fig is None:
            return []
        files = plots.save(self.fig, self._save_path("figure-", "pdf").with_suffix(""), formats)
        self.status.value = "saved " + ", ".join(str(f) for f in files)
        return files

    def save_csv(self) -> Path | None:
        """Save the trials as CSV (the lab page's columns); return the file."""
        if self.lab is None:
            return None
        p = self._save_path("", "csv")
        p.write_text(trials_csv(self.lab), encoding="utf-8")
        self.status.value = f"saved {p}"
        return p

    def save_json(self) -> Path | None:
        """Save {design, trials} as JSON (the lab page's export); return the file."""
        if self.lab is None:
            return None
        p = self._save_path("", "json")
        p.write_text(trials_json(self.lab), encoding="utf-8")
        self.status.value = f"saved {p}"
        return p
