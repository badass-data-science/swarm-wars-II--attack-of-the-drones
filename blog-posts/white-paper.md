# Measuring Human Command of Drone Swarms: An Open, Deterministic Testbed for Crewed–Uncrewed Teaming and Counter-Swarm Research

**White paper.** Swarm Wars II research testbed. Unclassified; all scenarios fictional; simulation results only.

## Executive Summary

Defense organizations now field, or plan to field, uncrewed systems that a single crewed operator must supervise while flying, fighting and absorbing physical stress: collaborative combat aircraft, attritable wingmen, and counter-drone defenses facing swarms of inexpensive one-way attack drones. The hardest open questions in this space concern command and control rather than airframes. How much authority should the automation hold? When should an operator's override stand, and for how long? How many drones does a given threat demand, and what does the force owe the pilot in exchange for each drone it spends? Which decisions must happen fast, and which can wait? Live trials answer these questions slowly and at great cost, and conventional simulations rarely make their answers reproducible.

Swarm Wars II addresses this gap. It couples a cockpit flight simulation with a research platform for human–swarm supervision. One crewed pilot, modeled with human G-tolerance and loss of consciousness, commands a wing of uncrewed drones against crewed raiders and swarms of kamikaze "locust" drones. A headless experiment engine (the Swarm Lab) runs thousands of paired engagements; a study mode runs counterbalanced experiments with human participants and records complete, verifiable replays; and every result carries a fingerprint of the exact simulation code that produced it.

The platform has already produced a body of quantitative, pre-registered findings, including:

- **Weapon–threat match outweighs tactics and automation.** Equipping drones with a turreted, proximity-fused flak gun raised win rates against a locust swarm from 10–25% to 80–95%, a larger effect than any order or automation level.
- **Screen geometry decides survival.** Placing a reactive drone screen 500 m from the pilot instead of 220 m cut pilot damage from 114 to 2 points, because the defense engages deeper.
- **A drone carries a measurable price.** With an explicit exchange rate λ between pilot damage and drones lost, the testbed identifies which screening policy minimizes total cost in each range of λ, and a study protocol now infers the λ that an operator acts on from the operator's own choices.
- **Decision tempo has a threshold, not a slope.** Delaying the automation's swarm response costs heavily once the delay exceeds one to two seconds of kinematic slack; deciding earlier than necessary buys nothing. The cost concentrates in a few decisions, above all reactions to a new threat from a quiet posture.
- **A slow loop needs a consistent lead.** When degraded links and a two-second re-tasking delay make the wing late, triggering the screen earlier by the distance the threat closes during the delay halves the engagement cost and cuts pilot losses from 53% to 12%. A check in the game's own waves confirmed a gain there too (17.6 points; 22 pilots saved against 4 lost), and the automation now applies the lead by default whenever a re-tasking delay exists. A trigger that moves only under some orders instead makes the automation switch back and forth between orders faster than the drones can follow.
- **Adversary adaptation can backfire.** An enemy that re-plans mid-course (a feint) loses more time than it gains against an automated wing that re-evaluates every half second. Only an enemy that changes its plan before the defender observes it gains an advantage, and it does so through timing: the half of a group that splits off early arrives as a late second wave from a bearing the screen does not face.
- **Simulation evidence changed the automation, and a transfer check bounded the change.** A pre-registered test showed that holding the wing's opening attack order for six seconds while no swarm is in sight cut pilot damage from raiders by roughly four fifths, and the testbed adopted the rule. A follow-up run in the game's own wave structure then showed that the rule never acts there, because the wing forms up before the first wave, and that extending it to every wave hurts. A trace located the harm: in the game the raiders reach the pilot on their own schedule, and any hold leaves the drones behind that merge. Checking a laboratory finding in the full scenario now forms part of the method.

The testbed runs in a web browser, requires no installation or licenses, and publishes its code openly. It suits early-stage concept exploration, the design of human-in-the-loop experiments, the evaluation of automation policies before live test, and education in decision science. This paper describes the platform, its method, its principal findings, and the forms of collaboration it supports.

## 1. The Problem: One Human, Many Machines, Under Load

