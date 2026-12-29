# Measuring Human Command of Drone Swarms: An Open, Deterministic Testbed for Crewed–Uncrewed Teaming and Counter-Swarm Research

**White paper.** Swarm Wars II research testbed. Unclassified; all scenarios fictional; simulation results only.

| | |
|---|---|
| **Author** | [AUTHOR NAME] |
| **Organization** | [ORGANIZATION] |
| **Version and date** | [VERSION], [DATE] |
| **Contact** | [CONTACT EMAIL] |
| **Distribution** | [DISTRIBUTION STATEMENT] |
| **Suggested citation** | [AUTHOR NAME]. *Measuring Human Command of Drone Swarms: An Open, Deterministic Testbed for Crewed–Uncrewed Teaming and Counter-Swarm Research.* White paper, [ORGANIZATION], [DATE]. |
| **Code license** | [LICENSE] |

## Executive Summary

Defense organizations now field, or plan to field, uncrewed systems that a single crewed operator must supervise while flying, fighting and absorbing physical stress: collaborative combat aircraft, attritable wingmen, and counter-drone defenses facing swarms of inexpensive one-way attack drones. The hardest open questions in this space concern command and control rather than airframes. How much authority should the automation hold? When should an operator's override stand, and for how long? How many drones does a given threat demand, and what does the force owe the pilot in exchange for each drone it spends? Which decisions must happen fast, and which can wait? Live trials answer these questions slowly and at great cost, and conventional simulations rarely make their answers reproducible.

Swarm Wars II addresses this gap. It couples a cockpit flight simulation with a research platform for human–swarm supervision. One crewed pilot, modeled with human G-tolerance and loss of consciousness, commands a wing of uncrewed drones against crewed raiders and swarms of kamikaze "locust" drones. A headless experiment engine (the Swarm Lab) runs thousands of paired engagements, a study mode supports counterbalanced experiments with complete, verifiable replays, and every result carries a fingerprint of the exact simulation code that produced it.

The platform has already produced a body of quantitative, largely pre-registered findings, including:

- **Weapon–threat match outweighs tactics and automation.** A turreted, proximity-fused flak gun on the drones raised win rates against a locust swarm from 10–25% to 80–95%, a larger effect than any order or automation level.
- **Screen geometry decides survival.** A reactive drone screen 500 m from the pilot instead of 220 m cut pilot damage from 114 to 2 points, because the defense engages deeper.
- **A drone carries a measurable price.** An explicit exchange rate λ between pilot damage and drones lost identifies the screening policy that minimizes total cost in each range of λ, and a study protocol infers the λ an operator acts on from the operator's own choices. *Rerun: the policy order held, the break-even values did not.*
- **Decision tempo has a threshold, not a slope.** Delaying the automation's swarm response costs heavily once the delay exceeds one to two seconds of kinematic slack; deciding earlier than necessary buys nothing. When degraded links and re-tasking delay make the wing late, triggering the screen earlier by the distance the threat closes during the delay halves the engagement cost and cuts pilot losses from 53% to 12%. *Rerun: the pooled cost of delay and dead-time compensation replicated; the threshold appeared only with a re-tasking delay.*
- **Order thresholds can make automation oscillate.** A trigger that applied under only one order made the wing switch back and forth up to 200 times per engagement, and even the default swarm trigger flipped between orders in up to 12% of multi-direction engagements. Hysteresis, which makes a protective posture harder to leave than to enter, removed the oscillation at no measurable cost.
- **Adversary adaptation can backfire.** An enemy that re-plans mid-course loses more time than it gains against a wing that re-evaluates every half second. Only an enemy that changes its plan before the defender observes it gains, through timing. A detector that treats a group appearing off every known bearing as a new contact now counters that tactic. *Rerun: feints still backfired; the harm from an early change of plan did not replicate.*
- **Laboratory rules need a check in the full scenario.** Holding the wing's opening attack order for six seconds cut cost by 28–33 points in the laboratory but never acted in the game's own wave cycle, and holding every wave's attack hurt. Traces showed why: the hold repairs an expensive opening, with raiders already inbound when the wing first acts, that the game's waves never present.

