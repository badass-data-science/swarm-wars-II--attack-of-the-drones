# AGENTS.md: guide for AI agents and contributors

## What this is
*Swarm Wars II: Attack of the Drones* (formerly "Starfighter") is a cockpit starfighter game that doubles as a
**human–swarm interaction research testbed**, written in Python on the scientific stack (NumPy, SciPy, pandas)
with a Panda3D window. The owner is a systems scientist, so favor physically meaningful models, linear
approximations, measurable quantities, SI units, reproducibility and telemetry over arcade hacks.

Until 2026-12-12 the game was JavaScript in the browser. The Python port was held bit-identical to it, verified
against it, and replaced it; the JavaScript is in the git history (last commit with it: 3dd4889). Every finding
in docs/ was produced by the browser version and reproduces in Python (`lab/queries/`, `scripts/reproduce.py`).
Module docstrings still say which JavaScript file each module was ported from, and comments explain arithmetic
kept in the JavaScript's order; keep both, they explain why the code looks as it does.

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
The browser recorded what its simulation produced, and the Python port must reproduce it exactly:
`trace.json.gz` (every simulation module on recorded inputs; `tests/test_equivalence.py`), `runs.json.gz`
(game runs, study sessions, fly-again and a branch, with the pilot's input per tick; `tests/test_game.py`) and
`lab.json.gz` (the Swarm Lab on 65 designs; `tests/test_lab_golden.py`). They pin the simulation the findings
came from (`JS_FINAL` in `research/version.py`), so a change that alters any result fails them.
- New models come in **off by default** (an option or SWEEPABLE key), so the golden outputs still hold; test the
  new model with its own unit tests and with the lab.
- Adopting a model as the default, or any other change meant to alter default results, needs the golden files
  re-baselined from the Python port. There is no tool for that yet (the files were recorded by the browser): it
  means regenerating each file's expected outputs from the Python port on the same recorded inputs, after the
  change has been validated statistically with the lab (see "Validating behaviour changes"). Say so in the
  commit, the CHANGELOG and docs/RESEARCH_NOTES.md, and expect results from before to need the old commit.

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
core/                vec (Three.js vector/quaternion formulas), jsmath (V8's math), jsnum, seeded Rng, Events,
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
  stochastic components on their own stream so experiments stay paired). Cosmetic effects may use `random`.
- **Math.** Never use `math.sin`, `cos`, `atan2`, `acos`, `exp`, `log` or `hypot` in simulation code: use
  `swarmwars.core.jsmath` (correctly rounded via gmpy2/MPFR, except `atan2`, which repeats LLVM libc's algorithm,
  as the browser's V8 did; glibc matches neither). Keep arithmetic in the order it is written: the golden
  outputs compare doubles bit for bit.
- **Use the scientific stack (NumPy, SciPy, pandas) wherever it can be exact.** In simulation code NumPy is
  allowed for elementwise `+ − × ÷`, `sqrt` and comparisons in the code's operation order (see
  `core/obstacles.py`); never for transcendental functions (use `jsmath`) or reductions such as `np.sum`
  (different summation order). Analysis of results goes in `swarmwars/analysis.py` (pandas, SciPy); the lab's own
  statistics stay byte-identical to the golden outputs.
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
  (core: gmpy2, NumPy; extras: `analysis`, `frontend`, `notebook`).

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
  `analysis/statkit.py`, not the `statistics` module or hand-written sums; vectorize grids, permutations and
  bootstraps with arrays. Keep each script's published method (its critical values, its seeded
  `random.Random` draws, in the same order): the reports in docs/FINDINGS.md and docs/RESEARCH_NOTES.md must
  still reproduce. `statkit.mean` is exactly rounded, so a printed mean does not depend on summation order.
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
so it can be rerun from a fresh clone (`scripts/reproduce.py`). `scripts/bisect_lab.sh` still runs the browser
lab of old commits (in temporary worktrees, with Chromium) to find where a batch from the browser era stopped
reproducing.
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
