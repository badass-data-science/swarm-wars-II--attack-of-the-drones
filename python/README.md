# swarmwars: the Python port of the simulation

A Python port of the *Swarm Wars II* simulation (the research testbed), so experiments can run and
be analyzed with the Python data stack. Work in progress. The JavaScript in `src/` stays the
reference until the port is complete and validated.

## Status

| JavaScript (`src/`) | Python (`python/swarmwars/`) | Equivalence |
|---|---|---|
| `core/math.js`, `rng.js`, `units.js`, `Events.js` | `core/mathutil.py`, `rng.py`, `units.py`, `events.py` | bit-identical |
| `World.stream` (keyed RNG streams) | `core/rng.py` `keyed_seed` | bit-identical |
| Three.js `Vector3` / `Quaternion` (used parts) | `core/vec.py` | bit-identical (via flight traces) |
| `flight/FlightModel.js`, `flight/Pilot.js` | `flight/flight_model.py`, `pilot.py` | bit-identical |
| `config.js` | `config.py` | flight params identical |
| `core/World.js`, `entities/`, `ai/`, `combat/`, `swarm/`, `game/Waves`, `research/Experiment` | not yet | |

Planned order: World and projectiles → Ship and weapons → FighterAI → swarm (Comms, Squad,
DroneController, Flock) → Waves and factory → Experiment (Swarm Lab) with parallel trials.

## Bit-for-bit equivalence

Python floats and JavaScript numbers are the same IEEE 754 doubles, so a port that repeats each
operation in the same order gives the same numbers. The port is held to that standard: if a trace
matches exactly, every JavaScript result (docs/FINDINGS.md) carries over unchanged.

- `scripts/trace.sh` runs `tests/trace/trace.js` in headless Chromium and records the JavaScript's
  results on fixed inputs to `python/tests/golden/core_flight.json` (RNG draws, keyed streams, math
  helpers, display strings, and 1,800-tick flight and pilot trajectories for every ship type).
- `python/tests/test_equivalence.py` rebuilds the same inputs and requires identical doubles.
- `scripts/check.sh` records a fresh trace and compares again, so a change to a ported JavaScript
  module fails the suite until the Python follows it.

Things that keep it exact (see `core/jsnum.py` and `core/vec.py`):

- Vector math repeats the Three.js r170 formulas term for term (`divide_scalar` multiplies by `1/s`,
  `apply_quaternion` uses Three.js's form of the rotation).
- 32-bit integer operations (`Math.imul`, `>>> 0`) are masked explicitly.
- `Math.round` rounds halves up and `toFixed` rounds halves away from zero; Python's `round` does
  neither, so use `js_round` and `to_fixed`.
- `Math.sin`, `cos`, `exp` and friends can differ from glibc's in the last bit. The traces so far
  match, but a future mismatch with no porting error behind it is likely to be one of these.

## Conventions

- Stdlib only for the simulation (NumPy and SciPy belong in analysis on top of it). Type hints on
  everything; `uvx mypy@1.13.0` and `uvx ruff@0.8.4 check .` cover `python/`.
- Python names are snake_case (`angular_velocity`, `make_flight_params(max_speed=…)`). CONFIG keys
  keep the JavaScript camelCase (`CONFIG['safety']['radius']`, `'shieldRegen'`), so parameter
  paths mean the same in both labs and in JSON files.
- Each module starts with "port of src/…" and keeps the JavaScript's physics comments.

## Running

```bash
scripts/test_py.sh            # unit tests + equivalence with the committed trace (no browser needed)
scripts/trace.sh              # re-record the JavaScript trace after changing a ported module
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