The defense community has moved quickly toward crewed–uncrewed teaming. Programs such as the US Air Force's Collaborative Combat Aircraft envision a crewed fighter directing several uncrewed aircraft. At the same time, recent conflicts demonstrate that swarms of low-cost one-way attack drones can saturate defenses built for a handful of expensive threats. Both trends place the same burden on the same person: a pilot who must fly, fight, endure G-load and still command a wing of autonomous machines.

The questions this creates resist intuition and resist cheap testing:

- **Authority.** Department of Defense Directive 3000.09 requires appropriate levels of human judgment over the use of force. Consent-based, veto-based and adaptive automation implement that requirement in different ways, and each fails differently when the operator responds slowly, makes mistakes or loses consciousness.
- **Trust.** Operators who over-trust automation miss its errors; operators who under-trust it override good decisions. Organizations need a principled way to score whether an override helped.
- **Attrition and value.** An attritable drone still costs something. A force needs a defensible way to state how much pilot risk it will accept to save a drone, and a way to check whether operators actually act on that stated value.
- **Tempo.** Doctrine emphasizes decision speed, often through John Boyd's observe–orient–decide–act (OODA) loop. Few tools measure which decisions in a supervisory loop actually reward speed.
- **Communications.** Links degrade under jamming. Drones that act on a stale belief of their orders represent the realistic case.

Live trials can address these questions only slowly, at high cost and with limited repetition. Most simulations, meanwhile, lack the controls that make results trustworthy: paired designs, exact replay, version provenance and pre-registered analysis. Swarm Wars II supplies those controls.

## 2. The Testbed

![Figure 1. Platform architecture: three front ends share one deterministic simulation core, under a common layer of provenance and quality assurance.](images/fig-architecture.png)

*Figure 1. Three front ends — the cockpit game, study mode and the headless Swarm Lab — run the same deterministic simulation core, so laboratory findings and human-study observations refer to the same model.*

### 2.1 Design principles

The platform follows five principles. It models physically meaningful quantities in SI units and prefers linear approximations whose behavior an analyst can reason about. It treats the human operator's physiology as part of the experiment. It makes every engagement deterministic and replayable. It records provenance for every result. And it separates the playable front end from a headless research engine so that the same simulation serves human studies and large-scale experiments.

### 2.2 Simulation core

Every vehicle flies as a six-degree-of-freedom rigid body integrated at a fixed 60 Hz step. A flight computer closes rate and velocity loops, saturates each actuator axis at its physical limit, and enforces a G limit. Four vehicle classes span the threat space: a 12-tonne crewed fighter limited to 9 g, a crewed raider, an uncrewed 1.5-tonne drone limited to 20 g, and a 0.4-tonne kamikaze locust limited to 15 g. An energy-maneuverability analysis, derived directly from the flight parameters, quantifies each class's turn performance: at top speed, the drone out-turns the locust by a factor of 1.12 and the raider by 1.84, while the pilot-limited crewed fighter turns at roughly half the locust's rate.

### 2.3 The human in the loop

A first-order physiological model integrates the specific force the pilot feels, produces greyout as strain accumulates, and triggers G-induced loss of consciousness (G-LOC): four seconds with no control input. The model reproduces the expected three seconds to G-LOC at a sustained 8 g. AI pilots of crewed ships respect the same limits through a G-aware stick limiter, which cut AI blackouts from about 32 per three-minute engagement to roughly zero. The physiology matters for command research: an incapacitated pilot cannot approve, veto or override, so automation designs must account for it.

### 2.4 The wing, its automation, and its radio

The drone wing accepts four orders (attack, defend, form up, recall) and a screen order that places drones on a disk between the pilot and the incoming threat. When swarms arrive from several directions, a split screen clusters threat bearings and assigns a disk to each, using rules that weigh group size, time to arrival and drone cost. Every drone passes its commands through a safety layer, built on a control barrier function and a collision look-ahead, that keeps it clear of the pilot.

The automation spans the standard levels-of-automation scale: manual control, consent (the wing proposes; the operator approves), veto (the wing acts unless the operator objects within five seconds), and adaptive (the wing chooses its own orders, and any operator order suppresses the automation for a hold period). A command-and-control network carries versioned orders with configurable range, latency, packet loss and mesh relay, from an ideal link to a contested one with 35% loss. Each drone acts on its own belief of the current order, which can lag the truth.

