# Lab queries behind the findings

Every Swarm Lab batch that docs/FINDINGS.md and docs/RESEARCH_NOTES.md report on, as the exact queries that
produced it: one file per batch, named after its data directory (`.smoke/<batch>/`, git-ignored, so the data
itself is not in the repository). Exported 2026-12-11 from the queue scripts that ran the batches; the
2026-11-28 batches that had none (`osc`, `aoh`, `aoh2`, `vod`, `vodc`, `vodo`) were recovered from their run
scripts and the run commands in that day's session log, and each file's header says so. One file holds a job
that only the NumPy era ran: `het_forward.tsv`, the forward runs the `het` history test needs (Status, below).
`snap.tsv` and `boids.tsv` are NumPy-era batches of their own: the lab validations of the synchronous boids
(`flockSnapshot`, then `boidsSnapshot`), which became the default on 2026-12-20.

Each line is tab-separated: the job kind (`lab`, or `game` for headless game runs), the data file, when it was
written (Unix seconds) and the query, exactly as it was run. Lines starting with `#` are notes.

## Rerunning a batch

```
scripts/reproduce.py run lab/queries/s8.tsv --out .smoke/repro_s8          # every lab job, compared statistically
scripts/reproduce.py run lab/queries/s8.tsv --out .smoke/repro_s8 --first  # just the first
scripts/reproduce.py run lab/queries/s8.tsv --out .smoke/repro_s8 --rows   # row for row (same numerics only)
scripts/reproduce.py report .smoke/s8 .smoke/repro_s8 "followups_s8 all DIR"  # the report: saved data vs the rerun
scripts/reproduce.py collect .smoke/repro_s8 .smoke/s8 .smoke/s8_numpy     # the rerun as <name>.json, for reports
```

The saved data was written by the browser, whose random numbers and math the simulation no longer uses (since
2026-12-16 they are NumPy's; docs/RESEARCH_NOTES.md, Numerics). A seed now plays a different battle, so `run`
compares each job with its saved file statistically, cell by cell (`swarmwars/batchcompare.py`): win and loss
rates (Fisher), mean time, leader damage and drones lost (Welch), and each cell's paired effect against the
file's first cell. It prints, per job, the number of tests, how many have p < 0.05 and the smallest p, then the
summary per kind of test with Benjamini-Hochberg at 5 % over all of them, and exits with status 1 if that flags
any test. A batch reproduces when it flags none. `--rows` compares row for row, which holds for data written by
the same numerics: NumPy-era data with the current code, or the browser-era data at commit a3de28c. `report`'s
reports are identical only under the same numerics too; otherwise compare them by eye.

Defaults have changed since the earliest batches. `reproduce.py` adds the lab settings that restore the
defaults in force when the data was written (its `ERAS` table, dated by the time column), so a rerun with the
current code repeats the original experiment; docs/PYTHON.md explains the rule. Comparing needs the saved
data in `.smoke/`; without it a rerun still gives the batch's results.

## Status

**Statistically, with NumPy's numerics (2026-12-17).** A seeded 10 % sample of the jobs (seed 20261217:
whole jobs drawn at random from each batch until it had at least 10 % of its trials; 268 jobs, 28,969 trials,
every batch with lab jobs) was rerun and compared with the saved data: 4,196 tests, 3.7 % with p < 0.05, none
flagged by Benjamini-Hochberg at 5 %. The smallest p-values come from `vod/lam_A8` (constants never committed,
below) and one `osc` file whose three cells share a seed set. `het` was rerun in full (34 jobs, 2,720
trials) to repeat the seed heterogeneity test on NumPy's generator: 476 tests, 4.0 % with p < 0.05, none
flagged over the batch, and the test's conclusions hold (docs/FINDINGS.md section 18).
docs/RESEARCH_NOTES.md (Numerics) has the details. The test's history check needs forward runs of the
reversed seeds, which in the browser era came from `trust`. `het_forward.tsv` is that job, for the NumPy era
only (it has no saved browser data, so `run` reports it MISSING). To repeat the test:

