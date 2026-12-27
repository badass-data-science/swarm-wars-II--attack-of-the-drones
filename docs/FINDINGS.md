# Findings: human–swarm supervision in Swarm Wars II

Preliminary simulation results from *Swarm Wars II: Attack of the Drones*, a cockpit starfighter game built to study how one human pilot supervises a wing of uncrewed drones. Models, equations and full methods are in [RESEARCH_NOTES.md](RESEARCH_NOTES.md); this page summarizes what the experiments have shown so far.

> **Caveat.** Every result here comes from the Swarm Lab, where a FighterAI leader (skill 0.6) stands in for the human pilot. The results describe the swarm and its policies under a competent but non-strategic leader. They do not predict human performance; that is what study mode is for.

## Summary

> **All experiments were run again on version 0.0.4, and not every result held.** The table below gives the results as first found; [section 39](#39-replication-the-experiments-rerun-on-version-004) gives each one's outcome on the rerun. Rows 17, 26, 31, 34, 37, 41 and 55 were not replicated, wholly or in their main part.

| # | Finding | Strength of evidence |
|---|---|---|
| 1 | Attack ends fights about 68 s sooner than Defend, at the cost of about 14 more damage to the pilot | Both paired CIs exclude zero |
| 2 | A drone screen on the threat axis raised pilot survival against swarms from 30% to 95% | McNemar p < 0.001 |
| 3 | Matching the weapon to the threat (flak against swarms) mattered more than any order or automation level | Large effect: wins 10–25% → 80–95% |
| 4 | More automation gave more protection; veto held up better than consent when the operator was slow | Dose-response significant; veto vs consent not yet significant |
| 5 | Radio degradation (latency, loss, range) had no detectable effect in these scenarios | Flat across sweeps |
| 6 | A shared random-number stream produced a spurious "comms effect"; per-agent streams removed it | Methodological |
| 7 | Placing a reactively deployed screen 500 m out instead of 220 m cut pilot damage from 114 to 2, because the defense starts deeper | Δ −113 [−133, −93], n = 40; replicated in a harder scenario (pilot lost 75% → 5%, p < 0.001) |
| 8 | Deploying the screen long and then contracting it closer gave no robust benefit over staying at 500 m | Effects small, inconsistent in sign, no survival difference |
| 9 | Swarms attacking from three directions raised pilot damage by 45–80 against a single screen | Δ +44.9 [+26.3, +63.4] and +79.7 [+44.8, +114.5], n = 40 |
| 10 | Splitting the screen across attack directions protected the pilot but cost kills, and the cost depends on drones per disk | Damage reduction replicated in 4 of 4 scenarios; win cost is a trend |
| 11 | Drones were flying into the pilot in up to a third of fights; a safety bubble with look-ahead stopped all of it at no measurable cost | Contacts 22–35% of fights → 0 (p ≤ 0.004); no significant change in wins or damage |
| 12 | The safety bubble has a sweet spot: 25–40 m. At 100 m the pilot is lost four times as often | Pilot lost 8% → 32%, p = 0.006 |
| 13 | Splitting the screen only when each disk gets enough drones did not beat the trade-off; it just chose a side of it depending on wing size | Pooled pilot-survival benefit at best marginal (p = 0.035 uncorrected); no win difference |
| 14 | Splitting by urgency (group size ÷ time to arrival) is better than splitting by size; skipping later waves or small groups saves drones but lets them through | Threat-aware vs single: −26 to −50 damage in 4/4 simultaneous scenarios; filters cost +31 and +17 damage |
| 15 | With an explicit price per drone λ (in pilot damage points), urgency split is best below about 6.5 points, threat-aware from 6.5 to about 21, and a single screen above that. A rule that prices each group separately could not do better than choosing among those three | Pooled break-even points replicated on a second seed set (6.5 vs 6.4; 18.8 vs 23.5); the per-group rule did worse than threat-aware at λ = 20 and 40 (both CIs exclude zero) |
| 16 | A study protocol can now infer the drone value λ an operator acts on from their choices. In simulation, 12 choices recover a consistent operator's λ to within one policy band; very noisy choosers need many more. λ above about 42 can only be bounded from below | Parameter recovery with 16,800 simulated operators; no human data yet |
| 17 | A short re-tasking delay (2–5 s per order change) more than doubled pilot losses, because the drones are re-tasking just as the swarm arrives. Starting the screen earlier by the distance the swarm closes during the delay recovered much of that loss | Pilot lost 13% → 31% (p < 0.001); with a 230 m/s lead 31% → 23% (p = 0.004), n = 120. Both replicated on independent seeds (section 17): 26% → 42% (p = 0.066), and 42% → 31% with the lead (p = 0.012) |
| 18 | The best override hold time depends on the operator: 20 s suited operators whose orders have a purpose, while for erratic operators the shortest hold was best (+11.5 J per 10 s of hold) | Purposeful operators, 2.5 s vs 20 s hold: the pilot was lost in 64 fights only with the shorter hold and 23 only with 20 s (p < 0.001); erratic operator at a 40 s hold: pilot lost 33% vs 13% with no operator |
| 19 | A hold that adapts to whether the operator insists on their orders did no better than the fixed hold it started from. A single fight gives too little evidence, and insisting is the wrong signal for operators whose useful orders are rare | Starting at 20 s: ΔJ +0.4 [−0.6, +1.3] vs fixed 20 s; starting at 2.5 s: +1.5 [−0.3, +3.3] vs fixed 2.5 s; n = 1080 paired fights each |
| 20 | Replaying each override with and without it gives an accurate, additive measure of what that override was worth. But a trust policy chosen from 80 training engagements did no better than always ignoring the simulated operators, because the differences between policies were small next to the error from 80 engagements. Only the erratic operator was clearly harmful | Per-override estimates matched whole-policy runs within 3 J; three seed sets gave +21, −26 and −2 J for the same comparison (permutation p < 0.001) |
| 21 | The seeds are fine. Spread between blocks of seeds is what chance predicts, and results do not depend on run order or on how large the seed numbers are. The earlier conflict between seed sets was sampling noise in a heavy-tailed outcome, made worse by attention to extreme comparisons. Revised estimate: the anticipatory operator is roughly neutral (it was reported as harmful) | 31 fresh blocks, 1,240 seeds: Q = 35.4 on 30 df (p ≈ 0.23); ΔJ −3.6 [−7.8, +0.6]; a pre-registered low-vs-high seed test came out in the opposite direction |
| 22 | With 400 engagements per operator, a trust record scored at the level of the operator's whole pattern of overrides is calibrated and picks the best hold policy for each operator. It matches the hindsight optimum and beats the 20 s default. Scoring overrides one at a time misjudges an operator who overrides often. Held 20 s, purposeful operators' orders measurably save the pilot | Calibration slope 1.02, correlation 0.89 (one at a time: 0.67, 0.56); test J 136.6 vs hindsight 135.7, default 145.3; panicky operator, pilot lost 28% → 12% at τ = 2 (p < 0.001) |
| 23 | Study replays can score a person's wing orders: re-simulate each trial with their recorded flying and the orders removed or shortened. Because recorded flying cannot react, this makes any change look 12–16 J worse than it is. With that bias corrected from the Swarm Lab, the replay-based trust record picks hold policies as well as true counterfactuals do, and per-person choices from a few trials beat the default | Open-loop vs true counterfactual: r = 0.78 across cells, bias +12 to +16 J; corrected policy test J 136.1 vs 136.6 (true counterfactual) and 145.3 (default) |
| 24 | The threat-aware split saves drones by not splitting for groups that arrive later, not by ignoring small groups. The window for "arriving together" works as a single price knob from urgency split to a single screen. A rule that sets it from the drone value matched the existing λ selector; its apparent advantage at λ = 30 did not replicate on a third seed set, so the game keeps the three-way selector | Timing only vs urgency split: −0.95 drones (training) and −1.08 [−1.33, −0.83] (fresh seeds), ΔJ(10) −6.9 [−12.2, −1.7]; four-band vs selector at λ = 30: −10.6 ± 6.8 (test), +3.5 ± 6.3 (third set) |
| 25 | Against a single-direction swarm, the win rate has a sharp threshold in wing size, and the drones needed grow more slowly than the swarm (about locusts^0.68). By 12–16 drones the pilot is safe; more drones only shorten fights and save drones. Losses grow with the swarm, not the wing, and the wing's collective motion shows no transition | 42 cells × 80 paired seeds; one 4-drone step adds 60–82 win-rate points; losses ≈ 0.064 · locusts^1.13 · drones^−0.26 (±0.29) |
| 26 | In staggered attacks, the timing filters that save drones let later waves through, and a late release (a disk once a later group is within 10 s of arriving) does not fix it: the wave appears only about 11 s out. Only a disk committed at first sight protects, and that costs drones in simultaneous attacks | Pre-registered test, 1,440 paired engagements: late release − timing only ΔJ(10) −1.0 [−3.0, +1.0]; staggered, timing only − urgency split Δdamage +10.4 [+5.5, +15.4] |
| 27 | A new-contact rule fixes staggered attacks when waves appear inside tracking range: give a disk at once to any group that appears after the fight's first contact, and keep the timing filters for groups visible from the start. That is the lab default geometry (2.3–2.45 km from the pilot), inside the game's 1.8–2.6 km spawn range. When waves launch beyond tracking range (3.0–3.5 km) a 2 s grace period misfired, and with 4 s the rule is harmless but gains nothing: late waves are first seen 4.5–8 s after launch, so detection, not assignment, is the likely limit. It is now on by default (4 s) | Lab default: ΔJ(10) −4.9 [−9.0, −0.7], replicated −4.3 and −5.6; 3.0–3.5 km, pre-registered: −0.8 [−2.2, +0.6] |
| 28 | The new-contact rule is confirmed across the game's spawn range (1.8–2.6 km): it cuts pilot damage and pilot losses against staggered attacks for a small drone cost and never changes fights where waves arrive together. Section 24's null beyond tracking range was most likely noise; a longer detection range adds nothing | Pre-registered: staggered ΔJ(10) −2.8 [−5.0, −0.7], pilots saved/lost 29/14 (p = 0.032); simultaneous identical in 2,871/2,880; detection-range interaction +3.4 [−1.8, +8.7] |
| 29 | Against three attack directions a single screen leaves a floor of pilot losses that more drones barely lower, and the threshold wing size scales worse (N50 ∝ M^0.84); the split screen removes the floor and restores one-direction scaling (M^0.71), cutting J(10) by 13–44 points from 8 drones up. Against two directions it buys nothing. A cost per drone fielded puts the best wing at 12–16 drones either way | 12,480 paired engagements, 80 seeds per cell; most three-direction cells' CIs exclude 0 |
| 30 | Confirmed: against three attack directions, splitting the screen only when every disk gets at least 4 drones saves pilots at every wing size, for about one drone per fight; it beats always splitting on J(10) with half the drone losses, except with a small wing | Pre-registered, 960 paired fights: pilots saved/lost 89/25 (p ≈ 10⁻⁹), ΔJ(10) −8.7 [−13.6, −3.8] |
| 31 | A split rule chosen from the scaling map (threat-aware only against ≥ 3 directions with ≥ 8 drones) is the best split rule tested: no drones wasted against two directions, as good as the threat-aware split against three, far better than the gate of 4 | Pre-registered, 7,680 engagements: map − threat-aware (2 directions) ΔJ(10) −3.6 [97.5%: −6.7, −0.4]; map − gate 4 −10.5 [−13.6, −7.5] |
| 32 | The new-contact rule's missing gain at 1.8 km has no mechanism and is consistent with noise | Heterogeneity across distances p = 0.22 |
| 33 | Revealed drone-value groundwork: no attack reliably fills the λ 12.75–20.75 gap (E10's break-even 16.25 did not replicate: 25 [13.25, 44.25]); mid-fight policy switching is built, replays exactly, and with simulated pilots neither helps significantly (new wave −3.6 [−8.5, +1.4]) nor harms (erratic +1.0 [−1.0, +3.1]) | Pre-registered; 240 + 7,680 engagements |
| 34 | Boyd Cycle, value of tempo: delaying the automation's screen decision costs once the delay exceeds the 1–2 s of slack before the swarm arrives; deciding earlier buys nothing. Tempo is set by the threat's kinematics (decide 0.2 s, act ≈ 7.6 s, detection to arrival ≈ 14 s) | Pre-registered, 391 paired counterfactual series: asymmetry A = +23.2 [+5.6, +40.8]; +4 s delay ΔJ(10) +20.1 [+9.2, +31.0] |
| 35 | Boyd Cycle, observe: the main conclusions (screen vs defend, split vs single, new contact) survive radar-like tracks with 2 s scans and 25 m noise | Pre-registered: ΔJ(10) −28.5, −28.7, −7.9 at a 2 s scan, all intervals excluding 0 |
| 36 | Boyd Cycle, an orienting enemy: a feint through the weakest disk backfires on the attacker (it costs the enemy tempo), and commitment does not make the wing more exploitable | Pre-registered, both hypotheses failed: feint − none ΔJ(10) −20.0 [−25.4, −14.5]; commitment interaction −5.8 [−12.1, +0.6] |
| 37 | Decision criticality (Boyd H3): the cost of a 3 s delay is concentrated in reactions to a new threat (a new wave after a lull +81, a swarm met from defence +61); ending a phase is not time-critical | Pre-registered: move-to-screen minus other decisions +19.3 [+4.1, +34.5]; 571 decisions in 200 fights |
| 38 | Feints that detour, through a disk or through the gap between disks, cost the attacker more tempo than they gain against this wing | Gap feint − none ΔJ(10) −18.4 [−25.5, −11.3] (pre-registered hypothesis failed) |
| 39 | No small-wing exception to the map rule is needed (section 28's hint was noise), and single-attack break-evens are too noisy to place a drone-value design point in a gap of a few λ | Threat-aware − map rule, 8 drones: ΔJ(10) −0.1 [−3.9, +3.7]; E9 break-even 28 (expected 13–21) |
| 40 | Holding the automation's opening attack order 3 s does not reliably help (section 32's +24 did not replicate at 3 s), but longer holds of 4–8 s do in the late-swarm fight, and 3 s helps against raiders alone; it is not adopted as the default | Pre-registered primary failed: ΔJ(10) −8.4 [−20.4, +3.5]; h = 6 s −28.0 [−40.1, −15.9] and raiders only −23.6 [−33.0, −14.2] are leads |
| 41 | An attacker that splits one group in two before the wing has seen it hurts the wing, the first enemy change found that does; attacking the screen's drones instead of the pilot trades drones for pilot damage and nets nothing | Split early − none ΔJ(10) +14.5 [+3.9, +25.1] (secondary, pre-registered direction); attack the screen − none −4.8 [−10.6, +0.9] (primary failed) |
| 42 | A 3 s delay of the swarm response costs only when the screen replaces a defensive posture; replacing an attack it costs nothing. Pooled over three seed sets the delay costs +10 | From defend +41.0 [+18.0, +64.0] vs from attack −0.4 [−9.2, +8.3]; primary +5.3 [−3.1, +13.6] failed; pooled +10.2 [+4.4, +16.0] (n 786) |
| 43 | Holding the automation's opening attack order 6 s, while no swarm is in sight, cuts the pilot's damage from raiders by about four fifths; adopted as the default | Pre-registered, confirmed: ΔJ(10) −27.7 [−39.6, −15.8] (late swarm), −32.7 [−41.9, −23.5] (raiders only); fights that open with a swarm in sight unchanged |
| 44 | Neither four bearing axes nor a two-drone reserve counters the early split, and the early split's own cost is smaller on fresh seeds (+6.3) except when the split half aims at a point nearer the pilot (+15.1) | Pre-registered primary failed: interaction −0.3 [−6.1, +5.4] |
| 45 | Leaving the escort for the screen 3 s late is very costly against a swarm alone (+129), but screening earlier from the escort gains little, because the wing is not late to begin with. *Corrected in section 36: the earlier-trigger arm made the wing switch back and forth between orders, so its result does not measure an earlier screen.* | Forward escort −5.5 [−12.2, +1.1] (primary failed); earlier trigger −6.8 [−13.4, −0.1] (flawed arm) |
| 46 | The 6 s opening hold never acts in the game's own waves (the wing forms up first), and extending it to every attack after a form-up hurts; a rule confirmed in the lab's geometry did not transfer | Pre-registered: mode 1 identical to no hold in 400/400 game runs; mode 2 − mode 1 ΔJ(10) +15.3 [+3.9, +26.7] (primary reversed) |
| 47 | The early split hurts by timing: the re-routed half arrives 13 s after the rest, from between two disks, with fewer drones on its bearing, and does the most damage per locust | +10.4 [+3.8, +17.0] over 320 fights; the halves together +5.3 [+0.1, +10.6] pilot damage (descriptive) |
| 48 | When the wing is late (degraded comms, 2 s re-tasking), a forward escort cannot act at all. *The earlier-trigger arm made the wing switch back and forth between orders (corrected in section 36, where a consistent earlier trigger cuts the cost by half).* | Forward escort −0.0 [−0.2, +0.1] (primary failed); earlier trigger −4.1 [−7.6, −0.6] (flawed arm) |
| 49 | Holding each wave's attack hurts in the game because the hold puts the drones behind the merge. Raiders reach the pilot 5–8 s after the attack call whatever the wing does, and even a 2 s hold costs as much as 6 s | Descriptive, 1,600 game runs: pilot damage in the 30 s after the first hold in 283/400 runs against 43/400 with no hold; 2 / 4 / 6 s hold − none +13.6 / +14.3 / +15.3 |
| 50 | A detector that gives a disk to a bearing cluster appearing off every known axis finds the early split's late half in 71% of fights and does no harm elsewhere, but its gain is not significant; it stays off | Pre-registered primary failed: ΔJ(10) −4.1 [−9.8, +1.7]; against 4 axes alone, Δdamage −4.4 [−8.5, −0.2]; misfire checks −1.1, −0.2 |
| 51 | For a late wing (degraded comms, 2 s re-tasking), triggering the screen earlier by v·τ at every order (dead-time compensation) halves the engagement cost; the effect saturates at the locusts' boost speed | Pre-registered, confirmed: v = 230 m/s ΔJ(10) −95.5 [−103.2, −87.8], pilots saved/lost 177/13; v = 115 −50.0; v = 350 −93.4 |
| 52 | The opening hold helps in the lab whatever the raiders' number or skill; the game's reversal is not about force ratio. Section 35–36's "raiders start in contact" explanation was wrong: lab raiders start about 2.6 km away | Raiders only, hold 6 s − none: −22.1 to −40.7 in all four cells (3 or 6 raiders × skill 0.37 or 0.6) |
| 53 | Holding only once a raider is within 1 km (mode 3) never acts in the game and loses the lab gain | Game identical 400/400; lab mode 3 − mode 1 +32.3 (late swarm), +35.1 (raiders only) |
| 54 | Escorting the pilot during a per-wave hold (mode 4) removes most of the hold's harm in the game but still does not beat no hold; the default is unchanged | Mode 4 − mode 2 −13.0 [−24.9, −1.1]; mode 4 − none +8.8 [−2.2, +19.7] (primary failed) |
| 55 | The new-axis detector replicates against the early split without misfires; adopted for the threat-aware and value split rules | Pre-registered, confirmed: ΔJ(10) −4.6 [−7.7, −1.5] (960 fights); pooled with section 36 −4.5 [−7.2, −1.8] |
| 56 | Dead-time compensation also works in the game's own waves with degraded comms and a 2 s re-tasking delay; adopted (230 m/s, acts only with a delay) | Pre-registered, confirmed: ΔJ(10) −17.6 [−23.7, −11.5], pilots saved/lost 22/4 (p = 0.0005) |
| 57 | Chatter audit: the swarm trigger chatters between attack and screen against three-direction attacks with raiders (6–12% of fights); hysteresis removes it at no measurable cost, but the pre-registered non-inferiority margin was not met, so it stays off | Chattering fights 6.0% → 0%, 7.0% → 0%; pooled ΔJ(10) +0.2 [−3.5, +4.0] (margin +3) |
| 58 | The opening hold's lab gain comes from how the lab's fights begin. With raiders present from the start, a hold spent escorting helps (−22) and one spent in formation hurts (+6). When the raiders appear after the wing has formed up, as in the game, the opening is already cheap: an escort hold does nothing and a formation hold hurts | Pre-registered, confirmed: hold effect form up − defend start +14.7 [+10.2, +19.3]; game-like opening, escort hold −0.3 [−2.1, +1.4] |
| 59 | Swarm-trigger hysteresis is non-inferior at scale and removes the chatter; adopted (300 m) | Pre-registered, met: pooled three-axis ΔJ(10) −1.6 [−3.4, +0.3] (2,000 fights); chattering fights 3.0% → 0%, 9.5% → 0% |

## How the experiments were run

- **Paired seeds.** Each cell uses the same set of seeds (n = 16, 20 or 40), so each seed is a matched replicate across conditions.
- **Common random numbers.** Every agent and subsystem draws from its own keyed random stream, so changing one setting does not reshuffle the randomness of everything else.
- **Statistics.** McNemar's exact test for binary outcomes (win, pilot survival), paired t-intervals for continuous outcomes (time, damage), Wilson intervals for proportions. Comparisons are against a baseline cell.
- **Determinism.** Every engagement replays bit-identically, verified by a state hash, and any lab trial can be watched in 3D with results identical to the headless run.

## 1. Speed versus protection

Scenario: 8 drones against 6 crewed raiders, n = 16 paired seeds.

| | Defend | Attack | Adaptive |
|---|---|---|---|
| Win rate | 81% [57–93] | 100% [81–100] | 100% [81–100] |
| Time to win | 126 s | 69 s | 61 s |

Paired against Defend:

- **Attack:** Δtime −67.6 s [−93.5, −41.7]; Δpilot damage +14.2 [+4.2, +24.3].
- **Adaptive:** Δtime −75.5 s [−97.8, −53.3]; Δpilot damage +16.1 [+6.7, +25.5].

Focus fire finishes the fight faster but leaves the pilot exposed. This is a robust speed-versus-protection tradeoff.

## 2. Screening: drones as a shield

Scenario: 12 drones against 2 raiders and 32 kamikaze locusts, n = 20 paired seeds, lasers only.

| | Defend | Screen | Adaptive (defend vs swarm) | Adaptive (screen vs swarm) |
|---|---|---|---|---|
| Pilot lost | 70% [48–85] | **5% [1–24]** | 85% [64–95] | 45% [26–66] |
| Pilot damage | 198 | 41 | 207 | 160 |
| Drones lost | 0.2 | 3.7 | 0.1 | 1.8 |
| Wins | 10% | 0% | 5% | 15% |

- **Screen vs Defend:** survival discordance 13/0, McNemar p < 0.001; Δdamage −156.6 [−192.5, −120.7]; fights run 126.8 s longer because they time out.
- **Adaptive (screen) vs Defend:** survival discordance 5/0, p = 0.062. Against raiders alone the two adaptive variants behave identically, so adding screening costs nothing there.

Interposition turns drones into a sacrificial shield. It maximizes pilot survival at the cost of drone losses and mission completion, a clean survival-versus-effectiveness Pareto tradeoff and a natural axis for studying operator preferences.

## 3. Weapon–threat match dominates tactics

Lasers are poorly suited to small kamikaze targets closing head-on at about 400 m/s. Giving drones a turreted, proximity-fused flak gun (520 m/s, 650 m range, ±57° cone, 10 m fuse, 14 m blast) changed outcomes more than any order or automation level.

Scenario: 12 drones against 2 raiders and 32 locusts, n = 20 paired seeds, without → with flak.

| | Drone share of kills | Win | Pilot lost |
|---|---|---|---|
| Defend | 12% → 73% | 10% → 80% | 70% → 0% |
| Adaptive (screen vs swarm) | 5% → 62% | 25% → 95% | 45% → 5% |
| Screen | 2% → 68% | 0% → 0% | 5% → 0% |

Under Screen, pilot damage fell from 58 to 5. Flak is now on by default.

Before flak, adding drones gave little: with lasers only, win rate against 2 raiders and 32 locusts saturated at about 25% from 16 drones upward (0 → 0%, 4 → 8%, 8 → 8%, 12 → 17%, 16 → 25%, 24 → 25%; n = 12).

## 4. Levels of automation

Scenario: 12 drones against 2 raiders and 24 locusts, n = 20 paired seeds. A simulated operator answers drone proposals with a median latency of 2.5 s and accepts 80% of them.

| Level | What the human does | Δpilot damage vs manual | Pilot lost |
|---|---|---|---|
| Manual (Defend) | Gives every order | baseline | 60% |
| Consent | Approves each proposal | −28.5 [−51.8, −5.2] | 35% |
| Veto | Proposal executes unless vetoed | same as consent | 35% |
| Adaptive | Policy acts on its own | −82.8 [−123.3, −42.3] | 30% |

More automation gave more protection, in a dose-response pattern. Veto matched consent here because the operator always answered inside the veto window.

**Slow operator.** At a 12 s median response:

- Consent fell back to the manual baseline (pilot lost 60%, damage 204).
- Veto kept part of the benefit (pilot lost 50%, damage 187, 2.1 auto-executions per engagement).

This matches the direction reported in the levels-of-automation literature, where veto is more robust to slow or overloaded operators. The intervals are wide, so it is not yet significant; the built-in four-level human study protocol is designed to test it.

## 5. Radio degradation barely mattered

With the adaptive policy and a mixed threat, win rates were 62% [39–82] with an ideal radio, 81% [57–93] degraded and 88% [64–97] contested; the intervals overlap. Sweeping range from 300 m to unlimited gave 75–81%, and sweeping latency from 0 to 3 s gave 62–69%.

The likely reason is that orders change only about 3 times per engagement, so delays and lost messages rarely matter. The hypothesis that latency damps the adaptive policy's order switching was not supported. Richer tasking, such as per-drone targets or sectors, should be more sensitive to the radio and is a planned experiment.

## 6. Methodological lesson: common random numbers

An early run showed a large "comms effect" (90% vs 50% wins). It was an artifact: all agents drew from one shared random stream, so changing the radio settings shifted every later random draw and gave each condition effectively different engagements. After giving each agent and subsystem its own keyed stream, the difference vanished. For paired comparisons in agent-based simulation, per-agent random streams are essential, and any new stochastic component in the testbed gets its own stream.

## 7. Screen geometry: where to put the shield

Scenario: 12 drones against 2 raiders and 32 locusts, flak on. Two parameters were swept: the screen range R (distance of the drone disk from the pilot along the threat axis) and the disk spacing s (the sunflower-disk spacing constant; slot i sits at radius s·√(i + ½)).

| Screen range R | 220 m | 300 m | 400 m | 500 m | 650 m |
|---|---|---|---|---|---|
| Adaptive: pilot damage (n = 40) | 114 | 92 | 55 | **2** | 3 |
| Adaptive: win | 88% | 100% | 92% | 100% | 100% |
| Adaptive: pilot lost | 10% | 0% | 0% | 0% | 0% |
| Screen, pre-deployed: pilot damage (n = 20) | 5 | 18 | 51 | 33 | — |

- **Adaptive, paired against R = 220 m (n = 40):** Δpilot damage −22.1 [−35.0, −9.1] at 300 m, −59.2 [−77.8, −40.7] at 400 m, and −113.0 [−132.7, −93.2] at 500 m. Time to win did not change.
- **Why it works.** A trace of 20 seeds shows that at 220 m all pilot damage came from locusts that leaked through the screen, and flak killed locusts at a median of 158 m from the pilot. At 500 m the median kill was 384 m out and no locust reached the pilot.
- **It is a dynamics effect, not just geometry.** The adaptive policy orders the screen from escort formation about 2.5 s before the first kill. With a 220 m slot the wing was still level with the pilot at first contact (mean depth −26 m); with a 500 m slot it was already 121 m out, and 332 m out at 10 s. A farther slot gives the formation controller a larger error to close, so the drones move out faster, and it pushes their engagement boundary (slot + 420 m) away from the pilot.
- **A pre-deployed screen prefers to be close.** Lab trials that start in Screen spawn the drones already on their slots. That screen does best at 220 m, consistent with angular coverage: the 12-drone disk (radius about 118 m) covers ±28° at 220 m but only ±13° at 500 m.
- **Disk spacing did not matter.** Spacing from 15 to 75 m gave no detectable change (Screen pilot damage 0–12; adaptive 80–121, wins 85–95%).

Because a screen is always ordered reactively in play, the game's default screen range is now 500 m. Note that the earlier results in sections 2–4 used 220 m.

## 8. Two-stage screen: deploy long, then contract

The idea was to get the best of both: deploy to 500 m so the defense starts early, then contract to a closer hold range (400, 300 or 220 m) for wider angular coverage. The contraction starts T seconds after the screen order and takes 3 s. Each two-stage setting was compared, paired over 40 seeds, against a screen that simply stays at 500 m.

**Baseline scenario (12 drones, 2 raiders, 32 locusts): no room to improve.** Staying at 500 m already gives pilot damage 2, no losses and 100% wins. With T = 15 s the fights were identical, because the swarm is destroyed before the contraction starts. Contracting at T = 3 s, before the swarm arrives, was slightly worse (damage 9 at a 220 m hold; not significant).

**Harder scenario (8 drones, 2 raiders, 48 locusts).** This scenario first replicated the main range result strongly:

| Single-stage screen | 220 m | 500 m |
|---|---|---|
| Pilot lost | 75% | **5%** |
| Pilot damage | 200 | 41 |
| Wins | 10% | 38% |

Survival discordance 29/1 (McNemar p < 0.001); wins 12/1 (p = 0.003).

Two-stage results, as Δpilot damage against staying at 500 m (95% intervals):

| Hold range | 400 m | 300 m | 220 m |
|---|---|---|---|
| Contract after 6 s | −2.4 [−15.5, +10.7] | −5.2 [−13.9, +3.4] | −9.4 [−18.8, −0.1] |
| Contract after 10 s | −2.9 [−12.2, +6.5] | −2.4 [−14.5, +9.7] | **+17.6 [+1.7, +33.4]** |

- **No survival differences** in any cell (at most one discordant pair).
- **The one apparent benefit is not trustworthy.** Contracting to 220 m after 6 s reduced damage by 9.4, but only just excludes zero, came with fewer wins (22% vs 38%), would not survive correction for six comparisons, and reversed to a significant *increase* in damage when contracting after 10 s.

**Interpretation.** The coverage advantage that motivated contracting did not show up. The likely reasons are that the swarm attacks along a single axis, which the threat-axis tracking already keeps the disk pointed at, and that contracting also pulls the drones' engagement boundary back toward the pilot, giving up the depth that made 500 m work. The screen therefore stays single-stage at 500 m by default; the two-stage schedule remains available as an option (`screenHold`, `screenContractAfter`) for future tests against attacks from several directions or in staggered waves, where coverage may matter.

## 9. Attacks from several directions

So far every swarm came from one direction. In this experiment the locusts are divided into 2 or 3 groups, evenly spaced around the pilot (for example 3 groups at 120° apart), arriving together or in staggered waves. All runs use the adaptive policy with a 500 m screen, 2 raiders and 40 paired seeds.

### A single screen suffers

| Scenario | 2 directions vs 1 | 3 directions vs 1 |
|---|---|---|
| 12 drones, 36 locusts: Δpilot damage | +13.9 [+0.7, +27.2] | +44.9 [+26.3, +63.4] |
| 12 drones, 36 locusts: wins | 100% → 85% (p = 0.031) | 100% → 85% (p = 0.031) |
| 8 drones, 48 locusts: Δpilot damage | +12.2 [−18.5, +42.8] | +79.7 [+44.8, +114.5] |
| 8 drones, 48 locusts: pilot lost | 5% → 12% | 5% → 15% |

The single screen points along the weighted mean bearing of the threats, which swings toward whichever group is nearest. In effect it defends against the groups one at a time, and the others get through in the meantime.

### Splitting the screen

I added an optional split screen. It groups incoming locusts by bearing (up to 3 groups), gives each group a share of the drones in proportion to its size, and places a separate disk on each group's axis. With one group it behaves exactly like the normal screen.

Split vs single screen, 3 directions:

| Wing vs swarm | Drones per disk | Δpilot damage | Wins (single → split) | Pilot lost | Drone share of kills | Drones lost |
|---|---|---|---|---|---|---|
| 8 vs 48 | 2.7 | −37.4 [−68.5, −6.2] | 30% → 10% (p = 0.077) | 15% → 8% | 52% → 33% | 2.4 → 5.6 |
| 12 vs 36 | 4 | −22.5 [−42.4, −2.6] | 85% → 85% | 0% → 0% | 74% → 61% | 1.0 → 2.2 |
| 12 vs 48 | 4 | −31.1 [−56.8, −5.3] | 57% → 50% | 10% → 5% | 67% → 46% | 1.3 → 4.1 |
| 18 vs 48 | 6 | −42.5 [−70.8, −14.1] | 65% → 75% | 15% → 2% (p = 0.125) | 73% → 64% | 1.1 → 2.5 |

- **The pilot is better protected in every 3-direction scenario.** The damage reduction excluded zero in all four.
- **The cost is kills and drones, and it shrinks as each disk gets more drones.** The change in wins went from −20 points with 2.7 drones per disk, to about −7 with 4, to +10 with 6. The individual win and survival differences are not significant, so this is a trend, not yet a result.
- **With 2 directions and a thin wing, splitting backfired.** With 8 drones against 48 locusts, each disk had 4 drones facing 24 locusts; pilot damage rose (+25.2, not significant) and wins fell from 30% to 12% (p = 0.065).
- **Staggered waves reduce the benefit.** With the three groups arriving 10 or 20 s apart, the single screen can deal with them in turn, and the split's advantage shrank to about −11 (not significant).

### Interpretation

Splitting turns a serial defense (one disk swinging between groups) into a parallel one. That always shortens the path from the threats to the pilot, but it divides the wing's fire. When each disk is too thin, it is overwhelmed: drones die and kills drop. This matches Lanchester's square law for aimed fire, where a force's effectiveness grows with the square of the number concentrated. The practical rule this suggests is to split only when each disk can get enough drones (around 5 or more here) and otherwise keep one screen. The split screen is off by default; it can be turned on in the Swarm Lab with `screenSplit`.

## 10. Keeping the drones from hitting the pilot

Until now ships could pass through each other, so a drone flying into the pilot did no harm and went unnoticed. I made ship-to-ship collisions physical (damage grows with the closing speed, the same rule as hitting an asteroid) and measured how often drones hit the pilot.

**The problem.** Drones hit the pilot in 22–35% of fights in three of four scenarios, at relative speeds up to 223 m/s. Almost all of it happened while drones were dogfighting: they use the same combat AI as the raiders, which ignores the pilot, so a drone chasing something that is diving at the pilot follows it straight through the cockpit. Formation flying mostly kept clear, and the screen kept drones hundreds of metres away.

**The fix: a safety layer that overrides every order.** It runs after whatever the drone was about to do:

- **A keep-out bubble.** Each drone must keep 40 m from the pilot. The rule is a control barrier function: with r and v the drone's position and velocity relative to the pilot, it requires 2 r·v + α(|r|² − R²) ≥ 0. The condition is linear in the drone's velocity and lets a drone come as close as it likes as long as it isn't heading in.
- **A 2-second look-ahead.** Each drone projects both ships forward in straight lines; if the predicted closest approach is inside the bubble, it dodges sideways. Sideways is the cheap escape for a 20 g drone: it can sidestep 40 m in about 0.6 s, while stopping head-on from 223 m/s would take about 127 m. The drones always do the dodging, because the pilot can only pull 9 g.
- **Hold fire** when the pilot is near a drone's line of fire.

**Results (40 paired seeds per scenario):**

| Scenario | Fights with a drone hitting the pilot | Near misses (< 25 m) per fight | Wins | Pilot damage |
|---|---|---|---|---|
| Attack, 8 drones vs 6 raiders | 35% → **0%** | 3.8 → 0 | 88% → 92% | 51 → 44 |
| Defend, 8 drones vs 6 raiders | 22% → **0%** | 2.6 → 0 | 48% → 35% | 16 → 11 |
| Defend, 12 drones vs swarm | 22% → **0%** | 3.4 → 0.1 | 72% → 78% | 101 → 111 |
| Adaptive screen, 12 drones vs swarm | 0% → 0% | 1.3 → 0.1 | 100% → 100% | 2 → 0 |

The drop in contacts is highly significant in every scenario where they occurred (p ≤ 0.004). None of the changes in wins, survival or pilot damage was significant. The largest was fewer wins when defending against raiders (not significant, p = 0.41), so that is worth watching.

**How big should the bubble be?** Every radius from 15 to 100 m prevented all collisions, but:

| Bubble radius | 15 m | 25 m | 40 m | 60 m | 100 m |
|---|---|---|---|---|---|
| Near misses per fight (vs swarm) | 2.5 | 0.4 | 0.1 | 0 | 0 |
| Δpilot damage vs 40 m (vs swarm) | +5.6 | +0.1 | — | **+25.4** | **+57.5** |
| Pilot lost (vs swarm) | 5% | 2% | 8% | 15% | **32%** |

A bubble that is too big keeps the drones from defending the space closest to the pilot, which is exactly where the last locusts arrive. 25–40 m gives safety without that cost, and 40 m is the default because a human pilot's turns are not straight lines. Holding fire made no measurable difference.

**For the white paper:** this is a clean safety-versus-protection trade-off, and near misses are now logged in study mode (`wingNearMisses`, `wingContacts`) and in the debrief. Near misses probably erode a pilot's trust in the wing even when nothing is hit, which is a testable hypothesis with human participants.

Note: the results in sections 1–9 were measured before ship collisions existed. Where re-checked (the adaptive screen against swarms), they are unchanged.

## 11. Gated split: split only when each disk gets enough drones

Section 9 suggested a rule: split the screen across attack directions only when each disk would get enough drones (around 5 or more), and otherwise keep one screen. I added that gate (split only if every disk would get at least N drones) and tested N = 3, 4, 5 and 6 against a single screen and an always-split screen. The scenarios were 2 or 3 attack directions, wings of 8, 12 and 18 drones against 48 locusts, and 40 paired seeds, all with ship collisions and the safety layer on.

### Three attack directions

Each cell shows pilot damage / drones lost / wins / pilot lost:

| Policy | 8 drones | 12 drones | 18 drones |
|---|---|---|---|
| Single screen | 122 / 2.8 / 18% / 18% | 83 / 2.2 / 60% / 12% | 73 / 2.4 / 72% / 10% |
| Always split | **70** / 5.9 / 12% / 10% | 63 / 5.0 / 50% / 5% | 46 / 3.7 / 68% / 2% |
| Split if ≥ 3 per disk | 108 / 3.7 / 28% / 10% | 62 / 5.1 / 48% / 5% | 50 / 3.6 / 75% / 2% |
| Split if ≥ 4 per disk | 107 / 3.4 / 32% / 10% | 60 / 5.0 / 48% / 5% | 49 / 3.8 / 75% / 2% |
| Split if ≥ 5 per disk | same as single | 77 / 3.0 / 45% / 10% | 52 / 4.3 / 60% / 2% |
| Split if ≥ 6 per disk | same as single | 89 / 2.9 / 50% / 8% | 47 / 4.1 / 68% / 2% |

- **The gate chooses a side; it doesn't find a middle.** Where the gate allows a split, the result looks like always-split; where it blocks it, it looks like a single screen. With 8 drones, gates of 5 or 6 never allow a split. Gates of 3 or 4 allow only a two-way split (4 + 4), which keeps about a third of the always-split protection at about half its extra drone losses. With 18 drones every gate allows the full three-way split, so they all behave like always-split.
- **Only one damage reduction was clearly significant:** always split with 8 drones, −51.9 [−77.2, −26.6]. The others (−14 to −28) mostly had intervals that just include zero.
- **Pilot survival leans toward splitting, but only marginally.** The pilot was lost in 10–18% of fights with a single screen and 2–10% with a split. No single cell was significant. Pooled over the three wing sizes, the gate of 4 gave 12 fights saved versus 3 lost (p = 0.035), but that is the best of five gate values and not corrected for it. Wins did not change.
- **The cost is drones and time.** Always-split roughly doubled drone losses (for example 2.2 → 5.0 with 12 drones), and with 12 drones every split variant made fights 27–40 s longer.

### Two attack directions

No split variant made a significant difference at any wing size. The single screen handles two groups by swinging between them.

### Compared with section 9

Section 9 was measured before ship collisions and the safety layer existed. With them on, splitting protects the pilot less than it did then: significantly only with 8 drones.

### Interpretation

Splitting buys pilot protection with drone losses and longer fights. A threshold on drones per disk doesn't change that price; it only decides, by wing size, whether to pay it. A better rule would look at the threat itself (how many directions, how close, how large each group is) or at how much the drones are worth, not just at how many there are. The split screen stays off by default. The most promising version (a gate of 4, against three or more directions) deserves a dedicated confirmation run with more seeds before anyone relies on it. **Update (section 27):** that confirmation run, pre-registered on 320 seeds per wing size, confirmed it strongly (pilots saved/lost 89/25, p ≈ 10⁻⁹).

## 12. Threat-aware split: split by urgency, not just by size

Sections 9 and 11 split the wing in proportion to how many locusts each group has, and a drone-count gate only decided whether to pay for splitting. This experiment tests a rule that looks at the threat itself. For each incoming group it measures the size and the time until it reaches the pilot, and treats **urgency = size ÷ time to arrival** as the measure of threat. The rule:

- **Splits only for groups that matter:** at least 4 locusts and 20% of the swarm, arriving within 15 s.
- **Splits only for groups arriving together:** within 6 s of the first. Later waves are left to the single screen.
- **Gives each disk at least 3 drones,** then shares the rest by urgency. If the wing is too small for every disk, it drops the least urgent group.

I fixed these numbers before running anything. The scenarios were 48 locusts in three groups arriving together (8, 12 and 18 drones), uneven groups (50/25/25%), staggered groups (10 s apart), a main group with two small "decoy" groups (70/15/15%), and two groups, with 40 paired seeds each.

### Against attacks from several directions at once, it is the best policy so far

Pilot damage / drones lost / wins:

| Scenario | Single screen | Always split | Threat-aware |
|---|---|---|---|
| 3 groups, 8 drones | 122 / 2.8 / 18% | 70 / 5.9 / 12% | 73 / 5.0 / 18% |
| 3 groups, 12 drones | 83 / 2.2 / 60% | 63 / 5.0 / 50% | **48** / 3.8 / 62% |
| 3 groups, 18 drones | 73 / 2.4 / 72% | 46 / 3.7 / 68% | **35** / 3.0 / 80% |
| Uneven 50/25/25 | 56 / 2.8 / 62% | 39 / 5.0 / 55% | **30** / 4.0 / 70% |

- **Against a single screen,** it cut pilot damage in all four scenarios (−26 to −50, every interval excluding zero). Pooled over the four, it saved the pilot in 15 fights and lost her in 3 (p = 0.008).
- **Against always-split,** it gave the same or better protection with 0.7–1.2 fewer drones lost per fight (significant with 8 and 12 drones). It also won more often: pooled, 39 fights won only with the threat-aware rule versus 21 only with always-split (p = 0.027).

### But its "don't split" filters backfired

| Scenario | Threat-aware vs always split: Δpilot damage | Δdrones lost |
|---|---|---|
| Staggered groups (10 s apart) | **+31.1 [+8.5, +53.6]** | −0.35 (not significant) |
| Main group + two small groups | **+17.3 [+2.6, +32.0]** | −1.52 [−2.49, −0.56] |

The idea that a single screen can deal with staggered waves one at a time was wrong here: splitting still protected the pilot better. The idea that small groups can be ignored was also wrong: 7 locusts still hurt.

### Separating the two parts

To see which part does what, I also ran the rule's **urgency allocation without the filters** (always split, but share drones by urgency with at least 3 per disk). Compared with ordinary size-proportional splitting:

- **Pilot damage was never worse,** and better in two scenarios: −13.2 [−22.5, −3.9] with 18 drones, and −11.1 [−21.1, −1.1] with uneven groups. The staggered and decoy problems disappeared.
- **Drone losses were the same** everywhere (no significant difference).
- **It won more** with 18 drones: 8 fights versus 0 (p = 0.008).

### What it means

There are two separate decisions, and they behave differently:

1. **How to share the drones among the groups.** Sharing by urgency, with a minimum per disk, is simply better than sharing by size: more protection, no extra drone cost.
2. **Whether to split for a given group.** Every "don't split" rule tested so far (drone-count gates, skipping later waves, skipping small groups) just trades the pilot's protection for drones. That is a value judgement, not an optimization.

So the practical rule is:
- **If the pilot's safety comes first,** split for every group and share drones by urgency.
- **If drones are scarce,** the full threat-aware rule keeps most of the protection against simultaneous attacks and loses fewer drones.

Making that choice explicit, with a stated value per drone, is the natural next model, and a clean question for human operators: how many drones is the pilot's safety worth to them?

The split stays off by default in the game; both rules are available in the Swarm Lab (`splitRule` 3 and 4). The single-screen, always-split and gate cells reproduced the previous experiment exactly, confirming the new code left the old rules unchanged.

## 13. Value of drones: putting a price on a drone

Sections 9–12 kept finding the same trade-off: splitting the screen protects the pilot but costs drones, and every rule for when not to split just picked a different point on it. This experiment makes the choice explicit. Each drone gets a value **λ**, measured in pilot damage points (the pilot's ship has 200: shield 100 plus hull 100), and the best screen is the one that minimizes

**J(λ) = E[pilot damage] + λ × E[drones lost].**

λ = 0 means drones are free; λ = 20 means losing one drone is as bad as the pilot taking 20 points of damage (10% of her protection). The scenarios are the seven from section 12 (2 raiders, 48 locusts, 40 paired seeds, collisions and the safety layer on).

### Which policy is best at which price

I compared the three policies on the trade-off frontier: the single screen, the threat-aware rule, and urgency split (split for every group, drones shared by urgency). To check that the result is not specific to the seeds, I ran everything twice, on seeds 1001–1040 and on an independent set, 2001–2040.

Means over the seven scenarios (pilot damage / drones lost / pilot lost):

| Policy | Seeds 1001–1040 | Seeds 2001–2040 |
|---|---|---|
| Single screen | 61.3 / 2.54 / 7.9% | 69.8 / 2.44 / 8.9% |
| Threat-aware | 42.0 / 3.56 / 4.3% | 47.2 / 3.40 / 3.2% |
| Urgency split | 35.5 / 4.55 / 2.5% | 40.9 / 4.39 / 2.1% |

The break-even price between two policies is the extra damage one avoids divided by the extra drones it loses (95% bootstrap intervals over seeds):

| Switch | Seeds 1001–1040 | Seeds 2001–2040 |
|---|---|---|
| Urgency split → threat-aware | λ* = 6.5 [0.6, 13.6] | λ* = 6.4 [−0.6, 14.1] |
| Threat-aware → single screen | λ* = 18.8 [10.6, 29.9] | λ* = 23.5 [15.1, 33.9] |

So the rule is:

- **A drone worth less than about 6.5 points** (3% of the pilot's protection): split for every group and share by urgency.
- **Between about 6.5 and 21 points:** use the threat-aware rule.
- **More than about 21 points** (10%): keep one screen.

The pooled break-even points replicated closely. The per-scenario ones did not: for example, with two attack directions the single screen was best at every price on the first seed set, while urgency split was best up to λ = 8.5 on the second. With 40 seeds, a single scenario does not pin down the ranking, so only the pooled rule should be relied on.

The same comparison can be stated in terms of losing the pilot instead of damage. Switching from a single screen to splitting lowers the risk of losing the pilot by 4–7 percentage points for 1–2 more drones lost, which works out to roughly 17–55 drones per pilot life, depending on the policy pair and the seed set. Pilot losses are rare (2–9% of fights), so this figure is only an order of magnitude: tens of drones per pilot.

### Pricing each group separately did not work

The obvious next step is to apply the price to each attacking group: give a group its own disk only if the damage that disk prevents is worth more than λ times the drones it costs. I fitted that cost-benefit model in a separate experiment (seeds 2001–2040, 12 drones, three groups, the third of them a side group of 4, 8 or 12 locusts), then tested the resulting rule over λ = 0–80 in all seven scenarios.

**Version 1 failed for a mechanical reason.** The size test was applied to each group's current size. A group of 16 that just qualified lost its disk as soon as its first locust died, so the split fell apart in mid-fight. The wing paid the drone cost of splitting without getting the protection. With 12 drones against three groups at λ = 10 it gave 61 damage / 5.0 drones lost, against 48 / 3.8 for the threat-aware rule. Pooled at λ = 10 it was worse than threat-aware by ΔJ +10.4 [+3.0, +17.9].

**Version 2 adds commitment:** once a group has a disk, it keeps it while it lasts. That made the calibration much cleaner. Each row compares giving the side group its own disk with leaving it to the others:

| Side group | Pilot damage avoided | Extra drones lost |
|---|---|---|
| 4 locusts | −4.8 [−15.6, +6.0] | +0.62 [−0.35, +1.60] |
| 8 locusts | **+15.3 [+1.5, +29.1]** | +0.82 [−0.05, +1.70] |
| 12 locusts | **+19.9 [+2.6, +37.3]** | +0.30 [−0.72, +1.32] |

A disk costs about 0.6 drones whatever the size of the group, and it pays off only for groups larger than about 5. A group of 4 is better left to the neighbouring disks. The fitted rule is to cover a group of n locusts if −14.6 + 3.09·n ≥ λ × 0.58, i.e. if n ≥ 4.7 + 0.19·λ.

**Even with commitment, it did not beat simply choosing among the three policies.** As λ rose from 0 to 40, drones lost fell only from 4.55 to 3.84 while pilot damage rose from 38 to 47, and then the rule switched abruptly to a single screen. At λ = 20 and λ = 40 it did worse than the threat-aware rule (ΔJ +13.8 [+4.9, +22.8] and +16.2 [+1.6, +30.7]).

The reason is that drone losses don't depend much on *which* groups get a disk. Each disk costs about the same, and in these scenarios at most one or two groups are ever small enough to skip. The threat-aware rule saves drones some other way. My guess is that its timing filters (split only for groups due within 15 s and arriving together) are what matter, and a rule based on group size alone cannot express that. I have not tested this.

### What is in the game

The `value` split rule (`Squad.screenSplitRule = 'value'`, Swarm Lab `droneValue`) is the three-way selector: urgency split below λ = 6.5, threat-aware below λ = 21, and a single screen above. At each λ it reproduces the matching fixed policy exactly, trial for trial. An optional fourth band (a 2 s arrival window between threat-aware and the single screen) was tested in section 21 and is off by default. The per-group rule stays available for comparison (`droneValueThreshold`, with `splitCommit` 0/1). The split screen is still off by default.

### Asking the operators

Study mode now asks one extra question after each trial, next to the NASA-TLX: *"To keep one of your drones from being destroyed, how much damage to your own ship would you accept?"* (0–100 points, out of the ship's 200). Nothing is recorded unless the participant moves the slider. The answer is saved as `droneValue` in the study bundle, and `analysis/analyze_study.py` reports it by condition. Comparing each participant's stated λ with the break-even points (6.5 and about 21) shows which screen policy they would actually prefer. Within-subject comparisons then test whether the level of automation changes how much people value their drones. Inferring λ from what operators actually do (revealed preference) is the natural follow-up.

## 14. Revealed value of drones: inferring λ from what operators choose

Section 13 asked participants to *state* how much a drone is worth. People often say one thing and do another, so this experiment builds the other half: a protocol that infers the value an operator *acts* on from the choices they make, an estimator for it, and a simulation study of how well the estimator works. No human data has been collected yet; everything here was tested with simulated operators.

### The protocol

`revealed-drone-value` (study mode) shows the operator an intel briefing before each trial (for example, *"48 locusts: groups of 24, 12 and 12 from three directions, arriving together"*). They then choose how the adaptive wing screens them:

| Choice | Policy |
|---|---|
| Cover every group | urgency split |
| Cover the big groups arriving together | threat-aware |
| One screen | single screen |

Each option is shown with its expected damage to the pilot and drones lost for that attack, from the Swarm Lab (80 seeds). The trial is one engagement and ends when the attack is cleared.

A choice reveals a range of λ. For example, choosing *one screen* when it costs 15 more damage but saves 2.5 drones means the operator values a drone at more than 6 points. Several attacks with different break-even points narrow the range down.

**The six attacks were chosen to cover the range of λ.** Section 13's seven scenarios left a gap: no attack had its break-even between 5.6 and 21, which is exactly where the threat-aware rule sits. I screened ten more attack shapes in the lab (40 seeds each), kept the two that filled the gap, and ran them on 40 more seeds. Break-evens of single attacks are noisy: one candidate's moved from 10 / 17.5 to 5.25 / 42 with the extra seeds. The final design, using the numbers operators are shown:

| Attack | Shown damage / drones lost (urgency · threat-aware · single) | Best choice by λ |
|---|---|---|
| D: 2 groups of 24, 12 drones | 12/4.7 · 23/3.7 · 18/2.8 | urgency < 3.25 < single |
| C: 34 + 7 + 7, 12 drones | 19/4.9 · 41/2.6 · 33/2.4 | urgency < 5.75 < single |
| E8: 24 + 12 + 12, **8 drones** | 63/5.8 · 75/4.7 · 90/3.5 | urgency < 11 < threat < 12.75 < single |
| A24: 3 groups of 8, 12 drones | 19/1.6 · 18/1.8 · 40/1.1 | threat < 5 < urgency < 42.25 < single |
| E: 24 + 12 + 12, 12 drones | 32/4.9 · 30/4.0 · 61/2.5 | threat < 20.75 < single |
| A12: 3 groups of 16, 12 drones | 57/5.1 · 56/3.5 · 98/2.2 | threat < 32.5 < single |

Each attack is flown twice (12 trials; the second block runs in reverse order), and the order of the three choices on screen is reversed for half the participants. The stated value question from section 13 is still asked after each trial, so each participant gives both a stated and a revealed λ.

**Making it work in the game.** Until now the game's swarm waves always came from one direction, so the screen choice did not matter in normal play. Swarm waves can now come from several directions, be uneven or arrive staggered, using the same geometry as the lab. The choice is stored with the run, so replays reproduce it.

### The estimator

The estimator is a standard random-utility (logit) choice model. An operator with drone value λ and consistency β picks option k with probability proportional to exp(−β · (damage_k + λ · drones_k)). λ and β are fitted by maximum likelihood, and the 95% interval for λ is the profile-likelihood interval. β measures how consistent someone is. At β = 0.3, an option 10 points better is chosen 20 times as often; at β = 0.1, 2.7 times; at β = 0.03, barely more often than chance.

### How well it recovers λ

I simulated 200 operators for each combination of true λ (2–60), consistency β and number of choices, and estimated each one's λ from their choices alone. "Band correct" means the estimate falls in the right policy band from section 13 (below 6.5, 6.5–21, above 21), which is the decision that matters. The ranges cover true λ from 2 to 30:

| Consistency | 6 choices | 12 choices (protocol) | 24 choices |
|---|---|---|---|
| Fully consistent | band 100%, CI ≈ 7 wide | band 100%, CI ≈ 5 | band 100%, CI ≈ 5 |
| β = 0.3 | band 79–99%, CI ≈ 9 | band 82–100%, CI ≈ 8 | band 88–100%, CI ≈ 6 |
| β = 0.1 | band 48–90%; 37% of CIs unbounded | band 62–94%, CI ≈ 17 | band 66–98%, CI ≈ 12 |
| β = 0.03 (near random) | band 29–62% | band 36–71% | band 45–78% |

- **Twelve choices are enough for reasonably consistent operators.** Six are enough for a perfectly consistent one, but with any noise the second block of six helps a lot (for β = 0.1, unbounded CIs fall from 37% to 19%). That is why the protocol flies each attack twice.
- **The 95% intervals are honest.** They covered the true λ 87–98% of the time with 12 or more choices. With 6 choices and moderate noise, coverage fell to 78%.
- **Near the 6.5 boundary, the band is hard to call.** Operators with true λ between 4.5 and 8 were classified least reliably, because they sit near the boundary between urgency split and threat-aware.
- **λ above about 42 cannot be measured, only bounded from below.** Above that, every attack's best choice is *one screen*, so an operator with λ = 60 looks the same as one with λ = 45. Measuring higher values would need attacks where splitting is much more valuable.
- **End to end with the real game:** a scripted operator with λ = 10 played all 12 trials through the study screens. The estimator returned 8.2 [5.8, 11.0], against the exact range [5.75, 11] implied by its choices. Every one of the 12 stored replays reproduced exactly.

### A bug this found

Replays of runs that ended with the pilot destroyed never passed the determinism check. The final state was recorded in the middle of the last simulation step, but checked at its end. Earlier tests never had the pilot die, so it went unnoticed. The recorded runs themselves were always deterministic; only the end-of-replay check was wrong. It is fixed, and the new study test now replays trials ending both ways.

### Caveats

- **The expected values shown come from the lab's AI pilot.** In the game a human flies, and outcomes will differ. A hands-off test pilot was destroyed within 15–20 s in most attacks. The revealed λ is defined relative to what operators are told, so the inference holds, but the shown numbers are not predictions for that person. A participant whose own results differ from the briefing may start discounting it. Recording that drift is one reason to fly each attack twice.
- **Choosing a policy is not the same as flying under it.** This protocol reveals λ in a deliberate, planned choice. Mid-fight switching is the harder, more realistic case; it needs a free control and is not built yet.

## 15. Order-switching cost and the override hold time

Under adaptive autonomy, an operator's order takes priority over the automation for a fixed *hold* time (20 s so far), and then the automation takes over again. This experiment asks two questions. What does it cost the wing to change orders? And how long should an operator's override hold?

### Setup

- **Switching cost.** After a drone's order changes, it spends τ seconds re-tasking. During that time it keeps flying under its old order and cannot fire. A change of target within the same order costs nothing, and switching back before the change takes effect cancels it. τ = 0 (the default) leaves the simulation exactly as before.
- **Scenario.** The wing must switch: 8 drones and the pilot first fight 4 raiders, then a swarm of 32 locusts arrives 25 s in. The adaptive automation responds with attack, then screen, then attack again.
- **Three simulated operators**, each reacting after about 1.5 s:
  - **Panicky:** "cover me": orders Defend whenever the pilot is hit.
  - **Erratic:** gives a random wing order about every 15 s.
  - **Anticipatory:** orders the screen as soon as 4 locusts are within 2.6 km, earlier than the automation's 1.8 km, and orders Attack once the swarm is gone.
- **Grid.** Each operator (and no operator) × τ ∈ {0, 2, 5} s × hold ∈ {2.5, 5, 10, 20, 40} s, with 120 paired seeds per cell (7,200 fights). J = pilot damage + 10 × drones lost, using the drone value from section 13.

**A methods note.** Pairing seeds helped much less here than in earlier experiments. The correlation of J between paired fights was only 0.12 between τ = 0 and τ = 2 with no operator: a re-tasking pause early in the fight sends the whole engagement down a different path. That is why I tripled the seeds from 40 to 120.

### 1. Re-tasking delays are expensive, because of when they happen

With no operator, a 2 s re-tasking delay raised pilot losses from 13% to 31% (29 vs 8 discordant fights, p < 0.001) and damage from 90 to 126. A 5 s delay raised losses to 28% (p = 0.013) and cut wins from 27% to 7%. There are only about 3 order changes per fight. The damage comes from *when* the dead time falls: the drones stop firing and are still flying their attack orders just as the swarm closes in.

### 2. Starting earlier makes up for the delay

If the drones need τ seconds to re-task, the automation should start screening τ seconds earlier. That means triggering at 1.8 km plus the distance the swarm closes in τ seconds (lead × τ). I tested three lead speeds:

| τ | Lead (trigger range) | Pilot lost | vs no lead | ΔJ vs no lead |
|---|---|---|---|---|
| 2 s | none (1.8 km) | 31% | — | — |
| 2 s | 115 m/s (2.0 km) | 31% | 4/4 | −4.4 [−14.9, +6.2] |
| 2 s | **230 m/s (2.3 km)** | **23%** | **0 lost / 9 saved, p = 0.004** | −10.2 [−23.3, +2.9] |
| 2 s | 345 m/s (2.5 km) | 29% | 8/10 | +2.0 [−13.0, +17.0] |
| 5 s | none (1.8 km) | 28% | — | — |
| 5 s | 230 or 345 m/s (≥ 2.95 km) | 21% | 8/17, p = 0.11 | −13.7 [−31.9, +4.5] |

The best lead was 230 m/s, the locusts' boost speed. A smaller lead was too late and a larger one too early. At τ = 5 s, any trigger beyond the 2.3 km spawn distance starts the screen as soon as the swarm appears. That brought the wing back to its no-delay performance (ΔJ vs τ = 0: −5.9 [−28.2, +16.5]).

This is classic dead-time compensation: a system with a known delay should act earlier by that delay. It also explains the anticipatory operator. Screening at 2.6 km is about 3.5 s early, which **hurt** with no delay (+18 to +23 J; pilot lost 15 vs 2 fights, p = 0.002), was neutral at τ = 2 s and helped at τ = 5 s. An operator who acts early is only helping if there is a delay to make up for.

> **Correction (section 17).** The anticipatory operator's harm at τ = 0 did not replicate. On two further independent seed sets the same comparison gave −26.0 and −2.4 J. Pooled over 200 seeds, holding its overrides for 20 s vs ignoring them was +2.1 [−9.0, +13.2] at τ = 0 and −7.6 [−19.4, +4.1] at τ = 5. The pattern "early action helps only with a delay" is therefore at most a trend for this operator. The automation's own lead (230 m/s) did replicate: pilot lost 42% → 31% at τ = 2 s on seeds 2001–2080 (10 vs 1 discordant fights, p = 0.012).

### 3. How long an override should hold depends on who is giving it

| Operator | Effect of hold time (per 10 s, τ = 0) | Best hold |
|---|---|---|
| Erratic | **+11.5 J [+6.9, +16.0]**; at 20–40 s the pilot is lost 32–33% vs 13% with no operator (p < 0.001) | shortest (2.5 s): the automation absorbs most of the noise (+7.4 J, not significant) |
| Panicky | −0.4 [−4.9, +4.1] | flat trend, but 20 s is clearly better than 2.5–10 s (see the correction below) |
| Anticipatory | +0.9 [−0.9, +2.7] | flat; this operator re-issues orders itself, so the hold hardly matters |

Pooled over the panicky and anticipatory operators and all τ, **20 s was best**. Shorter holds lost the pilot more often (2.5 s: 64 vs 23 discordant fights; 5 s: 44 vs 16; 10 s: 42 vs 15; all p < 0.001). 40 s was slightly worse than 20 s (+2.9 J, not significant; +7.4 [+1.2, +13.7] at τ = 0). When the operator is erratic, the order is reversed.

**A simple model explains the pattern.** Take an operator who re-issues an order h + t_r seconds after the last one: h is the hold, t_r the time until they re-issue it. Each cycle has two order changes costing c each. The wrong order is in force for a fraction h/(h + t_r) of the time, doing harm at rate v. The cost rate is (2c + v·h)/(h + t_r), and its slope in h has the sign of v·t_r − 2c.
- **Long holds win when switching is costly compared with the harm of a wrong order** (2c > v·t_r).
- **Short holds win when switching is cheap compared with that harm.**

A re-tasking delay raises c, so it should push toward longer holds. The data agree in direction: the erratic operator's slope fell from +11.5 at τ = 0 to +3.6 and +7.5 at τ = 2 and 5. The model has no situation changes, so it misses the small penalty at 40 s, when a hold outlasts the swarm phase and stops the automation from switching back to attack.

> **Correction (section 16).** I first explained the panicky operator's preference for 20 s as ping-pong: reverting "cover me", the operator ordering it again, and so on. The data do not support that. This operator gives only about 1.3 orders per fight and almost never re-issues one within 10 s of a reversion. The real cost of a short hold is an *aborted manoeuvre*. Getting from the screen 500 m out back to the escort takes the drones 2–3 s, so a 2.5 s hold reverts "cover me" about as they arrive: they pay for the trip both ways and never deliver the close escort. Time in Defend rose from 14 s at a 2.5 s hold to 39 s at 20 s. Held for 20 s, "cover me" was roughly neutral compared with no operator (+9.4 J, not significant); held for 2.5 s it was harmful (+22.1 J). The dwell-time model needs one more term: an order has to be held at least as long as it takes to carry out.

### What it means

- **For design:** if drones need time to re-task, the automation should trigger earlier by that time × the threat's closing speed. The trigger lead is in the code (`CONFIG.retask.leadSpeed`, on at 230 m/s since section 37); re-tasking delays are off by default, so it acts only when one is set.
- **For the hold time:** no single value suits every operator. 20 s (the current default) is right for operators whose orders have a purpose; erratic overrides need short holds. That argues for a hold that adapts to how reliable the operator's overrides have been, which links directly to the trust-calibration experiment.
- **Caveats:** the three operators are simple caricatures, the scenario has one swarm phase, and many cells were compared. The pre-planned questions (effect of τ, hold slope per operator, lead compensation) are the ones to rely on.

## 16. Adaptive override hold: learning how long to hold an operator's order

Section 15 found that no single hold time suits every operator. This experiment tests whether the wing can learn the right hold for the operator it has, during the fight.

### The rule

The rule follows section 15's dwell-time model. A long hold pays when the operator would order the same thing again soon after the automation reverts it, so it adapts on what happens after each reversion:

- **Re-issued within 10 s** (the operator insists): the hold doubles, up to 20 s.
- **Not re-issued within 10 s:** the hold halves, down to 2.5 s.

I fixed these numbers before running anything and used the same operators, scenario and 120 seeds as section 15, so every comparison with a fixed hold is paired. Existing behaviour is unchanged when the rule is off (a re-run fixed-hold cell matched exactly). In the game it is off by default (`CONFIG.holdAdapt`).

### Results

Adaptive minus fixed hold (ΔJ, J = pilot damage + 10 × drones lost; pooled over operators and τ, n = 1080 paired fights):

| Starting hold | vs fixed 2.5 s | vs fixed 20 s | Worst operator (regret vs its best fixed hold) | Final hold: panicky / erratic / anticipatory |
|---|---|---|---|---|
| 20 s (pre-registered) | +3.6 [−1.4, +8.6] | **+0.4 [−0.6, +1.3]** | erratic: +25 to +40 | 10–15 / 11–12 / 15–16 s |
| 2.5 s (follow-up) | **+1.5 [−0.3, +3.3]** | −1.8 [−6.9, +3.4] | panicky: +13 to +28 (pilot lost 33 vs 5 fights at τ = 2, p < 0.001) | 2.5 / 3.4–3.8 / 3.2–3.7 s |

- **Either way, the adaptive hold behaved like the fixed hold it started from.** Starting at 20 s it matched fixed 20 s almost fight for fight, and starting at 2.5 s it matched fixed 2.5 s. It never beat the best fixed hold.
- **It learns too slowly.** A fight gives only 1–4 reversions to learn from. Starting at 20 s made this worse: with a long hold the erratic operator usually gives a new order before the old one expires, so it is rarely reverted and the rule gets little evidence (about 2 updates per fight).
- **Starting short exposes the second problem.** Starting at 2.5 s, the rule quickly and correctly shortened the hold for the erratic operator (regret ≈ 0, −36.5 J vs fixed 20 s at τ = 0). But it judged the panicky operator to be noise too. That operator re-issued "cover me" within 10 s of a reversion only 0.01–0.07 times per fight, because it reacts to being hit, not to being overruled. Its orders are rare but purposeful, and they need time to take effect (the correction in section 15).

### What it means

Whether an operator re-issues orders is the wrong evidence. It separates operators who give orders often, but not one whose orders are rare and need time to carry out. Two things follow:

- **Never hold an order for less than it takes to carry it out.** For a 500 m repositioning that is about 3 s for the drone's flight, plus the time the order needs to do any good. Holds shorter than that turn any override into wasted flight.
- **Learning the operator needs evidence about the orders themselves, across fights.** One engagement is not enough. The better signal is whether each override actually helped. That can be measured offline by replaying a fight from the moment of the override with and without it (counterfactual branching, already in the testbed). The resulting per-operator profile can then carry over from one engagement to the next. This is the trust-calibration experiment, now the natural next step.

## 17. Trust calibration: measuring what each override is worth

Sections 15 and 16 showed that the right override hold depends on the operator, and that a wing cannot learn the operator within one fight from how they react to reversions. This experiment measures directly whether each override helped, and asks whether that record can be used to set how much the wing trusts the operator.

### Method: replay every override three ways

Every engagement is deterministic, so any override can be replayed from the same moment with only that override changed:
- **ignored**;
- **held 5 s** (about the time an order takes to carry out);
- **held 20 s**, which is what actually happened.

The value of trusting an override is A = J(ignored) − J(held 20 s); A > 0 means the override helped. I did this for every override by the three simulated operators of section 15 at τ = 0, 2 and 5 s, on 80 training engagements (seeds 2001–2080): 2,584 overrides and about 5,900 runs. Each operator's trust record then picks the best policy (ignore, 5 s or 20 s), and the choice is scored on the section 15 seeds (1001–1120).

**A methods lesson on the way.** My first version suppressed only the single key press. A persistent operator just presses again a moment later, so "ignored" measured a 1.5 s delay. The anticipatory operator then looked very valuable override by override (+24 J each) while ignoring it altogether was better. The ignore and 5 s arms now cover the override and any repeat of the same order within the 20 s it would have held.

### The per-override record works, and adds up

| Operator (τ = 0) | Overrides per engagement | Mean value of trusting one (A) | Helped / hurt / no effect |
|---|---|---|---|
| Panicky | 1.3 | +10.6 [−5.6, +26.8] | 46% / 35% / 19% |
| Erratic | 8.4 | −2.1 [−6.7, +2.5] | 22% / 26% / 51% |
| Anticipatory | 1.0 | **+27.8 [+11.4, +44.2]** | 43% / 27% / 30% |

- **Per-override values add up.** Summing the per-override effects predicts what a whole policy does when applied to every override, within 0–3 J for the operators who override about once per engagement. Examples: ignoring the anticipatory operator was estimated at 149.9 against 147.1 measured directly; holding it 5 s, 128.6 against 128.4. For the erratic operator, who overrides about 9 times per engagement, the overrides interact and the sum is off by up to 37 J.
- **The record has detail.** Half of the erratic operator's overrides changed nothing, and its worst orders were Form Up and Screen at τ = 0. The anticipatory operator's value came entirely from its Screen orders with a swarm close.

### But the trust policy did not transfer

| Mean test J over the three operators | τ = 0 | τ = 2 s | τ = 5 s |
|---|---|---|---|
| Trust-calibrated (chosen from 80 training engagements) | 141.0 | 161.1 | 134.6 |
| Always ignore the operator | **123.9** | 154.0 | 131.8 |
| Always hold 20 s (default) | 149.8 | 157.8 | 140.9 |
| Best arm per operator, chosen with hindsight on the test seeds | 123.9 | 149.7 | 128.0 |

The trust-calibrated policy was no better than ignoring the operators, and more training engagements did not help: the chance of picking the arm that was best on the test seeds stayed between 1% and 58% from 1 to 40 engagements, and for several operators it fell as training grew. **The training and test engagements disagreed**, by more than their error bars suggested (section 18 shows this was sampling noise, not a seed problem). For the anticipatory operator at τ = 0, holding its overrides vs ignoring them was −26.0 J [−42.3, −9.7] on the training seeds but +20.8 [+6.6, +35.0] on the test seeds. Both intervals exclude zero, in opposite directions.

### Seed sets disagree more than their error bars allow

A third independent set (seeds 3001–3120) gave −2.4 J [−15.9, +11.1] for the same comparison. A permutation test says the first two sets differ far more than chance would explain (p < 0.001, and p < 0.004 after allowing for having picked the most different of 18 comparisons). Splitting all 320 seeds into blocks of 20 also shows more spread than chance (χ² = 33 on 15 degrees of freedom, p ≈ 0.004).

I looked for a cause in the random number generator and found none. Over 20,000 consecutive seeds, the generator and the per-agent random streams show no structure (block χ²/df ≈ 1.0, correlations between neighbouring seeds within ±0.01). Re-running parts of the old grid with the current code reproduced it exactly, so it is not a code change. (These checks were made on the browser's generator, mulberry32. Since 2026-12-16 the simulation draws from NumPy's PCG64, and the same checks on it also find no structure: see the end of section 18.)

> **Resolved in section 18.** On 1,240 fresh seeds in 31 blocks, the spread between blocks is what chance predicts. The conflict above came from noisy outcomes, made worse by my looking at the most extreme comparisons. It was not a problem with the seeds. The practical advice below still holds.

Until then the practical advice was:

- **Effects smaller than about 20 J from a single seed set should be treated as provisional.** The anticipatory finding in section 15 was one of these and is corrected there.
- **Important claims should be replicated on an independent seed set.** I re-checked the central claims of section 15 on seeds 2001–2080:
  - **The re-tasking delay raises pilot losses:** 26% → 42% (p = 0.066); same direction.
  - **The 230 m/s lead compensates:** 42% → 31% (p = 0.012); replicated.
  - **Purposeful operators survive better with 20 s than 5 s:** 30 vs 15 discordant fights (p = 0.036); replicated.
  - **The erratic operator is harmful when trusted:** same direction on both sets, smaller on the second.

Pooled over 200 seeds, only the erratic operator was clearly harmful: holding its overrides 20 s cost +36.3 J [+21.3, +51.3] at τ = 0 and +27.4 [+11.6, +43.3] at τ = 5. The panicky and anticipatory operators were close to neutral everywhere (all intervals include 0). There are weak signs that trusting the panicky operator helps at τ = 2 (−9.3) and the anticipatory one at τ = 5 (−7.6).

### What it means

- **Counterfactual branching is the right tool for trust calibration.** It measures each override's effect cleanly and additively, with no exploration problem (every option is evaluated for every override), and it reveals which kinds of order to trust. That is exactly what section 16 lacked.
- **Calibrated trust needs a lot of varied experience.** Override effects are highly variable: a single engagement's J differs by about 74 points between two policies, so 80 engagements give an error of about ±16 J, comparable to the differences between policies. Eighty engagements per operator were not enough to choose a policy that generalises. A practical rule should pool across many engagement sets and pull the estimates toward "neutral" unless the evidence is strong, as it is for the erratic operator.
- **For these operators the robust policy is simple:** ignore or shorten overrides from an operator whose orders are erratic, and otherwise keep the default hold. The automation alone was never significantly worse than trusting any of the three operators.

> **Update (section 19).** With 400 engagements per operator the picture is sharper. Holding the panicky and anticipatory operators' orders for 20 s significantly *improves* pilot survival compared with ignoring them, so the automation alone is worse than trusting them. Scoring the whole policy, rather than single overrides, is what makes the trust record work.

## 18. Seed heterogeneity: are independent seed sets really independent?

Section 17 found seed sets that disagreed far more than their error bars allowed, which would undermine every result in this report. This experiment asks why.

### Possible explanations, and how I tested them

1. **Trials affect each other:** a fight's result depends on what ran before it in the same browser page. *Test:* run the same 40 seeds in reverse order, and re-run earlier blocks in fresh pages.
2. **Neighbouring seeds are related:** consecutive seed numbers give related scenarios, so a block of 40 consecutive seeds is not 40 independent fights. *Test (primary, fixed in advance):* compare 6 blocks of 40 consecutive seeds with 6 blocks of 40 widely spaced seeds (7,919 apart, a new `seedStride` option in the Swarm Lab). If neighbouring seeds were related, only the consecutive blocks would vary more than chance.
3. **Chance, made worse by selection:** heavy-tailed outcomes, and attention drawn to the comparisons that looked extreme.

Every test used the comparison that had disagreed: the anticipatory operator at a 20 s hold vs no operator, τ = 0, 40 seeds per block.

### Results

- **Trials do not affect each other.** Reversed order gave identical results for 40/40 seeds, and fresh-page re-runs of 1001–1040 and 2041–2080 matched exactly.
- **Neighbouring seeds are not related.** Consecutive blocks: Q = 2.5 on 5 df (p = 0.78); spaced blocks: Q = 6.0 on 5 df (p = 0.31); all 12 together: Q = 8.5 on 11 df (p = 0.67). Permutation tests agree, and the no-operator results and pilot-loss rates are just as uniform across blocks.
- **The fresh blocks also disagreed with the original estimate.** On these 480 seeds the anticipatory operator *helped* (ΔJ −9.6 [−16.2, −2.9]). That made seed size a suspect: blocks below 5,000 looked different from blocks above. The random draws that define a scenario (where raiders and locusts start) have the same distribution for low and high seeds, so there was no mechanism. A pre-registered confirmation on 12 never-used blocks (low seeds 200–4,640 vs high seeds 20,000–900,040) came out in the **opposite** direction (low −10.9, high +2.7, p = 0.059). Seed size does not matter either.
- **Across all 31 blocks I didn't select (1,240 seeds), the spread is what chance predicts:** Q = 35.4 on 30 df (p ≈ 0.23).

### So what happened?

The conflict was sampling noise. The difference in J between two policies has a standard deviation of about 74 per fight, so a 40-seed block has a standard error of about 12 J and a 120-seed set about 7 J. Extreme values are therefore common, and I looked hardest at the comparisons that were extreme: the original "harmful" result was picked out of many cells because it was significant. Its 4.5-standard-error gap from the fresh estimate is still large, but no mechanism turned up and fresh data show no excess spread.

**Revised estimate** (1,240 fresh seeds): the anticipatory operator at τ = 0 is roughly neutral on J, −3.6 [−7.8, +0.6]. It slightly improves pilot survival (lost in 52 fights only with the operator, 80 only without, p = 0.018). This replaces section 15's "harmful" and section 17's "unexplained".

### What it means for running experiments

- **Fights are noisy, so effects of about 10 J need a couple of hundred seeds.** Forty seeds per cell only resolve effects of about 25 J.
- **Results picked out of a grid are inflated.** When an effect stands out among many cells, re-test it on a fresh seed set that was decided before looking. The confirmations in section 17 (dead-time compensation, 20 s over 5 s, the erratic operator) did this and held; the anticipatory effect did not.
- **No change to the simulation is needed.** Consecutive seeds are fine to use. `seedStride` and `seedOrder` stay in the Swarm Lab as checks.

### Rechecked with NumPy's random numbers (2026-12-17)

Everything above ran on the browser's generator, mulberry32. Since 2026-12-16 the simulation draws from NumPy's PCG64, each agent's stream seeded by `SeedSequence` from the world seed and the stream's name, so a seed now plays a different battle. I repeated both checks on the new generator.

- **The generator** (`scripts/analyze.sh rng_checks`): the first 64 draws of the world RNG and 19 keyed streams (the subsystems, four raiders and eight drones) for seeds 1–20,000. Standard error of a correlation: 0.007.
  - Uniformity, χ² in 20 bins over blocks of 1,000 seeds: 400 blocks, mean χ²/df = 0.995, 3.5 % with p < 0.05.
  - Neighbouring seeds, draws 0–7 of each stream: 160 correlations, all within ±0.017.
  - Between streams of one seed, every pair: 760 correlations, all within ±0.022.
  - Lag-1 autocorrelation within a stream: all within ±0.002.
  - Benjamini–Hochberg at 5 % flags none of these tests, and their p-values are uniform (Kolmogorov–Smirnov p = 0.37–0.97).
- **The seed heterogeneity test**, with all 34 jobs of the batch rerun (`lab/queries/het.tsv`):

  | | mulberry32 (above) | PCG64 |
  |---|---|---|
  | Consecutive blocks, Cochran Q on 5 df | 2.5 (p = 0.78) | 3.2 (p = 0.66) |
  | Spaced blocks, Q on 5 df | 6.0 (p = 0.31) | 1.8 (p = 0.87) |
  | All 31 unselected blocks, Q on 30 df | 35.4 (p = 0.23) | 34.9 (p = 0.25) |
  | ΔJ over the 1,240 seeds | −3.6 [−7.8, +0.6] | −6.1 [−10.3, −1.9] |
  | Pilot lost only with / only without the operator | 52 / 80 (p = 0.018) | 42 / 80 (p = 0.001) |
  | Low vs high seeds (confirmation blocks) | −10.9 vs +2.7 (p = 0.06) | −8.4 vs +1.6 (p = 0.16) |

  Seeds run in reverse order gave identical results for 40/40 seeds. The no-operator J and pilot-loss rate are as uniform across blocks as before (Q = 5.9 on 11 df, p = 0.88; χ² = 7.0, p = 0.80).

The conclusions hold on the new generator: run order and seed contiguity do not matter, and the spread between blocks is what chance predicts. The new estimate for the anticipatory operator is 2.5 J more favourable than the old one, well within the error of either. Its interval now just excludes zero, so the operator helps slightly on J as well as on pilot survival. The low-seed blocks again came out more negative than the high ones, but not significantly. Seed size cannot matter under `SeedSequence`, which hashes the seed number. That leaves chance, as before.

## 19. Trust calibration with several hundred engagements

Section 17 built a trust record from 80 engagements per operator and found that the policy it chose did not generalise. Section 18 showed why: each fight is noisy, so 80 engagements cannot separate small differences between policies. This experiment repeats trust calibration at five times the scale, with everything fixed in advance.

### Design

- **Training:** 400 engagements per operator and τ (seeds 70001–70400). Every override is replayed ignored, held 5 s, and held 20 s, as in section 17. That is 13,728 overrides and about 31,000 runs.
- **Test:** 400 fresh engagements per operator and τ (seeds 80001–80400), running each policy directly: no operator (which is what "ignore every override" amounts to), and every override held 5 s or 20 s.
- **Policies compared:**
  - pick the arm with the best training estimate (*raw*);
  - pull each estimate toward the 20 s default by empirical Bayes (*shrunk*);
  - move away from the default only if the 95% interval says the change helps (*conservative*);
  - fixed baselines (always 20 s, 5 s or ignore), and the best arm chosen with hindsight on the test seeds.
- **Calibration check:** regress the effect measured on the test seeds against the training estimate. A slope of 1 means the record is calibrated.

### What it showed

**1. With enough data, trusting purposeful operators clearly helps.** On the 400 test engagements, compared with ignoring the operator:

| Operator, orders held 20 s | τ = 0 | τ = 2 s | τ = 5 s |
|---|---|---|---|
| Panicky: pilot lost (vs ignore) | **14% vs 23%** (p < 0.001) | **12% vs 28%** (p < 0.001) | 25% vs 30% (p = 0.013) |
| Anticipatory: pilot lost | **18% vs 23%** (p = 0.004) | **22% vs 28%** (p = 0.001) | 26% vs 30% (p = 0.058) |
| Erratic: ΔJ | **+27.6 J** worse | **+24.0 J** worse | **+34.3 J** worse |

For J the purposeful operators are neutral or better (panicky at τ = 2: −15.4 J [−25.6, −5.2]). Held for only 5 s, the erratic operator's orders are about neutral.

**2. Scoring overrides one at a time fails for an operator who overrides often.** For the panicky and anticipatory operators (about one override per engagement), the one-at-a-time record predicted the test results well. Ignoring the panicky operator at τ = 2 was estimated at +15.7 J and measured at +15.4 J; the anticipatory operator, +9.0 vs +8.2. For the erratic operator it was badly wrong. At τ = 5 it said ignoring the operator would cost +12.3 J, when on the test seeds ignoring it *saved* 34.3 J. Each of the erratic operator's nine or so random orders matters little alone, because another follows within seconds, so removing them one at a time shows little effect. Removing all of them matters a lot.

**3. Scoring the whole pattern of overrides fixes it.** I replayed the same 400 training engagements with *all* of the operator's overrides ignored, and with all held 5 s. That is two extra runs per engagement, fewer than branching nine overrides one by one.

| Trust record | Calibration slope | Correlation | Mean test J of the chosen policy |
|---|---|---|---|
| One override at a time | 0.67 | 0.56 | 140.4 |
| Whole policy | **1.02** | **0.89** | **136.6** (conservative rule: 135.8) |
| Best arm in hindsight | — | — | 135.7 |
| Always 20 s (default) / always 5 s / always ignore | — | — | 145.3 / 139.5 / 140.2 |

The policy-level record is calibrated (slope 1.02), and the policy it picks is within 1 J of the best possible, about 9 J better than the current default. It learned what one would hope: hold the panicky operator's orders 20 s when there is a re-tasking delay; ignore the erratic operator (or hold its orders only 5 s); and hold the anticipatory operator's orders about 20 s (at τ = 0 the arms are nearly tied).

**4. More data helps the policy-level record and not the one-at-a-time record.** Average regret against the hindsight-best arm:

| Training engagements | 20 | 50 | 100 | 200 | 400 |
|---|---|---|---|---|---|
| One at a time (raw) | 4.9 | 4.4 | 3.9 | 4.1 | 4.7 |
| Whole policy (raw) | 2.8 | 2.2 | 1.6 | 0.9 | 0.9 |
| Whole policy (conservative) | 7.7 | 6.8 | 5.2 | 3.7 | 0.0 |

The one-at-a-time record has a bias that more data cannot remove. The whole-policy record converges, and by about 200 engagements it is within 1 J of the optimum. The conservative rule is safe but slow: it needs all 400 engagements before it stops leaving value on the table. Empirical-Bayes shrinkage changed almost nothing, because the true effects vary between operators by more (SD ≈ 10 J) than the uncertainty in each estimate.

### What it means

- **Trust should be judged by what an operator's overrides do together, not one by one.** When orders are frequent, each depends on the others, and single-override counterfactuals miss the joint effect. The fix is cheap: replay each engagement with all of that operator's overrides ignored, or shortened.
- **A calibrated trust record needs a few hundred engagements per operator and condition** in this scenario. Eighty were too few (section 17); 200–400 were enough.
- **Purposeful human input has measurable value.** A "cover me" order held long enough to carry out more than halved pilot losses when the drones were slow to re-task. Automation that ignored its operator would throw that away. Automation that trusted every operator equally would be dragged down by an erratic one.
- **Next step with people:** the same policy-level record can be built from study replays. Replay each trial with the participant's wing orders removed, keeping their recorded flight inputs (an approximation, because the pilot can't react to the changed situation), then compare with what happened.

## 20. Policy-level trust for human operators, from study replays

Section 19 showed that a trust record works when it scores what an operator's overrides do together, measured by re-running each engagement without them. With a human participant you cannot re-run the engagement: the person is not there to fly it again. What you have is the study replay, with the participant's recorded stick inputs and wing orders. This experiment builds the tool that turns study replays into a trust record and measures how far it can be trusted.

### The tool

`Game.counterfactualReplay(recording, {dropSquad, hold})` re-simulates a recorded trial. The participant's flight inputs play back exactly as recorded (*open loop*), and their wing orders are either removed or given a different hold time. Damage and drones lost are measured over the same time window as the original trial. Unchanged, it reproduces the trial exactly (replay hash verified, in the new `studyCounterfactual` test in `scripts/check.sh`). `scripts/counterfactuals.py bundle.json …` runs it over study bundles, and `analysis/human_trust.py bundles` prints each participant's trust record and the hold policy it suggests.

The approximation is that the recorded flying cannot react to the changed situation. With the orders removed, the drones behave differently, but the recorded pilot keeps flying as if they had not.

### How good is the approximation? Testing it in the Swarm Lab

In the lab the "pilot" is an AI, so the true counterfactual can be measured too. For the same 400 training engagements per operator and τ as section 19, I ran:

- **Open loop (what a study replay allows):** the AI pilot's recorded controls played back, and the operator's recorded orders re-issued at the same moments, removed or held 5 s.
- **Closed loop (the truth):** the same engagement with the AI pilot and the operator free to react (section 19's policy-level runs).

Replaying unchanged reproduced the original fight in 3,600 of 3,600 cases.

**Open-loop replays are biased toward what actually happened.** Removing or shortening orders looks worse open-loop than it really is:

| d = J(arm) − J(as it happened), τ = 2 s | Open loop | Closed loop (truth) | Measured on test |
|---|---|---|---|
| Panicky operator, orders removed | +37.4 | +18.5 | +15.4 |
| Erratic operator, orders removed | −4.9 | −18.4 | −24.0 |
| Anticipatory operator, orders removed | +16.2 | +9.1 | +8.2 |

Across all 18 operator × τ × arm cells, the open-loop estimate averaged 12–16 J above the true one. The two still agree strongly across cells (r = 0.78), but less well engagement by engagement (r ≈ 0.3–0.5). The reason is that a recorded pilot's inputs were adapted to the situation that actually happened. Change the situation, and the same inputs fit it worse: dodges in the wrong place, shots at targets that are no longer there. So every counterfactual pays a penalty for the pilot not being able to adapt. This penalty affects the "orders removed" and "held 5 s" replays alike, so it largely cancels when those two are compared with each other: for the erratic operator at τ = 5, removed minus 5 s was −8.5 open-loop vs −7.8 closed-loop. It biases only the comparison with what actually happened.

### Does it still pick the right policy?

Mean test J of the hold policy each trust record picks (lower is better):

| Trust record | Mean test J |
|---|---|
| Open loop, uncorrected | 139.6 |
| **Open loop, bias corrected** (correction fitted in the lab on the other cells, leave one out) | **136.1** |
| Closed loop (only possible in simulation) | 136.6 |
| Best arm in hindsight | 135.7 |
| Always 20 s (current default) | 145.3 |

Uncorrected, the bias makes the record too reluctant to change anything. At τ = 5 it keeps holding the erratic operator's orders for 20 s when ignoring them would be much better. A lab-derived correction (true ≈ −11 + 0.72 × open-loop estimate) removes most of that: the corrected record does as well as true counterfactuals.

### Learning one person's policy from a few trials

To mimic a study, I simulated participants, each one of the three operator types, with k early trials scored open-loop. Each participant's hold policy was then scored by the expected J on later trials.

| Hold policy (τ = 2 s) | k = 3 trials | k = 6 | k = 12 | k = 24 |
|---|---|---|---|---|
| Per person, from their own trials | 143.4 | 142.4 | 141.6 | 141.1 |
| Per person, shrunk toward the population | 145.4 | 145.0 | 143.8 | 142.8 |
| One policy for everyone / always 20 s | 146.0 | 146.0 | 146.0 | 146.0 |

At τ = 0 and τ = 5 the pattern is the same (per person 3–6 J better than the default). Two points stand out:

- **A per-person policy pays off even from 3–6 trials.** Operators differ so much (erratic vs purposeful) that even a noisy individual estimate beats a policy chosen for everyone.
- **Shrinking toward the population hurt.** With operators this different, pulling each person toward the average throws away the very differences that matter. Shrinkage may still help with real people, whose differences are probably smaller than between these caricatures.

### What it means

- **Study replays can measure what a person's wing orders were worth,** with one important correction. Open-loop replays favour the status quo by roughly 12–16 J in this scenario, because recorded flying cannot react. Compare the counterfactual arms with each other, or apply a lab-derived correction before comparing them with what actually happened.
- **The tool is ready for the human study.** Run any protocol with adaptive autonomy, then `scripts/counterfactuals.py` on the bundles and `analysis/human_trust.py bundles`. The open-loop bias for human pilots is probably different from the AI's, since people may adapt differently, so the first human study should check it, for example by having a subset of trials flown twice with the orders disabled.

## 21. Timing-aware split: when the screen should not split

Section 13 left a guess untested: the threat-aware rule loses fewer drones than urgency split because of its timing filters (split only for groups due within 15 s, and only for groups arriving within 6 s of the first), not because it skips small groups. This experiment tests that guess and then asks whether timing alone can be priced: can the timing limits be set from λ, the value of a drone, instead of switching between fixed policies?

Everything below uses the seven attack scenarios of section 12 (2 raiders, 48 locusts, collisions and the safety layer on). The design and the seed sets were fixed before running. The analysis is in `analysis/split_timing.py`.

### Which filter saves drones

The threat-aware rule has three filters that can each be switched on or off: **size** (a group needs at least 4 locusts and 20% of the swarm), **horizon** (it must be due within 15 s) and **overlap** (it must arrive within 6 s of the first group). With all three off, the rule is urgency split; with all three on, it is the threat-aware rule. I ran all eight combinations in the seven scenarios on 80 new seeds (4001–4080), 560 paired engagements per combination.

Pooled over the seven scenarios (pilot damage / drones lost):

| Policy | Damage | Drones lost |
|---|---|---|
| Single screen | 69.9 | 2.6 |
| Urgency split (no filters) | 40.3 | 4.5 |
| Size filter only | 37.8 | 4.4 |
| Horizon only | 44.6 | 4.0 |
| Overlap only | 43.0 | 3.6 |
| Horizon + overlap ("timing only") | 42.8 | 3.6 |
| Threat-aware (all three) | 46.1 | 3.7 |

Effect of switching each filter on, averaged over the settings of the other two (paired by scenario and seed, n = 560):

| Filter | Δ pilot damage | Δ drones lost | Break-even λ |
|---|---|---|---|
| Size | +1.7 [−0.9, +4.3] | +0.01 [−0.11, +0.13] | none (saves no drones) |
| Horizon (15 s) | +3.5 [+1.4, +5.6] | −0.24 [−0.33, −0.15] | 14.5 |
| Overlap (6 s) | +1.9 [−1.5, +5.3] | −0.57 [−0.74, −0.40] | 3.3 |

- **The guess was right: timing saves the drones and size does not.** The size filter saved no drones overall; it helped only in the scenario built for it (a main group with two small ones: −0.65 drones for +8 damage). The overlap filter saved the most, about half a drone per fight at a cost in damage too small to be significant.
- **The two timing filters overlap in what they do.** Together they save less than the sum of each alone (interaction +0.43 drones [+0.25, +0.62]). Both stop the wing from splitting for a group that is still far behind the first.
- **"Timing only" keeps the drone savings.** Compared with urgency split it loses 0.95 fewer drones [0.71, 1.20] for +2.5 damage [−2.1, +7.2], so at λ = 10 it is better by ΔJ −7.0 [−12.1, −1.8]. On these seeds, adding the size filter on top made it worse (threat-aware − timing only, ΔJ(10) +4.2 [+0.5, +7.9]), but that part did not hold up on fresh seeds (below).
- **The cost of the overlap filter is in staggered attacks.** With groups arriving 10 s apart it added +14.5 damage [+6.2, +22.9], the problem section 12 already found. It is the price of not splitting for a later wave.

### Pricing timing

If timing is what saves drones, the timing limits themselves might act as a price knob. I turned the size filter off and ran a grid of horizons H ∈ {5, 10, 15, 25, 40 s, none} and overlaps W ∈ {2, 4, 6, 12 s, none}, on the same training seeds. Pooled pilot damage / drones lost:

| Overlap W \ horizon H | 5 s | 10 s | 15 s | 25 s | 40 s | none |
|---|---|---|---|---|---|---|
| 2 s | 65.6 / 2.81 | 60.1 / 3.00 | 57.5 / 3.01 | 57.7 / 2.99 | 57.8 / 2.99 | 57.8 / 2.99 |
| 4 s | 65.0 / 2.80 | 52.1 / 3.34 | 50.9 / 3.31 | 51.1 / 3.32 | 51.5 / 3.31 | 51.4 / 3.30 |
| 6 s | 65.3 / 2.83 | 46.3 / 3.48 | 42.8 / 3.59 | 43.1 / 3.59 | 43.0 / 3.60 | 43.0 / 3.59 |
| 12 s | 65.3 / 2.83 | 43.9 / 3.61 | 44.5 / 4.07 | 43.0 / 4.03 | 42.9 / 4.04 | 43.0 / 4.02 |
| none | 65.3 / 2.83 | 43.9 / 3.61 | 44.6 / 3.99 | 38.2 / 4.38 | 39.4 / 4.36 | 40.3 / 4.54 |

- **The overlap window is a smooth price knob.** Narrowing it from none to 6, 4 and 2 s moves the wing steadily along the trade-off, from 40 damage / 4.5 drones lost (urgency split) to 58 / 3.0, close to the single screen. The fixed policies of section 13 are points on this one-parameter curve.
- **The horizon matters much less, as long as it is not too short.** A 5 s horizon is too late to split at all and behaves like a single screen (65 damage / 2.8 drones). From 15 s up, it changes little.
- **The threat-aware rule is not on the frontier.** Timing only (H = 15 s, W = 6 s) gives 42.8 / 3.59, against threat-aware's 46.1 / 3.7.

For each λ I picked the cell with the lowest pooled J on these training seeds:
- λ up to 5: H = 25 s, W none (close to urgency split).
- λ = 7.5–20: H = 15 s, W = 6 s (timing only).
- λ = 30: no horizon, W = 2 s.
- λ = 40: H = 5 s, W = 4 s (in effect a single screen).

Every grid cell that matches one of the filter combinations above reproduced it exactly (560 of 560 engagements, four checks).

### Test on fresh seeds

I then ran everything that had been chosen on the training seeds on 80 fresh seeds (5001–5080), again 560 paired engagements per policy: the three fixed policies, the λ selector of section 13 (`droneValue`), timing only, and the timing rule chosen for each λ.

**The main result held.** Timing only against urgency split: −1.08 drones lost [−1.33, −0.83] for +3.9 damage [−1.0, +8.7], ΔJ(10) −6.9 [−12.2, −1.7], almost exactly the training estimate. It saved drones in all seven scenarios. As before, the damage cost was concentrated in staggered attacks (+18.8) and in the main group with two small ones (+18.4).

**The size filter's harm did not.** On fresh seeds timing only and threat-aware were the same: ΔJ(10) +0.1 [−3.6, +3.8], drones lost −0.09 [−0.26, +0.08]. The +4.2 on the training seeds was noise, or the selection effect of section 18. The size filter is neutral, not harmful.

**The priced timing rule against the λ selector** (J = damage + λ × drones lost, pooled; negative = the timing rule is better):

| λ | Timing rule (from training) | Timing rule J | λ selector J | Timing − selector ΔJ |
|---|---|---|---|---|
| 0 | H 25 s, no W | 40.1 | 39.6 | +0.5 [−3.0, +3.9] |
| 5 | H 25 s, no W | 62.7 | 62.0 | +0.6 [−2.9, +4.2] |
| 10 | H 15 s, W 6 s | 77.5 | 77.4 | +0.1 [−3.6, +3.8] |
| 20 | H 15 s, W 6 s | 111.6 | 112.4 | −0.8 [−5.4, +3.7] |
| 30 | no H, W 2 s | 139.8 | 150.4 | **−10.6 [−17.3, −3.8]** |
| 40 | H 5 s, W 4 s | 173.7 | 176.6 | −2.9 [−10.6, +4.8] |

(λ = 2.5, 7.5 and 15 were also tested and gave the same picture: +0.5, +0.3 and −0.4, none significant.)

- **Up to λ = 20 the timing rule matches the selector.** There it chooses essentially the same policies (urgency split, then timing only, which equals threat-aware on fresh seeds), so nothing is gained.
- **Between the threat-aware rule and a single screen, it did better on these seeds** (but see the third seed set below). The selector jumps from threat-aware straight to a single screen at λ ≈ 21. A narrow overlap window (2 s) sits between them, and at λ = 30 it beat the selector by 10.6 points. It also beat the best fixed policy there (threat-aware) by 7.5 [0.3, 14.7]. This is one significant difference out of nine λ values, but it survives a Bonferroni correction (p ≈ 0.002 before correction, about 0.02 after).

### What it means

- **The drones are saved by timing, not by group size.** Not splitting for a group that arrives well after the first is what saves about one drone per fight; ignoring small groups adds nothing on average. That answers the open question from section 13 and explains why the per-group size price failed there.
- **Timing gives a one-knob price.** The overlap window W runs smoothly from urgency split (no window) through threat-aware (about 6 s) to nearly a single screen (2 s or less). A rule that sets W from λ matches the three-way selector where the selector already works. Whether it also improves on the selector between λ ≈ 20 and 40 is not settled: it did on one seed set and not on another (below).
- **The cost of timing filters is staggered waves.** Every version that saves drones by not splitting for later groups lets more of a staggered attack through. An operator who expects staggered attacks should value drones lower, or override.
- **Another training-seed effect shrank on fresh seeds.** The apparent harm of the size filter (+4.2) vanished. Fixing the seed sets in advance, as section 18 recommended, is what caught it.

### A third seed set: the gain at λ = 30 did not replicate

Before putting the 2 s window into the game, I ran a confirmation on a third, pre-decided seed set (7001–7080, the same seven scenarios, 560 paired engagements): threat-aware, the 2 s window and a single screen. Break-even λ between them (`analysis/split_timing.py breaks`, 95% bootstrap intervals):

| Seed set | Threat-aware → 2 s window | 2 s window → single | Threat-aware → single |
|---|---|---|---|
| 4001–4080 (training) | 16.9 [9.5, 27.3] | 30.0 [15.3, 55.0] | 21.8 [15.9, 29.1] |
| 5001–5080 (test) | 18.4 [10.5, 29.1] | 77.3 [41.3, 447] | 33.5 [25.7, 45.1] |
| 7001–7080 (third) | 27.5 [15.5, 50.6] | 22.0 [10.4, 38.4] | 24.9 [18.1, 33.2] |
| Pooled | 20.3 [15.2, 26.3] | 36.6 [26.1, 53.6] | 26.3 [22.3, 31.1] |

On the third set the window is never the best policy: going from threat-aware to the window costs more per drone saved than going on to a single screen, so the best choice jumps straight from threat-aware to single, as the existing selector does. Comparing a four-band rule (2 s window for λ between 20.5 and 36.5, the pooled break-even points) with the existing selector, at λ = 30 (negative = the four-band rule is better):

| Seed set | Four-band − selector, ΔJ(30) |
|---|---|
| 4001–4080 (training) | 0.0 ± 7.1 |
| 5001–5080 (test) | −10.6 ± 6.8 |
| 7001–7080 (third) | +3.5 ± 6.3 |

So the λ = 30 advantage was specific to one seed set. Averaged over all three it is about −2 (not significant), and the cleanest out-of-sample check went slightly the other way. This is the same lesson as sections 17–18: one significant comparison out of several, confirmed once, can still be sampling noise.

### What is in the game

The default stays the three-way selector (urgency split below λ = 6.5, threat-aware below 21, a single screen above). The four-band rule is in the code and tested but off: setting `CONFIG.droneValue.breaks` to `[6.5, 20.5, 36.5]` adds the 2 s window (`narrowOverlap`) between threat-aware and the single screen, and in the Swarm Lab `set=valueBands:4` does the same. Each band reproduces the matching fixed policy exactly, trial for trial. The timing knobs `splitFilter`, `splitHorizon` and `splitOverlap` stay in the Swarm Lab.

## 22. Swarm-size scaling: how many drones does a swarm take?

All earlier experiments used one or two wing sizes. This one maps the whole range: wings of 0, 4, 8, … 24 drones against swarms of 8, 16, … 48 locusts, with 2 raiders, a single attack direction, the auto-screen and flak (the default since section 3). Each of the 42 cells ran the same 80 seeds (6001–6080), fixed before running. The questions were whether more drones bring diminishing returns, whether there is a sharp threshold (a "phase transition") in win rate, and whether the wing's collective motion changes with its size. To answer the last one, each trial now records the wing's order parameters once a second: polarization (1 = every drone flying the same way), milling and spread.

### Results

Win rate / pilot lost:

| Drones \ locusts | 8 | 16 | 24 | 32 | 40 | 48 |
|---|---|---|---|---|---|---|
| 0 | 4% / 0% | 0% / 36% | 0% / 86% | 0% / 99% | 0% / 99% | 0% / 99% |
| 4 | 72% / 0% | 60% / 0% | 29% / 0% | 2% / 9% | 1% / 21% | 0% / 38% |
| 8 | 99% / 0% | 100% / 0% | 95% / 0% | 85% / 0% | 69% / 1% | 29% / 5% |
| 12 | 100% / 0% | 100% / 0% | 100% / 0% | 100% / 0% | 95% / 1% | 99% / 0% |
| 16–24 | 100% / 0% | 100% / 0% | 100% / 0% | 100% / 0% | 100% / 0% | 99–100% / 0% |

Pilot damage (of 200) / drones lost:

| Drones \ locusts | 8 | 16 | 24 | 32 | 40 | 48 |
|---|---|---|---|---|---|---|
| 0 | 140 / – | 208 / – | 214 / – | 211 / – | 211 / – | 212 / – |
| 4 | 6 / 0.4 | 5 / 0.8 | 17 / 2.2 | 84 / 3.5 | 109 / 3.6 | 134 / 3.8 |
| 8 | 1 / 0.5 | 1 / 0.9 | 2 / 1.2 | 6 / 2.2 | 20 / 3.5 | 49 / 5.4 |
| 12 | 0 / 0.5 | 3 / 0.7 | 2 / 1.0 | 2 / 1.8 | 9 / 2.4 | 7 / 3.0 |
| 16 | 0 / 0.5 | 1 / 0.8 | 0 / 0.9 | 0 / 1.4 | 1 / 2.1 | 1 / 2.9 |
| 24 | 0 / 0.4 | 0 / 0.9 | 0 / 0.9 | 0 / 1.2 | 1 / 1.9 | 1 / 2.2 |

- **There is a sharp threshold, not a smooth curve.** For each swarm size, one 4-drone step lifts the win rate by 60–82 percentage points (0 → 4 drones against 8–16 locusts, 4 → 8 against 24–40, 8 → 12 against 48). The 50% win point is at 2.7 drones against 8 locusts and 9.2 drones against 48. Against large swarms, pilot damage follows an S-shape in wing size rather than a curve of diminishing returns: 4 drones barely help against 48 locusts (212 → 134 damage), and 8 more remove almost all of it.
- **Past the threshold, more drones buy little protection but shorter fights and fewer losses.** From 12–16 drones on, the pilot takes 0–9 damage and is practically never lost. Adding drones then mostly ends fights sooner (against 48 locusts: 148 s with 8 drones, 64 s with 12, 30 s with 24).
- **Large swarms are not proportionally harder.** The wing size needed for a 50% win grows as roughly locusts^0.68, not in proportion. At the same drone-to-locust ratio, larger fights go better for the drones: at 1 drone per 4 locusts, 4 vs 16 wins 60% of fights, 8 vs 32 wins 85% and 12 vs 48 wins 99%. My guess, not tested, is that flak bursts hit more locusts in a denser swarm.
- **A bigger wing does not lose more drones; a wing at the threshold loses the most.** With 12 or more drones, losses grow roughly in proportion to the swarm (about locusts^1.1) and fall only weakly with wing size (wing size^−0.26 ± 0.29, not significant). That is not Lanchester's square law, which would predict losses falling in proportion to wing size. It is closer to each locust having a roughly fixed chance of taking a drone with it. A wing just at the threshold is the worst case: 8 drones against 48 locusts lost 5.4 (68% of the wing), and 4 drones against 32 or more locusts lost almost all of them.
- **So at any price per drone, bring the biggest wing.** Here bringing a drone costs nothing unless it is lost, and a bigger wing loses fewer. So J(λ) = damage + λ × drones lost is lowest for the largest or nearly the largest wing (16–24 drones) at every λ from 0 to 40. A real cost of fielding drones would change this; the threshold tables say where the useful range ends.
- **The wing's collective motion shows no transition.** Polarization is about 0.9 in short fights against small swarms (the wing is mostly in formation) and settles at 0.71–0.77 once it screens and engages, for every wing size from 8 to 24. The higher polarization of 4-drone wings against large swarms (0.88–0.92) is an artefact: few drones survive, and the average of a few headings is more aligned by chance. The threshold is in the combat outcome, not in how the wing moves.

### What it means

- **A single-direction swarm is solved by about 12 drones with flak.** Beyond that, extra drones only shorten fights and save drones.
- **The interesting regime for human studies is near the threshold:** 4–8 drones against 24–48 locusts, where one decision decides the fight. The scenario used for the trust and order-switching experiments (8 drones, 32 locusts, 4 raiders) sits there, with 85% wins in this table's simpler setting.
- **Splitting needs more drones than this.** Sections 9–13 found that three-direction attacks need wings of 12–18 drones to split well, consistent with each disk needing to be past its own threshold.

The analysis is in `analysis/swarm_scaling.py`.

## 23. Staggered attacks: can a late release fix the timing filters' weak spot?

Section 21 found that the threat-aware split saves drones by not giving a disk to groups that arrive well after the first, and that this costs protection when an attack comes in staggered waves. The obvious fix is a **late release**: keep the overlap window (a group gets a disk if it arrives within 6 s of the first), but also give a later group its own disk once it is within L seconds of arriving.

### Design (fixed before running)

- **Scenarios:** the seven of section 12 plus two more three-group attacks with 12 drones, staggered 5 s and 20 s, so the stagger runs 0, 5, 10 and 20 s.
- **Training (seeds 4001–4080):** the overlap window at 6 s, no size filter, horizon H of 15, 25 or 40 s, and late release L of 0, 10, 15, 25 or 40 s (L no longer than H). L = 0 is timing only; L = H means every group within the horizon gets a disk (horizon only). Also the single screen, urgency split and threat-aware.
- **Choice:** the setting with the lowest pooled J(10) = damage + 10 × drones lost.
- **Test (fresh seeds 8001–8160, 160 per scenario, 1,440 paired engagements per policy):** the chosen setting against timing only, threat-aware, urgency split and the single screen. Primary outcome: ΔJ(10) of the chosen setting against timing only, pooled.

The new setting is `splitLate` in the Swarm Lab. It reproduces timing only (L = 0) and horizon only (L = H) exactly, trial for trial. The analysis is in `analysis/staggered_split.py`.

### Training: a release before arrival is too late

The best setting was H = 25 s, L = 10 s, with J(10) 75.3 against 75.7 for timing only: a tie. Releasing a later group 10–15 s before it arrives did nothing for the 10 s stagger (pilot damage 50–57 with every such setting, against 32 with urgency split). Only a release as soon as the group is seen (L = H = 25 or 40 s) helped there (34–41 damage). But that also gives every group in a simultaneous attack its own disk early on, which cost about 0.9 drones per fight [0.65, 1.19].

My explanation, an estimate from the scenario rather than a measurement: a later wave appears about 1.5–1.7 km from the pilot, and locusts accelerate at 60 m/s² to 165 m/s, so it arrives about 11 s after it first appears. A release 10 s before arrival comes a second or two after first sight, and moving a disk 500 m out takes longer than what is left. The warning time, not the rule, is the limit.

### Test on fresh seeds: no difference

| Policy | Pilot damage | Drones lost | J(10) |
|---|---|---|---|
| Single screen | 63.8 | 2.68 | 90.5 |
| Urgency split | 39.7 | 4.14 | 81.1 |
| Threat-aware | 44.3 | 3.42 | 78.5 |
| Timing only | 43.5 | 3.34 | 76.9 |
| Late release (H 25 s, L 10 s) | 42.0 | 3.40 | 75.9 |

- **Primary result: late release made no difference.** Against timing only, pooled: ΔJ(10) −1.0 [−3.0, +1.0], Δdamage −1.5 [−3.4, +0.3], Δdrones lost +0.06 [−0.03, +0.14]. In the staggered scenarios alone: ΔJ(10) +0.6 [−2.4, +3.7].
- **The weak spot is real.** In the three staggered scenarios, timing only let through +10.4 more damage than urgency split [+5.5, +15.4] and saved only 0.27 drones [0.08, 0.47]. At λ = 10 urgency split is the better policy for staggered attacks, ΔJ(10) +7.7 [+2.6, +12.9] in its favour.
- **How the stagger matters (3 groups, 12 drones; damage / drones lost):**

| Stagger | Single | Urgency split | Threat-aware | Timing only | Late release |
|---|---|---|---|---|---|
| 0 s | 100.9 / 2.45 | 47.6 / 4.61 | 50.2 / 3.67 | 49.4 / 3.62 | 45.7 / 3.77 |
| 5 s | 39.2 / 2.82 | 17.4 / 3.62 | 37.7 / 3.42 | 36.3 / 3.51 | 38.7 / 3.69 |
| 10 s | 53.6 / 2.84 | 37.2 / 3.53 | 53.2 / 2.88 | 52.0 / 2.80 | 47.8 / 2.70 |
| 20 s | 47.1 / 2.80 | 51.3 / 2.87 | 47.0 / 2.87 | 49.0 / 2.90 | 51.6 / 2.92 |

With waves 5–10 s apart, splitting for every group (urgency split) protects the pilot best, and every timing filter behaves like a single screen. With waves 20 s apart, splitting no longer helps: the single screen deals with one wave before the next arrives. (The 5 s row differs from the training seeds, where all policies were within 25–31 damage; single scenarios remain noisy at these sample sizes.)

### What it means

- **A time-to-arrival release cannot fix staggered attacks here,** because a later wave is first seen only about 11 s out. To matter, a disk has to be committed when the wave first appears.
- **Committing at first sight works only if the rule can tell a new wave from a known, distant group.** Releasing every group within 25–40 s also splits simultaneous attacks early and costs about one drone per fight. A rule that gives a disk to groups that *appear* after the fight has started (a new contact), while keeping the overlap window for groups that were visible from the start, is the natural next test. It needs groups to keep their identity from one update to the next, which the split code does not track yet.
- **Meanwhile, the λ choice decides it.** If staggered attacks are expected and drones are not scarce, urgency split is the better policy; the timing filters' drone savings come at the price of later waves.
- **The default is unchanged.** Late release stays a Swarm Lab option (`splitLate`), off by default.

## 24. New-contact split: a disk for every wave that appears mid-fight

Section 23 showed that a time-to-arrival release cannot fix staggered attacks: a later wave is first seen only about 11 s out, so a disk has to be committed when it appears. Committing for every distant group also splits simultaneous attacks early. The rule tested here tells the two apart by when each group was first seen:

- **New contact.** The wing records when it first sees each locust (within 2500 m). A group counts as a new contact if at least half its locusts were first seen more than G = 2 s after the fight's first contact. A new contact gets its own disk at once, bypassing the size, horizon and overlap filters.
- **Everything else is unchanged.** Groups visible from the start still go through the timing filters (overlap 6 s, horizon 15 s). The fight's first-contact time resets when no locust is in range, so in the game each wave starts a new fight.

The grace period G = 2 s was fixed before running, and nothing was tuned, so the rule went straight to a single pre-registered test. It used fresh seeds 9001–9160 (160 per scenario) in ten scenarios: the seven of section 12 plus three-group attacks staggered 5, 15 and 20 s, so the stagger runs 0, 5, 10, 15 and 20 s. The primary outcome was new contact − timing only, ΔJ(10), pooled over the four staggered scenarios. Because the size of the effect was close to the earlier disappointments, I replicated it on a second fresh seed set (10001–10160, staggered scenarios only) before writing this up.

The rule is `splitNewContact` in the Swarm Lab. With G = 0 it reproduces timing only exactly. The analysis is in `analysis/new_contact.py`.

### Results

| Policy | Staggered: damage / drones lost | Simultaneous: damage / drones lost | J(10), staggered | J(10), all ten |
|---|---|---|---|---|
| Single screen | 48.5 / 2.39 | 65.6 / 2.60 | 72.5 | 83.9 |
| Urgency split | 38.3 / 2.87 | 37.9 / 4.62 | 67.0 | 77.3 |
| Threat-aware | 46.6 / 2.53 | 40.9 / 3.50 | 71.9 | 74.3 |
| Timing only | 44.9 / 2.62 | 42.0 / 3.47 | 71.1 | 74.5 |
| **New contact** (timing only + new contact) | **37.7** / 2.85 | 42.0 / 3.47 | **66.2** | 72.5 |
| Threat-aware + new contact | 37.9 / 2.87 | 40.9 / 3.50 | 66.6 | 72.2 |

- **Primary result: it works.** New contact − timing only, staggered: ΔJ(10) −4.9 [−9.0, −0.7]. Pilot damage fell by 7.2 [3.3, 11.1] for 0.23 more drones lost [0.08, 0.38]. The pilot was saved in 13 fights and lost in 2 (p = 0.007).
- **It replicated.** On seeds 10001–10160: ΔJ(10) −4.3 [−8.1, −0.4], Δdamage −6.0 [−9.7, −2.3], Δdrones lost +0.17 [+0.02, +0.33], pilot saved/lost 8/2. Adding new contact to the full threat-aware rule did about as well: −5.3 [−9.7, −0.8] on the test seeds and −2.7 [−6.8, +1.4] on the replication.
- **It costs nothing in simultaneous attacks.** In the six simultaneous scenarios it was identical to timing only in all 960 engagements, because no locust there is ever a new contact.
- **In staggered attacks it matches urgency split.** New contact − urgency split, staggered: ΔJ(10) −0.8 [−2.5, +0.9]. Over all ten scenarios it beat urgency split by 4.8 [2.3, 7.2], keeping the timing filters' drone savings (−0.70 drones per fight) where waves arrive together.
- **The gain is largest for short staggers.** New contact − timing only, Δdamage: −10.8 (5 s), −13.3 (10 s), −2.7 (15 s), −1.9 (20 s) on the test seeds, and −9.8, −7.5, −3.0, −3.8 on the replication. With waves 15–20 s apart, the single screen already handles one wave before the next arrives.

### What it means

- **The staggered-attack problem is solved by remembering when each group appeared,** not by measuring its time to arrival. A new wave gets a disk the moment it appears, which is the only time early enough to matter, and groups that were in view from the start keep the drone-saving timing filters.
- **It gives the better of urgency split and timing only in every scenario tested:** urgency split's protection against staggered waves and timing only's drone savings against simultaneous ones.
- **Price:** about 0.2 more drones lost per staggered attack, for 6–7 less pilot damage. That is worth it at any λ up to about 30.
- **Caveat:** here a new wave is exactly a group that appears later. A real sensor that first detects part of a known group late (a gap in coverage, a group emerging from behind an obstacle) would also trigger it. The 50% rule limits that, but a noisier sensor model should test it.

### At longer spawn distances, and the default

> **Correction (2026-11-29).** An earlier version of this subsection called the Swarm Lab's `swarmRange` the swarm's distance from the pilot and treated 2.2 and 2.6 km as the game's spawn distances. It is not. `swarmRange` sets the swarm's position at z = −`swarmRange`, and the pilot starts at z = +800 m, 0–800 m to the side, so the swarm's actual distance from the pilot is about `swarmRange` + 800 m. §20 already used the true figure (2.3 km). The game spawns swarms 1.8–2.6 km from the pilot. So:
>
> | `swarmRange` | Distance from the pilot | Compared with the game (1.8–2.6 km) |
> |---|---|---|
> | 1500 (the lab default, all experiments above) | 2.3–2.45 km | inside the game's range, and inside the wing's 2.5 km tracking range |
> | 2200 | 3.0–3.1 km | beyond the game's range and the tracking range |
> | 2600 | 3.4–3.5 km | beyond the game's range and the tracking range |
>
> The data below are unchanged; only their reading changes. **The geometry where new contact helps (−4.9, −4.3, −5.6 in three seed sets) is a game-like distance. The null result and the 2 s misfire were at distances farther out than the game uses.** The tables now give the true distances.

Before making the rule the default, I checked it with swarms launched farther out. The wing tracks locusts within 2.5 km, so when a wave launches beyond that, parts of a simultaneous wave can enter range late as the pilot moves, and the rule counts them as new contacts. A new Swarm Lab option, `swarmRange`, moves the swarm's launch point. With the full threat-aware rule, all ten scenarios, and seeds 11001–11080 (ΔJ(10), new contact − off; negative = better):

| Distance from the pilot (`swarmRange`) | Simultaneous | Staggered |
|---|---|---|
| 3.0–3.1 km (2200) | +3.4 [−2.0, +8.8] | −4.6 [−10.4, +1.2] |
| 3.4–3.5 km (2600) | **+8.3 [+3.4, +13.2]** (+0.5 drones lost) | −2.2 [−6.5, +2.2] |

So with a 2 s grace period the rule misfires when waves launch beyond tracking range. I tested two fixes on the same seeds, fixed in advance: a longer grace period (G = 4 or 6 s) and a separate, longer range for first-seen times only (`contactRange` 4 km, so a whole wave is seen at once). The lowest pooled J(10) was G = 4 s with the normal 2.5 km range (69.3, against 71.0 with the rule off and 73.1 with G = 2 s). The 4 km contact range also removed the misfire exactly but gained less (70.1).

**Test on fresh seeds (12001–12160), G = 4 s, threat-aware base (ΔJ(10), new contact − off):**

| Distance from the pilot (`swarmRange`) | Simultaneous | Staggered |
|---|---|---|
| 2.3–2.45 km (1500, lab default) | 0.0 (identical in 960/960) | **−5.6 [−9.5, −1.7]** |
| 3.0–3.1 km (2200) | −0.5 [−2.4, +1.4] | −0.4 [−3.9, +3.1] |
| 3.4–3.5 km (2600) | −1.9 [−4.8, +1.0] | +0.1 [−3.2, +3.4] |

- **The pre-registered primary result, pooled over the two far distances, was a null: ΔJ(10) −0.8 [−2.2, +0.6].** The longer grace period removed the harm in simultaneous attacks, but beyond tracking range the gain against staggered attacks also disappeared.
- **At the lab default (2.3–2.45 km, a game-like distance) the benefit held a third time** (−5.6, pilot damage −7.3 [−11.1, −3.5]).
- **Why staggered waves gain nothing farther out: see the diagnostic below** (detection, most likely). One explanation is ruled out directly: it is not that waves appearing farther out leave the existing timing filters enough time. With the rule off, staggered attacks hurt the pilot *more* at the far distances, while waves arriving together hurt less. And the rule changes about as many fights there as at the lab default, so it does fire. Same test seeds, threat-aware base, 160 fights per cell (pilot damage with the rule off; ΔJ(10), new contact − off):

| Attack | 2.3–2.45 km: damage off | ΔJ(10) | 3.0–3.1 km: damage off | ΔJ(10) | 3.4–3.5 km: damage off | ΔJ(10) |
|---|---|---|---|---|---|---|
| Together (12 drones) | 43 | 0.0 | 27 | −0.7 | 28 | −3.4 |
| Staggered 5 s | 37 | −5.6 | 38 | −0.5 | 43 | +0.8 |
| Staggered 10 s | 48 | −11.0 | 59 | −4.7 | 65 | −2.4 |
| Staggered 15 s | 38 | −3.8 | 71 | +1.4 | 71 | +4.5 |
| Staggered 20 s | 56 | −2.0 | 58 | +2.4 | 69 | −2.4 |

### Diagnostic: why the gain vanishes when waves launch beyond tracking range

> **Update (section 25).** A pre-registered follow-up on fresh seeds found the rule *does* help beyond tracking range (−6.4 and −3.7 at 3.0 and 3.4 km), and a longer detection range did not add a gain. The null below was most likely sampling noise, so the detection explanation is not supported. The measurements in this subsection are unchanged.

To find out, I reran the same test fights (seeds 12001–12160; waves together and staggered 5, 10, 15 and 20 s; all three distances; rule on and off: 4,800 fights) with per-group logging added to the Swarm Lab. The logging only reads the simulation; the rerun reproduced the earlier results trial for trial. For each of the three locust groups it records when the group was launched, first seen (a locust within the wing's 2.5 km tracking range), first covered (at least 3 screening drones whose screen axis is within 45° of the group's bearing) and arrived (a locust within 300 m of the pilot), and how much pilot damage it did. The analysis is `analysis/staggered_diag.py`.

I had three candidate explanations. The data rule out all three:

- **"The late group appears before the first group reaches the pilot, so taking drones off the first group costs as much as it gains."** It is the other way round. At the far distances only 0–1% of late groups are first seen before the first group has arrived; at the lab default it is 7% (54% at 5 s stagger), and that is where the rule helps.
- **"The new disk is too thin to stop the group."** With the rule on, a late group has 6–7 screening drones on its bearing while inbound, the same as with the rule off and the same at every distance.
- **"The damage comes from somewhere the split screen can't reach."** Late groups do almost all the pilot damage at every distance; raiders do 2–8 points of 58–71. Late groups come from more than 90° off the first group's bearing about three times in four, but that is the attack's built-in geometry (three groups 120° apart) and is the same at every distance.

**What does differ by distance is when a late wave is first seen:**

| Distance from the pilot | Late groups in view at launch | Seen after launch | Warning: arrival − first seen (5 → 20 s stagger) | Rule's gain in cover lead time |
|---|---|---|---|---|
| 2.3–2.45 km | 100% | 0 s | 14.9 → 11.2 s | +0.7 to +1.3 s |
| 3.0–3.1 km | 0% | 4.5–5.6 s | 14.8 → 10.4 s | +0.3 to +0.5 s (+2.2 s at 5 s stagger) |
| 3.4–3.5 km | 0% | 6.6–7.8 s | 13.4 → 8.4 s | +0.2 to +0.6 s |

At the lab default a late wave launches inside tracking range, so the rule can give it a disk at once. Farther out it launches beyond 2.5 km and is first seen only 4.5–8 s later. Even with the rule off, the wing covers a late group within about 3 s of first sight. So once the wave is seen there is little time left for the rule to win: it moves first cover earlier by a fraction of a second, against about a second at the lab default. The rule does not change how often a late group reaches the pilot (about half do, at every distance and with the rule on or off). Its gain at the lab default is less damage per group that gets through.

- **Conclusion: beyond tracking range the limit is detection, not assignment.** The wing clusters and screens only locusts within 2.5 km (`Squad._updateScreenSplit`, hard-coded), so no assignment rule can act on a wave before it crosses that range. This is consistent with all the measurements but not proven. The time differences involved are small, and the coverage measure (45° around the group's bearing) is a proxy.
- **This also partly explains why staggered attacks are worse farther out.** For longer staggers the warning from first sight shrinks with distance (20 s stagger: 11.2 s at 2.3–2.45 km, 8.4 s at 3.4–3.5 km). Why waves arriving together hurt *less* farther out is not explained by these data.
- **For the game this mostly doesn't bite.** Game swarms spawn 1.8–2.6 km out, so almost all of them launch inside the 2.5 km tracking range, the regime where the rule helped three times. Only the farthest ~10% of game spawns (2.5–2.6 km) start just outside it.
- **Next tests:** (1) confirm the rule across the game's actual range, `swarmRange` 1000–1800 (1.8–2.6 km from the pilot); (2) to test the detection explanation, make the clustering and screening range a parameter and compare 2.5 km with 4 km at the far distances, with and without new contact (pre-registered).

**What is in the game:** the new-contact release is now on by default for the threat-aware and value-of-drones rules, with G = 4 s (`Squad.splitThreat.newContact`). No harm was found in any geometry tested. It helps when a wave launches inside tracking range, which, after the correction above, is the lab default and so covers almost all of the game's spawn distances; it is neutral when waves launch beyond 3 km. The split screen itself is still off by default. The Swarm Lab's ablation options (`splitFilter`, `splitHorizon`, `splitOverlap`, `splitLate`, `splitMinN`, `splitRule` 4) set it to 0, so earlier experiments reproduce exactly; `splitRule` 3 (threat-aware) and `droneValue` now include it.

## 25. New contact across the game's spawn range, and the detection question

Section 24 showed the new-contact rule helping against staggered attacks at the lab's default geometry (about 2.3–2.45 km from the pilot), found no gain when waves launched 3.0–3.5 km out, and traced that to detection. Four questions were left: does the rule hold across the game's own spawn range (1.8–2.6 km), does a longer detection range bring the gain back farther out, why do waves arriving together hurt the pilot less farther out, and does the rule misfire when a sensor detects parts of a known wave late? The designs, seed sets and primary tests were committed before any run (`docs/PREREGISTRATION.md`, 2026-11-29). All runs use the threat-aware split, the ten scenarios of section 24, and compare new contact (G = 4 s) with the rule off on the same seeds. A new Swarm Lab option, `trackRange`, sets the wing's sensor range for the threat axis and the split screen's clustering (until now a fixed 2,500 m); its default reproduces every earlier trial exactly.

### A1. Across the game's spawn range: the rule helps (pre-registered, confirmed)

Seeds 13001–13160, 160 per cell, ΔJ(10) new contact − off (negative = the rule helps):

| Distance from the pilot | Staggered | Simultaneous |
|---|---|---|
| 1.8 km | −0.2 [−3.8, +3.3] | 0.0 (identical in 960/960) |
| 2.2 km | **−4.6 [−8.4, −0.8]** | 0.0 (identical in 960/960) |
| 2.6 km | −3.6 [−7.4, +0.2]; pilots saved/lost 14/3 (p = 0.013) | +0.2 [−0.1, +0.4] (identical in 951/960) |

- **Primary, pooled over the three distances: ΔJ(10) −2.8 [−5.0, −0.7]** (n = 1,920 staggered engagements). Pilot damage −4.8 [−6.9, −2.7]; the pilot survived 29 fights only with the rule and 14 only without it (p = 0.032). The price is 0.20 more drones lost per fight [+0.12, +0.28]. The hypothesis is confirmed.
- **No harm when waves arrive together:** ΔJ(10) +0.1 [−0.0, +0.1], with 2,871 of 2,880 fights identical (the pre-registered no-harm limit was +2).
- **The gain is largest where it should be:** short staggers (5 s: −4.2; 10 s: −4.1) and the middle and far end of the range. At 1.8 km there is no gain; section 29 finds no mechanism for that and no evidence that the gain differs between distances (heterogeneity p = 0.22), so it is most likely noise.

### A2. A longer detection range does not bring a gain back (pre-registered, not supported)

Beyond the game's range (3.0–3.5 km from the pilot), seeds 14001–14080, track and contact range 2,500 vs 4,000 m:

| Distance | Track range | Staggered: new contact − off | Simultaneous: new contact − off |
|---|---|---|---|
| 3.0 km | 2,500 m | **−6.4 [−11.9, −1.0]** | +1.2 [−0.9, +3.3] |
| 3.0 km | 4,000 m | −2.8 [−8.9, +3.3] | 0.0 (identical) |
| 3.4 km | 2,500 m | −3.7 [−8.0, +0.5] | −2.9 [−7.1, +1.2] |
| 3.4 km | 4,000 m | −0.5 [−5.9, +4.9] | 0.0 (identical) |

- **Primary: the interaction** (gain at 4,000 m minus gain at 2,500 m, staggered, pooled) was **+3.4 [−1.8, +8.7]**, not negative. A longer detection range does not restore the rule's gain; if anything the rule gains less with it, because a wave seen 4 km out is no longer "new" by the time it matters.
- **On these fresh seeds the rule helps beyond the game's range too**, even with the normal 2,500 m range (−6.4 and −3.7). Section 24's null there (−0.4 and +0.1 on seeds 12001–12160) differs from these by 1.8 and 1.4 standard errors of the difference, within what chance produces across two seed sets (section 18). **So "the gain vanishes farther out" was most likely sampling noise**, and the detection explanation in section 24's diagnostic was an explanation for a gap that probably isn't real. The diagnostic's measurements stand (late waves there are first seen 4.5–8 s after launch), but they don't remove the rule's benefit.
- **The 4,000 m range itself** made no clear difference with the rule off (staggered +1.7 [−6.2, +9.6]; simultaneous +4.2 [−0.1, +8.6]).

### A3. Why waves launched together hurt less farther out (descriptive)

From the per-group diagnostic of the rule-off fights, six simultaneous scenarios:

| Distance | Fights | Pilot damage | From raiders | From locusts | Groups reaching the pilot | Spread of arrival times | Drones on the group's bearing at arrival | Pilot travel by then |
|---|---|---|---|---|---|---|---|---|
| 1.8 km | 960 | 44.0 | 1.1 | 42.8 | 58% | 11.6 s | 8.1 | 957 m |
| 2.2 km | 960 | 44.6 | 1.0 | 43.5 | 55% | 18.0 s | 8.2 | 1,471 m |
| 2.6 km | 960 | 38.2 | 2.6 | 35.5 | 56% | 21.2 s | 9.4 | 1,738 m |
| 3.0 km | 480 | 25.1 | 4.0 | 21.1 | 59% | 18.5 s | 10.4 | 1,731 m |
| 3.4 km | 480 | 36.9 | 8.7 | 28.2 | 58% | 18.7 s | 10.4 | 1,804 m |

- **A wave launched together arrives spread out when it starts farther away.** The pilot keeps flying (chasing raiders) for longer before the locusts close in, so the three groups, launched at the same moment from three directions, reach the pilot 18–21 s apart instead of 12 s. The wing then meets them more nearly one at a time, with more drones on each group's bearing when it arrives (8 → 10).
- **The damage trend is real but not clean.** Locust damage falls from about 43 to 21–36 points; raiders do more harm farther out (1 → 9 points), because the pilot spends longer near them. The 3.0 km value (25) is lower than the 3.4 km one (37), so this is a tendency, not a law.

### A4. A noisier sensor: parts of a known wave detected late

Section 24's concern was a misfire: if some locusts of a wave already in view are detected late, the rule might count them as a new wave and split the screen for them. A new, optional sensor model (`sensorDelay`; off by default) delays each locust's detection by a random time (exponential, mean 0, 2 or 5 s, drawn from its own random stream) after it comes within range. Seeds 15001–15080, 2.2 km, new contact − off:

| Mean detection delay | Staggered | Simultaneous | Simultaneous fights the rule changes |
|---|---|---|---|
| 0 s | −1.3 [−7.6, +5.0] | 0.0 (identical) | 0 of 480 |
| 2 s | 0.0 [−5.7, +5.7] | 0.0 [−1.3, +1.4] | 68 of 480 |
| 5 s | −5.0 [−10.8, +0.7] | −0.9 [−3.8, +2.0] | 198 of 480 |

- **Primary (no harm in simultaneous attacks at a 5 s delay, upper limit below +2): not met, by a hair.** The upper limit was +2.01. The estimate itself, −0.9, leans the other way, so the misfire happens (the rule changes 198 of 480 fights) but costs nothing measurable on average. The rule did not demonstrate harmlessness to the standard set in advance; it also showed no sign of harm.
- **The sensor delay itself is what hurts.** With the rule off, a 2 s mean delay raised J(10) in simultaneous attacks by 10.5 [+5.3, +15.7] and a 5 s delay by 21.9 [+15.8, +28.1]: the wing screens late against what it cannot see. Staggered attacks were barely affected (−0.1 and −1.1).
- **Consequence:** with a realistic, noisier sensor, the 4 s grace period is about the right size; a shorter one would misfire more. If the game ever models detection delay, re-check the grace period against it.

### What it means

- **The new-contact rule is confirmed where it matters:** across the game's spawn range it saves pilot damage and pilots against staggered attacks at a small drone cost, and it never changes a fight where the waves arrive together. It stays on by default.
- **Section 24's "no gain beyond tracking range" should be read as "not shown on that seed set".** Pooled with A2, the rule helps a little there too.
- **No change to the detection range is needed.** `trackRange` stays at 2,500 m; the option remains in the Swarm Lab.
- **Sensor quality matters more than the rule.** Late detection costs 10–22 J(10) per fight when waves arrive together, whatever the rule; with late detection the rule's harmlessness was not demonstrated to the pre-set standard (upper limit +2.01 vs +2), though its estimate favours it.

## 26. Scaling with several attack directions

Section 22 mapped how the pilot's survival depends on wing size and swarm size for a swarm coming from one direction. This repeats that map (wings of 0–24 drones × swarms of 8–48 locusts, 2 raiders, the adaptive wing, 80 seeds per cell, the same seeds 6001–6080) for swarms split into two or three groups from different directions, under the single screen and under the threat-aware split (with new contact), and adds a cost for every drone fielded. 12,480 engagements; the design was fixed in advance and the analysis is descriptive (`analysis/multiaxis_scaling.py`).

### Pilot lost, three directions

| Drones \ locusts | 16 | 24 | 32 | 40 | 48 |
|---|---|---|---|---|---|
| 8, single screen | 0% | 0% | 6% | 11% | 20% |
| 8, split | 0% | 0% | 0% | 2% | 5% |
| 12, single screen | 0% | 0% | 2% | 9% | 16% |
| 12, split | 0% | 0% | 0% | 4% | 5% |
| 24, single screen | 0% | 0% | 1% | 4% | 10% |
| 24, split | 0% | 0% | 0% | 0% | 1% |

With one direction, 12 or more drones already keep pilot losses at 0–1% (section 22). **Against three directions a single screen leaves a floor of pilot losses that more drones barely lower** (still 10% with 24 drones against 48 locusts); the split screen removes it.

### Split − single screen, ΔJ(10) per cell (negative = the split is better)

| Drones \ locusts | 16 | 24 | 32 | 40 | 48 |
|---|---|---|---|---|---|
| 3 directions, 8 drones | −8 | **−23** | **−22** | **−22** | −19 |
| 3 directions, 12 drones | **−13** | **−16** | **−28** | **−23** | **−44** |
| 3 directions, 24 drones | **−12** | **−23** | **−29** | **−31** | **−39** |
| 2 directions, 8 drones | +4 | +6 | **+16** | +1 | −3 |
| 2 directions, 12–24 drones | −1 to +1 | 0 to +3 | −2 to +0 | −4 to +9 | 0 to +2 |

Bold: 95% interval excludes zero. With 4 drones the split never forms (each disk needs 3 drones), and against 8 locusts the groups are too small to split for, so those cells are identical.

- **Three directions: the split pays almost everywhere it can form.** From 8 drones and 16–24 locusts upward it cuts J(10) by 13–44 points, and the gain grows with the swarm. Pilot damage falls by half or more (24 drones vs 48 locusts: 59 → 18); drone losses rise only a little (+0.3 with 24 drones, up to +2.6 with 8).
- **Two directions: the split buys nothing.** Every cell is within a few points of zero except one where it hurts (8 drones vs 32 locusts, +16). A single screen copes with two groups by swinging between them (as section 11 found).
- **Where a disk passes its own threshold:** the split pays from the smallest wing that can form three disks (8 drones, about 3 per disk) and from groups of about 5 locusts (16 in all); below that the rule does not split, so a finer threshold cannot be resolved on this grid.

### Thresholds and scaling

Wing size for a 50% win rate, and the power law N50 ∝ M^b:

| Attack | 8 | 16 | 24 | 32 | 40 | 48 locusts | b |
|---|---|---|---|---|---|---|---|
| 1 direction (section 22) | 2.7 | 3.3 | 5.3 | 6.3 | 6.9 | 9.2 | 0.68 |
| 2 directions, single | 2.9 | 5.0 | 6.0 | 6.8 | 7.4 | 9.9 | 0.62 |
| 2 directions, split | 2.9 | 5.0 | 6.2 | 6.9 | 8.6 | 10.0 | 0.66 |
| 3 directions, single | 3.0 | 5.0 | 6.6 | 7.6 | 10.4 | 15.6 | 0.84 |
| 3 directions, split | 3.0 | 4.6 | 6.2 | 7.0 | 9.9 | 10.6 | 0.71 |

- **A three-way attack against a single screen scales worse:** 48 locusts need 15.6 drones instead of 9.2, and the exponent rises from 0.68 to 0.84. **The split restores nearly the one-direction scaling** (10.6 drones, exponent 0.71).

### With a cost for every drone fielded

J(10, c) = pilot damage + 10 · drones lost + c · drones fielded. The J-optimal wing size against 48 locusts:

| Cost per drone fielded c | 1 direction | 3 directions, single | 3 directions, split |
|---|---|---|---|
| 0 | 24 (J 22) | 24 (J 91) | 24 (J 52) |
| 1 | 20 (J 45) | 16 (J 113) | 16 (J 75) |
| 2 | 12 (J 61) | 16 (J 129) | 16 (J 91) |
| 5 | 12 (J 97) | 12 (J 176) | 12 (J 132) |

- **Fielding costs pull the best wing down to 12–16 drones** whatever the attack, in line with section 22's saturation at 12–16.
- **The split doesn't change how many drones to field; it lowers the cost of the fight** by 38–44 points of J at every price. Against three directions it is worth more than adding drones: against 48 locusts, 12 drones with the split (J(10) = 37 + 10 · 3.5 = 72) beat 24 drones without it (59 + 10 · 3.2 = 91).
- **One oddity:** with no drones at all, three-way swarms kill the pilot less often than one-way swarms (66% vs 99% against 48 locusts), presumably because the groups arrive at slightly different times and the pilot can shoot some of them down. Not explored further.

## 27. Confirming the drones-per-disk gate against three attack directions

Section 11 left one result open: against three attack directions, a gate of 4 (split the screen only if every disk gets at least 4 drones) seemed to save pilots (12 fights saved vs 3 lost, p = 0.035), but that was the best of five gate values and uncorrected, so it needed "a dedicated confirmation run with more seeds". This is that run, pre-registered (`docs/PREREGISTRATION.md`): three attack directions, 48 locusts, 2 raiders, the adaptive wing, wings of 8, 12 and 18 drones, single screen vs always split vs gate 4, on 320 fresh seeds per wing size (16001–16320). The split rule is section 11's proportional one.

Pilot damage / drones lost / wins / pilot lost:

| Policy | 8 drones | 12 drones | 18 drones |
|---|---|---|---|
| Single screen | 130 / 2.8 / 21% / 26% | 92 / 2.4 / 55% / 16% | 66 / 2.4 / 69% / 11% |
| Always split | 93 / 6.2 / 8% / 10% | 59 / 4.9 / 49% / 5% | 42 / 3.8 / 76% / 2% |
| Gate 4 | 122 / 3.1 / 21% / 22% | 67 / 4.4 / 50% / 8% | 41 / 3.4 / 82% / 2% |

Paired against the single screen (pilots saved / lost, exact sign test):

| | 8 drones | 12 drones | 18 drones | Pooled |
|---|---|---|---|---|
| Gate 4: ΔJ(10) | −5.2 [−12.3, +1.9] | −5.5 [−14.9, +3.8] | **−15.4 [−24.4, −6.4]** | **−8.7 [−13.6, −3.8]** |
| Gate 4: pilots saved / lost | 24 / 12 (p = 0.065) | 36 / 10 (p = 0.0002) | 29 / 3 (p < 0.0001) | **89 / 25 (p ≈ 10⁻⁹)** |
| Always split: ΔJ(10) | −3.0 [−14.8, +8.7] | −8.1 [−17.9, +1.6] | −9.9 [−19.3, −0.6] | −7.0 [−13.0, −1.1] |
| Always split: pilots saved / lost | 69 / 19 | 45 / 8 | 29 / 3 | 143 / 30 (p ≈ 10⁻¹⁸) |

- **Primary result: confirmed, strongly.** With the gate of 4 the pilot survived 89 fights that the single screen lost, against 25 the other way (p ≈ 1 × 10⁻⁹), and pilot damage fell by 19.7 points [−24.8, −14.7] at a cost of 1.1 drones per fight.
- **Splitting against three directions protects the pilot at every wing size.** With 320 seeds the effect section 11 could see only with 8 drones is clear everywhere: always splitting cut pilot damage by 24–37 points and pilot losses by more than half, at 1.4–3.4 more drones lost.
- **The gate is the better bargain except with a small wing.** Pooled, gate 4 has a lower J(10) than always splitting (−8.7 vs −7.0) for less than half the drone losses (+1.1 vs +2.4). With 8 drones the gate rarely allows a split, so it keeps the drones but gives up most of the protection (pilot lost in 22% of fights vs 10% when always splitting). With 18 drones it does best of all (−15.4, and the most wins, 82%), probably because it falls back to one screen once losses leave fewer than 4 drones per disk.
- **Wins don't tell the story.** With 8 and 12 drones splitting lowers the win rate (fights take longer with diluted fire); the gain is in pilot survival.

**What changes:** section 11's tentative "gate of 4 against three or more directions" is now an established result. The split screen remains off by default in the game. The threat-aware and value-of-drones rules of sections 13–24 are the more refined successors, but the simple gate is a strong, easily explained baseline for any study that needs one.

## 28. A split rule chosen from the scaling map

Section 26 showed where splitting the screen pays: against three attack directions, from 8 drones up, and not against two. This study turns that into a rule and tests it, pre-registered (`docs/PREREGISTRATION.md`, S1). The **map rule** (`splitRule` 5, built on two new optional threat-aware settings, `minGroups` and `minDrones`) uses the threat-aware split only when it sees at least 3 attack directions of significant size and has at least 8 drones; otherwise it keeps one screen. It was compared with the single screen, the gate of 4 (section 27) and the threat-aware split on 2 and 3 simultaneous attack directions × wings of 8 / 12 / 24 × swarms of 24 / 48 locusts, 160 fresh seeds per cell (17001–17160), 7,680 engagements (`analysis/map_rule.py`).

Pilot damage / drones lost / pilot lost:

| Cell | Single screen | Gate 4 | Threat-aware | Map rule |
|---|---|---|---|---|
| 2 dir, 8 drones, 48 locusts | 46 / 4.1 / 7% | 51 / 5.7 / 5% | 53 / 5.1 / 6% | 46 / 4.1 / 7% |
| 2 dir, 12 drones, 48 locusts | 23 / 2.9 / 4% | 17 / 5.0 / 0% | 20 / 3.6 / 1% | 23 / 2.9 / 3% |
| 3 dir, 8 drones, 48 locusts | 132 / 3.1 / 23% | 127 / 3.1 / 21% | 90 / 5.0 / 6% | 95 / 4.5 / 11% |
| 3 dir, 12 drones, 48 locusts | 97 / 2.3 / 16% | 58 / 4.6 / 2% | 52 / 3.9 / 5% | 50 / 3.6 / 5% |
| 3 dir, 24 drones, 48 locusts | 60 / 2.6 / 6% | 33 / 3.4 / 0% | 21 / 3.5 / 1% | 28 / 3.2 / 1% |

(The 24-locust cells follow the same pattern at lower damage.)

- **Co-primary P1, map rule − threat-aware against two directions: ΔJ(10) −3.6** [97.5% interval −6.7, −0.4]: met. Not splitting against two directions saves 0.46 drones per fight, and pilot damage is no different (+1.1 [−1.6, +3.7]). Against two directions every split rule costs drones for nothing: threat-aware − single +3.6 [+0.8, +6.3], gate 4 − single **+8.0** [+4.5, +11.5].
- **Co-primary P2, map rule − gate 4 over all cells: ΔJ(10) −10.5** [97.5% interval −13.6, −7.5]: met. The map rule takes 4.7 less pilot damage and loses 0.58 fewer drones than the gate.
- **Against three directions the map rule and the threat-aware split are equally good** (ΔJ(10) −0.1 [−3.2, +3.1]); both cut J(10) against the single screen by about 22 points and pilot losses by about two-thirds (map rule: pilots saved/lost 64/13). They are not identical: when one group is depleted mid-fight, the threat-aware rule keeps a two-way split and the map rule falls back to one screen, losing 0.28 fewer drones but slightly more pilots (10 saved vs 18 lost relative to threat-aware, p = 0.19, mostly with 8 drones).
- **The gate of 4 replicated section 27** against three directions (ΔJ(10) −8.6 vs −8.7 there) and is beaten there by both threat-based rules (ΔJ(10) against the single screen −22 for them vs −9 for the gate).

**Recommendation:** the map rule is the best split rule tested. It never splits where splitting doesn't pay and matches the threat-aware split where it does. With a small wing (8 drones) against three directions the threat-aware split protects the pilot slightly better, so an operator who values the pilot far above drones may prefer it there. Both remain options; the split screen stays off by default in the game.

## 29. Why the new-contact rule gained nothing at 1.8 km

Section 25 confirmed the new-contact rule across the game's spawn range, but its gain against staggered attacks was −4.6 and −3.6 at 2.2 and 2.6 km and only −0.2 [−3.8, +3.3] at 1.8 km. This section asks why, using the per-group diagnostic rows already recorded in that study (no new runs; `analysis/staggered_diag.py .smoke/grs a1_r 1000,1400,1800`).

I tested three explanations against the data, and none of them holds:

- **"Late waves launch so close that they fall inside the timing filters anyway."** At all three distances the late groups are in view from the moment they launch (100% at 1.8 and 2.2 km, first seen within 1.7 s at 2.6 km), and the warning from first sight to arrival is similar (9–15 s at 1.8 km, 11–15 s at 2.2 km). Nothing about the timing is special at 1.8 km.
- **"The first group is already dealt with when the late ones arrive, so the whole screen can swing to them."** The first group arrives 5–6 s into the fight at every distance, and the late groups 16–36 s after it. They overlap in essentially no fights at any distance (0–1%).
- **"The single screen already covers the late groups well at 1.8 km."** When a late group reaches the pilot, the drones on its bearing number 8.0–9.1 at 1.8 km and 7.9–9.0 at 2.2 km, the same. An apparent difference in mean coverage while inbound (8–9 vs about 6 drones) comes from averaging over a shorter approach. The rule also brings first cover forward by about the same amount at every distance (up to 1.7 s).

**The three distances are statistically consistent with one common gain.** A heterogeneity test across them gives Q = 3.0 on 2 degrees of freedom (p = 0.22), and the 1.8 km estimate is 1.6 standard errors from the 2.2 km one. Seed sets at a single distance vary as much: at 2.2 km the sensor-delay study's no-delay control (section 25, A4) gave −1.3 [−7.6, +5.0] on another 80 seeds.

**Conclusion:** the "no gain at 1.8 km" is most likely sampling noise, like section 24's null beyond tracking range. The best estimate of the rule's gain against staggered attacks across the game's spawn range is the pooled one, ΔJ(10) ≈ −2.7 (section 25), with no evidence that it depends on distance.

## 30. Groundwork for the revealed drone-value study: a new design point and mid-fight switching

Two pieces of the revealed drone-value study (section 14) were built and tested with simulated pilots, pre-registered (S3a, S3b).

### A design point between λ = 12.75 and 20.75: not reliably found

The study's six attacks reveal an operator's drone value λ through where the best screen policy changes; no attack had its break-even between 12.75 (E8) and 20.75 (E). Three candidates were measured on the design's own seeds (1001–1040, 2001–2040). The method was checked first: re-running E8 and E reproduced the design file's values exactly.

| Candidate | Urgency | Threat-aware | Single | Single screen best from |
|---|---|---|---|---|
| E10 (24 + 12 + 12 locusts, 10 drones) | 49 / 5.5 | 53 / 4.1 | 69 / 3.1 | **λ = 16.25** |
| E40 (same shape, 40 locusts, 12 drones) | 29 / 3.5 | 32 / 2.5 | 45 / 2.2 | λ = 43.5 |
| A10 (16 + 16 + 16, 10 drones) | 65 / 5.4 | 53 / 4.5 | 122 / 2.2 | λ = 30.25 |

- **E10 qualified by the pre-set rule, but did not replicate.** On 160 fresh seeds (18001–18160) its break-even was λ = 25 (bootstrap 95% interval 13.25–44.25). Pooled over all 240 seeds it is 20.25 with the rounded values a participant would see (21.75 unrounded), on top of E's 20.75 rather than in the middle of the gap. Single-attack break-evens are noisy because they are ratios of small differences.
- **Adding it would help only a little.** In the parameter-recovery simulation, adding E10 (with its pooled values) to the 12-choice protocol narrowed the 95% interval for a true λ of 15 from 8.2 to 7.5 (deterministic choosers), 9.8 to 8.2 (β = 0.3) and 26 to 21 (β = 0.1), at the cost of two more trials, with similar coverage.
- **Decision: the protocol is unchanged** (six attacks, 12 trials). E10's pooled values are given above if a later study wants it; the next candidate to try is the same shape with 9 drones, between E8 (12.75) and E10.

### Mid-fight policy switching

A new protocol variant, `revealed-drone-value-switch`, lets the pilot change the screen policy during a trial with a new action, "Next screen policy" (the C key; flight-stick button 13; unbound by default on the two gamepad layouts, whose buttons are all taken, and assignable in Controls & calibration). Every switch goes through the recorded pilot actions, so it replays bit-identically, and is logged in the trial result (`policySwitches`: time, from, to). A new check in `scripts/check.sh` flies three trials with two switches each, verifies the replays and the logs, and confirms that the plain protocol ignores the action.

To see what switching is worth, three simulated pilots were added to the Swarm Lab (`switchOperator`): **new wave** (switch to covering every group when locusts appear mid-fight), **damage** (switch to covering every group once the pilot has taken 60 points) and **erratic** (a random switch every 15 s on average). They ran on the six design attacks plus two staggered ones (10 s and 20 s), from each starting policy, on seeds 19001–19080 (7,680 engagements; `analysis/policy_switch.py`). ΔJ(10), switcher − no switching:

| Switcher | Where | ΔJ(10) | Pilot damage | Drones lost |
|---|---|---|---|---|
| New wave (primary) | staggered attacks, threat-aware or single start | −3.6 [−8.5, +1.4] | −5.4 [−10.2, −0.6] | +0.18 |
| New wave | everything | −0.6 [−1.4, +0.2] | −0.9 | +0.03 |
| Damage | everything | −0.5 [−1.4, +0.3] | −1.1 [−1.9, −0.4] | +0.06 |
| Erratic | everything | +1.0 [−1.0, +3.1] | +0.9 | +0.01 |

- **Primary (new-wave switching helps against staggered attacks): not met.** It cuts pilot damage by 5 points but costs 0.2 drones, so J(10) does not improve significantly. Its gain is concentrated where the pilot started with one screen (10 s stagger: −13.4 [−29.5, +2.6]); starting from the threat-aware split, which already gives new waves their own disk (section 24), switching adds nothing.
- **Reacting to damage helps the pilot slightly** (−1.1 damage) at a small drone cost, for no net change in J(10).
- **Erratic switching does no measurable harm** (+1.0 [−1.0, +3.1], 7 switches per fight), so allowing switches is safe even for a restless operator.
- **For the human study:** switching is worth offering mainly when the starting choice was one screen and the attack evolves. Its real interest is behavioural (when do people switch, and does it reveal a different λ than their first choice?), which only the human study can answer.

## 31. The Boyd Cycle (OODA loop): measuring the wing's decision loop

John Boyd's OODA loop (observe, orient, decide, act) is the most quoted model of decision-making in conflict: whoever cycles faster gets "inside" the opponent's loop. Boyd's own late version (*The Essence of Winning and Losing*, 28 June 1995) puts **orientation** at the centre and is not a simple circle. Speed matters because it lets you change the situation faster than the opponent can re-orient, not for its own sake (*Patterns of Conflict*, 1986; Osinga 2007). The model is also easy to stretch over anything. Brehmer's dynamic OODA loop (DOODA, 2005) argues that it needs explicit delays and dynamics to say anything testable. This section does exactly that for the testbed: it turns the loop into measured phase times and tests hypotheses that could fail. Designs and primary tests were committed before the runs (`docs/PREREGISTRATION.md`, third 2026-11-29 batch); the analysis is `analysis/ooda.py`.

### The testbed's loops, phase by phase

- **Observe:** until now every agent read the true state of the world. A new optional sensor model (T3 below) gives the automation radar-like tracks instead.
- **Orient:** the split screen's clustering of locust bearings, the threat-aware rule's urgency (size ÷ time to arrival), the drones' beliefs against the wing's intent, and on the human side the operator's value of a drone λ (sections 13–14).
- **Decide:** the levels of automation (manual, consent, veto, adaptive) are a dial on who owns this phase; the value-of-drones selector is an explicit decision rule.
- **Act:** flight dynamics and weapons (below), the drones' transit to their slots, and the re-tasking dead time τ (section 15).
- **The enemy's loops are degenerate:** locusts go from observe to act at 60 Hz (proportional navigation) with no orientation or decision, and raiders re-pick a target every 2–4 s. An enemy that orients is added in T4.

### Act capability: energy-maneuverability envelopes

Boyd's other legacy is energy-maneuverability theory (with Christie, in the 1960s): compare fighters by excess power and turn performance across the speed range. Without aerodynamics the envelopes here are simple: acceleration is the engine's, and a sustained turn needs a sideways acceleration V·ω from the lateral thrusters, limited by their thrust, by the G limit and, for the crewed fighter, by the pilot's 6 g tolerance (`analysis/em_diagram.py`, from `src/config.js`):

| Class | Acceleration | Top speed | Sustained turn acceleration | Turn rate at top speed | Turn radius | 180° reversal |
|---|---|---|---|---|---|---|
| Crewed fighter | 40 m/s² | 140 m/s | 59 m/s² (6.0 g, the pilot's limit) | 24°/s | 333 m | 7.5 s |
| Raider | 36 m/s² | 125 m/s | 60 m/s² (6.1 g) | 28°/s | 260 m | 6.5 s |
| Wing drone | 60 m/s² | 170 m/s | 150 m/s² (15.3 g) | 51°/s | 193 m | 3.6 s |
| Locust | 60 m/s² | 165 m/s | 130 m/s² (13.3 g) | 45°/s | 209 m | 4.0 s |

- **Only the drones can out-act the swarm, and only just:** at top speed a drone turns 1.12 times as fast as a locust; the crewed fighter turns about half as fast (0.53) and cannot out-manoeuvre locusts at all, which is why the screen exists.
- **The crewed fighter is limited by its pilot, not its airframe** (the thrusters could give 7.1 g); a drone out-turns a raider almost two to one (1.84).

### T2. How long the loop takes (descriptive)

The automation's response to the late swarm (8 drones, 4 raiders, 32 locusts arriving 25 s in), seeds 20001–20200, median times:

| Phase | Ideal comms | Degraded comms |
|---|---|---|
| Observe → orient: first locust within 2.5 km → 4 locusts within the 1.8 km trigger | 3.8 s | 3.4 s |
| Orient → decide: trigger → screen order | 0.2 s | 0.2 s |
| Decide → delivered to every drone | 0.0 s | 1.3 s |
| Act: delivered → screen on station (≥ 80% of drones within 150 m of their slots) | 7.6 s | 8.5 s |
| Order → first locust within 300 m of the pilot | 8.5 s | 7.1 s |
| First detection → first locust within 300 m | 14.2 s | 11.7 s |

- **The decision is fast; the action is slow.** The automation decides within 0.2 s of its trigger, but the drones need about 7.6 s to reach their slots, so the screen is complete only about 1–2 s before the swarm arrives. (The "on station" criterion is strict and was met in only 49 of 197 fights with ideal comms, so the act time rests on those fights; the other times on nearly all 197.)
- **Degraded comms add about 1.3 s to delivery and change nothing else measurable** (J(10) 140.5 vs 144.6). This is the implicit-guidance reading of section 5's null: drones act on standing intent, so a C2 delay is a small part of a loop dominated by transit time.

### T1. The value of tempo: a delay costs, an advance does not pay (pre-registered, confirmed)

Because every engagement is deterministic, the same fight can be re-run with **only the automation's screen decision moved** by Δt, everything else unchanged. Moving it by 0 s reproduced the factual fight in 391 of 391 cases. Seeds 20001–20200, ΔJ(10) against Δt = 0 (the decision is evaluated about every 0.52 s, so the realized shift is given):

| Shift asked (realized) | τ = 0: ΔJ(10) | Pilot lost | τ = 2 s: ΔJ(10) | Pilot lost |
|---|---|---|---|---|
| −4 s (−3.1 s) | +3.1 [−6.7, +12.9] | 25% | −4.7 [−12.0, +2.5] | 30% |
| −2 s (−1.6 s) | +6.2 [−3.4, +15.8] | 29% | −2.1 [−10.6, +6.4] | 32% |
| 0 | 0 | 27% | 0 | 31% |
| +1 s (+1.0 s) | +0.6 [−8.9, +10.2] | 28% | **+10.2 [+1.1, +19.4]** | 34% |
| +2 s (+2.1 s) | +7.8 [−2.6, +18.2] | 31% | **+16.1 [+6.6, +25.6]** | 38% |
| +3 s (+3.1 s) | **+20.2 [+9.4, +30.9]** | 36% | **+20.1 [+10.1, +30.1]** | 40% |
| +4 s (+4.1 s) | **+20.1 [+9.2, +31.0]** | 40% | **+19.4 [+9.4, +29.4]** | 39% |

- **Primary (H1): confirmed.** The asymmetry A = [J(+4) − J(0)] − [J(0) − J(−4)] was **+23.2 [+5.6, +40.8]** at τ = 0: a 4 s delay costs about 20 points of J(10) and raises pilot losses from 27% to 40%, while deciding 3 s earlier gains nothing.
- **The cost has a threshold, and T2 says where it is.** At τ = 0 the curve is flat up to +1 s and jumps at +2 to +3 s: the 1–2 s of slack between the screen being complete and the swarm arriving. Faster than the swarm's kinematics requires has no value; slower is expensive. This is tempo set by the threat's *kinematics*, not by any enemy cognition, because the enemy has none.
- **A slower Act phase moves the threshold forward.** With a 2 s re-tasking dead time the slack is gone: even a 1 s delay costs (+10.2), and deciding earlier helps a little (−4.7 at −3 s, not significant), as dead-time compensation did in section 15. The secondary prediction (ΔJ(−2) < 0 at τ = 2 s) was −2.1 [−10.6, +6.4]: right sign, not significant.
- **"Where tempo matters" (H3) is only partly answered:** almost every fight changes somewhere when the decision moves (151 of 197 seeds, because small changes grow chaotically), but the *cost* appears only beyond the threshold. Mapping several decisions per fight remains to be done.

### T3. Observe: do the main conclusions survive imperfect observation? (pre-registered, all survive)

A new optional sensor model gives the automation radar-like **tracks** instead of the truth: every hostile within 2.5 km is scanned every T seconds with 25 m of Gaussian position noise per axis, and between scans each track is extrapolated at constant velocity. The adaptive policy, the threat axis and the split screen then act on tracks; a new contact is invisible until the next scan. Three of the report's main conclusions were re-tested at T = 0 (truth), 1 and 2 s, seeds 22001–22160, ΔJ(10):

| Conclusion | Truth | Tracks every 1 s | Tracks every 2 s |
|---|---|---|---|
| (a) Screen rather than defend against the late swarm (section 4) | −18.7 [−31.8, −5.7] | −10.9 [−22.9, +1.1] | **−28.5 [−40.7, −16.2]** |
| (b) Threat-aware split rather than one screen, three directions (section 13) | −25.4 [−38.7, −12.0] | −20.7 [−35.2, −6.3] | **−28.7 [−41.3, −16.2]** |
| (c) New contact in staggered attacks (sections 24–25) | −2.3 [−7.7, +3.2] | −4.1 [−10.1, +1.9] | **−7.9 [−14.4, −1.5]** |

- **Primary: all three conclusions survive** at a 2 s scan (same sign as with the truth, 95% interval excluding 0). None of them depended on perfect observation.
- **The new-contact rule gains more with coarse tracks** (−7.9 vs −2.3): its first-seen times are robust to scan timing, while the timing filters it complements rely on precise times to arrival. One seed set, so this is a lead rather than a result.
- **The screen's advantage dips at a 1 s scan and recovers at 2 s**, which is not a monotonic trend and most likely noise.

### T4. An enemy that orients: a feint that backfires (pre-registered, both hypotheses fail)

The locusts never orient, so "getting inside the enemy's loop" could not be tested. A new optional enemy behaviour gives one locust group an orient-and-decide step: a set delay after the wing's split screen forms, the last group **re-routes through the weakest other disk** (the one with the fewest drones), flying to a point 300 m beyond it before resuming its attack (`feint` = the enemy's decision delay). Three simultaneous directions, 48 locusts, 12 drones, threat-aware split, commitment off and on, seeds 23001–23160, ΔJ(10) feint − none:

| Enemy decision delay | Commitment off | Commitment on |
|---|---|---|
| 0 s | **−34.4 [−45.3, −23.6]** | **−35.0 [−45.3, −24.8]** |
| 3 s | **−20.5 [−29.1, −12.0]** | **−38.7 [−47.6, −29.8]** |
| 6 s | −5.0 [−13.2, +3.2] (fired in 70 of 160) | −3.5 [−13.0, +6.0] (fired in 142 of 160) |

- **Primary 1 (the feint hurts the wing): reversed.** Pooled over delays, the feint *helped* the wing: ΔJ(10) **−20.0 [−25.4, −14.5]**, with 1.0 fewer drones lost and 10 points less pilot damage.
- **Primary 2 (H5, commitment makes the feint costlier): not supported:** −5.8 [−12.1, +0.6], if anything the other way.
- **Why:** the re-route is a detour. The feinting group flies across to another disk and then turns in, so it reaches the pilot later and passes through drones on the way; the wing, which re-evaluates every half second, simply follows it. The quicker the enemy re-plans, the more it gives away (−34 at 0 s, −5 at 6 s, when the split has often dissolved before the feint fires). In Boyd's terms, a change of orientation only pays if acting on it costs less time than it gains; here re-orienting costs the attacker tempo against a defender whose decide phase is fast.
- **What it does not show:** that the wing cannot be out-thought. A better feint (through the gap between disks rather than through a disk, or timed to the wing's re-tasking) is the next thing to test, now that the machinery exists.

### What the Boyd Cycle analysis shows

- **Tempo here is kinematic, and it has a threshold.** The automation's decide phase is fast (0.2 s); the act phase is slow (about 7.6 s to form the screen); the threat sets the clock (about 14 s from detection to arrival). Delays cost only once they eat the 1–2 s of slack, and deciding earlier than needed buys nothing (H1 confirmed). A longer act phase (re-tasking dead time) removes the slack and makes every second count, which is why dead-time compensation worked in section 15.
- **The conclusions do not rest on perfect observation.** Radar-like tracks with 2 s scans and 25 m noise left the three main conclusions intact (T3).
- **An enemy that re-orients is not automatically dangerous.** The first orienting enemy lost tempo by re-planning; getting inside a loop requires acting on the new orientation faster than the defender can follow (T4).
- **The platform's verdict:** good for operationalised, quantitative OODA research (phase timing, counterfactual tempo, nested loops, imperfect observation), because fights are deterministic and decisions can be moved in time. The human-side hypotheses (orientation shaped by values, workload, G-LOC as a loop breaker; H7–H9) need the human study.

## 32. Follow-ups: a 9-drone design point, the map rule with a small wing, a smarter feint, and which decisions matter

Four follow-ups to sections 28, 30 and 31, pre-registered (`docs/PREREGISTRATION.md`, fourth 2026-11-29 batch); analysis `analysis/followups_s4.py` and `analysis/revealed_design_point.py`.

### S4a. A 9-drone design point for the revealed drone-value study: not found

The 24 + 12 + 12 attack against 9 drones (E9) was meant to land between E8 (break-even into the single screen at λ = 12.75) and E10 (≈ 20). On the design's own seeds it came out at **λ = 28** (urgency 68 / 6.0, threat-aware 66 / 3.8, single 91 / 2.9), outside the window, so by the pre-registered rule it was not replicated and the protocol is unchanged. The break-evens of the same attack shape do not even fall in order of wing size (8 drones 12.75, 9 drones 28, 10 drones 16.25 on the design seeds and 25 on fresh ones). **Single-attack break-evens are too noisy to place a design point in a gap of a few λ units** on 80 seeds; a design point would need several hundred seeds per policy to place reliably, or a different instrument (several attacks with a smooth, known trend in λ).

### S4b. The map rule with a small wing: no exception needed

Section 28 hinted that with 8 drones against three directions the threat-aware split protected the pilot slightly better than the map rule (pilots 10 saved vs 18 lost relative to threat-aware, p = 0.19). This tested it on 480 fresh seeds per swarm size (24 and 48 locusts, seeds 25001–25480), together with a **latched map rule** (`splitRule` 6: once three directions have been seen in a fight, the wing keeps the threat-aware split even if a group is depleted).

| Comparison | ΔJ(10) | Pilots saved / lost |
|---|---|---|
| Threat-aware − map rule (primary) | −0.1 [−3.9, +3.7] | 18 / 26 (p = 0.29) |
| Latched map rule − map rule | −0.1 [−3.9, +3.7] | 18 / 26 |
| Latched map rule − threat-aware | −0.1 [−0.3, +0.1] | 0 / 0 |

- **Primary: not supported.** The pilot-loss difference went the other way this time (the map rule lost slightly fewer pilots), so section 28's hint was noise. On J(10) the rules are identical.
- **The latched map rule behaves exactly like the threat-aware split** once three directions have been seen, and the threat-aware split costs 0.17 more drones per fight than the plain map rule.
- **Recommendation unchanged:** the map rule (section 28) needs no small-wing exception.

### S4c. A smarter feint, through the gap between disks: it still backfires

Section 31's feint flew through the weakest disk and helped the wing. This one aims for the **gap between disks** (a waypoint on the bisector of two disk axes farthest from every disk, just outside the disks), with the enemy deciding 0 or 3 s after the split forms; 3 directions, 48 locusts, 12 drones, seeds 26001–26160, ΔJ(10) for the wing:

| Enemy decision delay | Gap feint − none | Disk feint − none | Gap − disk |
|---|---|---|---|
| 0 s | −21.5 [−32.3, −10.7] | −28.3 [−38.4, −18.2] | +6.8 [−2.7, +16.4] |
| 3 s | −15.2 [−24.5, −6.0] | −24.7 [−33.2, −16.3] | **+9.5 [+1.7, +17.3]** |

- **Primary (the gap feint hurts the wing): not supported.** Pooled, it *helped* the wing: −18.4 [−25.5, −11.3], with 1.3 fewer drones lost.
- **It is a better feint than the disk feint** (it does about 10 points less good to the wing at a 3 s delay, and more damage to the pilot), but a detour still costs the attacker more time than it gains against a wing that re-aims every half second. To get inside this wing's loop, an attacker would have to change its plan without changing its route, or act faster than the drones can transit (about 7.6 s, section 31).

### S4d. Which decisions matter: the reactions to a new threat (H3 confirmed)

Every automation decision in a fight was held back 3 s in turn, each in its own re-run (`?criticality=3`; a 0 s hold reproduces the fight for every decision, now a check in `scripts/check.sh`). Late swarm, seeds 27001–27200, 200 fights, 571 decisions:

| Decision (from → to) | Count | ΔJ(10) when held 3 s |
|---|---|---|
| Defend → attack (the opening decision) | 200 | **−24.2 [−41.5, −6.9]** |
| Attack → screen (the swarm response) | 187 | +2.3 [−9.2, +13.8] |
| Screen → attack (after the swarm) | 90 | +2.0 [−3.0, +7.0] |
| Defend → screen | 26 | **+61.1 [+26.0, +96.2]** |
| Screen → defend | 22 | −0.8 [−7.7, +6.0] |
| Attack → form up | 17 | +0.6 [−0.6, +1.7] |
| Form up → defend (a new wave after a lull) | 16 | **+80.6 [+28.3, +132.9]** |
| Attack → defend | 13 | −11.1 [−25.7, +3.5] |

- **Primary (H3): confirmed.** Holding a move to the screen costs 19.3 points more than holding any other decision [+4.1, +34.5]. The cost of tempo is concentrated in a few decisions.
- **The most critical decisions are reactions to a new threat from a quiet state:** a new wave arriving after the wing has formed up (+81) and a swarm met from a defensive posture (+61). Ending a phase (screen → attack, attack → form up) is not time-critical at all.
- **The swarm response from attack** cost only +2.3 here, against +20.2 for the same 3 s delay in section 31's T1 on other seeds, about two standard errors apart. Pooled over both (384 fights), a 3 s delay of that decision costs **+11.5 [+3.6, +19.4]**: real, but smaller than T1 alone suggested.
- **Not pre-registered, a lead:** holding the opening decision (defend → attack against the raiders) by 3 s *improved* J(10) by 24 points. The automation may commit the drones to the raiders too early; worth a dedicated test.

## 33. Follow-ups: the opening decision, attackers that do not detour, and the tempo cost again

Pre-registered in `docs/PREREGISTRATION.md` (fifth 2026-11-29 batch) before any seed was run; `analysis/followups_s5.py`. J(10) = pilot damage + 10 · drones lost; negative differences favour the first-named arm. Only one of the three primaries held up, but each study answers the question that motivated it.

### S5a. Is the automation's opening attack premature? Not at 3 s; longer holds are a lead

New rule `openingHold` h: the adaptive automation's first decision, if it is an attack order, waits h s after it was first recommended; a screen order is never held. A 3 s hold is identical to section 32's hold of decision 1 (a new check in `scripts/check.sh`). Late-swarm engagement (8 drones, 4 raiders, 32 locusts 25 s in), fresh seeds 28001–28400, J(10) 140.3 with no hold:

| Hold h | ΔJ(10) vs no hold | Δ pilot damage | Δ drones lost | Pilots saved/lost |
|---|---|---|---|---|
| 1 s | +5.6 [−5.8, +17.1] | +5.6 | +0.01 | 62/70 |
| 2 s | +0.9 [−10.9, +12.6] | −0.9 | +0.17 | 65/69 |
| **3 s (primary)** | **−8.4 [−20.4, +3.5]** | −9.8 | +0.13 | 69/72 |
| 4 s | −16.0 [−27.3, −4.6] | −17.5 | +0.16 | 63/62 |
| 6 s | −28.0 [−40.1, −15.9] | −31.6 | +0.36 | 68/57 |
| 8 s | −26.6 [−38.9, −14.3] | −23.7 | −0.28 | 66/74 |

Generalisation, h = 3 s vs none (seeds 28401–28600):

| Engagement | ΔJ(10) | Δ pilot damage | Pilots saved/lost |
|---|---|---|---|
| G1 raiders only (6 raiders, no swarm) | **−23.6 [−33.0, −14.2]** | −21.5 | 2/1 |
| G2 the swarm from the start | −4.9 [−11.0, +1.3] | −4.1 | 0/0 |
| G3 three directions, 12 drones | +4.9 [−5.0, +14.8] | +6.0 | 2/6 |

- **Primary: not confirmed.** A 3 s hold gains 8 points with an interval that includes 0; section 32's −24.2 on other seeds was partly luck. By the pre-registered rule the default stays 0 (no hold).
- **Longer holds help in this fight:** the gain grows to about −28 at 6–8 s, all of it in pilot damage, with no change in pilot losses. That was a secondary dose–response, so it is a lead, not a result: a 6 s hold would need its own confirmation.
- **Against raiders alone a 3 s hold helps clearly** (−23.6). Against a swarm from the start it is neutral, and in the three-direction fight it leans the other way (+4.9, pilots 2 saved vs 6 lost). A fixed opening hold is therefore not a safe default; if it pays, it pays against raiders.
- **Why it helps is not yet known.** The gain is entirely in pilot damage, which suggests that drones held in the escort for the first seconds meet the raiders nearer the pilot; this was not measured.

### S5b. Attackers that do not detour: splitting early hurts the wing

Same engagement as section 32's S4c (3 directions, 48 locusts, 12 drones, threat-aware split), seeds 30001–30160. Two attacker changes without a detour: **attack the screen** (0 or 3 s after the split forms, the last group's locusts target the nearest drone instead of the pilot, on their existing route) and **split early** (at once, before the wing has seen it, every second locust of the last group re-routes via the bisector of its bearing and the nearest other group's, at 0.6 of its distance from the pilot):

| Attacker | ΔJ(10) vs none | Δ pilot damage | Δ drones lost | Pilots saved/lost |
|---|---|---|---|---|
| Attack the screen after 0 s | −10.3 [−19.4, −1.1] | −15.1 | +0.48 | 5/1 |
| Attack the screen after 3 s | +0.6 [−6.4, +7.5] | −1.7 | +0.23 | 1/1 |
| **Attack the screen, pooled (primary)** | **−4.8 [−10.6, +0.9]** | **−8.4** | **+0.35** | 6/2 |
| **Split early** | **+14.5 [+3.9, +25.1]** | **+13.9** | +0.06 | 4/5 |

- **Primary: not supported.** Attacking the screen kills a third of a drone more per fight but takes those locusts off the pilot, so J(10) is unchanged or slightly better for the wing. At this drone weight (λ = 10) the trade is a wash for the attacker.
- **Splitting early is the first enemy change that hurts the wing** (+14.5, all in pilot damage; the pre-registered secondary hypothesis held). The likely reason, not yet measured, is that unlike the feints it changes the plan at long range, before the wing has oriented on the group, so the detour is small relative to the remaining flight and the wing first sees a group that already comes from an unplanned bearing. In Boyd's terms it acts before the defender's observe phase rather than after its decide phase.

### S5c. The tempo cost of the swarm response depends on what the screen replaces

T1's engagement at τ = 0, the first screen order moved +3 s, fresh seeds 29001–29400 (392 fights with a screen; a 0 s shift reproduced all 392):

| | n | ΔJ(10), +3 s − 0 |
|---|---|---|
| **All fights (primary)** | 392 | **+5.3 [−3.1, +13.6]** |
| The screen replaced an attack | 338 | −0.4 [−9.2, +8.3] |
| The screen replaced defend | 54 | **+41.0 [+18.0, +64.0]** |

- **Primary: not confirmed** on J(10). But the delay is not free: it raises pilot damage (+11.3 [+2.5, +20.0]) and pilot losses (44 lost vs 17 saved, p = 0.0007), while saving drones (−0.60), so J(10) at λ = 10 hides a real cost to the pilot.
- **What the screen replaces decides the cost.** Delaying a screen that replaces an attack costs nothing; delaying one that replaces the defensive escort costs 41 points. This matches section 32 (+2.3 and +61.1) and explains why T1 and section 32 disagreed: the cost of tempo lies in the transition from the escort to the screen.
- **Pooled over the three seed sets** (T1, the first screen decisions of section 32, S5c; 786 fights), a 3 s delay of the first screen order costs **+10.2 [+4.4, +16.0]**, half of T1's +20.2.

## 34. Follow-ups: a longer opening hold (adopted), counters to the early split, and leaving the escort earlier

Pre-registered in `docs/PREREGISTRATION.md` (sixth batch, 2026-11-30) before any seed was run; `analysis/followups_s6.py`. J(10) = pilot damage + 10 · drones lost; negative differences favour the first-named arm. One primary was confirmed and changed the automation's default; the other two were not.

### S6a. A 6 s opening hold: confirmed and adopted

The rule: the automation's first decision, if it is an attack order, waits 6 s, but only while no locust is within the wing's track range (2500 m; `openingHoldMode` 1), so a fight that opens with a swarm in sight is untouched.

| Engagement | Seeds | ΔJ(10), hold 6 s − none | Δ pilot damage | Pilots saved/lost |
|---|---|---|---|---|
| **Late swarm (primary)** | 31001–31400 | **−27.7 [−39.6, −15.8]** | −29.9 | 77/69 |
| G1 raiders only | 31401–31600 | **−32.7 [−41.9, −23.5]** | −31.4 | 5/1 |
| G2 swarm from the start | 31401–31600 | 0 (200/200 fights identical) | 0 | 0/0 |
| G3 three directions | 31401–31600 | 0 (200/200 fights identical) | 0 | 0/0 |

- **Primary: confirmed**, with the size section 33's dose–response predicted (−28.0 there). Without the "no swarm in sight" condition (mode 0) the hold leaned the wrong way when a swarm was present from the start (+2.0 and +4.4, both intervals including 0), which is why the condition matters.
- **Adopted.** The pre-registered decision rule was met, so the adaptive automation now holds its opening attack 6 s by default, in the game and the Swarm Lab. Every section before this one ran without it; `set=openingHold:0` reproduces their outputs byte for byte (checked on the reference runs).
- **Why it helps:** in the late-swarm fight the pilot's damage from raiders fell from 35.9 to 7.3 per fight, which accounts for the whole gain. The drones kill fewer raiders early (1.71 vs 2.46 before 25 s; drones' share of raider kills 62% vs 73%), and the first raider dies 0.7 s later (median 6.5 s vs 5.8 s). Against raiders alone, the drones' kills happen farther from the pilot (median 812 m vs 574 m). The pattern fits drones that escort the pilot through the raiders' first pass instead of flying out to meet them and leaving the pilot exposed; the raiders' own tactics were not traced, so this is the likely reading rather than a demonstrated one.

### S6b. Counters to the early split: neither works, and the split itself is weaker than it looked

Section 33's early split (half of the last group re-routes at once via a bisector) against two counters, 3 directions, 12 drones, seeds 32001–32160:

| Wing | Early split − none, ΔJ(10) | Counter's own cost with no split |
|---|---|---|
| No counter (at most 3 axes) | +6.3 [−1.5, +14.2] | — |
| **Four axes (primary)** | +6.0 [−2.4, +14.4] | +1.8 [−1.7, +5.4] |
| Reserve of 2 drones 200 m out | −1.1 [−11.1, +8.8] | **+8.4 [+0.3, +16.5]** |

| Where the group splits (fraction of its distance) | 0.3 | 0.6 (section 33) | 0.8 |
|---|---|---|---|
| Early split − none, ΔJ(10) | **+15.1 [+5.9, +24.4]** | +6.3 [−1.5, +14.2] | +9.6 [−0.5, +19.7] |

- **Primary: not confirmed.** Allowing a fourth axis changes nothing (interaction −0.3 [−6.1, +5.4]), so the early split does not work by being merged into a neighbouring disk.
- **The reserve removes the split's cost** (interaction −7.5 [−19.1, +4.1], not significant) **but costs about as much on its own** (+8.4 without a split): two drones fewer in the screen.
- **The early split is weaker on these seeds:** +6.3 against section 33's +14.5 [+3.9, +25.1] for the same attack. Pooled over both seed sets (320 fights) it is about +10, a modest threat. With the split half's waypoint nearer the pilot (0.3 of its distance) it hurts most (+15.1); why was not traced.

### S6c. Leaving the escort earlier: the cost of being late is large, the gain from being early is small

| Engagement | Forward escort − none | Earlier trigger − none |
|---|---|---|
| **C1 swarm only, seeds 33001–33400 (primary)** | **−5.5 [−12.2, +1.1]** | −6.8 [−13.4, −0.1] |
| C2 late swarm with raiders, seeds 33401–33800 | +2.0 [−0.6, +4.6] | +0.4 [−2.5, +3.2] |
| C2, fights where the screen replaced defend (51) | +17.8 [−1.0, +36.7] | +6.7 [−14.5, +28.0] |

- **Primary: not confirmed.** Half the escort taking screen stations as soon as a swarm is in sight gains 5.5 points, with an interval including 0. Ordering the screen from defend at 2500 m instead of 1800 m gains 6.8, just significant (a secondary result).
- **The tempo cost is real and large in C1:** moving the first screen order 3 s later costs **+128.9 [+117.6, +140.3]** (87 pilots lost against 2 saved; 200 fights). Against a swarm alone, leaving the escort late is the costliest delay measured in the testbed.
- **But the counters attack a cost the wing does not pay.** The automation already screens in time; being earlier than that buys little, as section 31's T1 found (advancing the screen order gained nothing). In the late swarm with raiders the forward escort is out in only 57 of 400 fights and, where the screen replaced defend, leans harmful (+17.8, not significant).
- **In Boyd's terms:** tempo has a threshold. The loop must close before the threat's kinematics require it, and beyond that, speed has no value. The forward escort is a faster loop for a defender that is already fast enough.
- **Correction (section 36): the earlier-trigger arm is flawed.** `defendTriggerExtra` raises the trigger only while the order is defend. Once the wing screens, the trigger falls back to 1800 m, the automation returns to defend, and the cycle repeats until the swarm is inside 1800 m. The wing changed orders about 200 times per fight in C1 and 76 times in C2, against about 3 with no counter. The −6.8 measures this chattering, not an earlier screen. The forward-escort result and the +128.9 tempo cost stand.

## 35. Follow-ups: the opening hold in the game's own waves, how the early split hurts, and counters where the wing is late

Pre-registered in `docs/PREREGISTRATION.md` (seventh batch, 2026-11-30) before any seed was run; `analysis/followups_s7.py`. J(10) = pilot damage + 10 · drones lost; negative differences favour the first-named arm. None of the pre-registered primaries was confirmed; the first study changes how section 34's adoption should be read.

### S7a. The opening hold does not act in the game, and extending it to every wave hurts

A new devtest (`gameOpening`) runs the game's own combat scenario (`Waves.js`, normal difficulty, 8 drones, adaptive wing, ideal comms) with the player's ship flown by the Swarm Lab's AI pilot, from the start until wave 3 (the first swarm wave) is cleared, the pilot dies, or 300 s. Seeds 34001–34400:

| Wing | J(10) | Pilot lost | Wave 3 cleared | Holds per run |
|---|---|---|---|---|
| No hold | 78.9 | 8.5% | 52.2% | 0 |
| 6 s, mode 1 (section 34's default) | 78.9 | 8.5% | 52.2% | 0 |
| 6 s, mode 2 (also each attack after a form-up) | 94.2 | 8.8% | 44.0% | 2.0 |

- **The adopted default never acts in the game:** identical to no hold in 400 of 400 runs. The game starts with no hostile in sight, so the automation's first decision is form up, and the hold applies only to a first decision that is an attack. Section 34's gain holds where the fight's first decision is an attack, as in the Swarm Lab and the study protocols, not in the game's wave cycle. *Corrected in section 37: an earlier version said the lab's raiders open "in contact". In fact they start about 2.6 km away, as in the game.*
- **Primary: not confirmed, reversed.** Holding every attack that follows a form-up cost the wing +15.3 [+3.9, +26.7] (pilot damage +14.2, wave 3 cleared 8 points less often). By the pre-registered rule the default stays mode 1. In the game, raiders spawn 1.8–2.6 km away, so a hold mostly delays the drones' attack. Sections 36 and 37 trace why the hold helps in the lab but hurts here.
- **A lesson about transfer:** a rule confirmed in the lab's engagement geometry can be inert or harmful in the full scenario. Checking adopted rules in the game's own scenario is now part of the method (`?devtest=gameOpening`).

### S7b. How the early split hurts: a late, thinly covered half (descriptive)

Sections 33–34's early split (half of the last group re-routes at once via the bisector to its neighbour) traced group by group, with the re-routing half tagged as its own group. Seeds 30001–30160 and 32001–32160 (320 fights); split − none ΔJ(10) **+10.4 [+3.8, +17.0]**, all in pilot damage, which settles the effect's size across the two seed sets.

| Group (16 locusts each, 8 for the halves) | Pilot damage | Drones covering it while inbound | At arrival | Arrives (s) | Killed by drones |
|---|---|---|---|---|---|
| No split: last group (whole) | 17.6 | 6.1 | 8.7 | 19.4 | 8.7 |
| Split: half that stayed | 9.3 | 5.4 | 5.8 | 18.6 | 4.6 |
| Split: half that re-routed | **13.6** | **4.3** | 5.8 | **32.1** | **3.4** |

- **The re-routed half arrives 13 s after everything else**, from a bearing between two disks (87° off the first group's axis instead of 113°), with fewer screening drones on its bearing while inbound (4.3 against 5.4–6.1 for the others). Its 8 locusts do 13.6 points of damage, more per locust than any other group; only 3.4 of them fall to drones.
- **The last group's two halves together do 5.3 [+0.1, +10.6] more damage than the whole group did**, and the other two groups also do somewhat more (+1.9 and +3.5): the split draws drones away.
- **Interpretation:** the early split hurts mainly through timing. It turns one attack into two waves, and the second arrives after the screen has spent itself on the first, from a direction the disks do not face. This matches the staggered-attack results (sections 24–28), where late waves were the screen's weak point; a counter should treat the re-routed half as a new contact rather than add axes or reserves, which section 34 found useless.

### S7c. Counters where the wing is late: the forward escort cannot act, the earlier trigger helps a little

Section 34's swarm-only engagement made late by degraded comms (1.2 km, 0.6 s latency, 15% loss) and a 2 s re-tasking delay. Seeds 35001–35400. With no counter, J(10) 198.2 and the pilot lost in 60% of fights; the screen reached station in only 22 fights, and in each of them after the first locust arrived (median 4.9 s late).

| Counter − none | ΔJ(10) | Pilots saved/lost |
|---|---|---|
| **Forward escort (primary)** | **−0.0 [−0.2, +0.1]** | 0/0 |
| Earlier trigger (+700 m from defend) | −4.1 [−7.6, −0.6] | 75/49 (p = 0.024) |

- **Primary: not confirmed, and for a structural reason.** The forward escort was switched on in all 400 fights but moved no drone: it applies to drones executing defend, and with a 2 s re-tasking delay the wing's defend phase (about 2.3 s from detection to the screen order) ends before any drone has finished re-tasking from form up. A counter built on the current task cannot act when tasks lag.
- **The earlier trigger helps where the wing is late:** −4.1 points and 26 more pilots saved than lost, against −6.8 when the wing was on time (section 34). It acts on the order, not on the drones' current task, so it survives the delay. The gain is small next to the cost of lateness itself.
- **Correction (section 36): this arm is flawed and its small gain is misleading.** The defend-only trigger made the wing chatter between defend and screen: 157 order changes and 735 drone re-tasks per fight, against 3.4 and 27 with no counter. With a 2 s re-tasking delay, every switch restarted the drones' clocks. Section 36 applies the same earlier trigger at every order (dead-time compensation): the same 700 m gains −93.4.

## 36. Follow-ups: why the per-wave hold hurts in the game, a detector for the early split, and dead-time compensation for a late wing

Pre-registered in `docs/PREREGISTRATION.md` (eighth batch, 2026-11-30) before any seed was run; `analysis/followups_s8.py`. J(10) = pilot damage + 10 · drones lost; negative differences favour the first-named arm. The third study also exposes a flaw in an arm of sections 34 and 35.

### S8a. Why holding each wave's attack hurts in the game: it puts the drones behind the merge (descriptive)

Section 35's game harness, now with a per-second trace (`?devtest=gameOpening&trace=1`). Arms: no hold, and mode-2 holds of 2, 4 and 6 s, which hold every attack that follows a form-up. Seeds 34001–34400. Each run is identical to no hold until its first hold begins, at the start of wave 1 in all 400 seeds.

| Hold (mode 2) | J(10) | ΔJ(10) − none | Raider's approach during the hold | Runs with pilot damage in the 30 s after the first hold |
|---|---|---|---|---|
| None | 78.9 | — | — | 43 / 400 (same window) |
| 2 s | 92.6 | +13.6 [+2.7, +24.6] | 2057 → 1528 m | 283 / 400 |
| 4 s | 93.2 | +14.3 [+2.8, +25.8] | 2062 → 924 m | 284 / 400 |
| 6 s | 94.2 | +15.3 [+3.9, +26.7] | 2058 → 458 m | 278 / 400 |

- **P1 (raiders close at least 1 km during a hold): confirmed for 4 and 6 s**, not for 2 s (529 m).
- **P2 (drones kill raiders closer to the pilot): not confirmed.** The first raider kill after the hold starts falls closer (618 m with no hold, 517, 458, 451 m with the holds). Over the rest of the run, however, drones kill raiders farther out (median 673 m with no hold, 875 m with 6 s).
- **P3 (the excess accrues after the hold): confirmed.** The extra damage arrives 5–10 s after the hold begins, in the merge: +13.9 [+10.6, +17.2] in the 30 s after a 2 s hold, and nothing later (+0.2 [−10.7, +11.0]). Only the 6 s hold adds damage during the hold itself (+3.7).
- **P4 (cost rises with hold length): not confirmed.** The dose-response is flat: a 2 s hold costs as much as a 6 s one.
- **Mechanism:** the raiders' approach does not depend on the wing. In every arm the nearest raider passes the pilot about 8 s after the attack call: 2.1 km, 1.3 km at 3 s, 0.55 km at 6 s, and 0.17 km at 8 s. Without a hold the drones are in attack mode when the raiders arrive. Only 43 runs take pilot damage in that window, and drones kill 2.0 raiders in the first 10 s. With a hold the drones are still in formation, or only just turning, when the raiders reach gun range. Pilot damage then occurs in about 280 runs, the drones kill 1.1–1.8 raiders in the first 10 s, and their shots are withheld because the pilot is in the line of fire. This is five times as often after a 2 s hold (31 ticks in the first 12 s against 6). Any hold that ends after the raiders reach gun range at about 5 s costs the same, which explains the flat dose-response.
- **Why the lab differs (corrected in section 37):** this section first said that the lab's raiders start in contact. That is wrong: they start about 2.6 km from the pilot, much as in the game. Section 37 found two things:
  - raider number and skill do not explain the difference;
  - what the wing does during the hold explains part of it. In the lab the wing starts in defend and escorts the pilot while the hold runs; in the game it sits in form-up.

  A range-keyed hold, which the original explanation suggested, never acted in the game and lost the lab gain (section 37).

### S8b. A detector for the early split's late half: it fires, but its gain is not significant

The new-axis rule (`splitNewAxis` 45°): when the wing first splits, it remembers the bearing clusters present. A later cluster lying more than 45° from all of them, with its nearest locust still more than 1000 m out, counts as a new contact and gets its own disk. It runs with `maxAxes` 4. Early split (`feintMode` 3), 12 drones, seeds 36101–36420.

| Arm | J(10) | Rule fired | Re-routed half: pilot damage | Its locusts killed by drones |
|---|---|---|---|---|
| Default | 85.9 | — | 14.9 | 3.4 |
| 4 axes | 85.8 | — | 15.9 | 3.4 |
| New axis + 4 axes | 81.9 | 228 / 320 | 11.9 | 3.7 |

- **Primary: not confirmed.** New axis + 4 axes − default: **−4.1 [−9.8, +1.7]**, pilots saved/lost 4/0. Against 4 axes alone the pilot damage falls by 4.4 [−8.5, −0.2] (secondary). The re-routed half's damage drops by about 3 points.
- **No misfires:** with no feint, −1.1 [−3.6, +1.5] (the rule fired in 99 of 320 fights); against a 5 s staggered attack, −0.2 [−2.3, +1.8] (fired in 313 of 320). Both upper limits lie below the pre-registered +3. By the decision rule the detector stays off, because the primary failed.
- **The new-contact rule cannot see the early split, as predicted:** G = 0 and G = 4 gave identical results in 80 of 80 fights. The re-routed locusts are first seen with their group.
- **Two simpler detectors failed in development** (seeds 36901–36908, excluded). Both flagged more than half the locusts with no feint: a locust's bearing drift since first sight, and its heading off the pilot. Normal approaches lead the moving pilot by angles as large as the detour's, about 37°. Detecting a detour needs the group's geometry, not one locust's motion.

### S8c. Dead-time compensation for a late wing: a consistent earlier trigger halves the cost

Section 35's late wing: swarm only, degraded comms, re-tasking delay τ = 2 s. Dead-time compensation (`retaskLead` v) raises the swarm trigger from 1800 m to 1800 + v·τ m at every order. With no delay it does nothing by construction. Seeds 37001–37400.

| Lead speed v (trigger) | J(10) | Pilot lost | ΔJ(10) − none | Pilots saved/lost |
|---|---|---|---|---|
| 0 (1800 m) | 194.6 | 53.2% | — | — |
| 115 m/s (2030 m) | 144.6 | 25.5% | −50.0 [−56.9, −43.2] | 133/22 |
| **230 m/s (2260 m), primary** | **99.1** | **12.2%** | **−95.5 [−103.2, −87.8]** | **177/13** |
| 350 m/s (2500 m) | 101.2 | 13.8% | −93.4 [−101.2, −85.5] | 173/15 |

- **Primary: confirmed.** At the locusts' boost speed (230 m/s, as in section 15) compensation cuts the late wing's cost by half and its pilot losses by three quarters, for about half a drone more lost per fight. The gain saturates there: 350 m/s adds nothing.
- **It works by removing an order, not by speeding the drones.** With compensation the first swarm decision, at 25.35 s, is the screen itself. Without it the wing passes through defend: defend at detection, screen at 27.4 s. The screen order then reaches every drone at 26.6 s instead of 28.2 s, with the locusts arriving at 32 s. The screen still meets the pre-registered on-station criterion in under 10% of fights in every arm, so the gain comes from drones screening, even off station, 1.6 s sooner.
- **It exposes a flaw in sections 34 and 35.** The "earlier trigger" there (`defendTriggerExtra` 700) raised the trigger only while the order was defend. The automation screened at 2500 m and returned to defend once screening (trigger back to 1800 m), then screened again, until the swarm came inside 1800 m. That made 157 order changes and 735 re-tasks per fight in section 35, and about 200 order changes in section 34, against about 3 with no counter. A trigger with this asymmetry inverts hysteresis and makes the automation chatter. The same 700 m applied at every order gains −93.4, not −4.1.
- **Design lesson:** a counter to a slow loop must act on the order and be consistent across orders. Trigger thresholds that differ by order need hysteresis in the stable direction: harder to leave the screen than to enter it. Otherwise the automation switches orders faster than the drones can re-task. Section 15 found the cost of the opposite case, screening early with no delay: +18 to +23. The lead belongs only where there is a delay to make up for, which v·τ does by construction.

## 37. Follow-ups: what makes the hold help, a range-keyed hold, the new-axis detector replicated, dead-time compensation in the game, and a chatter audit

Pre-registered in `docs/PREREGISTRATION.md` (ninth batch and its addendum, 2026-11-30) before any of these seeds were run; `analysis/followups_s9.py`. J(10) = pilot damage + 10 · drones lost; negative differences favour the first-named arm. Two rules became defaults (S9b, S9c). Three were not adopted (S9a, S9e, S9f).

**A correction found while planning.** Sections 35 and 36 explained the opening hold's lab gain by the raiders "starting in contact" in the Swarm Lab. They do not: the lab places the pilot at z = 800 m and the raiders about 1.8 km beyond, roughly 2.6 km apart, which is comparable to the game's 1.8–2.6 km. Both sections now carry a correction.

### S9a. Neither force ratio nor skill explains the lab–game difference, and a range-keyed hold fails

**Part 1 (Swarm Lab, raiders only, 8 drones, seeds 39001–39200 per cell).** The game's wave 1 has 3 raiders at skill 0.37; the lab uses 4–6 at 0.6.

| Raiders, skill | No-hold J(10) | Hold 6 s − none |
|---|---|---|
| 3, 0.37 (as the game's wave 1) | 29.6 | −22.1 [−28.0, −16.2] |
| 3, 0.6 | 37.0 | −25.7 [−32.9, −18.5] |
| 6, 0.37 | 56.0 | −35.9 [−44.0, −27.8] |
| 6, 0.6 | 68.9 | −40.7 [−50.4, −31.0] |

- **The prediction failed.** The hold helps in every cell, including the one that matches the game's wave 1. It helps more against more raiders (main effect −14.4 [−22.3, −6.6]), and skill hardly matters (−4.2 [−12.1, +3.6]; interaction −1.2).

**Part 2: the range-keyed hold** (`openingHoldMode` 3: as mode 2, but only while a raider lies within 1000 m).

- **Game (seeds 42001–42400):** identical to mode 1 and to no hold in 400 of 400 runs, with no hold ever starting. When the attack is recommended at a wave's start, the raiders are still far out. **Primary: not confirmed** (ΔJ = 0).
- **Swarm Lab (seeds 42401–42600):** mode 3 − mode 1 **+32.3** [+14.7, +49.8] in the late swarm and **+35.1** [+26.0, +44.2] against raiders only. Mode 3 removes the lab gain, because the lab gain comes from holding while the raiders approach from 2.6 km. The decision rule keeps mode 1.

### S9e (addendum). The wing's posture during the hold explains part of the difference

At the lab's first decision the wing is in defend, its starting order, so it escorts the pilot while the hold runs. In the game a per-wave hold (mode 2) follows a form-up, so the wing sits in formation. Mode 4 times the hold as mode 2 but orders defend while the hold runs. Game seeds 43001–43400:

| Arm | J(10) | Pilot lost | Wave 3 cleared |
|---|---|---|---|
| No hold | 71.9 | 9.5% | 55.2% |
| 6 s, mode 2 (form-up during the hold) | 93.6 | 9.2% | 47.2% |
| 6 s, mode 4 (escort during the hold) | 80.6 | 7.8% | 53.5% |

- **Escorting removes most of the harm:** mode 4 − mode 2 **−13.0** [−24.9, −1.1]. This replicates the per-wave hold's cost (mode 2 − none +21.7 [+10.2, +33.3]; +15.3 in section 35).
- **But it does not make the hold pay in the game. Primary not confirmed:** mode 4 − no hold +8.8 [−2.2, +19.7]. In the lab, mode 4 is identical to mode 1 (200 of 200 in both checks), as expected. The default stays mode 1.
- **Interpretation:** what the wing does while it waits matters as much as the wait itself. A wing in formation trails the merge (section 36). An escorting wing meets it near the pilot and recovers most of the loss, but in the game's waves attacking at once remains at least as good. The rest of the lab–game difference is not raider number or skill (S9a) and was not traced. The candidates are how the fight begins: the lab starts with the wing in defend and the pilot flying at 60 m/s toward the raiders, while the game's waves begin after a lull, with the pilot manoeuvring.

### S9b. The new-axis detector replicates and is adopted

Section 36's detector (a bearing cluster more than 45° from every cluster present at the first split, nearest locust beyond 1000 m, with 4 axes) against the early split on fresh seeds 38001–38960.

- **Primary: confirmed.** ΔJ(10) **−4.6 [−7.7, −1.5]** (960 fights; pilot damage −5.8 [−8.8, −2.8]). The rule fired in 705 of 960 fights. Pooled with section 36 (1,280 fights): −4.5 [−7.2, −1.8].
- **No misfires:** no feint −1.3 [−4.4, +1.8]; staggered 5 s +0.1 [−1.7, +1.9]. Both upper limits lie below +3.
- **Adopted by the decision rule:**
  - `Squad.splitThreat.newAxis` = 45, and the split allows 4 bearing clusters (`Squad.axesCap`) for the threat-aware and value rules; the proportional split keeps 3.
  - Swarm Lab `set=splitNewAxis:0,maxAxes:3` reproduces earlier results exactly (checked against the saved outputs; only the spectate links differ). Add `splitNewAxis:0` only to designs that already use a split: on its own it turns the threat-aware split on, and without a split the detector has no effect anyway.
  - The game's split screen is off by default, so the normal game is unchanged. The revealed drone-value protocol's value rule now uses the detector.

### S9c. Dead-time compensation works in the game's own waves and is adopted

The game's combat scenario (`?devtest=gameOpening`) with degraded comms and τ = 2 s, from the start to wave 3 (the first swarm wave), default hold. Seeds 40001–40400.

| Lead speed | J(10) | Pilot lost | Wave 3 cleared |
|---|---|---|---|
| 0 | 130.0 | 16.8% | 40.2% |
| 230 m/s | 112.4 | 12.2% | 46.0% |

- **Primary: confirmed.** ΔJ(10) **−17.6 [−23.7, −11.5]**, pilots saved/lost 22/4 (p = 0.0005). The gain is smaller than in the lab's swarm-only fight (−95.5, section 36) because the game's waves are mostly raiders, where the swarm trigger does not act.
- **Adopted by the decision rule:** `CONFIG.retask.leadSpeed` = 230 m/s. It moves the trigger by 230 m/s × τ and so acts only when a re-tasking delay is set. Re-tasking delays are off by default, so default runs are unchanged. `set=retaskLead:0` reproduces earlier results with a delay.

### S9d. Chatter audit: the swarm trigger chatters against three-direction attacks

Decision logs (`?mech=1`) under default settings, seeds 41001–41200. A flip-flop is a decision a → b followed by b → a within 5 s; a fight chatters if it has three or more flip-flops.

| Scenario | Decisions per fight | Flip-flops per fight | Chattering fights | Main transition |
|---|---|---|---|---|
| Late swarm | 2.8 | 0.04 | 0.0% | attack ↔ screen |
| Swarm only | 3.9 | 0.12 | 1.5% | defend ↔ screen |
| Raiders only | 1.0 | 0 | 0% | — |
| **Three axes, 2 raiders** | 3.8 | 0.34 | **5.5%** | attack ↔ screen |
| **Three axes staggered 5 s** | 5.6 | 2.11 | **11.5%** | attack ↔ screen |
| Late swarm, degraded comms | 2.7 | 0.11 | 1.5% | attack ↔ screen |
| Late swarm, 2 s tracks | 3.6 | 0.15 | 1.5% | attack ↔ screen |
| Degraded, τ 2 s, lead 230 | 2.6 | 0.03 | 0.5% | attack ↔ screen |
| Game waves (three sets, 2,000 runs) | 7.3–7.7 | 0.6–0.7 | 0–0.5% | attack ↔ form up |

- **The swarm trigger is the chattering threshold.** The wing screens while 4 or more locusts lie within the trigger range and attacks the raiders otherwise. When a group's count hovers around 4 near the trigger range, or one staggered wave is spent before the next arrives, the wing switches back and forth.
- **Dead-time compensation does not chatter:** its lead applies at every order.
- **In the game,** attack ↔ form-up flip-flops are frequent, but mostly single: raiders leave the picture between waves or after a kill.

### S9f (addendum). Hysteresis removes the chatter, but its cost is not bounded tightly enough to adopt

Rule (`swarmExit` H = 300 m): while screening, the wing keeps screening as long as any locust lies within trigger + 300 m. Seeds 44001–44200.

| Scenario | Chattering fights, H 0 → 300 | ΔJ(10) H 300 − H 0 |
|---|---|---|
| Three axes | 6.0% → 0% | +0.8 [−0.8, +2.5] |
| Three axes staggered | 7.0% → 0% | −0.3 [−7.7, +7.0] |
| Late swarm | 1.5% → 0% | −1.9 [−4.7, +1.0] |
| Swarm only | 3.0% → 0% | −0.1 [−0.7, +0.5] |

- **Hysteresis removes chatter everywhere,** and decisions per fight fall by about a quarter. No scenario shows a measurable cost.
- **Primary (non-inferiority, pooled three-axis): not met.** ΔJ(10) +0.2 [−3.5, +4.0]; the upper limit exceeds the +3 margin because the staggered scenario's outcomes are heavy-tailed. By the decision rule H stays 0.
- **Interpretation:** the fix works mechanically and shows no harm, but 400 fights cannot bound its cost within 3 points. A larger non-inferiority test, about 1,000 fights in the staggered scenario, would settle it. Chatter costs the automation orders and radio traffic rather than measurable outcomes here. With slower re-tasking it would cost more (section 36).

## 38. Follow-ups: how the fight begins, and swarm-trigger hysteresis at scale

Pre-registered in `docs/PREREGISTRATION.md` (tenth batch, 2026-11-30) before any of these seeds were run; `analysis/followups_s10.py`. J(10) = pilot damage + 10 · drones lost; negative differences favour the first-named arm. Both primaries were confirmed; hysteresis became a default.

### S10a. How the fight begins explains the rest of the lab–game difference

New Swarm Lab options:
- `startOrder` 1 starts the adaptive wing in form-up instead of defend.
- `raiderDelay` d spawns the raiders d s in, at the same offset from the pilot, with the same random draws.

With a 3 s delay the lab follows the game's sequence: form up first, then attack when the raiders appear.

The design is raiders only: 8 drones against 3 raiders at skill 0.37 (the game's wave 1). Seeds 46001–46400 in every cell. The table gives each 6 s hold's effect against no hold (ΔJ(10)):

| Start, raider arrival | No-hold J(10) | Hold in formation (mode 2) | Hold escorting (mode 4) |
|---|---|---|---|
| Defend, at the start (the lab's default) | 33.0 | **−21.9** [−26.9, −17.0] | −21.9 (identical: the wing already escorts) |
| Form up, at the start | 33.0 | **+6.3** [+0.0, +12.6] | **−21.8** [−26.9, −16.8] |
| Defend, 3 s in (forms up first) | 7.0 | +12.0 [+8.8, +15.1] | −1.5 [−3.6, +0.5] |
| Form up, 3 s in (the game's sequence) | 6.0 | **+13.2** [+10.2, +16.1] | −0.3 [−2.1, +1.4] |

- **Primary: confirmed.** Starting in form-up makes the hold worse by **+14.7 [+10.2, +19.3]**, pooled over raider arrival. With raiders present from the start, the wing's posture during the hold turns a 22-point gain into a 6-point loss, and ordering an escort restores the full gain.
- **The opening decides whether a hold can help at all.** When the raiders appear after the wing has formed up, the fight is cheap with no hold (J(10) 6–7, against 33 when they are present from the start). The escort hold then has nothing to win (−1.5, −0.3), and a hold in formation still costs 12–13. The raider-delay main effect on the hold is +20.4 [+15.8, +24.9], and the interaction with start order is −27.0 [−36.1, −17.9].
- **This matches the game:** a formation hold hurts (sections 35–37) and an escort hold is about even (+8.8 [−2.2, +19.7], section 37).
- **Account of sections 34–37:** the 6 s hold repairs an expensive opening that exists only when raiders are present at the moment the wing first acts. The game's waves never open that way. Why that opening is so costly without a hold (J(10) 33 against 6–7) was not traced. The leading candidate is where the drones begin relative to the pilot when the raiders are already inbound.

### S10b. Swarm-trigger hysteresis at scale: non-inferior, adopted

As section 37's S9f (`swarmExit` H = 300 m against 0) on fresh seeds. The three-axis scenarios used 1,000 fights each (47001–48000); the late swarm and swarm only used 400 each (47001–47400).

| Scenario | Chattering fights, H 0 → 300 | Decisions per fight | ΔJ(10) H 300 − H 0 |
|---|---|---|---|
| Three axes | 3.0% → 0% | 3.6 → 2.7 | −0.3 [−1.1, +0.5] |
| Three axes staggered | 9.5% → 0% | 5.5 → 3.9 | −2.9 [−6.5, +0.8] |
| Late swarm | 0.5% → 0% | 2.9 → 2.5 | +0.3 [−0.9, +1.5] |
| Swarm only | 2.0% → 0% | 3.9 → 3.0 | −0.0 [−0.5, +0.4] |

- **Primary (non-inferiority): met.** Pooled over the two three-axis scenarios, ΔJ(10) is **−1.6 [−3.4, +0.3]** (2,000 fights); the upper limit lies below +3. Pooled with section 37: −1.3 [−3.0, +0.4] (2,400 fights). Drone losses fall slightly (−0.07 [−0.15, −0.00]).
- **Adopted by the decision rule:** `Squad.swarmExit` = 300 m. Once screening, the wing keeps screening while any locust lies within the trigger range + 300 m. Swarm Lab `set=swarmExit:0` reproduces earlier results.
- **Remaining flip-flops in the staggered scenario** (1.1 per fight, none chattering) are real gaps between waves that last longer than the hysteresis covers.
- **Game check (after adoption, descriptive; seeds 48001–48400, to wave 3 or 300 s, 6 s mode-1 hold):** H 300 − H 0 ΔJ(10) +0.9 [−0.1, +1.9]. Pilot losses were unchanged (10.5% against 10.7%), and no run chattered with either setting (flip-flops 0.67 against 0.65 per run). The first swarm wave was cleared within 300 s slightly less often (52.2% against 56.5%), consistent with the wing screening longer before returning to the raiders. The game check was not part of the pre-registered decision rule.

## 39. Replication: the experiments rerun on version 0.0.4

Sections 1–38 report the experiments as they were first run. From 2026-12-21 to 2026-12-26 all of them were run again on version 0.0.4 (commit 42f8d0a) on one machine (Intel i9-10940X): 2,882 lab jobs, none failed. This section reports how each result came out the second time. The original numbers above are unchanged.

**What kind of replication this is.**
- The designs, seed numbers and analysis scripts are the originals'. The simulation now draws its random numbers from NumPy, so the same seed plays a different battle: the reruns are fresh draws from the same experiments.
- Settings chosen on training seeds (timing rules, grace period, late-release limit) were carried over as first chosen, and each batch ran with the defaults in force when it was first run.
- It was not pre-registered separately; the original primary tests are applied unchanged.
- The code is not the code of the original runs. Later features are switched off, but for any single result a change in behaviour, as opposed to chance, cannot be ruled out. Sections 1, 4 and 5 are the clearest case: the code changed on the morning they were first run.

**Overall.** Condition by condition the new data match the old: of 41,486 tests comparing a condition's rates, means and paired effects, 4.5 % had p < 0.05, about what chance gives, and the Benjamini–Hochberg procedure over all of them flagged none. Conclusions drawn from those conditions did not all come out the same way. Many that changed had rested on a single comparison, but that did not always mean a marginal one: several had met a pre-registered hypothesis (rows 31, 34, 37 and 41), and one had p < 0.001 (row 17). Treat any one significant comparison in this report that was not replicated as provisional.

**Verdicts.** *Replicated*: the conclusion holds. *Weaker*: same direction, but smaller, no longer significant, or true only in part. *Not replicated*: the data no longer support it. Numbers are the rerun's; intervals are 95 % unless stated. J(10) = pilot damage + 10 · drones lost, and negative differences favour the first-named arm.

| # | § | The rerun | Verdict |
|---|---|---|---|
| 1 | 1 | Attack − Defend: time −32 s [−60, −4], pilot damage +11 [+4, +19]. Defend won 31 % (first run 81 %) | Replicated in direction; not a like-for-like rerun |
| 2 | 2 | Pilot lost 70 % defending, 10 % screening (McNemar p < 0.001) | Replicated |
| 3 | 3 | Flak: wins 5 → 60 % defending, 15 → 100 % adaptive; adaptive pilot losses 55 → 0 % | Replicated |
| 4 | 4 | Adaptive − manual damage −50 [−91, −8]; consent − manual −17 [−36, +2]; slow operator, veto − consent +6 [−11, +23] | Weaker: more automation still protects more, but the veto advantage did not appear |
| 5 | 5 | Sweeps still show no consistent radio effect | Replicated |
| 6 | 6 | A bug since fixed; it cannot be rerun | Not rerun |
| 7 | 7 | Screen at 500 m − 220 m: damage −103 [−126, −81]; harder scenario pilot lost 78 → 2 % | Replicated |
| 8 | 8 | No contraction time or range gave a reliable benefit | Replicated |
| 9 | 9 | Three directions − one: damage +49 [+31, +67] (12 drones) and +93 [+59, +127] (8 drones) | Replicated |
| 10 | 9 | Split − single, three directions: damage −37, −28, −32 (intervals exclude 0) and −11 [−27, +5]; more drones lost | Replicated (3 of 4 scenarios; first run 4 of 4) |
| 11 | 10 | Fights with a drone hitting the pilot 28–35 % → 0 %. Pilot damage rose in one scenario (defending against a swarm, +27 [+10, +44]) | Replicated, with a cost in one scenario that the first run did not show |
| 12 | 10 | 100 m bubble − 40 m: pilot lost 22 % vs 0 % (p = 0.004), damage +58 [+41, +76] | Replicated |
| 13 | 11 | Gate of 4 − single, pooled: pilots saved/lost 11/5 (p = 0.21) | Replicated (the first run called it marginal; section 27 confirms the gate) |
| 14 | 12 | Threat-aware − single: damage −26 to −33, 4 of 4 intervals exclude 0. The filters' extra damage against staggered waves and decoys was +2 [−14, +18] and +6 [−11, +22] | Threat-aware replicated; the filters' cost (+31, +17) not replicated |
| 15 | 13 | Break-even λ, urgency → threat-aware 1.8 [−4.7, 8.5] and 9.1 [−1.1, 21.9] on the two seed sets; threat-aware → single 30 [19, 48] and 44 [31, 65]. Per-group rule − threat-aware at λ = 20 and 40: ΔJ +18 and +24, intervals above 0 | Weaker: the order of the three policies holds, the break-even values (6.5 and 21) do not |
| 16 | 14 | The recovery simulation uses the design's stored damage and drone values, so it was not repeated. Freshly measured values at those attacks differ from the stored ones | Not rerun |
| 17 | 15 | τ = 2 s: pilot lost 23 → 26 %, ΔJ −10 [−35, +14]; second seed set 24 → 16 %. Earlier screening still helps: 26 → 16 % at 230 m/s (p = 0.017), though 345 m/s did better | Delay cost **not replicated**; the lead replicated |
| 18 | 15 | Erratic operator +6.5 J [+2.5, +10.6] per 10 s of hold. Purposeful operators, pilot lost only with a 2.5 s hold 53 times, only with 20 s 24 times (p = 0.001). "Cover me" held 2.5 s now helps (−21) instead of harming | Replicated; the account of why short holds hurt "cover me" is not |
| 19 | 16 | Adaptive − fixed hold it started from: −0.4 [−1.3, +0.6] (20 s), −0.8 [−2.3, +0.6] (2.5 s) | Replicated |
| 20 | 17 | The policy chosen from 80 engagements is still no better than ignoring the operators. Per-override sums miss whole-policy runs by up to 29 J for the erratic operator. The seed sets no longer disagree (Q p = 0.47) | Transfer failure replicated; additivity and the seed conflict not |
| 21 | 18 | 31 blocks: Q = 37.1 on 30 df (p = 0.18); ΔJ −5.1 [−9.3, −0.9]. Low and high seeds differ (p = 0.012), which seed handling cannot cause | Replicated |
| 22 | 19 | Policy-level record: slope 1.22, r = 0.96, chosen J 133.8 vs hindsight 133.4 and default 143.3. Per-override record: slope 0.97, r = 0.85, J 135.5, still picking the wrong arm for the erratic operator. Panicky, τ = 2 s: pilot lost 25 → 14.5 % when held 20 s (p < 0.001) | Replicated, though one-at-a-time scoring lags far less |
| 23 | 20 | Open- vs closed-loop r = 0.74, intercept −11; per-person choices beat the default. At τ = 2 s the uncorrected open-loop record is no better than the default. The bias-corrected figure was not recomputed | Weaker |
| 24 | 21 | Overlap filter −0.81 drones, horizon −0.18, size −0.06 (no effect). Fresh seeds, timing only − urgency: −0.72 drones, ΔJ(10) −2.7 [−7.4, +2.1]. 2 s window at λ = 30, against the selector: +0.7 [−6.1, +7.6] | Drone saving replicated; the J(10) gain weaker |
| 25 | 22 | Threshold ∝ locusts^0.68; one 4-drone step adds 61–81 win points; losses ∝ locusts^0.86 · drones^−0.34 | Replicated |
| 26 | 23 | Late release − timing only ΔJ(10) −2.4 [−4.4, −0.3] (staggered −2.3 [−4.8, +0.2]); timing − urgency, staggered damage +3.6 [−1.1, +8.3] (+6.4 [+2.4, +10.4] on section 24's seeds) | **Not replicated**: late release now helps slightly, and the weak spot is smaller |
| 27 | 24 | New contact, staggered ΔJ(10) −3.2 [−7.2, +0.7], second set −3.4 [−7.4, +0.5]; damage −6.3 [−10.3, −2.4]; identical when waves arrive together | Weaker: less damage, J(10) not significant |
| 28 | 25 | Game range, staggered ΔJ(10) −3.6 [−5.8, −1.3]; no harm together; detection-range interaction +0.2 [−4.8, +5.3]. Beyond the game's range +0.7 and +1.2 | Primary replicated; the gain beyond the game's range not |
| 29 | 26 | 24 drones vs 48 locusts, three directions: pilot lost 5 % single, 0 % split. Scaling exponents 0.68, 0.68, 0.68, 0.62 | Floor and split benefit replicated; worse scaling against a single screen **not replicated** |
| 30 | 27 | Gate 4: pilots saved/lost 94/18, ΔJ(10) −8.0 [−12.9, −3.1] | Replicated |
| 31 | 28 | P1, map − threat-aware (two directions) −1.6 [−5.1, +1.9]; P2, map − gate 4 −10.9 [−14.0, −7.8] | P1 **not replicated**; P2 replicated |
| 32 | 29 | The rule now gains at 1.8 km too (−3.9 [−7.8, −0.1]) | Replicated: there was no real gap |
| 33 | 30 | E10's break-even 13 on the design seeds, 19 [8, 34] fresh. New-wave switching −8.7 [−13.7, −3.8]; erratic +0.2 | Design point replicated; switching now helps (newly significant) |
| 34 | 31 | Asymmetry A = +6.8 [−11.9, +25.4]; +4 s delay +9.8 [−1.3, +20.9]. With 2 s re-tasking, delays of 2–4 s still cost about 12–14 | **Not replicated** without re-tasking delay |
| 35 | 31 | 2 s tracks: split −30.5 and new contact −12.5 survive; screen vs defend −8.5 [−20.6, +3.6], not significant even on true positions | Two of three replicated |
| 36 | 31 | Feint − none ΔJ(10) −9.9 [−14.0, −5.7]; commitment interaction −8.3 [−13.7, −2.9] | Replicated: the feint backfires, by less |
| 37 | 32 | Move-to-screen minus other decisions −0.6 [−16.9, +15.6]; a new wave after a lull +77 [+26, +127] | H3 **not replicated** |
| 38 | 32 | Gap feint − none −12.3 [−19.6, −5.1] | Replicated |
| 39 | 32 | Threat-aware − map rule, 8 drones +0.8 [−2.7, +4.3]. E9's break-even is 20 (first run 28), inside the window it missed | Replicated; the E9 result is not stable |
| 40 | 33 | 3 s hold −5.7 [−18.0, +6.6]; 6 s −20.3 [−32.4, −8.2]; raiders only −8.1 [−19.1, +2.9]; three directions +14.3 [+3.6, +25.1] | Replicated; the 3 s gain against raiders alone not |
| 41 | 33 | Split early − none +2.5 [−8.1, +13.0]. Attacking the screen −11.1 [−17.5, −4.7] | **Not replicated**: the early split does not clearly hurt; attacking the screen now helps the wing |
| 42 | 33 | 3 s delay +17.0 [+8.3, +25.6]; from defend +34, from attack +14 [+5, +23]; pooled over three sets +9.5 [+3.4, +15.7] | Pooled cost replicated; "costs nothing when it replaces an attack" **not replicated** |
| 43 | 34 | 6 s hold −31.6 [−43.4, −19.9]; raiders only −34.1 | Replicated |
| 44 | 34 | Four axes interaction +1.3; reserve's own cost +2.4 [−5.8, +10.7]; split nearer the pilot +12.4, farther +19.5 | Primary replicated; the dependence on distance not |
| 45 | 34 | Leaving the escort 3 s late +140 [+130, +149]; forward escort −2.6 [−9.2, +4.0] | Replicated |
| 46 | 35 | Mode 1 identical to no hold in 400/400; mode 2 − mode 1 +27.3 [+15.6, +39.1] | Replicated |
| 47 | 35 | The re-routed half still arrives last and does the most damage per locust; split − none +5.3 [−2.0, +12.6] | Weaker |
| 48 | 35 | Forward escort +0.1 [−0.1, +0.2] | Replicated |
| 49 | 36 | Holds of 2, 4, 6 s cost +16, +22, +27; raiders close 0.5, 1.1, 1.6 km during them | Replicated, but the cost now tends to rise with hold length |
| 50 | 36 | New-axis detector −4.7 [−8.9, −0.4] | Newly significant (but see row 55) |
| 51 | 36 | Dead-time compensation at 230 m/s −100 [−108, −93] | Replicated |
| 52 | 37 | Hold 6 s helps in all four cells: −23 to −37 | Replicated |
| 53 | 37 | Range-keyed hold never acts in the game; lab cost +17 and +28 | Replicated |
| 54 | 37 | Mode 4 − mode 2 −20.7 [−32.6, −8.9]; mode 4 − none −1.2 [−12.6, +10.1] | Replicated |
| 55 | 37 | New-axis replication −2.5 [−5.5, +0.6]; pooled with section 36 −3.0 [−5.6, −0.5] | **Not replicated** alone; the pooled gain stays significant |
| 56 | 37 | Compensation in the game −15.2 [−21.0, −9.3] | Replicated |
| 57 | 37 | Chattering in 5 % and 14 % of three-direction fights, none with hysteresis; margin not met | Replicated |
| 58 | 38 | Primary +9.5 [+5.1, +13.9]. Starting in formation with raiders present, a formation hold is now neutral (−0.9) rather than harmful | Replicated |
| 59 | 38 | Hysteresis −2.0 [−3.9, −0.1]; chattering removed | Replicated |

**What this changes.**
- **Do not rely on** the cost of a re-tasking delay (row 17), the value of deciding early without one (34), the screen's advantage over defending under noisy tracks (35), the criticality of move-to-screen decisions (37), or the early split as an attack that hurts (41).
- **Still standing:** screens and flak protect the pilot (2, 3, 7), attacks from several directions hurt and splitting helps (9, 10, 14, 29, 30), the safety layer stops collisions (11, 12), the wing-size threshold (25), and the defaults adopted on test results: the 6 s opening hold (43), dead-time compensation (51, 56) and swarm-trigger hysteresis (59).
- **The new-axis detector,** adopted as a default in section 37, rests on weaker evidence than it did: one of its two tests passes on each run, and only the pooled estimate holds both times.

The rerun's data, the original data and the reports of both are archived together. The same comparison for any batch can be made from a fresh clone with `scripts/reproduce.py run` (lab/queries/README.md).

## Other observations

- **Crewed–uncrewed asymmetry.** Drones (20 g, 3.5 m radius) are rarely lost to raiders (≤ 0.4 per engagement) and score about 90% of raider kills, while the human pilot is limited to 9 g and can black out.
- **AI pilots respect human G limits.** A G-aware stick limiter cut AI-pilot blackouts from about 32 per 180 s to about 0.

## Limitations

- Space flight has no aerodynamics, so turn performance is set by thruster limits rather than lift. The physiology model is first order.
- The adaptive policy is hand-written, not learned or optimized.
- Orders are low-bandwidth and change rarely, which may hide radio effects.
- All results use an AI proxy for the human and must be validated with human participants in study mode.
- Results are deterministic per browser engine; floating-point behavior may differ across engines, so studies should record the browser version.

## Next experiments

1. **Human trust study:** run a protocol with adaptive autonomy with 8–12 participants. Score their wing orders from the replays (`scripts/counterfactuals.py`, `analysis/human_trust.py`), estimate the human open-loop bias by having some trials flown again with the orders disabled, and test whether a per-person hold chosen from early trials improves later ones.
2. **Run the revealed drone-value study** with 8–12 participants: compare stated and revealed λ (does what people say match what they choose?), check whether choices drift toward their own experience, and add mid-fight policy switching.
3. **The opening hold (sections 34–38):** it repairs an expensive opening (raiders inbound when the wing first acts), provided the wing escorts during the hold, and the game's waves never open that way. Trace why that opening is expensive. A revealed drone-value design point in the λ 12.75–20.75 gap would need several hundred seeds per policy, or a different instrument (section 32).
4. **Boyd Cycle follow-ups (sections 31–38):** the new-axis detector, dead-time compensation and swarm-trigger hysteresis are now defaults. The human-side hypotheses (H7–H9) are an avenue for future investigation with participants.
5. **Human pilot study:** 8–12 participants on the built-in 2×2 (autonomy × comms) protocol, with survival and damage as primary outcomes and commands per minute and NASA-TLX as secondary.
6. **Human studies need participants:** items 1, 2 and 5 are ready to run (protocols, replays and analysis scripts are built and tested) and are waiting for 8–12 participants each; a university human-factors partner could supply participants and ethics review.