### 2.5 The Swarm Lab

The Swarm Lab runs engagements headless, with an AI leader in place of the human pilot. It sweeps any registered parameter, holds others fixed, and compares every condition with a baseline on the same seeds. Specialized modes re-run a recorded engagement with a single decision moved in time, with a single operator override removed or shortened, or with every automation decision held back in turn. Any lab trial opens in the 3D cockpit for inspection, and the platform verifies that the visual replay matches the headless run exactly.

### 2.6 Study mode

Study mode runs human-participant protocols with balanced Williams Latin squares, fixed per-position seeds so that every participant faces identical engagements, Raw NASA-TLX workload ratings after each trial, and complete replays. Built-in protocols cover a 2×2 design of autonomy and communications, a four-level levels-of-automation comparison, and a revealed-preference protocol that infers the drone value an operator acts on. Objective workload measures accompany the ratings: commands per minute, proposal response latency, and stick-activity indices computed from the recorded control signal.

### 2.7 Reproducibility and quality assurance

The simulation behaves as a pure function of its seed, its settings and the pilot's inputs. A state hash verifies every replay bit for bit. Every agent and subsystem draws from its own keyed random-number stream, so changing one setting leaves the randomness of everything else untouched and each seed acts as a true matched replicate. Every replay, telemetry file, study bundle and lab result carries a fingerprint of the simulation source code and configuration. Continuous integration runs unit tests, scripted gameplay tests, replay determinism checks, counterfactual-branch checks, Python and JavaScript linting, full static type checking, and code scanning on every change.

## 3. How the Testbed Produces Evidence

The research program follows practices drawn from clinical and experimental science:

- **Paired designs and common random numbers.** Every condition runs on the same seeds, and differences come from paired comparisons with exact McNemar tests for binary outcomes and paired intervals for continuous ones.
- **A single cost metric.** Most comparisons use J(λ) = pilot damage + λ × drones lost, which makes the exchange rate between pilot risk and drone attrition explicit rather than hidden.
- **Pre-registration.** Every study since the staggered-attack experiments states its design, seeds, primary hypothesis and decision rule in a public file before any of its seeds run. Several pre-registered hypotheses failed, and the reports say so.
- **Replication on fresh seeds.** Effects selected from a parameter grid receive confirmation on an independent seed set chosen in advance. A dedicated study of 1,240 fresh seeds established that seed blocks vary only as chance predicts, and that apparent conflicts between seed sets arose from sampling noise in a heavy-tailed outcome.
- **Counterfactual re-runs.** Because engagements replay exactly, the testbed measures the value of a single decision or a single override by re-running the same engagement with only that element changed.

## 4. Principal Findings

All findings below come from the Swarm Lab, with an AI pilot standing in for the human. They describe the structure of the supervision problem under a competent, non-strategic leader, not the performance of any real system.

### 4.1 Weapons, geometry and safety

![Figure 2. Pilot losses with and without drone flak, by order.](images/fig-flak.png)

*Figure 2. Matching the weapon to the threat: a turreted, proximity-fused flak gun on the drones nearly eliminated pilot losses against a locust swarm under every order.*

- **Weapon–threat match dominates.** Lasers suit small, fast, head-on kamikaze targets poorly. A turreted, proximity-fused flak gun raised drone kill share from 12% to 73% and cut pilot losses under the defend order from 70% to 0%.
- **Screening works, and depth matters.** A drone screen on the threat axis raised pilot survival against a swarm from 30% to 95%. Moving the screen from 220 m to 500 m cut pilot damage from 114 to 2 points and, in a harder scenario, cut pilot losses from 75% to 5%.
- **Fratricide yields to engineering.** Drones collided with the pilot in up to a third of engagements until a safety bubble with look-ahead removed every contact at no measurable cost. The bubble has a narrow optimum: at 100 m instead of 25–40 m, the pilot died four times as often.

### 4.2 Multi-direction swarms and the price of a drone

