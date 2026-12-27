# Swarm Wars II: A Research Testbed for Human Supervision of Drone Swarms — Full Report

**Technical report.** Unclassified; all scenarios fictional; simulation results obtained with an AI proxy for the human operator. Covers the platform, the method and the findings through the tenth experimental batch.

| | |
|---|---|
| **Author** | [AUTHOR NAME] |
| **Organization** | [ORGANIZATION] |
| **Report number, version and date** | [REPORT NUMBER], [VERSION], [DATE] |
| **Contact** | [CONTACT EMAIL] |
| **Distribution** | [DISTRIBUTION STATEMENT] |
| **Suggested citation** | [AUTHOR NAME]. *Swarm Wars II: A Research Testbed for Human Supervision of Drone Swarms — Full Report.* [ORGANIZATION] technical report [REPORT NUMBER], [DATE]. |
| **Code license** | [LICENSE] |

## Executive Summary

### Purpose

This report documents Swarm Wars II, an open research testbed, written in Python, for the study of human command of uncrewed drone wings in contested engagements, and the findings it has produced. The testbed targets a problem that defense acquisition and operations now face directly: one crewed operator, flying and fighting under physical stress, must supervise several uncrewed aircraft against threats that range from a few capable crewed fighters to swarms of cheap one-way attack drones. The decisive questions concern command and control: the allocation of authority between human and automation, the calibration of trust in overrides, the price a force places on each attritable drone, the effect of degraded links, and the value of decision speed.

### The platform

The testbed combines five capabilities in one deterministic simulation:

- **A physics-based engagement model.** Six-degree-of-freedom rigid-body flight at 60 Hz with closed-loop flight control, actuator saturation and G limits; proportional-navigation guidance; a turreted, proximity-fused flak weapon; and Reynolds-style swarm behavior with terminal homing for kamikaze drones.
- **A human operator model.** A first-order G-tolerance model produces greyout and G-induced loss of consciousness, during which the pilot can neither fly nor command.
- **A supervised drone wing.** Orders (attack, defend, form up, recall, screen), split screens against multi-direction attacks, a collision-avoidance safety layer, four levels of automation (manual, consent, veto, adaptive), and a command-and-control network with configurable range, latency, loss and mesh relay.
- **The Swarm Lab.** A headless experiment engine that sweeps any registered parameter across paired seeds and performs counterfactual re-runs: the same engagement with one decision moved in time, one override removed or shortened, or each automation decision held back in turn.
- **Study mode.** Counterbalanced protocols for human-participant experiments, with fixed seeds, workload ratings, objective workload indices and complete, verifiable replays; such experiments remain an avenue for future investigation.

Every engagement replays bit for bit on the same machine, every agent draws on its own random stream, every result carries a fingerprint of the simulation source code, and continuous integration enforces tests, linting and static type checking on every change.

### Principal findings

- **Weapon–threat match outweighs tactics and automation.** A turreted flak gun raised win rates against a locust swarm from 10–25% to 80–95%.
- **Screen depth decides survival.** A screen at 500 m rather than 220 m cut pilot damage from 114 to 2 points.
- **Fratricide yields to a safety layer.** A control-barrier safety bubble removed drone–pilot collisions that had occurred in up to a third of engagements, with an optimum radius of 25–40 m.
- **Multi-direction attacks demand split screens, at a drone cost.** A threat-aware split, applied only against three or more directions with at least eight drones, performed best across 7,680 engagements.
- **The price of a drone selects the policy, and operators can reveal their price.** Break-even points of λ ≈ 6.5 and λ ≈ 21 pilot damage points per drone separate three screening policies; a twelve-choice protocol recovers an operator's revealed λ within one policy band. *Rerun: break-even values not replicated.*
- **Override value depends on the operator, and counterfactual scoring measures it.** A trust record built from counterfactual re-runs picks per-operator override holds that match the hindsight optimum and beat the default.
- **Decision tempo has a kinematic threshold.** A three-second delay of the swarm response costs about 10 points pooled across 786 engagements; acting earlier gains nothing. Reactions to a new threat from a quiet posture carry most of the cost of delay. *Rerun: the pooled cost replicated; the asymmetry and the concentration in particular decisions did not.*
- **Adversary adaptation can backfire.** Mid-course feints help the defender by 18–20 points; only an attacker that changes its plan before the defender observes it gains (+10.4 points), and it gains through timing: the half that splits off arrives as a late second wave from between two screen disks. *Rerun: feints still backfired; the early split's harm did not replicate.*
- **The evidence changed the automation, and a transfer check bounded the change.** A pre-registered six-second hold on the automation's opening attack order, applied while no swarm lies in sight, cut cost by 27.7 points and now serves as the default. In the game's own wave cycle the rule never acts, and a variant applied to every wave cost 15.3 points, because any hold leaves the drones behind a merge that the raiders time on their own schedule. Follow-up tests excluded raider number and skill as the reason and traced the difference to how a fight begins. The hold repairs an expensive opening, with raiders already closing in when the wing first acts, provided the wing escorts the pilot while it waits; the game's waves never open that way. A laboratory finding needs a check in the full scenario before it generalizes.
- **A late wing needs a consistent lead.** With degraded links and a 2 s re-tasking delay, a forward escort tied to the drones' current tasks could not act at all. Dead-time compensation acts on the order instead: it raises the screen trigger by the distance the swarm closes during the delay. In a pre-registered test it cut the engagement cost by 95.5 points and pilot losses from 53% to 12%. In the game's own waves it cut cost by 17.6 points, and the automation now applies it by default whenever a re-tasking delay exists.
- **An order-dependent threshold made the automation chatter.** An "earlier trigger" tested in two earlier batches applied only under one order. It made the wing switch back and forth up to 200 times per engagement, so its small reported gains measured the chattering, not an earlier screen. This report corrects both results. A later audit of all decision logs found milder chatter in the swarm trigger itself, in 3–12% of three-direction engagements. Hysteresis removes it; a pre-registered non-inferiority test over 2,000 engagements bounded its cost below three points, and the automation now uses it by default.
- **A geometric detector counters the early split.** A rule that gives a disk to any bearing cluster appearing off every known axis cut the cost of an attacker's early split by 4.6 points on 960 fresh engagements, without false alarms in ordinary attacks. It now forms part of the default threat-aware split.

### Replication

All experiments were later rerun on fresh random draws, and not every finding held. Section 4.0 lists which; read the findings above with it.

### Recommendations

The testbed stands ready for (1) partner-supplied scenarios run in the open platform; (2) concept screening of automation and counter-swarm doctrine ahead of live test; and (3) professional education in decision science and human–autonomy teaming. Studies with human participants remain an avenue for future investigation.

## 1. Introduction

### 1.1 Motivation

Three developments shape current defense interest in human–swarm supervision. First, crewed–uncrewed teaming programs, such as the US Air Force's Collaborative Combat Aircraft, plan for a crewed fighter to direct several uncrewed aircraft. Second, recent conflicts show that inexpensive one-way attack drones in numbers can overwhelm defenses designed for a few expensive threats, and that expensive interceptors fare poorly in the resulting cost exchange. Third, policy, notably Department of Defense Directive 3000.09, requires appropriate levels of human judgment over the use of force, which places a human in or on the loop of increasingly fast engagements.

These developments converge on one person: a pilot who must fly, fight, tolerate G-load and command an autonomous wing at once. The questions that follow — how to share authority, how long an override should suppress the automation, how many drones a threat demands, what value a drone holds relative to the pilot, which decisions reward speed — call for measurement rather than intuition. Live trials measure slowly and expensively. Many simulations measure quickly but without the controls that make the answers trustworthy.

### 1.2 Approach

Swarm Wars II embeds a research platform in a cockpit flight simulation. The playable front end provides a realistic task for human participants; the headless research engine runs the identical simulation at scale with an AI pilot. A single codebase serves both, so a finding from the lab and an observation from a human study refer to the same model.

### 1.3 Scope of this report

Section 2 describes the platform. Section 3 sets out the experimental method. Section 4 presents the findings by theme. Section 5 draws implications for defense organizations. Section 6 discusses validity and limitations. Section 7 outlines future work. Appendices define terms and list the references the program draws on.

## 2. Platform Architecture

### 2.1 Overview

![Figure 1. Platform architecture.](images/fig-architecture.png)

*Figure 1. Platform architecture. The cockpit game, study mode and the headless Swarm Lab share one deterministic simulation core, beneath a common layer of provenance and quality assurance.*

The testbed is a Python package that runs on a desktop computer: NumPy and SciPy compute the simulation and statistics, pandas and matplotlib serve analysis and figures, and Panda3D draws the window. It installs with pip from the source repository. A fixed-step simulation loop advances the world at 60 Hz; rendering, audio and the heads-up display subscribe to simulation events and never alter simulation state. The headless Swarm Lab, the study protocols and the playable game all call the same simulation functions.

### 2.2 Flight model

Every vehicle flies as a rigid body with position, velocity, attitude quaternion and body rates, integrated by semi-implicit Euler at h = 1/60 s. A flight computer converts stick inputs into commanded body rates (rate loop gain 8 s⁻¹) and, with flight assist on, converts throttle into a commanded velocity along the nose (velocity loop gain 2.5 s⁻¹). Each body axis saturates at its actuator limit — main engine, retro thrust and lateral reaction-control thrusters — and a G limiter scales the total force. Lateral saturation produces visible sideslip. The model drops the gyroscopic term and decouples the rotation axes, a deliberate linear approximation that keeps behavior analyzable.