```
scripts/reproduce.py run lab/queries/het.tsv lab/queries/het_forward.tsv --out .smoke/repro_het
scripts/reproduce.py collect .smoke/repro_het .smoke/het .smoke/het_numpy
scripts/analyze.sh seed_heterogeneity .smoke/het_numpy
```

Game jobs fly the game's own combat scenario with an AI pilot (`src/swarmwars/research/gamerun.py`, ported
from the browser devtest `gameOpening`); `run` reruns them too. At commit a3de28c the port reproduced the
sampled runs of s7, s8, s9 and s10g row for row.

`early.tsv` holds the runs behind FINDINGS §1–§5 and §7–§12, recovered from the session log of 2026-11-27 and 28.
The browser lab only printed their results, so they have no saved data to compare with. At a3de28c the §4 jobs
reproduce the printed results; runs made before later code changes that morning do not.

**Row for row, with the browser's numerics (2026-12-12, up to commit a3de28c).**
The first job of every batch reproduces in the Python port, row for row on the fields its saved rows carry,
except the cases its file's notes describe (`vod/lam_*` ran on constants that were never committed; one
`osc/pilot.json` row ran a minute before an uncommitted edit). Rerun in full, with every report identical:
`s8`, `s10` (S10b), `diag`, `mrs`, `vodo`, `vodc`, `aoh`, `aoh2`, `het`, `osc`
(all but `osc/pilot`), `split3`, `ooda`, `s4`, `s7` and `trust`; `vod`'s fix and calibration jobs reproduce too.
For the other batches, one job of every design structure not otherwise covered reproduces (45 jobs, and every
`nc/fix_*` design); S6's early-split feint jobs are compared without `diag`, whose layout changed after them. The 2026-11-28 batches also reproduce in the browser at the commit that
followed them. docs/RESEARCH_NOTES.md (Reproduction in Python) has the details.

## Batches and their reports

