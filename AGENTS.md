# AGENTS.md: guide for AI agents and contributors

## What this is
*Swarm Wars II: Attack of the Drones* (formerly "Starfighter") is a
browser-based cockpit starfighter game that doubles as a **human–swarm
interaction research testbed**. The owner is a systems scientist, so favor
physically meaningful models, linear approximations, measurable quantities,
SI units, reproducibility and telemetry over arcade hacks.

## Run / test
- **`scripts/check.sh`: run the full suite before committing**: unit tests,
  combat and school boots, replay determinism, the autopilot student, both
  study protocols, counterfactual branching, spectate == lab equivalence, and
  a Swarm Lab run. Gate commits on its exit code, as in
  `if scripts/check.sh > .smoke/check.log 2>&1; then git commit …; fi`.
  Never pipe it through `tail` (that masks failures).
- **CI** (`.github/workflows/ci.yml`) runs the unit tests, then `scripts/check.sh`,
  on every push to `main` and every pull request. Keep it green.
- **Lint** (`.github/workflows/lint.yml`): `uvx ruff@0.8.4 format --check .`,
  `uvx ruff@0.8.4 check .` and `uvx mypy@1.13.0` must pass for any Python change.
  Ruff (`ruff.toml`): Black-compatible layout at 110 columns, PEP 8 (pycodestyle,
  naming), import order, pyupgrade, bugbear and pydocstyle (PEP 257). mypy
  (`mypy.ini`): every function fully annotated (`disallow_untyped_defs`).
- **JavaScript lint** (same workflow): Biome (`npx @biomejs/biome@1.9.4 lint .`,
  bug rules only, `biome.jsonc`) and `scripts/typecheck.sh` (tsc --checkJs;
  fails on type errors not in `tests/tsc-baseline.txt`). The baseline is empty
  (2026-11-30), so any type error fails; keep it that way. Prefer JSDoc types and
  casts (comments) over code changes, and declare `window` hooks in `src/globals.d.ts`.
  Fixing baseline errors in simulation files changes the `SIM_VERSION`
  fingerprint, so do that deliberately, not as a drive-by.
- **CodeQL** (`.github/workflows/codeql.yml`) scans JS, Python and workflows.
- `scripts/serve.sh`: static server (no build step). ES modules plus an import map.
- `scripts/test.sh`: headless unit tests (`tests/tests.js`). **Keep these passing.**
- `scripts/smoke.sh [query] [outdir]`: headless boot. It prints the `?selftest` JSON
  (`errors` must be empty) and writes a screenshot to `.smoke/`. Snap Chromium
  cannot write to `/tmp`, so the output stays inside the repo (git-ignored).
- `scripts/devtest.sh <name>`: scripted gameplay tests in the real game
  (`tests/devtests.js`): `school`, `study`, `studyLOA`, `branch`,
  `spectateEquiv`, `seedRepeat`, `schoolBounds`, `studyRevealed` and `studyCounterfactual`. The `school` "autopilot student" flies every Flight School
  lesson through the real input layer. If you add or change a lesson, teach
  the student how to pass it.
- `scripts/lab.sh "<query>"`: headless Swarm Lab experiment with paired
  statistics. `sweepParam`/`sweepValues` sweep any `SWEEPABLE` key (the menu
  is built from it), and `set=key:value,…` holds others fixed in every cell. `lab/index.html` is the UI; its ▶ links spectate a trial in 3D
  (`index.html?spectate&…`).
- Headless WebGL (SwiftShader) is slow. Use `&presim=N` to fast-forward.