| Parameter | Crewed fighter | Raider (crewed) | Drone (uncrewed) | Locust (uncrewed) |
|---|---|---|---|---|
| Mass | 12 t | 9 t | 1.5 t | 0.4 t |
| Top speed (boost multiplier) | 140 m/s (×1.8) | 125 m/s (×1.6) | 170 m/s (×1.5) | 165 m/s (×1.4) |
| Main / lateral acceleration | 40 / 70 m/s² | 36 / 60 m/s² | 60 / 150 m/s² | 60 / 130 m/s² |
| G limit | 9 g | 9 g | 20 g | 15 g |
| Pitch / roll rate | 1.8 / 3.0 rad/s | 1.5 / 2.6 rad/s | 2.6 / 4.0 rad/s | 2.4 / 4.0 rad/s |

An energy-maneuverability analysis, computed directly from these parameters, yields sustained turn rates at top speed of 24°/s for the crewed fighter (limited by its pilot at 6 g), 28°/s for the raider, 51°/s for the drone and 45°/s for the locust. The drone out-turns the locust by a factor of 1.12 and the raider by 1.84; the crewed fighter turns at 0.53 times the locust's rate. These ratios explain much of the engagement dynamics: the pilot cannot out-maneuver a locust, and the drones can.

### 2.3 Human physiology

The pilot model computes the specific force felt in the body frame and combines its components into a load index weighted by direction (eyeballs-down dominant, with smaller contributions from fore–aft and lateral loads). A strain integrator accumulates load above a tolerance of 6 g (anti-G suit and straining maneuver) at a rate set by a 6 g·s onset constant and recovers with a 4 s time constant. Greyout appears as strain rises past 0.35. At full strain, the pilot suffers G-LOC: four seconds with zero control input, after which strain resets to 0.6. A separate integrator handles negative G and redout. A unit test confirms the expected 3.0 s to G-LOC at a constant 8 g.

![Figure 2. The cockpit during G-induced loss of consciousness, with the control-loop scope.](images/04-gloc-scope.png)

*Figure 2. The cockpit during G-LOC. The view goes dark and the G-strain indicator reads G-LOC, while the control-loop scope (right) plots commanded and actual pitch, roll and speed, and the load and strain traces that led to it.*

AI pilots of crewed ships use a G-aware stick limiter that caps commanded pitch rate by the available G budget at current speed and cuts throttle toward corner speed in hard turns. Before the limiter, AI pilots blacked out about 32 times per 180 s; afterwards, about zero.

### 2.4 Weapons and guidance

Missiles and locusts in their terminal phase use true proportional navigation with navigation constant N = 4. Gunnery uses a lead solution. The drones carry a turreted, proximity-fused flak gun (520 m/s muzzle velocity, 650 m range, ±57° cone, 10 m fuse, 14 m blast radius), added after the program found lasers ineffective against small head-on targets.

### 2.5 The adversary

The adversary fields two classes. Crewed raiders fly the same dogfight AI as other crewed ships (attack, break off, evade). Locusts fly as a Reynolds flock — separation, alignment and cohesion terms with a pursuit term — using lead pursuit in mid-course and proportional navigation within 450 m, and detonate by proximity. Every agent now computes its flocking terms from one snapshot taken at the start of the tick (Section 2.13). Scenario parameters set the number of attack directions, the angular spread between them, staggered launch times, the share of locusts in a main group, and a delayed swarm arrival. Optional adaptive behaviors let one locust group observe the wing and react: re-routing through the weakest screen disk, through the gap between disks, retargeting from the pilot to the drones, or splitting before the wing has seen it.

### 2.6 The drone wing

The wing executes five orders:

- **Attack:** engage a focus target, then the next.
- **Defend:** engage threats within 1.4 km of the leader or targeting it, assigned round-robin.
- **Form up:** hold a formation slot (wedge, line, column or ring) with velocity feed-forward and a proportional–derivative speed law.
- **Recall:** escort with weapons held.
- **Screen:** form a sunflower disk perpendicular to the threat axis, 500 m from the pilot, with each drone engaging the nearest hostile within 420 m of its slot.

The threat axis averages hostile bearings within 2.5 km, weighted by inverse distance (locusts at full weight, raiders at half), and smooths them over time.

![Figure 3. A Swarm Lab trial replayed in 3D: the drone screen engages a locust swarm ahead of the pilot.](images/06-swarm-screen-orbit.png)

*Figure 3. A Swarm Lab trial opened in the 3D viewer (seed 1003, 12 drones, screen order, 2 raiders, 32 locusts, ideal links): the pilot's fighter in the foreground and, far beyond it, the screen meeting the swarm. The viewer reproduces the headless run exactly.*

**Split screens.** Against multi-direction attacks, the wing clusters locust bearings every 0.5 s (45° gate, up to three clusters by default) and assigns each cluster a disk. Allocation rules include proportional allocation; a threat-aware rule that weighs each cluster's urgency (size divided by time to arrival) and filters clusters by size, arrival horizon and arrival overlap; a new-contact rule that grants a disk at once to a group first seen more than 4 s after the fight's first contact; a map rule that splits only against three or more significant directions with at least eight drones; and value-based rules that select a policy from an explicit drone price λ.

**Safety layer.** Every drone's controls pass through a safety layer after its mission logic. A control barrier function keeps each drone outside a 40 m bubble around the pilot (the condition 2r·v + α(|r|² − R²) ≥ 0, linear in velocity), and a two-second collision look-ahead triggers a sideways dodge. The layer also withholds fire when the pilot sits near the line of fire.

### 2.7 Levels of automation

| Level | Behavior |
|---|---|
| Manual | Orders come only from the operator. |
| Consent | The automation proposes an order; the operator approves by issuing it; the proposal expires after 10 s. |
| Veto | The proposal executes after 5 s unless the operator issues any order. |
| Adaptive | The automation selects orders itself every 0.5 s; any operator order suppresses it for an override hold (20 s by default). |

The adaptive policy forms up with no hostiles present, screens against four or more locusts within 1.8 km, attacks a raider the pilot has designated, attacks when raiders number no more than the drones, and otherwise defends. Since the sixth batch, the policy holds its opening attack order for 6 s while no locust lies within track range (Section 4.8.6). The hold acts in engagements that open with raiders in contact, as in the Swarm Lab and the study protocols; in the game's normal wave cycle the wing forms up before the first wave, so the hold never comes into play.

Optional models extend the automation: a re-tasking dead time per drone and order change, during which a drone continues its previous task and cannot fire; dead-time compensation that triggers the screen earlier (on by default whenever a re-tasking delay exists); an adaptive override hold that lengthens when the operator insists on an order; and a track picture in which the automation sees radar-like scans with noise rather than ground truth.

### 2.8 Command-and-control network

Orders travel as versioned messages. Each delivery succeeds with probability one minus the loss rate and arrives after a per-hop latency; with mesh relay, a node that adopts a newer version rebroadcasts it once. The leader retransmits every 2 s. Each drone acts on its own belief of the current order.

| Mode | Range | Latency per hop | Loss | Relay |
|---|---|---|---|---|
| Ideal | unlimited | 0 s | 0% | none |
| Degraded | 1.2 km | 0.6 s | 15% | mesh |
| Contested | 0.7 km | 1.0 s | 35% | mesh |

### 2.9 Measurement

Telemetry samples every ship at 10 Hz and logs every event (shots, hits, damage, destruction, missile locks, G-LOC). Collective-motion metrics — polarization, milling, dispersion and nearest-neighbor distance — track the wing and the swarm. Swarm Lab trials record outcome, time, pilot damage, drones lost, kills by source, order changes, re-tasking events, automation decisions with timestamps, per-group diagnostics for multi-direction attacks (first-seen, first-covered and arrival times, screening drones on each bearing, damage by group), and OODA phase timestamps (detection, trigger, order, delivery, on station, arrival).

### 2.10 The Swarm Lab

The Swarm Lab runs a grid of conditions (drone count × order or automation level × communications mode × one swept parameter) across a set of seeds, with other parameters held fixed. It reports win rates with Wilson intervals, paired differences against a baseline cell with exact McNemar tests and paired intervals, and machine-readable rows for every trial. A command-line tool and a Jupyter notebook drive it. Any trial opens in the 3D cockpit for visual inspection, and an automated check verifies that the visual run and the headless run agree exactly.

![Figure 4. Swarm Lab output for a demonstration run.](images/10-swarm-lab.png)

*Figure 4. Swarm Lab output for a six-seed demonstration run (12 drones, defend against screen, 2 raiders, 32 locusts): win and loss rates with Wilson intervals, and paired differences in pilot damage and drones lost against the baseline cell. The wide intervals reflect the tiny sample.*

Counterfactual modes exploit determinism:

- **Override branching:** re-runs an engagement once per operator override and treatment (ignored, or held for a different time).
- **Open-loop replay:** replays recorded pilot controls with recorded orders removed or shortened, as available for human study data.
- **Tempo shift:** moves the automation's first swarm decision by Δt.
- **Decision criticality:** holds each automation decision back in turn.
- **Mechanism logs:** record where and when raiders die and which order each screen decision replaced.

### 2.11 Study mode

Study mode runs within-subjects protocols with balanced Williams Latin squares and fixed per-position seeds, so every participant faces the same engagements in a counterbalanced order. After each trial, participants rate workload on the Raw NASA-TLX. The platform records a complete replay per trial, verified by state hash, and computes objective workload indices: commands per minute, proposal response latency, approval, veto and expiry counts, and stick-activity measures (RMS deflection per axis, fraction of time deflected, and stick reversals per minute). Built-in protocols include:

