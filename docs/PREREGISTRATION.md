# Pre-registrations

Designs, seed sets and primary tests fixed and committed before the runs started. Results go in docs/FINDINGS.md; this file is not edited after the data come in.

## 2026-11-29: game-range studies (FINDINGS §25–§27)

All runs: Swarm Lab, autoScreen wing, 2 raiders. J(10) = pilot damage + 10 · drones lost. Paired by seed; 95% t intervals; pilot-loss comparisons by exact McNemar (sign) test. "Distance" is from the pilot, about `swarmRange` + 800 m. The ten scenarios are those of FINDINGS §24 (six simultaneous, four staggered 5/10/15/20 s). Queue: `.smoke/grs/queue.sh`.

### A1. New contact across the game's spawn range

- **Design:** threat-aware split (`splitFilter` 7), new contact G = 4 s vs off, `swarmRange` 1000 / 1400 / 1800 (1.8 / 2.2 / 2.6 km, the game's spawn range), all ten scenarios, seeds 13001–13160 (fresh).
- **Primary:** ΔJ(10) new contact − off, staggered scenarios, pooled over the three distances (n = 1,920). Hypothesis: negative, with the 95% interval excluding 0.
- **Secondary:** the same for simultaneous scenarios (hypothesis: no harm, upper limit below +2); per distance; pilot losses.

### A2. Detection range

- **Design:** `trackRange` = `contactRange` = 2500 vs 4000 m, new contact G = 4 s vs off, `swarmRange` 2200 / 2600 (3.0–3.5 km, where §24 found no gain), all ten scenarios, seeds 14001–14080.
- **Primary:** the interaction for staggered scenarios, pooled over both distances: [ΔJ(new contact − off) at 4000 m] − [the same at 2500 m]. Hypothesis (detection limits the rule): negative, i.e. the gain returns with the longer range.
- **Secondary:** the main effect of the 4000 m range itself (simultaneous and staggered); new contact − off at 4000 m.

### A3. Why simultaneous waves hurt less farther out

- **Analysis only** of the per-group diagnostic rows from A1 and A2 (`diag`): pilot damage by group and timing for waves arriving together, by distance. Descriptive; no hypothesis test.

### A4. Sensor delay: parts of a known group detected late

- **Design:** `sensorDelay` 0 / 2 / 5 s (mean exponential detection delay per locust), new contact G = 4 s vs off, `swarmRange` 1400 (2.2 km), all ten scenarios, seeds 15001–15080.
- **Primary:** ΔJ(10) new contact − off in the simultaneous scenarios at a 5 s delay. Concern: late-detected locusts of a known wave look like new contacts and draw disks (the 2 s misfire of §24). Hypothesis of no harm: upper 95% limit below +2.
- **Secondary:** the same at 2 s; staggered scenarios at each delay.

### B. Scaling with several attack directions (§26)

- **Design:** the §22 grid (drones 0–24 × locusts 8–48, seeds 6001–6080) with 2 and 3 attack directions, single screen (`splitRule` 0) vs threat-aware split (`splitRule` 3, with new contact).
- **Analysis:** descriptive maps as in §22 (loss probability, pilot damage, drones lost, the 50% threshold N50(M)), the split − single difference per cell, and J with a cost c per drone fielded (J = damage + 10 · lost + c · N, c ∈ {0, 1, 2, 5}): the J-optimal wing size per swarm size, and where the split pays for itself.

### C1. Gate-of-4 confirmation (§27)

- **Design:** 3 attack directions, 48 locusts, wings of 8 / 12 / 18, `splitGate` −1 (single) / 0 (always split) / 4, seeds 16001–16320 (fresh, 320 per wing).
- **Primary:** pilot-loss discordance, gate 4 vs single screen, pooled over the three wing sizes (§11 found 12 vs 3, p = 0.035, uncorrected). Hypothesis: fewer pilot losses with the gate, exact two-sided p < 0.05.
- **Secondary:** Δpilot damage, Δdrones lost, ΔJ(10) and wins for gate 4 and always split vs single, per wing size.

## 2026-11-29 (second batch): map-based split rule, and a design point for the revealed drone-value study (FINDINGS §28–§30)

Queue: `.smoke/mrs/queue.sh`. Same conventions as above.

### S1. A split rule chosen from the section 26 map (§28)

- **Rules compared:** single screen (`splitRule` 0); gate of 4 (`splitRule` 2, section 27); threat-aware with new contact (`splitRule` 3); and the **map rule** (`splitRule` 5): threat-aware, but only against at least 3 attack directions of significant size and with at least 8 drones, otherwise one screen. The map rule was fixed from section 26 before these runs.
- **Cells:** 2 and 3 attack directions (simultaneous) × wings of 8 / 12 / 24 drones × swarms of 24 / 48 locusts; 2 raiders, adaptive wing; seeds 17001–17160 (fresh), 160 per cell.
- **Co-primary tests** (each at α = 0.025, Bonferroni for two):
  - P1: ΔJ(10) map − threat-aware, pooled over the 2-direction cells (the only cells where the two rules can differ). Hypothesis: negative (not splitting against two directions saves drones without costing the pilot).
  - P2: ΔJ(10) map − gate 4, pooled over all 12 cells. Hypothesis: negative.
- **Secondary:** every rule against the single screen per cell; pilot losses; drones lost.

### S3a. A design point between λ = 12.75 and 20.75 (§30)

- **Candidates** (three groups from three directions, 48 locusts unless stated, adaptive wing, 2 raiders): E10 (24 + 12 + 12 locusts, 10 drones), E40 (24 + 12 + 12 shape with 40 locusts, 12 drones), A10 (16 + 16 + 16, 10 drones). Controls: E8 and E (existing design attacks), which must reproduce the design's expected values to validate the method.
- **Estimation:** expected pilot damage and drones lost per policy (urgency = `splitRule` 4, threat-aware = 3, single = 0) on the design's own seeds 1001–1040 and 2001–2040, as for the existing design.
- **Selection rule:** the candidate whose break-even into the single screen lies in [13, 20.75] and is closest to 16.75. If none qualifies, none is added.
- **Replication:** the chosen attack's break-even on fresh seeds 18001–18160, with a bootstrap 95% interval.
- **Effect on identification:** the parameter-recovery simulation (`analysis/revealed_lambda.py simulate`) with the old and the extended design; outcome: the median 95% interval width and coverage at true λ = 15.

### S3b. Mid-fight policy switching with simulated pilots (§30)

- **Design:** the six revealed-design attacks (D, C, E8, A24, E, A12) plus two staggered attacks (3 groups of 16, 12 drones, staggered 10 s and 20 s); the screen policy fixed at the start (`screenPolicy` urgency / threat-aware / single) × a simulated switcher (`switchOperator`): none; "new wave" (switch to covering every group when locusts appear mid-fight); "damage" (switch to covering every group once the pilot has taken 60 points); "erratic" (a random switch every 15 s on average). Seeds 19001–19080, 2 raiders, adaptive wing. Run from the `policy-switch` branch code.
- **Primary:** ΔJ(10) "new wave" − none, pooled over the two staggered attacks and the threat-aware and single starting policies (where the switch can act). Hypothesis: negative.
- **Secondary:** "damage" − none and "erratic" − none, pooled over all attacks and starting policies (hypothesis for erratic: positive, i.e. harmful); per attack and starting policy.

## 2026-11-29 (third batch): the Boyd Cycle (OODA loop) in the testbed (FINDINGS §31)

Queue: `.smoke/ooda/queue.sh`. Scenario unless stated: the late-swarm engagement of sections 15–19 (8 drones, adaptive wing, 4 raiders, 32 locusts arriving 25 s in). J(10) = pilot damage + 10 · drones lost. Δt is analysed as the *realized* shift of the decision (its new time − t0), since the automation evaluates about every 0.52 s.

### T1. The value of tempo (hypotheses H1 and H3 of the brainstorm)

- **Design:** for each seed, the factual run, then the same seed with only the automation's first screen order moved by Δt ∈ {−4, −3, −2, −1, 0, +1, +2, +3, +4} s (`?tempoShift`), at re-tasking dead time τ = 0 and τ = 2 s. Seeds 20001–20200.
- **Primary (H1, asymmetry):** at τ = 0, A = [J(+4) − J(0)] − [J(0) − J(−4)] > 0, paired by seed: a delay costs more than the same advance gains, because the response is already ready before the swarm's kinematic arrival. 95% interval must exclude 0.
- **Secondary:** the J(Δt) curve at both τ; at τ = 2 s, ΔJ(−2) < 0 (an earlier decision offsets the Act delay, as dead-time compensation did in section 15); the share of seeds where any shift changes the outcome (how concentrated the value of tempo is, H3).

### T2. OODA phase latencies (descriptive)

- **Design:** factual runs with `?ooda=1`, comms ideal vs degraded, τ = 0, seeds 20001–20200: time from first detection (a locust within 2.5 km) to the trigger, the order, delivery to every drone, drones on station, and the swarm's arrival.
- **Analysis:** phase durations and the margin between "on station" and "arrival"; whether degraded comms lengthen delivery (H4 predicts little effect on outcomes, because drones act on standing intent).

### T3. Do key conclusions survive imperfect observation? (Observe)

- **Sensor model:** the automation acts on tracks scanned every T s with 25 m Gaussian noise per axis, extrapolated at constant velocity (`trackPeriod`, `trackNoise`), T ∈ {0 (truth), 1, 2} s. Run from the `ooda-models` branch.
- **Conclusions re-tested** (seeds 22001–22160 each): (a) screen vs defend against the late swarm (`orders` autoScreen vs auto); (b) threat-aware split vs single screen, 3 simultaneous directions, 12 drones, 48 locusts (`splitRule` 3 vs 0); (c) new contact vs off in staggered attacks (5 s and 10 s), threat-aware base.
- **Primary:** a conclusion survives if, at T = 2 s, its paired ΔJ(10) keeps its sign and its 95% interval excludes 0. (c) is expected to be underpowered at this seed count (section 25 needed 1,920 engagements); it is reported but not counted as a failure if its interval includes 0 with the right sign.

### T4. An enemy that orients: a feint against the split screen (H5)

- **Design:** 3 simultaneous directions, 48 locusts, 12 drones, threat-aware split, commitment off vs on (`splitCommit`), feint off vs on with an enemy decision delay of 0, 3 or 6 s after the split forms (`feint`: the last group re-routes through the weakest other disk). Seeds 23001–23160.
- **Primary 1:** the feint hurts the wing: ΔJ(10) feint − none > 0 pooled over delays, commitment off.
- **Primary 2 (H5):** commitment makes the feint costlier: [feint − none with commitment] − [feint − none without] > 0, pooled over delays.
- **Secondary:** the feint's cost as a function of its decision delay (the enemy's loop period).

