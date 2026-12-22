# AGENTS.md: guide for AI agents and contributors

## What this is
*Swarm Wars II: Attack of the Drones* (formerly "Starfighter") is a cockpit starfighter game that doubles as a
**human–swarm interaction research testbed**, written in Python on the scientific stack (NumPy, SciPy, pandas)
with a Panda3D window. The owner is a systems scientist, so favor physically meaningful models, linear
approximations, measurable quantities, SI units, reproducibility and telemetry over arcade hacks.

Until 2026-12-12 the game was JavaScript in the browser. The Python port was held bit-identical to it, verified
against it, and replaced it; the JavaScript is in the git history (last commit with it: 3dd4889). Every finding
in docs/ was produced by the browser version and reproduced exactly in Python (`lab/queries/`,
`scripts/reproduce.py`) up to commit a3de28c. On 2026-12-16 the simulation moved to NumPy's math and random
numbers and the lab's statistics to NumPy and SciPy: the same seed now plays a different battle, so the
findings reproduce statistically, not trial for trial (docs/RESEARCH_NOTES.md, Numerics). Module docstrings
still say which JavaScript file each module was ported from, and comments explain arithmetic kept in the
JavaScript's order; keep both, they explain why the code looks as it does.

## Run / test
- **`scripts/check.sh`: run the full suite before committing.** It runs the Python tests (unit tests, the
  golden equivalence tests, the gameplay checks, study sessions of every protocol, the lab's harness identities,
  the front end's controls), the command-line tools and, with a display, an offscreen render. Gate commits on its
  exit code, as in `if scripts/check.sh > .smoke/check.log 2>&1; then git commit …; fi`. Never pipe it through
  `tail` (that masks failures).
- `scripts/test_py.sh [-k NAME]`: the Python tests alone (`tests/`). Needs the package's `analysis` and
  `frontend` extras (`pip install -e ".[all]"`); without them in `python3`, runs through uv.
- **CI** (`.github/workflows/ci.yml`) runs the Python tests, then `scripts/check.sh`, on every push to `main` and
  every pull request. Keep it green.
- **Lint** (`.github/workflows/lint.yml`): `uvx ruff@0.8.4 format --check .`, `uvx ruff@0.8.4 check .` and
  `uvx mypy@1.13.0` must pass. Ruff (`ruff.toml`): Black-compatible layout at 110 columns, PEP 8 (pycodestyle,
  naming), import order, pyupgrade, bugbear and pydocstyle (PEP 257). mypy (`mypy.ini`): every function fully
  annotated (`disallow_untyped_defs`).
- **CodeQL** (`.github/workflows/codeql.yml`) scans the Python and the workflows.
- `scripts/play_py.sh`: the game in a window (`--help` for every option). Check rendering headless with
  `scripts/play_py.sh --offscreen --presim 30 --screenshot .smoke/py.png`.
- `scripts/lab_py.sh "<query>"`: headless Swarm Lab experiment with paired statistics. `sweepParam` /
  `sweepValues` sweep any `SWEEPABLE` key, and `set=key:value,…` holds others fixed in every cell. `--out DIR`
  writes labresult, labpaired and labtrials JSON; `--watch` prints a command per condition that spectates its
  first seed in 3D. The page is the notebook `notebooks/swarm_lab.ipynb` (`scripts/lab_notebook.sh`;
  commit it without outputs).
- `scripts/analyze.sh NAME …`: an analysis script under `analysis/` with the scientific stack.
- `scripts/counterfactuals.py bundle.json …`: open-loop re-simulations of study trials (`analysis/human_trust.py`).
- Headless outputs go in `.smoke/` (git-ignored).

## Golden outputs (tests/golden/)
The golden files pin what the simulation produces on fixed inputs: `trace.json.gz` (every simulation module;
`tests/test_equivalence.py`), `runs.json.gz` (game runs flown live from a pilot's logged input, their replays,
study sessions, fly-again and a branch; `tests/test_game.py`) and `lab.json.gz` (the Swarm Lab on 65 designs;
`tests/test_lab_golden.py`). The inputs were recorded by the browser; since 2026-12-16 the outputs are the
Python simulation's own, made by `scripts/rebaseline.py` (they carry `CANON` in `research/version.py`). Numbers
are compared to a relative tolerance (`tests/canon.py`: 1e-12 for single functions, 1e-6 for runs); strings,
events and outcomes must be equal. NumPy's AVX-512 code for `exp`, `log`, `atan2`, `acos` … differs from its
AVX2/SSE code in the last bit, and a long fight amplifies that past 1e-6, so the tests and `rebaseline.py`
switch the AVX-512 code off (`tests/__init__.py` sets `NPY_DISABLE_CPU_FEATURES` before NumPy loads): every
x86 machine then computes the golden outputs alike. Import the `tests` package before NumPy in any script
that checks them. A change that alters any result fails them.
- New models come in **off by default** (an option or SWEEPABLE key), so the golden outputs still hold; test the
  new model with its own unit tests and with the lab.
- Adopting a model as the default, or any other change meant to alter default results, needs the golden files
  regenerated: `scripts/rebaseline.py` (all three, or `trace`, `runs`, `lab`), after the change has been
  validated statistically with the lab (see "Validating behaviour changes"). Say so in the commit, the
  CHANGELOG and docs/RESEARCH_NOTES.md, and expect results from before to need the old commit.

## Packaging
The repository is the `swarmwars` distribution (pip and PyPI): `pyproject.toml` at the root (version from
`swarmwars.__version__`, extras `analysis`, `frontend`, `notebook`, `all`; console scripts `swarmwars-play` and
`swarmwars-lab`), the package in `src/swarmwars/`, tests in `tests/`. Scripts in `scripts/` run the checkout's
`src/` (through uv when `python3` lacks the dependencies). A new runtime dependency goes in `pyproject.toml`, in
the extra that needs it; keep the core (`dependencies`) to what the simulation and lab need. Code that writes
files takes its directory from `swarmwars/paths.py` (a checkout's `.smoke/`, otherwise the XDG directories),
never from `__file__`, since an installed package sits in site-packages. Bump `__version__` for a release;
CI's package job builds the sdist and wheel and runs `swarmwars-lab` from the wheel in a clean environment.

## Architecture (src/swarmwars/)
```
config.py            all tunables (SI). make_flight_params() turns intuitive specs into forces/torques
core/                vec (Three.js vector/quaternion formulas), npmath (scalar math through NumPy), jsnum (number
                     formatting), seeded Rng (NumPy PCG64), Events,
                     World (ships, obstacles, projectiles), units
flight/flight_model  rigid body + flight computer (rate P-control, velocity P-control, G-limit)
flight/pilot         human G-tolerance (strain integrator, greyout, G-LOC, redout)
entities/ship        body (flight, health, weapons, optional pilot) + controller
entities/player_controller, targeting
ai/steering          "fly toward point" → stick controls; obstacle avoidance
ai/fighter_ai        dogfight state machine (attack / breakoff / evade)
combat/              weapons (lasers, missiles, flak), projectiles (swept-sphere collision), ballistics, guidance (PN)
swarm/squad          player's drone wing: intent vs per-drone belief, autonomy, formations, assignment, split screen
swarm/comms          C2 radio: range, latency, loss, mesh relay, heartbeat (deterministic)
swarm/drone_controller drone brain: formation PD control + boids separation; combat via FighterAI; safety layer
swarm/flock          enemy locust boids + PN terminal guidance (kamikaze)
swarm/metrics        collective-motion order parameters (polarization, milling, dispersion, NND)
game/game            orchestrator: fixed-step loop, pilot actions, runs, replays, branches, studies, spectating
game/waves           combat scenario (difficulty-aware)
game/flight_school   tutorial scenario (lessons with measurable completion checks)
game/factory         create_raider / create_drone / create_locust (shared by game + lab)
research/telemetry   10 Hz snapshots + events → JSON
research/replay      recordings (controls + actions per tick), state hash for determinism
research/study       human-subjects protocols (2x2 autonomy×comms, 4-level LOA, revealed drone value): Williams
                     Latin square, NASA-TLX, per-trial replays → JSON bundle
research/experiment  headless trials + SimOperator (consent/veto) + SWEEPABLE params + stats (Wilson CI)
research/version     simulation version fingerprint
lab.py, lab_ui.py    the Swarm Lab (command line and notebook)
paths.py             where files are written: a checkout's .smoke/, or the XDG directories when installed
analysis.py, plots.py results as pandas DataFrames with SciPy statistics; journal figures (matplotlib)
frontend/            the Panda3D window: app (scene, loop), hud (2D head-up display), cockpit (3D cockpit,
                     lights, stick) and displays (its SYSTEMS / TARGET / RADAR screens), controls (devices,
                     bindings), labels, menus, debrief, systems (map, scopes, 2D canvas), sounds, audio,
                     voice, cues, story, coords
```

## Key conventions
- **Coordinates.** Ship forward is local −Z, up +Y, right +X. SI units. The front end converts to Panda3D's
  axes only in `frontend/coords.py`.
- **Controls struct** (every ship): `pitch` (+ = nose up), `yaw` (+ = nose right), `roll` (+ = right),
  `throttle` 0..1, `boost`, `fire_primary`, `fire_secondary`. Controllers implement `update(ship, dt) → Controls`.
  They may also implement `on_damaged`.
- **Pilot actions.** Every discrete pilot action that affects the simulation must go through `Game.act(type)` so
  it is recorded and replayed. The front end reads simulation state and feeds input only through `Game.input` and
  `Game.act`; keep gameplay logic out of it.
- **Determinism.** The simulation advances only in `Game.sim_step(1/60)`. All gameplay randomness uses `world.rng`
  (spawns/waves) or a keyed stream `world.stream(key)` per agent/subsystem (common random numbers — keep new
  stochastic components on their own stream so experiments stay paired). Both are `core/rng.py` (NumPy's PCG64;
  keyed streams seeded by `SeedSequence` from the world seed and the key). Cosmetic effects may use an unseeded
  `np.random.default_rng()`. A seed reproduces a run exactly on the same machine; on a CPU with AVX-512 and one without,
  NumPy's functions differ in the last bit, which a long fight amplifies (`NPY_DISABLE_CPU_FEATURES`, as in
  `tests/__init__.py`, makes them agree).
- **Math.** Use NumPy and SciPy, not Python's `math`, `random`, `statistics`, `decimal` or `fractions`. In
  simulation code, scalar math goes through `swarmwars.core.npmath` (NumPy's ufuncs returning Python floats, with
  JavaScript's out-of-domain results: `log(0)` = −inf, `acos(2)` = NaN; `floor`/`ceil`/`trunc` return ints). Its
  constants are `npmath.PI`, `INF`, `NAN`; `npmath.count`, `int_sum`, `total` and `mean` replace the built-in
  `sum()` and hand-written sums and means on lists. Critical values come from SciPy (`stats.t.ppf`, `stats.norm.ppf`),
  never typed-in constants.
- **No matrix products in simulation code** (`@`, `np.dot`): OpenBLAS picks its code by CPU and the last bit
  differs. Use `np.einsum`, which stays in NumPy.
- **Use the scientific stack (NumPy, SciPy, pandas).** Vectorize where the work is on arrays (see
  `core/obstacles.py`); on single numbers and 3-vectors call `npmath` (NumPy's float64 scalars are slower than
  Python floats in arithmetic, and `npmath` converts back). The lab's statistics (`research/experiment.py`: mean,
  SD, Wilson interval, t critical values, exact McNemar) are NumPy and SciPy; analysis of results goes in
  `swarmwars/analysis.py` (pandas, SciPy).
- **Events** (`world.events`): `laserFired`, `boltHit`, `shipDamaged`, `shipDestroyed`, `missileFired`,
  `missileLocked`, `pilotGLOC`, and so on. Telemetry subscribes to everything (`'*'`).
- **Rendering.** The world renders with the main camera, then the cockpit scene renders on top after a depth
  clear, then bloom. Head look, G-lag and shake rotate both cameras identically.
- **Input.** Read controllers only in `frontend/controls.py` (`DeviceInput`). Add new actions to its tables (the
  Dual Action, gamepad and flight-stick defaults plus `KEYBOARD`).
- **Control names in text.** Never hard-code "RT", "A", "D-pad" etc. in player-facing text. Use
  `DeviceInput.label` / `binding_label` (`frontend/labels.py`), which name the bound control as printed on the
  connected device (the owner uses a Logitech Dual Action, whose buttons are numbered 1–12).
- **Control conventions** follow flight-sim and console fighter norms. See the README table. Do not invert
  defaults.
- **Physics.** Keep it linear where possible. Document any new nonlinear term and make it optional.
- Python names are snake_case; CONFIG keys stay camelCase. Type-hinted. Dependencies: `pyproject.toml`
  (core: NumPy, SciPy; extras: `analysis`, `frontend`, `notebook`).

## Readability conventions
- **Python** (everywhere): a PEP 257 docstring on every module, class and function: a one-line summary in
  the imperative mood ("Return …", "Print …"), then what an auditor needs: units, allowed values, which file
  or published method a result comes from. `__init__` docstrings name what the arguments mean. Comments
  explain *why* (arithmetic kept in the browser's order for bit-identity, a published method kept for
  reproducibility).
- **Analysis scripts** (`analysis/`): every function has a docstring saying what it returns or prints;
  one statement per line. Shared loading and paired-comparison helpers live in `analysis/labdata.py`
  (`read_json`, `load_by_sweep`, `J`, `fmt_ci`, `compare`, …); use them rather than local copies.
  Long reports are split into one function per section.
- **Analysis numerics** use the scientific stack (NumPy, SciPy, pandas; run with `scripts/analyze.sh NAME …`
  or a `python3` that has the `analysis` extra). Means, SDs, intervals, sign tests and fits come from
  `analysis/statkit.py`, not the `statistics` module, hand-written sums or the built-in `sum()` (`count` for
  how many, `total` for a sum); vectorize grids, permutations and bootstraps with arrays, drawn from a seeded
  `np.random.default_rng(seed)`. Critical values are SciPy's quantiles (`statkit.Z975` for a normal interval,
  `t975(n)` for t, `stats.*.ppf` for others), not rounded constants or tables. Keep each script's published
  method (normal or t interval, its seed): since 2026-12-16 the reports reproduce the published ones to their
  statistical precision (bootstrap intervals come from NumPy's draws, sums are NumPy's, critical values exact
  since 2026-12-18), not digit for digit.
