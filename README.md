# Swarm Wars II: Attack of the Drones

[![CI](https://github.com/badass-data-science/swarm-wars-II--attack-of-the-drones/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/badass-data-science/swarm-wars-II--attack-of-the-drones/actions/workflows/ci.yml) [![Lint](https://github.com/badass-data-science/swarm-wars-II--attack-of-the-drones/actions/workflows/lint.yml/badge.svg?branch=main)](https://github.com/badass-data-science/swarm-wars-II--attack-of-the-drones/actions/workflows/lint.yml) [![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE) [![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff) [![Checked with mypy](https://www.mypy-lang.org/static/mypy_badge.svg)](https://mypy-lang.org/) [![CodeQL](https://github.com/badass-data-science/swarm-wars-II--attack-of-the-drones/actions/workflows/codeql.yml/badge.svg?branch=main)](https://github.com/badass-data-science/swarm-wars-II--attack-of-the-drones/actions/workflows/codeql.yml) [![Linted with Biome](https://img.shields.io/badge/linted_with-Biome-60a5fa?logo=biome&logoColor=white)](https://biomejs.dev/) [![Type-checked with TypeScript](https://img.shields.io/badge/types-tsc%20--checkJs-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/docs/handbook/intro-to-js-ts.html) [![Last commit](https://img.shields.io/github/last-commit/badass-data-science/swarm-wars-II--attack-of-the-drones/main)](https://github.com/badass-data-science/swarm-wars-II--attack-of-the-drones/commits/main) ![No build step](https://img.shields.io/badge/build-none%20(static%20ES%20modules)-informational) ![Three.js r170](https://img.shields.io/badge/Three.js-r170%20(vendored)-black?logo=threedotjs) ![Analysis: Python stdlib](https://img.shields.io/badge/analysis-Python%20stdlib-3776AB?logo=python&logoColor=white)

A **testbed for research on human–swarm interaction**, built as a cockpit-view starfighter combat game that runs in the browser. You fly a crewed fighter *and* an accompanying drone swarm from inside the cockpit. The simulation is physically grounded (rigid-body Newtonian dynamics, closed-loop flight control, human G-tolerance), deterministic per seed, and records telemetry for analysis.

*There was no Swarm Wars I. Our Heroine's Secret Lab™ skipped straight to the sequel, on the theory that sequels get bigger budgets.*

The graphics aren't fancy—this is for science!

## The story so far

Out past the last refuelling depot of the Clausewitz System's Asteroid Belt, the Secret Lab™ studies an uncomfortable question: how does one human being command a swarm of machines without losing the plot, the swarm, or consciousness at 9 g?

The question stopped being theoretical when the Locust Syndicate arrived. Nobody knows who runs the Syndicate. The leading theory is that it began as a procurement algorithm told to "minimize cost per drone" and never told to stop. It now fields clouds of cheap kamikaze micro-drones, the locusts, escorted by crewed raiders who are paid by the hour and fly like it.

Our Heroine, the Lab's test pilot and fearless leader, flies its only prototype fighter. The fighter obeys Newton's laws, the pilot obeys physiology, and a wing of uncrewed drones obeys orders, usually, depending on the radio. Every sortie is recorded, replayed and analyzed, because at the Secret Lab™ even a dogfight is an experiment.

Your mission: learn to fly in Flight School, hold the line against the swarm, and find out how far you can trust your own drones.

Who is the Secret Lab™? Find out in our Heroine's [*...for Supervillains*](https://www.amazon.com/dp/B0HNM3B6RV) book series!

The same briefing is in the game under **Mission briefing** on the main menu.

## Start here (a suggested first session)

1. Run `scripts/serve.sh` and open <http://127.0.0.1:8000> in Chrome. Click
   once (this unlocks sound), then **press a button on your Logitech Dual
   Action** so the browser exposes it. The menu shows the controller it
   detected.
2. **Controls & calibration.** Move the sticks and watch the live readouts. If
   anything feels backwards, click **Bind** or **Invert** there.
3. **Flight School (start here).** Ten short lessons, about 10–15 minutes,
   with no one shooting at you.
4. **Combat on Trainee.** Then set **Drone wing: 4** and try ordering the wing
   with the D-pad, the cross-shaped pad on the upper left of the controller
   (↑ attack, ↓ defend, ↓ again screen, ← form up, → recall).
   Press **Back** for the tactical map.
5. Press **F3** for the control-loop scope, and F3 again for the swarm
   order-parameter charts.
6. After a mission, open the **Mission debrief**, then **Watch replay**. In
   the replay, pause and try **Take control from here**.
7. For research, open <http://127.0.0.1:8000/lab/> (Swarm Lab), read
   [docs/RESEARCH_NOTES.md](docs/RESEARCH_NOTES.md), and look at **Research
   study mode** in the main menu.

## Quick start

```bash
scripts/serve.sh          # serves on http://127.0.0.1:8000
```

Open <http://127.0.0.1:8000> in Chrome or Firefox. **Press any button on your
controller** once the page has focus: browsers hide gamepads until then.

### Server options

`scripts/serve.sh` runs `scripts/serve.py` with the same arguments; either can be used.

| Option | Meaning |
|---|---|
| `-p PORT`, `--port PORT` | Listen on PORT instead of the default 8000, e.g. `scripts/serve.sh --port 8080`, then open <http://127.0.0.1:8080>. |
| `PORT` | Same as `--port` (the older form, still accepted): `scripts/serve.sh 8080`. |
| `-h`, `--help` | Show the options and exit. |

The server listens on 127.0.0.1 only, so it can't be reached from other machines. If the port is already taken (for example, by another copy of the server), it says so and exits; stop the other copy or choose another port. Press Ctrl+C to stop it.

Settings and key bindings are saved by the browser per address, port included, so those saved on port 8000 don't appear on another port.

`scripts/serve.sh` tells the browser not to cache, so a reload always shows the latest version. If a tab still looks out of date (for example, no "Swarm Wars II" title), stop any old server, start `scripts/serve.sh` again and press Ctrl+Shift+R. The main menu shows the simulation version at the bottom, so you can tell which version a tab is running.

New to flight games? Choose **Flight School (start here)**. It is a guided,
no-threat tutorial: throttle → pitch → roll → rudder → gates → flight assist →
guns → missiles → commanding the drone wing → G-force. Then try **Combat** on **Trainee** difficulty.

No build step and no installs: Three.js r170 is vendored in `vendor/`.

## Deploying with Apache (or any web server)

The game is plain static files with no server-side code, so any web server can host it. All paths are relative, so it works at the site root or in a subfolder such as `/swarm-wars/`.

**Copy only what the browser needs.** Do not point Apache at the repository itself: that would make `.git/`, `.smoke/` and any private folders downloadable.

```bash
sudo rsync -a --delete index.html styles.css src vendor lab /var/www/html/swarm-wars/
```

`lab/` is the Swarm Lab and is optional. Add `tests/` only if you want the `?devtest=` scripted tests to run on the server.

**Use HTTPS unless you only play on the same machine.** Browsers give pages access to gamepads only in a secure context (`https://` or `localhost`). Over plain `http://` from another computer the game loads, but the controller is never detected. A free certificate from Let's Encrypt (`certbot --apache`) is enough.

**Optional settings** (in the site config or a `.htaccess` file):

```apache
# Modules need a JavaScript MIME type; Apache's standard mime.types already has one.
# Add this only if the browser console reports a MIME-type error for .js files.
AddType text/javascript .js

# While you update the deployed copy often: turn browser caching off, as scripts/serve.sh does.
# Needs mod_headers (sudo a2enmod headers). Leave it out for a stable public site.
<Directory /var/www/html/swarm-wars>
    Header set Cache-Control "no-store, must-revalidate"
</Directory>
```

(`<Directory>` belongs in the site config; in a `.htaccess` file use the `Header` line on its own.)

**Things that behave differently on a new address:**
- Key bindings, controller calibration and settings are stored by the browser per site address. Those saved on `http://127.0.0.1:8000` do not carry over, so set them up again once.
- Study mode and the Swarm Lab run entirely in the browser. Study bundles are still downloaded by the participant's browser as JSON files; nothing is uploaded to the server.
- After updating the files, players may need a hard reload (Ctrl+Shift+R) unless caching is off. The simulation version at the bottom of the main menu shows which version a tab is running.

The headless tools (`scripts/check.sh`, `scripts/lab.sh`, `scripts/smoke.sh`) keep using their own local Python server and don't need Apache.

## Controls

The layouts follow the conventions of flight sims and console fighter games
(Ace Combat-style on gamepads, HOTAS-style on flight sticks). Everything is
rebindable under **Controls & calibration**, which also shows live axis and
button readouts.

**Finding the controls on a Logitech Dual Action.** Every button has a number printed on it:

- **Buttons 1–4** are the four round buttons on the right: 1 left, 2 bottom, 3 right, 4 top.
- **Buttons 5 and 6** are the upper shoulder buttons (left and right) on the top edge; **7 and 8** are the lower shoulder buttons just below them.
- **Buttons 9 and 10** are the two small buttons in the middle.
- **Buttons 11 and 12** are the sticks themselves: press the left or right stick straight down until it clicks.
- **The D-pad** is the cross-shaped four-way pad on the upper left, above the left stick. Press it up, down, left or right.

| Action | Logitech Dual Action | Xbox-style gamepad | Flight stick / HOTAS | Keyboard + mouse |
|---|---|---|---|---|
| Pitch / roll | Left stick (pull back = nose up) | Left stick | Stick | Mouse, or arrows (↑ = nose down) |
| Rudder (yaw) | Buttons 5 / 6 (upper shoulders) | LB / RB | Twist | A / D, mouse X |
| Throttle | Hold button 8 to raise, button 7 to lower (right / left lower shoulder) | RT / LT | Slider (absolute) | W / S, X = cut |
| Guns | Button 2 (bottom) | A | Trigger | Space / left mouse |
| Missile (needs lock) | Button 3 (right) | B | Thumb button | F / right mouse |
| Target nearest / cycle | Button 1 (left) / button 4 (top) | X / Y | Buttons 3 / 4 | R / T |
| Afterburner | Hold button 8 at full throttle, or press button 11 (click left stick) | Hold RT at full, or L3 | Button 5 | Hold W at full, or Shift |
| Head look | Right stick (springs back) | Right stick | Hat | — |
| Flight assist on/off | Button 12 (click right stick) | R3 | Button 6 | V |
| Tactical map | Button 9 (middle, left) | Back | Button 12 | M |
| Control-loop scope | — | — | — | F3 |
| Next screen policy (policy-switching study only) | — (assign in Controls & calibration) | — (assign) | Button 13 | C |
| Squad commands (drones) | D-pad (cross pad, upper left) | D-pad | Buttons 7–10 | 1–4 |
| Pause | Button 10 (middle, right) | Start | Button 10 | Esc / P |

**Firefox and the Logitech Dual Action:** Firefox reports this controller with an incomplete mapping. D-pad up/down arrive on the axis that belongs to the right stick's up/down, and D-pad left/right and the right stick's up/down are not passed on at all. The game detects this, warns you, and uses a fallback: D-pad up/down give the wing's attack and defend orders, head look up/down is off, and form up and recall stay on keys 3 and 4 (or a button you assign). **Use Chrome or Chromium for full Dual Action support.**

In the game itself, Flight School, the HUD hints, the controls reference and the calibration screen all name controls the way the connected controller labels them, so with the Dual Action plugged in you'll see "button 8", not "RT". This also follows any remapping you make. The game handles both Chrome's mapping and Firefox's raw layout.

Other keys: **N** skips a Flight School lesson, **C** recenters the mouse stick,
and **F9** exports telemetry. Click the view to capture the mouse for mouse flight.

Throttle is *persistent*: it sets the speed the flight computer holds, as in
sim-style space games. It does not spring back the way Ace Combat's does.

## Cockpit voice

The browser's speech synthesis provides warning calls ("Over G", "Shields
down", "Hull critical", "Missile, missile", "Swarm inbound") and wing radio
acknowledgements when you give orders. Calls are prioritized, de-duplicated
and dropped when stale, so they never pile up. Toggle them under **Controls &
calibration → Settings**. On Linux, speech needs `speech-dispatcher` with a
voice installed; without it the game simply stays quiet.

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
- **Seeds and flying a scenario again.** The mission debrief shows the run's seed, settings and simulation version. **Fly this scenario again (same seed)** in the pause and game-over menus restarts the same scenario fresh; **Restart (new scenario)** moves on to the next seed. **Next mission seed** in the main menu picks the seed for the next mission (later missions continue from it), and `?seed=123` in the URL does the same at page load.
- **Every file records how to reproduce it.** Replays, telemetry exports, study bundles and Swarm Lab results all carry the seed, the settings and a *simulation version fingerprint* (`sim-…-cfg-…`): a hash of the simulation code and its tunables. A seed reproduces a fight only with the same version, so loading a replay recorded with a different version shows a warning. `analysis/analyze_study.py` also warns when bundles come from different versions.
- **Telemetry.** 10 Hz snapshots of every ship (position, velocity, attitude,
  health, controls, AI state) plus all events, exported as JSON (F9, or from the
  pause and game-over menus).
- **Deterministic replays.** Every mission is recorded as seed + settings +
  per-tick pilot controls + discrete actions. Watch it from the pause or
  game-over menu, or export and load `.json` replays. Cameras: chase, orbit,
  overhead tactical and cockpit, at 0.25×–8× speed. When the replay reaches the
  recorded end, it compares a state hash with the original run and shows
  **✓ deterministic**. `scripts/smoke.sh "&wing=8&comms=degraded&presim=40&replaycheck"`
  verifies this automatically: 8 drones, lossy comms and a scripted pilot
  replay bit-identically.
- **Counterfactual branches.** Pause a replay at any moment and choose
  **Take control from here**. You resume flying from the exact recorded state,
  and the branch (original prefix + your new input) is itself a deterministic,
  exportable recording. Use it for "what if I had overridden the wing here?"
  analyses.
- **Mission debrief.** Charts of hull/shield, g-load vs strain, force
  counts, and a wing-order timeline with operator commands and autonomous
  decisions marked. It also reports operator workload (commands/min).
- **One body + controller design.** The player, enemy AI and future drones are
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

**Drones won't fly into you.** Ships can now collide (damage grows with closing speed), so every drone runs a safety layer on top of its orders: it keeps a 40 m bubble around you, looks 2 s ahead and dodges sideways if its path would cross that bubble, and holds fire when you're near its line of fire. Without it, drones hit the pilot in up to a third of fights; with it, never (see [docs/FINDINGS.md](docs/FINDINGS.md), section 10). The debrief shows near misses and safety dodges.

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
defense against swarms. Adding it raised the drones' share of locust kills
from about 10% to about 70% in Swarm Lab.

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

**Main menu → Research study mode…** runs a ready-made within-subjects
protocol for human–swarm interaction experiments:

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
  re-simulated later to compute new metrics. Data is also auto-saved to
  localStorage.

**What were a participant's wing orders worth?** `scripts/counterfactuals.sh bundles/*.json > cf.json` re-simulates every trial with that person's wing orders removed, or with every order held 5 s, keeping their recorded flying. `python3 analysis/human_trust.py bundles cf.json` then reports each participant's trust record and suggested hold policy. Recorded flying can't react to the change, so these replays favour what actually happened; see docs/FINDINGS.md section 20 before using them for decisions.

Participants should complete Flight School first. `scripts/devtest.sh study`
runs a whole simulated session as a check.

Analyze bundles with `scripts/analyze.sh analyze_study bundles/*.json -o out/`
(pandas and SciPy, from `python/requirements.txt`). It writes tidy CSVs, per-condition means with 95% CIs,
within-subject main effects for the 2×2, and paired differences against a baseline
condition for any protocol.

**Writing it up?** [docs/RESEARCH_NOTES.md](docs/RESEARCH_NOTES.md) collects
the model equations, parameters, methodology, validation evidence, results to
date, limitations and suggested next experiments.
For a readable summary of the results, see [docs/FINDINGS.md](docs/FINDINGS.md).
What changed and when is in [CHANGELOG.md](CHANGELOG.md).

## Swarm Lab: headless experiments

Open <http://127.0.0.1:8000/lab/> or run `scripts/lab.sh "drones=0,4,8&orders=defend,attack&seeds=8&raiders=6&locusts=0"`.
The same query also runs in Python (`scripts/lab_py.sh "…"`, or `python -m swarmwars.lab` with `python/` on the path),
trials in parallel, with byte-identical results; see python/README.md. It is currently slower than the browser;
`swarmwars.analysis` gives the results as pandas DataFrames with SciPy statistics paired by seed.
The queries behind every published finding are in `lab/queries/`, one file per batch, with the reports built on them.

**▶ Watch any condition in 3D.** Every results row has a ▶ link that opens
the game spectating that exact trial with the chase, orbit, tactical or
cockpit camera, plus the tactical map (M) and swarm charts (F3). A check
verifies that the spectated trial reproduces the headless one exactly. You can
also open it directly:
`index.html?spectate&drones=12&order=screen&raiders=2&locusts=32&seed=1001`.

Each trial is a full simulation of the game: an AI proxy flies the crewed
leader, the drone wing holds a fixed order, and raiders and/or locusts attack.
Seeds are paired across conditions. The lab reports win and loss rates with
Wilson 95% CIs, time-to-win, drones lost, leader damage, drone kill share and
G-LOCs, and exports CSV/JSON. About 1 s per simulated engagement.

**Special modes** (query options for `lab/` or `scripts/lab.sh`; per-trial rows with `LAB_TRIALS=file`): `branchOverrides=1` re-runs each fight once per operator override with that override changed (trust calibration); `openLoop=1` replays the leader's recorded inputs with the orders removed or held (study-replay counterfactuals); `tempoShift=-4,-2,0,2,4` re-runs each fight with only the automation's screen decision moved by each shift in seconds (the value of tempo, FINDINGS §31); `ooda=1` adds each trial's OODA phase timestamps (detection, trigger, order, delivery, drones on station, swarm arrival). Optional models for the OODA studies: `trackPeriod` / `trackNoise` (the automation sees radar-like tracks instead of the truth) and `feint` (one locust group re-routes through the weakest disk after the split screen forms).

**Methodology note: common random numbers.** Every subsystem and agent
draws from its own keyed RNG stream (`world.stream('comms')`,
`raider:w:i`, `drone:i`, `leader`). Changing one factor, such as packet loss,
therefore can't perturb the random sequence everything else sees, and seed *i*
is a true paired replicate across conditions. An earlier version used one shared
stream, which made comms conditions look strongly different when they weren't.

Results with CRN (n = 16 paired seeds per cell, 8 drones, Wilson 95% CIs;
lasers-only drones):

| Scenario | Defend | Attack | Auto (adaptive) |
|---|---|---|---|
| 6 raiders: win | 81% [57–93] | **100%** [81–100] | **100%** [81–100] |
| 6 raiders: time-to-win | 126 s | 69 s | **61 s** |
| 2 raiders + 16 locusts: win | 56% [33–77] | 50% [28–72] | 62% [39–82] |

| C2 mode (auto, 2 raiders + 16 locusts) | Ideal | Degraded | Contested |
|---|---|---|---|
| Win | 62% [39–82] | 81% [57–93] | 88% [64–97] |

Paired analysis (the lab compares every cell with the baseline cell by seed,
using McNemar's exact test for wins and paired t-intervals for continuous
outcomes). Against 6 raiders, versus Defend:
- **Attack:** time-to-end −67.6 s [−93.5, −41.7], leader damage +14.2 [+4.2, +24.3],
  wins 3 vs 0 discordant pairs (p = 0.25).
- **Auto:** time −75.5 s [−97.8, −53.3], leader damage +16.1 [+6.7, +25.5].

Takeaways:
- **Robust: speed vs protection tradeoff.** Focus fire (Attack, or Auto
  choosing it) ends fights about a minute sooner, but drones that leave you
  to hunt let more fire reach the crewed ship. Defend keeps the leader almost
  untouched (3 damage) but is slow.
- **Not significant:** order effects against swarms.
- **Open question:** degraded comms *did not hurt* and trended better. One
  hypothesis is that latency damps the adaptive policy's order switching.
  Sweeps over radio range (300 m to ∞) were flat (75–81%). Worth a larger,
  pre-registered study.

### Screening against swarms

Measured with **lasers-only drones, before flak was added**. Against
2 raiders + 32 locusts with 12 drones (n = 20 paired seeds):

| | Defend | Screen | Adaptive (old: defend vs swarms) | Adaptive (new: screen vs swarms) |
|---|---|---|---|---|
| Leader lost | 70% | **5%** | 85% | 45% |
| Leader damage | 198 | **41** | 207 | 160 |
| Drones lost | 0.2 | 3.7 | 0.1 | 1.8 |
| Wins (swarm destroyed) | 10% | 0% | 5% | 15% |

Screen vs Defend, paired: survival 13 vs 0 discordant pairs, **McNemar p < 0.001**;
leader damage −157 [−193, −121]. Screening turns the drones into a
sacrificial shield. It protects the human very effectively but rarely
destroys the swarm. Survival and kills trade off, which is a key
crewed–uncrewed teaming question. Against raiders only, the new adaptive policy
is identical to the old one (Δ = 0 exactly, thanks to CRN).

## URL options

| Param | Effect |
|---|---|
| `?seed=N` | Fix the random seed |
| `?autostart` | Skip the menu and launch combat |
| `?school` | With `autostart`, launch Flight School instead |
| `?difficulty=trainee\|normal\|ace` | Set the difficulty |
| `?nobloom` | Disable bloom (faster on weak GPUs) |
| `?presim=N` | Fast-forward N simulated seconds (debugging) |
| `?wing=N` | With `autostart`, deploy N drones |
| `?views=scope,map` | Open the systems views at start |
| `?autonomy=adaptive` / `?comms=degraded` | Wing autonomy and C2 mode |
| `?replaycheck` | After `presim`, replay the run and verify determinism (`&wiggle` scripted input is implied) |

## Tests

```bash
scripts/check.sh   # everything below, plus the replay-determinism and Flight School checks
scripts/test.sh    # unit tests (physics, control, pilot model, input), headless Chromium
scripts/smoke.sh   # boots the game headless, prints an error/status report, saves .smoke/smoke.png
scripts/devtest.sh school   # "autopilot student" completes every Flight School lesson via the input layer
scripts/test_py.sh # Python port (python/): unit tests and bit-for-bit equivalence with the JavaScript
scripts/lab_compare.sh "<query>"   # the Swarm Lab query in the browser and in Python: outputs must be identical
```

**Continuous integration.** GitHub Actions (`.github/workflows/ci.yml`) runs on every push to `main` and every pull request: first the unit tests and a compile check of the analysis scripts, then the full `scripts/check.sh` suite in headless Chrome. The suite's logs and screenshots (`.smoke/`) are uploaded as a build artifact, so a failure can be inspected without rerunning it. The CI badge at the top shows the state of `main`.

**Lint.** A second workflow (`.github/workflows/lint.yml`, the Lint badge) runs two jobs. The first runs [Ruff](https://docs.astral.sh/ruff/) over the Python code with bug-finding rules only (undefined or unused names, f-string mistakes, syntax errors; see `ruff.toml`). Style rules are off on purpose, so the analysis scripts keep their compact style. The same workflow runs [mypy](https://mypy-lang.org/) (`mypy.ini`) at default strictness: annotated code is type-checked fully, so new Python modules should carry type hints, while the existing unannotated scripts are checked only for what can be inferred. To run both locally: `uvx ruff@0.8.4 check .` and `uvx mypy@1.13.0` (or `pip install ruff==0.8.4 mypy==1.13.0`).

The JavaScript gets the same two kinds of check, also in the Lint workflow:

- **[Biome](https://biomejs.dev/)** (`biome.jsonc`), the JavaScript counterpart of Ruff, with bug-finding rule groups only (correctness and suspicious: unreachable code, duplicate keys, `x == NaN`, constant conditions and the like). Formatting and style rules are off. Locally: `npx @biomejs/biome@1.9.4 lint .`
- **TypeScript's type checker on the plain JavaScript** (`tsc --checkJs`, `jsconfig.json`), the counterpart of mypy. Nothing is compiled or emitted; the game still runs as plain ES modules. Types come from inference, the existing JSDoc comments and `@types/three`. The code type-checks with no errors (the 141 recorded at first were fixed with JSDoc types on 2026-11-30), so `tests/tsc-baseline.txt` is empty and `scripts/typecheck.sh` fails on any type error. The baseline mechanism stays in case an error has to be accepted deliberately (`scripts/typecheck.sh --update` records it). Locally: `npm install --no-save typescript@5.6.3 @types/three@0.170.0`, then `scripts/typecheck.sh`.

**Code scanning.** A third workflow (`.github/workflows/codeql.yml`, the CodeQL badge) runs GitHub's [CodeQL](https://codeql.github.com/) security and quality queries over the JavaScript, the Python and the workflow files, on every push to `main`, every pull request and weekly. The vendored Three.js is excluded. Findings appear under the repository's Security tab and as pull request annotations.

## Is the browser fast enough?

Yes, for this scale. WebGL comfortably handles the cockpit, dozens of ships,
hundreds of asteroids, particles and bloom at 60+ fps. Large swarms (thousands
of agents) would need instancing, Web Workers or WASM. The simulation code is
plain JavaScript, so porting it elsewhere is also feasible. A Python port of the simulation, for
research with the Python data stack, is under way in [python/](python/README.md).

## Layout

See [AGENTS.md](AGENTS.md) for the architecture and conventions.

## License

MIT. See [LICENSE](LICENSE).