**All experiments were later rerun on fresh random draws, and not every finding held; Section 4.0 lists which.** Four of these findings now serve as the automation's defaults, each adopted by a decision rule written before its test. The testbed runs on a desktop computer as a Python program (NumPy, SciPy and a Panda3D window), needs no commercial licenses, and publishes its code openly. It suits early-stage concept exploration, the evaluation of automation policies before live test, and education in decision science. This paper describes the platform, its method, its principal findings and limitations, and the forms of collaboration it supports.

## 1. The Problem: One Human, Many Machines, Under Load

The defense community has moved quickly toward crewed–uncrewed teaming. Programs such as the US Air Force's Collaborative Combat Aircraft envision a crewed fighter directing two or more uncrewed aircraft. At the same time, recent conflicts demonstrate that swarms of low-cost one-way attack drones can saturate defenses built for a handful of expensive threats, and can deplete stocks of expensive interceptors. Both trends place the same burden on the same person: a pilot who must fly, fight, endure G-load and still command a wing of autonomous machines.

The questions this creates resist intuition and resist cheap testing:

- **Authority.** Department of Defense Directive 3000.09 requires appropriate levels of human judgment over the use of force, a requirement that grows harder to meet as engagements become faster. Consent-based, veto-based and adaptive automation implement that requirement in different ways, and each fails differently when the operator responds slowly, makes mistakes or loses consciousness.
- **Trust.** Operators who over-trust automation miss its errors; operators who under-trust it override good decisions. Organizations need a principled way to score whether an override helped.
- **Attrition and value.** An attritable drone still costs something. A force needs a defensible way to state how much pilot risk it will accept to save a drone, and a way to check whether operators act on that stated value.
- **Tempo.** Doctrine emphasizes decision speed, often through John Boyd's observe–orient–decide–act (OODA) loop. Few tools measure which decisions in a supervisory loop reward speed.
- **Communications.** Links degrade under jamming, and drones that act on a stale belief of their orders represent the realistic case.

Live trials address these questions slowly, at high cost and with limited repetition. Most simulations, meanwhile, lack the controls that make results trustworthy: paired designs, exact replay, version provenance and pre-registered analysis. Swarm Wars II supplies those controls.

## 2. The Testbed

![Figure 1. Platform architecture: three front ends share one deterministic simulation core, under a common layer of provenance and quality assurance.](images/fig-architecture.png)

*Figure 1. Three front ends — the cockpit game, study mode and the headless Swarm Lab — run the same deterministic simulation core, so laboratory findings and any future human-study observations refer to the same model.*

### 2.1 Design principles

The platform follows five principles. It models physically meaningful quantities in SI units and prefers linear approximations whose behavior an analyst can reason about. It treats the human operator's physiology as part of the experiment. It makes every engagement deterministic and replayable. It records provenance for every result. And it separates the playable front end from a headless research engine, so that one simulation serves both interactive use and large-scale experiments. The program uses Python throughout: NumPy and SciPy for the simulation and statistics, and Panda3D for the cockpit.

### 2.2 Simulation core

Every vehicle flies as a six-degree-of-freedom rigid body integrated at a fixed 60 Hz step. A flight computer closes rate and velocity loops, saturates each actuator axis at its physical limit, and enforces a G limit. Four vehicle classes span the threat space: a 12-tonne crewed fighter limited to 9 g, a crewed raider, an uncrewed 1.5-tonne drone limited to 20 g, and a 0.4-tonne kamikaze locust limited to 15 g. An energy-maneuverability analysis derived from the flight parameters quantifies each class's turn performance: at top speed the drone out-turns the locust by a factor of 1.12 and the raider by 1.84, while the pilot-limited crewed fighter turns at roughly half the locust's rate.