- **Several directions defeat a single screen.** Attacks from three directions raised pilot damage by 45–80 points against a single screen and left a floor of pilot losses that additional drones barely lowered.
- **Split screens restore protection, at a drone cost.** Splitting by urgency (group size divided by time to arrival) beat splitting by size. A rule chosen from a scaling map, which splits only against three or more directions with at least eight drones, performed best of all rules tested across 7,680 engagements.
- **The value of a drone selects the policy.** With an explicit price λ per drone, expressed in pilot damage points, the urgency split minimizes total cost below about 6.5, a threat-aware split from 6.5 to about 21, and a single screen above that. These break-even points replicated on a second seed set.
- **Operators reveal their own λ.** A study protocol presents twelve choices among screening policies with their measured costs and estimates the λ each operator acts on. Simulated recovery with 16,800 synthetic operators shows that twelve choices place a consistent operator's λ within one policy band.
- **Wing size shows thresholds.** Against a single-direction swarm, the win rate jumps sharply with wing size, and the drones required grow more slowly than the swarm (roughly as the 0.68 power of swarm size).

### 4.3 Automation, overrides and trust

- **More automation protected more.** A significant dose–response across automation levels favored higher automation. Veto tended to hold up better than consent when the simulated operator responded slowly, a trend that has not yet reached significance.
- **Re-tasking delay can double losses.** A delay of two to five seconds per order change more than doubled pilot losses, because drones re-tasked just as the swarm arrived. Starting the screen earlier by the distance the swarm closes during the delay recovered much of the loss.
- **The right override hold depends on the operator.** A 20-second hold suited operators whose overrides served a purpose; for erratic operators, the shortest hold worked best.
- **Counterfactual scoring calibrates trust.** Re-running each override with and without it yields an accurate, additive measure of its value. Scored at the level of an operator's whole pattern of overrides over 400 engagements, a trust record selects the best hold policy for each operator, matches the hindsight optimum, and beats the default. Study replays support the same scoring for human operators after a measured bias correction.

### 4.4 Decision tempo: the Boyd Cycle measured

The testbed operationalizes the OODA loop with phase timestamps and counterfactual re-runs:

- **Phase timing.** From first detection of a swarm, the automation triggers in a median 3.8 s, decides in 0.2 s, and needs 7.6 s to reposition; the first locust arrives a median 14.2 s after detection.
- **Tempo has a threshold.** Delaying the swarm response by three to four seconds cost about 20 points on the first seed set and about 10 points pooled over 786 engagements on three seed sets; advancing it gained nothing (Figure 3).
- **Criticality concentrates.** Holding each automation decision back by three seconds in turn showed that reactions to a new threat from a quiet posture carry the cost (a new wave after a lull: +81; a swarm met from the defensive escort: +61), while decisions that end a phase carry none (Figure 4).