## 2026-11-29 (fourth batch): design point E9, the map rule with 8 drones, a gap feint, decision criticality (FINDINGS §32)

Queue: `.smoke/s4/queue.sh`. Same conventions as above.

### S4a. Design point E9 for the revealed drone-value study

- **Candidate:** the 24 + 12 + 12 attack from three directions against **9 drones** (between E8, break-even 12.75, and E10, ≈ 20), measured on the design seeds 1001–1040 and 2001–2040 (urgency = `splitRule` 4, threat-aware = 3, single = 0).
- **Replication:** if its break-even into the single screen lies in [13, 20.75], re-measure on fresh seeds 24001–24160.
- **Decision rule (stricter than S3a, after E10 landed on E's break-even):** add E9 to the protocol only if its break-even pooled over all 240 seeds, computed from the rounded values a participant would see, lies in **[14, 19.5]** (at least 1.25 from both neighbouring design points). If added, report the parameter-recovery simulation for the extended design (interval width and coverage at λ = 15).

### S4b. The map rule with a small wing against three directions

- **Design:** 3 simultaneous directions, 8 drones, 24 and 48 locusts, 2 raiders, adaptive wing; threat-aware (`splitRule` 3) vs map rule (5) vs **latched map rule** (6: the map gate is checked only until the split first forms in a fight); seeds 25001–25480 (480 per cell).
- **Primary:** pilot-loss discordance threat-aware vs map rule, pooled over both swarm sizes. Hypothesis (from §28's 10/18 hint): the threat-aware split saves more pilots, exact two-sided p < 0.05.
- **Secondary:** ΔJ(10) for each pair; latched map rule vs both.

### S4c. A smarter feint: through the gap between disks

- **Design:** as T4 (3 directions, 48 locusts, 12 drones, threat-aware split, no commitment), feint off vs through the weakest disk (`feintMode` 0) vs **through the gap between disks** (`feintMode` 1: a waypoint on the bisector of two disk axes farthest from every disk, 100 m beyond the disk range), enemy decision delay 0 and 3 s; seeds 26001–26160.
- **Primary:** the gap feint hurts the wing: ΔJ(10) gap feint − none > 0, pooled over delays.
- **Secondary:** gap − disk feint.

### S4d. Decision criticality (H3)

- **Design:** the late-swarm engagement (8 drones, 4 raiders, 32 locusts arriving 25 s in, τ = 0); for each seed the factual fight, then one re-run per automation decision k with only that decision held back 3 s (`?criticality=3`); seeds 27001–27200.
- **Primary (H3):** the cost of delay is concentrated at the swarm response: mean ΔJ(10) for decisions whose new order is the screen, minus mean ΔJ(10) for all other decisions, > 0 (95% interval excluding 0; Welch-style, decisions as units).
- **Secondary:** ΔJ(10) per decision type (from → to).

## 2026-11-29 (fifth batch): the opening decision, attackers that do not detour, the tempo cost again (FINDINGS §33)

Queue: `.smoke/s5/queue.sh`. Same conventions as above (J(10) = pilot damage + 10 · drones lost; 95% normal intervals on paired differences; exact two-sided sign tests for pilot losses). Written before any of these seeds were run.

### S5a. Is the automation's opening attack premature?

- **Background:** in S4d (section 32, not pre-registered) holding the automation's first decision, defend → attack against the raiders at t = 0.02 s, for 3 s improved J(10) by 24 points.
- **Rule:** `openingHold` h: the adaptive automation's first decision, if it is an attack order, waits h s after it was first recommended; a screen order is never held. h = 3 is identical to S4d's hold of decision 1 (checked in `scripts/check.sh`).
- **Primary design:** the late-swarm engagement of T1 and S4d (8 drones, 4 raiders, 32 locusts arriving 25 s in, τ = 0), h ∈ {0, 1, 2, 3, 4, 6, 8} s, fresh seeds 28001–28400.
- **Primary:** ΔJ(10) for h = 3 minus h = 0 < 0, 95% interval excluding 0.
- **Secondary:** ΔJ(10) against h (dose–response); Δ pilot damage and Δ drones lost separately (where the gain comes from).
- **Generalisation (seeds 28401–28600, h = 0 vs 3):** G1 raiders only (8 drones, 6 raiders, no swarm); G2 the swarm from the start (8 drones, 4 raiders, 32 locusts, no delay); G3 three directions (12 drones, 2 raiders, 48 locusts, threat-aware split).
- **Decision rule:** make h = 3 s the automation's default only if the primary is confirmed **and** the upper end of the 95% interval of ΔJ(10) (h = 3 − 0) is below +3 in each of G1–G3. Otherwise the default stays 0 and the result is reported.

### S5b. Attackers that do not detour

- **Background:** both re-routing feints (T4, S4c) backfired because the detour costs the attacker more time than it gains.
- **Design:** as S4c (3 simultaneous directions, 48 locusts, 12 drones, 2 raiders, threat-aware split, no commitment), seeds 30001–30160. Against no feint: **attack the screen** (`feintMode` 2: 0 or 3 s after the split forms, the last group's locusts target the nearest drone instead of the pilot; no new route) and **split early** (`feintMode` 3: at once, before the wing has seen it, every second locust of the last group re-routes via the bisector of its bearing and the nearest other group's, at 0.6 of its distance from the pilot).
- **Primary:** attacking the screen hurts the wing: ΔJ(10) attack-the-screen − none > 0, pooled over both delays.
- **Secondary:** split early − none (hypothesis: > 0); Δ pilot damage and Δ drones lost separately for both.

### S5c. The tempo cost of the swarm response, again

- **Background:** a 3 s delay of the first screen order cost +20.2 in T1 (seeds 20001–20200) but holding attack → screen 3 s cost +2.3 in S4d (seeds 27001–27200), same engagement.
- **Design:** the T1 engagement at τ = 0, the first screen order moved by Δt ∈ {0, +3} s (`?tempoShift=0,3`), fresh seeds 29001–29400; the factual decision log gives the order the screen replaced.
- **Primary:** ΔJ(10)(+3) − (0) > 0, 95% interval excluding 0.
- **Secondary:** the same split by the order the screen replaced (hypothesis, from S4d: costlier when it replaces defend than attack); the pooled estimate over T1, S4d and S5c.

## 2026-11-30 (sixth batch): a longer opening hold, counters to the early split, removing the tempo cost of leaving defend (FINDINGS §34)

Queue: `.smoke/s6/queue.sh`. Same conventions as above. Written before any of these seeds were run.

### S6a. A 6 s opening hold

- **Background:** section 33: a 3 s hold of the automation's first attack order was not confirmed (−8.4 [−20.4, +3.5]), but 6 s gained −28.0 [−40.1, −15.9] and 3 s against raiders alone −23.6 (leads).
- **Rule:** `openingHold` 6 s with `openingHoldMode` 1: the hold applies only while no locust is within the wing's track range (2500 m), so a fight that opens with a swarm in sight is unchanged.
- **Primary design:** the late-swarm engagement (8 drones, 4 raiders, 32 locusts 25 s in), h = 0 vs 6 s, fresh seeds 31001–31400.
- **Primary:** ΔJ(10) (h = 6 − 0) < 0, 95% interval excluding 0.
- **Generalisation (seeds 31401–31600, h = 0 vs 6, modes 0 and 1):** G1 raiders only (8 drones, 6 raiders); G2 the swarm from the start (8 drones, 4 raiders, 32 locusts); G3 three directions (12 drones, 2 raiders, 48 locusts, threat-aware split).
- **Decision rule:** make h = 6 s, mode 1 the adaptive automation's default if the primary is confirmed **and** the upper end of the 95% interval of ΔJ(10) is below +3 in each of G1–G3 for mode 1. Otherwise the default stays 0.
- **Mechanism (descriptive, `?mech=1`):** where and when raiders die (distance from the pilot, time, killed by a drone or not), with and without the hold.

### S6b. Counters to the early split

- **Background:** section 33: half of the last group re-routing at once via a bisector (`feintMode` 3) cost the wing +14.5 [+3.9, +25.1]. The split screen clusters bearings into at most 3 axes, so a fourth direction is merged into a neighbouring one.
- **Design:** as section 33's S5b (3 directions, 48 locusts, 12 drones, 2 raiders, threat-aware split), seeds 32001–32160; early split vs none under each counter: none (baseline), **four axes** (`maxAxes` 4), **a screen reserve** of 2 drones on the threat axis 200 m out (`screenReserve` 2). Also, with no counter, the split at 0.3 and 0.8 of the group's distance (`splitEarlyAt`; 0.6 was section 33's).
- **Primary:** four axes reduce the early split's cost: [ΔJ(10) split − none with `maxAxes` 4] − [the same with 3] < 0, 95% interval excluding 0.
- **Secondary:** the same interaction for the reserve; the early split's cost against its range; each counter's own cost without a feint (counter − baseline, no feint).

### S6c. Removing the tempo cost of leaving defend for the screen

- **Background:** section 33: a 3 s delay of the screen costs +41.0 when it replaces defend and nothing when it replaces attack.
- **Counters:** **forward escort** (`forwardEscort` 0.5: while the wing defends and at least 4 locusts are within track range, half the drones already take screen stations on the threat axis) and **an earlier trigger from defend** (`defendTriggerExtra` 700: from defend the screen is ordered at 2500 m instead of 1800 m).
- **C1, primary design:** a swarm with no raiders, arriving 25 s in (8 drones, 32 locusts; the wing forms up, defends, then screens), seeds 33001–33400, none vs forward escort vs earlier trigger.
- **Primary:** forward escort − none, ΔJ(10) < 0, 95% interval excluding 0.
- **Secondary:** earlier trigger − none in C1; the tempo cost in C1 itself (first screen order +3 s, `?tempoShift=0,3`, seeds 33001–33200), to check that the counters target a real cost; C2, the late-swarm engagement with raiders (seeds 33401–33800), both counters vs none, overall and by whether the first screen replaced defend.

## 2026-11-30 (seventh batch): the opening hold in the game's own waves, how the early split hurts, counters where the wing is late (FINDINGS §35)

Queue: `.smoke/s7/queue.sh`. Same conventions as above. Written before any of these seeds were run (two development seeds, 34901–34902, were used to build the game harness and are excluded).

### S7a. The opening hold in the game

- **Background:** the hold adopted in section 34 applies only to the automation's first decision. In the game's combat scenario the wing starts with no hostile in sight, so its first decision is form up and the hold never acts (checked on the two development seeds: identical to no hold).
- **Rule:** `openingHoldMode` 2: as mode 1, and also every attack order that follows a form-up (the start of each wave).
- **Design:** the game's own combat scenario (`Waves.js`, normal difficulty, 8 drones, adaptive wing, ideal comms) with the player's ship flown by the AI pilot (skill 0.6), from the start until wave 3 (the first swarm wave) is cleared, the pilot dies, or 300 s (`?devtest=gameOpening`); seeds 34001–34400; no hold vs hold 6 s mode 1 (the current default) vs hold 6 s mode 2.
- **Primary:** ΔJ(10) mode 2 − mode 1 < 0, 95% interval excluding 0.
- **Secondary:** mode 1 − no hold (expected identical); pilot losses; time to clear.
- **Swarm Lab check (seeds 34401–34600, mode 2 − mode 1):** the late-swarm engagement and raiders only.
- **Decision rule:** make mode 2 the default if the primary is confirmed and the upper end of the 95% interval of ΔJ(10) in both Swarm Lab checks is below +3.

### S7b. How the early split hurts (descriptive)

- **Design:** the early split (`feintMode` 3) against no feint on the seeds of sections 33 and 34 (30001–30160, 32001–32160), with the re-routing half tagged as its own group in the per-group diagnostic: its pilot damage, the screening drones on its bearing while it is inbound, its arrival time and bearing, compared with the group it left and with that group's half when there is no split.
- No hypothesis test; the result guides the next counter.

### S7c. Counters where the wing is late

- **Background:** section 34: against a swarm alone, a 3 s late screen costs +129, but the counters (forward escort, earlier trigger) gain little because the automation is already on time.
- **Design:** section 34's C1 (8 drones, 32 locusts 25 s in, no raiders) with the wing made late: degraded comms (1200 m range, 0.6 s latency, 15% loss) and a re-tasking delay τ = 2 s; none vs forward escort 0.5 vs earlier trigger +700 m; seeds 35001–35400; OODA timestamps recorded (`?ooda=1`) to measure how late the screen is.
- **Primary:** forward escort − none, ΔJ(10) < 0, 95% interval excluding 0.
- **Secondary:** earlier trigger − none; the screen's lateness (on station minus first locust arrival) with and without the counters.

## 2026-11-30 (eighth batch): why the per-wave hold hurts in the game, a detector for the early split, dead-time compensation for a late wing (FINDINGS §36)

Queue: `.smoke/s8/queue.sh`. Same conventions as above. Written before any of these seeds were run. Development seeds 36901–36908 were used to build the new-axis detector and are excluded. They showed that two simpler detectors misfire with no feint: a locust's bearing drift since first sight, and its heading off the leader. A locust's lead angle reaches the detour's angle, about 37°, so neither could tell a detour from a normal approach.

### S8a. Why holding each wave's attack hurts in the game (descriptive)

- **Design:** section 35's game harness (`?devtest=gameOpening`, normal difficulty, 8 drones, adaptive wing, AI pilot) with a trace (`trace=1`). Every second it records cumulative pilot damage, the nearest raider's distance, the mean drone–pilot distance, the raiders alive and the drones' hold-fire count. It also records every raider kill (by whom, at what range) and every hold episode (start, end, nearest raider at both). Arms: no hold, and mode-2 holds of 2, 4 and 6 s. Seeds 34001–34400, the seeds of section 35, because this traces that result.
- **Predictions:**
  - (P1) During a hold the nearest raider closes by at least 1 km on average.
  - (P2) The raiders the drones kill die closer to the pilot with the hold than without.
  - (P3) The pilot-damage excess accrues mostly after the hold ends, when the fight takes place near the pilot.
  - (P4) The cost rises with hold length (2 < 4 < 6 s).
- No hypothesis test; the result decides whether any per-wave rule is worth proposing.

### S8b. A detector for the early split's late half

- **Background:** section 35 traced the early split: the re-routed half arrives about 13 s late, from between two disks. The new-contact rule (on by default, G = 4 s) cannot see it, because its locusts were first seen with the rest of the group. Its group also tends to be filtered out by size (8 < 0.2 · 48) or arrival overlap.
- **Rule (new, `splitNewAxis` θ):** when the wing first splits in a fight, it remembers the bearing clusters present. A later cluster counts as a new contact if it lies more than θ from all of those clusters and its nearest locust is still more than 1000 m out. All of its locusts then count as new, so it gets its own disk and bypasses the size, horizon and overlap filters. θ = 45° is fixed in advance. A fourth cluster can form only with `maxAxes` 4, so the rule is tested with it.
- **Design:** the early-split engagement of sections 33–35 (12 drones, 2 raiders, 48 locusts on 3 axes, threat-aware split, `feintMode` 3) on fresh seeds 36101–36420. Arms:
  - default;
  - `maxAxes` 4;
  - `maxAxes` 4 with new axis 45°.
- **Primary:** ΔJ(10) of new axis + 4 axes − default < 0, with the 95% interval excluding 0.
- **Secondary:**
  - new axis + 4 axes − 4 axes;
  - how often the rule fires (`newAxisUpdates`);
  - a structural check that the new-contact rule does nothing here: G = 0 vs G = 4 on seeds 36101–36180, expected identical.
- **Misfire checks (same seeds, new axis + 4 axes − default):**
  - no feint (3 simultaneous axes);
  - a staggered attack (3 axes, 5 s stagger).
- **Decision rule:** make the rule part of the threat-aware split's defaults only if the primary is confirmed and the upper end of the 95% interval of ΔJ(10) in both misfire checks lies below +3. The game's own split is off by default, so a change would not act in the normal game.

### S8c. Dead-time compensation for a late wing

- **Background:** section 35 found the earlier trigger (+700 m, only from defend) the one counter that helps a late wing (−4.1). It acts on the order. The dead-time compensation of section 15 (`retaskLead`) also acts on the order: it moves the swarm trigger out by v·τ at every order, where v is a closing speed and τ the re-tasking delay. With no delay it does nothing by construction. Section 15 found v = 230 m/s (the locusts' boost speed) helped with ideal comms.
- **Design:** section 35's late-wing engagement (8 drones, 32 locusts 25 s in, no raiders, degraded comms, τ = 2 s). Lead speeds v = 0, 115, 230 and 350 m/s, which move the trigger out by 0, 230, 460 and 700 m. Seeds 37001–37400, with OODA timestamps.
- **Primary:** ΔJ(10) at v = 230 − v = 0 < 0, with the 95% interval excluding 0.
- **Secondary:**
  - the dose-response over v;
  - the screen's lateness per arm;
  - v = 350 against section 35's earlier trigger, compared descriptively only, since the seeds differ.

## 2026-11-30 (ninth batch): why the hold helps in the lab but not the game, a range-keyed hold, the new-axis detector again, dead-time compensation in the game, a chatter audit (FINDINGS §37)

Queue: `.smoke/s9/queue.sh`. Same conventions as above. Written before any of these seeds were run. Development seed 40901 was used to check the extended game harness and is excluded.

**A correction found while planning.** Sections 35 and 36 explained the opening hold's lab gain by raiders "starting in contact" in the Swarm Lab. That premise is false: the lab places the leader at z = 800 m and the raiders about 1.8 km beyond, roughly 2.6 km apart, which is comparable to the game's 1.8–2.6 km. The lab and the game differ in other ways:

- the game's wave 1 has 3 raiders at skill 0.37 (wave 2: 4 at 0.44);
- the lab uses 4–6 raiders at skill 0.6.

S9a tests which difference matters, and §35–36 will be corrected from its result.

### S9a. What makes the hold help: force ratio or raider skill (lab), and a range-keyed hold (game and lab)

- **Part 1 (bridge, Swarm Lab):**
  - Raiders only, 8 drones, AI pilot. Hold 0 vs 6 s (mode 1) in a 2 × 2 design: raiders 3 or 6 × raider skill 0.37 or 0.6. Seeds 39001–39200 per cell.
  - **Prediction:** the hold's gain shrinks or reverses with fewer and weaker raiders, as in the game's wave 1. Interaction contrasts are reported with 95% intervals.
  - No decision rule; the result decides how sections 35–36 are corrected.
- **Part 2 (rule):** `openingHoldMode` 3. As mode 2, the hold covers every attack that follows a form-up, but only while a raider lies within `openingHoldRange` = 1000 m when the attack is recommended. The idea comes from section 36's trace: hold only once the merge has begun.
  - **Expectation, stated before the runs:** given the corrected geometry above, mode 3 will rarely act at the start of a wave, in the game or in the lab.
  - **Game arms (seeds 42001–42400):** no hold, mode 1 (default) and mode 3, all with a 6 s hold.
  - **Swarm Lab checks (seeds 42401–42600, mode 3 − mode 1):** late swarm; raiders only.
- **Primary:** game ΔJ(10) mode 3 − mode 1 < 0, with the 95% interval excluding 0.
- **Decision rule:** make mode 3 the default only if the primary is confirmed and the upper end of the 95% interval in both lab checks lies below +3.

### S9b. The new-axis detector, replicated at a larger sample

- **Design:** as section 36's S8b on fresh seeds 38001–38960 (960 engagements): default vs new axis 45° with `maxAxes` 4, against the early split.
- **Misfire checks** (seeds 38001–38320): no feint; a 5 s staggered attack.
- **Primary:** ΔJ(10) new axis + 4 axes − default < 0, with the 95% interval excluding 0. The pooled estimate with S8b (1,280 engagements) is reported as a secondary.
- **Decision rule:** make the rule part of the threat-aware split's defaults (`splitThreat.newAxis` 45, `maxAxes` 4) if the primary is confirmed and both misfire checks' upper limits lie below +3.

### S9c. Dead-time compensation in the game's own waves

- **Design:** the game harness (`?devtest=gameOpening`) with degraded comms and a re-tasking delay τ = 2 s, from the start to wave 3 (the first swarm wave) cleared, the pilot dead, or 300 s. Lead speed 0 vs 230 m/s, with the default 6 s mode-1 hold in both arms. Seeds 40001–40400.
- **Primary:** ΔJ(10) lead 230 − lead 0 < 0, with the 95% interval excluding 0.
- **Secondary:**
  - pilot losses;
  - wave 3 cleared;
  - re-tasks per run.
- **Decision rule:** set `CONFIG.retask.leadSpeed` = 230 m/s by default if the primary is confirmed. It acts only when a re-tasking delay is set, so it changes nothing in default runs.

### S9d. Chatter audit (descriptive)

- **Definitions:**
  - A **flip-flop** is an automation decision a → b followed by b → a within 5 s.
  - A fight **chatters** if it has 3 or more flip-flops.
  - A scenario chatters if 5% or more of its fights do.
- **Swarm Lab scenarios** (default settings, decision logs via `?mech=1`, seeds 41001–41200):
  - late swarm (8 drones, 4 raiders, 32 locusts 25 s in);
  - swarm only;
  - raiders only (6);
  - three axes (12 drones, 2 raiders, 48 locusts, threat-aware split);
  - three axes staggered 5 s;
  - late swarm with degraded comms;
  - late swarm with 2 s track scans and 25 m noise;
  - late swarm with degraded comms, τ = 2 s and a 230 m/s lead.
- **Game:** the decision logs of section 36's no-hold runs and of S9a's and S9c's game runs.
- **Report:** per scenario, the order changes per fight, the share of chattering fights, and the transitions involved.
- **Follow-up:** a scenario that chatters gets a fix (hysteresis on the responsible threshold), pre-registered separately before it is tested.

### Addendum (2026-11-30, after S9a–S9d, before any of these seeds were run): S9e and S9f

**Findings that motivate the addendum:**

- **S9a showed that neither force ratio nor raider skill explains the game reversal.** The hold helped in the lab in all four cells (−22 to −41).
- **Mode 3 lost the lab gain (+32, +35).** At the first decision the lab's raiders are still far, so the lab gain comes from holding while raiders approach from afar.
- **The difference lies in the order the wing holds.** In the lab the wing starts in defend, so during the hold it escorts the pilot. In the game the hold follows a form-up, so the wing sits in formation.
- **S9d found chatter between attack and screen.** It occurred in the three-axis engagements with 2 raiders, 5.5% of fights with simultaneous groups and 11.5% with staggered ones. The swarm trigger has no hysteresis: the wing screens when 4 or more locusts lie within 1800 m and stops when fewer do.

### S9e. Escort during the hold

- **Rule:** `openingHoldMode` 4, timed as mode 2. While the hold runs, the wing is ordered to defend (escort the pilot) instead of staying in form-up; the attack follows when the hold ends. Where the wing already defends, as at the lab's first decision, mode 4 equals mode 2.
- **Game arms (seeds 43001–43400):** no hold, mode 2 and mode 4, each with a 6 s hold, using the same harness as S9a.
- **Primary:** ΔJ(10) mode 4 − no hold < 0, with the 95% interval excluding 0.
- **Secondary:** mode 4 − mode 2.
- **Swarm Lab checks (seeds 43401–43600), mode 4 − mode 1:** late swarm; raiders only. Both are expected to be identical.
- **Decision rule:** make mode 4 the default if the primary is confirmed and both lab checks' upper limits lie below +3.

### S9f. Hysteresis on the swarm trigger

- **Rule (`swarmExit` H m):** while the wing screens, it keeps screening as long as at least one locust lies within trigger + H. Entry is unchanged (4 locusts within the trigger). This makes the screen harder to leave than to enter. H = 300 m is fixed in advance.
- **Design:** H = 0 vs H = 300 on seeds 44001–44200 in four scenarios:
  - three axes;
  - three axes staggered 5 s;
  - late swarm;
  - swarm only.
- **Primary (non-inferiority):** ΔJ(10) pooled over the two three-axis scenarios. The upper end of the 95% interval must lie below +3.
- **Secondary:**
  - flip-flops per fight and the share of chattering fights;
  - ΔJ(10) in each scenario.
- **Decision rule:** make H = 300 the default if:
  - the primary holds;
  - the share of chattering fights falls below 5% in both three-axis scenarios;
  - the upper limits for late swarm and swarm only lie below +3.

## 2026-11-30 (tenth batch): how the fight begins, and a larger test of swarm-trigger hysteresis (FINDINGS §38)

Queue: `.smoke/s10/queue.sh`. Same conventions as above. Written before any of these seeds were run. Development seeds 46901–46902 were used to check the new lab options and are excluded.

### S10a. How the fight begins: the wing's starting posture and the raiders' arrival

- **Background:** section 37 excluded raider number and skill. Escorting during the hold recovered most of the per-wave hold's harm in the game, but not all of it. Two differences in how a fight begins remain:
  - **Starting posture.** The lab's adaptive wing starts in defend. When raiders are present at t = 0, its first decision is an attack, so the hold is spent escorting. In the game the wing forms up first.
  - **Raider arrival.** The lab's raiders exist from t = 0. The game's waves appear about 3 s in, after the wing has formed up and while the pilot flies on.
- **New Swarm Lab options:**
  - `startOrder` 1 starts the adaptive wing in form-up.
  - `raiderDelay` d spawns the raiders d s in, at the same offset from the leader, with the same random draws.
  - With `raiderDelay` 3 the lab reproduces the game's sequence: form up, then attack when the raiders appear.
- **Design:** raiders only, 8 drones, 3 raiders at skill 0.37 (the game's wave 1). A 2 × 2 of start order (defend, form up) × raider delay (0, 3 s), with three hold arms:
  - no hold;
  - a 6 s mode-2 hold;
  - a 6 s mode-4 hold (escort during the hold).

  Seeds 46001–46400 in every cell.
- **Primary:** the hold effect (mode 2 − none) is larger, that is worse, when the wing starts in form-up than in defend, pooled over the raider delays. The interaction must be > 0 with its 95% interval excluding 0.
- **Secondary:**
  - the hold effect in each of the four cells;
  - whether the form-up, 3 s delay cell reproduces the game's sign (hold − none > 0);
  - mode 4 − none in each cell;
  - the raider-delay main effect and interaction.
- No decision rule: this traces a mechanism.

### S10b. Swarm-trigger hysteresis: a larger non-inferiority test

- **Design:** as section 37's S9f (H = 0 vs H = 300 m) on fresh seeds.
  - Three axes and three axes staggered 5 s: seeds 47001–48000 each (1,000 fights per scenario).
  - Late swarm and swarm only: seeds 47001–47400 each.
- **Primary (non-inferiority):** ΔJ(10) H 300 − H 0, pooled over the two three-axis scenarios (2,000 pairs). The upper end of its 95% interval must lie below +3.
- **Secondary:**
  - chattering fights per scenario;
  - ΔJ(10) per scenario;
  - the pooled estimate with S9f.
- **Decision rule:** make `swarmExit` 300 m the default if:
  - the primary holds;
  - chattering fights stay below 5% with H = 300 in both three-axis scenarios;
  - the upper limits in the late-swarm and swarm-only scenarios lie below +3.
