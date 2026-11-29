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
