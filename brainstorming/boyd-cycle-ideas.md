# The Boyd Cycle and the Swarm Wars II testbed

Brainstorm, 2026-11-28. Question: what does the Boyd Cycle (OODA loop) have to do with this research testbed, and is this a good platform for studying it, especially for human–swarm control?

Status: thinking out loud, not a plan. Claims about the code were checked against the repository today. Literature references are from memory and should be verified before citing.

## 1. A quick refresher (and what people get wrong)

- **The popular version.** Observe → Orient → Decide → Act, repeated. Whoever cycles faster gets "inside" the opponent's loop. Their actions then respond to a situation that no longer exists, and they become confused and disoriented.
- **Boyd's own version is richer.** His late diagram (*The Essence of Winning and Losing*, 1995) is not a circle. **Orientation** is the centre: cultural traditions, previous experience, analysis and synthesis, new information. It shapes what you observe, sends decisions forward, and also drives action directly through **implicit guidance and control**, skipping explicit decision. There are feed-forward and feedback paths everywhere.
- **Speed is not the point by itself.** Boyd's argument in *Patterns of Conflict* (1986) is about relative tempo *and* the quality of orientation. Fast cycling only matters because it lets you change the situation faster than the opponent can re-orient. Against an opponent who never orients, tempo in that sense means nothing.
- **Fair criticisms.** The OODA loop is a heuristic, not a theory. It is hard to falsify and easy to stretch over anything. Brehmer's DOODA loop (2005) and others argue it needs explicit dynamics, sensemaking and C2 structure to say anything testable. Any research use has to turn it into measurable quantities and hypotheses that could fail.
- **Boyd's other link to this project.** Energy-maneuverability (EM) theory (Boyd and Christie, 1960s). It compares fighters by specific excess power, P_s = V·(T − D)/W, and turn performance across the flight envelope. The testbed's flight model is built from exactly such specs (thrust, mass, G limit, rate limits; `makeFlightParams`). Without aerodynamics D = 0, but EM-style envelopes (available acceleration, turn rate vs speed, G-limited regions) could still be computed for the player, raiders, drones and locusts. That would be a nice physical companion to the OODA work: EM is about the *Act* capability of each loop.

## 2. Mapping the testbed onto the loop

The testbed is already full of loops. Most of them have measurable periods and delays, which is the first thing needed to study OODA quantitatively.

### 2.1 The loops that exist today

| Loop | Who | Period / delay | Where |
|---|---|---|---|
| Flight control (rate and velocity P-control, G-limit) | every ship | 1/60 s step; first-order response | `flight/FlightModel` |
| Pilot physiology (strain, greyout, G-LOC) | human pilot | onset τ ≈ 6 s, recovery ≈ 4 s; G-LOC removes the pilot from the loop for 4 s | `flight/Pilot` |
| Human piloting and targeting | human | continuous; measurable from stick data (reversal rate, RMS) | `controlActivity`, study mode |
| Wing command (orders) | human operator | event-driven; commands/min logged | `Squad.command`, study bundles |
| Adaptive automation | wing | re-evaluated every 0.5 s; swarm trigger 1.8 km | `Squad._automate`, `_recommend` |
| Consent / veto | human + automation | 10 s consent window, 5 s veto window; operator latency | `Squad`, `SimOperator` |
| Override hold | human over automation | 20 s (section 15: the best value depends on the operator) | `CONFIG.retask.overrideHold` |
| C2 radio | wing | latency per hop, loss, range, relay, heartbeat | `swarm/Comms` |
| Drone re-tasking | each drone | dead time τ per order change (0 by default) | `Squad.taskOf` |
| Drone mission + safety | each drone | per tick; safety bubble (CBF) and 2 s look-ahead | `DroneController` |
| Raider dogfight AI | enemy | re-picks its target every 2–4 s; state machine attack / breakoff / evade | `ai/FighterAI` |
| Locust guidance | enemy swarm | boids + proportional navigation every tick; no deliberation | `swarm/Flock` |

