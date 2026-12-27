# A Research Testbed for Commanding Drone Swarms Under Combat Load

*Swarm Wars II: Attack of the Drones is a cockpit flight game, written in Python, built as a testbed for research on human–swarm interaction.*

![The Swarm Wars II splash screen: a green-on-black title card floating over an asteroid field](images/01-splash.png)

How can one person command a swarm of autonomous machines effectively, while also doing a demanding job of their own? Militaries face this question as they build crewed–uncrewed teams, in which a single crewed aircraft supervises a group of drones. The drones may be capable, but the system is limited by the attention, judgement and physiology of the one person directing them.

To study this question I built a simulation testbed that is also a playable game: *Swarm Wars II: Attack of the Drones*. The game gives research participants a realistic, engaging task, and the simulation underneath it makes every engagement measurable, repeatable and open to controlled experiments.

## The Scenario

The game has a short fictional setting. A research station in a remote asteroid belt is attacked by clouds of cheap, expendable kamikaze drones (the *locusts*), escorted by a few crewed raiders. The player flies the station's only prototype fighter and commands a wing of uncrewed drones. The fighter obeys Newton's laws, the pilot is subject to a physiological G-tolerance model, and the drones act on orders sent over a simulated, imperfect radio network. Every engagement is recorded and can be replayed and analysed.

The setting is in space so that the testbed is clearly not a model of any real aircraft or weapon system. What it is meant to capture is the *structure* of the supervisory problem: the trade-offs, failure modes and measurement methods.

## A Note on the Graphics

The graphics are deliberately simple: low-polygon asteroids, stars and a cockpit with three instrument screens.

![The cockpit view: low-poly asteroids, stars, and three instrument screens labelled SYSTEMS, TARGET and RADAR](images/03-cockpit.png)

*The cockpit view, with the SYSTEMS, TARGET and RADAR screens.*

The development effort went into the simulation and the experimental tooling, not into rendering. That choice also suits the research purpose: participants should be attending to their drones and the tactical situation, not the scenery.

## What It Does

On the surface, *Swarm Wars II* is a cockpit-view space combat game, written in Python (NumPy, SciPy and Panda3D), that runs in a window on the desktop. The player flies with a USB gamepad or joystick, fights crewed raiders, defends against swarms of locusts, and commands a wing of up to twelve uncrewed drones with the D-pad.

Underneath, it is a laboratory instrument:

- **Physically based flight.** Every ship is a rigid body integrating `m·dv/dt = F` and `I·dω/dt = τ` at a fixed 60 Hz, in SI units, with thrusters that have realistic limits. The stick commands body rotation *rates*, and a fly-by-wire flight computer (proportional rate control, velocity control and a 9 g limiter) does the rest. Turn radius follows `r = v²/a`, so tighter turns require lower speed.
- **A physiological pilot model.** A linear G-strain model drives greyout, G-induced loss of consciousness (G-LOC: about four seconds without vision or control) and redout. The human pilot tolerates around 9 g briefly and about 6 g sustained. The uncrewed drones are limited to 20 g.
- **A drone wing that takes orders.** Each drone flies itself with a formation-keeping PD controller and boids-style separation, uses the fighter AI for combat, and carries a turreted, proximity-fused flak gun against locusts. The human gives only high-level *orders*: Attack, Defend, Screen, Form Up and Recall.
- **A flocking adversary.** Locusts follow Reynolds boids rules (separation, alignment, cohesion) and switch to proportional navigation, the guidance law used by real missiles, in the terminal phase.
- **An imperfect radio.** Orders travel as versioned messages over a simulated command-and-control (C2) network with range limits, latency, packet loss and mesh relay. Each drone acts on its *own belief* of the current order, which may be out of date. The tactical map marks drones amber when they have not yet received the latest order.

Participants need training before they can produce useful data, so the game includes a Flight School: ten short lessons with no threats, each with a measurable completion check. As part of the automated test suite, an "autopilot student" flies every lesson through the real input layer, so a lesson that cannot be completed is caught before it reaches participants.

![Flight School lesson 1, Throttle: an instruction panel in the upper left explains the goal, with the cockpit behind it](images/02-flight-school.png)

## Why the Pilot's Body Is Part of the Experiment

