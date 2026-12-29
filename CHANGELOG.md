# Changelog

All notable changes to *Swarm Wars II: Attack of the Drones* (formerly "Starfighter"), the cockpit combat game and human–swarm research testbed. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). Entries are grouped by date, newest first; the `swarmwars` package version is noted where it changed (it is not on PyPI yet). Research results behind each change are in [docs/FINDINGS.md](docs/FINDINGS.md) and [docs/RESEARCH_NOTES.md](docs/RESEARCH_NOTES.md).

## 2026-12-29

### Fixed
- The white paper now matches the report on interceptor costs, the number of uncrewed aircraft per fighter and the
  demands of DoD Directive 3000.09.

## 2026-12-28

### Fixed
- The report and both introductory posts now say what their sources support on interceptor costs and the number of
  uncrewed aircraft per fighter; the report also on DoD Directive 3000.09 and Brehmer's argument.

### Added
- `--dpi` option for `blog-posts/make_figures.py` and `make_jdms_figures.py`; the latter now draws all seven
  manuscript figures, the architecture diagram included.

## 2026-12-27

### Added
- **The simulation data is published on Zenodo** ([10.5281/zenodo.25674172](https://doi.org/10.5281/zenodo.25674172)): the original runs and
  their replication on version 0.0.4, now cited in the README, report, white paper and both introductory posts.

## 2026-12-26

### Added
- **The replication of every experiment on version 0.0.4** (FINDINGS §39): each finding's outcome when rerun on
  fresh random draws, with summaries in the report and white paper and notes in the introductory posts and README.
  The original results are unchanged; several did not replicate, among them the cost of a re-tasking delay, the
  concentration of the cost of delay in the move to the screen and the harm of an enemy's early split.
- `blog-posts/make_jdms_figures.py`: figures with the original runs and the replication side by side.

## 2026-12-21

### Fixed
- **The same seed now plays the same battle on CPUs with and without AVX-512.** The vectorized locust boids
  used matrix products, which OpenBLAS computes differently by CPU; they now use NumPy's `einsum`. Seeds play
  slightly different battles than before (golden files regenerated; a 60-seed lab check showed no meaningful
  difference).

### Added
- **Version 0.0.4** of the `swarmwars` package.
- **Job files for the earliest findings** (`lab/queries/early.tsv`, FINDINGS §1–§5 and §7–§12), recovered
  from the session log, with the older defaults they ran on (flak, screen range, collisions) added to the
  rerun script's table.
- **The "game" experiment jobs run in Python** (`research/gamerun.py`, through `scripts/reproduce.py run`):
  the combat scenario flown by the AI pilot, which only the browser version could run. At a3de28c the port
  reproduced sampled runs of all four batches row for row.

### Changed
- **The software has a DOI**, [10.5281/zenodo.25511899](https://doi.org/10.5281/zenodo.25511899), in the
  README and `CITATION.cff`.
- **Version 0.0.3** of the `swarmwars` package.
- **`CITATION.cff`**, so GitHub and Zenodo can cite the software.
- **The documents describe the Python program.** The blog posts, white paper and report no longer say the
  simulation is JavaScript or runs in a browser. They state which version computed the findings and how to
  reproduce them, give the seed-heterogeneity numbers from the rerun on NumPy's generator, and show
  screenshots of the Panda3D game (`blog-posts/make_screenshots.py`, `make_lab_figure.py`). Chart
  footnotes no longer cite sections of the findings log. The README's result tables were rerun on the
  current simulation.

### Fixed
- **Laser bolts, missiles and flak are drawn again.** Each layer was first rendered empty, and Panda3D kept
  those empty bounds, so it culled every shot fired later. The shots still flew and hit; only the picture was
  missing.
- **The cockpit camera no longer crashes the game while watching a Swarm Lab trial.** The HUD and the SYSTEMS
  screen read the player's missile rack and afterburner, which the lab's AI leader does not have.
- **The D-pad and the fire button work in the menus with the mouse pointer over them.** A pointer resting on
  a menu row took the highlight back every frame, which undid each D-pad or arrow-key press and made fire
  pick the row under the pointer. The mouse now takes the highlight only when it moves.

## 2026-12-20

### Changed
- **The boids are synchronous and vectorized by default, in the game and the lab.** The locust flock
  (`flockSnapshot`) and the drones' formation separation (`wingSnapshot`) read one start-of-tick snapshot,
  and NumPy computes every agent's sums at once. Both are set in the new `CONFIG["boids"]`, which the game
  and the lab read. The lab options default to it, and `0` brings back the sequential update.
  - Validated before adoption: `lab/queries/snap.tsv` (the flock, four swarm sizes) and `lab/queries/boids.tsv`
    (both, six designs: base, three-axis split, staggered, feint, defend, attack without locusts). There was no
    effect on wins, losses, time, leader damage or drones lost, per design or pooled (docs/RESEARCH_NOTES.md
    §2.5–2.6).
  - Speed: whole trials run 2.1× faster at 12 drones / 96 locusts and 1.3× at 24/48. At 12/48 the gain is
    lost in battle-to-battle variation.
  - The golden outputs were regenerated (`scripts/rebaseline.py`). Seeds play different battles from
    before: results from before need the old commit, or the lab options set to 0, which
    `scripts/reproduce.py` now does for older batches.
- **The simulated operators' locust-group centroids are computed with NumPy** (feint bearing, early-split
  centroids, per-group diagnostics). The change is bit-identical: the lab's files are byte for byte the same.

### Added
- **A synchronous, vectorized formation separation for the drones** (`Squad.separation_terms`).
- **SWEEPABLE keys `wingSnapshot` and `boidsSnapshot`.** `boidsSnapshot` sets both update orders at once.
- **A game test** that checks the game's swarm and wing follow `CONFIG["boids"]`.

## 2026-12-19

### Added
- **A synchronous, vectorized locust flock, off by default** (lab option and SWEEPABLE key `flockSnapshot`,
  flock parameter `snapshot`). The first locust controller of a tick snapshots the whole flock, and NumPy
  computes every locust's separation, alignment and cohesion sums at once (`swarm/flock.py` `boids_terms`).
  Every locust reads the same start-of-tick state, so the update no longer depends on the ship order, and
  the O(N²) neighbour search leaves Python. The default sequential loop is unchanged.
  - Validated with the lab (`lab/queries/snap.tsv`, 100 paired seeds at 8/32, 12/48, 24/48 and 12/96
    drones/locusts): win and loss rates, time to win, leader damage, drones lost and G-LOCs show no
    difference beyond chance (docs/RESEARCH_NOTES.md §2.5).
  - Speed: the boids part runs 1.6× faster at 32 locusts, 3.7–6× at 48 and 12× at 96; a whole trial
    1.3× faster at 12/48 and 2.1× at 12/96.
  - A new golden lab case pins the snapshot mode; the golden outputs were regenerated
    (`scripts/rebaseline.py`). The existing outputs are unchanged apart from their fingerprint.

### Changed
- **Summary statistics computed by hand now use NumPy.** These are measurements of a run and don't steer it.
  - `swarm/metrics.py` `order_parameters` (centroid, polarization, milling, dispersion, nearest-neighbour
    distance) works on N × 3 arrays, with nearest neighbours from the matrix of squared distances. It replaces
    the per-ship loops and the all-pairs double loop.
  - The lab's wing record is summed with NumPy at the end of a trial. Its layout (sums plus `samples`) is
    unchanged.
  - Also: the game's damage-taken sum and mean proposal latency, the study's raw NASA-TLX score, and the stick
    RMS of `control_activity`. They use `npmath.total` and the new `npmath.mean`.
  - The golden outputs were regenerated (`scripts/rebaseline.py`; docs/RESEARCH_NOTES.md, Numerics).
- **The squad's screen allocation sums its cluster weights with NumPy** (`npmath.total`, new), not a
  hand-written left-to-right loop. The golden outputs were regenerated (`scripts/rebaseline.py`). Only their
  fingerprint changed: for fewer than eight values NumPy adds left to right, so no result changed.

## 2026-12-18

### Added
- **`lab/queries/het_forward.tsv`**, the forward runs of the seeds `het` runs in reverse. The seed
  heterogeneity test's history check took them from the browser-era `trust` batch, so with NumPy-era data it
  needed a hand-made file. Now `scripts/reproduce.py run lab/queries/het.tsv lab/queries/het_forward.tsv`
  reruns the whole test.
- **`scripts/reproduce.py collect OUT DATA DEST`** copies a rerun's trial files into `DEST/<name>.json`, the
  layout the analysis scripts read.

### Changed
- **Critical values come from SciPy.** The analysis scripts' rounded constants and short t tables are gone.
  Normal intervals use `statkit.Z975` (`stats.norm.ppf(0.975)` = 1.959964 instead of 1.96). Intervals that
  approximated t use `statkit.t975(n)` (`stats.t.ppf(0.975, n − 1)` instead of 2.02 / 2.0 / 1.98, the
  three-entry tables of `order_switching` and `value_of_drones`, and `1.96 + 2.4/df`). map_rule's co-primary
  value is `stats.norm.ppf(1 − 0.025/2)` and revealed_lambda's profile-likelihood cut is
  `stats.chi2.ppf(0.95, 1)`. Which distribution each interval uses is unchanged. Some intervals' last
  printed digit moves (docs/RESEARCH_NOTES.md, Numerics).
- **No built-in `sum()` is left** outside `tests/test_statkit.py`, whose plain-Python references stay as an
  independent check. Counts and sums are NumPy's: `statkit.count` and `total` in the analysis scripts,
  `npmath.count` and `int_sum` in the simulation, `np.count_nonzero` / `np.sum` elsewhere. All are counts
  or integer sums, or float sums of a few terms, and no report, golden output or lab result changes.
- **`scripts/bisect_lab.sh` is documented as a browser-era tool** (its header, docs/PYTHON.md and AGENTS.md).
  It compares row for row with the browser lab of commits up to 3dd4889, so it cannot test NumPy-era code.
  When `reproduce.py run` flags a batch, check the default restores first, then rerun the batch at a3de28c
  (Python with the browser's numerics), and bisect only if that fails too.
- `uv.lock`, written when the scripts fall back to `uv run`, is git-ignored.

## 2026-12-17

### Changed
- **Version 0.0.2** of the `swarmwars` package.
- **`scripts/reproduce.py run` compares statistically.** A browser-era batch no longer reproduces trial for
  trial (since 2026-12-16 a seed plays a different battle), so `run` now compares each condition's win and
  loss rates (Fisher's exact test), mean time, leader damage and drones lost (Welch's t-test) and paired
  effects against the file's first cell with the saved data, prints how many tests have p < 0.05, and applies
  Benjamini–Hochberg at 5 % over the whole batch (exit status 1 if it flags any test). `--rows` keeps the
  row-for-row comparison, for data written by the same numerics. lab/queries/README.md, docs/PYTHON.md and
  AGENTS.md describe the change.
- **`analysis/seed_heterogeneity.py`** also pools every block not picked for its value (Cochran's Q, the
  pooled effect, discordant pilot losses, low vs high seeds), and takes the history test's forward runs from
  `history_forward.json` when the browser-era `trust` data is not given.

### Added
- **`swarmwars.batchcompare`**, the statistical comparison of two Swarm Lab trial files, shared by
  `scripts/reproduce.py` and `scripts/compare_batches.py` (now a thin command line over it), with unit tests.
- **`analysis/rng_checks.py`** (`scripts/analyze.sh rng_checks [N_SEEDS [FIRST_SEED]]`): the seed-quality
  checks for NumPy's PCG64 generator and its keyed streams. These are uniformity over blocks of seeds,
  correlations between neighbouring seeds, between streams and within a stream, with Benjamini–Hochberg and
  KS summaries.
- **The seed-quality checks, repeated on NumPy's random numbers.** Over 20,000 seeds the world RNG and 19
  keyed streams show no structure: Benjamini–Hochberg flags none of 1,340 tests. The seed heterogeneity batch
  (`het`, 34 jobs) was rerun in full and its conclusions hold: the spread across 31 unselected blocks is what
  chance predicts (Q = 34.9 on 30 df, p = 0.25) and run order does not matter. The anticipatory operator's
  estimate moves from −3.6 [−7.8, +0.6] to −6.1 [−10.3, −1.9] J. See docs/FINDINGS.md section 18 and
  docs/RESEARCH_NOTES.md.

## 2026-12-16

### Added
- **Live link in the mission briefing.** The book-series address at the end of the briefing is now a link: a
  click opens it in your web browser (it is underlined while the pointer is over it). The panel also has an
  "Open the book series in your web browser" button, so it works from a gamepad or the keyboard too.
- **The browser version's cockpit instruments, back in the Python game.** The Panda3D port had shown the
  flight data as plain text and the aim point as a "+". It now draws the browser's head-up display and cockpit
  again. On the HUD: the gun reticle (the laser convergence point) with the shield arc on its left and the
  hull arc on its right, hit and kill markers, the flight-path marker, contact markers (drones as chevrons),
  target brackets with range, name, hull and shield bars, the missile-lock diamond, the lead pip, arrows
  toward off-screen targets and waypoints, the SPD tape with throttle, G load and acceleration, the CAP and
  BST bars with the missile count, the G-STRAIN meter, the score bar, the wing panel, the Flight School lesson
  panel and the on-screen out-of-bounds and missile warnings. In the cockpit: the arched canopy frame, the
  dashboard with the SYSTEMS, TARGET and RADAR screens, the lock, missile, shield and assist warning lights,
  a throttle lever and side-stick that move with your controls, a red alarm light when the hull is critical
  and a flash on hits. The status line (frame rate, controller, seed, tick) moved to the top right.

### Changed
- **The simulation's math and random numbers are NumPy's; the lab's statistics are NumPy's and SciPy's.**
  - `core/npmath.py` replaces the browser-exact `core/jsmath.py`; gmpy2 is no longer a dependency, and SciPy
    joins NumPy in the core install.
  - `core/rng.py` is NumPy's PCG64; keyed streams are seeded by `SeedSequence`.
  - The lab's mean, SD, Wilson interval, exact McNemar test and t critical values come from NumPy and SciPy.
    t-intervals with more than 31 pairs are up to 4 % wider: the browser's table stopped at 30 degrees of
    freedom and used 1.96 beyond.
  - The analysis scripts' bootstraps and permutations draw from NumPy's seeded generator.
  - Exact halves now round to even in printed numbers: 1.25 g shows as "1.2 g".
  - **A seed now plays a different battle.** Results before this change reproduce statistically, not trial
    for trial; exact reproduction needs commit a3de28c. Recordings made before it still play, but end with a
    hash mismatch.
  - The golden outputs in `tests/golden/` were regenerated from Python by the new `scripts/rebaseline.py`.
    The tests compare them to a tolerance and run NumPy without its AVX-512 code, whose last bits differ from
    other CPUs' and would make long fights drift apart between machines.
    Trials run about 18 % faster.
  - A 10 % sample of the lab batches behind the findings (28,969 trials) was rerun and compared condition
    by condition with the saved data (`scripts/compare_batches.py`): no win rate, time, damage, loss or
    effect differs beyond chance (4,196 tests, none flagged at a 5 % false discovery rate).

### Fixed
- **Crash in Flight School's Guns lesson.** The new HUD divided by the target's maximum shield, which is 0 for
  the practice drones (and for locusts), so the game exited with a ZeroDivisionError once one was targeted. A
  ship with no shield now shows an empty shield bar.
- **Your own laser shots were invisible.** The Python port drew each bolt as a thin line, and a shot flying
  straight away from you is seen end on, so it shrank to a dot hidden under the reticle. Bolts are now glowing
  boxes as in the browser version (a 0.9 × 0.9 × 9 m glow around a white-hot core, added light), so each shot
  flashes out from the guns and shrinks toward the aim point.

## 2026-12-15

### Fixed
- **Logitech Dual Action right stick, left/right (axis 2).** Panda3D names this axis "throttle" and reports it
  on a 0..1 scale (resting at 0.5), but it was read as a centred −1..1 stick. Head look turned right only, never
  left, and a button or captured axis bound to it could not trigger in one direction. It now reads as a centred
  stick everywhere: head look, bound buttons and capture.

## 2026-12-13

### Added
- **pip / PyPI packaging.** The repository is now the `swarmwars` distribution, version 0.0.1:
  `pip install swarmwars` (simulation and Swarm Lab), `pip install "swarmwars[frontend]"` (the game),
  `[analysis]`, `[notebook]` or `[all]`. Console scripts `swarmwars-play` (the game) and `swarmwars-lab` (the
  Swarm Lab); the package ships `py.typed`. CI builds the sdist and wheel, checks them with twine and runs
  `swarmwars-lab` from the wheel in a clean environment.

### Changed
- Repository layout: `python/swarmwars/` → `src/swarmwars/`, `python/tests/` → `tests/`, `python/notebooks/` →
  `notebooks/`, `python/README.md` → `docs/PYTHON.md`, `python/pyproject.toml` → `pyproject.toml`. The scripts
  in `scripts/` work as before (they run the checkout's `src/`, through uv if needed).
- An installed copy writes recordings to `~/.local/share/swarm-wars-ii/replays/` and its sound cache to
  `~/.cache/swarm-wars-ii/` (`$XDG_DATA_HOME`, `$XDG_CACHE_HOME`); run from a clone, they stay in `.smoke/`.
- README says up front that the game is a desktop program with no JavaScript and no web-browser version (nothing
  to deploy to a web server), and that the browser version and its web-server setup are retired.
- README, docs/PYTHON.md and AGENTS.md describe installing with pip; the README's links are absolute so they
  also work on PyPI's project page.

### Fixed
- `scripts/bisect_lab.sh` stops at 3dd4889, the last commit with the browser lab, instead of HEAD. Later commits
  have no `scripts/lab.sh` and their `src/` is the Python package, so a bisection reaching them named the wrong
  commit; a later TO is cut off there, and `--at` refuses a later commit.
- docs/FINDINGS.md, docs/RESEARCH_NOTES.md and `analysis/human_trust.py` pointed to `scripts/counterfactuals.sh`,
  which no longer exists: they now name `scripts/counterfactuals.py`. A test docstring no longer says
  `scripts/lab_compare.sh` (removed with the JavaScript) runs in `scripts/check.sh`.

### Removed
- `python/requirements.txt`, `requirements-frontend.txt` and `requirements-notebook.txt`: the dependencies are in
  `pyproject.toml` (`pip install -e ".[all]"` from a clone).

## 2026-12-12

### Added
- Python counterparts of every check `scripts/check.sh` ran in headless Chromium, so the test suite no longer
  needs the browser: the autopilot student flies every Flight School lesson, the ring course stays inside the
  training area from awkward poses, full study sessions of every protocol (2×2, LOA, revealed drone value with
  a scripted operator, policy switching) record and replay, counterfactual study replays reproduce their
  trials, a spectated trial equals the lab trial, the game boots and replays an adaptive wing deterministically
  (`python/tests/test_devtests.py`); the lab harnesses' zero-change identities (`test_lab_identities.py`); D-pad
  wing orders through the Python front end's input layer for the Dual Action and a standard gamepad.
- `python/tests/golden/lab.json.gz` (`scripts/golden_lab.py`): the browser Swarm Lab's output on 65 designs;
  the Python lab must reproduce each byte for byte (`test_lab_golden.py`).

### Changed
- `scripts/test_py.sh` and CI install the front end's requirements (Panda3D), so the front-end control tests
  run instead of being skipped.
- **The game is now Python only.** `scripts/play_py.sh` (Panda3D) is the game, `scripts/lab_py.sh` and the
  notebook are the Swarm Lab, and `scripts/check.sh` runs the Python tests, the command-line tools and an
  offscreen render instead of headless Chromium. CI no longer installs Chromium; the Lint workflow keeps Ruff and
  mypy; CodeQL scans Python and the workflows. README, AGENTS.md and python/README.md describe the Python game.
- The simulation version fingerprint is now `py-<hash of the Python simulation sources>-cfg-<hash of CONFIG>`.
  Files from the browser carry `sim-…-cfg-…`; its last fingerprint, `sim-49488c51-cfg-0d38f2c8`, is the one
  the golden outputs were recorded with, and the golden tests map it to the current one.
- `scripts/counterfactuals.py` replaces `scripts/counterfactuals.sh`: the same open-loop re-simulations of
  study bundles, the same JSON (checked identical on a revealed-drone-value and a 2×2 bundle), without a
  browser.
- `analysis/em_diagram.py` reads the flight parameters from `python/swarmwars/config.py` (same output).

### Removed
- The JavaScript browser game and its tooling: `src/`, `tests/` (unit tests, devtests, trace), `vendor/`
  (Three.js), `index.html`, `styles.css`, `lab/index.html`, `lab/lab.js`, Biome and TypeScript configuration,
  and the scripts that drove the browser (`serve.sh`, `serve.py`, `smoke.sh`, `test.sh`, `devtest.sh`,
  `trace.sh`, `golden_runs.sh`, `lab.sh`, `lab_compare.sh`, `lab_fuzz.py`, `typecheck.sh`,
  `counterfactuals.sh`, `golden_lab.py`). Every check they ran has a Python counterpart, and what they recorded
  is frozen in `python/tests/golden/`. The last commit with the JavaScript is 3dd4889;
  `scripts/bisect_lab.sh` still checks out older commits to run their browser lab.

### Fixed
- `scripts/reproduce.py`: the new-contact restore (`splitNewContact:0`) now covers batches written before
  ebc9e04 (2026-11-29 01:11), which added the option off by default, rather than before 00:36, so the new-contact
  study's own baselines (`nc/fix_*`) reproduce.
- `scripts/reproduce.py`: rows saved before a change to a diagnostic's layout are compared without that field,
  and the verdict names it (`LAYOUT_CHANGES`; S6's early-split feint, whose `diag` groups changed in 18d2a01).

## 2026-12-11

### Added
- `scripts/bisect_lab.sh DATA QUERY`: find the first commit whose browser Swarm Lab no longer reproduces a saved batch file (each commit runs in a temporary worktree; results cached), or with `--at COMMIT` check one commit, such as the one that followed the batch.
- `lab/queries/`: the exact queries of every Swarm Lab batch behind docs/FINDINGS.md and docs/RESEARCH_NOTES.md (2,678 jobs in 27 batches, with when each was written), one job file per batch, and a README mapping each batch to its reports. Before, they lived only in git-ignored queue scripts; the six 2026-11-28 batches that had none were recovered from their run scripts and that day's session log. `scripts/reproduce.py` reads these files and dates its default restores by their write times, so a batch can be rerun from a fresh clone.
- MIT license (`LICENSE`; README badge and "License" section).
- `scripts/reproduce.py`: rerun saved browser Swarm Lab batches in the Python lab and check that their trial rows and the findings reports built on them reproduce. It reads a batch's queue script (in a scratch copy, so the queue's other commands cannot touch the saved data), adds the settings that restore defaults changed since the batch was written, compares rows on the fields the saved rows carry and diffs the reports (python/README.md).
- Port verification: the autopilot student's Flight School run now records the lesson panel (title, instructions, progress, waypoint) every half second, and the Python port, re-flying the run from the logged input, must give the same text at the same ticks (keyboard wording; the controller wording comes from each front end's own bindings).
- Port verification: control labels. The trace records `input/labels.js` for every binding kind on every controller style, and the Python port (`python/swarmwars/frontend/labels.py`) must give the same 800 labels.
- `scripts/reproduce.py` reads job files (data path, a tab, the query) for batches run without a queue script.
- Port verification: `scripts/lab_fuzz.py --targeted` compares the browser's and Python's Swarm Lab on fixed designs that reach squad branches random designs rarely hit (the map gate of split rules 5 and 6, the split gate's quota rebalancing, the drone-value narrow band); `scripts/check.sh` runs them.

### Changed
- Swarm Lab: the `splitNewAxis` and `splitNewContact` labels say that, with no split set, any value (0 included) also turns on the threat-aware split screen. Holding `splitNewAxis:0` to restore the pre-§37 default on a design without a split changes the design; restoring old defaults that way had made one S8 batch look as if it no longer reproduced.
- Python lab: faster trials, with identical results. `Math.atan2` takes a float-only path for ordinary arguments (1.5–1.9 times faster per call; the bit-level path remains for zeros, infinities, NaN and extreme magnitudes), and the asteroid look-ahead every ship runs each tick checks only the asteroids in nearby cells of a fixed grid (about 2.5 times faster). Both match the previous code on millions of recorded and random calls.

### Fixed
- `scripts/reproduce.py`: batches written before the new-contact release existed (before 2026-11-29 00:36) get `splitNewContact:0`, so staggered-attack designs from then reproduce (`vodo`'s staggered scenario differed in 38 of 120 rows without it).
- Python front end: the Logitech Dual Action and standard gamepads are named as the browser names them ("button 5 (upper left shoulder)", "D-pad ↑ (the cross-shaped pad, upper left)", "RT"), through a port of `input/labels.js`; before, it had its own wording ("left bumper (5)", "D-pad up"). Unnamed axes are numbered from 1, as in the browser.
- Python port: `Math.atan2` now matches Chromium in every case. V8 takes it from LLVM libc, which is not correctly rounded for `atan2` (about one argument pair in a million is one unit in the last place off), while the port used correctly rounded math, so one Swarm Lab trial in 5,600 diverged (S10b, seed 47069, one drone kill). `jsmath.atan2` now repeats LLVM's algorithm operation for operation: no difference from Chromium in 3,000,000 argument pairs, and the reference trace pins down the hard cases. Rerunning all 70 S10b jobs in Python gave 69 byte-identical and the follow-up report unchanged; the 70th is now identical too.
- `scripts/lab.sh` no longer crashes printing the paired summary when an interval is undefined (a single pair); it prints nan, as the Python lab does.
- The headless browser scripts (`lab.sh`, `test.sh`, `devtest.sh`, `smoke.sh`, `trace.sh`, `golden_runs.sh`, `counterfactuals.sh`) move to a free port when another run holds theirs (`scripts/free_port.py`), so two runs can overlap. Before, the second run's server could not start; its page loaded from the first run's server and came back empty when that one finished first, which showed up as false failures in `scripts/lab_fuzz.py`. Each script now also waits for its server to exit, so the next run finds its port free, and keeps its own port otherwise, because a new port every run starts Chromium with a cold cache and made slow steps of `scripts/check.sh` time out under load.

## 2026-12-10

### Added
- Python front end: flight sticks and HOTAS, as in the browser. Stick twist (or rudder pedals) gives yaw, added to the rudder buttons; the throttle lever is an absolute throttle that takes over only on frames it moves, so the throttle buttons still work while it rests; a centred stick can be bound as a throttle up/down axis. All three can be bound in Controller bindings.
- Port verification: the Python game now flies the browser's reference runs again from the pilot's logged input, runs the same study sessions for every protocol, repeats fly-again and branching from a replay, and must match the browser byte for byte. `scripts/lab_fuzz.py` compares the browser's and Python's Swarm Lab on random experiment designs over every sweepable setting (200 designs identical; `scripts/check.sh` runs three).
- Python port of the simulation, begun (`python/swarmwars/`, see python/README.md): the core (seeded RNG and keyed streams, math helpers, event bus, SI display formatting, Three.js vector and quaternion math, World with collisions), the flight model, the pilot G-tolerance model, CONFIG, and the combat layer (projectiles, lasers, missiles, flak, ballistics, guidance, Ship, Targeting, steering, FighterAI, the raider factory). It is bit-identical to the JavaScript: `scripts/trace.sh` records reference traces from the JavaScript in headless Chromium, including three 40 s fights, and `scripts/test_py.sh` (also in CI and `scripts/check.sh`) requires identical numbers. `scripts/check.sh` also re-records the trace, so a change to a ported JavaScript module fails until the Python follows it. The port needs gmpy2 for correctly rounded math.
- Python front end: research study mode (participant and protocol, trial briefings and the screen-policy choice, NASA-TLX sliders with the drone-value item and comments, end summary), saved after every trial and exported as the browser's study bundle.
- Python: the Swarm Lab as a Jupyter notebook (`scripts/lab_notebook.sh`, `python/notebooks/swarm_lab.ipynb`) with the lab page's form, tables, ▶ watch buttons and CSV/JSON exports, plus publication figures (`swarmwars/plots.py`: journal column widths, vector PDF/SVG with embedded fonts, 600 dpi PNG/TIFF).
- Python port: take control during a replay (counterfactual branch), in the game layer (`Game.branch_from_replay`) and the replay pause menu; the branched recording replays and verifies.
- Python front end: spectate Swarm Lab trials in 3D (`scripts/play_py.sh --spectate '<query>'`; `scripts/lab_py.sh --watch` prints one per condition), with speed control, orbit and tactical cameras, and the trial's outcome; the hosted trial matches the headless lab's result exactly.
- Python front end: controller rebinding (pick an action, press its button or move the stick the way asked; clear, deadzone, reset), saved per controller; on-screen control names and lesson texts follow your bindings.
- Python front end: menus (splash, main, mission briefing, pause, game over, replay ended, settings & controls, recent replays) driven by controller, keyboard or mouse; settings saved between sessions; replay and telemetry export; the mission debrief with its timeline charts. `scripts/play_py.sh` now opens the main menu.
- Python front end: the tactical map (heading up, auto-ranged, wing engagement links, C2 radio mesh, formation slots, asteroids) and the F3 control-loop and swarm order-parameter scopes, as in the browser.
- Python front end: sound effects (the browser's synthesized sounds, rendered with NumPy/SciPy and played with stereo pan), the engine and missile-lock tones, spoken warnings and wing radio (speech-dispatcher), head look on the right stick, G-lag and hit shake; HUD messages keep their own colours; new game-layer messages as in the browser (raiders inbound, rearmed, wing resupplied, flight assist).
- Python front end, trial build (Panda3D, `python/swarmwars/frontend/`, `scripts/play_py.sh`): the game in a window, driven by the Python simulation. Stars, the asteroid field, ships, bolts, missiles, flak, explosions and Flight School rings from NumPy meshes; bloom; a cockpit drawn as its own layer; a HUD with flight, weapons, wing and lesson panels; keyboard, the Logitech Dual Action in the browser's layout, and other gamepads; recordings that replay exactly (browser recordings play too). Options for Flight School, an autopilot, replays and offscreen screenshots.
- Python port: Flight School (`game/flight_school.py`), all ten lessons with their completion checks, the ring course and its turned course frame. Two Flight School runs flown in the browser (the autopilot student's whole course, and a ring course laid out from outside the training area) join the reference runs and replay identically in Python.
- Python port, phase 6: the game layer. `game/game.py` is the simulation side of the browser game without a window: runs, pilot actions, the fixed-step `sim_step`, scoring, run results, replays with hash verification, counterfactual replays and study sessions; with `game/waves.py` (the combat scenario), `research/telemetry.py`, `research/study.py` (all four protocols) and the player's controller. Recordings, telemetry and study bundles use the browser's formats. Five runs flown in the real game (`scripts/golden_runs.sh`) replay in Python with identical end-state hashes, run results and telemetry; `scripts/check.sh` checks this with fresh recordings.
- Python port, phase 5: the scientific stack. The simulation tests every ship and bolt against the asteroid field with NumPy (`core/obstacles.py`), exactly (elementwise IEEE arithmetic in the JavaScript's order; every trace and lab comparison still matches byte for byte); 28 full lab trials take 61 s instead of 108 s on 14 workers, now the default. `swarmwars/analysis.py` gives lab results as pandas DataFrames (trials, locust groups, decisions, raider deaths, overrides) and SciPy statistics paired by seed: Wilson intervals, exact McNemar, paired t with the exact quantile, Wilcoxon signed-rank and seeded bootstrap BCa intervals. Dependencies are listed in `python/requirements.txt` (gmpy2, NumPy, pandas, SciPy).
- Python port, phase 4: the Swarm Lab. `research/experiment.py` ports `createTrial` (every option, the simulated operators, feints, policy switching, the per-group and OODA diagnostics), SWEEPABLE and the statistics; `swarmwars/lab.py` ports the lab page as a command-line runner with parallel trials (`scripts/lab_py.sh`, same query and printed summary as `scripts/lab.sh`, including the branch, open-loop, tempo and criticality modes). Its output is byte-identical to the browser lab's: twelve trace trials compare the full result JSON, and `scripts/lab_compare.sh` (run by `scripts/check.sh`) compares a whole lab run. Python results carry the same simulation fingerprint. It is still several times slower than the browser (python/README.md, Performance). `scripts/lab.sh` gains `LAB_OUT=dir` to save all three result files.
- Python port, phase 3: the drone wing (`swarm/`: Squad with every automation level, the C2 radio, DroneController with its safety layer, the locust Flock, order parameters) and the drone and locust factories. Five wing fights in the trace (every automation level, comms mode and split-screen rule) match the JavaScript bit for bit, and the swarm unit tests are ported (`python/tests/test_swarm.py`). The golden trace is now gzipped (`python/tests/golden/trace.json.gz`); `scripts/trace.sh out "swarmSeed=N&ticks=T"` records every ship every tick of one wing fight, to find where a port diverges.
- docs/RESEARCH_NOTES.md §3 notes that a run depends on the browser's rounding of `Math.sin`, `atan2` and the like: Chromium 158 rounds them correctly, while Firefox and older Chromium use fdlibm, so the same seed can give a different trial in another browser.

### Changed
- Study mode: a trial in which the pilot is destroyed is recorded on the tick of the death. The browser used to take the result after the 2.5 s aftermath, stepped at the browser's frame rate, so it could differ between machines; the aftermath still plays before the NASA-TLX form. Python already recorded it this way.
- All Python code (the port in `python/`, the analysis scripts and `scripts/*.py`) is now fully typed and documented for auditors, and CI enforces it. mypy requires complete annotations on every function. Ruff checks PEP 8 layout at 110 columns, naming, import order, modern syntax, likely bugs and PEP 257 docstrings: every module, class and function, including each `__init__`, has a one-line summary plus the units, allowed values and published method behind it. The analysis scripts share their loading and paired-comparison helpers in `analysis/labdata.py`, and long reports are split into one function per section. Behaviour is unchanged: the port's syntax trees, with docstrings stripped, match the previous code, and the refactored analysis scripts reproduce all 55 reports byte for byte.
- Analysis scripts (`analysis/`) now use the scientific Python stack. Means, SDs, confidence intervals, sign tests and line fits come from the new `analysis/statkit.py` (NumPy, SciPy), and the study analysis reads bundles with pandas. Grids, permutation tests and bootstraps are vectorized: the seed-heterogeneity permutation F takes 2.4 s (was 128 s) and the revealed-λ simulation 1.7 s (was 31 s). Each script keeps its published method, including its critical values, seeded draws and small-sample rules. Means stay exactly rounded, so 50 of the 55 reports reproduce byte for byte. The rest differ in the last printed digit on uncited lines, where a value sits on a rounding tie. Run the scripts with `scripts/analyze.sh NAME …`, or with a `python3` that has `python/requirements.txt` installed. `scripts/test_py.sh` tests `statkit`.
- `analysis/analyze_study.py` uses exact Student t quantiles (SciPy) in place of its three-digit table, so interval ends can move by 0.01.

## 2026-11-30

### Changed
- Swarm-trigger hysteresis is on by default (`Squad.swarmExit` 300 m). Once screening, the wing keeps screening while any locust lies within the trigger range plus 300 m, which removes rapid attack–screen switching against multi-direction attacks. Non-inferiority was confirmed over 2,000 fights (docs/FINDINGS.md section 38). Swarm Lab `set=swarmExit:0` reproduces earlier results.
- The threat-aware and value split rules now use the new-axis detector by default. A bearing cluster that appears more than 45° from every cluster present at the wing's first split gets its own disk, and these rules allow 4 bearing clusters instead of 3. Swarm Lab `set=splitNewAxis:0,maxAxes:3` reproduces earlier results. The game's split screen is off by default; the revealed drone-value protocol's value rule uses the detector. Pre-registered and replicated in docs/FINDINGS.md section 37.
- Dead-time compensation is on by default (`CONFIG.retask.leadSpeed` 230 m/s). It acts only when a re-tasking delay is set, which is off by default, so default runs are unchanged. Confirmed in the lab (section 36) and in the game's waves (section 37). `set=retaskLead:0` reproduces earlier results with a delay.
- The wing's adaptive automation now holds its opening attack order 6 s while no locust swarm is in sight (`Squad.openingHold` 6, `openingHoldMode` 1). It acts when the wing's first decision in an engagement is an attack (Swarm Lab, study trials); in the game's normal wave cycle the wing forms up first and the hold never comes into play (docs/FINDINGS.md section 35). Pre-registered and confirmed in docs/FINDINGS.md section 34 (−27.7 damage-plus-drones points in the late-swarm fight, −32.7 against raiders alone; fights that open with a swarm in sight are unchanged). Swarm Lab `set=openingHold:0` reproduces earlier results exactly.
- Type checking: all 141 recorded TypeScript errors in the JavaScript were fixed (JSDoc types; `src/globals.d.ts` declares the debug hooks on `window`), so `tests/tsc-baseline.txt` is empty and any type error now fails the Lint workflow. Behaviour unchanged (syntax trees identical except two equivalent edits; Swarm Lab outputs byte-identical).

### Added
- Follow-up studies in docs/FINDINGS.md section 38 (pre-registered): how a fight begins explains the opening hold's lab–game difference, and hysteresis on the swarm trigger is non-inferior and was adopted. Swarm Lab `startOrder` and `raiderDelay`; `gameOpening` `exit`; `analysis/followups_s10.py`. `blog-posts/build_pdf.sh` renders the white paper and report to PDF (pandoc + XeLaTeX).
- Follow-up studies in docs/FINDINGS.md section 37 (pre-registered):
  - **Lab–game hold bridge:** raider number and skill do not explain the reversal.
  - **Range-keyed hold (mode 3):** never acts in the game and loses the lab gain.
  - **Escorting during a per-wave hold (mode 4):** removes most of the harm but does not beat no hold.
  - **New-axis detector:** replicated and adopted.
  - **Dead-time compensation in the game:** confirmed and adopted.
  - **Chatter audit:** the swarm trigger chatters in three-direction fights; hysteresis removes the chatter, but the non-inferiority margin was not met, so it stays off.
  - New: Swarm Lab `openingHoldMode` 3 and 4, `openingHoldRange`, `swarmExit`; `gameOpening` `comms`, `retask` and per-arm lead; `analysis/followups_s9.py`.
- The white paper and the full report (`blog-posts/white-paper.md`, `blog-posts/report.md`), with their figures and `blog-posts/make_figures.py`.
- Follow-up studies in docs/FINDINGS.md section 36 (pre-registered):
  - **Per-wave hold traced in the game:** it puts the drones behind the raiders' merge, so even 2 s costs as much as 6 s.
  - **New-axis detector for the early split:** it finds the late half without misfires, but its gain is not significant, so it stays off.
  - **Dead-time compensation for a late wing:** confirmed, halving the cost.
  - New: Swarm Lab `splitNewAxis` (`Squad.splitThreat.newAxis`, off by default), `gameOpening&trace=1`, `analysis/followups_s8.py`.
- Follow-up studies in docs/FINDINGS.md section 35 (pre-registered): the opening hold in the game's own waves (it never acts there; holding each wave's attack hurts, so the default stays), the early split traced group by group (a late second wave from between two disks), and counters with a late wing (the forward escort cannot act; the earlier trigger helps a little). `openingHoldMode` 2, a per-group tag for the early split's re-routed half, `?devtest=gameOpening` (the game's combat scenario flown by the AI pilot), `analysis/followups_s7.py`.
- Follow-up studies in docs/FINDINGS.md section 34 (pre-registered): the 6 s opening hold (adopted), counters to an attacker that splits early (four bearing axes, a reserve disk: neither works), and leaving the escort earlier for the screen (forward escort, earlier trigger: small gains, because the wing is already on time). Swarm Lab: `openingHoldMode`, `maxAxes`, `screenReserve`, `forwardEscort`, `defendTriggerExtra`, `splitEarlyAt`, and `?mech=1` diagnostics (where raiders die, the decision log). `analysis/followups_s6.py`.

### Fixed
- docs/FINDINGS.md sections 35 and 36, README.md: the Swarm Lab's raiders do not open "in contact". They start about 2.6 km from the pilot, as in the game, so the explanation of why the opening hold helps in the lab but not in the game was wrong. Section 37 corrects it.
- docs/FINDINGS.md sections 34 and 35: the "earlier trigger" arm (`defendTriggerExtra`) raised the screen trigger only while the wing defended, so the automation switched back and forth between defend and screen, up to 200 order changes per fight. Its small gains (−6.8, −4.1) do not measure an earlier screen; both sections and the summary table now say so. The option is unchanged so that those results reproduce, and its Swarm Lab label warns of the chattering. Section 36's consistent earlier trigger (dead-time compensation) gains −93 at the same 700 m.

## 2026-11-29

### Added
- Follow-up studies in docs/FINDINGS.md section 33 (pre-registered): holding the automation's opening attack order (3 s does not reliably help; longer holds and raiders-only fights are leads, so the default is unchanged), attackers that do not detour (splitting a group early hurts the wing; attacking the drones does not), and the tempo cost of the swarm response (it costs only when the screen replaces the defensive escort). Swarm Lab: `openingHold` (`Squad.openingHold`, off by default; checked in `scripts/check.sh`), `feintMode` 2 (the group targets drones) and 3 (half the group splits off at once); `?tempoShift` rows carry the decision log. `analysis/followups_s5.py`.
- Follow-up studies in docs/FINDINGS.md section 32 (pre-registered): a 9-drone design point (not found), the map rule with a small wing (no exception needed), a feint through the gap between disks (still backfires on the attacker), and decision criticality (reactions to a new threat are the decisions where tempo matters). Swarm Lab: `splitRule` 6 (latched map rule), `feintMode` 1 (gap feint) and `?criticality=s` (each automation decision held s seconds in turn; a 0 s hold reproduces the fight, checked in `scripts/check.sh`); every automation decision is now logged in the trial result. `analysis/followups_s4.py`.
- The Boyd Cycle (OODA loop) studies (docs/FINDINGS.md section 31, docs/RESEARCH_NOTES.md section 7), pre-registered: OODA phase timestamps of the automation's swarm response (Swarm Lab `?ooda=1`); a value-of-tempo mode that re-runs each fight with only the automation's screen decision moved by Δt (`?tempoShift=`, `Squad.screenAt`; a 0 s shift reproduces the fight exactly, checked in `scripts/check.sh`); energy-maneuverability envelopes of every ship class (`analysis/em_diagram.py`); `analysis/ooda.py`.
- Optional OODA models, off by default: a track picture for the wing's automation (`trackPeriod`, `trackNoise`: radar-like scans with noise and constant-velocity extrapolation), and an orienting enemy (`feint`: the last locust group re-routes through the weakest disk after the split screen forms).
- Mid-fight screen-policy switching: a new study protocol, `revealed-drone-value-switch`, lets the pilot change the screen policy during a trial with a new action, "Next screen policy" (C; flight-stick button 13; assign it on the two gamepad layouts in Controls & calibration). Switches are recorded and replayed and logged in each trial result. Swarm Lab: `screenPolicy` (fixed policy) and `switchOperator` (simulated switching pilots). New check in `scripts/check.sh`.
- Map gate for the threat-aware split (`splitThreat.minGroups`, `minDrones`; off by default) and Swarm Lab `splitRule` 5, the map rule: split only against three or more attack directions with at least 8 drones (docs/FINDINGS.md section 28).
- Studies in docs/FINDINGS.md sections 28–30 (map rule; why new contact gained nothing at 1.8 km; revealed drone-value design point and mid-fight switching), pre-registered. `analysis/map_rule.py`, `analysis/revealed_design_point.py`, `analysis/policy_switch.py`; `analysis/staggered_diag.py` takes a file prefix and spawn list.
- Swarm Lab options `trackRange` (the wing's sensor range for the threat axis and split-screen clustering; default 2500 m, previously fixed) and `sensorDelay` (an optional split-screen sensor model: each locust is detected only after an exponential delay, mean `sensorDelay` s, drawn from its own random stream; default 0 = off). Defaults reproduce earlier results exactly.
- Game-range studies (docs/FINDINGS.md sections 25–27, pre-registered in the new `docs/PREREGISTRATION.md`): new contact confirmed across the game's spawn range; a longer detection range adds nothing; detection delay is costly in itself; scaling maps for two- and three-direction attacks with a cost per drone fielded; the drones-per-disk gate of 4 confirmed against three directions. `analysis/game_range.py`, `analysis/multiaxis_scaling.py`, `analysis/gate_confirm.py`.
- `scripts/serve.sh` and `scripts/serve.py` take `-p PORT` / `--port PORT` (default 8000; a bare port number still works) and `-h` / `--help`. An out-of-range port is rejected, and a port already in use gives a short message instead of a traceback. README.md documents the server options.
- JavaScript quality checks in the Lint workflow: Biome 1.9.4 with bug-finding rules only (`biome.jsonc`), and TypeScript 5.6.3's checker on the plain JavaScript (`jsconfig.json`, `scripts/typecheck.sh`), which fails only on type errors not in the recorded baseline (`tests/tsc-baseline.txt`). CodeQL code scanning (`.github/workflows/codeql.yml`) for the JavaScript, Python and workflows. CodeQL, Biome and TypeScript badges in README.md.
- Swarm Lab per-group diagnostic: trial rows (`LAB_TRIALS`) carry `diag`, pilot damage by source and, for each locust group, launch, first-seen, first-covered and arrival times and screening drones on its bearing. Read-only (results are unchanged). `analysis/staggered_diag.py` uses it to explain why the new-contact gain vanishes at the game's spawn distances (docs/FINDINGS.md section 24).
- Lint workflow (`.github/workflows/lint.yml`): Ruff 0.8.4 over the Python code with bug-finding rules only (Pyflakes and syntax errors; `ruff.toml`), and mypy 1.13.0 at default strictness (`mypy.ini`), so annotated code is type-checked. Lint, Ruff and mypy badges in README.md.
- Continuous integration (GitHub Actions, `.github/workflows/ci.yml`): unit tests and an analysis-script compile check, then the full `scripts/check.sh` suite, on every push to `main` and every pull request; logs and screenshots are kept as a build artifact. Status and project badges in README.md.
- Swarm Lab options `swarmRange` (moves the swarm's launch point to z = −swarmRange; default 1500 m, which is 2.3–2.45 km from the pilot because the pilot starts at z = +800 m) and `contactRange` (range for the new-contact first-seen times; default 2500 m).
- New-contact release for the split screen (`Squad.splitThreat.newContact`, Swarm Lab `splitNewContact`, off by default): the wing records when it first sees each locust, and a group that appears more than G s after the fight's first contact gets its own disk at once. Against staggered attacks it cut pilot damage by 6–7 points per fight and replicated on a second seed set; in simultaneous attacks it changes nothing (docs/FINDINGS.md section 24). `analysis/new_contact.py`.
- Late release for the split screen (`Squad.splitThreat.late`, Swarm Lab `splitLate`, off by default): with the overlap filter on, a later group also gets its own disk once it is within L s of arriving. Tested against staggered attacks, it made no difference (docs/FINDINGS.md section 23); `analysis/staggered_split.py`.

### Changed
- Readability pass on the simulation files: comments and line breaks only (every file's syntax tree is unchanged and Swarm Lab results are identical). Together with `trackRange` this changes the simulation version fingerprint, so replays and telemetry recorded before today show a version-mismatch note when loaded; they still play back and verify.
- Analysis scripts: removed an unused data load (`split_timing.py`) and two placeholder-free f-strings, found by Ruff; typed the command dispatch tables in `split_timing.py`, `staggered_split.py` and `new_contact.py` for mypy. Outputs unchanged.
- The new-contact release is now on by default for the threat-aware and value-of-drones split rules, with a 4 s grace period (`Squad.splitThreat.newContact = 4`). When waves launch beyond the 2.5 km tracking range (3.0–3.5 km from the pilot) a 2 s grace period misfired in simultaneous attacks; 4 s removed that, with no measurable gain or loss there. At the lab default (2.3–2.45 km, inside the game's 1.8–2.6 km spawn range) it helps against staggered attacks (docs/FINDINGS.md section 24). The split screen itself stays off by default. Swarm Lab ablation options set it to 0, so earlier experiments reproduce.

### Fixed
- D-pad squad commands did nothing with the Logitech Dual Action in Firefox, and D-pad up/down tilted the head-look view. Firefox reports this controller (id `046d-c216-…`) as a standard gamepad but maps it incompletely. The game now detects it, warns in the device line, the Controls screen and the HUD, and uses a fallback profile: D-pad up/down = attack/defend, head look up/down off, form up/recall on keys 3/4 or a button you assign. Saved bindings on the dead D-pad buttons fall back to the new defaults. Chrome/Chromium remain fully supported. New check: `scripts/devtest.sh squadDpad` (every controller layout, combat and Flight School with a wing).
- CodeQL findings: the `?devtest=` URL option runs only exported test functions, `?counterfactuals=` loads only a plain `.json` file name from `.smoke/cf/`, and `?views=` accepts only known view names; the Swarm Lab escapes condition names inserted as HTML. The analysis scripts close every file they open (`read_json()`/`read_text()` helpers), `split_timing.py` binds its loop variables explicitly, and an unused import, an unused variable and a redundant canvas write are gone. Outputs unchanged.
- docs/FINDINGS.md section 24 and RESEARCH_NOTES: the Swarm Lab `swarmRange` values 2200 and 2600 were described as the game's spawn distances. The swarm's distance from the pilot is about `swarmRange` + 800 m, so they are 3.0–3.5 km, beyond the game's 1.8–2.6 km, and the lab default (2.3–2.45 km) is inside it. Tables relabelled with true distances; conclusions corrected.

## 2026-11-28

### Added
- Optional fourth band for the value-of-drones split rule: with `CONFIG.droneValue.breaks = [6.5, 20.5, 36.5]` (Swarm Lab `valueBands` = 4), the wing splits only for groups arriving within 2 s of the first (`narrowOverlap`) when λ is between threat-aware and the single screen. Off by default: its advantage at λ = 30 did not replicate on a third seed set (docs/FINDINGS.md section 21). `analysis/split_timing.py breaks` computes the break-even points.
- Swarm Lab options `splitFilter` (switch the threat-aware split's size, horizon and overlap filters on or off), `splitHorizon` and `splitOverlap` (split only for groups due within H s, or arriving within W s of the first). Used to show that the threat-aware rule saves drones by timing, not by group size, and that the overlap window works as a single price knob (docs/FINDINGS.md section 21); `analysis/split_timing.py`.
- Swarm Lab trial rows now include the wing's mean order parameters (polarization, milling, dispersion, nearest-neighbour distance). Swarm-size scaling map, 0–24 drones against 8–48 locusts (docs/FINDINGS.md section 22); `analysis/swarm_scaling.py`.
- Serious version of the introductory blog post (`blog-posts/serious-version-introductory-post.md`).
- README section "Deploying with Apache (or any web server)": which files to copy, why HTTPS is needed for gamepads, optional MIME-type and caching settings, and what changes on a new site address.
- Counterfactual study replays: `scripts/counterfactuals.sh` re-simulates each trial in study bundles with the participant's wing orders removed, or with every order held 5 s, keeping their recorded flying. `analysis/human_trust.py` turns the results into a per-participant trust record and suggested hold policy. Validated in the Swarm Lab (`?openLoop=1`), which showed the replays favour what actually happened by about 12–16 J unless corrected (docs/FINDINGS.md section 20).
- Pooled trust calibration (docs/FINDINGS.md section 19): with 400 engagements per operator, a trust record that replays each engagement with all of an operator's overrides ignored or shortened picks a near-optimal hold policy; `analysis/trust_pooled.py`.
- Swarm Lab options `seedStride` (use seeds spread far apart instead of consecutive ones) and `seedOrder=reverse` (run seeds in reverse order), and `analysis/seed_heterogeneity.py`, used to check that independent seed sets agree within chance (docs/FINDINGS.md section 18).
- Trust calibration by counterfactual replay: the Swarm Lab can replay every operator override with the override ignored, held 5 s or held 20 s (`?branchOverrides=1`), to measure what each one was worth. `analysis/trust_calibration.py` builds a per-operator trust record and tests the resulting policy on new engagements (docs/FINDINGS.md section 17). `scripts/check.sh` now verifies that these replays reproduce the original run.
- Adaptive override hold (`CONFIG.holdAdapt`, off by default; Swarm Lab parameter `adaptiveHold`): the time an operator's order overrides the adaptive wing shrinks or grows depending on whether the operator re-issues orders the automation reverted. Tested against fixed holds, it did not do better (docs/FINDINGS.md section 16), so it stays off. `analysis/adaptive_hold.py` compares the two.

- Order-switching experiment: drones can take time to re-task after an order change (`CONFIG.retask.delay`), the adaptive wing can start screening earlier to compensate (`CONFIG.retask.leadSpeed`), and the override hold time is now a setting (`CONFIG.retask.overrideHold`, still 20 s). All are off or unchanged by default. Swarm Lab parameters `retaskDelay`, `retaskLead`, `overrideHold`, `overrideOperator` (simulated panicky, erratic or anticipatory operators who override the adaptive wing) and `swarmDelay` (a swarm that arrives later in the fight). `analysis/order_switching.py` analyses the results (docs/FINDINGS.md section 15).
- Study protocol `revealed-drone-value`: six swarm attacks of different shapes, each flown twice. Before each trial you choose how the adaptive wing screens you (cover every group, cover the big groups arriving together, or one screen), shown with the expected damage to you and drones lost for that attack. `analysis/revealed_lambda.py` infers from the choices how much each participant values a drone, compares it with the value they state, and can simulate operators to check the method (docs/FINDINGS.md section 14).
- Swarm waves in the game can come from several directions, with uneven groups or staggered arrivals (`run.swarm`). Study trials can end when the attack is cleared (`run.endAfterWave`).
- Value-of-drones split rule (`Squad.screenSplitRule = 'value'`, Swarm Lab parameter `droneValue`): you state how many pilot damage points one drone is worth (λ), and the wing uses the screen that minimizes expected pilot damage + λ × drones lost (urgency split below λ = 6.5, threat-aware up to 21, otherwise a single screen). A per-group pricing rule was tested and did not do better; it stays available for comparison (`droneValueThreshold`, `splitCommit`). Results in docs/FINDINGS.md section 13; the split stays off by default.
- Study mode asks after each trial how much damage to your own ship you would accept to keep one drone from being destroyed. The answer is saved as `droneValue` in the study bundle and summarized by `analysis/analyze_study.py`.
- `analysis/value_of_drones.py` analyses price-per-drone trade-offs from Swarm Lab per-trial data (`LAB_TRIALS=file scripts/lab.sh …`). New lab options: `seedBase` (a different seed set for out-of-sample runs), `swarmSideShare` (one smaller side group) and `splitMinN` (split only for groups of at least N locusts).
- Threat-aware split rule for the screen (`Squad.screenSplitRule = 'threat'`): groups are weighed by urgency (size ÷ time to arrival), each disk gets at least 3 drones, and the split skips small groups and later waves. Swarm Lab parameters `splitRule` (0 single, 1 always split, 2 gate 4, 3 threat-aware, 4 urgency allocation only) and `swarmMainShare` (uneven group sizes). Results in docs/FINDINGS.md section 12; the split stays off by default.
- Swarm Lab paired comparisons now include the difference in drones lost.
- Seeds you can reuse: the mission debrief shows the run's seed, settings and simulation version; **Fly this scenario again (same seed)** in the pause and game-over menus; **Next mission seed** in the main menu.
- Simulation version fingerprint (`sim-…-cfg-…`, a hash of the simulation code and settings) recorded in replays, telemetry, study bundles and Swarm Lab results. Loading a replay from a different version shows a warning, and the study analysis script warns about mixed versions.
- Telemetry exports now include the run's seed and full settings, so a telemetry file alone is enough to set the scenario up again.
- Gated split screen (`Squad.screenSplitMin`, Swarm Lab parameter `splitGate`): the wing splits its screen across attack directions only if every disk would get at least N drones. Tested and documented (docs/FINDINGS.md section 11); the split stays off by default.
- Ship-to-ship collisions: ships now collide instead of passing through each other, with damage that grows with closing speed (same rule as asteroids). Locusts still detonate by proximity.
- Drone safety layer: every drone keeps a 40 m bubble around the pilot (a control barrier function), looks 2 s ahead and dodges sideways if its path would enter the bubble, and holds fire when the pilot is near its line of fire. It applies in every order and mode. Drone collisions with the pilot fell from 22–35% of fights to none, with no measurable cost.
- Near misses, safety dodges and collisions are shown in the debrief and recorded in telemetry, study results (`wingNearMisses`, `wingContacts`) and Swarm Lab results; new Swarm Lab parameters `safety`, `safetyRadius`, `holdFire` and `shipCollisions`.
- Fictional backstory: the Secret Lab™, Our Heroine and the Locust Syndicate, set in the Clausewitz Belt, with a pointer to the *...for Supervillains* book series. The start screen shows a one-line teaser; the full story is under **Mission briefing** in the main menu and in the README.

### Changed
- docs/FINDINGS.md section 17: updated with the larger experiment. Holding purposeful operators' orders for 20 s improves pilot survival, so ignoring the operator is not as safe as the smaller experiment suggested.
- docs/FINDINGS.md sections 17 and 18: the disagreement between seed sets turned out to be sampling noise, not a problem with the seeds. The anticipatory operator's effect without a re-tasking delay is revised to roughly neutral.
- docs/FINDINGS.md section 15: withdrew the claim that the anticipatory operator was harmful without a re-tasking delay; it did not replicate on independent seeds (section 17). The other main results of section 15 replicated.
- docs/FINDINGS.md section 15: corrected why a panicky operator does better with a 20 s hold. Short holds cancel "cover me" before the drones finish carrying it out; repeated back-and-forth switching was not the cause.
- "Restart" and "Relaunch" are now labelled "(new scenario)" to distinguish them from flying the same scenario again. Watching replays no longer shifts which seed the next fresh mission gets.
- Renamed the game from "Starfighter" to *Swarm Wars II: Attack of the Drones* (there was never a Swarm Wars I). Saved bindings, settings and data files keep working: internal storage keys and file prefixes still use the old name.
- Gender-neutral language throughout the game, code comments and documentation: "manned" and "unmanned" are now "crewed" and "uncrewed" (for example "crewed raiders", "uncrewed drones", "crewed–uncrewed teaming"), and "wingman commands" is now "wing commands".
- Controls are now named the way the connected controller labels them. With a Logitech Dual Action you see "button 8" and "D-pad ← (the cross-shaped pad, upper left)" instead of Xbox names such as "RT". This applies in Flight School, the HUD hints, the main-menu controls reference and the calibration screen, and it follows any remapping.
- The calibration screen's live button readout shows the numbers printed on the controller instead of the browser's internal indices.
- The README controls table now leads with the Logitech Dual Action and explains where each numbered button and the D-pad are; Xbox names are in their own column.

### Fixed
- Replays of runs that ended with your ship destroyed always reported "REPLAY DIVERGED" although they were deterministic. The final state was recorded part-way through the last simulation step. It is now recorded at the end of that step, where the replay checks it.
- Flight School warned "Leaving combat area" while you flew the ring course. The combat-area check (5 km around the combat map's centre) applied in Flight School, whose start point is already 4.1 km from that centre, and rings were laid out straight ahead of wherever you were pointing. Each scenario now has its own play area: Flight School warns about leaving the *training area* (5 km around its start point), 1 km before it returns you. The ring course is laid out to fit inside it, turning back toward the centre when needed (the lesson tells you to turn around).
- The game could appear out of date after an update because the browser reused cached copies of the code. `scripts/serve.sh` now runs a small server (`scripts/serve.py`) that disables caching, and the main menu shows the simulation version so you can tell what a tab is running.
- Watching a Swarm Lab trial in 3D ignored most newer lab parameters (multi-axis attacks, split screen, safety settings and others), so the wrong scenario was shown. The spectate view now applies every lab parameter in the link.
- The replay hint said T/Y switch the camera; the keys are R/T.

## 2026-11-27

### Added

**Game**
- Cockpit starfighter flown from inside the cockpit in a 3D environment, with a canopy, three instrument screens and a full HUD.
- Rigid-body Newtonian flight model in SI units with a linear flight computer (rate and velocity P-control, G limiter), and a flight-assist-off mode for Newtonian drift.
- Human pilot G tolerance: strain builds above tolerance, causing greyout, G-LOC (4 s blackout) and redout. The player is limited to 9 g.
- Joystick and gamepad input with per-device bindings: generic flight stick or HOTAS, Ace Combat-style twin-stick for standard gamepads, and the raw Logitech Dual Action layout (Firefox). Keyboard and mouse also work.
- Flight School: 10 short lessons with measurable goals and no one shooting at you, covering throttle, pitch, roll, rudder, rings, flight assist, guns, missiles, commanding drones and G-force.
- Combat waves on three difficulty levels (Trainee, Normal, Ace) against crewed raiders, with homing missiles that use proportional navigation.
- Locust swarms: kamikaze enemies that flock as boids and home with proportional navigation, arriving every third wave.
- Afterburner engages when throttle-up is held at 100%.
- Cockpit voice warnings and drone radio acknowledgements (Web Speech API), with a settings toggle.
- Control-loop scope (F3), swarm order-parameter charts and a tactical map showing drone assignments and radio links.
- Mission debrief with summary, operator workload metrics and telemetry timelines.
- Click-to-start splash screen so sound works (browsers ignore gamepad presses for this).
- Adaptive quality: bloom turns off, then resolution drops, after sustained frame rates below 40 fps.

**Drone wing (optional, off by default)**
- Player-commanded wing of 4, 8 or 12 uncrewed 20 g drones with orders attack, defend, screen, form up and recall, and four formations.
- Screen order: drones form a disk on the threat axis between the pilot and the threat.
- Levels of automation: manual, consent, veto and adaptive.
- Radio (C2) model: versioned orders, per-drone beliefs, range, latency, loss, mesh relay and heartbeat.
- Turreted, proximity-fused flak for drones, on by default because it raised wins against swarms from 10–25% to 80–95%.
- Split screen (optional): one disk per attack direction, with drones shared in proportion to each group's size.
- Two-stage screen schedule (optional): deploy long, then contract to a hold range.

**Research tools**
- Telemetry at 10 Hz, exported as JSON (F9).
- Deterministic replays verified by a state hash, with chase, orbit, tactical and cockpit cameras, plus export and load.
- Counterfactual branching: take control at any moment of a replay; the branch is itself a deterministic recording.
- Swarm Lab: headless Monte Carlo trials, parameter sweeps with confidence bands, and paired statistics (McNemar exact tests, paired t-intervals, Wilson intervals).
- Any Swarm Lab trial can be watched in 3D, verified identical to the headless run.
- Swarm Lab scenarios for attacks from several directions (`swarmAxes`, `swarmSpread`, `swarmStagger`), screen geometry parameters (`screenRange`, `screenSpacing`, `screenHold`, `screenContractAfter`, `screenSplit`), and `set=key:value` to hold parameters fixed across a sweep.
- Simulated operator (lognormal response latency, approval probability) for testing consent and veto.
- Collective-motion metrics: polarization, milling, dispersion and nearest-neighbour distance.
- Study mode for human participants: a 2×2 autonomy × comms protocol and a 4-level automation protocol, Williams Latin square counterbalancing, NASA-TLX after each trial, and one JSON bundle per participant including replays.
- Objective workload measures from recorded stick inputs: RMS, time deflected and reversals per minute.
- `analysis/analyze_study.py` for study bundles (standard library only).
- `docs/RESEARCH_NOTES.md` (models, equations, methods, results, limitations) and `docs/FINDINGS.md` (readable summary of results).

**Testing**
- Unit tests, headless smoke boot, scripted gameplay tests (including an autopilot student that flies every Flight School lesson), and `scripts/check.sh`, which runs the full suite and gates commits.

### Changed
- Common random numbers: each agent and subsystem now has its own random stream, so experiments are properly paired. This removed a spurious "radio effect" in earlier results, which were corrected.
- The adaptive policy now screens against swarms instead of defending, which cut pilot losses against swarms from 85% to 45% (before flak).
- AI pilots limit their stick input to stay within human G tolerance, which cut AI blackouts from about 32 per 180 s to about 0.
- AI gun lead uses each shooter's own projectile speed.
- Default screen range raised from 220 m to 500 m after a geometry sweep: pilot damage against swarms fell from 114 to 2.
- Flight assist toggle moved to R3 (button 12 on the Dual Action).
- Menus are compact and scroll safely on small screens.

### Fixed
- Flight School crashed when recording a lesson (missing throttle setter on the replay wrapper).
- The G-force lesson was impossible to pass because the trainee tolerance exceeded what the airframe can pull.
- A syntax error that broke the Swarm Lab and unit-test pages (a comment swallowed an `else` branch).
- Spectated lab trials diverged from headless runs until the bolt pool was reset between trials.
- The Swarm Lab silently ignored new sweep parameters it didn't list; its menu is now built from the parameter table.
- Study questionnaire: the submit button moved below the scales, and gamepad confirm no longer submits form screens by accident.
