#!/usr/bin/env python3
"""Rerun saved browser Swarm Lab batches in the Python lab and check that their data and reports reproduce.

The findings in docs/FINDINGS.md come from batches of browser lab runs, each listed in a job file in
lab/queries/ (kind, data file, write time, query; see read_job_file) or a queue script
(.smoke/<dir>/queue*.sh, git-ignored) whose ``job FILE QUERY`` lines save per-trial rows to FILE. QUEUE below
is either. This script:

  jobs QUEUE.sh...            list the queue's jobs (kind, file, query) as TSV, with the settings that
                              restore the defaults in force when each file was written (--no-era: bare query)
  run QUEUE.sh... --out OUT   rerun each job in Python (resumable) and compare it with the saved
                              file statistically, cell by cell (swarmwars.batchcompare): per job, the
                              number of tests, the share with p < 0.05 and the smallest p; at the end, the
                              summary per kind of test, with Benjamini-Hochberg at 5 % over all of them (exit
                              status 1 if it flags any). --rows compares row for row instead, on the fields
                              the saved rows carry (later versions add fields)
  collect OUT DATA DEST       copy the rerun's trial rows for the data directory DATA (e.g. .smoke/het) from
                              OUT into DEST as DEST/<name>.json, the layout the analysis scripts read
  report DATA OUT CMD...      run analysis reports (CMD, DIR standing for the data directory) on the saved
                              data and on a copy with the Python rows swapped in, and diff the two

Since 2026-12-16 the simulation's random numbers and math are NumPy's (docs/RESEARCH_NOTES.md, Numerics), so a
seed plays a different battle from the one the browser-era data recorded: those batches reproduce
statistically, which ``run`` checks by default. Row-for-row reproduction (``run --rows``, and ``report``'s
identical reports) holds for data written by the same numerics: NumPy-era data with the current code, or the
browser-era data at commit a3de28c (the last with the browser's numerics), where this script then did it.

Game jobs (``gjob``) fly the game's combat scenario (swarmwars/research/gamerun.py).
Era settings: the data rows carry no simulation version, so a
job file's write time, or else the data file's modification time, picks the era (see ERAS); ``--era-time``
overrides both.
"""

from __future__ import annotations

import argparse
import html
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any
from urllib.parse import parse_qsl

REPO = Path(__file__).resolve().parent.parent

# Defaults changed since the first batches: (time, what changed, the lab settings that restore it). A batch
# written before the time gets the settings, unless its query already sets or sweeps the key. The time is the
# commit's. The new-contact release came in off by default (ebc9e04, 2026-11-29 01:11) and was turned on in
# e77a199 (02:30), but the batches between them ran it on before that commit, so the restore uses ebc9e04's
# time; every job that relies on the default before it (nc/fix_*, vodo, the split and staggered batches)
# reproduces with the release off, and none between the two commits relies on it. It acts only where a
# group arrives late (a staggered attack).
ERAS: list[tuple[int, str, dict[str, str]]] = [
    (1795775304, "76730fb drone flak by default", {"flak": "0"}),
    (1795809772, "d34f2d9 screen range 500 m", {"screenRange": "220"}),
    # The time the collision code was first run (the safety-layer jobs), just before its commit.
    (1795887120, "8bd06ec ship collisions and the safety layer", {"shipCollisions": "0", "safety": "0"}),
    (1795943487, "ebc9e04/e77a199 new-contact release, 4 s by default", {"splitNewContact": "0"}),
    (1796028745, "ce3536f opening hold 6 s, mode 1", {"openingHold": "0", "openingHoldMode": "0"}),
    (
        1796075706,
        "3c98aa2 new-axis split 45°, 4 axes for threat/value rules, dead-time lead 230 m/s",
        {"splitNewAxis": "0", "maxAxes": "3", "retaskLead": "0"},
    ),
    (1796079086, "f4e33cc swarm-trigger hysteresis 300 m", {"swarmExit": "0"}),
    (
        1797760119,
        "synchronous, vectorized boids (locust flock, drone separation) by default",
        {"flockSnapshot": "0", "wingSnapshot": "0"},
    ),
]

# Restores whose lab setter also turns the split screen on (Experiment.js SWEEPABLE), even at 0. A query's
# set= applies before its sweep, and a split setter swept after it (splitFilter, splitGate, …) replaces or
# reshapes the split, so these are applied after the sweep instead, and only where the split is on (EraLab):
# that is where the old default acted. In a job's query they travel as eraAfter=key:value,… (not a lab
# parameter).
_AFTER = {"splitNewAxis", "splitNewContact"}