### 2.3 The human in the loop

A first-order physiological model integrates the specific force the pilot feels, produces greyout as strain accumulates, and triggers G-induced loss of consciousness (G-LOC): four seconds with no control input. The model reproduces the expected three seconds to G-LOC at a sustained 8 g. AI pilots of crewed ships respect the same limits through a G-aware stick limiter, which cut AI blackouts from about 32 per three-minute engagement to roughly zero. The physiology matters for command research: an incapacitated pilot cannot approve, veto or override, so automation designs must account for it.

### 2.4 The wing, its automation and its radio

The drone wing accepts four orders (attack, defend, form up, recall) and a screen order that places drones on a disk between the pilot and the incoming threat. When swarms arrive from several directions, a split screen clusters threat bearings and assigns a disk to each, using rules that weigh group size, time to arrival and drone cost. Every drone passes its commands through a safety layer, built on a control barrier function and a collision look-ahead, that keeps it clear of the pilot.

The automation spans the standard levels-of-automation scale: manual control; consent, in which the wing proposes and the operator approves; veto, in which the wing acts unless the operator objects within five seconds; and adaptive, in which the wing chooses its own orders and any operator order suppresses the automation for a hold period. A command-and-control network carries versioned orders with configurable range, latency, packet loss and mesh relay, from an ideal link to a contested one with 35% loss. Each drone acts on its own belief of the current order, which can lag the truth.

### 2.5 The Swarm Lab

The Swarm Lab runs engagements headless, with an AI leader in place of the human pilot. It sweeps any registered parameter, holds others fixed, and compares every condition with a baseline on the same seeds. Specialized modes re-run a recorded engagement with a single decision moved in time, with a single operator override removed or shortened, or with every automation decision held back in turn. A separate harness flies the game's own combat scenario with the AI pilot, so that laboratory rules face the full wave cycle before adoption. Any laboratory trial opens in the 3D cockpit for inspection, and the platform verifies that the visual replay matches the headless run exactly.

### 2.6 Study mode

Study mode implements human-participant protocols with balanced Williams Latin squares, fixed per-position seeds so that every participant faces identical engagements, Raw NASA-TLX workload ratings after each trial, and complete replays. Built-in protocols cover a 2×2 design of autonomy and communications, a four-level levels-of-automation comparison, and a revealed-preference protocol that infers the drone value an operator acts on. Objective workload measures accompany the ratings: commands per minute, proposal response latency, and stick-activity indices computed from the recorded control signal.

### 2.7 Reproducibility and quality assurance

The simulation behaves as a pure function of its seed, its settings and the pilot's inputs. A state hash verifies every replay bit for bit on the same machine. Every agent and subsystem draws from its own keyed random-number stream, so changing one setting leaves the randomness of everything else untouched and each seed acts as a true matched replicate. Every replay, telemetry file, study bundle and laboratory result carries a fingerprint of the simulation source code and configuration. Continuous integration runs unit tests, scripted gameplay tests, golden-output tests that pin the simulation’s results, replay-determinism checks, counterfactual-branch checks, linting, static type checking and code scanning on every change.

## 3. How the Testbed Produces Evidence

The research program follows practices drawn from clinical and experimental science:

- **Paired designs and common random numbers.** Every condition runs on the same seeds, and differences come from paired comparisons, with exact McNemar tests for binary outcomes and paired intervals for continuous ones.
- **A single cost metric.** Most comparisons use J(λ) = pilot damage + λ × drones lost, which makes the exchange rate between pilot risk and drone attrition explicit rather than hidden.
- **Pre-registration.** Every study since the staggered-attack experiments states its design, seeds, primary hypothesis and decision rule in a public file before any of its seeds run. Many pre-registered hypotheses failed, and the reports say so.
- **Replication on fresh seeds.** Effects selected from a parameter grid receive confirmation on an independent seed set chosen in advance. A dedicated study of 1,240 fresh seeds established that seed blocks vary only as chance predicts.
- **Counterfactual re-runs.** Because engagements replay exactly, the testbed measures the value of a single decision or a single override by re-running the same engagement with only that element changed.
- **Transfer checks.** A rule adopted from laboratory evidence faces a check in the game's full scenario, flown by the AI pilot.

