# swarmwars: the Swarm Wars II simulation in Python

The *Swarm Wars II* simulation (the research testbed), its Swarm Lab, analysis layer and Panda3D front end,
in Python on the scientific stack. It began as a port of the browser game, held bit-identical to the
JavaScript and checked against it trial for trial; on 2026-12-12 it replaced the JavaScript, which is in the
git history (last commit with it: 3dd4889). The golden outputs the browser recorded (`tests/golden/`) keep
the simulation exactly the one the findings came from.

## Installing

The package is `swarmwars` (version 0.0.1, `pyproject.toml` at the repository root; source in `src/swarmwars/`):

```bash
pip install swarmwars                 # simulation and Swarm Lab: gmpy2, NumPy; command swarmwars-lab
pip install "swarmwars[frontend]"     # plus the game in a window: Panda3D, SciPy, pandas; command swarmwars-play
pip install "swarmwars[analysis]"     # plus swarmwars.analysis and swarmwars.plots: pandas, SciPy, matplotlib
pip install "swarmwars[notebook]"     # plus the Swarm Lab notebook: JupyterLab, ipywidgets (and analysis)
pip install "swarmwars[all]"          # everything
pip install -e ".[all]"               # from a clone, editable, for development
```

In a clone, `scripts/*.sh` put `src/` on the path and use `python3` if it has the dependencies, otherwise
`uv run --with-editable ".[extra]"`, so nothing needs installing first. Build the distributions with
`python -m build` (or `uv build`): the wheel holds the package; the sdist adds README, LICENSE and
`pyproject.toml` (`MANIFEST.in` leaves out the tests, which need the repository). Where an installed copy
writes files (recordings, the sound cache) is decided in `swarmwars/paths.py`: a clone's `.smoke/`, otherwise
`$XDG_DATA_HOME/swarm-wars-ii` and `$XDG_CACHE_HOME/swarm-wars-ii`.

## Provenance: what each module was ported from

| JavaScript (`src/*.js`, removed) | Python (`src/swarmwars/`) | Equivalence |
|---|---|---|
| `core/math.js`, `rng.js`, `units.js`, `Events.js` | `core/mathutil.py`, `rng.py`, `units.py`, `events.py` | bit-identical |
| `core/World.js` (incl. keyed streams, collisions) | `core/world.py` | bit-identical |
| Three.js `Vector3` / `Quaternion` (used parts) | `core/vec.py` | bit-identical |
| `Math.sin`, `cos`, `atan2`, `acos`, `exp`, `log`, `hypot` | `core/jsmath.py` | bit-identical |
| `flight/FlightModel.js`, `flight/Pilot.js` | `flight/flight_model.py`, `pilot.py` | bit-identical |
| `combat/` (Projectiles, Weapons, ballistics, guidance) | `combat/` | bit-identical |
| `entities/Ship.js`, `Targeting.js` | `entities/ship.py`, `targeting.py` | bit-identical |
| `ai/steering.js`, `FighterAI.js` | `ai/steering.py`, `fighter_ai.py` | bit-identical |
| `swarm/` (Squad, Comms, DroneController, Flock, metrics) | `swarm/` | bit-identical |
| `game/factory.js` (raiders, drones, locusts) | `game/factory.py` | bit-identical |
| `config.js` | `config.py` | flight params identical |
| `entities/PlayerController.js` | `entities/player_controller.py` (with `ScriptedInput`) | via recordings |
| `research/Experiment.js` (trials, SWEEPABLE, operators, statistics) | `research/experiment.py` | byte-identical results |
| `lab/lab.js` (the Swarm Lab page: design, modes, output rows) | `lab.py` (command line, parallel) | byte-identical output |
| `lab/index.html` (the page: form, tables, chart, ▶ links, CSV/JSON) | `lab_ui.py` + `notebooks/swarm_lab.ipynb` (Jupyter), figures in `plots.py` | same numbers and exports |
| `research/Replay.js`, `research/version.js`, the asteroid field | `research/replay.py`, `version.py`, `world/environment.py` | identical |
| `game/Game.js`, simulation side (runs, pilot actions, `simStep`, scoring, run results, replays, counterfactual replays, study trials) | `game/game.py` (headless `Game`) | identical replays of browser runs |
| `game/Waves.js`, `research/Telemetry.js`, `research/Study.js` | `game/waves.py`, `research/telemetry.py`, `research/study.py` | identical (telemetry number for number) |
| `game/FlightSchool.js` (all ten lessons, the ring course and its course frame) | `game/flight_school.py` | identical replays of browser runs |
| presentation: renderer, cockpit, HUD, input devices, sound, voice, head look, tactical map, scopes, menus, settings, debrief, study mode (briefings, NASA-TLX) | `frontend/` (Panda3D) | replays browser recordings verified |