# Shell definitions that replace the queue's job runners: print each job instead of running it. python3 (the
# queues' choice steps, analysis/*.py) goes through scripts/analyze.sh, which has the scientific stack.
_PRINTERS = (
    'job() { printf "lab\\t%s\\t%s\\n" "$1" "$2"; }\n'
    'gjob() { printf "game\\t%s\\t%s\\n" "$1" "$2"; }\n'
    "waitfree() { :; }\n"
    "wait() { :; }\n"
    'python3() { local s=${1#analysis/}; shift; "$REPO/scripts/analyze.sh" "${s%.py}" "$@"; }\n'
)


def _queue_texts() -> list[Path]:
    """Return the small text files under .smoke a queue may read: scripts, logs and choice files (no data)."""
    pats = ("*.sh", "*.log", "*choice*.txt")
    return [
        f for pat in pats for f in (REPO / ".smoke").rglob(pat) if f.is_file() and f.stat().st_size < 1 << 18
    ]


def list_jobs(queue: Path) -> list[tuple[str, str, str]]:
    """Return the queue's jobs as (kind "lab" or "game", data file relative to the repo, query).

    The queue script runs with its job runners replaced by printers, in a scratch directory holding copies of
    the small text files under .smoke (_queue_texts), so its other commands (cleanup loops, waits on another
    queue's log, choice files written by an analysis step) cannot touch the saved data. An analysis step (a
    later job list chosen from earlier results) still runs, through scripts/analyze.sh, which reads the repo's
    data and only prints; the choice files it writes land in the scratch directory.
    """
    lines = []
    for line in queue.read_text().splitlines():
        if re.match(r"\s*(job|gjob|waitfree)\(\)\s*\{", line):
            continue  # the queue's own runners; the printers take their place
        if line.strip().startswith("cd "):
            continue  # the queue changes to the repo root; this run stays in the scratch directory
        lines.append(line)
    script = _PRINTERS + "\n".join(lines) + "\n"
    with tempfile.TemporaryDirectory() as tmp:
        for f in _queue_texts():
            dest = Path(tmp) / f.relative_to(REPO)
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(f, dest)
        env = {**os.environ, "REPO": str(REPO)}
        r = subprocess.run(
            ["bash", "-c", script], cwd=tmp, env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True
        )
    if r.returncode:
        print(f"warning: {queue} exited {r.returncode}: {r.stderr.strip()[-200:]}", file=sys.stderr)
    return [tuple(row.split("\t", 2)) for row in r.stdout.splitlines() if row.count("\t") >= 2]  # type: ignore[misc]


def era_query(query: str, written: float) -> str:
    """Return query with the settings that restore the defaults in force at time written (Unix seconds)."""
    add: dict[str, str] = {}
    for when, _, keys in ERAS:
        if written < when:
            add.update(keys)
    params = dict(parse_qsl(query, keep_blank_values=True))
    have = {kv.partition(":")[0] for kv in params.get("set", "").split(",") if kv}
    keep = {k: v for k, v in add.items() if k not in have and k != params.get("sweepParam", "")}
    extra = [f"{k}:{v}" for k, v in keep.items() if k not in _AFTER]
    after = [f"{k}:{v}" for k, v in keep.items() if k in _AFTER]
    if extra and params.get("set"):
        query = "&".join(p + "," + ",".join(extra) if p.startswith("set=") else p for p in query.split("&"))
    elif extra:
        query += "&set=" + ",".join(extra)
    return query + ("&eraAfter=" + ",".join(after) if after else "")


def run_lab(query: str, dest: Path) -> None:
    """Run a lab query in the Python lab in this process and write its JSON outputs to dest (as lab.py --out).

    eraAfter=key:value,… in the query is applied after each trial's sweep value, where the split is on.
    """
    sys.path.insert(0, str(REPO / "src"))
    from swarmwars.core.jsnum import js_json
    from swarmwars.lab import Lab
    from swarmwars.research.experiment import SWEEPABLE

    params = parse_qsl(query, keep_blank_values=True)
    after = [kv.split(":") for k, v in params if k == "eraAfter" for kv in v.split(",") if kv]
    lab_query = "&".join(f"{k}={v}" for k, v in params if k != "eraAfter")

    class EraLab(Lab):
        """The Python lab, with the eraAfter restores applied after the sweep where the split is on."""

        def trial_opts(self, cell: dict[str, Any], s: int) -> dict[str, Any]:
            """Return the lab's trial options, then the split restores (if the split is on)."""
            o = super().trial_opts(cell, s)
            if o.get("screenSplit"):
                for k, v in after:
                    SWEEPABLE[k]["apply"](o, float(v))
            return o

    out = EraLab(lab_query).run()
    dest.mkdir(parents=True, exist_ok=True)
    for k, v in out.items():
        (dest / f"{k}.json").write_text(js_json(v), encoding="utf-8")