![Figure 3. Cost of moving the automation's first screen order earlier or later.](images/fig-tempo.png)

*Figure 3. The value of tempo. Moving the automation's swarm response earlier buys nothing; delaying it costs once the delay exceeds the slack before the swarm arrives.*

![Figure 4. Cost of holding each type of automation decision for three seconds.](images/fig-criticality.png)

*Figure 4. Decision criticality. Reactions to a new threat from a quiet posture carry almost all of the cost of delay; holding the opening attack decision improved the outcome.*

- **Observation quality matters less than expected.** The principal conclusions survived radar-like tracks with two-second scans and 25 m noise.
- **Adversary adaptation can backfire.** A feint that re-routes a locust group through the weakest disk, or through the gap between disks, helped the defender by 18–20 points, because the detour cost the attacker more time than it gained (Figure 5). An enemy that splits a group before the defender observes it hurt the defender by 10.4 points over 320 engagements. A group-by-group trace located the harm: the half that re-routes arrives some 13 seconds after everything else, from between two disks, with fewer drones on its bearing, and does the most damage per locust (Figure 6). Two counters that add a screen axis or a reserve failed. A detector that treats any group appearing off every known bearing as a new contact found the late half in 71% of engagements and caused no false alarms in ordinary attacks, but its gain (4.1 points) fell short of significance. A pre-registered replication on 960 fresh engagements confirmed a 4.6-point gain (interval 1.5–7.7) without false alarms, and the detector now forms part of the default threat-aware split.
- **Evidence changed the automation, within limits.** A pre-registered test confirmed that holding the opening attack order six seconds, while no swarm is in sight, reduced cost by 27.7 points in a late-swarm engagement and 32.7 points against raiders alone; the pilot's damage from raiders fell from 35.9 to 7.3 points per engagement (Figure 7). The automation now uses this rule by default. In the game's own wave cycle, however, the rule never acts (identical outcomes in 400 of 400 runs), and a variant that holds the attack at the start of every wave cost 15.3 points (Figure 8). The benefit applies where an engagement's first decision is an attack. A per-second trace of 1,600 game runs explained the reversal (Figure 9). The raiders reach the pilot five to eight seconds after the automation first recommends an attack, whatever the wing does. With no hold, the drones meet them already attacking, and only 43 of 400 runs record pilot damage in that window. With a hold of any length from two to six seconds, the drones still fly in formation or have only begun to turn when the raiders arrive. About 280 of 400 runs then record pilot damage, and the drones withhold fire more often because the pilot sits in their line of fire. A two-second hold therefore costs as much as a six-second one. Follow-up tests excluded raider number and skill as the cause of the lab–game difference. They identified the wing's posture during the hold as most of it: ordering the wing to escort the pilot while a per-wave hold runs recovered 13 of the roughly 22 points the hold cost, though not enough to beat attacking at once (Figure 11).
- **Dead-time compensation rescues a late wing.** With degraded links and a two-second re-tasking delay, a forward escort tied to the drones' current tasks could not act at all, because the tasks lagged behind the orders. A counter that acts on the order itself succeeded. It raises the screen trigger by the distance the swarm closes during the delay, at every order. A pre-registered test on 400 paired engagements found a cost reduction of 95.5 points (interval 87.8–103.2), with 177 pilots saved against 13 lost (Figure 10). The gain saturates at the locusts' boost speed. In the game's own waves, flown with degraded links and the same delay, the lead cut cost by 17.6 points (interval 11.5–23.7). The gain is smaller because most of the game's threats are raiders, against which the swarm trigger does not act. The automation now uses the lead by default; it acts only when a re-tasking delay exists. The gain arises mainly because the automation orders the screen directly instead of passing through an escort order first, so the order reaches the drones 1.6 seconds sooner.
- **An order-dependent threshold made the automation chatter.** Earlier batches had tested an "earlier trigger" that applied only while the wing escorted the pilot. Once the wing switched to the screen, the trigger fell back, the automation returned to escort, and the cycle repeated: up to 200 order changes per engagement against about three. Its small reported gains (6.8 and 4.1 points) therefore measured the chattering, not an earlier screen, and the findings report now carries a correction. The same 700 m lead applied consistently gained 93.4 points. Thresholds that differ by order need hysteresis in the stable direction, making a protective posture harder to leave than to enter.
- **An audit found a second, milder chatter.** Decision logs from eight laboratory scenarios and 2,000 game runs showed that the swarm trigger itself chatters between attack and screen in 6–12% of three-direction engagements with raiders. The trigger screens while four or more locusts lie within 1.8 km and attacks otherwise, so a count hovering near four, or a gap between staggered groups, flips the order repeatedly. Hysteresis removed the chatter in every scenario (Figure 12) with no measurable cost. The pre-registered non-inferiority test, however, could not bound that cost within its 3-point margin (upper limit 4.0), so the fix remains off pending a larger test.

![Figure 5. Effect of four adversary adaptations on the defending wing.](images/fig-adversary.png)

*Figure 5. An adversary that orients. Mid-course re-planning helps the defender; only the split made before the wing observes the group hurts it.*

![Figure 6. Arrival time and pilot damage by locust group, with and without the early split.](images/fig-early-split.png)

*Figure 6. How the early split hurts. The re-routed half arrives last, from a bearing between two disks, and does the most damage per locust.*

![Figure 7. Opening-hold dose-response and its pre-registered confirmation.](images/fig-opening-hold.png)

*Figure 7. Holding the opening attack order. Gains grow with the hold up to about six seconds, where a pre-registered test on fresh seeds confirmed them.*

![Figure 8. Opening-hold effect in the Swarm Lab and in the game's own waves.](images/fig-hold-transfer.png)

*Figure 8. Transfer of the opening hold. The rule helps where the first decision is an attack, never acts in the game's wave cycle, and hurts when extended to every wave.*

![Figure 9. Share of game runs with pilot damage in each second after the first attack recommendation, with and without a per-wave hold.](images/fig-merge.png)

*Figure 9. Why a per-wave hold hurts in the game. The raiders reach the pilot five to eight seconds after the attack recommendation in every arm; with a hold of any length the drones arrive behind that merge.*

![Figure 10. Effect of dead-time compensation on a late wing, with the flawed order-dependent trigger for comparison.](images/fig-dead-time.png)

*Figure 10. Dead-time compensation for a late wing. Raising the screen trigger at every order halves the engagement cost; a trigger raised only under one order makes the wing chatter and gains almost nothing.*

![Figure 11. Effect of a six-second hold by raider strength in the lab and by the wing's posture in the game.](images/fig-hold-posture.png)

*Figure 11. What makes the hold help. In the lab the hold helps at every raider strength tested; in the game, a hold spent in formation costs most, a hold spent escorting the pilot costs less, and a hold keyed to raider range never acts.*

![Figure 12. Share of engagements in which the automation chatters, with and without hysteresis on the swarm trigger.](images/fig-chatter.png)

*Figure 12. The chatter audit. Hysteresis on the swarm trigger removes repeated attack–screen reversals in every scenario tested.*

### 4.5 Lessons about method

- **Shared randomness creates false effects.** An early version drew all randomness from one stream, which produced a spurious communications effect (90% against 50% wins). Per-agent streams eliminated it.
- **Single seed sets mislead.** Effects under about 20 points from one seed set proved provisional. The program now confirms selected effects on fresh seeds and reports failures to replicate.
- **Laboratory geometry may not transfer.** A rule confirmed in the Swarm Lab's engagement geometry proved inert in the game's full wave cycle and harmful when extended. Adopted rules now receive a check in the full scenario, flown by the AI pilot.
- **Premises need the same scrutiny as results.** An explanation of the lab–game difference rested on the belief that the lab's raiders start in contact. Reading the scenario code showed that they start 2.6 km away. The program corrected the published explanation and tested alternatives before proposing any rule.
- **Diagnostics catch flawed arms.** Logging every automation decision exposed an experimental arm that made the automation chatter, two batches after it first ran. The program corrected the affected findings in place. Order-change and re-tasking counts now accompany every comparison of automation rules.

## 5. What the Testbed Offers Defense Organizations

- **Concept screening before live test.** Program offices and laboratories can evaluate automation policies, screening doctrines and wing sizes across thousands of matched engagements in hours, then design live and human-in-the-loop trials around the regions that matter.
- **Human–autonomy teaming experiments.** Human-factors groups can run counterbalanced studies of automation level, communications quality and workload with built-in protocols, replays and analysis scripts.
- **Trust and override analytics.** The counterfactual method scores individual operator overrides and recommends per-operator hold policies.
- **Value elicitation.** The revealed drone-value protocol measures the exchange rate operators actually apply between pilot risk and attrition, and compares it with the rate they state.
- **Tempo mapping.** For any scenario, the criticality mode identifies which decisions reward speed and which do not, which informs where to invest in faster sensing, communications or automation.
- **Red-teaming adaptive adversaries.** The platform supports enemy behaviors that observe and react to the wing, and measures whether adaptation helps or hurts the attacker.
- **Education and wargaming.** The browser-based, open and transparent design suits professional military education and wargames that need a cheap, inspectable simulation.

## 6. Limitations

Readers should weigh the findings against the limits of both the platform and the research program. The testbed exists to study the structure of human–swarm supervision problems; it makes no claim to predict the performance of any fielded aircraft, weapon or operator.

### 6.1 Limits of the platform

- **No aerodynamics.** The engagements take place in space. Thrusters and G limits, not lift and drag, set turn performance, energy management and closing geometry. Absolute ranges, times and kill rates therefore carry no direct meaning for atmospheric combat; the relative comparisons between policies carry the evidence.
- **Simplified sensing and communications.** By default the automation sees ground truth within a fixed track range. An optional track model adds scan intervals and position noise, but the platform models no radar physics, clutter, false targets, identification errors or electronic attack beyond link range, latency and packet loss.
- **Low-bandwidth tasking.** Orders carry little information (an order, a formation and a focus target) and change rarely. This likely explains why communications degradation showed no measurable effect, and it may understate the influence of real-world link quality on richer tasking.
- **First-order physiology.** The G-tolerance model integrates strain and triggers loss of consciousness, but omits cardiovascular dynamics, fatigue, individual differences and the cognitive effects of sustained load.
- **Hand-written automation and adversaries.** The wing's adaptive policy and the enemy's behaviors follow explicit rules written by the developer. Learned or optimized policies on either side could shift the trade-offs reported here, and the adversaries do not learn across engagements.
- **Limited scenario breadth.** Experiments cover one crewed leader with up to 24 drones against raiders and swarms of up to 48 locusts from up to three directions. The platform has not examined multiple crewed aircraft, heterogeneous drone types, ground threats, terrain or mission objectives beyond survival and destruction of the attackers.
- **Numerical portability.** Results replicate exactly within one browser engine. Floating-point behavior can differ across engines, so cross-engine replay remains unverified and studies must record the browser version.

### 6.2 Limits of the research

- **No human data yet.** Every finding uses an AI pilot as a proxy for the human operator. The AI pilot flies competently but does not plan strategically, tire, hesitate or misread the display. Human operators may fly, command and adapt differently, and the human-participant studies that would test this have not yet run.
- **Simulated operators stand in for human judgment.** The trust, override and policy-switching results rely on simulated operator types (panicky, erratic, anticipatory) with fixed reaction-time distributions. Real operators mix these behaviors and learn.
- **A single cost metric with a chosen weight.** Most comparisons use J(10), which values one drone at ten pilot damage points. Conclusions that depend on the trade-off between pilot risk and attrition change with that weight; the program reports break-even values where it can, but a different weight can reverse a ranking.
- **Modest and heavy-tailed samples.** Typical studies use 160–400 paired engagements per comparison. Outcomes have heavy tails, so effects smaller than about ten points carry wide intervals, and several leads failed to replicate on fresh seeds.
- **Pre-registration arrived partway through.** The early findings (screening, flak, screen depth, the safety layer and the first split-screen studies) predate the pre-registration file. Large effect sizes and later replications support most of them, but they lack the protection of a registered analysis plan.
- **No external validation.** No independent team has yet reproduced the results, and the platform has not been calibrated against live trial data or established combat models. Its code and analyses have not undergone external peer review.
- **Transfer between scenarios.** The Swarm Lab's engagements begin with the wing escorting and an attack as the first decision, while the game's waves begin with the wing in formation after a lull. A rule that helps in one can do nothing or harm in the other, as the opening hold showed; findings from one scenario structure need a check in the other before they generalize.
- **Errors in experimental arms.** An experimental counter tested in two batches contained a design flaw: its trigger depended on the current order. The flaw surfaced only when a later study measured a consistent version. The program corrected both findings. Separately, an explanation of the lab–game difference rested on a false premise about the lab's geometry until a later check exposed it. Other arms and explanations may hide similar defects that no later study has yet exposed.
- **Defaults evolve.** The platform has adopted several findings as defaults (flak, screen depth, the safety layer, the new-contact rule, the opening hold, the new-axis detector, dead-time compensation). Earlier results ran under earlier defaults; the provenance fingerprint and explicit settings reproduce each one, but cross-section comparisons require care.

## 7. Roadmap and Collaboration

The next phase centers on human participants. Study protocols, replays and analysis scripts already exist for the trust study, the revealed drone-value study and the 2×2 autonomy-by-communications study; each awaits 8–12 participants and ethics review, which a university human-factors partner could supply. Further simulation work will:

- trace the rest of the lab–game difference in the opening hold, which lies in how a fight begins;
- run a larger non-inferiority test of hysteresis on the swarm trigger;
- add richer per-drone tasking, which should increase sensitivity to communications;
- explore learned or optimized automation policies.

The project welcomes collaboration in several forms: running a partner's scenario in the open testbed, co-authoring studies, supplying participants for human-in-the-loop experiments, or sponsoring specific research questions. The platform remains unclassified and open; collaborators retain full control of any proprietary inputs, which the project does not need and does not request.

## Code and Documentation

The source code, the findings report, the research notes and the pre-registration file reside at https://github.com/badass-data-science/swarm-wars-II--attack-of-the-drones.

## AI Use Statement

Claude Code drafted this white paper from the project's findings report and research notes, and the author then edited the text.