"Bit-identical" means checked against the trace the JavaScript recorded (`tests/golden/trace.json.gz`,
`tests/test_equivalence.py`), which covers:

- three 40-second fights (five raiders against three fighters and a drone, with lasers, missiles,
  flak, asteroids and collisions), matching in every ship's state and every event;
- five 40–50-second wing fights (a FighterAI leader, 6–12 drones, raiders and up to three locust
  groups), together covering scripted operator orders, every automation level (manual, consent,
  veto, adaptive), the degraded and contested radio, re-tasking delay, the adaptive override hold,
  the track and sensor pictures, every split-screen rule (proportional, threat-aware, value,
  value threshold) with new-axis detection, the screen reserve, forward escort, the two-stage
  screen, locusts that hunt drones or fly via a waypoint, and the safety layer. They match in every
  ship's state, the drones' controller states, the squad's counters, threat and screen axes,
  target assignments, order parameters, and every event.

- twelve Swarm Lab trials built from `SWEEPABLE` settings (every automation level, comms override,
  split rule, feint mode, operator type, delayed raiders and swarms, policy switching, sensor
  models), plus an open-loop replay and counterfactual branches: the full `result()` JSON is
  byte-identical.

- eight runs flown in the browser game (recorded by its `goldenRuns` devtest; `tests/golden/runs.json.gz`,
  `tests/test_game.py`): an AI pilot
  or a scripted stick through the input layer, scripted pilot actions, every difficulty preset, 0–12 drones,
  every automation level, degraded and contested comms, staggered multi-axis swarms, end-after-wave, screen
  policies with mid-fight switching, the time limit and the pilot's death; and Flight School twice: the
  autopilot student's whole course (all ten lessons passed) and a run that leaves the training area, so the
  ring course is laid out back toward it, then flies all six gates. Python replays each recording
  (unchanged, without wing orders, every order held 5 s) and matches the end-state hash, every run-result
  field and every telemetry snapshot and event. The browser also logs the pilot's raw input on every tick
  (stick, throttle lever and throttle-rate axis, held buttons; one run exercises every throttle input, the
  boost button and the held-throttle afterburner), and Python flies each run again live from that input
  through its own `PlayerController`, producing the browser's recording control for control.

- five study sessions run in the browser game (the same devtest): every protocol (autonomy × comms, the four
  levels of automation, revealed drone value, with and without mid-fight policy switching), flown by an AI
  pilot with wing orders, policy choices and NASA-TLX ratings, with trials ended by the time limit, by clearing
  the engagement and by the pilot's death. Python runs each session live from the logged input and produces the
  browser's study bundle (condition order, trial settings, results, ratings and every trial's recording),
  apart from wall-clock timestamps.

The lab runner was checked against the browser lab on every change, on hand-picked queries and on random
experiment designs drawn over every `SWEEPABLE` key; the browser's printed summary and `labresult`,
`labpaired` and `labtrials` JSON on 65 of those designs are frozen in `tests/golden/lab.json.gz`, which
`tests/test_lab_golden.py` reproduces byte for byte. Golden files carry the browser's final simulation
fingerprint (`JS_FINAL` in `research/version.py`, `sim-49488c51-cfg-0d38f2c8`); the tests read them with
`from_golden`, which puts the Python fingerprint (`py-<hash of the Python simulation sources>-cfg-<hash of
CONFIG>`) in its place.