### 2.2 OODA phase by phase

- **Observe.** *This is the weakest part of the testbed.* Every agent reads the true state of the world (`World.hostilesOf` returns every live ship, with exact positions and velocities). There is no sensor model, detection range, track quality, false track, occlusion or fog of war. The only observation delay is in C2 (orders and beliefs over the radio), not in sensing. For OODA studies this is the first thing to fix (section 4).
- **Orient.** There is more here than it first looks:
  - the split-screen clustering (grouping locust bearings into threat axes) is literally situation assessment;
  - the threat-aware rule's urgency n/τ is a model of the threat;
  - the drones' *belief* vs the squad's *intent* (versioned messages) is a shared-orientation problem;
  - on the human side, Flight School is orientation-building (training), and the stated and revealed drone value λ (sections 13–14) is a measurement of the operator's *values*, which Boyd would put inside orientation.
- **Decide.** The levels of automation (manual / consent / veto / adaptive) are exactly a question of who holds the Decide phase. The value-of-drones selector is an explicit decision rule. The consent and veto windows and operator latency are Decide-phase delays.
- **Act.** Flight dynamics, weapons, the drones' transit between formations (≈ 2–3 s for 500 m), and the re-tasking dead time τ.

### 2.3 Results so far, read through OODA

Several findings are already OODA results in disguise:

- **Re-tasking dead time (section 15).** A 2 s *Act* delay per order change more than doubled pilot losses (13% → 31%), with only about three order changes per fight. The delay falls at the most time-critical moment, the attack → screen transition. Classic: loop latency matters most at the moment of a transition, not on average.
- **Dead-time compensation (section 15).** Triggering the screen earlier by lead × τ (lead ≈ the swarm's closing speed) recovered much of the loss. That is anticipation: moving the Orient → Decide point forward in time to cancel an Act delay. Smith-predictor thinking applied to a decision loop.
- **The anticipatory operator (section 15).** Acting 3.5 s early *hurt* when there was no delay, and helped only when it offset one. So faster and earlier is not better by itself; the lead has to match the loop's delays. A cautionary tale for naive "speed wins" readings of OODA.
- **Override hold (sections 15–16).** Two decision loops, human and automation, drive the same actuator (the wing's order). The hold time is the coupling rule between them. Section 16's correction shows the key constraint: an order must be held at least as long as it takes to carry out, or the two loops interfere and produce aborted manoeuvres. That is loop synchronisation between nested OODA loops.
- **Radio degradation had no effect (section 5).** Plausibly because orders are rare and drones act on standing intent. In Boyd's terms the wing runs on **implicit guidance and control**: once oriented (given an order), drones act without new explicit decisions, so Observe/Decide delays in C2 barely matter. This predicts that C2 delays *will* matter when the tempo of orders rises (see H4).
- **Commitment (section 13).** Applying a size threshold to current group sizes made the split fall apart mid-fight, and committing fixed it. That is a decision-stability issue in the loop: re-deciding too often with partial information is worse than committing.
- **Enemy loops are degenerate.** Locusts have no Orient or Decide phase, only Observe → Act at 60 Hz (PN guidance). Raiders have a crude decide step (re-pick a target every 2–4 s). Neither can be confused, deceived or "got inside of". That limits which OODA questions the testbed can answer today (section 3).

## 3. Is this a good platform for OODA research?

### 3.1 Strengths

- **Determinism and counterfactuals.** Every engagement is a pure function of (seed, settings, inputs), replays are bit-identical, and replays can be branched at any tick. This is unusually powerful for OODA: you can take the *same* situation and change only the timing of one decision (for example, the order arrives Δt later) and measure the effect causally. Few human-in-the-loop testbeds can do that.
- **Common random numbers and paired statistics.** Small timing effects can be detected with paired designs. There is a caveat, learned in section 15: chaotic divergence weakens pairing after early perturbations (r ≈ 0.12), so use many seeds.
- **Multiple nested loops with explicit, tunable delays:** flight control, physiology, human command, automation, C2, re-tasking, and enemy decision periods. The building blocks for tempo experiments are already there.
- **A real human in the loop with physiological limits.** G-LOC is a literal, measurable loop interruption; greyout degrades Observe; workload (NASA-TLX) bears on Orient capacity. Study mode with counterbalancing, replays and stated/revealed preferences is ready to use.
- **Levels of automation as a dial on who owns Decide.** Manual, consent, veto and adaptive map directly onto the OODA question of where the human sits in the loop (in, on, or out of the loop).
- **Telemetry at 10 Hz plus events**, so phase timings can be reconstructed after the fact.
- **SI units and simple, mostly linear physics**, so delays and closing speeds turn into distances and times you can reason about (as the dead-time compensation did).

### 3.2 Weaknesses (for OODA specifically)

- **No Observe phase to speak of.** Omniscient agents make orientation trivial and remove surprise, deception and uncertainty, the heart of Boyd's argument.
- **Non-adaptive adversaries.** You cannot get inside the loop of an enemy that has no loop to disrupt. Today the only tempo that matters is *kinematic* (closing speed vs reaction delay), not *cognitive*.
- **Low-bandwidth human command.** Four orders on a D-pad, used about once a minute. The human's Decide loop is slow and coarse, which is realistic for supervisory control but limits tempo studies at the human level.
- **One human, one wing.** No team-of-teams, no multiple operators, no rival human commander, so no shared orientation across humans.
- **Short engagements (≈ 1–3 min).** Boyd's ideas about orientation shaped by experience play out over longer horizons (learning across engagements; section 16 showed one fight is too short to learn an operator).
- **AI proxy for the human** in all Lab results so far. OODA claims about humans need study mode.

### 3.3 Verdict

It is a good platform for *operationalised*, quantitative OODA research: loop latencies, phase delays, timing of decisions, nested human/automation loops and mission-command-style implicit control. That is because of determinism, counterfactual branching and explicit delays, which most testbeds lack. Today it is a weak platform for Boyd's central adversarial claims (getting inside the opponent's loop, disorienting them), because the adversaries do not orient and nobody has to observe under uncertainty. Both gaps are fixable with modest, well-scoped additions (section 4), and fixing them would make the platform unusually strong for this question.

## 4. What to add to make it an OODA testbed

Roughly in order of value for effort:

1. **A sensor model (Observe).** Per-agent detection range and update rate, track noise, track age, probability of detection, optional false tracks. The automation and drones act on *tracks*, not truth. The HUD shows the same tracks to the human. Keep it linear and Gaussian first (constant-velocity Kalman-style tracks), with optional nonlinear terms, documented per project conventions. Each sensor gets its own RNG stream to keep CRN pairing.
2. **Explicit, measurable loop phases in telemetry.** For each decision, log when the triggering threat was first detectable, first tracked, classified (clustered), decided (order issued), delivered (comms) and in effect (drones in position). That gives OODA phase durations per decision, for humans and automation alike.
3. **Adversaries that orient and decide.** Give raiders and the locust swarm an explicit loop with parameters:
   - an observation rate, what they can see (is the screen visible to them?), and a decision interval;
   - commitment, plus the ability to re-plan (re-route around a screen, split, feint, switch targets).
   Then enemy tempo becomes a dial, and "getting inside their loop" becomes measurable (for example, how often the enemy acts on a stale picture).
4. **Deception and surprise.** Decoy groups already exist (section 12's 70/15/15 scenario). Add feints (a group that changes bearing after the wing commits), late reveals and emissions control. That directly tests orientation robustness and the commitment rule.
5. **Mission-command orders.** An intent-level order, "protect me at λ = X", against detailed orders, to study implicit guidance and control. The value-of-drones selector (section 13) is already a step in this direction.
6. **EM diagrams** for each ship class from `CONFIG`, as a physical baseline for the Act capability of each loop.
7. **Longer campaigns** (series of engagements with carry-over), so orientation and trust can be learned across engagements.

## 5. Candidate hypotheses (falsifiable)

- **H1, kinematic vs cognitive tempo.** Against reactive (non-orienting) adversaries, shortening the friendly decision loop helps only up to the point where the response is ready before the threat's kinematic arrival. Beyond that, extra speed has no value. *Prediction:* outcome vs decision latency is flat below a threshold set by range / closing speed and steep above it. The dead-time compensation results already hint at this.
- **H2, inside the loop needs an orienting enemy.** Once adversaries orient and re-plan (section 4.3), friendly tempo advantages show a ratio effect: outcomes depend on the ratio of friendly to enemy loop periods, not just the friendly period. *Falsified if* outcome depends only on the absolute friendly latency.
- **H3, timing has a value we can measure.** Using counterfactual branching, delay one decision by Δt in the same situation and measure dJ/dΔt (the value of tempo). *Prediction:* the value of tempo is concentrated at a few transition moments (as the re-tasking result suggests), not spread evenly. A "decision criticality" map over the engagement would be a novel output.
- **H4, implicit control buffers C2 delay.** Radio latency had no effect because orders are rare and drones act on intent. *Prediction:* in high order-tempo scenarios (frequent re-tasking needed), C2 latency will matter, and intent-level orders will be more robust to latency than detailed orders.
- **H5, commitment vs agility under deception.** With feints, committing to a split (section 13) becomes costly when the enemy re-routes after commitment. *Prediction:* the best commitment is a function of enemy re-planning rate. That is Boyd's agility argument made quantitative.
- **H6, nested loops need synchronisation.** When a human and an automation share an actuator, performance is best when the human's override hold exceeds the order's execution time but stays shorter than the situation's coherence time. *Prediction:* the best hold scales with transit time (formation distance / drone speed) and with the time the situation stays the same.
- **H7, human orientation shapes decisions more than speed.** Two operators with equal reaction times but different stated or revealed λ (values) will make systematically different, predictable split and hold choices. *Prediction:* revealed λ predicts their override choices in other protocols.
- **H8, physiology as a loop breaker.** G-LOC events and greyout degrade the human's Observe/Orient phases. *Prediction:* higher automation keeps mission performance stable across pilot G-LOC episodes, while manual control shows performance drops time-locked to them (event-related analysis from telemetry).
- **H9, workload compresses orientation.** Higher NASA-TLX workload correlates with longer human Orient → Decide latency and with more reliance on automation proposals (veto/consent acceptance rates).

## 6. Measures that would make OODA operational here

- **Phase latencies per decision:** detect → track → classify → decide → deliver → effect (requires section 4.1–4.2).
- **Relative tempo:** the ratio of friendly to enemy decision periods, and the fraction of enemy actions taken on stale information (enemy acting on a picture older than X s).
- **Value of tempo:** dJ/dΔt from counterfactual branching at decision points.
- **Decision criticality:** where in the engagement timing mattered (the distribution of dJ/dΔt over decision moments).
- **Orientation quality:** agreement between the squad's clustered threat picture and ground truth (possible once sensing is imperfect); belief-versus-intent synchronisation (`synced`).
- **Loop interference:** aborted manoeuvres (orders reverted before execution completed), order ping-pong rate, overrides per minute.
- **Human measures:** reaction latency to threat appearance, command rate, stick reversal rate, TLX, stated and revealed λ, trust and override behaviour.

## 7. Human–swarm angle specifically

- **Where should the human sit in the loop?** The testbed's levels of automation let you place the human in the loop (manual: human owns Decide), on the loop (veto: automation decides, human can stop it) or out of it (adaptive). OODA reframes this: put the human where their *orientation* adds most value (values, intent, context), and let automation own fast Observe → Act paths (point defense, safety bubble, PN-like reactions). The safety layer is already an example: a fast, pilot-independent loop that overrides every mission order.
- **Fan-out and neglect.** Human–robot interaction work on fan-out (how many robots one person can supervise; Olsen and Goodrich) and neglect tolerance (how long a robot can go unattended without performance dropping) is natural to connect. Swarm-specific work on *neglect benevolence* (Walker et al.: sometimes it is better to wait before intervening, because the swarm needs time to converge) is essentially section 16's result. An order needs time to carry out, and interrupting too early is harmful. Worth reading closely; it may give a theory for the hold time.
- **Situation awareness.** Endsley's SA levels (perception, comprehension, projection) line up with Observe / Orient / Orient-forward. A sensor model plus HUD tracks would let you measure SA with freeze-probe methods (pause the sim and ask the participant where the threats are). Replays make that easy and reproducible.
- **Recognition-primed decisions.** Klein's naturalistic decision-making model (experts recognise patterns and act without comparing options) is a modern cousin of Boyd's implicit guidance. Flight School and repeated study trials could test whether practised operators shift from explicit decisions (D-pad orders after deliberation) to recognition-primed ones (fast, pattern-triggered orders), with measurable latency changes.
- **Shared orientation between human and automation.** Showing the operator *why* the automation chose an order (its threat picture, the clusters and urgency, the λ it is using) is an Orient-sharing intervention. Testable: does transparency of the automation's orientation reduce bad overrides (fewer erratic-style overrides) and improve trust calibration?
- **The trust-calibration experiment** (next on the list) is also OODA: each override is the human's loop contesting the automation's loop, and counterfactual branching can score whose orientation was right.

## 8. Concrete first steps (small, high-value)

1. **"Value of tempo" via counterfactual branching (no new models needed).** In the existing late-swarm scenario, branch each engagement at the automation's attack → screen decision and delay it by Δt ∈ {−4, −2, 0, +2, +4} s (negative = earlier). Measure J. This quantifies H1 and H3 today and reuses all existing infrastructure. Mostly harness work.
2. **Log OODA phase timestamps** for the automation's swarm response (first locust within 2.5 km, trigger, order published, drones on station). Cheap telemetry, immediately useful.
3. **Minimal sensor model:** detection range plus a track update rate (for example, 1 Hz tracks with constant-velocity extrapolation) for the automation only. Re-run the screen and split experiments to see which conclusions survive imperfect observation.
4. **One orienting enemy behaviour:** a locust group that re-routes to the weakest disk after the split commits (a feint). Tests H5 and puts the commitment finding at risk, which is good.
5. **Read before building:**
   - Boyd, *Patterns of Conflict* (1986) and *The Essence of Winning and Losing* (1995);
   - Osinga, *Science, Strategy and War* (2007);
   - Brehmer, the DOODA loop (2005);
   - Endsley (1995) on situation awareness;
   - Klein, *Sources of Power* (1998);
   - Parasuraman, Sheridan and Wickens (2000) on levels of automation;
   - Olsen and Goodrich on fan-out;
   - Walker et al. on neglect benevolence in human–swarm interaction.

   Verify the details of these references; they are from memory.

## 9. Open questions

- What is the right operational definition of "Orient" for an automated wing: the clustering and threat model, the belief state, or the policy's internal variables (urgency, λ)? Probably all three, logged separately.
- Should the enemy's loop be modelled as an explicit OODA with phases (interpretable, tunable) or learned, for example by reinforcement learning (realistic, opaque)? The project's preference for physically meaningful, interpretable models argues for explicit first.
- How do we avoid making OODA unfalsifiable here? State each hypothesis as a dose-response relationship with a measurable dial (latency, ratio, Δt) and a direction, and pre-register the parameters, as in sections 12 and 16.
- Is the human's slow, coarse command loop a limitation or the point? Under supervisory control the human's job may be orientation (values, intent) rather than tempo, which is itself a Boyd-flavoured hypothesis (H7) worth testing directly.
- Does the space setting (no aerodynamics, no terrain) remove too much of the Observe/Orient richness (no masking terrain, no weather)? A sensor model with line of sight blocked by asteroids would restore some of it, since asteroids already exist as obstacles.