- **Autonomy × communications (2×2):** manual vs adaptive automation crossed with ideal vs degraded links.
- **Levels of automation (four levels):** manual, consent, veto and adaptive, with trials starting at a later wave.
- **Revealed drone value:** twelve trials across six attack types; before each, the participant chooses a screening policy shown with its measured pilot damage and drone losses; a variant allows mid-fight policy switching.

Analysis scripts compute within-subject effects, score each participant's orders counterfactually from replays, and estimate revealed drone values with profile-likelihood intervals.

### 2.12 Reproducibility, provenance and quality assurance

- **Determinism.** The simulation behaves as a pure function of seed, settings, per-tick pilot controls and discrete pilot actions. A state hash (FNV-1a over tick, random-number state, and every ship's pose and hull) verifies replays.
- **Common random numbers.** Each agent and subsystem draws from its own keyed stream, so a seed forms a true matched replicate across conditions.
- **Provenance.** Every replay, telemetry file, study bundle and lab result carries a fingerprint of the simulation source files and configuration; replays warn on a mismatch.
- **Continuous integration.** Every change runs unit tests, scripted gameplay tests (including an autopilot that flies every training lesson through the real input layer), golden-output tests that pin the simulation's results, replay-determinism checks, study-protocol checks, counterfactual-branch checks, spectate–lab equivalence, linting and type checking (Ruff, mypy), a package build and CodeQL code scanning.

### 2.13 Implementation history and reproduction

The program began as a JavaScript application in a web browser, and the findings in Section 4 come from that version unless a passage says otherwise. A Python port then reproduced it bit for bit: full reruns covered 15 of the 27 experiment batches, and sampled or targeted reruns covered the rest, apart from a few early jobs run on settings never committed. That stage of the code (commit a3de28c) reproduces the published results exactly.

The platform later moved to NumPy's mathematical functions and random-number generator and to NumPy and SciPy statistics, so a seed now plays a different battle and the results reproduce statistically. A seeded 10% sample (268 jobs, 28,969 trials, 4,196 comparisons across 26 batches) gave p < 0.05 in 3.7% of comparisons, and none survived the Benjamini–Hochberg correction at 5%. The one study rerun in full on the new generator, on seed heterogeneity (Section 3.4), reached the same conclusion about seeds. A later change updates the flocking rules synchronously with vectorized arithmetic; it became the default after paired tests (400 and 600 pairs) found no effect on engagement time, pilot damage or drones lost beyond chance.

All experiments were subsequently rerun in full on version 0.0.4; Section 4.0 reports the outcome.

## 3. Experimental Method

### 3.1 Cost metric

Most comparisons use a single engagement cost, J(λ) = D + λ·L, where D denotes the damage the pilot's ship takes over the engagement (in points; the ship carries 100 points of regenerating shield and 100 points of hull) and L the number of drones lost. The parameter λ states, in pilot damage points, what the force will pay in pilot risk to save one drone. Reports use λ = 10 by default (written J(10)) and examine other values where the policy choice depends on them. Negative differences favor the first-named condition.

### 3.2 Paired inference

Each condition runs on the same seeds. Binary outcomes (win, pilot survival) use exact McNemar tests on discordant pairs; continuous outcomes use paired 95% intervals (computed with NumPy and SciPy); proportions use Wilson intervals. Because each agent draws on its own random stream, a change to one setting perturbs only the parts of the engagement that the setting actually affects.

### 3.3 Pre-registration

Every study since the staggered-attack experiments states, in a public file and before any of its seeds run, the design, the seed range, the primary hypothesis with its test, secondary analyses, and any decision rule that would change the platform's defaults. Reports label each result as confirmed, not confirmed or reversed against its registration, and identify unregistered observations as leads.

### 3.4 Replication and seed heterogeneity

Early in the program, two seed sets disagreed on a trust-calibration comparison by more than their intervals suggested (+21, −26 and −2 points on three sets). A dedicated pre-registered study then ran 31 fresh blocks of 40 seeds (1,240 seeds). Spread between blocks matched chance (Q = 34.9 on 30 degrees of freedom, p = 0.25, in a rerun of the whole study on the current random-number generator; the original run gave Q = 35.4, p ≈ 0.23); run order, seed contiguity and seed magnitude had no effect; and random-number checks over 20,000 consecutive seeds found no defect. The program attributes the earlier conflict to sampling noise in a heavy-tailed outcome (per-seed standard deviation of a paired difference near 76 points, hence a standard error near 12 points per 40 seeds) combined with attention to extreme cells. The resulting rule: an effect selected from a grid requires confirmation on a fresh seed set chosen in advance, and effects under about 20 points from a single seed set count as provisional.

### 3.5 Counterfactual measurement

Determinism turns each engagement into a controlled experiment on itself. To value an override, the lab re-runs the engagement from the start with only that override ignored or held for a different time; the difference in J gives the override's value. To value tempo, it moves one decision in time. To map decision criticality, it holds each decision back in turn. A zero-size intervention reproduces the factual engagement exactly, and automated checks enforce that property.

### 3.6 The AI proxy

The Swarm Lab replaces the human pilot with an AI pilot of skill 0.6 that respects human G limits. Findings therefore describe the swarm and its policies under a competent, non-strategic leader. They do not predict human performance; study mode exists for that purpose.

## 4. Findings

### 4.0 Replication on version 0.0.4: read this first

After the program's experiments were complete, all of them were run again on version 0.0.4 (2,882 laboratory jobs, none failed), with the same designs, seed numbers and analysis scripts and the defaults in force at each experiment's first run. A seed now draws different random numbers, so this is a replication on fresh randomness. It was not separately pre-registered; the original primary tests were applied unchanged. Condition by condition the two data sets agree: of 41,486 paired tests 4.5% had p < 0.05, and none survived the Benjamini–Hochberg correction. The conclusions did not all agree.

| Finding | On the rerun |
|---|---|
| Flak, screening, screen depth, the safety layer | Replicated |
| Attacks from several directions defeat a single screen; splitting helps | Replicated |
| The gate of four drones per disk; the new-contact rule at game ranges | Replicated |
| The map rule beats the gate / beats the threat-aware split against two directions | First replicated; second **not** |
| Three-way attacks make single-screen wing sizing scale worse than split sizing | **Not replicated** (exponents 0.68 and 0.62) |
| Break-even drone prices of λ ≈ 6.5 and 21 | Order of the three policies replicated; values **not** (about 2–9 and 30–44) |
| A re-tasking delay doubles pilot losses | **Not replicated** (23% to 26%); acting earlier still helps |
| Best override hold depends on the operator; the policy-level trust record | Replicated; one-at-a-time scoring lags by less |
| A three-second delay costs about 10 points (pooled) | Replicated (9.5 [3.4, 15.7]) |
| Asymmetry of the tempo curve without a re-tasking delay | **Not replicated**; it reappears with a 2 s delay |
| The cost of delay concentrates in the move to the screen | **Not replicated** |
| Mid-course feints help the defender | Replicated, by about half as much |
| An early split hurts the defender | **Not replicated** (+2.5 [−8.1, +13.0]) |
| The new-axis detector | One of its two tests passes on each run; pooled gain holds (3.0 [0.5, 5.6]) |
| Opening hold, dead-time compensation, trigger hysteresis, and the hold's failure to transfer | Replicated |

Read the results that follow as first obtained. Where this table says **not replicated**, do not rely on them. Several of those had passed pre-registered tests, so a single confirmation in this program should be treated as provisional.

The findings report gives the outcome for each of the 59 findings, with intervals (`docs/FINDINGS.md`, section 39). The data of both runs are archived together.

### 4.1 Baseline trade-offs: orders, screening, weapons, automation and links

**Speed against protection.** Against six raiders with eight drones, the attack order ended fights about 68 s sooner than defend (Δtime −67.6 s [−93.5, −41.7]) at a cost of about 14 more pilot damage points (+14.2 [+4.2, +24.3]). The adaptive policy behaved similarly to attack (Δtime −75.5 s; Δdamage +16.1). Focus fire buys speed with pilot exposure.

**Screening.** Against two raiders and 32 locusts with twelve drones and lasers only, a screen on the threat axis cut pilot losses from 70% to 5% (McNemar 13/0, p < 0.001) and pilot damage from 198 to 41 points, at the cost of 3.7 drones per fight and of mission completion: screened fights ran to time. Screening converts drones into a sacrificial shield and defines a clear trade-off between pilot survival and mission effectiveness.

**Weapon–threat match.** Lasers perform poorly against small kamikaze targets closing head-on at roughly 400 m/s. Adding the flak gun changed outcomes more than any order or automation level:

| Order | Drone share of kills | Win rate | Pilot lost |
|---|---|---|---|
| Defend | 12% → 73% | 10% → 80% | 70% → 0% |
| Adaptive (screen against swarms) | 5% → 62% | 25% → 95% | 45% → 5% |
| Screen | 2% → 68% | 0% → 0% | 5% → 0% |

![Figure 5. Pilot losses with and without drone flak, by order.](images/fig-flak.png)

*Figure 5. Weapon–threat match. Flak on the drones nearly eliminated pilot losses under every order.*

Before flak, wing size gave little: the win rate saturated near 25% from 16 drones upward. The platform now fits flak by default.

**Automation level.** Across manual, consent, veto and adaptive automation, protection rose with the level of automation in a significant dose–response. Veto tended to outperform consent when the simulated operator responded slowly, a trend that has not reached significance.

**Communications.** Sweeps of latency, loss and range produced no detectable effect on outcomes in these scenarios. The program attributes the null in part to low-bandwidth tasking: orders carry little information and change rarely. Richer per-drone tasking should increase sensitivity.

### 4.2 Screen geometry and the safety layer

**Screen depth.** A reactively deployed screen placed 500 m from the pilot instead of 220 m cut pilot damage from 114 to 2 points (Δ −113 [−133, −93], n = 40). The result replicated in a harder scenario, where pilot losses fell from 75% to 5% (p < 0.001). A deeper screen starts the defense earlier and gives each drone more time to engage. A two-stage screen that deploys long and then contracts gave no robust additional benefit.

**Fratricide.** Before the safety layer, drones collided with the pilot in 22–35% of fights. The safety bubble with look-ahead removed every contact (p ≤ 0.004) with no significant change in wins or damage. The bubble radius shows a narrow optimum between 25 and 40 m: at 100 m, the bubble pushed drones so far from the pilot that pilot losses rose from 8% to 32% (p = 0.006). The episode illustrates a general lesson: simulation exposes design problems such as fratricide far more cheaply than flight test.

### 4.3 Multi-direction attacks and the split screen

**The single screen fails against several directions.** Swarms attacking from three directions raised pilot damage by 45–80 points against a single screen (Δ +44.9 [+26.3, +63.4] and +79.7 [+44.8, +114.5], n = 40). Across 12,480 paired engagements, the single screen left a floor of pilot losses that more drones barely lowered, and the wing size needed for a 50% win rate scaled with the 0.84 power of swarm size, against 0.71 with a split screen. *Rerun: the damage replicated; the difference in scaling powers did not.*

**Splitting rules.** Splitting the screen across directions protected the pilot but cost kills and drones, with a cost that depends on drones per disk. Splitting by urgency (group size divided by time to arrival) outperformed splitting by size: the threat-aware split reduced pilot damage by 26–50 points relative to a single screen in all four simultaneous-attack scenarios tested. Filters that skip later waves or small groups saved drones but let those groups through (+31 and +17 damage). A gate that splits only when each disk receives at least four drones saved pilots at every wing size against three directions (pre-registered; pilots saved/lost 89/25, p ≈ 10⁻⁹; ΔJ(10) −8.7 [−13.6, −3.8]). *Rerun: threat-aware splitting and the gate replicated.*

**The map rule.** A rule chosen from the scaling map — split, threat-aware, only against three or more directions and only with at least eight drones — performed best of all rules tested (pre-registered, 7,680 engagements). Against two directions it wasted no drones (ΔJ(10) −3.6 relative to the threat-aware split); against three it matched the threat-aware split; and it beat the gate of four by 10.5 points. A follow-up found no need for a small-wing exception (ΔJ(10) −0.1 [−3.9, +3.7] at eight drones). *Rerun: the gain over the gate replicated; the gain over the threat-aware split against two directions did not (−1.6 [−5.1, +1.9]).*

**Wing-size scaling.** Against a single-direction swarm, the win rate rose sharply with wing size: one four-drone step added 60–82 percentage points at the threshold. The drones needed grew more slowly than the swarm (roughly as locusts^0.68). By 12–16 drones the pilot faced little risk; additional drones only shortened fights and reduced drone losses. Drone losses grew with swarm size rather than wing size (≈ 0.064 · locusts^1.13 · drones^−0.26). The wing's collective motion showed no phase transition. A cost per drone fielded placed the best wing at 12–16 drones against both one and three directions.

### 4.4 The value of a drone

**Break-even prices.** Expressing the trade-off as J(λ) makes the best policy a function of λ. The urgency split minimized cost below λ ≈ 6.5, the threat-aware split between about 6.5 and 21, and a single screen above. The break-even points replicated on a second seed set (6.5 against 6.4; 18.8 against 23.5). A rule that priced each group separately, with linear marginal models of pilot damage avoided and drones lost, performed worse than the threat-aware split at λ = 20 and λ = 40. The game therefore keeps a three-way selector. *Rerun: not replicated in value (urgency to threat-aware 1.8 and 9.1; threat-aware to single 30 and 44 on the two seed sets).*

**Timing, not size, drives the savings.** The threat-aware split saves drones by declining to split for groups that arrive later, not by ignoring small groups (timing filter alone against the urgency split: −1.08 drones [−1.33, −0.83] on fresh seeds). The window that defines "arriving together" acts as a single price knob from the urgency split to a single screen.

**Revealed preference.** The revealed drone-value protocol presents each participant with twelve attacks; before each, the participant chooses among three screening policies, each shown with its measured pilot damage and drone losses. A multinomial logit model, P(k) ∝ exp(−β·J_k(λ)), estimated by maximum likelihood with a profile-likelihood interval, yields the λ the participant acts on. Parameter recovery with 16,800 simulated operators showed that twelve choices place a consistent operator within one policy band, that noisy choosers need many more choices, and that values above about 42 admit only a lower bound. The protocol also asks for a stated λ, which permits a direct comparison of stated and revealed values.

**Design-point limits.** Attempts to add an attack type whose break-even falls between λ = 12.75 and 20.75, to sharpen the instrument, failed: single-attack break-evens proved too noisy (one candidate's 16.25 did not replicate; another landed at 28 instead of 13–21). Narrowing that gap would require several hundred seeds per policy or a different instrument.

### 4.5 Staggered attacks and the new-contact rule

When locust groups launch at staggered times, the timing filters that save drones in simultaneous attacks let later waves through. A late-release rule (grant a disk once a later group comes within 10 s of arriving) failed in a pre-registered test of 1,440 paired engagements (ΔJ(10) −1.0 [−3.0, +1.0]), because later waves first appear only about 11 s out. A new-contact rule fixed the problem: grant a disk at once to any group first seen more than 4 s after the fight's first contact, and keep the timing filters for groups visible from the start. A pre-registered confirmation across the game's 1.8–2.6 km spawn range cut pilot damage and pilot losses against staggered attacks (ΔJ(10) −2.8 [−5.0, −0.7]; pilots saved/lost 29/14, p = 0.032) and left simultaneous attacks identical in 2,871 of 2,880 engagements. A longer detection range added nothing. The rule now runs by default.

### 4.6 Order switching, override holds and trust calibration

**Re-tasking dead time.** A re-tasking delay of two to five seconds per order change more than doubled pilot losses (13% to 31%, p < 0.001, n = 120), because drones re-tasked just as the swarm arrived. Triggering the screen earlier by the distance the swarm closes during the delay (a 230 m/s lead) recovered much of the loss (31% to 23%, p = 0.004). Both effects pointed the same way on independent seeds, the delay's harm at p = 0.066 (26% to 42%) and the lead's benefit at p = 0.012 (42% to 31%). *Rerun: the harm did not replicate (pilot lost 23% to 26%); the lead still helped.*

**Override hold.** Under adaptive automation, an operator order suppresses the automation for a hold period. Simulated operators of three types — panicky (orders defend when hit), erratic (random orders) and anticipatory (screens early) — revealed that the best hold depends on the operator. For purposeful operators, a 20 s hold beat 2.5 s decisively (the pilot died in 64 fights only under the shorter hold and in 23 only under 20 s; p < 0.001). For the erratic operator, the shortest hold worked best (+11.5 J per 10 s of hold); at a 40 s hold, the erratic operator raised pilot losses from 13% to 33%. A dwell-time model explains the pattern: the optimal hold sits at a boundary, long when switching costs exceed the harm of the wrong order and short otherwise, and never shorter than the time an order needs to take effect.

**Adaptive hold.** A hold that lengthens when the operator insists on an order and shortens otherwise did no better than the fixed hold it started from (ΔJ +0.4 [−0.6, +1.3] from 20 s; +1.5 [−0.3, +3.3] from 2.5 s; 1,080 paired fights each). A single fight supplies too little evidence, and insistence misleads for operators whose useful orders occur rarely.

**Counterfactual trust records.** Re-running each override with and without it yields an accurate, additive estimate of its value (per-override estimates matched whole-policy runs within 3 J). With 400 engagements per operator, a trust record scored at the level of the operator's whole pattern of overrides proved calibrated (slope 1.02, correlation 0.89, against 0.67 and 0.56 when scored one override at a time) and selected hold policies that matched the hindsight optimum (test J 136.6 against 135.7) and beat the 20 s default (145.3). With only 80 training engagements, the differences between policies drowned in estimation error. *Rerun: replicated (policy-level slope 1.22, correlation 0.96; per-override 0.97 and 0.85).*

**Scoring human operators from replays.** Human study data offer replays, not live re-runs, so the pilot's recorded flying cannot react to a changed order. Open-loop replays make any change look 12–16 J worse than its true effect (correlation 0.78 with true counterfactuals across cells). After a bias correction estimated in the lab, the replay-based trust record selected hold policies as well as true counterfactuals did (test J 136.1 against 136.6) and beat the default.

### 4.7 Mid-fight policy switching

A study variant lets the operator switch the screening policy during an engagement. The switches record and replay exactly. With simulated pilots, neither a sensible switching strategy (switching on a new wave: −3.6 [−8.5, +1.4]) nor an erratic one (+1.0 [−1.0, +3.1]) changed outcomes significantly, which leaves the question of human switching behavior to the human study.

### 4.8 The Boyd Cycle: measuring the human–swarm decision loop

The program operationalized John Boyd's observe–orient–decide–act loop in line with Brehmer's argument that the model requires explicit delays to become testable. It measured phase times, ran counterfactual tempo experiments, degraded the automation's observations, and introduced an adversary that orients.

#### 4.8.1 Phase timing

In a late-swarm engagement (eight drones, four raiders, 32 locusts arriving 25 s in), the automation's swarm response showed these median phase times from first detection: detection to trigger 3.8 s; trigger to order 0.2 s; order to delivery 0.0 s with ideal links (1.3 s degraded); delivery to on station 7.6 s; detection to first locust arrival 14.2 s. The decide phase takes almost no time; the act phase (repositioning) dominates.

#### 4.8.2 The value of tempo

Moving the automation's first screen decision by Δt, with everything else identical, produced an asymmetric cost curve (pre-registered asymmetry A = +23.2 [+5.6, +40.8], confirmed). Advancing the decision gained nothing; delaying it cost little up to about 1 s and then jumped (+3.1 s: +20.2 [+9.4, +30.9]; +4.1 s: +20.1 [+9.2, +31.0]). The cost sets in when the delay exceeds the one to two seconds of slack between screen completion and swarm arrival: the threat's kinematics, not any enemy cognition, set the required tempo. *Rerun: not confirmed without a re-tasking delay (A = +6.8 [−11.9, +25.4]); confirmed with a 2 s delay (+17.2 [+1.2, +33.3]).*

![Figure 6. Cost of moving the automation's first screen order.](images/fig-tempo.png)

*Figure 6. The value of tempo (first seed set). Advancing the swarm response buys nothing; delaying it costs once the delay exceeds the slack before the swarm arrives. A re-tasking delay of 2 s removes the slack and moves the onset earlier.*

Replications found smaller effects (+10.0 and +5.3 on two further seed sets). Pooled over 786 engagements on three seed sets, a 3 s delay costs +10.2 [+4.4, +16.0]. The cost depends on the order the screen replaces: delaying a screen that replaces the defensive escort cost +41.0 [+18.0, +64.0], while delaying one that replaces an attack cost nothing (−0.4 [−9.2, +8.3]). Even where J(10) showed no significant change, a delay raised pilot losses (44 lost against 17 saved, p = 0.0007) while saving drones. Against a swarm with no raiders, where the wing always leaves the escort for the screen, a 3 s delay cost +128.9 [+117.6, +140.3] (87 pilots lost against 2 saved), the costliest delay the program has measured.

*On the rerun (Section 4.0): without a re-tasking delay no shift changed the cost detectably; with a 2 s delay, delays of 2–4 s cost 12–14 points. The pooled cost of a 3 s delay over three seed sets replicated (+9.5 [+3.4, +15.7]).*

#### 4.8.3 Decision criticality

Holding each automation decision back by 3 s in turn (571 decisions in 200 engagements) confirmed the pre-registered hypothesis that the cost of delay concentrates in the move to the screen (move to screen minus other decisions: +19.3 [+4.1, +34.5]). The most critical decisions react to a new threat from a quiet posture:

| Decision | Count | ΔJ(10) when held 3 s |
|---|---|---|
| Form up → defend (a new wave after a lull) | 16 | +80.6 [+28.3, +132.9] |
| Defend → screen | 26 | +61.1 [+26.0, +96.2] |
| Attack → screen | 187 | +2.3 [−9.2, +13.8] |
| Screen → attack (after the swarm) | 90 | +2.0 [−3.0, +7.0] |
| Defend → attack (the opening decision) | 200 | −24.2 [−41.5, −6.9] |

![Figure 7. Cost of holding each type of automation decision for three seconds.](images/fig-criticality.png)

*Figure 7. Decision criticality. Each automation decision held back 3 s in its own re-run; reactions to a new threat from a quiet posture carry almost all of the cost.*

Decisions that end a phase carry no cost of delay. The opening decision showed the opposite sign: holding it improved the outcome, a lead the program then tested directly (Section 4.8.6).

*On the rerun (Section 4.0): the criticality contrast was not confirmed (move to screen minus other decisions −0.6 [−16.9, +15.6]). Form up → defend stayed costly (+76.6 [+26.0, +127.2]); defend → screen (+44.1 [−5.8, +94.1]) and the gain from holding the opening decision (+0.8) did not hold.*

#### 4.8.4 Observation quality

When the automation acted on radar-like tracks — scans every one or two seconds with 25 m Gaussian noise and constant-velocity extrapolation between scans — the three principal conclusions survived at a 2 s scan: screen rather than defend (ΔJ(10) −28.5), split rather than single screen against three directions (−28.7), and the new-contact rule against staggered attacks (−7.9), all with intervals excluding zero.

*On the rerun (Section 4.0): the split screen and new-contact results survived again; screen against defend did not reach significance even on true positions (−6.7 [−18.4, +4.9]).*

#### 4.8.5 An adversary that orients

The program gave one locust group the ability to observe the wing and react, and pre-registered the hypothesis that such adaptation would hurt the wing. The results reversed it:

| Adversary behavior | ΔJ(10) vs no adaptation |
|---|---|
| Re-route through the weakest disk (pooled over decision delays) | −20.0 [−25.4, −14.5] |
| Re-route through the gap between disks (pooled) | −18.4 [−25.5, −11.3] |
| Retarget from the pilot to the drones (pooled) | −4.8 [−10.6, +0.9] |
| Split half the group before the wing observes it (two seed sets pooled, 320 engagements) | +10.4 [+3.8, +17.0] |

A mid-course re-route amounts to a detour that costs the attacker transit time against a wing that re-evaluates every half second; the faster the enemy re-plans, the more it gives away. Retargeting the drones trades drones for pilot damage and nets nothing at λ = 10. Only the early split, which acts before the defender's observe phase rather than after its decide phase, hurt the defender. Committing the wing's disks to their groups did not make the wing more exploitable (interaction −5.8 [−12.1, +0.6]). Two counters to the early split — permitting a fourth bearing axis and holding a two-drone reserve — failed: the fourth axis changed nothing (interaction −0.3 [−6.1, +5.4]), and the reserve absorbed the split's cost but cost as much on its own (+8.4 without a split).

![Figure 8. Effect of four adversary adaptations on the defending wing.](images/fig-adversary.png)

*Figure 8. An adversary that orients. Mid-course re-planning helps the defender; only the split made before the wing observes the group hurts it.*

A group-by-group trace, with the re-routing half tagged as its own group, then located the harm (320 engagements):

| Group | Pilot damage | Drones on its bearing while inbound | Arrival (s) | Killed by drones |
|---|---|---|---|---|
| No split: the last group (16 locusts) | 17.6 | 6.1 | 19.4 | 8.7 |
| Split: the half that stayed (8) | 9.3 | 5.4 | 18.6 | 4.6 |
| Split: the half that re-routed (8) | 13.6 | 4.3 | 32.1 | 3.4 |

The re-routed half arrives about 13 s after every other group, from a bearing between two disks (87° off the first group's axis instead of 113°), with fewer screening drones on its bearing, and does more damage per locust than any other group. The two halves together do 5.3 [+0.1, +10.6] more damage than the whole group did, and the other groups also do somewhat more because the split draws drones away. The early split therefore works as a staggered attack: it turns one wave into two, and the second arrives after the screen has spent itself on the first. That pointed toward the new-contact rule, which already protects against staggered waves, as the natural counter, rather than more axes or reserves.

The new-contact rule cannot see the late half, however. Its locusts appear with their group, and in a structural check the rule changed nothing in 80 of 80 engagements. The program therefore built a detector that works on geometry. When the wing first splits its screen, it remembers the bearing clusters present. A later cluster lying more than 45° from all of them, with its nearest locust still beyond 1 km, counts as a new contact and receives its own disk. The detector runs with a fourth screen axis enabled. Two simpler detectors failed during development, on seeds excluded from the test. One tracked each locust's bearing drift and the other its heading off the pilot. Both flagged more than half the locusts in ordinary attacks, because locusts leading a manoeuvring pilot turn by angles as large as the detour's, about 37°.

On 320 fresh engagements the detector fired in 228. It cut the late half's damage from 14.9 to 11.9 points and the total cost by 4.1 points, but the interval included zero ([−9.8, +1.7]), so the pre-registered primary failed. Against the four-axis setting alone, pilot damage fell by 4.4 [−8.5, −0.2]. It raised no false alarms of consequence: −1.1 [−3.6, +1.5] against three simultaneous groups and −0.2 [−2.3, +1.8] against a staggered attack. By the decision rule the detector stayed off pending a larger replication.

That replication ran on 960 fresh engagements and confirmed the gain: −4.6 [−7.7, −1.5] points, with pilot damage −5.8 [−8.8, −2.8]. Pooled over both tests (1,280 engagements) the gain comes to −4.5 [−7.2, −1.8]. The detector fired in 705 of 960 engagements. It again raised no false alarms of consequence: −1.3 [−4.4, +1.8] with no feint and +0.1 [−1.7, +1.9] against a staggered attack. By the pre-registered decision rule the detector, with four bearing clusters, now forms part of the threat-aware and value split rules by default. Explicit settings restore the earlier behavior (Section 2.13 covers exact reproduction).

![Figure 9. Arrival time and pilot damage by locust group.](images/fig-early-split.png)

*Figure 9. How the early split hurts. The re-routed half arrives last and uncovered; marker area indicates the number of locusts in each group.*

*On the rerun (Section 4.0): the mid-course adaptations again failed to hurt the wing (weakest disk −9.9, gap −12.3, attacking the drones −11.1). The early split did not hurt detectably (+5.3 [−2.0, +12.6] pooled), although the re-routed half again arrived last. The detector passed its first test (−4.7 [−8.9, −0.4]) and failed its replication (−2.5 [−5.5, +0.6]).*

#### 4.8.6 The opening hold

The decision-criticality map suggested that the automation commits its drones to the raiders too early. A pre-registered test of a 3 s hold on the opening attack order did not confirm a benefit (−8.4 [−20.4, +3.5]), but its dose–response showed larger gains for longer holds. A second pre-registered test of a 6 s hold, applied only while no locust lies within track range, confirmed the effect and met the decision rule for adoption:

| Engagement | ΔJ(10), 6 s hold vs none |
|---|---|
| Late swarm (primary; 400 engagements) | −27.7 [−39.6, −15.8] |
| Raiders only | −32.7 [−41.9, −23.5] |
| Swarm present from the start | 0 (all 200 engagements identical) |
| Three attack directions | 0 (all 200 engagements identical) |

Mechanism logs located the gain: the pilot's damage from raiders fell from 35.9 to 7.3 points per engagement, while the drones killed fewer raiders in the first 25 s (1.71 against 2.46) and, against raiders alone, made their kills farther from the pilot (median 812 m against 574 m). The pattern fits drones that escort the pilot through the raiders' first pass rather than flying out to meet them; the program has not yet traced the raiders' own maneuvers to confirm that reading. Without the "no swarm in sight" condition, the hold leaned harmful when a swarm attacked from the start, which justifies the condition. The automation now applies the rule by default; a single setting restores the earlier behavior (Section 2.13 covers exact reproduction).

![Figure 10. Opening-hold dose-response and its pre-registered confirmation.](images/fig-opening-hold.png)

*Figure 10. Holding the opening attack order. Gains grow with the hold up to about 6 s, where a pre-registered test on fresh seeds confirmed them.*

**Transfer to the game's own waves.** A new test harness runs the game's combat scenario — raider waves spawned 1.8–2.6 km away after a short lull, with a locust swarm in every third wave — with the player's ship flown by the Swarm Lab's AI pilot. Across 400 runs to the end of the first swarm wave, the default rule never acted: outcomes matched the no-hold condition in all 400 runs, because the wing's first decision in the game calls for forming up, not attacking. A pre-registered variant that holds every attack following a form-up — the start of each wave — cost the wing +15.3 [+3.9, +26.7] and cleared the first swarm wave less often (44% against 52%). By the pre-registered rule, the default stays as adopted. The benefit therefore applies where an engagement's first decision calls for an attack, as in the Swarm Lab and the study trials.

![Figure 11. Opening-hold effect in the Swarm Lab and in the game's own waves.](images/fig-hold-transfer.png)

*Figure 11. Transfer of the opening hold. The rule helps where the first decision calls for an attack, never acts in the game's wave cycle, and hurts when extended to every wave.*

**Why a per-wave hold hurts in the game.** A per-second trace of the same 400 seeds compared no hold with per-wave holds of 2, 4 and 6 s. Each run matches the no-hold run until its first hold, which begins at the start of wave 1 in every seed. The raiders' approach does not depend on the wing. In every arm the nearest raider stands 2.1 km away when the automation first recommends an attack, 1.3 km at 3 s, 0.55 km at 6 s and 0.17 km at 8 s. With no hold, the drones meet the raiders already attacking: 43 of 400 runs record pilot damage in the 30 s after the recommendation, and the drones kill 2.0 raiders in the first 10 s. With a hold, the drones still fly in formation, or have only begun to turn, when the raiders reach gun range at about 5 s. About 280 of 400 runs then record pilot damage, almost all of it 5–10 s after the recommendation (Figure 12). The drones also kill fewer raiders in the first 10 s (1.1–1.8) and withhold fire more often because the pilot sits in their line of fire (31 withheld-shot ticks in the first 12 s after a 2 s hold, against 6). The extra damage arrives only in this merge: +13.9 [+10.6, +17.2] in the 30 s after a 2 s hold and nothing measurable later. Because any hold that ends after the raiders reach gun range costs the same, the dose-response stays flat: +13.6, +14.3 and +15.3 points for 2, 4 and 6 s.

**Why the lab differs.** The first account of this result held that the Swarm Lab's raiders start in contact, so that the hold keeps the drones close as escorts in a merge already under way. A check of the lab's geometry disproved that premise. The lab's raiders start about 2.6 km from the pilot, much as in the game. The ninth batch then tested three explanations, each pre-registered:

- **Raider number and skill.** In the lab the hold helped in every combination of three or six raiders at skill 0.37 or 0.6, including the combination that matches the game's first wave (−22.1 to −40.7 points). It helped more against more raiders, and skill hardly mattered.
- **A merge already under way.** A hold that applies only while a raider lies within 1 km never started in 400 game runs. In the lab it erased the gain (+32.3 and +35.1 points against the default), because the lab's gain comes from holding while the raiders approach from afar.
- **The wing's posture during the hold.** In the lab the wing starts in its escort order, so it escorts the pilot while the hold runs; in the game a per-wave hold leaves it in formation. A per-wave hold that orders the escort while it runs cut the per-wave hold's cost by 13.0 [−24.9, −1.1] points. It still did not beat attacking at once (+8.8 [−2.2, +19.7] against no hold), so the default did not change (Figure 13).

Posture therefore explains most of the harm. The tenth batch traced the rest to how a fight begins. Two new laboratory options made the lab's opening game-like: a starting order of form up instead of defend, and raiders that appear 3 s after the start, once the wing has formed up, rather than at the start. A pre-registered test crossed both factors against three raiders of the game's first-wave skill, on 400 seeds per cell:

| Start, raider arrival | No-hold cost J(10) | Hold in formation | Hold escorting |
|---|---|---|---|
| Escorting, raiders at the start (the lab's default) | 33.0 | −21.9 [−26.9, −17.0] | −21.9 (the wing already escorts) |
| In formation, raiders at the start | 33.0 | +6.3 [+0.0, +12.6] | −21.8 [−26.9, −16.8] |
| Escorting, raiders 3 s in (the wing forms up first) | 7.0 | +12.0 [+8.8, +15.1] | −1.5 [−3.6, +0.5] |
| In formation, raiders 3 s in (the game's sequence) | 6.0 | +13.2 [+10.2, +16.1] | −0.3 [−2.1, +1.4] |

The primary hypothesis held: starting in formation worsened the hold's effect by 14.7 [+10.2, +19.3] points. With raiders inbound from the start, the posture during the hold decides its sign: escorting gains 22 points, and waiting in formation loses 6. The opening decides whether a hold can help at all. When the raiders appear after the wing has formed up, the engagement costs only 6–7 points even without a hold, an escort hold has nothing to win, and a hold in formation still costs 12–13 points. The game results match this pattern: a hold in formation hurts, and an escort hold breaks about even.

The account of the opening hold therefore closes as follows. The hold repairs an expensive opening that exists only when raiders already close in at the moment the wing first acts; the game's waves never present that opening. The default hold remains, because it helps where that opening occurs and never acts where it does not. Why that opening costs so much without a hold remains untraced; the leading candidate concerns where the drones start relative to the pilot while the raiders close in.

![Figure 12. Share of game runs with pilot damage in each second after the first attack recommendation.](images/fig-merge.png)

*Figure 12. Why a per-wave hold hurts in the game. The raiders reach the pilot five to eight seconds after the attack recommendation in every arm; with a hold of any length the drones arrive behind that merge.*

![Figure 13. Effect of a six-second hold by raider strength in the lab and by the wing's posture in the game.](images/fig-hold-posture.png)

*Figure 13. What makes the hold help. In the lab the hold helps at every raider strength tested; in the game, a hold spent in formation costs most, a hold spent escorting the pilot costs less, and a hold keyed to raider range never acts.*

*On the rerun (Section 4.0): the hold replicated (−31.6 [−43.4, −19.9]; raiders only −34.1), as did its cost on every wave (+27.3) and the dependence on how the fight begins (+9.5 [+5.1, +13.9]). One cell changed: in formation with raiders inbound from the start, a hold in formation was neutral (−0.9) rather than harmful.*

#### 4.8.7 Counters for a late wing

Because leaving the escort for the screen late costs so much, the program tested two counters. A forward escort places half the defending drones on screen stations as soon as a swarm appears in sight. It gained −5.5 [−12.2, +1.1], not confirmed. The automation already screens in time, and acting earlier than required buys little, consistent with the tempo threshold in Section 4.8.2.

A follow-up made the wing late on purpose, with degraded links and a 2 s re-tasking delay, against a swarm with no raiders. Without a counter, the pilot died in 60% of engagements. Wherever the screen reached its station, it did so after the first locust arrived (median 4.9 s late). The forward escort, although switched on in all 400 engagements, moved no drone. It applies to drones executing the defend task, and with a 2 s re-tasking delay the defend phase (about 2.3 s) ended before any drone finished re-tasking from form up. Counters for a late wing must act on the orders, not on the drones' current tasks.

**Dead-time compensation.** A counter that acts on the order raises the screen trigger from 1,800 m by v·τ, the distance a threat closing at v covers during the re-tasking delay τ. It applies at every order, and with no delay it changes nothing by construction. A pre-registered test on 400 fresh paired engagements varied v. At v = 230 m/s, the locusts' boost speed, the cost fell by 95.5 [−103.2, −87.8] points and pilot losses fell from 53% to 12% (177 pilots saved against 13 lost), for about half a drone more lost per engagement. Half that lead (115 m/s) gained 50.0 points, and a larger one (350 m/s) gained no more (Figure 14). The mechanism lies in the order sequence. With compensation the automation's first swarm decision orders the screen itself, at 25.35 s. Without it, the wing passes through the escort order first and orders the screen at 27.4 s. Every drone then holds the screen order at 26.6 s instead of 28.2 s, against locusts that arrive at 32 s.

**In the game's own waves.** A pre-registered test repeated the comparison in the game's combat scenario, flown by the AI pilot with degraded links and a 2 s re-tasking delay, from the start to the end of the first swarm wave (400 paired runs). The 230 m/s lead cut cost by 17.6 [−23.7, −11.5] points and saved 22 pilots against 4 lost (p = 0.0005); the wing cleared the first swarm wave in 46% of runs instead of 40%. The gain falls short of the lab's swarm-only result because raiders make up most of the game's threats, against which the swarm trigger does not act. By the decision rule the lead became the default. It acts only when a re-tasking delay exists, so it changes nothing in default runs.

**A correction.** The same study exposed a flaw in the "earlier trigger" counter of two earlier batches. That counter raised the trigger to 2,500 m only while the wing escorted the pilot. Once the wing switched to the screen, the trigger fell back to 1,800 m and the automation returned to escort; the cycle repeated until the swarm came inside 1,800 m. The wing averaged 157 order changes and 735 drone re-tasks per engagement in the late-wing test, and about 200 order changes in the on-time test, against about three without the counter. Its reported gains (−6.8 and −4.1) therefore measured the chattering, not an earlier screen, and the findings report now marks both. Applied consistently, the same 700 m lead gained 93.4 points. Thresholds that differ by order invert hysteresis unless they make the protective posture harder to leave than to enter. Every order-dependent threshold in an automation policy deserves an audit for this failure.

![Figure 14. Effect of dead-time compensation on a late wing, with the flawed order-dependent trigger for comparison.](images/fig-dead-time.png)

*Figure 14. Dead-time compensation for a late wing. Raising the screen trigger at every order halves the engagement cost; a trigger raised only under one order makes the wing chatter and gains almost nothing.*

**The chatter audit.** The program then audited the automation's decision logs under default settings. A flip-flop denotes an order reversal (a → b → a) within 5 s, and an engagement chatters if it contains three or more flip-flops. The audit covered eight laboratory scenarios of 200 engagements each and 2,000 game runs. Six of the laboratory scenarios chattered in 1.5% of engagements or fewer, and the game's runs in 0.5% or fewer. Two scenarios crossed the pre-registered 5% threshold, both three-direction attacks with raiders: 5.5% with simultaneous groups and 11.5% with staggered ones. In both, the wing switched between attacking the raiders and screening the swarm.

The cause lies in the swarm trigger itself. The wing screens while four or more locusts lie within 1.8 km and attacks otherwise, so a count that hovers near four, or a gap between staggered groups, flips the order back and forth. The dead-time lead did not chatter (0.5%) because it applies under every order.

A pre-registered fix added hysteresis: once screening, the wing keeps screening while any locust lies within the trigger range plus 300 m. On 200 fresh engagements per scenario, it removed the chatter in all four scenarios tested and cut decisions per engagement by about a quarter (Figure 15). Its effect on cost ranged from −1.9 to +0.8 points, none significant. The pre-registered primary, however, required the pooled three-direction cost difference to stay below +3 points at the upper end of its interval, and it reached +4.0 (estimate +0.2), driven by the heavy tails of the staggered scenario. By the decision rule the fix remained off pending a larger test.

The tenth batch ran that test on fresh seeds: 1,000 engagements in each three-direction scenario and 400 in each of the other two. Chatter fell from 3.0% and 9.5% of engagements to none, and decisions per engagement fell by a quarter. The pooled three-direction cost difference came to −1.6 [−3.4, +0.3] points over 2,000 engagements, inside the 3-point margin, and the other scenarios showed no cost (+0.3 and −0.0). Drone losses fell slightly (−0.07 per engagement). By the pre-registered decision rule the automation now uses the hysteresis by default. A check in the game's own waves after adoption (400 paired runs) found no measurable cost (+0.9 [−0.1, +1.9]) and unchanged pilot losses. The wing cleared the first swarm wave within the 300 s limit slightly less often (52% against 57%), consistent with screening a little longer before returning to the raiders.

![Figure 15. Share of engagements in which the automation chatters, with and without hysteresis on the swarm trigger.](images/fig-chatter.png)

*Figure 15. The chatter audit. Hysteresis on the swarm trigger removes repeated attack–screen reversals in every scenario tested.*

*On the rerun (Section 4.0): dead-time compensation (−100.3 in the lab, −15.2 in the game) and hysteresis (−2.0 [−3.9, −0.1], chattering removed) replicated.*

### 4.9 Methodological findings

- **Shared randomness manufactured an effect.** A single shared random stream made communications conditions appear to differ (90% against 50% wins). Per-agent streams eliminated the difference. Any new stochastic component now receives its own stream.
- **Replication failures carry information.** Several leads failed to replicate on fresh seeds: an apparent advantage of a four-band drone-value rule at λ = 30, a 24-point gain from a 3 s opening hold, an apparent harm from the anticipatory operator, and the size of the early-split effect. The program reports each failure and revises its estimates.
- **Laboratory structure may not transfer.** The opening hold, confirmed in the Swarm Lab's engagements, never acted in the game's wave cycle and hurt when extended to every wave, because the two open differently. Adopted rules now receive a check in the game's full scenario, flown by the AI pilot.
- **Premises need the same scrutiny as results.** An explanation of the lab–game difference in the opening hold rested on the belief that the lab's raiders start in contact. Reading the scenario code showed that they start 2.6 km away. The program corrected the explanation and tested alternatives before proposing any rule.
- **Decision logs catch flawed arms.** Counting order changes and re-tasks exposed an experimental arm that made the automation chatter, two batches after it first ran. The program corrected the affected findings in place and now reports these counts with every comparison of automation rules.
- **Small samples mislead trust policies.** A trust policy chosen from 80 training engagements did no better than ignoring the simulated operators; with 400 engagements per operator, the same method became calibrated.

## 5. Implications for Defense Organizations

### 5.1 For acquisition and concept development

- **Match the weapon to the threat before tuning the tactics.** The largest single effect in the program came from a weapon change. Counter-swarm concepts should screen effector choices first.
- **Specify screen geometry explicitly.** Engagement depth changed pilot damage by two orders of magnitude in one scenario.
- **Treat collision avoidance around the crewed aircraft as a primary requirement.** Without it, a third of engagements produced drone–pilot contacts; an over-cautious bubble, however, quadrupled pilot losses.
- **State the exchange rate.** The best screening policy depends on λ. Requirements documents that leave λ implicit leave the policy choice to chance.

### 5.2 For human–autonomy teaming

- **Override holds should adapt to the operator, but only on adequate evidence.** Single-engagement adaptation failed; a pattern-level record over hundreds of engagements succeeded. Training and simulation data can supply that record.
- **Counterfactual scoring offers a principled trust metric.** It values each override by its consequence, and replay-based scoring with a measured bias correction extends it to human data.
- **Revealed preference complements stated policy.** The drone-value protocol measures the exchange rate operators actually apply, which may differ from the rate they report or the rate doctrine sets.

### 5.3 For decision speed and the OODA loop

- **Invest in speed where the threat's kinematics demand it.** Faster decisions pay only up to a threshold set by the threat's closing geometry. Beyond it, speed has no value.
- **Map criticality before optimizing tempo.** Most decisions tolerate delay; reactions to a new threat from a quiet posture do not. Sensing, communications and automation investments should target those transitions.
- **Compensate known dead time with a consistent lead.** Where links or re-tasking slow the wing, triggering the protective response earlier by the closing speed times the delay recovered half the engagement cost in the laboratory and 17.6 points in the game's waves. The lead must apply under every order; a lead that applies under only one order makes the automation oscillate.
- **Give every order threshold hysteresis.** A threshold that the situation can hover around reverses orders repeatedly. Making the protective posture harder to leave than to enter removed the oscillation at no measurable cost.
- **Expect adaptive adversaries to pay for re-planning.** Against a fast-cycling defender, mid-course deception cost the attacker. The dangerous adversary acts before the defender observes.

### 5.4 For test and evaluation

- **Check every adopted rule in the full operational sequence.** The opening hold helped in engagements whose first decision calls for an attack and did nothing, or harm, in a cycle of lulls and waves. Validation scenarios should include the transitions an operational sortie actually contains.
- **Demand paired designs, independent random streams, pre-registration and fresh-seed replication.** The program's own history shows how each safeguard caught a misleading result.
- **Use exact replay to value single decisions.** Counterfactual re-runs turn every engagement into a controlled experiment on its own decisions.

## 6. Validity and Limitations

The testbed exists to study the structure of human–swarm supervision problems. It makes no claim to predict the performance of any fielded aircraft, weapon, sensor or operator, and readers should weigh every finding in this report against the limits set out below.

### 6.1 Construct validity: what the platform models and what it omits

- **Physics.** The engagements take place in space without an atmosphere. Thrusters and G limits, not lift and drag, set turn performance; no energy bleeds in turns, and speed costs nothing to hold. Absolute ranges, closing times and kill rates therefore carry no direct meaning for atmospheric air combat. The evidence lies in the relative comparisons between policies under identical conditions.
- **Sensing.** By default the automation sees ground truth for every hostile within a 2.5 km track range. The optional track model adds scan intervals, Gaussian position noise and constant-velocity extrapolation, and an optional detection delay models late detection. The platform models no radar physics, clutter, false or decoy tracks, identification errors, sensor failures or line-of-sight masking.
- **Communications.** The network models range, latency, packet loss, mesh relay and stale beliefs. It omits bandwidth limits, adaptive jamming, spoofing, cyber attack and message prioritization. Orders carry little information and change rarely, which likely explains the null communications results and may understate the role of link quality in richer tasking.
- **Physiology.** The G-tolerance model integrates strain and produces greyout and loss of consciousness, but it works at first order: it omits cardiovascular dynamics, fatigue, hydration, individual tolerance and the cognitive effects of sustained load.
- **Weapons and damage.** Weapons use simplified ballistics, a single proximity-fuse law and a scalar damage model. The platform models no subsystem damage, munition limits beyond magazine counts, or electronic and directed-energy effects.
- **Automation and adversaries.** Hand-written rules govern both the wing's adaptive policy and the enemy. The adversary does not learn across engagements, and its adaptive behaviors (feints, retargeting, early splits) each fire once. Learned or optimized policies on either side could shift the trade-offs reported here.
- **Scenario breadth.** Experiments cover one crewed leader with up to 24 drones against raiders and swarms of up to 48 locusts from up to three directions. The platform has not examined multiple crewed aircraft, heterogeneous or attritable drone mixes with different costs, ground-based threats, terrain, or mission objectives beyond survival and destruction of the attackers.

### 6.2 Internal validity: how the experiments could mislead

- **Sample size and heavy tails.** Typical comparisons use 160–400 paired engagements. Per-engagement outcomes have heavy tails (a paired difference had a standard deviation near 76 points in the seed study), so effects below about ten points carry wide intervals. Several leads — a four-band drone-value rule, a 24-point gain from a 3 s opening hold, the harm attributed to the anticipatory operator, the size of the early-split effect — failed to replicate on fresh seeds.
- **Multiplicity.** The program has run many comparisons. Pre-registered primaries and fresh-seed confirmations guard against selection, but secondary and exploratory results, labeled as such in this report, carry a higher risk of false positives.
- **Pre-registration arrived partway through.** The early findings (orders, screening, flak, screen depth, the safety layer and the first split-screen studies) predate the pre-registration file. Large effect sizes and later replications support most of them, but they lack a registered analysis plan.
- **Choice of cost metric.** J(10) values one drone at ten pilot damage points. Any ranking that rests on the trade-off between pilot risk and attrition can change with that weight. The report gives break-even values where it can.
- **Mechanism claims.** Where the report explains why an effect occurs (for example, why the opening hold reduces raider damage, or why the early split hurts), it relies on aggregate diagnostics rather than full traces of every agent. Such explanations remain hypotheses until tested directly, and the report marks them accordingly.
- **Scenario structure.** The Swarm Lab's default engagements open with raiders already inbound while the wing escorts the pilot; the game's waves open after the wing has formed up. The opening hold showed that a rule can help in one structure and do nothing, or harm, in the other, so findings from one structure need a check in the other before they generalize.
- **Errors in experimental arms.** One counter, tested in two batches, contained a design flaw: its trigger depended on the current order. The flaw surfaced only when a later study ran a consistent version. The program corrected both findings. Separately, an explanation of the opening hold's lab–game difference rested on a false premise about the lab's geometry until a later check exposed it. Other arms and explanations may contain defects that no later study has yet exposed.
- **Evolving defaults.** The platform adopted several findings as defaults over time (flak, screen depth, the safety layer, the new-contact rule, the opening hold, the new-axis detector, dead-time compensation, swarm-trigger hysteresis). Each result ran under the defaults of its day and the numerics of the original version (Section 2.13), so comparisons across sections require care.

### 6.3 External validity: from simulation to people and systems

- **No human data yet.** Every finding uses an AI pilot that flies competently but does not plan strategically, tire, hesitate, misread displays or learn the automation's habits. Human operators may produce different outcomes and different interactions with automation. Studies with human participants, which would test this, remain an avenue for future investigation.
- **Simulated operators.** The trust, override and policy-switching results rely on simulated operator types with fixed behaviors and reaction-time distributions. Real operators mix these behaviors, adapt within a session and differ from one another.
- **No calibration against real data.** No one has calibrated the platform against live trials, operational data or established combat models, and no independent team has yet reproduced its results. Its code and analyses have not undergone external peer review.
- **Numerical portability.** A seed reproduces a run exactly on the same machine. Processors with and without AVX-512 instructions compute some NumPy functions with a last-bit difference, which a long fight amplifies, so results agree across machines statistically rather than trial for trial. The test suite switches off the AVX-512 code paths to compare fixed outputs. Studies should record the machine and the library versions.

## 7. Future Work

- **Human-participant studies.** Studies with human participants remain an avenue for future investigation. They would test whether human operators reproduce the simulated operators' behavior, which value they place on a drone, and the human side of the decision loop: orientation shaped by values, workload as a drag on the loop, and G-LOC as a loop breaker.
- **The cost of the laboratory's opening.** Trace why an engagement that opens with raiders already inbound costs five times as much without a hold as one that opens after the wing forms up.
- **Broader scenarios and validation.** Extend the scenarios to multiple crewed aircraft, heterogeneous drones and mission objectives beyond survival, and calibrate selected results against established combat models or live data, with an independent team reproducing key findings.
- **Richer tasking and learned policies.** Per-drone targets and sectors should make communications matter more; optimized policies may outperform hand-written rules.

## Appendix A. Glossary

- **Adaptive automation:** the wing selects its own orders; operator orders suppress it for an override hold.
- **Break-even λ:** the drone price at which two policies have equal expected cost.
- **Chatter:** rapid switching between two orders caused by thresholds that differ by order without stabilizing hysteresis.
- **Common random numbers (CRN):** independent random streams per agent and subsystem, so that conditions differ only where a setting acts.
- **Consent / veto:** automation levels in which the operator approves proposals (consent) or the proposal executes unless the operator objects (veto).
- **Dead-time compensation:** triggering a response earlier by the distance a threat closes during a known delay (closing speed × delay).
- **G-LOC:** G-induced loss of consciousness.
- **J(λ):** engagement cost, pilot damage plus λ times drones lost; J(10) uses λ = 10.
- **Locust:** a small uncrewed kamikaze drone flying as part of a swarm.
- **New-axis detector:** an optional split-screen rule that grants a disk to a bearing cluster appearing more than 45° from every cluster present at the first split.
- **New-contact rule:** a split-screen rule that grants a disk at once to a group first seen after the fight's first contact.
- **Opening hold:** a hold on the automation's first attack order while no swarm lies in sight.
- **Raider:** a crewed enemy fighter.
- **Screen:** a disk of drones between the pilot and the threat; a split screen assigns one disk per attack direction.
- **Swarm Lab:** the headless experiment engine.
- **Threat-aware split:** a split rule that weights each group by urgency and filters by size, arrival horizon and arrival overlap.

## Appendix B. References

- Boyd, J. R. *Patterns of Conflict* (briefing, 1986) and *The Essence of Winning and Losing* (briefing, 28 June 1995).
- Brehmer, B. "The Dynamic OODA Loop: Amalgamating Boyd's OODA Loop and the Cybernetic Approach to Command and Control." 10th International Command and Control Research and Technology Symposium, 2005.
- Endsley, M. R. "Toward a Theory of Situation Awareness in Dynamic Systems." *Human Factors* 37(1), 1995.
- Olsen, D. R., and Goodrich, M. A. "Metrics for Evaluating Human-Robot Interactions." PerMIS, 2003.
- Olsen, D. R., and Wood, S. B. "Fan-out: Measuring Human Control of Multiple Robots." CHI, 2004.
- Osinga, F. P. B. *Science, Strategy and War: The Strategic Theory of John Boyd.* Routledge, 2007.
- Parasuraman, R., Sheridan, T. B., and Wickens, C. D. "A Model for Types and Levels of Human Interaction with Automation." *IEEE Transactions on Systems, Man, and Cybernetics — Part A* 30(3), 2000.
- Reynolds, C. W. "Flocks, Herds, and Schools: A Distributed Behavioral Model." SIGGRAPH, 1987.
- US Department of Defense. Directive 3000.09, *Autonomy in Weapon Systems*.
- Walker, P., et al. "Neglect Benevolence in Human Control of Swarms in the Presence of Latency." IEEE International Conference on Systems, Man, and Cybernetics, 2012.

## Code and Documentation

The source code, the findings report (docs/FINDINGS.md), the research notes (docs/RESEARCH_NOTES.md) and the pre-registration file (docs/PREREGISTRATION.md) reside at https://github.com/badass-data-science/swarm-wars-II--attack-of-the-drones. The simulation data of the original experiments and of their replication on version 0.0.4 are archived on Zenodo at https://doi.org/10.5281/zenodo.25674172, and version 0.0.4 of the code at https://doi.org/10.5281/zenodo.25514260.

## AI Use Statement

Claude Code drafted this report from the project's findings report, research notes and pre-registration file, and the author then edited the text.