The findings themselves are checked by rerunning their saved browser batches in Python. The queries of every
batch are in `lab/queries/` (one job file per batch; lab/queries/README.md maps each to its reports):
`scripts/reproduce.py run lab/queries/<batch>.tsv --out OUT` reruns each lab job (a queue script works too) and
compares its trial rows with the saved file, and `scripts/reproduce.py report .smoke/<dir> OUT "<analysis> DIR"`
runs a report on both and diffs them. Batches written before a default changed get the settings that restore
it (the `ERAS` table in the script; the data rows carry no simulation version, so the job file's write time,
or else the data file's modification time, dates it). `splitNewAxis:0` is restored after each trial's sweep value and only where the split is on, because
its lab setter turns the threat-aware split on and a swept split key (`splitFilter`, `splitGate`) reshapes the
split after `set=`; the script runs such jobs in-process through a `Lab` subclass. A batch's time can mislead
near a commit: the new-contact release came in off by default in ebc9e04 and became the default in e77a199,
but the batches between them already ran it, so `splitNewContact:0` is restored for batches written before
ebc9e04. Rows saved before a change to a diagnostic's layout are compared without that field, and the verdict
says so (`LAYOUT_CHANGES`: S6's early-split feint, whose `diag` groups 18d2a01 split).
When a batch does not reproduce, `scripts/bisect_lab.sh DATA QUERY` (still a browser tool: it checks out old
commits, up to 3dd4889, the last with the browser lab, in worktrees and needs Chromium) finds the first commit
whose browser lab stops reproducing it (a default changed: add its restore to `ERAS`), and `--at COMMIT` checks the commit that
followed the batch (if that fails too, the batch ran on code that was never committed).

Everything the browser offered has a Python counterpart, so the browser game retired on 2026-12-12.

## Playing in a window (Panda3D)

```bash
swarmwars-play                      # the main menu (in a clone: scripts/play_py.sh, with the same options)
swarmwars-play --seed 42            # straight into combat; --wing, --autonomy, --comms, --difficulty override settings
swarmwars-play --school             # straight into Flight School
swarmwars-play --autopilot          # an AI pilot flies your ship through the same input path
swarmwars-play --replay FILE.json   # watch a recording (browser or Python), state hash checked at its end
swarmwars-play --spectate 'seed=1001&drones=12&order=screen&locusts=32'   # watch a Swarm Lab trial in 3D
swarmwars-lab --watch "<query>"     # the lab, plus a --spectate command per condition (the lab page's ▶)
```

The `frontend` extra adds Panda3D (a C++ engine with a Python API; all of our code is Python).
The front end (`swarmwars/frontend/`) only reads the simulation's state and feeds input through `Game.input`
and `Game.act`, so runs are recorded and replay exactly; recordings go to `.smoke/replays/`.

- **Scene:** stars, the asteroid field (procedural NumPy meshes, one draw call), ships, bolts, missiles and
  flak (rebuilt each frame from NumPy arrays), explosion flashes, Flight School rings, bloom.
- **Cockpit:** its own scene and camera, drawn after the world with the depth buffer cleared (as the
  browser), lit by the sun in the ship's frame. F1 switches to a chase camera.
- **HUD:** speed, throttle, G and strain, shield and hull, missiles, wave and score, target and lock,
  wing status and proposals, lesson panel, messages, target and waypoint markers, G grey-out and G-LOC.
- **Input:** keyboard as the browser; the Logitech Dual Action by raw index in the browser's layout
  (buttons 1–12 as printed, D-pad = wing orders); other gamepads by Panda3D's names. F2 shows the raw
  controller state. Panda3D only learns an axis's position from its first event, so axes are ignored until
  they move; `--invert-pitch` flips the stick if pull-back pitches down. Flight sticks and HOTAS get the
  browser's flight-sim layout: stick twist (or rudder pedals) for yaw, added to the rudder buttons, and the
  throttle lever as an absolute throttle that takes over only on frames it moves (so the throttle buttons
  still work while it rests); a centred stick can be bound as a throttle-up/down axis instead.
- **Sound:** the browser's WebAudio recipes (oscillators, noise, swept biquad filters, exponential
  envelopes) rendered once with NumPy and SciPy (`frontend/sounds.py`, cached in `.smoke/sounds/`) and
  played through OpenAL with per-shot gain, pitch and stereo pan; a looping engine that follows throttle and
  afterburner; the missile-lock tone. `frontend/cues.py` maps events to sounds as the browser's Game does.
- **Voice:** the warning and wing-radio callouts, queued by priority with cooldowns, spoken by
  speech-dispatcher (`spd-say`, as Chromium on Linux). `--no-voice` or `--mute` to turn off.
- **Tactical map and scopes** (`frontend/systems.py`): the map (M or the map button; heading up, auto-ranged,
  engagement links, radio mesh, formation slots, asteroids) and, on F3, the control-loop scope (commanded vs
  actual rates and speed, G and strain, saturation) or the swarm order-parameter scope. Samples go into NumPy
  ring buffers after each simulation step; overlays are drawn at 30 Hz from NumPy arrays (about 2 ms).
- **Menus** (`frontend/menus.py`): splash, main menu (briefing, Flight School, combat, difficulty, wing size,
  autonomy, comms, next seed, recent replays), pause, game over, replay ended, and settings & controls
  (volume, voice, bloom, stick pitch inversion, live input, controls reference). The stick, D-pad, arrows or
  mouse move the focus; fire, Enter or a click picks; the pause button goes back. **Controller bindings**
  (Settings & controls → Controller bindings…): pick an action, then press its button or move the stick the way
  asked (which sets the axis direction); Delete clears; stick deadzone; reset to defaults. Saved per controller.
  Controls are named as printed on the device, in the browser's words (`frontend/labels.py`, a port of
  `input/labels.js` that the trace compares label for label); a flight stick keeps Panda3D's button names.
  Settings are saved in
  `~/.config/swarm-wars-ii/settings.json`; command-line options override them. Exports go to `~/Downloads`
  under the browser's file names.