## Architecture (src/)
```
config.js            all tunables (SI). makeFlightParams() turns intuitive specs into forces/torques
core/                math, seeded Rng, Events bus, World (ships, obstacles, projectiles), units
flight/FlightModel   rigid body + flight computer (rate P-control, velocity P-control, G-limit)
flight/Pilot         human G-tolerance (strain integrator, greyout, G-LOC, redout)
entities/Ship        body (flight, health, weapons, optional pilot) + controller
entities/PlayerController, Targeting
ai/steering          "fly toward point" → stick controls; obstacle avoidance
ai/FighterAI         dogfight state machine (attack / breakoff / evade)
combat/              weapons, projectiles (swept-sphere collision), ballistics (lead)
game/Game            orchestrator: renderer, fixed-step loop, events→audio/HUD/fx, menus
game/Waves           combat scenario (difficulty-aware)
game/FlightSchool    tutorial scenario (lessons with measurable completion checks)
cockpit/             3D cockpit (separate scene/camera) + canvas instrument screens
hud/Hud              2D canvas HUD overlay
fx/, world/, audio/  cosmetic effects, environment/models, WebAudio synth
research/Telemetry   10 Hz snapshots + events → JSON
research/Replay      recordings (controls + actions per tick), state hash for determinism
research/Study       human-subjects protocols (PROTOCOLS: 2x2 autonomy×comms, 4-level LOA, revealed drone value): Williams Latin square, NASA-TLX, per-trial replays → JSON bundle
research/Experiment  headless trials + SimOperator (consent/veto) + SWEEPABLE params + stats (Wilson CI); UI in lab/, CLI scripts/lab.sh
swarm/Squad          player's drone wing: intent vs per-drone belief, autonomy, formations, assignment
swarm/Comms          C2 radio: range, latency, loss, mesh relay, heartbeat (deterministic)
swarm/DroneController drone brain: formation PD control + boids separation; combat via FighterAI
swarm/Flock          enemy locust boids + PN terminal guidance (kamikaze)
combat/guidance      proportional navigation
combat/Weapons       LaserCannons, MissileRack, FlakGun (turreted proximity-fused point defense)
swarm/metrics        collective-motion order parameters (polarization, milling, dispersion, NND)
game/factory         createRaider / createDrone / createLocust (shared by game + lab)
hud/SystemsViews     control-loop scope + tactical map
input/               Gamepad API + keyboard/mouse → actions; per-device bindings in localStorage
ui/Menus             DOM menus and the controls/calibration screen
```

## Key conventions
- **Coordinates.** Ship forward is local −Z, up +Y, right +X. SI units.
- **Controls struct** (every ship): `pitch` (+ = nose up), `yaw` (+ = nose right),
  `roll` (+ = right), `throttle` 0..1, `boost`, `firePrimary`, `fireSecondary`.
  Controllers implement `update(ship, dt) → controls`. They may also implement
  `onDamaged`.
- **Pilot actions.** Every discrete pilot action that affects the simulation
  must go through `Game._act(type)` so it is recorded and replayed. Run
  `scripts/smoke.sh "&wing=8&comms=degraded&presim=40&replaycheck"` after any
  sim change; `replayVerified` must be `true`.
- **Determinism.** The simulation advances only in `Game.simStep(1/60)`. All
  gameplay randomness uses `world.rng` (spawns/waves) or a keyed stream
  `world.stream(key)` per agent/subsystem (common random numbers — keep new
  stochastic components on their own stream so experiments stay paired). Cosmetic effects may use `Math.random`.
  Never put gameplay logic in `updateVisuals`.
- **Events** (`world.events`): `laserFired`, `boltHit`, `shipDamaged`,
  `shipDestroyed`, `missileFired`, `missileLocked`, `pilotGLOC`, and so on.
  Telemetry subscribes to everything (`'*'`).
- **Rendering.** The world renders with the main camera, then the cockpit
  scene renders on top after a depth clear (`RenderPass.clearDepth`), then
  bloom. Head look, G-lag and shake rotate both cameras identically.
- **Input.** Never read `navigator.getGamepads()` outside `InputManager`.
  Add new actions to `input/bindings.js` (all three default profiles plus
  `KEYBOARD`).
- **Control names in text.** Never hard-code "RT", "A", "D-pad" etc. in
  player-facing text. Use `input/labels.js` (`actionLabel`, `bindingLabel`),
  which names the bound control as printed on the connected device (the owner
  uses a Logitech Dual Action, whose buttons are numbered 1–12). The Python front end names them through
  its port, `python/swarmwars/frontend/labels.py`; the trace compares the two, so change both together.
- **Control conventions** follow flight-sim and console fighter norms. See the
  README table. Do not invert defaults.
- **Physics.** Keep it linear where possible. Document any new nonlinear term
  and make it optional.

## Readability conventions
- **Python** (everywhere): a PEP 257 docstring on every module, class and function: a one-line summary in
  the imperative mood ("Return …", "Print …"), then what an auditor needs: units, allowed values, which file
  or published method a result comes from. `__init__` docstrings name what the arguments mean. Comments
  explain *why* (a JavaScript quirk kept for bit-identity, a published method kept for reproducibility).
- **Analysis scripts** (`analysis/`): every function has a docstring saying what it returns or prints;
  one statement per line. Shared loading and paired-comparison helpers live in `analysis/labdata.py`
  (`read_json`, `load_by_sweep`, `J`, `fmt_ci`, `compare`, …); use them rather than local copies.
  Long reports are split into one function per section.