## 4. Principal Findings

All findings below come from simulation, with an AI pilot standing in for the human. They describe the structure of the supervision problem under a competent, non-strategic leader, not the performance of any real system.

### 4.0 Replication: read this first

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

### 4.1 Weapons, geometry and safety

![Figure 2. Pilot losses with and without drone flak, by order.](images/fig-flak.png)

*Figure 2. Matching the weapon to the threat: a turreted, proximity-fused flak gun on the drones nearly eliminated pilot losses against a locust swarm under every order.*

- **Weapon–threat match dominates.** Lasers suit small, fast, head-on kamikaze targets poorly. A turreted, proximity-fused flak gun raised the drones' kill share from 12% to 73% and cut pilot losses under the defend order from 70% to 0%.
- **Screening works, and depth matters.** A drone screen on the threat axis raised pilot survival against a swarm from 30% to 95%. Moving the screen from 220 m to 500 m cut pilot damage from 114 to 2 points and, in a harder scenario, cut pilot losses from 75% to 5%.
- **Fratricide yields to engineering.** Drones collided with the pilot in up to a third of engagements until a safety bubble with look-ahead removed every contact at no measurable cost. The bubble has a narrow optimum: at 100 m instead of 25–40 m, the pilot died four times as often.

### 4.2 Multi-direction swarms and the price of a drone

- **Several directions defeat a single screen.** Attacks from three directions raised pilot damage by 45–80 points against a single screen and left a floor of pilot losses that additional drones barely lowered.
- **Split screens restore protection, at a drone cost.** Splitting by urgency (group size divided by time to arrival) beat splitting by size. A rule chosen from a scaling map, which splits only against three or more directions with at least eight drones, performed best of all rules tested across 7,680 engagements.
- **The value of a drone selects the policy.** With an explicit price λ per drone, expressed in pilot damage points, the urgency split minimizes total cost below about 6.5, a threat-aware split from 6.5 to about 21, and a single screen above that. These break-even points replicated on a second seed set. *Rerun: break-even values not replicated.*
- **Operators can reveal their own λ.** A study protocol presents twelve choices among screening policies with their measured costs and estimates the λ each operator acts on. Simulated recovery with 16,800 synthetic operators shows that twelve choices place a consistent operator's λ within one policy band.
- **Wing size shows thresholds.** Against a single-direction swarm, the win rate jumps sharply with wing size, and the drones required grow more slowly than the swarm, roughly as the 0.68 power of swarm size.

### 4.3 Automation, overrides and trust

- **More automation protected more.** A significant dose–response across automation levels favored higher automation. Veto tended to hold up better than consent when the simulated operator responded slowly, a trend that has not reached significance.
- **The right override hold depends on the operator.** A 20-second hold suited operators whose overrides served a purpose; for erratic operators, the shortest hold worked best.
- **Counterfactual scoring calibrates trust.** Re-running each override with and without it yields an accurate, additive measure of its value. Scored over an operator's whole pattern of overrides across 400 engagements, a trust record selects the best hold policy for each operator, matches the hindsight optimum and beats the default.

### 4.4 Decision tempo: the Boyd Cycle measured

The testbed operationalizes the OODA loop with phase timestamps and counterfactual re-runs.