Most research on swarm control seats the operator at a desk in front of a map. The crewed–uncrewed teaming case is different: the person commanding the drones is also flying an aircraft, under threat, and under G-loads that reduce blood flow to the brain. Attention and consciousness are limited resources, and the testbed models them.

The control-loop scope (F3) plots commanded versus actual pitch rate, roll rate and speed, together with the G-load, the pilot's accumulated strain and the tolerance threshold. The image below shows a scripted test pilot (a sine-wave stick input) manoeuvring hard for twenty seconds:

![The control-loop scope during a G-LOC: the screen has gone black, red "G-LOC" text sits at the centre, and the strip chart on the right shows the pilot's strain climbing past the dashed tolerance line](images/04-gloc-scope.png)

*The view during a G-LOC. While the pilot was unconscious, the wing went on defending without instruction: a supervisor who has blacked out cannot supervise.*

The mission debrief quantifies this. In a sixty-second mission, the same scripted pilot had eleven G-LOC events and gave three orders to the wing.

![The mission debrief: a table of mission statistics (60 s mission, 9.0 g peak load, 11 G-LOC events, 3 operator commands) above charts of hull and shield, load versus pilot strain, hostile and drone counts, and a wing-order timeline](images/09-debrief.png)

## Levels of Automation

The central experimental variable is the wing's *autonomy*. It has four levels, based on Sheridan's levels-of-automation scale:

- **Manual.** The drones act only on the operator's orders.
- **Consent.** The wing proposes an order ("Wing requests screen") and waits for the operator to approve it by pressing that order's direction. The proposal expires after ten seconds.
- **Veto.** The wing announces an order and carries it out after five seconds unless the operator objects.
- **Adaptive.** The wing chooses its own orders from a threat assessment. An operator's order takes precedence for a set time, after which the automation resumes (management by exception).

![The cockpit under consent autonomy: an amber banner on the left reads "WING REQUESTS FORM UP, press left to approve (9s)"](images/05-consent-proposal.png)

*Consent autonomy: the wing asks for approval to form up and will wait nine more seconds.*

Consent and veto differ in an important way. Under consent, a slow or overloaded operator means that *nothing happens*. Under veto, it means that *the automation proceeds*. Which failure mode is acceptable depends on what the automation is about to do, and that question is at the centre of the policy debate about autonomy in weapon systems.

## The Swarm Lab: Experiments at Scale

Human-subjects studies are slow and costly, and they require ethics review. The testbed therefore has a second front end, the Swarm Lab, which runs thousands of headless engagements in Python with an AI pilot in place of the human, and applies paired statistics to the results.

![The Swarm Lab’s overview figure for a demonstration run (12 drones; orders defend and screen; 2 raiders; 32 locusts; 6 seeds per cell): win and loss rates with Wilson 95% intervals, and the paired differences in pilot damage and drones lost against the defend baseline, with 95% intervals](images/10-swarm-lab.png)

*A six-seed demonstration run, shown to illustrate the interface; the confidence intervals are correspondingly wide. The experiments reported below use 16 to 1,080 paired seeds per cell.*

The Swarm Lab is designed for reproducible experiments:

- **Deterministic engagements.** The simulation advances only in fixed 60 Hz steps, all randomness is seeded, and every mission can be replayed exactly on the same machine. A replay compares a hash of the simulation state with the original run and reports **REPLAY VERIFIED: deterministic** when they match.
- **Paired comparisons.** Seed *i* sets up the same engagement in every experimental condition, so each seed serves as its own matched control. Binary outcomes are tested with McNemar's exact test, continuous outcomes with paired t-intervals, and proportions with Wilson intervals.
- **Separate random streams.** Every agent and subsystem draws from its own keyed random stream (common random numbers), so changing one setting does not reshuffle the randomness of the rest of the simulation.
- **Trials can be watched in 3D.** For each condition the Lab gives a command that replays its first seed in the game, with identical outcomes.

The third point came from experience. An early experiment appeared to show a large effect of radio quality on the win rate: 90% versus 50%. The cause was that every agent drew from one shared random stream. Changing the radio settings shifted every later random draw, so each condition was effectively a different battle. With a separate stream per agent, the effect disappeared. Common random numbers are now a design rule for every new stochastic component.

The image below shows a screening engagement from outside the cockpit, spectated from a Swarm Lab trial. Twelve drones have formed a disk on the threat axis and are engaging the locust swarm with flak:

![An external view of a Swarm Lab trial: the player's fighter in the foreground and, far ahead of it, the drone screen meeting the locust swarm amid laser and flak fire, with low-poly asteroids everywhere](images/06-swarm-screen-orbit.png)

*A drone screen engaging a locust swarm.*

The same moment on the tactical map shows each drone (green) and its assigned target (green dashes), the raiders and locusts (red), and the fighter at the centre:

![The tactical map overlay during a screen: a circular heading-up radar plot with range rings, green drone chevrons with dashed lines to their targets, and red hostile markers clustered just ahead of the player](images/07-tactical-map-screen.png)

For collective-motion analysis, the game also shows live swarm *order parameters* following Vicsek and Couzin: polarization (how aligned the headings are), milling (how much the group circles), dispersion and mean nearest-neighbour distance, for both the friendly wing and the locusts.

![The cockpit with the swarm order-parameter panel in the upper right: four strip charts for polarization, milling, dispersion and mean nearest-neighbour distance](images/08-order-parameters.png)

## Results So Far

These results come from the Swarm Lab, with an AI pilot standing in for the human. They describe the swarm and its control policies, not human performance, which is what study mode is for (see below). The figures were computed with the project's original version. Every experiment has since been rerun on the current Python version with fresh random draws: compared condition by condition the data agree about as well as chance predicts, but not every conclusion held, as noted below.

1. **A drone screen protects the pilot at a cost in drones.** Placing the drones in a disk on the threat axis raised pilot survival against a locust swarm from 30% to 95% (McNemar p < 0.001), at the cost of more drone losses and fewer outright wins. This is a clear trade-off between survival and effectiveness, and a natural basis for asking operators what they value.
2. **Matching the weapon to the threat mattered more than tactics.** Lasers perform poorly against small kamikaze targets closing head-on at about 400 m/s. Equipping the drones with a proximity-fused flak gun raised win rates from 10–25% to 80–95%, a larger effect than any order or automation level.
3. **Screen placement matters.** Moving a reactively deployed screen from 220 m to 500 m out reduced pilot damage from 114 points to 2, because the defence starts deeper and the formation controller drives the drones out faster (Δ −113 [−133, −93], n = 40).
4. **More automation gave more protection, and veto held up better than consent when the operator was slow.** With a 12-second median operator response time, consent fell back to the manual baseline, while veto retained part of its benefit. The direction agrees with the levels-of-automation literature, but the intervals are still too wide to be conclusive; the human study is designed to settle this. *On the rerun: more automation still protected more, but veto showed no advantage.*
5. **Radio degradation had little effect.** Orders changed only about three times per engagement, so latency and packet loss rarely mattered. Richer tasking is likely to be more sensitive to the radio, and is planned.
6. **The drones collided with the pilot.** This happened in up to a third of engagements. A 40 m safety zone around the pilot with a two-second look-ahead avoidance manoeuvre eliminated these collisions (contacts 22–35% of engagements → 0, p ≤ 0.004) at no measurable cost. A safety zone that is too large (100 m) quadrupled pilot losses, because the drones then stay too far away to defend the pilot.
7. **Re-tasking delays are costly.** A delay of 2–5 seconds per order change more than doubled pilot losses, because the drones were reorganizing at the moment the swarm arrived. *On the rerun this did not replicate (pilot losses 23% without the delay, 26% with it).*

## Study Mode: Experiments with Human Participants

For human participants, the game includes a research study mode with ready-made within-subjects protocols: autonomy × comms (2 × 2), four levels of automation, and a "revealed drone value" protocol, which infers from an operator's choices how much damage to their own ship they will accept to save one drone. Trial order is counterbalanced with a Williams Latin square. After every trial, the participant completes the NASA-TLX workload questionnaire and a question about the value of a drone. All data, including a replay of every trial, is saved in a single JSON bundle, which a Python script (pandas and SciPy) analyses.

![The NASA-TLX workload screen: sliders for mental, physical and temporal demand, performance, effort and frustration, plus a "Value of a drone" slider and a comments box](images/11-nasa-tlx.png)

*The post-trial questionnaire: the NASA-TLX workload scales and the drone-value question.*

Recorded engagements also support counterfactual analysis. Any replay can be paused at any moment, and **Take control from here** continues the flight from the exact recorded state. The new branch shares the original's history exactly and is itself a replayable recording. This makes it possible to ask, for example, whether an operator's override of the automation at 1:47 actually helped, and to answer by simulating the alternative.

## Relevance to Defence

The setting is fictional, but the questions the testbed is built to study are current:

- **Low-cost mass.** Recent conflicts have shown that swarms of inexpensive one-way attack drones can overwhelm defences designed for a few expensive threats, and that the cost-exchange ratio of using an expensive interceptor against a cheap drone is unfavourable. The testbed's threat model (many cheap kamikaze drones escorting a few capable crewed platforms) reflects this, and its finding that weapon–threat match outweighs tactics is the kind of result that is valuable before a system is fielded.
- **Crewed–uncrewed teaming.** Several air forces are developing "loyal wingman" programmes, such as the US Air Force's Collaborative Combat Aircraft, in which one crewed fighter supervises several uncrewed aircraft. That pilot will be flying, fighting and under G-load while commanding a wing. The testbed puts exactly that operator, including their physiology, in the loop.
- **Quantifying "appropriate human judgment."** Policy such as US DoD Directive 3000.09 on autonomy in weapon systems requires appropriate levels of human judgment over the use of force. Consent, veto and adaptive autonomy are different ways of implementing this, and they fail differently when the operator is slow, overloaded or incapacitated. The testbed measures those failure modes.
- **Contested communications.** Jammed or degraded links should be expected. Drones acting on their own, possibly outdated, belief of the current order is the realistic case, and the testbed can sweep the radio from ideal to heavily degraded with a single setting.
- **Calibrated trust.** Operators who over-trust automation miss its failures, and operators who under-trust it override it when they should not. Counterfactual branching provides a principled way to score whether each override helped.
- **Fratricide as a design problem.** The testbed's own drones collided with the pilot in a third of engagements until a safety layer was added. Such problems are far cheaper to find in simulation than in flight test.
- **Testing autonomy affordably.** Live trials are expensive and hard to repeat. A deterministic, seeded, version-fingerprinted simulation with paired designs and exact replays is an inexpensive way to screen ideas, find the interesting regions of the parameter space, and design human and live experiments around them.

The testbed has clear limits. It is set in space, with no atmosphere, so turn performance comes from thrusters rather than lift, and the physiology model is first order rather than a full cardiovascular simulation. It is intended for studying the structure of human–swarm supervision problems, not for predicting the performance of any real aircraft. That also means it can be published, shared and run on a laptop, and its questions remain relevant even where its physics does not match reality.

## Next Steps

- **Human participants.** A pilot study with 8–12 participants on the 2 × 2 autonomy × comms protocol, with survival and damage as primary outcomes and command rate and Raw TLX workload as secondary outcomes.
- **Trust calibration.** Scoring operator overrides under adaptive autonomy counterfactually, which has been done with simulated operators, from human study replays.
- **Richer tasking.** Per-drone targets and sectors, which should make the radio network matter more.
- **Learned policies.** The adaptive autonomy policy is currently hand-written; learned or optimized policies are a natural extension.

## Conclusion

The difficult part of commanding a drone swarm is often not the drones but the command and control: one operator under load, an unreliable radio, a dozen machines with their own behaviours, and a swarm of cheap threats approaching. That problem can be measured. This testbed is built to measure it, with a game to make the task engaging and a deterministic simulation and statistical tooling to make the results trustworthy.

## Code

The code described here is available on GitHub at https://github.com/badass-data-science/swarm-wars-II--attack-of-the-drones. The simulation data of the original experiments and of their replication on version 0.0.4 are archived on Zenodo at https://doi.org/10.5281/zenodo.25674172.

## AI Use Statement

Claude Code drafted this article and captured its screenshots from the running game, and the author then edited the text.

## Tags

- human–swarm interaction
- drone swarms
- human–machine teaming
- levels of automation
- supervisory control
- crewed–uncrewed teaming
- loyal wingman
- command and control
- G-LOC
- human factors
- NASA-TLX
- trust in automation
- counterfactual analysis
- simulation
- experimental design
- reproducibility
- game development
- Python
- Panda3D
- NumPy
- data science
- defense technology