- **Analysis numerics** use the scientific stack (NumPy, SciPy, pandas; run with `scripts/analyze.sh NAME …`
  or a `python3` that has `python/requirements.txt`). Means, SDs, intervals, sign tests and fits come from
  `analysis/statkit.py`, not the `statistics` module or hand-written sums; vectorize grids, permutations and
  bootstraps with arrays. Keep each script's published method (its critical values, its seeded
  `random.Random` draws, in the same order): the reports in docs/FINDINGS.md and docs/RESEARCH_NOTES.md must
  still reproduce. `statkit.mean` is exactly rounded, so a printed mean does not depend on summation order.
- **JavaScript:** a doc comment on each exported function, class and non-trivial method; keep lines
  under about 160 characters except data tables, shader source and prose strings.
- **Simulation files** (`SIM_FILES` in `src/research/version.js`): the fingerprint hashes their source
  text, comments included, so a comment-only edit still changes it. Bundle readability edits there with a
  real simulation change rather than making them on their own.
- **Proving a cleanup changed nothing:** compare syntax trees before and after (Python `ast`, JavaScript
  `acorn`, ignoring positions and comments), or compare outputs byte for byte (analysis reports, Swarm
  Lab `#labtrials`/`#labresult`/`#labpaired`).

## Python port (python/)
`python/swarmwars/` is a port of the simulation, held **bit-identical** to the JavaScript
(python/README.md lists what is ported). While both exist, the JavaScript is the reference.
- **Change a ported JS module, change the Python too.** `scripts/check.sh` records a fresh
  JavaScript trace (`scripts/trace.sh`, `tests/trace/trace.js`) and fails if the Python no longer
  matches. Then re-run `scripts/trace.sh` to update `python/tests/golden/`. The game layer (the simulation side of
  `Game.js`, `Waves.js`, `FlightSchool.js`, `Telemetry.js`, `Replay.js`, `Study.js`) is checked the same way with browser runs
  (`scripts/golden_runs.sh`, devtest `goldenRuns`, `python/tests/test_game.py`): Python replays the browser's
  recordings, flies the same runs again live from the logged pilot input (`logInput`), runs the same study
  sessions and repeats fly-again and a branch from a replay, and must match each byte for byte. A new live code
  path (an input, a pilot action, a study step) belongs in that devtest so the comparison covers it.
- Port operation for operation: same order of arithmetic, Three.js formulas from `core/vec.py`,
  `core/jsnum.py` for integer bit operations, `Math.round` and `toFixed`. Extend
  `tests/trace/trace.js` with each newly ported module.
- Never use `math.sin`, `cos`, `atan2`, `acos`, `exp`, `log` or `hypot` in simulation code: use
  `swarmwars.core.jsmath` (as Chromium's V8, which uses LLVM libc: correctly rounded via gmpy2/MPFR,
  except `atan2`, which repeats LLVM's algorithm; glibc matches neither).
- Python names are snake_case; CONFIG keys stay camelCase. Type-hinted. Dependencies: `python/requirements.txt`.
- **Use the scientific stack (NumPy, SciPy, pandas) wherever it can be exact.** In simulation code NumPy is
  allowed for elementwise `+ − × ÷`, `sqrt` and comparisons written in the JavaScript's operation order (see
  `core/obstacles.py`); never for transcendental functions (use `jsmath`) or reductions such as `np.sum`
  (different summation order). Analysis of results goes in `swarmwars/analysis.py` (pandas, SciPy); the lab's
  own statistics stay byte-identical to the browser's.
- `scripts/test_py.sh` runs the Python tests (also in CI).
- The windowed front end is `python/swarmwars/frontend/` (Panda3D, `python/requirements-frontend.txt`,
  `scripts/play_py.sh`). It reads simulation state and feeds input only through `Game.input` and `Game.act`;
  keep gameplay logic out of it, as out of the browser's `updateVisuals`. The simulation keeps its axes
  (+Y up, −Z forward); convert only in `frontend/coords.py`. Check rendering headless with
  `scripts/play_py.sh --offscreen --presim 30 --screenshot .smoke/py.png`.
- The Swarm Lab is ported too (`research/experiment.py`, `lab.py`; `scripts/lab_py.sh`). A change to
  `src/research/Experiment.js` or `lab/lab.js` (options, SWEEPABLE, result fields, row formats) needs the same
  change there; `scripts/check.sh` runs `scripts/lab_compare.sh`, which requires byte-identical lab output,
  on one query and on three random designs from `scripts/lab_fuzz.py`. A new SWEEPABLE key needs values in
  `lab_fuzz.py`'s `VALUES` (the script fails until it has them); run `scripts/lab_fuzz.py --count 200` after a
  change to the simulation or the lab.
  The page itself is the notebook `python/notebooks/swarm_lab.ipynb` (`lab_ui.py`, `scripts/lab_notebook.sh`);
  commit it without outputs.