| Batch | Jobs | Reports (`scripts/analyze.sh`, as published) |
|---|---|---|
| `aoh` | 10 | `scripts/analyze.sh adaptive_hold .smoke/osc .smoke/aoh` |
| `aoh2` | 9 | `scripts/analyze.sh adaptive_hold .smoke/osc .smoke/aoh2 10 2.5`<br>`scripts/analyze.sh adaptive_hold .smoke/osc .smoke/aoh2 12 10` |
| `diag` | 60 | `scripts/analyze.sh staggered_diag .smoke/diag` |
| `grs` | 336 | `scripts/analyze.sh game_range all .smoke/grs`<br>`scripts/analyze.sh gate_confirm .smoke/grs`<br>`scripts/analyze.sh multiaxis_scaling .smoke/grs`<br>`scripts/analyze.sh staggered_diag .smoke/grs a1_r 1000,1400,1800`<br>`scripts/analyze.sh multiaxis_scaling .smoke/grs .smoke/split` |
| `het` | 34 (+1 in `het_forward.tsv`, NumPy era) | `scripts/analyze.sh seed_heterogeneity .smoke/het`<br>`scripts/analyze.sh seed_heterogeneity .smoke/het .smoke/trust .smoke/osc .smoke/trust/set3` |
| `hum` | 90 | `scripts/analyze.sh human_trust validate .smoke/hum .smoke/tp`<br>`scripts/analyze.sh human_trust bundles .smoke/hum/cf_P3.json` |
| `mrs` | 62 | `scripts/analyze.sh map_rule .smoke/mrs`<br>`scripts/analyze.sh policy_switch .smoke/mrs`<br>`scripts/analyze.sh revealed_design_point candidates .smoke/mrs`<br>`scripts/analyze.sh revealed_design_point choose .smoke/mrs`<br>`scripts/analyze.sh revealed_design_point replicate .smoke/mrs` |
| `nc` | 152 | `scripts/analyze.sh new_contact .smoke/nc` |
| `ncd` | 240 | `scripts/analyze.sh new_contact robust .smoke/ncd`<br>`scripts/analyze.sh new_contact choose .smoke/ncd`<br>`scripts/analyze.sh new_contact test2 .smoke/ncd` |
| `ooda` | 25 | `scripts/analyze.sh ooda all .smoke/ooda` |
| `osc` | 43 | `scripts/analyze.sh adaptive_hold .smoke/osc .smoke/aoh`<br>`scripts/analyze.sh adaptive_hold .smoke/osc .smoke/aoh2 12 10`<br>`scripts/analyze.sh order_switching .smoke/osc`<br>`scripts/analyze.sh trust_calibration .smoke/tp .smoke/osc`<br>`scripts/analyze.sh seed_heterogeneity .smoke/het .smoke/trust .smoke/osc .smoke/trust/set3`<br>`scripts/analyze.sh trust_calibration .smoke/trust .smoke/osc` |
| `s10` | 150 | `scripts/analyze.sh followups_s10 all .smoke/s10` |
| `s10g` | 40 | — |
| `s4` | 44 | `scripts/analyze.sh followups_s4 all .smoke/s4`<br>`scripts/analyze.sh revealed_design_point candidates .smoke/s4` |
| `s5` | 63 | `scripts/analyze.sh followups_s5 all .smoke/s5` |
| `s6` | 111 | `scripts/analyze.sh followups_s6 all .smoke/s6` |
| `s7` | 58 | `scripts/analyze.sh followups_s7 all .smoke/s7` |
| `s8` | 80 | `scripts/analyze.sh followups_s8 all .smoke/s8` |
| `s9` | 240 | `scripts/analyze.sh followups_s9 all .smoke/s9` |
| `boids` | 6 (NumPy era) | — (the lab's paired summary; docs/RESEARCH_NOTES.md §2.6) |
| `snap` | 4 (NumPy era) | — (the lab's paired summary; docs/RESEARCH_NOTES.md §2.5) |
| `split` | 210 | `scripts/analyze.sh split_timing decompose .smoke/split`<br>`scripts/analyze.sh split_timing grid .smoke/split`<br>`scripts/analyze.sh split_timing test .smoke/split`<br>`scripts/analyze.sh split_timing choices .smoke/split`<br>`scripts/analyze.sh split_timing breaks .smoke/split .smoke/split3`<br>`scripts/analyze.sh swarm_scaling .smoke/split`<br>`scripts/analyze.sh multiaxis_scaling .smoke/grs .smoke/split` |
| `split3` | 28 | `scripts/analyze.sh split_timing breaks .smoke/split .smoke/split3` |
| `stag` | 180 | `scripts/analyze.sh staggered_split train .smoke/stag`<br>`scripts/analyze.sh staggered_split choose .smoke/stag`<br>`scripts/analyze.sh staggered_split test .smoke/stag` |
| `tp` | 330 | `scripts/analyze.sh human_trust validate .smoke/hum .smoke/tp`<br>`scripts/analyze.sh trust_calibration .smoke/tp .smoke/osc`<br>`scripts/analyze.sh trust_pooled .smoke/tp` |
| `trust` | 48 | `scripts/analyze.sh seed_heterogeneity .smoke/het .smoke/trust .smoke/osc .smoke/trust/set3`<br>`scripts/analyze.sh trust_calibration .smoke/trust .smoke/osc` |
| `vod` | 18 | `scripts/analyze.sh value_of_drones calibrate .smoke/vod` |
| `vodc` | 10 | `scripts/analyze.sh value_of_drones calibrate .smoke/vodc`<br>`scripts/analyze.sh value_of_drones frontier .smoke/vodc 0,5,10,20,40`<br>`scripts/analyze.sh value_of_drones envelope .smoke/vodc` |
| `vodo` | 7 | `scripts/analyze.sh value_of_drones envelope .smoke/vodo` |
