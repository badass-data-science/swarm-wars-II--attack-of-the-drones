# swarmwars: the Python port of the simulation

A Python port of the *Swarm Wars II* simulation (the research testbed), so experiments can run and
be analyzed with the Python data stack. Work in progress. The JavaScript in `src/` stays the
reference until the port is complete and validated.

## Status

| JavaScript (`src/`) | Python (`python/swarmwars/`) | Equivalence |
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
| `entities/PlayerController.js` | not needed (input-driven; a window front end comes later) | |
| `research/Experiment.js` (trials, SWEEPABLE, operators, statistics) | `research/experiment.py` | byte-identical results |
| `lab/lab.js` (the Swarm Lab page: design, modes, output rows) | `lab.py` (command line, parallel) | byte-identical output |
| `research/Replay.js`, `research/version.js`, the asteroid field | `research/replay.py`, `version.py`, `world/environment.py` | identical |
| `game/Waves.js`, `research/Study.js`, `Telemetry.js` | not yet | |

"Bit-identical" means checked against the JavaScript trace, which covers:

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

The lab runner itself is checked against the browser: `scripts/lab_compare.sh "<query>"` runs a
query in both and requires identical `labresult`, `labpaired` and `labtrials` JSON and printed
summary (all four special modes checked; `scripts/check.sh` runs one query). Results carry the
same simulation fingerprint (`research/version.py` computes it from the JavaScript sources and
the Python CONFIG, whose `JSON.stringify` text matches the JavaScript's byte for byte).

Next: speed (see Performance), then Waves, Study and Telemetry.

## The Swarm Lab in Python

```bash
scripts/lab_py.sh "drones=0,4,8&orders=defend,autoScreen&seeds=16&locusts=24" --out results/
```

The query is the browser lab's (README "Swarm Lab", `scripts/lab.sh`): `set=`, sweeps, `seedBase`,
`seedStride`, `seedOrder`, `ooda`, `mech`, and the modes `branchOverrides`, `openLoop`, `tempoShift`
and `criticality`. It prints the same summary as `scripts/lab.sh`; `--out DIR` writes the three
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

## Performance

Exact, but slow. CPython runs this object-heavy code about 30 times slower than V8's JIT: a full
180 s trial (8 drones, 6 raiders, 24 locusts) takes 30–35 s on one core of an i9-10940X, against
about 1 s in Chromium. Trials parallelize, but throughput levels off near 6× one core on that
14-core machine (clock and cache limits), so 28 trials took 108 s in Python and 30 s in the
browser's single thread. Asteroid tests dominate (every ship and bolt against 166 asteroids each
tick); the hot loops are already written as scalar arithmetic in the JavaScript's order.
Candidate speed-ups, each to be held to the same byte-identical standard: a spatial index for
the asteroid field, and compiling the modules (mypyc or Cython; C compilers must not fuse
multiply-adds, `-ffp-contract=off`, or results change in the last bit).

## Bit-for-bit equivalence

Python floats and JavaScript numbers are the same IEEE 754 doubles, so a port that repeats each
operation in the same order gives the same numbers. The port is held to that standard: if a trace
matches exactly, every JavaScript result (docs/FINDINGS.md) carries over unchanged.

- `scripts/trace.sh` runs `tests/trace/trace.js` in headless Chromium and records the JavaScript's
  results on fixed inputs to `python/tests/golden/trace.json.gz` (RNG draws, keyed streams, math
  helpers, display strings, 1,800-tick flight and pilot trajectories for every ship type, and the
  combat and wing fights above).
- When a swarm run diverges, `scripts/trace.sh .smoke/dbg.json.gz "swarmSeed=11&ticks=60"` records
  every ship's state every tick of that run, to find the first differing tick and ship.
- `python/tests/test_equivalence.py` rebuilds the same inputs and requires identical doubles.
- `scripts/check.sh` records a fresh trace and compares again, so a change to a ported JavaScript
  module fails the suite until the Python follows it.

Things that keep it exact (see `core/jsmath.py`, `core/jsnum.py` and `core/vec.py`):

- **Math functions.** Chromium 158's V8 returns correctly rounded `Math.sin`, `cos`, `tan`, `asin`,
  `acos`, `atan`, `atan2`, `exp` and `log` (the exact value rounded to the nearest double; checked
  on 20,000 random arguments each against 300-bit mpmath). Python's `math` calls glibc, which is
  not correctly rounded in about 1 call in 1,000, enough to change a fight within seconds.
  `jsmath` uses MPFR through gmpy2, which guarantees correct rounding, so it matches exactly
  (about 1 µs per call). `Math.hypot` is V8's own scaled Kahan sum, repeated in `jsmath.hypot`.
  Never call `math.sin` and friends in simulation code; `math.sqrt` is exact and fine.
  The trace pins this down (`libm` section), and `scripts/check.sh` skips the bit-exact comparison,
  with a note, in a browser whose math is not correctly rounded (Firefox, older Chromium).
- Vector math repeats the Three.js r170 formulas term for term (`divide_scalar` multiplies by `1/s`,
  `apply_quaternion` uses Three.js's form of the rotation).
- 32-bit integer operations (`Math.imul`, `>>> 0`) are masked explicitly.
- `Math.round` rounds halves up and `toFixed` rounds halves away from zero; Python's `round` does
  neither, so use `js_round` and `to_fixed`.
- Iteration order: the world steps ships in list order, and projectiles are tested against ships
  in that order; lists are mutated in the same places as in the JavaScript. JavaScript Maps become
  insertion-ordered dicts, sorts are stable in both, and `reduce` ties resolve the same way.
- Association: JavaScript's `c += a + b` is `c + (a + b)`; write it as `c += a + b` in Python too,
  not `c = c + a + b`.

## Conventions

- The simulation needs only gmpy2 (`pip install gmpy2`, or `pip install -e python`); NumPy and
  SciPy belong in analysis on top of it. Type hints on everything; `uvx mypy@1.13.0` and `uvx ruff@0.8.4 check .` cover `python/`.
- Python names are snake_case (`angular_velocity`, `make_flight_params(max_speed=…)`). CONFIG keys
  keep the JavaScript camelCase (`CONFIG['safety']['radius']`, `'shieldRegen'`), so parameter
  paths mean the same in both labs and in JSON files.
- Each module starts with "port of src/…" and keeps the JavaScript's physics comments.

## Running

```bash
scripts/test_py.sh            # unit tests + equivalence with the committed trace (no browser needed;
                              # uses uv to supply gmpy2 if python3 lacks it)
scripts/trace.sh              # re-record the JavaScript trace after changing a ported module
scripts/lab_py.sh "<query>"   # the Swarm Lab in Python
scripts/lab_compare.sh "<q>"  # browser lab vs Python lab on a query: output must be identical
```

From Python, with `python/` on the path:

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
