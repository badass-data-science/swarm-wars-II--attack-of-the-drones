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