- **Phase timing.** From first detection of a swarm, the automation triggers in a median 3.8 s, decides in 0.2 s and needs 7.6 s to reposition; the first locust arrives a median 14.2 s after detection.
- **Tempo has a threshold.** Delaying the swarm response by three to four seconds cost about 20 points on the first seed set and about 10 points pooled over 786 engagements; advancing it gained nothing (Figure 3). *Rerun: at no re-tasking delay the asymmetry was not confirmed (+6.8 [−11.9, +25.4]).*
- **Criticality concentrates.** Holding each automation decision back by three seconds in turn showed that reactions to a new threat from a quiet posture carry the cost (a new wave after a lull: +81 points; a swarm met from the defensive escort: +61), while decisions that end a phase carry none (Figure 4). *Rerun: not replicated (−0.6 [−16.9, +15.6]).*
- **Observation quality matters less than expected.** The principal conclusions survived radar-like tracks with two-second scans and 25 m position noise. *Rerun: the split and new-contact results survived; screen against defend did not reach significance even on true positions.*

![Figure 3. Cost of moving the automation's first screen order earlier or later.](images/fig-tempo.png)

*Figure 3. The value of tempo. Moving the automation's swarm response earlier buys nothing; delaying it costs once the delay exceeds the slack before the swarm arrives.*

![Figure 4. Cost of holding each type of automation decision for three seconds.](images/fig-criticality.png)

*Figure 4. Decision criticality. Reactions to a new threat from a quiet posture carry almost all of the cost of delay; holding the opening attack decision improved the outcome.*

### 4.5 A slow loop: dead time, compensation and oscillation

- **Re-tasking delay can double losses.** A delay of two to five seconds per order change more than doubled pilot losses, because drones re-tasked just as the swarm arrived. *Rerun: not replicated.*
- **Counters must act on orders, not on tasks.** With degraded links and a two-second re-tasking delay, a forward escort tied to the drones' current tasks never moved a drone, because the tasks lagged behind the orders.
- **Dead-time compensation rescues a late wing.** Raising the screen trigger, under every order, by the distance the swarm closes during the delay cut cost by 95.5 points (interval 87.8–103.2) in a pre-registered test, with 177 pilots saved against 13 lost (Figure 5). The gain saturates at the locusts' boost speed. It arises mainly because the automation then orders the screen directly instead of passing through the escort order first. In the game's own waves the same lead cut cost by 17.6 points (interval 11.5–23.7); raiders make up most of the game's threats, against which the trigger does not act. The automation now applies the lead by default whenever a re-tasking delay exists.
- **An order-dependent threshold made the automation chatter.** An "earlier trigger" tested in two earlier studies applied only while the wing escorted the pilot. Once the wing switched to the screen, the trigger fell back, the automation returned to escort, and the cycle repeated: up to 200 order changes per engagement against about three. Its small reported gains measured the oscillation, not an earlier screen; the findings report now carries a correction, and the same 700 m lead applied consistently gained 93.4 points.
- **Hysteresis removes the remaining oscillation.** An audit of decision logs found that the default swarm trigger itself flips between attack and screen in 3–12% of three-direction engagements with raiders, because a locust count hovering near the threshold, or a gap between staggered groups, reverses the order repeatedly. Keeping the screen while any locust lies within 300 m beyond the trigger range removed the oscillation in every scenario (Figure 6). A pre-registered non-inferiority test over 2,000 engagements bounded its cost below three points (estimate −1.6, interval −3.4 to +0.3), and the automation now uses it by default; a check in the game's own waves found no measurable cost.

![Figure 5. Effect of dead-time compensation on a late wing, with the flawed order-dependent trigger for comparison.](images/fig-dead-time.png)

*Figure 5. Dead-time compensation for a late wing. Raising the screen trigger under every order halves the engagement cost; a trigger raised under only one order makes the wing oscillate and gains almost nothing.*

![Figure 6. Share of engagements in which the automation chatters, with and without hysteresis on the swarm trigger.](images/fig-chatter.png)

*Figure 6. The chatter audit. Hysteresis on the swarm trigger removes repeated attack–screen reversals in every scenario tested.*

### 4.6 An adversary that orients

- **Re-planning mid-course backfires.** A feint that re-routes a locust group through the weakest screen disk, or through the gap between disks, helped the defender by 18–20 points, because the detour cost the attacker more time than it gained (Figure 7). *Rerun: replicated at about half the size (10–12 points).*
- **An early split hurts through timing.** An enemy that splits a group before the defender observes it hurt the defender by 10.4 points over 320 engagements. A group-by-group trace located the harm: the half that re-routes arrives some 13 seconds after everything else, from between two disks, with fewer drones on its bearing, and does the most damage per locust (Figure 8). *Rerun: not replicated; the re-routed half still arrives last.*
- **A geometric detector counters it.** Adding a screen axis or a reserve disk failed. A detector that treats any bearing cluster appearing more than 45° from every cluster present at the wing's first split as a new contact, and gives it a disk, cut cost by 4.6 points (interval 1.5–7.7) on 960 fresh engagements in a pre-registered replication, without false alarms in ordinary attacks. It now forms part of the default threat-aware split. *Rerun: this replication failed (−2.5 [−5.5, +0.6]) while the first test passed; the pooled estimate held.*

![Figure 7. Effect of four adversary adaptations on the defending wing.](images/fig-adversary.png)

*Figure 7. An adversary that orients. Mid-course re-planning helps the defender; only the split made before the wing observes the group hurts it.*

![Figure 8. Arrival time and pilot damage by locust group, with and without the early split.](images/fig-early-split.png)

*Figure 8. How the early split hurts. The re-routed half arrives last, from a bearing between two disks, and does the most damage per locust.*

### 4.7 The opening hold: from laboratory to full scenario

The program's most instructive result concerns a rule that worked in the laboratory and failed to transfer.

- **The laboratory finding.** Holding the automation's opening attack order for six seconds, while no swarm lies in sight, cut cost by 27.7 points in a late-swarm engagement and 32.7 points against raiders alone, in a pre-registered confirmation (Figure 9). The automation adopted the hold by default.
- **The transfer check.** In the game's own wave cycle, the rule never acts: the wing forms up before the first wave, so its first decision never takes the form of an attack. A variant that holds the attack at the start of every wave cost 15.3 points (Figure 10).
- **Why a per-wave hold hurts.** A per-second trace of 1,600 game runs showed that the raiders reach the pilot five to eight seconds after the automation first recommends an attack, whatever the wing does. With no hold, the drones meet them already attacking. With a hold of any length from two to six seconds, the drones still fly in formation when the raiders arrive, and the number of runs with pilot damage in that window rises from 43 to about 280 of 400.
- **What makes the hold help.** Raider number and skill did not matter: the hold helped in the laboratory against three or six raiders of either skill level. Two features of the laboratory's opening did matter (Figure 11). First, the wing's posture: with raiders inbound from the start, a hold spent escorting the pilot helped by 22 points, while the same hold spent in formation cost 6. Second, the opening itself: when the raiders appear only after the wing has formed up, as in the game, the engagement costs only 6–7 points even without a hold, against 33 when they close in from the start; an escort hold then gains nothing, and a hold in formation costs 12–13.
- **The lesson.** The hold repairs an expensive opening that exists only when raiders already close in at the moment the wing first acts. The game's waves never open that way. The default hold remains, because it helps where that opening occurs and never acts where it does not.

![Figure 9. Opening-hold dose-response and its pre-registered confirmation.](images/fig-opening-hold.png)

*Figure 9. Holding the opening attack order. Gains grow with the hold up to about six seconds, where a pre-registered test on fresh seeds confirmed them.*

![Figure 10. Opening-hold effect in the Swarm Lab and in the game's own waves.](images/fig-hold-transfer.png)

*Figure 10. Transfer of the opening hold. The rule helps where the first decision calls for an attack, never acts in the game's wave cycle, and hurts when extended to every wave.*

![Figure 11. Effect of a six-second hold by raider strength in the lab and by the wing's posture in the game.](images/fig-hold-posture.png)

*Figure 11. What makes the hold help. In the laboratory the hold helps at every raider strength tested; in the game a hold spent in formation costs most, a hold spent escorting costs less, and a hold keyed to raider range never acts.*

### 4.8 Lessons about method

- **Shared randomness creates false effects.** An early version drew all randomness from one stream, which produced a spurious communications effect (90% against 50% wins). Per-agent streams eliminated it.
- **Single seed sets mislead.** Effects under about 20 points from one seed set proved provisional. The program confirms selected effects on fresh seeds and reports failures to replicate.
- **Laboratory structure may not transfer.** The opening hold showed that a rule can help in one engagement structure and do nothing, or harm, in another.
- **Premises need the same scrutiny as results.** A first explanation of the hold's transfer failure rested on the belief that the laboratory's raiders start in contact. Reading the scenario code showed that they start 2.6 km away. The program corrected the explanation and tested alternatives before proposing any rule.
- **Decision logs catch flawed designs.** Logging every automation decision exposed the oscillating trigger two studies after it first ran, and later the milder oscillation of the default trigger. Order-change counts now accompany every comparison of automation rules.

## 5. What the Testbed Offers Defense Organizations

- **Concept screening before live test.** Program offices and laboratories can evaluate automation policies, screening doctrines and wing sizes across thousands of matched engagements in hours, then design live trials around the regions that matter.
- **Automation design checks.** Decision logs, phase timestamps and criticality maps expose oscillation, dead time and the decisions that reward speed before a policy reaches hardware.
- **Trust and override analytics.** The counterfactual method scores individual operator overrides and recommends per-operator hold policies.
- **Value elicitation.** The revealed drone-value protocol estimates the exchange rate an operator applies between pilot risk and attrition, for comparison with the rate the operator states.
- **Red-teaming adaptive adversaries.** The platform supports enemy behaviors that observe and react to the wing, and measures whether adaptation helps or hurts the attacker.
- **A foundation for human–autonomy teaming research.** Study mode provides counterbalanced protocols, workload measures and verified replays. Studies with human participants remain an avenue for future investigation.
- **Education and wargaming.** The open, inspectable Python design suits professional military education and wargames that need an inexpensive, inspectable simulation.

## 6. Limitations

Readers should weigh the findings against the limits of both the platform and the research program. The testbed exists to study the structure of human–swarm supervision problems; it makes no claim to predict the performance of any fielded aircraft, weapon or operator.

### 6.1 Limits of the platform

- **No aerodynamics.** The engagements take place in space. Thrusters and G limits, not lift and drag, set turn performance, energy management and closing geometry. Absolute ranges, times and kill rates therefore carry no direct meaning for atmospheric combat; the relative comparisons between policies carry the evidence.
- **Simplified sensing and communications.** By default the automation sees ground truth within a fixed track range. An optional track model adds scan intervals and position noise, but the platform models no radar physics, clutter, false targets, identification errors or electronic attack beyond link range, latency and packet loss.
- **Low-bandwidth tasking.** Orders carry little information (an order, a formation and a focus target) and change rarely. This likely explains why communications degradation showed no measurable effect in most studies, and it may understate the influence of link quality on richer tasking.
- **First-order physiology.** The G-tolerance model integrates strain and triggers loss of consciousness, but omits cardiovascular dynamics, fatigue, individual differences and the cognitive effects of sustained load.
- **Hand-written automation and adversaries.** The wing's adaptive policy and the enemy's behaviors follow explicit rules. Learned or optimized policies on either side could shift the trade-offs reported here, and the adversaries do not learn across engagements.
- **Limited scenario breadth.** Experiments cover one crewed leader with up to 24 drones against raiders and swarms of up to 48 locusts from up to three directions. The platform has not examined multiple crewed aircraft, heterogeneous drone types, ground threats, terrain or mission objectives beyond survival and destruction of the attackers.
- **Numerical portability.** A seed reproduces a run exactly on the same machine. Processors with and without AVX-512 instructions compute some NumPy functions with a last-bit difference, which a long fight amplifies, so results agree across machines statistically rather than trial for trial. Studies should record the machine and the library versions.

### 6.2 Limits of the research

- **No human data.** Every finding uses an AI pilot as a proxy for the human operator. The AI pilot flies competently but does not plan strategically, tire, hesitate or misread the display. Human operators may fly, command and adapt differently; studies with human participants, which would test this, remain an avenue for future investigation.
- **Simulated operators stand in for human judgment.** The trust, override and policy-switching results rely on simulated operator types (panicky, erratic, anticipatory) with fixed reaction-time distributions. Real operators mix these behaviors and learn.
- **A single cost metric with a chosen weight.** Most comparisons use J(10), which values one drone at ten pilot damage points. Conclusions that depend on the trade-off between pilot risk and attrition change with that weight; the program reports break-even values where it can, but a different weight can reverse a ranking.
- **Modest and heavy-tailed samples.** Typical studies use 160–400 paired engagements per comparison. Outcomes have heavy tails, so effects smaller than about ten points carry wide intervals, and several leads failed to replicate on fresh seeds.
- **Pre-registration arrived partway through.** The early findings (screening, flak, screen depth, the safety layer and the first split-screen studies) predate the pre-registration file. Large effect sizes and later replications support most of them, but they lack the protection of a registered analysis plan.
- **No external validation.** No independent team has yet reproduced the results, and no one has calibrated the platform against live trial data or established combat models. Its code and analyses have not undergone external peer review.
- **Transfer between scenarios.** The laboratory's engagements and the game's waves open differently, and the opening hold showed that a rule can help in one and do nothing, or harm, in the other. Findings from one engagement structure need a check in the other before they generalize.
- **Errors in designs and explanations.** One experimental counter contained a design flaw that surfaced only two studies later, and one explanation rested on a false premise about the laboratory's geometry until a later check exposed it. The program corrected both, but other designs and explanations may hide defects that no later study has yet exposed.
- **Defaults evolve.** The platform has adopted several findings as defaults: flak, screen depth, the safety layer, the new-contact rule, the opening hold, the new-axis detector, dead-time compensation and swarm-trigger hysteresis. Earlier results ran under earlier defaults, so comparisons across studies require care.
- **The findings predate the current implementation.** The program computed them with its original JavaScript version. A Python port reproduced that version bit for bit, and results reproduce exactly at that stage of the code (commit a3de28c). The current version uses NumPy’s mathematics and random numbers, so a seed now plays a different battle and results reproduce statistically: a seeded 10% sample of trials showed no experiment batch differing beyond chance. The report gives the details (Section 2.13).

## 7. Roadmap and Collaboration

Studies with human participants remain an avenue for future investigation; they would test whether operators behave as the simulated operators and the AI pilot do. Further simulation work could:

- add richer per-drone tasking, which should increase sensitivity to communications;
- explore learned or optimized automation policies, and adversaries that learn across engagements;
- broaden the scenarios to multiple crewed aircraft, heterogeneous drones and mission objectives beyond survival;
- calibrate selected results against established combat models or live trial data, with an independent team reproducing key findings.

The project welcomes collaboration in several forms: running a partner's scenario in the open testbed, co-authoring studies, or sponsoring specific research questions. The platform remains unclassified and open; collaborators retain full control of any proprietary inputs, which the project does not need and does not request.

## Code and Documentation

The source code, the findings report, the research notes and the pre-registration file reside at https://github.com/badass-data-science/swarm-wars-II--attack-of-the-drones. The simulation data of the original experiments and of their replication on version 0.0.4 are archived on Zenodo at https://doi.org/10.5281/zenodo.25674172, and version 0.0.4 of the code at https://doi.org/10.5281/zenodo.25514260.

## AI Use Statement

Claude Code drafted this white paper from the project's findings report and research notes, and the author then edited the text.