- **Simulation files** (`SIM_FILES` in `research/version.py`): the fingerprint hashes their source text,
  comments included, so a comment-only edit still changes it. Bundle readability edits there with a real
  simulation change rather than making them on their own.
- **Proving a cleanup changed nothing:** compare syntax trees before and after (`ast`, ignoring positions and
  docstrings), or compare outputs byte for byte (analysis reports, Swarm Lab labtrials/labresult/labpaired, the
  golden tests).
- **Figures** come from `swarmwars/plots.py` (matplotlib), made for journal print: column widths
  (`SINGLE`/`DOUBLE`), `plots.save` with embedded TrueType fonts and 600 dpi rasters. New figures go there,
  drawn from the trials frame; keep the realtime HUD, map and scopes on the front end's NumPy canvas.

## Research docs
`docs/RESEARCH_NOTES.md` is the white-paper source of truth for models and results.
When you change a model or parameter, update its equations and table there.
Each lab batch a finding rests on gets a job file in `lab/queries/` (lab/queries/README.md: format, reports),
so it can be rerun from a fresh clone (`scripts/reproduce.py run`). Browser-era batches reproduce
statistically under NumPy's numerics: `run` compares each condition's rates, means and paired effects with the
saved data (`swarmwars/batchcompare.py`; `scripts/compare_batches.py` for directories), and `--rows` compares
row for row, for data written by the same numerics; `collect` lays a rerun's files out for the analysis
scripts. A job that only the NumPy era ran goes in its own job file (`het_forward.tsv`). `scripts/bisect_lab.sh`
applies to the browser era only: it runs the browser lab of commits up to 3dd4889 (in temporary worktrees, with
Node and Chromium) and compares row for row, to find where a batch stopped reproducing in the browser. When
`run` flags a batch, check `ERAS`, then rerun it at a3de28c (Python with the browser's numerics) before
reaching for it.
`analysis/analyze_study.py` consumes study bundles (pandas, SciPy).

## Automation levels
`Squad.autonomy` ∈ manual | consent | veto | adaptive. The adaptive policy is `Squad._recommend()`, and
`_automate()` turns recommendations into actions (execute, propose, or auto-execute after the veto window).
Operator responses go through `Squad.command()`: an order in the proposal's family approves it, and any other
order vetoes it.

## Swarm / drones
Every drone's controls pass through `DroneController._safety` (keep-out barrier around the leader, look-ahead
dodge, hold fire) after its mission logic. New drone behaviours must not bypass it; tune it via
`CONFIG["safety"]`. Drones are optional for gameplay (off by default). A drone is a `Ship` with team `'blue'`, no
pilot (uncrewed, so a much higher G limit) and a controller that takes squad orders. Squad commands
(`squadAttack`, `squadDefend`, `squadFormUp`, `squadRecall`) are bound to the D-pad and keys 1–4 and routed
through `Game.on_squad_command`.

