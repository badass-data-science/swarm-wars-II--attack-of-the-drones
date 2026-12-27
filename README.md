# Swarm Wars II: Attack of the Drones

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25511899.svg)](https://doi.org/10.5281/zenodo.25511899) [![CI](https://github.com/badass-data-science/swarm-wars-II--attack-of-the-drones/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/badass-data-science/swarm-wars-II--attack-of-the-drones/actions/workflows/ci.yml) [![Lint](https://github.com/badass-data-science/swarm-wars-II--attack-of-the-drones/actions/workflows/lint.yml/badge.svg?branch=main)](https://github.com/badass-data-science/swarm-wars-II--attack-of-the-drones/actions/workflows/lint.yml) [![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://github.com/badass-data-science/swarm-wars-II--attack-of-the-drones/blob/main/LICENSE) [![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff) [![Checked with mypy](https://www.mypy-lang.org/static/mypy_badge.svg)](https://mypy-lang.org/) [![CodeQL](https://github.com/badass-data-science/swarm-wars-II--attack-of-the-drones/actions/workflows/codeql.yml/badge.svg?branch=main)](https://github.com/badass-data-science/swarm-wars-II--attack-of-the-drones/actions/workflows/codeql.yml) [![Last commit](https://img.shields.io/github/last-commit/badass-data-science/swarm-wars-II--attack-of-the-drones/main)](https://github.com/badass-data-science/swarm-wars-II--attack-of-the-drones/commits/main) ![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white) ![Panda3D](https://img.shields.io/badge/front%20end-Panda3D-informational) ![NumPy, SciPy, pandas](https://img.shields.io/badge/analysis-NumPy%20%C2%B7%20SciPy%20%C2%B7%20pandas-013243?logo=numpy&logoColor=white)

A **testbed for research on human–swarm interaction**, built as a cockpit-view starfighter combat game, written in Python on the scientific stack (NumPy, SciPy, pandas) with a Panda3D window. You fly a crewed fighter *and* an accompanying drone swarm from inside the cockpit. The simulation is physically grounded (rigid-body Newtonian dynamics, closed-loop flight control, human G-tolerance), deterministic per seed, and records telemetry for analysis.

*There was no Swarm Wars I. Our Heroine's Secret Lab™ skipped straight to the sequel, on the theory that sequels get bigger budgets.*

The graphics aren't fancy—this is for science!

**A desktop program, not a web page.** The game runs in its own window on your computer, installed with
pip; it contains no JavaScript and does not run in a web browser, so there is nothing to deploy to a web
server. It is developed and tested on Linux.

## The story so far

Out past the last refuelling depot of the Clausewitz System's Asteroid Belt, the Secret Lab™ studies an uncomfortable question: how does one human being command a swarm of machines without losing the plot, the swarm, or consciousness at 9 g?

The question stopped being theoretical when the Locust Syndicate arrived. Nobody knows who runs the Syndicate. The leading theory is that it began as a procurement algorithm told to "minimize cost per drone" and never told to stop. It now fields clouds of cheap kamikaze micro-drones, the locusts, escorted by crewed raiders who are paid by the hour and fly like it.

Our Heroine, the Lab's test pilot and fearless leader, flies its only prototype fighter. The fighter obeys Newton's laws, the pilot obeys physiology, and a wing of uncrewed drones obeys orders, usually, depending on the radio. Every sortie is recorded, replayed and analyzed, because at the Secret Lab™ even a dogfight is an experiment.

Your mission: learn to fly in Flight School, hold the line against the swarm, and find out how far you can trust your own drones.

Who is the Secret Lab™? Find out in our Heroine's [*...for Supervillains*](https://www.amazon.com/dp/B0HNM3B6RV) book series!

The same briefing is in the game under **Mission briefing** on the main menu.

## Start here (a suggested first session)

1. Run `swarmwars-play` (or `scripts/play_py.sh` in a clone; see **Quick start**). Plug
   in your **Logitech Dual Action** first: the menu shows the controller it detected.
2. **Settings & controls.** Watch the live input readouts; F2 shows the raw controller state. If anything
   feels backwards, rebind it under **Controller bindings…** or turn on stick pitch inversion.
3. **Flight School (start here).** Ten short lessons, about 10–15 minutes,
   with no one shooting at you.
4. **Combat on Trainee.** Then set **Drone wing: 4** and try ordering the wing
   with the D-pad, the cross-shaped pad on the upper left of the controller
   (↑ attack, ↓ defend, ↓ again screen, ← form up, → recall).
   Press **button 9** (Back) for the tactical map.
5. Press **F3** for the control-loop scope, and F3 again for the swarm
   order-parameter charts.
6. After a mission, open the **Mission debrief**, then **Watch replay**. In
   the replay, pause and try **Take control from here**.
7. For research, open the Swarm Lab notebook (`scripts/lab_notebook.sh`), read
   [docs/RESEARCH_NOTES.md](https://github.com/badass-data-science/swarm-wars-II--attack-of-the-drones/blob/main/docs/RESEARCH_NOTES.md), and look at **Research
   study mode** in the main menu.

## Quick start

Everything is one Python package, `swarmwars` (Python 3.12 or later), installed with pip:

```bash
pip install "swarmwars[frontend]"   # the game; plain "swarmwars" is the simulation and Swarm Lab only
swarmwars-play                      # the main menu
swarmwars-play --school             # straight into Flight School
swarmwars-play --help               # every option (seed, wing, autonomy, comms, difficulty, replays, studies, …)
```

| Install | Adds |
|---|---|
| `pip install swarmwars` | the simulation and the Swarm Lab (`swarmwars-lab`): NumPy and SciPy |
| `pip install "swarmwars[frontend]"` | the game in a window (`swarmwars-play`): Panda3D, SciPy, pandas |
| `pip install "swarmwars[analysis]"` | results as pandas DataFrames with SciPy statistics, journal figures (matplotlib) |
| `pip install "swarmwars[notebook]"` | the Swarm Lab notebook: JupyterLab and ipywidgets, plus the analysis extra |
| `pip install "swarmwars[all]"` | all of the above |

**From a clone** (for research and development: the tests, the analysis scripts, the lab's job files and the
notebook live in the repository), install it editable, or let the scripts fetch what they need through
[uv](https://docs.astral.sh/uv/):

```bash
git clone https://github.com/badass-data-science/swarm-wars-II--attack-of-the-drones.git
cd swarm-wars-II--attack-of-the-drones
pip install -e ".[all]"       # optional: without it, scripts/*.sh run through uv
scripts/play_py.sh            # the same as swarmwars-play, run from the checkout
```

Settings and controller bindings are saved in `~/.config/swarm-wars-ii/settings.json`. Recordings go to
`~/.local/share/swarm-wars-ii/replays/` (in a clone, to its git-ignored `.smoke/replays/`), exports to
`~/Downloads`. The main menu shows the simulation version at the bottom.

New to flight games? Choose **Flight School (start here)**. It is a guided,
no-threat tutorial: throttle → pitch → roll → rudder → gates → flight assist →
guns → missiles → commanding the drone wing → G-force. Then try **Combat** on **Trainee** difficulty.

**History: the browser version is retired.** Until 2026-12-12 the game ran in a web browser (JavaScript and
Three.js) served from a web server such as Apache. The Python port was held bit-identical to it, verified
against it trial for trial and batch for batch, and then replaced it. The repository no longer contains any
JavaScript or web pages, and the old web-server setup no longer applies; the browser version survives only in
the git history (last commit with it: 3dd4889). Every finding in docs/ was produced by the browser version and
reproduced exactly in Python up to commit a3de28c (`lab/queries/`, `scripts/reproduce.py`). On 2026-12-16 the
simulation moved to NumPy's math and random numbers, so a seed now plays a different battle and the findings
reproduce statistically rather than trial for trial (docs/RESEARCH_NOTES.md, Numerics).

## Controls

The layouts follow the conventions of flight sims and console fighter games
(Ace Combat-style on gamepads, HOTAS-style on flight sticks). Everything is
rebindable under **Settings & controls → Controller bindings…**; F2 shows the live axis and
button readouts.

**Finding the controls on a Logitech Dual Action.** Every button has a number printed on it:

- **Buttons 1–4** are the four round buttons on the right: 1 left, 2 bottom, 3 right, 4 top.
- **Buttons 5 and 6** are the upper shoulder buttons (left and right) on the top edge; **7 and 8** are the lower shoulder buttons just below them.
- **Buttons 9 and 10** are the two small buttons in the middle.
- **Buttons 11 and 12** are the sticks themselves: press the left or right stick straight down until it clicks.
- **The D-pad** is the cross-shaped four-way pad on the upper left, above the left stick. Press it up, down, left or right.

| Action | Logitech Dual Action | Xbox-style gamepad | Flight stick / HOTAS | Keyboard + mouse |
|---|---|---|---|---|
| Pitch / roll | Left stick (pull back = nose up) | Left stick | Stick | Arrows (↑ = nose down), Q / E roll |
| Rudder (yaw) | Buttons 5 / 6 (upper shoulders) | LB / RB | Twist | A / D |
| Throttle | Hold button 8 to raise, button 7 to lower (right / left lower shoulder) | RT / LT | Slider (absolute) | W / S, X = cut |
| Guns | Button 2 (bottom) | A | Trigger | Space |
| Missile (needs lock) | Button 3 (right) | B | Thumb button | F |
| Target nearest / cycle | Button 1 (left) / button 4 (top) | X / Y | Buttons 3 / 4 | R / T |
| Afterburner | Hold button 8 at full throttle, or press button 11 (click left stick) | Hold RT at full, or L3 | Button 5 | Hold W at full, or Shift |
| Head look | Right stick (springs back) | Right stick | — | — |
| Flight assist on/off | Button 12 (click right stick) | R3 | Button 6 | V |
| Tactical map | Button 9 (middle, left) | Back | Button 12 | M |
| Control-loop scope | — | — | — | F3 |
| Next screen policy (policy-switching study only) | — (assign in Controller bindings) | — (assign) | Button 13 | C |
| Squad commands (drones) | D-pad (cross pad, upper left) | D-pad | Buttons 7–10 | 1–4 |
| Pause | Button 10 (middle, right) | Start | Button 10 | Esc / P |

The game names controls the way the connected controller labels them: Flight School, the HUD hints, the
controls reference and the bindings screen say "button 8", not "RT", with the Dual Action plugged in, and
follow any remapping you make.

In the menus, the D-pad (or the left stick, or the arrow keys) moves between the options and the guns button
(or Enter) picks one; the mouse works too.

Other keys: **N** skips a Flight School lesson, **F1** switches between the cockpit and a chase camera,
**F2** shows the controller diagnostics, and **Enter** flies again after a run ends. Replays and telemetry
are exported from the pause and game-over menus.

Throttle is *persistent*: it sets the speed the flight computer holds, as in
sim-style space games. It does not spring back the way Ace Combat's does.

## Cockpit voice

Speech synthesis provides warning calls ("Over G", "Shields
down", "Hull critical", "Missile, missile", "Swarm inbound") and wing radio
acknowledgements when you give orders. Calls are prioritized, de-duplicated
and dropped when stale, so they never pile up. Toggle them under **Controls &
Settings**, or start with `--no-voice` (`--mute` silences everything). On Linux, speech needs
`speech-dispatcher` (`spd-say`) with a voice installed; without it the game simply stays quiet.

## The flight model (short version)

- **Rigid body.** `m·dv/dt = F` and `I·dω/dt = τ`. Thrusters have limits: main
  engine 4 g (7 g on afterburner), retro 3 g, lateral RCS 7 g. Torque limits are
  set per axis.
- **Fly-by-wire.** The stick commands body *rates*. A proportional rate
  controller with saturated torque tracks them.
- **Flight assist ON.** A velocity controller steers your velocity toward the
  nose direction. When lateral thrust saturates during hard turns you **slip**
  (shown on the HUD).
- **Flight assist OFF.** Throttle is pure main-engine thrust, and you coast
  (Newton's 1st law).
- **9 g limiter.** The flight computer caps total acceleration.
- **Human pilot.** A linear G-strain model drives greyout, G-LOC (4 s
  blackout, no control) and redout from negative G. Forward ("eyeballs-in") G
  is tolerated best. Turn radius is `r = v²/a`, so **slow down to turn
  tighter**.
- **Linear approximations for computational speed.** Rotation axes are decoupled (the
  gyroscopic term is optional), the quaternion update is first order, and
  integration is semi-implicit Euler at a fixed 60 Hz.
- **SI units throughout.** Readouts use m, km, m/s, m/s² and g.

## Research features

- **Deterministic simulation.** A fixed 60 Hz step and a seeded PRNG. The same seed and settings always set up the same scenario.
- **Seeds and flying a scenario again.** The mission debrief shows the run's seed, settings and simulation version. **Fly this scenario again (same seed)** in the pause and game-over menus restarts the same scenario fresh; **Restart (new scenario)** moves on to the next seed. **Next mission seed** in the main menu picks the seed for the next mission (later missions continue from it), and `swarmwars-play --seed 123` starts with it.
- **Every file records how to reproduce it.** Replays, telemetry exports, study bundles and Swarm Lab results all carry the seed, the settings and a *simulation version fingerprint* (`py-…-cfg-…`; files from the browser version carry `sim-…-cfg-…`): a hash of the simulation code and its tunables. A seed reproduces a fight only with the same version, so loading a replay recorded with a different version shows a warning. `analysis/analyze_study.py` also warns when bundles come from different versions.
- **Telemetry.** 10 Hz snapshots of every ship (position, velocity, attitude,
  health, controls, AI state) plus all events, exported as JSON from the
  pause and game-over menus.
- **Deterministic replays.** Every mission is recorded as seed + settings +
  per-tick pilot controls + discrete actions. Watch it from the game-over
  menu or the main menu's recent replays, or `swarmwars-play --replay FILE.json`. When the replay reaches
  the recorded end, it compares a state hash with the original run. The test suite checks this
  automatically: 8 adaptive drones, lossy comms and an AI pilot replay bit-identically. Recordings made
  before 2026-12-16 (and the browser version's) still play, but they no longer re-create the same fight:
  the random numbers changed, so they end with a hash mismatch.
- **Counterfactual branches.** Pause a replay at any moment and choose
  **Take control from here**. You resume flying from the exact recorded state,
  and the branch (original prefix + your new input) is itself a deterministic,
  exportable recording. Use it for "what if I had overridden the wing here?"
  analyses.
- **Mission debrief.** Charts of hull/shield, g-load vs strain, force
  counts, and a wing-order timeline with operator commands and autonomous
  decisions marked. It also reports operator workload (commands/min).
- **One body + controller design.** The player, enemy AI and drones are
  all the same `Ship` with a different controller, so swarm agents share the
  validated dynamics.

## Drone wing (optional)

Off by default. Turn it on in the main menu with **Drone wing: 4 / 8 / 12**.
Drones are uncrewed: no pilot model and a **20 g limit**, compared with your 9 g
and roughly 6 g sustained. You command them; they fly themselves.

| Order (D-pad / keys) | Behavior |
|---|---|
| ↑ / 1 **Attack** | Focus fire on your selected target (else the nearest hostile), then the next one |
| ↓ / 2 **Defend** | Engage threats within 1.4 km of you or attacking you, spread round-robin |
| ↓↓ (press again) **Screen** | Interpose: a disk of drones on the threat axis about 500 m out, facing the threat, engaging what crosses it |
| ← / 3 **Form up** | Formation flight (press again: wedge → line → column → ring) |
| → / 4 **Recall** | Tight escort, weapons hold |

**Drones won't fly into you.** Ships can now collide (damage grows with closing speed), so every drone runs a safety layer on top of its orders: it keeps a 40 m bubble around you, looks 2 s ahead and dodges sideways if its path would cross that bubble, and holds fire when you're near its line of fire. Without it, drones hit the pilot in up to a third of fights; with it, never (see [docs/FINDINGS.md](https://github.com/badass-data-science/swarm-wars-II--attack-of-the-drones/blob/main/docs/FINDINGS.md), section 10). The debrief shows near misses and safety dodges.

**Wing autonomy** (main menu, when the wing is enabled). These levels span
Sheridan's levels-of-automation scale:
- **Manual:** drones execute only your orders.
- **Consent:** the wing proposes an order ("Wing requests screen"). Press that
  order's D-pad direction to approve it. It expires in 10 s.
- **Veto:** the wing announces an order and executes it in 5 s unless you give
  any order.
- **Adaptive:** the squad picks its own order from a threat assessment. A close
  locust swarm → Defend; a raider you have selected → Attack it; outnumbered
  raiders → Attack; nothing around → Form up. A close locust swarm → Screen
  (chosen on Swarm Lab evidence; see below). When the wing's first decision in an
  engagement is an attack and no swarm is in sight (Swarm Lab and study trials),
  the wing escorts you for 6 s before that attack order (docs/FINDINGS.md
  section 34). In the normal game the wing forms up before the first wave, so
  this hold does not come into play (section 35). Any order you give takes
  precedence for 20 s, then autonomy resumes (management by exception). The
  HUD shows `AUTO in Ns`.

**Wing comms (C2)** (main menu): orders are versioned radio messages, and each
drone acts on its *own belief* of the current order.

| Mode | Range | Latency/hop | Loss | Relay |
|---|---|---|---|---|
| Ideal | ∞ | 0 | 0 | — |
| Degraded | 1.2 km | 0.6 s | 15% | mesh |
| Contested (jammed) | 0.7 km | 1.0 s | 35% | mesh |

The leader re-transmits every 2 s (heartbeat). The HUD shows `sync n/m`; the
tactical map draws radio links and turns drones with stale orders amber. Packet
loss uses the seeded sim RNG, so runs stay reproducible.

Drones carry lasers plus a **turreted proximity-fused flak gun** for point
defense against swarms. In the Swarm Lab it raises the drones' share of all
kills from 32–47% to 89–95% (12 drones against 2 raiders and 32 locusts, by
order, 20 seeds).

Formation keeping uses a PD controller on the slot position (with velocity
feed-forward) plus boids separation. Combat reuses the fighter AI. Flight
School lesson 9 teaches the commands.

## Enemies

- **Raiders.** Crewed fighters with the same G limits as you, a dogfight AI
  (attack / break off / evade), lead-computing gunnery, and a G-aware stick
  limiter (since a = ω·v, the pitch rate is capped at a_budget / v).
- **Locust swarms** (every 3rd wave). Uncrewed kamikaze micro-drones flocking
  with Reynolds boids rules (separation / alignment / cohesion). They use lead
  pursuit at range and **proportional navigation** in the terminal phase, with
  a proximity fuse. Afterburner outruns them, but only while fuel lasts.

Your missiles also use proportional navigation (a = N·V_c·Ω×r̂, N = 4).

## Views for systems people

- **Tactical map** (M / Back): heading-up and auto-ranging. It shows the
  engagement network (drone → assigned target, raider → its target),
  formation slots and elevation stalks.
- **Swarm order parameters** (press F3 twice): live polarization |Σv̂|/N,
  milling |Σr̂×v̂|/N, dispersion (RMS radius) and mean nearest-neighbor
  distance for your wing and the locust swarm (after Vicsek and Couzin). They
  are also logged in telemetry snapshots.
- **Control-loop scope** (F3): strip charts of commanded vs actual pitch and
  roll rate, commanded vs actual speed, and g-load vs pilot strain and
  tolerance, with actuator and G-limit saturation shaded.

## Research study mode (human participants)

**Main menu → Research study mode…** (or `swarmwars-play --study 7 --protocol loa-4level`) runs a
ready-made within-subjects protocol for human–swarm interaction experiments:

- **Protocols** (chosen on the study screen):
  - `autonomy-x-comms-2x2`: wing autonomy (manual, adaptive) × C2 comms
    (ideal, contested).
  - `loa-4level`: manual, consent, veto and adaptive, with trials starting
    at the swarm wave.

  Both use 8 drones, Normal difficulty and 150 s timed trials.
  - `revealed-drone-value`: six swarm attacks of different shapes (two or
    three directions, even or uneven groups, 8 or 12 drones), each flown
    twice. Before each trial you choose how the adaptive wing screens you
    (*cover every group*, *cover the big groups arriving together* or *one
    screen*), shown with the expected damage to you and drones lost for that
    attack. Each trial is one engagement and ends when it is cleared.
    `python3 analysis/revealed_lambda.py bundles bundles/*.json` infers from
    the choices how many damage points each participant treats a drone as
    worth, and compares that with the value they state.
  - `revealed-drone-value-switch`: the same, but during each trial you may
    also switch to the next screen policy (C, or a controller button you
    assign). Every switch is recorded in the replay and the trial result.
- **Counterbalancing:** a balanced Latin square (Williams design) keyed to the
  participant number, so each condition appears once per position and each
  ordered pair of conditions occurs once (first-order carryover balance).
- **Same scenarios for everyone:** trial *k* uses a fixed seed (protocol base + *k*).
- **Workload:** the NASA-TLX (six 0–100 scales, Raw TLX computed) after each
  trial, plus a free-text comment and an optional *value of a drone* rating
  (how much damage to your own ship you would accept to save one drone).
- **Data:** one JSON bundle per participant (`starfighter-study-…-P<id>.json`)
  with per-trial metrics (survival, kills, drone kills, damage, accuracy,
  G-LOCs, operator commands/min, autonomous decisions, time per order), TLX
  scores and **the full deterministic replay of each trial**. Any trial can be
  re-simulated later to compute new metrics. The session is saved after every trial and rating to
  `$XDG_DATA_HOME/swarm-wars-ii/studies/` and exported to `~/Downloads`.

**What were a participant's wing orders worth?** `scripts/counterfactuals.py bundles/*.json > cf.json` re-simulates every trial with that person's wing orders removed, or with every order held 5 s, keeping their recorded flying. `python3 analysis/human_trust.py bundles cf.json` then reports each participant's trust record and suggested hold policy. Recorded flying can't react to the change, so these replays favour what actually happened; see docs/FINDINGS.md section 20 before using them for decisions.

Participants should complete Flight School first. The test suite runs whole simulated sessions of every
protocol as a check (`tests/test_devtests.py`).

Analyze bundles with `scripts/analyze.sh analyze_study bundles/*.json -o out/`
(pandas and SciPy, the `analysis` extra). It writes tidy CSVs, per-condition means with 95% CIs,
within-subject main effects for the 2×2, and paired differences against a baseline
condition for any protocol.

**Writing it up?** [docs/RESEARCH_NOTES.md](https://github.com/badass-data-science/swarm-wars-II--attack-of-the-drones/blob/main/docs/RESEARCH_NOTES.md) collects
the model equations, parameters, methodology, validation evidence, results to
date, limitations and suggested next experiments.
For a readable summary of the results, see [docs/FINDINGS.md](https://github.com/badass-data-science/swarm-wars-II--attack-of-the-drones/blob/main/docs/FINDINGS.md). Every experiment was rerun on version 0.0.4, and not
every result held: [section 39](https://github.com/badass-data-science/swarm-wars-II--attack-of-the-drones/blob/main/docs/FINDINGS.md#39-replication-the-experiments-rerun-on-version-004) says which.
What changed and when is in [CHANGELOG.md](https://github.com/badass-data-science/swarm-wars-II--attack-of-the-drones/blob/main/CHANGELOG.md).

## Swarm Lab: headless experiments

Run `swarmwars-lab "drones=0,4,8&orders=defend,attack&seeds=8&raiders=6&locusts=0"` (in a clone,
`scripts/lab_py.sh "…"`), or open the Swarm Lab notebook in JupyterLab (`scripts/lab_notebook.sh`,
`notebooks/swarm_lab.ipynb`), which replaces the browser version's lab page. Trials run in parallel. `swarmwars.analysis` gives the results as pandas DataFrames with
SciPy statistics paired by seed, and `swarmwars.plots` draws journal-ready figures; see
[docs/PYTHON.md](https://github.com/badass-data-science/swarm-wars-II--attack-of-the-drones/blob/main/docs/PYTHON.md).
The queries behind every published finding are in `lab/queries/`, one file per batch, with the reports built
on them; `scripts/reproduce.py` reruns a batch and checks its rows and reports against the saved data.

**▶ Watch any condition in 3D.** `swarmwars-lab --watch "<query>"` prints, per condition, the command
that opens the game spectating that exact trial with the chase, orbit, tactical or cockpit camera, plus the
tactical map (M) and swarm charts (F3), e.g.
`swarmwars-play --spectate 'seed=1001&drones=12&order=screen&raiders=2&locusts=32'`. The test suite
checks that the spectated trial reproduces the headless one exactly.

Each trial is a full simulation of the game: an AI proxy flies the crewed
leader, the drone wing holds a fixed order, and raiders and/or locusts attack.
Seeds are paired across conditions. The lab reports win and loss rates with
Wilson 95% CIs, time-to-win, drones lost, leader damage, drone kill share and
G-LOCs, and writes JSON (`--out DIR`: labresult, labpaired and labtrials, the per-trial rows).

**Special modes** (query options): `branchOverrides=1` re-runs each fight once per operator override with that override changed (trust calibration); `openLoop=1` replays the leader's recorded inputs with the orders removed or held (study-replay counterfactuals); `tempoShift=-4,-2,0,2,4` re-runs each fight with only the automation's screen decision moved by each shift in seconds (the value of tempo, FINDINGS §31); `ooda=1` adds each trial's OODA phase timestamps (detection, trigger, order, delivery, drones on station, swarm arrival). Optional models for the OODA studies: `trackPeriod` / `trackNoise` (the automation sees radar-like tracks instead of the truth) and `feint` (one locust group re-routes through the weakest disk after the split screen forms).

**Methodology note: common random numbers.** Every subsystem and agent
draws from its own keyed RNG stream (`world.stream('comms')`,
`raider:w:i`, `drone:i`, `leader`). Changing one factor, such as packet loss,
therefore can't perturb the random sequence everything else sees, and seed *i*
is a true paired replicate across conditions. An earlier version used one shared
stream, which made comms conditions look strongly different when they weren't.

Results with CRN, rerun on 2026-12-21 with the current Python simulation and
its default settings (flak, safety layer and the rest on). n = 16 paired seeds
per cell, 8 drones, Wilson 95% CIs:

| Scenario | Defend | Attack | Auto (adaptive) |
|---|---|---|---|
| 6 raiders: win | 50% [28–72] | 81% [57–93] | 81% [57–93] |
| 6 raiders: time-to-win | 125 s | **83 s** | 115 s |
| 2 raiders + 16 locusts: win | 81% [57–93] | **100%** [81–100] | **100%** [81–100] |

| C2 mode (auto, 2 raiders + 16 locusts) | Ideal | Degraded | Contested |
|---|---|---|---|
| Win | 100% [81–100] | 94% [72–99] | 94% [72–99] |

Paired analysis (the lab compares every cell with the baseline cell by seed,
using McNemar's exact test for wins and paired t-intervals for continuous
outcomes). Against 6 raiders, versus Defend:
- **Attack:** time-to-end −51.0 s [−76.4, −25.6], leader damage +48.7 [+7.5, +90.0],
  wins 7 vs 2 discordant pairs (p = 0.18).
- **Auto:** time −25.3 s [−43.2, −7.5], leader damage −6.1 [−28.2, +16.1],
  wins 5 vs 0 discordant pairs (p = 0.063).

Takeaways:
- **Speed vs protection tradeoff.** Focus fire (Attack) ends fights about 50 s
  sooner than Defend, but lets far more fire reach the crewed ship (70 damage
  against 21). Auto ends them about 25 s sooner without extra damage.
- **Not significant:** win rates between orders at this sample size.
- **Degraded comms:** 100% against 94% is one fight in 16. With 15% loss and
  0.6 s latency, a range sweep gave 75% [51–90] at 300 m and 94% from 700 m up.
  The browser version had degraded comms trending *better*; that lead did not
  survive the rerun. A larger, pre-registered study would settle it.

### Screening against swarms

Against 2 raiders + 32 locusts with 12 drones (n = 20 paired seeds), rerun on
2026-12-21 with the current simulation, with the default flak and with
lasers-only drones (`set=flak:0`):

| | Defend | Screen | Adaptive | Defend, lasers only | Screen, lasers only | Adaptive, lasers only |
|---|---|---|---|---|---|---|
| Leader lost | 5% | **0%** | 0% | 70% | **10%** | 65% |
| Leader damage | 94 | **19** | 104 | 203 | **35** | 209 |
| Drones lost | 0.7 | 1.8 | 0.6 | 0.7 | 3.3 | 0.6 |
| Wins (swarm destroyed) | 65% | 5% | **85%** | 20% | 0% | 15% |

Screen vs Defend, paired. With flak: leader damage −75 [−106, −43], but 12 fewer
wins and none gained (McNemar p < 0.001); survival differs in one fight. With
lasers only: survival 12 vs 0 discordant pairs, **McNemar p < 0.001**; leader
damage −168 [−200, −135]. Screening turns the drones into a shield: it protects
the human very effectively but rarely destroys the swarm. That trade between
survival and kills is a key crewed–uncrewed teaming question.

## Command-line options

`swarmwars-play --help` (in a clone, `scripts/play_py.sh --help`) lists them all. The main ones:

| Option | Effect |
|---|---|
| `--seed N` | Start combat with this seed |
| `--school` | Start Flight School |
| `--difficulty trainee\|normal\|ace` | Set the difficulty |
| `--wing N`, `--autonomy adaptive`, `--comms degraded` | Wing size, autonomy and C2 mode |
| `--autopilot` | An AI pilot flies your ship through the same input path |
| `--replay FILE.json` | Watch a recording, verified at its end |
| `--spectate 'QUERY'` | Watch a Swarm Lab trial |
| `--study ID [--protocol NAME]` | A research study session |
| `--invert-pitch`, `--no-voice`, `--mute` | Stick pitch inversion, no callouts, no sound |
| `--offscreen --presim N --screenshot FILE` | Render headless after N simulated seconds (checks, figures) |

## Tests

```bash
scripts/check.sh     # everything: the Python tests, the command-line tools and an offscreen render
scripts/test_py.sh   # the Python tests (tests/): unit tests, golden equivalence, gameplay, studies, lab
```

The tests hold the simulation to golden outputs (`tests/golden/`: a trace of every simulation module,
recorded game runs and study sessions, the Swarm Lab on 65 designs; the inputs were recorded in the browser
version, the outputs are the Python simulation's own), so a change
that alters any result shows up; fly the "autopilot student" through every Flight School lesson; run study
sessions of every protocol and replay them; and check the lab's harnesses against their zero-change
identities. New models come in off by default, so the golden outputs still hold; adopting one as the default
changes results by design and needs the golden files re-baselined (see AGENTS.md).

**Continuous integration.** GitHub Actions (`.github/workflows/ci.yml`) runs on every push to `main` and every pull request: first the Python tests and a compile check of the analysis scripts, then the full `scripts/check.sh` suite; a third job builds the sdist and wheel, checks them with twine and runs `swarmwars-lab` from the wheel in a clean environment. The suite's logs (`.smoke/`) are uploaded as a build artifact, so a failure can be inspected without rerunning it. The CI badge at the top shows the state of `main`.

**Lint.** A second workflow (`.github/workflows/lint.yml`, the Lint badge) runs [Ruff](https://docs.astral.sh/ruff/) (`ruff.toml`: Black-compatible layout at 110 columns, PEP 8, import order, pyupgrade, bugbear and PEP 257 docstrings) and [mypy](https://mypy-lang.org/) (`mypy.ini`: every function fully annotated). To run both locally: `uvx ruff@0.8.4 format --check .`, `uvx ruff@0.8.4 check .` and `uvx mypy@1.13.0`.

**Code scanning.** A third workflow (`.github/workflows/codeql.yml`, the CodeQL badge) runs GitHub's [CodeQL](https://codeql.github.com/) security and quality queries over the Python and the workflow files, on every push to `main`, every pull request and weekly. Findings appear under the repository's Security tab and as pull request annotations.

## Performance

With 8 drones, raiders and a locust wave, a frame takes about 1.2 ms of simulation and 0.9 ms of drawing on
an RTX 2080 SUPER (60 fps needs 16.7 ms). Swarm Lab trials run in parallel processes; see
[docs/PYTHON.md](https://github.com/badass-data-science/swarm-wars-II--attack-of-the-drones/blob/main/docs/PYTHON.md) (Performance) for timings.

## Layout

```
src/swarmwars/    the package: simulation, game, Swarm Lab, analysis, figures, Panda3D front end
tests/            the tests and the golden outputs (tests/golden/)
notebooks/        the Swarm Lab notebook
analysis/         the analysis scripts behind docs/FINDINGS.md and docs/RESEARCH_NOTES.md
lab/queries/      the Swarm Lab jobs behind every published finding
scripts/          launchers (play_py.sh, lab_py.sh, …), check.sh, reproduce.py
docs/             research notes, findings, the package guide (PYTHON.md)
pyproject.toml    the package's metadata, dependencies and extras (version 0.0.4)
```

See [AGENTS.md](https://github.com/badass-data-science/swarm-wars-II--attack-of-the-drones/blob/main/AGENTS.md) for the architecture and conventions.

## Citing

To cite the software, use [CITATION.cff](https://github.com/badass-data-science/swarm-wars-II--attack-of-the-drones/blob/main/CITATION.cff)
(GitHub's **Cite this repository** button). Releases are archived on Zenodo:
[10.5281/zenodo.25511899](https://doi.org/10.5281/zenodo.25511899) stands for all versions.
The simulation data of the original experiments and of their replication on version 0.0.4 are at
[10.5281/zenodo.25674172](https://doi.org/10.5281/zenodo.25674172).

## License

MIT. See [LICENSE](https://github.com/badass-data-science/swarm-wars-II--attack-of-the-drones/blob/main/LICENSE).