# Diagnostic layout changes, where the simulation did not change: (time, query pattern, fields, why). A row
# saved before the time by a query matching the pattern is compared without the fields, and its verdict
# names them. 18d2a01 lists the half of an early-split feint (feintMode 3) that re-routes as a group of its
# own in diag.groups; the old record merged it into its parent group, and its cover and times do not merge
# back exactly. Every other field of those rows must still match.
LAYOUT_CHANGES: list[tuple[int, str, tuple[str, ...], str]] = [
    (1796030417, r"feintMode:3", ("diag",), "18d2a01 split the early-split half into its own diag group"),
]


def layout_skips(query: str, written: float | None) -> tuple[tuple[str, ...], str]:
    """Return the fields not to compare for a job written then, and why ("" if none), from LAYOUT_CHANGES."""
    for when, pattern, fields, why in LAYOUT_CHANGES:
        if written is not None and written < when and re.search(pattern, query):
            return fields, why
    return (), ""


def run_game(query: str, dest: Path) -> None:
    """Fly a game job (research/gamerun.py) and write its rows to dest/labtrials.json, as a lab job's."""
    sys.path.insert(0, str(REPO / "src"))
    from swarmwars.core.jsnum import js_json
    from swarmwars.research.gamerun import run_game_job

    rows = run_game_job(query, jobs=max(1, (os.cpu_count() or 2) // 2))
    dest.mkdir(parents=True, exist_ok=True)
    (dest / "labtrials.json").write_text(js_json(rows), encoding="utf-8")


RUNNERS = {"lab": run_lab, "game": run_game}


def read_rows(path: Path) -> Any:
    """Return the trial rows saved in path (the browser lab writes them HTML-escaped)."""
    return json.loads(html.unescape(path.read_text()))


def same_fields(old: Any, new: Any) -> bool:
    """Return whether new matches old on every field old has, in nested dicts and lists too."""
    if isinstance(old, dict):
        return isinstance(new, dict) and all(k in new and same_fields(v, new[k]) for k, v in old.items())
    if isinstance(old, list):
        return isinstance(new, list) and len(old) == len(new) and all(map(same_fields, old, new))
    return bool(old == new)


def compare(
    old: list[dict[str, Any]], new: list[dict[str, Any]], skip: tuple[str, ...] = ()
) -> tuple[str, list[str]]:
    """Return (verdict, top-level fields added since) comparing rows on the fields the saved rows carry.

    Top-level fields in skip are left out of the comparison (LAYOUT_CHANGES).
    """
    import numpy as np

    if skip:
        old = [{k: v for k, v in r.items() if k not in skip} for r in old]
        new = [{k: v for k, v in r.items() if k not in skip} for r in new]
    added = sorted(set().union(*(set(b) - set(a) for a, b in zip(old, new))))
    if len(old) != len(new):
        return f"DIFFERS ({len(old)} vs {len(new)} rows)", added
    bad = int(np.count_nonzero([not same_fields(a, b) for a, b in zip(old, new)]))
    if bad:
        return f"DIFFERS ({bad}/{len(old)} rows)", added
    return ("same bytes" if not skip and json.dumps(old) == json.dumps(new) else "same"), added


def read_job_file(path: Path) -> list[tuple[str, str, str, float | None]]:
    """Return (kind, file, query, written) per line of a job file (lab/queries/*.tsv; # starts a comment).

    A line is tab-separated: kind ("lab" or "game"), the data file, when it was written (Unix seconds) and
    the query, as in lab/queries/; or just the data file and the query (a lab job, dated by the file's time).
    """
    rows: list[tuple[str, str, str, float | None]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip() and not line.startswith("#"):
            cols = line.split("\t")
            if len(cols) == 2:
                rows.append(("lab", cols[0], cols[1], None))
            else:
                rows.append((cols[0], cols[1], cols[3], float(cols[2])))
    return rows


def _jobs(
    queues: list[str], era: bool, era_time: float | None
) -> list[tuple[str, str, str, str, float | None]]:
    """Return (queue, kind, file, query, written) per job of the queues, with era settings if era is true.

    written is when the data was written (Unix s: era_time, the job file's stamp or the file's time), or None.
    """
    rows = []
    for q in queues:
        jobs = read_job_file(Path(q)) if q.endswith(".tsv") else [(*j, None) for j in list_jobs(Path(q))]
        for kind, f, query, stamp in jobs:
            src = REPO / f
            mtime = src.stat().st_mtime if src.exists() else 0
            written = era_time if era_time is not None else stamp if stamp is not None else mtime
            if era and written:
                query = era_query(query, written)
            rows.append((q, kind, f, query, written or None))
    return rows


def cmd_jobs(args: argparse.Namespace) -> int:
    """Print the queues' jobs as TSV (queue, kind, file, query)."""
    for row in _jobs(args.queues, not args.no_era, args.era_time):
        print("\t".join(row[:4]))
    return 0


def cmd_run(args: argparse.Namespace) -> int:
    """Rerun the queues' jobs in Python and print a verdict per job; return 1 if any differs."""
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    jobs = _jobs(args.queues, not args.no_era, args.era_time)
    if args.match:
        jobs = [j for j in jobs if re.search(args.match, j[2])]
    if args.first:
        seen: set[str] = set()
        jobs = [j for j in jobs if not (j[0] in seen or seen.add(j[0]))]  # type: ignore[func-returns-value]
    if not args.rows:
        return _run_stats(jobs, out)
    failed = 0
    for k, (_, kind, f, query, written) in enumerate(jobs):
        dest = out / f.replace("/", "_")
        res = dest / "labtrials.json"
        t0 = time.time()
        if not res.exists():
            try:
                RUNNERS[kind](query, dest)
            except Exception as e:  # report and go on with the next job
                print(f"[{k}] ERROR {f}: {e!r}", flush=True)
                failed += 1
                continue
        src = REPO / f
        skip, why = layout_skips(query, written)
        if not src.exists() or not src.stat().st_size:
            verdict, added = "MISSING (no saved file)", list[str]()
        else:
            verdict, added = compare(read_rows(src), json.loads(res.read_text()), skip)
        failed += verdict.startswith("DIFFERS")
        note = f"  (added since: {', '.join(added)})" if added else ""
        note += f"  (not compared: {', '.join(skip)}; {why})" if skip else ""
        print(f"[{k}] {verdict:<26} {time.time() - t0:5.0f} s  {f}{note}", flush=True)
    print(f"{len(jobs) - failed} of {len(jobs)} jobs reproduce")
    return 1 if failed else 0


def _run_stats(jobs: list[tuple[str, str, str, str, float | None]], out: Path) -> int:
    """Rerun the jobs and compare each with its saved file statistically; return 1 if any test is flagged."""
    sys.path.insert(0, str(REPO / "src"))
    import numpy as np

    from swarmwars.batchcompare import compare_rows, format_summary, is_trials, summary

    tests: list[dict[str, Any]] = []
    failed = 0
    for k, (_, kind, f, query, _written) in enumerate(jobs):
        dest = out / f.replace("/", "_")
        res = dest / "labtrials.json"
        t0 = time.time()
        if not res.exists():
            try:
                RUNNERS[kind](query, dest)
            except Exception as e:  # report and go on with the next job
                print(f"[{k}] ERROR {f}: {e!r}", flush=True)
                failed += 1
                continue
        src = REPO / f
        if not src.exists() or not src.stat().st_size:
            print(f"[{k}] MISSING (no saved file)  {f}", flush=True)
            continue
        old, new = read_rows(src), json.loads(res.read_text())
        if not (is_trials(old) and is_trials(new)):
            print(f"[{k}] SKIPPED (not trial rows)  {f}", flush=True)
            continue
        job = [{"file": f, **t} for t in compare_rows(old, new)]
        tests += job
        ps = [t["p"] for t in job if t["p"] is not None]
        low = int(np.count_nonzero(np.asarray(ps, dtype=float) < 0.05))
        least = f"{min(ps):.3g}" if ps else "-"
        print(
            f"[{k}] {len(ps):4d} tests, {low:3d} p<0.05, min p {least:>8s}  {time.time() - t0:5.0f} s  {f}",
            flush=True,
        )
    print(format_summary(tests))
    flagged = summary(tests)[-1][4] if tests else 0
    print(
        f"{len(jobs) - failed} of {len(jobs)} jobs run; "
        + (
            "Benjamini-Hochberg flags none: the batch reproduces statistically"
            if not flagged
            else f"Benjamini-Hochberg flags {flagged} test(s): look at the smallest p-values"
        )
    )
    return 1 if flagged or failed else 0


def _reruns(data: str, out: Path) -> list[tuple[str, Path]]:
    """Return (file name, rerun trials) for each job of the data directory data rerun into out.

    run writes a job's outputs to out/<data file with / replaced by _>/; data is relative to the repo.
    """
    rel = os.path.relpath(REPO / data, REPO).replace("/", "_") + "_"
    return [
        (d.name[len(rel) :], d / "labtrials.json")
        for d in sorted(out.glob(rel + "*"))
        if (d / "labtrials.json").exists()
    ]


def cmd_collect(args: argparse.Namespace) -> int:
    """Copy the rerun trials of a data directory into DEST/<name>.json; return 1 if there were none."""
    dest = Path(args.dest)
    dest.mkdir(parents=True, exist_ok=True)
    found = _reruns(args.data, Path(args.out))
    for name, src in found:
        shutil.copy(src, dest / name)
    print(f"{len(found)} files copied to {dest}")
    return 0 if found else 1


def cmd_report(args: argparse.Namespace) -> int:
    """Run each report on the saved data and on the Python rows; print SAME or the diff; 1 if any differs."""
    data = REPO / args.data
    out = Path(args.out)
    differ = 0
    with tempfile.TemporaryDirectory(dir=REPO / ".smoke") as tmp:
        copy = Path(tmp) / data.name
        shutil.copytree(data, copy)
        rel = os.path.relpath(data, REPO)
        swapped = _reruns(args.data, out)
        for name, src in swapped:
            shutil.copy(src, copy / name)
        print(f"{len(swapped)} files swapped in")
        for c in args.cmds:
            texts = []
            for where in (rel, str(copy)):
                argv = [str(REPO / "scripts/analyze.sh"), *c.replace("DIR", where).split()]
                r = subprocess.run(argv, cwd=REPO, capture_output=True, text=True)
                texts.append((r.stdout + r.stderr).replace(where, "DIR"))
            if texts[0] == texts[1]:
                print(f"SAME  {c} ({texts[0].count(chr(10))} lines)")
            else:
                differ += 1
                print(f"DIFF  {c}")
                a, b = texts[0].splitlines(), texts[1].splitlines()
                for i, (x, y) in enumerate(zip(a, b)):
                    if x != y:
                        print(f"  line {i + 1}\n    saved:  {x}\n    python: {y}")
                if len(a) != len(b):
                    print(f"  {len(a)} vs {len(b)} lines")
    return 1 if differ else 0


def _needs_env() -> bool:
    """Return whether this interpreter lacks the simulation's dependencies (NumPy, SciPy)."""
    try:
        import numpy  # noqa: F401
        import scipy  # noqa: F401
    except ImportError:
        return True
    return False


def main(argv: list[str] | None = None) -> int:
    """Parse the command line and run a subcommand (run re-runs itself under uv without NumPy or SciPy)."""
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("jobs", "run"):
        p = sub.add_parser(name)
        p.add_argument("queues", nargs="+", help="queue scripts (.smoke/<dir>/queue*.sh) or job files (.tsv)")
        p.add_argument("--no-era", action="store_true", help="the bare query, without era settings")
        p.add_argument("--era-time", type=float, help="Unix time the data was written (default: file mtime)")
        if name == "run":
            p.add_argument("--out", required=True, help="directory for the Python lab's outputs")
            p.add_argument("--first", action="store_true", help="only the first job of each queue")
            p.add_argument("--match", help="only jobs whose data file matches this regular expression")
            p.add_argument(
                "--rows", action="store_true", help="compare row for row (data written by the same numerics)"
            )
    p = sub.add_parser("collect")
    p.add_argument("out", help="the run subcommand's --out directory")
    p.add_argument(
        "data", help="the data directory the jobs write to, relative to the repo (e.g. .smoke/het)"
    )
    p.add_argument("dest", help="directory to copy the trial rows into, as <name>.json")
    p = sub.add_parser("report")
    p.add_argument("data", help="the saved data directory, relative to the repo (e.g. .smoke/s8)")
    p.add_argument("out", help="the run subcommand's --out directory")
    p.add_argument("cmds", nargs="+", help='analysis commands, e.g. "followups_s8 all DIR"')
    args = ap.parse_args(argv)
    if args.cmd == "run" and _needs_env() and shutil.which("uv") and not os.environ.get("REPRODUCE_UV"):
        pkg = f"{REPO}[analysis]"
        cmd = ["uv", "run", "--quiet", "--no-project", "--with-editable", pkg, "python", *sys.argv]
        return subprocess.run(cmd, env={**os.environ, "REPRODUCE_UV": "1"}).returncode
    return {"jobs": cmd_jobs, "run": cmd_run, "collect": cmd_collect, "report": cmd_report}[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main())