The boids sums have two update orders, set in `CONFIG["boids"]` for the game and the lab (lab options
`flockSnapshot`, `wingSnapshot`, both at once `boidsSnapshot`):
- synchronous, the default since 2026-12-20: one start-of-tick snapshot, all the sums at once in NumPy
  (`flock.boids_terms`, `Squad.separation_terms`), independent of the ship order and faster for large swarms;
- sequential: each agent reads its neighbours as the ship loop has left them (the JavaScript's order).

Keep the two computing the same terms: `tests/test_swarm.py` checks them against each other on a frozen
state, and one golden lab case pins the sequential mode. Don't change `CONFIG` at runtime to switch them: the
fingerprint is cached. Use the lab options instead.

## Validating behaviour changes
Do not eyeball balance. Run `scripts/lab_py.sh` before and after an AI, physics or weapon change and compare
win rate, time-to-win and G-LOCs. A G-LOC count far above 0 for AI means the G limiter is broken.

## Gotchas
- `Waves.start()` reads `game.run["firstWave"]` (used by the LOA study protocol). `run["swarm"]` ({axes, stagger,
  mainShare, locusts}) shapes swarm waves, `run["endAfterWave"]` ends a run when that wave is cleared and
  `run["screenPolicy"]` fixes the wing's split policy (revealed drone-value protocol).
- **Panda3D and controllers.** Panda3D sees the Logitech Dual Action as a flight stick: buttons by raw index
  (printed 1–12), the D-pad as hat buttons. It learns an axis's position only from its first event, so axes are
  ignored until they move. `tests/test_frontend.py` drives fake controllers (the Dual Action and a standard
  gamepad); when adding a controller profile, add its layout there.
- **Ending a run mid-tick.** Call `Game._mark_end()` (`game_over` and `end_run` do). The replay end hash is taken
  at the end of that tick's `sim_step`, where replay verification checks it. Hashing inside an event handler
  made every replay of a run that ended in the pilot's death fail verification.
- The game was renamed from "Starfighter". The study bundle `kind: 'starfighter-study'` and export file prefixes
  keep the old name on purpose, so existing data files keep working. The title and story live in
  `frontend/story.py` (README carries the same story; keep them in step).
- **Play areas are per scenario.** `scenario.area` ({center, radius, label}) drives the out-of-bounds warning
  (`Game.bounds_status`). Flight School's training area is centred on its start point, not the origin; lay out
  courses with `FlightSchool._course_frame` so they stay inside it. If you add or change a lesson, teach the
  autopilot student in `tests/test_devtests.py` how to pass it.
- **Simulation version fingerprint.** `research/version.py` hashes the files in `SIM_FILES`. When you add a module
  that affects simulation outcomes, add it there; `tests/test_version.py` fails if a module in core/, flight/,
  entities/, ai/, combat/ or swarm/ is missing. Fresh missions take seeds from `Game._seed_cursor`; replays,
  fly-again and study trials don't advance it.
- Spectating reuses the game's `World`. Anything pooled in the World must be reset when a trial starts (see
  `Projectiles.clear`), or spectated trials diverge from the lab (`tests/test_devtests.py` checks spectate == lab).

## Git
Work on a branch; open a pull request when asked. Add an entry to `CHANGELOG.md` (newest date first; Added /
Changed / Fixed / Removed) for every user-visible change. Commit messages end with the Co-Authored-By trailer.