- **Figures** come from `swarmwars/plots.py` (matplotlib), made for journal print: column widths
  (`SINGLE`/`DOUBLE`), `plots.save` with embedded TrueType fonts and 600 dpi rasters. New figures go there,
  drawn from the trials frame; keep the realtime HUD, map and scopes on the front end's NumPy canvas.

## Research docs
`docs/RESEARCH_NOTES.md` is the white-paper source of truth for models and results.
When you change a model or parameter, update its equations and table there.
Each lab batch a finding rests on gets a job file in `lab/queries/` (lab/queries/README.md: format, reports),
so it can be rerun from a fresh clone (`scripts/reproduce.py`).
`analysis/analyze_study.py` consumes study bundles (pandas, SciPy).

## Automation levels
`Squad.autonomy` ∈ manual | consent | veto | adaptive. The adaptive policy is
`Squad._recommend()`, and `_automate()` turns recommendations into actions
(execute, propose, or auto-execute after the veto window). Operator responses
go through `Squad.command()`: an order in the proposal's family approves it,
and any other order vetoes it.

## Swarm / drones
Every drone's controls pass through `DroneController._safety` (keep-out
barrier around the leader, look-ahead dodge, hold fire) after its mission
logic. New drone behaviours must not bypass it; tune it via `CONFIG.safety`.
Drones are optional for gameplay (off by default). A drone is a `Ship` with
`team: 'blue'`, no `pilot` (uncrewed, so a much higher `gLimit`) and a
controller that takes squad orders. Squad commands (`squadAttack`,
`squadDefend`, `squadFormUp`, `squadRecall`) are bound to the D-pad and keys
1–4 and routed through `Game.onSquadCommand`.

## Validating behaviour changes
Do not eyeball balance. Run `scripts/lab.sh` before and after an AI, physics or
weapon change and compare win rate, time-to-win and G-LOCs. A G-LOC count far
above 0 for AI means the G limiter is broken. Trace scripts can go in `.smoke/`
(git-ignored, served by the local server).

## Gotchas
- Browsers do not treat gamepad presses as user activation, which is why the
  splash screen needs a click or key press before audio and speech work.
- Snap Chromium can't write to `/tmp`, so keep headless outputs in `.smoke/`.
- Don't put `//` comments in the middle of a line you generate with string
  replacement; it once swallowed an `else` branch.
- `Waves.start()` reads `game.run.firstWave` (used by the LOA study protocol).
  `game.run.swarm` ({axes, stagger, mainShare, locusts}) shapes swarm waves,
  `run.endAfterWave` ends a run when that wave is cleared and
  `run.screenPolicy` fixes the wing's split policy (revealed drone-value protocol).
- **Browser gamepad mappings can be wrong.** Firefox reports the Logitech Dual Action
  (id `046d-c216-…`) as `standard` but puts D-pad up/down on axis 3 and drops D-pad
  left/right and right-stick up/down. `bindings.js` (`isFirefoxDualAction`) detects it and
  uses a fallback profile; `scripts/devtest.sh squadDpad` drives fake controllers in every
  layout. When adding a controller profile, add its layout to that devtest.
- **Ending a run mid-tick.** Call `Game._markEnd()` (`gameOver` and `endRun` do).
  The replay end hash is taken at the end of that tick's `simStep`, where
  replay verification checks it. Hashing inside an event handler made every
  replay of a run that ended in the pilot's death fail verification.
- The game was renamed from "Starfighter". Storage keys (`starfighter.*` in
  localStorage), the study bundle `kind: 'starfighter-study'` and download
  file prefixes keep the old name on purpose, so saved bindings, settings and
  existing data files keep working. The title and story live in
  `src/ui/story.js` (README carries the same story; keep them in step).
- **Play areas are per scenario.** `scenario.area` ({center, radius, label})
  drives the out-of-bounds warning (`Game.boundsStatus`). Flight School's
  training area is centred on its start point, not the origin; lay out
  courses with `FlightSchool._courseFrame` so they stay inside it.
- **Simulation version fingerprint.** `src/research/version.js` hashes the
  files in `SIM_FILES`. When you add a module that affects simulation
  outcomes, add it there; `scripts/check.sh` fails if a file in core/,
  flight/, entities/, ai/, combat/ or swarm/ is missing. Fresh missions take
  seeds from `Game._seedCursor`; replays, fly-again and study trials don't
  advance it.
- Spectating reuses the game's `World`. Anything pooled in the World must be
  reset in `clear()` (see the bolt-pool cursor), or spectated trials diverge
  from the lab.

## Git
Commit and push to `main` as you go. Add an entry to `CHANGELOG.md`
(newest date first; Added / Changed / Fixed) for every user-visible change. Commit messages end with the
Co-Authored-By trailer.