- **Debrief** (`frontend/debrief.py`): the browser's summary table and timelines (hull and shield, G and
  strain, hostiles and drones, wing orders), computed from telemetry with pandas.
- **Spectating** a Swarm Lab trial: the lab's `Trial` runs in the game's world (`Game.start_spectate`, as the
  browser's), so what you watch is the trial the lab measures, result for result (`tests/test_lab.py`
  checks a hosted trial against a headless one and the `--watch` command against the lab's own trial).
  Throttle up/down sets the speed (0.25–8×); the target buttons cycle chase, orbit, tactical and cockpit
  cameras; pause opens the trial menu, which shows the outcome at the end.
- **Counterfactual branch:** pause a replay and pick *Take control from here*: the new recording keeps the
  replay's controls and actions up to that tick (`Game.branch_from_replay`) and replays to the same end state
  (`tests/test_game.py`, as the browser's `branch` devtest).
- **Head look:** right stick, springing back; the view lags the ship's rotation under G and shakes on hits.
- **Coordinates:** the simulation keeps +Y up and −Z forward; `frontend/coords.py` converts at the boundary.
- **Speed:** with 8 drones, raiders and a locust wave, about 1.2 ms of simulation and 0.9 ms of drawing per
  frame on an RTX 2080 SUPER (60 fps needs 16.7 ms); 2–3 frames in 150 s take 14–20 ms.

- **Study mode** (main menu → *Research study mode…*, or `--study 7 --protocol loa-4level`): participant ID and
  protocol, a briefing before each trial (or the screen-policy choice with its intel and expected results), the
  NASA-TLX after each trial (sliders: up/down picks a scale, left/right or a click sets it; the drone-value item
  stays unanswered until moved; a typed comment), and a summary at the end. The session is saved after every
  trial and rating to `$XDG_DATA_HOME/swarm-wars-ii/studies/` (the browser's localStorage) and exported to
  ~/Downloads as `starfighter-study-<protocol>-P<id>.json`, the browser's bundle, which `analysis/analyze_study.py`
  reads. During a trial the pause menu offers only settings and *Abort study (keeps data)*. A trial in which
  the pilot is destroyed is recorded on the tick of the death, as in the browser, so its result is the same on
  every machine (the browser then plays 2.5 s of aftermath before the form; this front end goes straight to
  it); the world stands still under the TLX form, as in the browser. `SWARMWARS_OFFSCREEN=1 scripts/test_py.sh` also runs a whole session
  offscreen (needs OpenGL).

## The game in Python (headless)

```python
import json

from swarmwars.game.game import Game
from swarmwars.research.replay import Recording

g = Game(seed=1, settings={'wing': 8, 'autonomy': 'adaptive'})
g.start_game({'scenario': 'combat', 'overrides': {'seed': 91001, 'timeLimit': 120}})
while g.mode == 'playing':
    g.input.axes['pitch'] = 0.2            # ScriptedInput: axes and held buttons (bindings.js action ids)
    g.input.down['fire'] = True
    g.sim_step(1 / 60)                     # pilot actions: g.act('squadDefend'), recorded with their tick
g.run_result('time')                       # the browser's run metrics
g.telemetry.to_json()                      # the browser's F9 telemetry file
g.counterfactual_replay(g.recording, drop_squad=True)   # the same run without the wing orders
Game().replay(Recording.from_json(json.load(open('starfighter-replay-….json'))))  # True: deterministic
```

Recordings, telemetry files and study bundles are the browser's formats, so a replay exported from the
browser plays in Python and the other way round. `start_study(participant, protocol)` and
`start_study_trial()` run the study protocols, and `start_game({'scenario': 'school'})` runs Flight School
(lesson text through `hud_info()`; a front end supplies control names by overriding `action_label`). A trial
in which the pilot dies is recorded on that tick, as in the browser.

## The Swarm Lab in Python

```bash
swarmwars-lab "drones=0,4,8&orders=defend,autoScreen&seeds=16&locusts=24" --out results/
# in a clone: scripts/lab_py.sh, with the same arguments
```

The query language is the browser lab's (README "Swarm Lab"): `set=`, sweeps, `seedBase`,
`seedStride`, `seedOrder`, `ooda`, `mech`, and the modes `branchOverrides`, `openLoop`, `tempoShift`
and `criticality`. It prints the summary the browser lab printed; `--out DIR` writes the three
JSON files; `--jobs N` sets the worker processes (default: all CPUs). From Python:

```python
from swarmwars.lab import Lab
from swarmwars.research.experiment import create_trial

lab = Lab('drones=0,8&orders=autoScreen&seeds=8&locusts=24')
out = lab.run()            # {'labresult': [...], 'labpaired': [...], 'labtrials': [...]}
full = lab.trials          # every trial's complete result() dict
r = create_trial({'seed': 1001, 'drones': 8, 'order': 'autoScreen', 'locusts': 24}).run()
```

Trial options use the JavaScript names (`createTrial`'s parameters); an unknown name is an error.

## Analysis (pandas, SciPy)

`swarmwars/analysis.py` turns lab results into DataFrames and compares conditions paired by seed (seeds are
common random numbers, so trial `seed` is the same initial situation in every cell):

```python
from swarmwars.lab import Lab
from swarmwars import analysis as an

lab = Lab('drones=0,8&orders=autoScreen&seeds=14&raiders=4&locusts=24&maxTime=90'); lab.run()
df = lab.frame()                          # one row per trial, nested fields flattened, 'cell' = condition
an.rates(df, 'survived')                  # per cell: n, k, rate, Wilson 95% CI
an.compare(df, 'leaderDamage')            # vs the first cell: mean/median diff, exact-t CI, t and Wilcoxon p,
                                          # bootstrap BCa CI (seeded, reproducible)
an.compare_rates(df, 'survived')          # discordant pairs and exact McNemar p
an.groups_frame(lab.trials)               # per locust group: arrival, cover, damage, how its locusts died
an.decisions_frame(lab.trials)            # every automation decision; also raider_deaths_, overrides_frame
```

On that run: the wing cuts pilot damage by 206 points (t-CI −215 to −197, bootstrap −212 to −194) and
survival goes from 2/14 to 14/14 (12 discordant pairs, McNemar p ≈ 0.0005). The lab's own statistics
(`research/experiment.py`) stay byte-identical to the browser's, with the t-table and z = 1.96.

## The Swarm Lab notebook and publication figures

`scripts/lab_notebook.sh` opens `notebooks/swarm_lab.ipynb` in JupyterLab (the `notebook` extra): the lab
page's form (any query option, sweeps from `SWEEPABLE`), a progress bar, the results and paired-comparison
tables, an overview figure, a ▶ per condition that opens the 3D front end watching its first seed, and exports
(the page's CSV and JSON, the figure as PDF + PNG). After a run, `ui.df`, `ui.out` and `ui.lab` feed the
analysis cells.

`swarmwars/plots.py` draws every figure from the trials frame, for print:

- sizes are journal column widths, `plots.SINGLE` (89 mm) and `plots.DOUBLE` (183 mm), with 7–9 pt type;
- `plots.save(fig, path, formats=('pdf', 'png'), dpi=600)` writes vector PDF / SVG with TrueType (Type 42)
  fonts embedded (SVG text stays text) and raster PNG / TIFF at 600 dpi (`dpi=1200` for line art);
- colour follows the condition (a fixed, colour-vision-deficiency-checked order; the no-drone baseline grey),
  and every condition is also named on an axis or in a legend.

```python
from swarmwars import plots
plots.plot_rates(df, 'survived')                  # dot plot, Wilson 95% CI, k/n per cell
plots.plot_paired(df, 'leaderDamage')             # forest plot vs the baseline cell (t or BCa interval)
plots.plot_sweep(df, 'loss', 'win')               # rate against a swept parameter, CI band
plots.plot_paired_sweep(df, 'loss', 'dronesLost') # paired difference vs the baseline at each sweep value
plots.plot_distribution(df, 'time')               # every trial, median and IQR
plots.save(plots.lab_figure(df), 'figures/fig3')  # 2×2 overview → fig3.pdf, fig3.png
```

## Performance

Exact, but slower than the browser version was. CPython runs this object-heavy code about 10–15 times slower than V8's JIT per
trial: a 120 s fight (8 drones, 6 raiders, 24 locusts) takes about 9.5 s on one core of an i9-10940X, where
Chromium runs a full 180 s trial in about 1 s. NumPy does the asteroid tests (every ship and bolt against 166
asteroids each tick) as exact array arithmetic: with that, 28 full trials take 61 s on 14 worker processes
(the default, half the logical CPUs; 28 workers were slower), against 108 s before and 30 s in the browser's
single thread. What remains is spread over the per-ship Python code (AI, flight model, `jsmath` calls), where
NumPy's per-call overhead exceeds the work on single 3-vectors.

## Conventions

- Dependencies are in `pyproject.toml` (see Installing; the scripts fall back to uv). The simulation uses
  gmpy2 (correctly rounded math) and NumPy; the analysis layer adds pandas and SciPy. Type hints on everything
  (the package ships `py.typed`); `uvx mypy@1.13.0` and `uvx ruff@0.8.4 check .` cover `src/`, `tests/`,
  `analysis/` and `scripts/`.
- NumPy in simulation code, exactly: elementwise `+ − × ÷`, `sqrt` and comparisons are IEEE 754 operations like
  JavaScript's and NumPy never fuses multiply-adds, so array code written in the JavaScript's operation order
  gives the scalar results bit for bit (`core/obstacles.py` tests every ship and bolt against the asteroid field
  this way). Not allowed: NumPy's transcendental functions (not correctly rounded; use `jsmath`) and reductions
  such as `np.sum` (pairwise summation, a different order).
- Python names are snake_case (`angular_velocity`, `make_flight_params(max_speed=…)`). CONFIG keys
  keep the JavaScript camelCase (`CONFIG['safety']['radius']`, `'shieldRegen'`), so parameter
  paths mean the same in both labs and in JSON files.
- Each module starts with "port of src/…" and keeps the JavaScript's physics comments.

## Checks

`tests/test_devtests.py` (the autopilot student flying every Flight School lesson, the ring course from awkward
poses, full study sessions of every protocol, the revealed drone-value protocol with a scripted operator,
mid-fight policy switching, counterfactual study replays, spectate == lab, the boots and replay determinism),
`tests/test_lab_identities.py` (the lab harnesses' zero-change identities), `tests/test_frontend.py` (the front
end's input layer, including D-pad wing orders for the Dual Action and a standard gamepad; needs Panda3D),
`tests/test_version.py` (the fingerprint covers every simulation module) and the golden tests
(`test_equivalence.py`, `test_game.py`, `test_lab_golden.py`). They replaced the browser checks `scripts/check.sh`
used to run in headless Chromium.

## Running

```bash
scripts/test_py.sh            # unit tests, gameplay checks, lab identities, front-end controls and
                              # equivalence with the committed golden outputs (uses uv to supply gmpy2
                              # and Panda3D if python3 lacks them)
scripts/lab_py.sh "<query>"   # the Swarm Lab
scripts/counterfactuals.py B.json   # open-loop re-simulations of a study bundle's trials
scripts/reproduce.py run lab/queries/s8.tsv --out D  # rerun a saved browser batch in Python; compare rows
scripts/bisect_lab.sh DATA QUERY  # first commit whose browser lab no longer reproduces a saved batch file
scripts/lab_notebook.sh       # the Swarm Lab notebook in JupyterLab
```

From Python (installed, or with `src/` on the path):

```python
from swarmwars.config import CONFIG
from swarmwars.core.vec import Body
from swarmwars.flight.flight_model import Controls, FlightModel

fm, body = FlightModel(CONFIG['player']['flight']), Body()
for _ in range(600):
    fm.step(body, Controls(throttle=0.8, pitch=0.3), 1 / 60)
print(body.position, fm.speed, fm.g_load)
```

A fight (three raiders gang up on a fourth that changed sides):

```python
from swarmwars.core.vec import Vec3
from swarmwars.core.world import World
from swarmwars.game.factory import create_raider

w = World(seed=7)
for i in range(4):
    w.add_ship(create_raider(w, position=Vec3(i * 400, 0, -2000), look_at=Vec3(), skill=0.7, index=i))
w.ships[0].team = 'blue'
w.events.on('shipDestroyed', lambda e: print(f"{w.time:5.1f} s  {e['ship'].name} destroyed"))
for _ in range(60 * 60):  # 60 s at 60 Hz, about 0.2 s of wall time
    w.step(1 / 60)
```
