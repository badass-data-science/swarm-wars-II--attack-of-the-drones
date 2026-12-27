# Research notes: Swarm Wars II as a human–swarm interaction testbed

These are working notes toward a white paper. They document the models,
methodology, validation evidence and preliminary results. Equations reflect the
code as of this commit; file references point to the implementation.

## 0. Key findings so far (simulation; AI proxy for the human)

All results use paired seeds with common random numbers. Details are in §4.

1. **Speed vs protection.** Against a few crewed raiders, focus fire (Attack)
   ends fights about 68 s sooner than zone defense, but the human takes about
   14 more damage. Both CIs exclude zero.
2. **Interposition saves the human.** Against kamikaze swarms, a screen on the
   threat axis raised leader survival from 30% to 95% (McNemar p < 0.001) by
   spending drones as a shield. Without point defense it rarely destroyed the
   swarm.
3. **Weapon–threat match dominates tactics.** Proximity-fused flak raised the
   drones' share of swarm kills from about 10% to about 70%, and wins from
   10–25% to 80–95%. That effect is larger than any choice of order or
   automation level.
4. **More automation, more protection; veto beats consent when the operator
   is slow.** Damage to the leader fell monotonically from manual to
   consent/veto to adaptive. With 12 s operator latency, consent decays to the
   manual baseline while veto retains part of the benefit (not yet
   significant).
5. **C2 degradation barely mattered in these scenarios.** Orders change about
   3 times per engagement, so up to 3 s latency, 75% loss or 300 m range had
   no detectable effect once common random numbers removed an RNG artifact.
   Richer tasking may change this.
6. **Methodological lesson.** A shared RNG stream produced a spurious
   "comms effect" (90% vs 50%). Per-agent keyed streams (CRN) are essential
   for valid paired comparisons in agent-based simulation.
7. **Screen placement is a dynamics problem.** For a reactively deployed
   screen, moving the slot from 220 to 500 m cut pilot damage from 114 to 2
   (Δ −113 [−133, −93], n = 40) because the defense starts deeper. A
   pre-deployed screen prefers 220 m (wider angular coverage). A two-stage
   deploy-long-then-contract schedule gave no robust benefit.
8. **Multi-axis attacks: splitting the screen trades kills for protection,
   and the trade depends on drones per disk.** Swarms arriving from three
   directions raised pilot damage by 45–80 against a single screen. A split
   screen (one disk per threat cluster) cut that damage in all four 3-axis
   tests (Δ −22 to −43, each CI excluding zero), but each disk got a
   proportional share of the wing, so kills fell. With about 2.7 drones per
   disk the split lowered wins (30% → 10%); with 6 per disk the win cost
   vanished (65% → 75%). This is consistent with Lanchester-style
   concentration of fire.
9. **A safety layer stops drones hitting the pilot, at no measurable cost.**
   Once ship–ship collisions were made physical, drones hit the pilot in
   22–35% of fights (up to 223 m/s), almost always while dogfighting. A
   control-barrier safety layer (40 m keep-out radius plus a 2 s
   straight-line look-ahead) removed every contact and nearly all near misses
   in four scenarios with no detectable change in wins, survival or pilot
   damage. Bubbles of 60–100 m cost protection (at 100 m pilot losses rose
   from 8% to 32%), because defenders can no longer engage threats close to
   the pilot.
10. **A drones-per-disk gate on splitting does not escape the
    protection-versus-attrition trade-off.** Gating the split at N = 3–6
    drones per disk behaved like always-split where the gate allowed a split
    and like the single screen where it did not. It chooses a side of the
    trade-off by wing size rather than beating it. Against three directions,
    splitting roughly doubled drone losses; the pilot-survival benefit was
    consistent in direction but only marginal when pooled (gate 4: 12 vs 3
    discordant fights, p = 0.035 uncorrected). Against two directions no
    split variant helped.
11. **How to split matters more than whether to split.** A threat-aware rule
    (allocate drones by each group's urgency n/τ with at least 3 per disk,
    and split only for big groups arriving together) gave the largest
    pilot-damage reductions of any policy in simultaneous multi-direction
    attacks (−26 to −50 vs single screen, all CIs excluding zero; pilot
    survival pooled 15 vs 3, p = 0.008), with 0.7–1.5 fewer drones lost than
    always-split and more wins (pooled 39 vs 21, p = 0.027). An ablation
    showed the parts separate: urgency allocation improves the split itself,
    while the filters that skip later waves and small groups only trade
    protection for drones (staggered waves +31 and decoy groups +17 pilot
    damage vs always-split).
12. **An explicit drone value λ selects among three policies; pricing each
    group does not improve on that.** With J(λ) = E[pilot damage] +
    λ·E[drones lost] (λ in pilot damage points per drone, out of 200), the
    pooled break-even points were urgency split → threat-aware at λ* = 6.5
    [0.6, 13.6] and threat-aware → single screen at 18.8 [10.6, 29.9],
    replicated on independent seeds (6.4 and 23.5). Per-scenario rankings did
    not replicate at n = 40. A per-group cost-benefit rule (cover a group iff
    ΔD(n) ≥ λ·ΔL(n), calibrated out of sample) collapsed mid-fight without
    commitment, and even with commitment it did worse than threat-aware at
    λ = 20–40 (ΔJ +13.8, +16.2; CIs exclude 0). A disk costs ≈ 0.6 drones
    regardless of group size.
13. **Revealed λ is identifiable from about 12 planned choices.** In the
    `revealed-drone-value` protocol, operators choose a screen policy before
    each of 6 attack types (×2), shown with lab-expected consequences. A logit
    random-utility estimator recovered simulated operators' λ in the correct
    policy band 82–100% of the time at 12 choices when β = 0.3 (100% when
    fully consistent), with 95% profile CIs covering 87–98%. Above
    λ ≈ 42 the design only bounds λ from below. No human data yet.
14. **Order switching: the dead time hurts, a lead compensates, and the best
    hold depends on the operator.** A per-drone re-tasking dead time of
    τ = 2 s (5 s) raised pilot losses from 13% to 31% (28%) with about three
    order changes per fight (p < 0.001 and p = 0.013, n = 120). Triggering the
    screen lead·τ earlier, with lead = 230 m/s (the locusts' boost speed),
    cut losses at τ = 2 s to 23% (0/9, p = 0.004); 115 and 345 m/s did not
    help. Override hold: for an erratic operator J rose 11.5 [6.9, 16.0] per
    10 s of hold; for purposeful operators 20 s beat shorter holds (pilot lost
    64 vs 23 discordant fights at 2.5 s, p < 0.001).
15. **An insistence-based adaptive hold matched, but never beat, the fixed
    hold it started from.** The rule halved or doubled the hold depending on
    whether the operator re-issued a reverted order within 10 s. Starting at
    20 s: ΔJ +0.4 [−0.6, +1.3] vs fixed 20 s; starting at 2.5 s: +1.5
    [−0.3, +3.3] vs fixed 2.5 s (n = 1080). There were 1–4 updates per fight,
    and the panicky operator, whose orders are rare and need time to take
    effect, was misread as noise. The cost of a too-short hold is an aborted
    manoeuvre (reverting an order before the drones have carried it out),
    not repeated switching.
16. **Counterfactual trust records are accurate but did not transfer
    between seed sets.** Episode-level branches of every override (ignore /
    5 s / 20 s; 2,584 overrides) added up to the whole-policy effect within
    0–3 J for operators who override about once per engagement. A policy chosen
    from 80 training engagements did not beat always ignoring the operators
    on the test seeds. Independent seed sets disagreed beyond their CIs:
    anticipatory, 20 s hold vs ignore, τ = 0: +20.8, −26.0, −2.4 J
    (permutation p < 0.001). No RNG defect was found. Replicated on new seeds:
    re-tasking dead time raises pilot losses, the 230 m/s lead compensates
    (p = 0.012), and 20 s beats 5 s on survival for purposeful operators.
    Not replicated: the anticipatory operator's harm at τ = 0.
17. **The seed sets are fine; the earlier disagreement was sampling noise
    plus selection.** Reversed run order and fresh-page re-runs reproduce
    results exactly. Blocks of consecutive and of spread-out seeds are
    equally homogeneous (Q = 2.5 / 5 and 6.0 / 5). A post-hoc low- vs
    high-seed difference reversed sign in a pre-registered confirmation.
    Across 31 never-selected blocks (1,240 seeds), Q = 35.4 on 30 df
    (p ≈ 0.23). Revised anticipatory effect at τ = 0: ΔJ −3.6 [−7.8, +0.6],
    pilot lost 52 / 80 discordant fights (p = 0.018).
18. **A policy-level trust record, scored over several hundred
    engagements, is calibrated and picks near-optimal hold policies.** On
    400 training and 400 test engagements per operator and τ, re-running
    each engagement with all overrides ignored or held 5 s gave a
    calibration slope of 1.02 (r = 0.89). Branching one override at a time
    gave 0.67 (r = 0.56), biased for the erratic operator, whose many
    overrides interact. The chosen policy scored mean test J 136.6 against
    a hindsight optimum of 135.7 and 145.3 for the 20 s default. Regret fell
    from 2.8 J (n = 20) to 0.9 J (n ≥ 200). Holding purposeful operators'
    orders 20 s improved pilot survival (panicky, τ = 2: 28% → 12%,
    p < 0.001).
19. **Open-loop study replays give a usable but status-quo-biased trust
    record.** Re-simulating with recorded pilot controls and the recorded
    orders removed or held 5 s reproduced the original exactly when unchanged
    (3,600 / 3,600). Against the true closed-loop counterfactual the
    estimates were r = 0.78 across cells, but biased by +12 to +16 J,
    because recorded inputs cannot adapt. The bias cancels when the
    counterfactual arms are compared with each other. With a lab-derived
    correction (leave-one-cell-out), the chosen policies scored test J 136.1
    against 136.6 (closed loop), 135.7 (hindsight) and 145.3 (default).
    Simulated participants: a per-person hold chosen from 3–6 trials beat
    the default by 3–6 J; shrinkage toward the population hurt.
20. **Timing, not group size, is what the threat-aware split prices.** In a
    2³ ablation of its filters (7 scenarios, seeds 4001–4080, n = 560 paired),
    the overlap filter (arrive within 6 s of the first group) saved 0.57
    drones [0.40, 0.74] and the 15 s horizon 0.24 [0.15, 0.33]; the size
    filter saved none (+0.01 [−0.11, +0.13]). Timing only vs urgency split:
    −1.08 drones [−1.33, −0.83], ΔJ(10) −6.9 [−12.2, −1.7] on fresh seeds
    (5001–5080). The overlap window W is a one-parameter price knob from
    urgency split (W = ∞) to near single screen (W ≤ 2 s); a rule W(λ)
    chosen on training seeds matched the three-way λ selector for λ ≤ 20 and
    beat it at λ = 30 (ΔJ −10.6 [−17.3, −3.8]) on the test seeds, but not
    on a third seed set (+3.5 ± 6.3), so the four-band rule is opt-in and the
    default stays three-way. An apparent harm of the size filter on the
    training seeds (+4.2 J) did not replicate (+0.1).
21. **Wing-size scaling has a sharp threshold, sublinear in swarm size.**
    Against a single-axis swarm with flak, the 50% win point grows as
    N₅₀ ∝ M^0.68; one 4-drone step adds 60–82 win-rate points. The wing is
    saturated by 12–16 drones. Losses scale as M^1.13 N^−0.26 (±0.29), not
    the Lanchester square law; wings at the threshold lose the most. Wing
    polarization shows no transition (0.71–0.77 while screening).
22. **A late release does not fix staggered attacks.** Adding to the overlap
    filter a release once a later group's τ ≤ L (L = 10 s, H = 25 s, chosen
    on seeds 4001–4080 among 12 settings) vs timing only on 1,440 fresh
    paired engagements (seeds 8001–8160, 9 scenarios): ΔJ(10) −1.0 [−3.0,
    +1.0]; staggered only +0.6 [−2.4, +3.7]. Staggered, timing only −
    urgency split: Δdamage +10.4 [+5.5, +15.4], Δlost −0.27 [−0.47, −0.08].
    A later wave appears ≈ 1.5–1.7 km out (≈ 11 s warning, estimate), so
    only a release at first sight (L = H ≥ 25 s) helped (training), at
    +0.9 drones in simultaneous attacks.
23. **A new-contact release fixes staggered attacks.** Groups with ≥ 50%
    of their locusts first seen > 2 s after the fight's first contact get a
    disk at once; others keep the timing filters. Pre-registered (no tuning)
    on seeds 9001–9160, 4 staggered scenarios, 640 paired engagements: vs
    timing only ΔJ(10) −4.9 [−9.0, −0.7], Δdamage −7.2 [−11.1, −3.3], pilot
    saved/lost 13/2 (p = 0.007); replicated on 10001–10160: −4.3 [−8.1,
    −0.4]. Identical to timing only in 960/960 simultaneous engagements;
    equal to urgency split in staggered ones (−0.8 [−2.5, +0.9]). The lab
    geometry (`swarmRange` 1500) puts swarms 2.3–2.45 km from the pilot,
    inside the game's 1.8–2.6 km spawn range. With waves launched beyond
    tracking range (`swarmRange` 2200/2600 = 3.0–3.5 km) G = 2 s misfired in
    simultaneous attacks (+8.3 ± 4.9 at 3.4–3.5 km); G = 4 s removed the
    harm but showed no gain there (pre-registered ΔJ(10) −0.8 [−2.2, +0.6]):
    late waves are first seen 4.5–8 s after launch. On by default with
    G = 4 s. See 24 for the follow-up: the "no gain" was most likely noise.
24. **New contact is confirmed across the game's spawn range.** Pre-registered,
    seeds 13001–13160, 1.8 / 2.2 / 2.6 km, staggered: ΔJ(10) −2.8 [−5.0,
    −0.7], pilot saved/lost 29/14 (p = 0.032), +0.20 drones lost;
    simultaneous identical in 2,871/2,880. Beyond the game's range (3.0–3.5
    km, seeds 14001–14080) it also helps (−6.4, −3.7), so §4's null there was
    most likely noise; a 4 km detection range adds nothing (interaction +3.4
    [−1.8, +8.7], hypothesis not supported). A detection delay (mean 5 s) costs
    +22 J in simultaneous attacks whatever the rule; with it the rule's no-harm
    limit was narrowly not met (upper +2.01 vs +2; estimate −0.9).
25. **Three attack directions defeat a single screen; the split restores
    one-direction scaling.** §22 grid with 2 and 3 directions: against three,
    single-screen pilot losses keep a floor (10% even with 24 drones vs 48
    locusts) and N₅₀ ∝ M^0.84; the threat-aware split removes the floor,
    gives M^0.71 and cuts J(10) by 13–44 from 8 drones up. Against two
    directions it buys nothing. With a cost per drone fielded the best wing
    is 12–16 drones either way.
26. **The drones-per-disk gate of 4 is confirmed** against three directions
    (pre-registered, 320 seeds per wing of 8 / 12 / 18): pilot saved/lost
    89/25 vs the single screen (p ≈ 10⁻⁹), ΔJ(10) −8.7 [−13.6, −3.8], +1.1
    drones; better J(10) than always splitting (−7.0) with half the drone
    losses, except with 8 drones, where it rarely splits.
27. **A split rule chosen from the scaling map is the best tested.** The map
    rule (threat-aware only against ≥ 3 directions of significant size and
    with ≥ 8 drones; `splitRule` 5) beat the threat-aware split against two
    directions (ΔJ(10) −3.6 [97.5%: −6.7, −0.4], −0.46 drones) and the gate
    of 4 overall (−10.5 [−13.6, −7.5]); against three it equals the
    threat-aware split (−0.1 [−3.2, +3.1]). Pre-registered, 7,680 runs.
28. **No mechanism for the missing new-contact gain at 1.8 km;** the three
    distances are consistent with one gain (Cochran Q = 3.0, df 2, p = 0.22).
29. **Revealed-λ groundwork.** E10 (24/12/12 vs 10 drones) qualified as a
    design point (break-even 16.25) but did not replicate (25 [13.25, 44.25];
    pooled 20.25 rounded); adding it narrows the λ = 15 interval only a
    little, so the protocol is unchanged. Mid-fight policy switching is
    built (protocol `revealed-drone-value-switch`); with simulated pilots,
    switching on a new wave −3.6 [−8.5, +1.4] (primary, not met), erratic
    switching +1.0 [−1.0, +3.1] (no harm).

**Replication (2026-12-26).** All experiments were rerun on version 0.0.4 with fresh random draws. The results in
this section and in sections 4 and 7 are those first obtained, and not all of them held: see FINDINGS §39 before
relying on one.

## 1. Purpose

The testbed studies how a single human, under realistic physiological and
attentional constraints, supervises a swarm of uncrewed agents in a dynamic,
adversarial environment. It operationalizes:

- **Levels of automation** (manual vs adaptive order selection).
- **Command-and-control (C2) degradation** (range, latency, loss, relay).
- **Crewed vs uncrewed performance asymmetry** (human G tolerance vs drone
  G limits).
- **Threat structure** (few capable crewed raiders vs many simple kamikaze
  agents).
- **Operator workload**, measured objectively (commands/min) and subjectively
  (NASA-TLX).

## 2. Models

### 2.1 Rigid-body flight (all agents) — `src/flight/FlightModel.js`
State: position **x**, velocity **v** (world frame), attitude quaternion **q**,
body rates **ω**.

    m·dv/dt = R(q)·F_b                     (Newton's second law)
    I·dω/dt = τ − ω×(Iω)                   (Euler; gyroscopic term optional, off by default)
    dq/dt  = ½ q ⊗ (0, ω)                  (attitude kinematics)

Linear approximations for speed:
- The rotation axes are decoupled (the gyroscopic term is dropped).
- The quaternion step is first order, q ← normalize(q + ½ q⊗ω dt).
- Integration is semi-implicit Euler at a fixed h = 1/60 s.

**Flight computer (closed loop).**
- **Rate loop.** The stick commands body rates ω_cmd = u ⊙ ω_max.
  Torque τ = I·K_ω·(ω_cmd − ω), with K_ω = 8 s⁻¹, saturated per axis at τ_max.
- **Velocity loop (assist ON).** v_cmd = n̂·throttle·v_max (n̂ = nose).
  F_b = m·K_v·(v_cmd − v)_b, with K_v = 2.5 s⁻¹. Each body axis is clamped to
  its actuator: lateral/vertical RCS ±a_lat·m, main engine a_main·m forward,
  retro a_retro·m. Lateral saturation produces sideslip (shown as SLIP on the HUD).
- **G limiter.** F_b is scaled by min(1, g_lim·g₀·m / |F_b|).
- **Assist OFF.** F_b = (0, 0, −throttle·a_main·m). No damping, so velocity
  is conserved without thrust (unit-tested).

| Parameter | Crewed fighter | Raider (crewed) | Drone (uncrewed) | Locust (uncrewed) |
|---|---|---|---|---|
| mass | 12 t | 9 t | 1.5 t | 0.4 t |
| v_max (boost ×) | 140 m/s (×1.8) | 125 (×1.6) | 170 (×1.5) | 165 (×1.4) |
| a_main / a_lat | 40 / 70 m/s² | 36 / 60 | 60 / 150 | 60 / 130 |
| g limit | 9 g | 9 g | 20 g | 15 g |
| pitch / roll rate | 1.8 / 3.0 rad/s | 1.5 / 2.6 | 2.6 / 4.0 | 2.4 / 4.0 |

### 2.2 Human G tolerance — `src/flight/Pilot.js`
Felt specific force in the body frame (no gravity in space): G_z = a_y/g₀
(positive = into the seat), G_x = −a_z/g₀ (eyeballs-in), G_y = a_x/g₀.

    L⁺ = max(G_z,0) + 0.25·|G_x| + 0.6·|G_y|,   L⁻ = max(−G_z, 0)
    dS/dt = (L⁺ − L_tol)/τ_on   if L⁺ > L_tol,   else −1/τ_rec
    dS⁻/dt similarly with L⁻ and the negative tolerance

Here L_tol = 6 g (anti-G suit plus straining), negative tolerance 2.5 g,
τ_on = 6 g·s and τ_rec = 4 s. Greyout appears as S rises past 0.35.
**G-LOC** occurs at S ≥ 1: 4 s unconscious with zero control input, after
which S resets to 0.6. Redout comes from S⁻. The unit test confirms
time-to-G-LOC at a constant 8 g equals 2 g / (2 g / 6 s) = 3.0 s.

Turn performance follows **r = v²/a**: at the same G, slower is tighter. This is
the classic *corner speed* tradeoff, and Flight School teaches it.

### 2.3 AI pilots of crewed ships: G-aware stick limiting — `src/ai/FighterAI.js`
The centripetal demand is a ≈ ω·v, so the AI caps the pitch command at
ω_max = a_budget / v with a_budget = (L_tol − 0.6 − 4S)·g₀ (positive) or
(L⁻_tol − 0.5 − 2S⁻)·g₀ (negative). Hard turns also cut the throttle toward
corner speed. Before this limiter, AI pilots G-LOC'd about 32 times per 180 s;
afterwards about 0.

### 2.4 Guidance — `src/combat/guidance.js`
True proportional navigation, used for player missiles and the locusts'
terminal phase:

    r = x_t − x_m,  v = v_t − v_m,  Ω = (r×v)/|r|²,  V_c = −(r·v)/|r|
    a_cmd = N·V_c·(Ω × r̂),   N = 4,   |a_cmd| ≤ a_max

Gunnery uses a lead (intercept) solution: the smallest t > 0 satisfying
|r + v·t| = s·t.

### 2.5 Enemy swarm (locusts) — `src/swarm/Flock.js`
Reynolds boids with pursuit:

    v_des = w_p·pursuit + w_s·Σ_sep + w_a·(v̄_nbr − v_i) + w_c·(x̄_nbr − x_i)

The weights are w_p = 1.0, w_s = 1.6, w_a = 0.5 and w_c = 0.35, with
neighbour radius 90 m and separation radius 22 m.
- **Mid-course** (beyond 450 m): lead pursuit.
- **Terminal** (within 450 m): PN.
- **Proximity fuse** at r_i + r_t + 8 m.

The initial design (pure lead pursuit, small fuse) produced stable tail chases.
That is a known pursuit pathology, and it was diagnosed from trial traces.

**Update order** (`swarm/flock.py`; `CONFIG["boids"]["flockSnapshot"]`, the lab option `flockSnapshot`). Added
off by default on 2026-12-19; **synchronous by default since 2026-12-20**, in the game and the lab (validation
below and in §2.6). A world
tick runs each ship's controller and then its flight step, one ship at a time. In the default, *sequential*
update, a locust's boids sums therefore read the positions and velocities that locusts earlier in the ship
list have already advanced this tick: the update is Gauss–Seidel-like and depends on the ship order. With
`flockSnapshot` = 1 the update is *synchronous* (Jacobi-like): the first locust controller of a tick takes a
snapshot of the flock, x_j(t) and v_j(t), and every locust's sums come from it. The neighbour sums are then
computed for the whole flock at once with NumPy (`boids_terms`: an N × N distance matrix, a neighbour mask
and matrix products), so the O(N²) neighbour search runs in NumPy instead of a Python loop. A locust that
detonates during a tick still counts as a neighbour for the rest of that tick. The pursuit, guidance and
flight steps are unchanged. The two updates differ by at most one tick (1/60 s) of neighbour motion, about
2 m at 120 m/s, against a 22 m separation radius.

*Validation* (`lab/queries/snap.tsv`; autoScreen, 4 raiders, swarm at 25 s, 100 paired seeds per size,
sequential vs synchronous; Δ = synchronous − sequential, 95 % t-intervals; McNemar exact for wins):

| Drones / locusts | Wins | Δ time to win (s) | Δ leader damage | Δ drones lost | G-LOCs |
|---|---|---|---|---|---|
| 8 / 32 | 14 % → 18 %, p = 0.48 | −2.6 [−13.6, +8.5] | −3.9 [−17.9, +10.2] | −0.31 [−0.62, −0.00] | 0.10 → 0.14 |
| 12 / 48 | 35 % → 31 %, p = 0.45 | +6.5 [−3.9, +16.9] | −9.3 [−24.1, +5.5] | +0.05 [−0.39, +0.49] | 0.16 → 0.16 |
| 24 / 48 | 74 % → 73 %, p = 1.00 | +4.2 [−8.1, +16.4] | −3.2 [−9.0, +2.5] | −0.33 [−0.76, +0.10] | 0.03 → 0.04 |
| 12 / 96 | 0 % → 1 %, p = 1.00 | +1.0 [−12.4, +14.4] | +3.8 [−18.8, +26.4] | +0.15 [−0.37, +0.67] | 0.12 → 0.10 |

Loss rates were equal or within 2 points, and survival McNemar p ≥ 0.7 throughout. Of the 20 tests, one (drones
lost at 8 / 32) touches zero, as about one in twenty would by chance; the effect is not repeated at 12 / 48 or
12 / 96. The update order does not change the battle's outcomes at the resolution of these
batches. *Cost*, single process, wall time per simulated second over seeds 1–4 (the boids part timed alone):
the boids part falls from 7.1 to 4.4 ms at 8 / 32, 22 to 6.0 ms at 12 / 48, 34 to 5.6 ms at 24 / 48 and 202 to
16 ms at 12 / 96 (12×); whole trials go from 95 to 73 ms at 12 / 48 and from 351 to 167 ms at 12 / 96
(2.1×). At 32 locusts the boids part is too small a share for the saving to show through the trial-to-trial
variation of the rest of the battle.

### 2.6 Friendly wing — `src/swarm/Squad.js`, `DroneController.js`
- **Orders:** attack (focus target, then the next), defend (threats within
  1.4 km of the leader or targeting the leader, assigned round-robin), form up
  (wedge, line, column or ring) and recall (escort, weapons hold).
- **Formation keeping:** slot = leader pose ⊕ offset, with velocity
  feed-forward x_slot + 0.35·v_leader. Speed uses a PD law along the leader's
  heading, v_cmd = v_L + 0.9·e_∥ − 0.4·ė_∥, plus boids separation and
  matching of the leader's roll.
- **Formation separation** (`DroneController._formation`): Σ_j (x_i − x_j)(28 − d_ij)/d_ij over the other
  living drones within 28 m, weighted 3, plus a 22 m bubble around the leader pushed twice as hard. Update
  order as for the locusts (§2.5; `CONFIG["boids"]["wingSnapshot"]`, lab option `wingSnapshot`): sequential
  until 2026-12-20, now synchronous by default. `Squad.separation_terms` computes every drone's sum at once
  from one start-of-tick snapshot with NumPy; the leader bubble (one neighbour, no sum) reads the leader as
  before. It acts only in formation mode: drones fighting (FighterAI) do not use it.
  *Validation of both switches together* (`lab/queries/boids.tsv`, `boidsSnapshot` 0 vs 1, 100 paired seeds
  per design; the designs add what `snap.tsv` did not cover):

  | Design | Wins seq → sync (McNemar p) | Δ time (s) | Δ leader damage | Δ drones lost |
  |---|---|---|---|---|
  | 12 / 48, autoScreen | 41 % → 36 % (0.41) | +11.2 [−2.3, +24.8] | −2.4 [−16.6, +11.7] | +0.38 [−0.08, +0.84] |
  | + 3 axes, threat-aware split | 38 % → 29 % (0.14) | +10.7 [−2.8, +24.1] | −8.8 [−24.1, +6.5] | −0.24 [−0.82, +0.34] |
  | + 8 s stagger | 36 % → 38 % (0.85) | −7.2 [−19.9, +5.4] | −0.7 [−15.7, +14.4] | −0.52 [−1.22, +0.18] |
  | feint (early split, 3 axes, 2 raiders) | 61 % → 63 % (0.88) | +5.3 [−10.1, +20.7] | −0.2 [−14.2, +13.9] | −0.25 [−0.74, +0.24] |
  | 24 / 48, defend | 90 % → 91 % (1.00) | −2.2 [−6.1, +1.8] | −2.2 [−11.5, +7.2] | −0.24 [−0.58, +0.10] |
  | 8 drones, attack, 6 raiders, no locusts | identical trials | 0 | 0 | 0 |

  Pooled over the 600 pairs: Δ time +3.0 s [−1.6, +7.6] (p = 0.21), Δ leader damage −2.4 [−7.4, +2.7]
  (p = 0.36), Δ drones lost −0.14 [−0.34, +0.05] (p = 0.14); wins 71 sequential-only vs 62 synchronous-only
  pairs (p = 0.49), timeouts 72 vs 86 (p = 0.30). The two 12 / 48 designs leaned toward longer fights and
  fewer decided ones, but the staggered and defend designs leaned the other way and the pool shows no effect;
  the flock-only batch (`snap.tsv`, 400 pairs) pools to Δ time +2.3 s [−3.6, +8.1]. The attack design, where
  neither switch acts, plays the same battles trial for trial, as it should.
  *Cost* (wall time per simulated second, seeds 1–4, both switches): 24 / 48 goes from 176 to 132 ms, and
  24 drones defending against raiders only from 112 to 107 ms (the wing's separation alone). At 12 / 48 the
  two came out at 94 and 102 ms here and at 95 and 73 ms in §2.5's flock-only timing: at that size the boids
  are too small a share for the saving to show through the battle-to-battle variation.
- **Screen (interposition):** threat axis û = normalize(Σ_h w_h (x_h − x_L)/|x_h − x_L|),
  with w_h = 1/d for locusts and 0.5/d for others, within 2.5 km, smoothed
  over time. Slots form a sunflower disk perpendicular to û at R = 500 m
  (220 m before the §4 geometry sweep): r_i = s√(i + ½) with s = 34 m, θ_i = i·137.5°. Drones face û and engage the nearest
  hostile within 420 m of their slot, with a penalty for already-assigned
  targets.
- **Split screen (optional, `Squad.screenSplit`, default off).** Every 0.5 s,
  locust bearings within 2.5 km are clustered greedily (heaviest first, by
  w = 1/d): a bearing joins the nearest cluster if the angle is < 45°, else it
  starts a new one (at most 3). Axes are smoothed against the previous update
  (lerp 0.5 when cos > 0.5) and ordered by azimuth so drones keep their disk.
  Drones are allocated in proportion to cluster size (largest remainder, at
  least 1 each), and each cluster gets its own sunflower disk at R along its
  axis. With fewer than 2 clusters it reduces to the single screen.
  *Sensor picture* (§4, game-range studies): hostiles beyond `Squad.trackRange`
  (default 2500 m; previously fixed) are ignored by the threat axis and the
  clustering. Optional detection delay `Squad.sensorDelay` = D (default 0):
  locust i is detected D·Xᵢ s after it first comes within contactRange,
  Xᵢ ~ Exp(1) drawn once from the 'sensor' stream; undetected locusts are
  invisible to the split screen (clustering and first-seen times).
  *Gate* (`Squad.screenSplitMin` = N, default 0): after allocation, if any
  disk would get fewer than N drones, keep the single screen. Lab parameter
  `splitGate`: −1 single screen, 0 always split, N gated.
  *Threat-aware rule* (`Squad.screenSplitRule = 'threat'`, parameters
  `Squad.splitThreat`). Per cluster k: size n_k, nearest range r_k, mean
  closing speed v̄_k, time to arrival τ_k = r_k / max(v̄_k, 30 m/s), urgency
  w_k = n_k / max(τ_k, 1 s). Filters: significant if
  n_k ≥ max(4, 0.2 · N_locusts) and τ_k ≤ 15 s; split only across significant
  clusters with τ_k − τ_min ≤ 6 s. Allocation: 3 drones per disk, the rest
  ∝ w_k (largest remainder); drop the least urgent cluster while the wing
  can't give each disk 3. Fewer than 2 clusters → single screen. Parameters
  were fixed before the experiment. *New contact* (default since §4's
  new-contact follow-up, `splitThreat.newContact` = G = 4 s): each locust's
  first-seen time within `Squad.contactRange` (2500 m) is recorded; with t0
  the fight's first contact, a cluster with ≥ half of its locusts first seen
  after t0 + G bypasses all three filters. Swarm Lab ablation knobs
  (`splitFilter`, `splitHorizon`, `splitOverlap`, `splitLate`, `splitMinN`,
  `splitRule` 4) set it to 0; `splitRule` 3 and the value rule use it. Lab parameter `splitRule`: 0 single,
  1 always split (∝ size), 2 gate 4, 3 threat-aware, 4 urgency allocation
  only (filters off). Scenario parameter `swarmMainShare` puts that share of
  the locusts in one main group and spreads the rest over the others.
  *Value-of-drones rules* (`CONFIG.droneValue`, per-squad copy
  `Squad.droneValueModel`; λ = `Squad.droneValue`, pilot damage points per
  drone, out of 200). Objective J(λ) = E[D] + λ·E[L], with D the pilot damage
  and L the drones lost.
  `'value'` (selector, lab `droneValue`): urgency split (filters off) if
  λ < 6.5, threat-aware if λ < 21, otherwise single screen (break-even
  points measured in §4).
  `'valueThreshold'` (ablation, lab `droneValueThreshold`): with linear
  marginal models for one extra disk, ΔD(n) = a0 + a·n and ΔL(n) = c0 + c1·n,
  cover a cluster of n locusts iff ΔD ≥ λ·ΔL, i.e.
  n ≥ n*(λ) = (λ·c0 − a0)/(a − λ·c1) (never if a ≤ λ·c1). Fitted values are
  a0 = −14.6, a = 3.09, c0 = 0.583 and c1 = 0 (c1 was within 2 SE of 0, so it
  is fixed at 0), giving n* = 4.7 + 0.19·λ.
  *Commitment* (`Squad.splitCommit`, lab `splitCommit`; default on for
  `'valueThreshold'`, off otherwise): a cluster whose axis matches one that
  had a disk at the previous update passes the filters regardless of size.
  Scenario parameter `swarmSideShare` puts that share of the locusts in the
  last group and spreads the rest evenly; lab `seedBase` shifts the seeds
  for out-of-sample runs.
- **Multi-axis scenario (Swarm Lab: `swarmAxes`, `swarmSpread`,
  `swarmStagger`).** Locust i joins group i mod K. Group k's centre is the
  single-swarm centre rotated about the leader's vertical by azimuth k·Δ
  (Δ = 360°/K for a full circle) and launches k·stagger s late at the same
  offset from the leader. RNG draws are independent of K, and K = 1 is
  bit-identical to the single-swarm scenario.
- **Combat:** reuses the dogfight AI (attack, break off, evade) with the
  squad-assigned target.

### 2.7 Levels of automation
- **Manual:** orders come only from the operator.
- **Adaptive:** a rule-based policy re-evaluated every 0.5 s. No hostiles →
  form up. A locust swarm of 4 or more within 1.8 km → **screen** (originally
  defend; changed on evidence, see §4). A raider the
  pilot has designated → attack it. Raiders no more numerous than the drones
  → attack. Otherwise → defend.
  Opening hold (default since FINDINGS §34): the policy's first decision, if
  it is an attack, waits 6 s after it is first recommended, unless a locust is
  within track range (2500 m); `openingHold` 0 restores the earlier behaviour.
  In the game's wave cycle the first decision is form up, so the hold never
  acts there (FINDINGS §35).
- **Override:** an operator order suppresses autonomy for 20 s (management by
  exception).

### 2.7b Intermediate automation levels and the simulated operator
- **Consent (LOA 5):** the adaptive policy's recommendation becomes a
  *proposal* (HUD plus radio "Wing requests …"). Pressing that order's D-pad
  direction approves it; any other order rejects it; it expires after 10 s.
- **Veto (LOA 6):** the proposal executes automatically after 5 s unless the
  operator issues any order.
- Logged per trial: proposals, approved, vetoed, auto-executed, expired, and
  operator response latencies (`squadProposal` / `squadProposalResolved`
  events).
- **Swarm Lab simulated operator** (`SimOperator`): response latency is
  lognormal (median L, σ = 0.5) and approval is Bernoulli(p_accept), drawn
  from its own RNG stream (`operator`).

### 2.8 C2 network — `src/swarm/Comms.js`
Orders are versioned messages (order, formation, focus). Each delivery
succeeds with probability 1 − p_loss and arrives after a per-hop latency. With
relay, a node that adopts a newer version rebroadcasts it once (flooding). The
leader re-transmits every 2 s (heartbeat). Each drone acts on its **belief**,
which may be stale.

| Mode | Range | Latency per hop | Loss | Relay |
|---|---|---|---|---|
| Ideal | ∞ | 0 | 0 | none |
| Degraded | 1.2 km | 0.6 s | 15% | mesh |
| Contested | 0.7 km | 1.0 s | 35% | mesh |

### 2.9 Collective-motion metrics — `src/swarm/metrics.js`
- Polarization P = |Σv̂_i|/N
- Milling M = |Σ r̂_i×v̂_i|/N
- Dispersion R = √(mean |r_i|²)
- Mean nearest-neighbour distance

These are logged at 10 Hz in telemetry and plotted live (F3 twice).

Swarm Lab trials also record the wing's means of these four quantities
(surviving drones, sampled at 1 Hz; read-only, so outcomes are unchanged) in
each per-trial row (`wing`). With few survivors, polarization is biased
upward (the mean of n random unit vectors has length ≈ 1/√n).

### 2.10 Ship–ship collisions and the drone safety layer — `src/core/World.js`, `src/swarm/DroneController.js`

- **Collisions** (`CONFIG.collisions`, on by default; added 2026-11-28, so
  results above that predate it had ships pass through each other). Ships are
  spheres. Overlap is removed in proportion to the other ship's mass; the
  normal relative velocity gets a perfectly inelastic impulse (momentum
  conserved); each ship takes damage max(0, vₙ − 15 m/s) · 0.6, the same law
  as asteroid hits. Locusts are excluded (they detonate by proximity).
- **Safety layer** (`CONFIG.safety`, per-squad copy `Squad.safety`), applied
  after the mission controller in every mode. With r and v the drone's
  position and velocity relative to the leader and R = 40 m:
  - *Barrier:* h = |r|² − R². The control barrier function condition
    ḣ + αh = 2 r·v + α(|r|² − R²) ≥ 0 (α = 2 s⁻¹) is linear in v; violation
    triggers an override.
  - *Look-ahead:* t* = clamp(−r·v/|v|², 0, T) with T = 2 s; predicted miss
    m = r + v t*. While closing, |m| < R triggers an override.
  - *Override:* steer toward x + 200 m · m̂ (blended with r̂ inside the bubble)
    at full throttle. Sideways is the cheap escape for a 20 g airframe: a
    lateral dodge of R takes √(2R/a) ≈ 0.6 s, while stopping head-on from
    223 m/s needs v²/2a ≈ 127 m.
  - *Hold fire:* lasers are withheld when the leader is within 12 m of the
    gun line (out to 1 km); flak when the leader is within 25 m of the line to
    the target and nearer than it. (Friendly fire is off in the simulation, so
    this matters for realism and trust rather than outcomes.)
- **Metrics:** contacts (drone–leader collisions), near misses (drone enters
  25 m of the leader, 20% hysteresis), safety overrides (rising edges) and
  withheld-fire ticks, in Swarm Lab results, study results
  (`wingNearMisses`, `wingContacts`) and the debrief.

### 2.11 Revealed value of drones — `src/research/Study.js`, `analysis/revealed_lambda.py`

- **Protocol** `revealed-drone-value` (`REVEALED_PROTOCOL`; design source of
  truth `analysis/revealed_design.json`, checked against the protocol by
  `devtest studyRevealed`). Six attack types c (lab scenarios D, C, E8, A24,
  E, A12: 2 raiders, 24 or 48 locusts, 2–3 directions, 8 or 12 drones),
  Williams row then reversed (12 trials, seeds 7001–7012), adaptive autonomy,
  ideal comms. Before each trial the operator chooses k ∈ {urgency, threat,
  single} (`Squad.screenPolicy`, run override `screenPolicy`). The choice is
  shown with (D_kc, L_kc), the lab means over 80 seeds. Choice order on screen
  is reversed for odd participant numbers. The trial ends when the swarm wave
  is cleared (`run.endAfterWave`) or after 150 s. Stated λ (§4, value of
  drones) is asked after each trial.
- **Game swarm waves** (`run.swarm` = {axes, stagger, mainShare, locusts}):
  the swarm centre is rotated about the player's vertical by k·360°/K for
  group k, which launches k·stagger s late; group membership is as in the
  lab. RNG draws are unchanged, so runs without `run.swarm` are bit-identical
  to before.
- **Choice model.** Multinomial logit,
  P(k | c; λ, β) = exp(−β J_kc) / Σ_j exp(−β J_jc) with J_kc = D_kc + λ L_kc.
  The estimate is maximum likelihood on a grid (λ ∈ [0, 100] in steps of 0.25;
  β ∈ {0.005·1.25^i, i < 40} ∪ {10³}). The CI is the profile-likelihood
  interval {λ : 2(ℓ̂ − max_β ℓ(λ, β)) ≤ 3.84}, and the point estimate is the
  midpoint of the argmax plateau (deterministic choices give a flat
  likelihood over the consistent interval). Band: urgency < 6.5 ≤ threat
  < 21 ≤ single. Stated vs revealed: whether stated λ lies inside, above or
  below the revealed CI, with an exact sign test across participants.

### 2.12 Order switching: re-tasking dead time, override hold, simulated override operators — `src/swarm/Squad.js`, `src/research/Experiment.js`

- **Re-tasking dead time** (`Squad.retaskDelay` = τ, `CONFIG.retask.delay`,
  default 0). Each drone executes `Squad.taskOf(d)` rather than its belief.
  When its believed order changes to a different order, the drone keeps its
  previous task for τ s and cannot fire (`isRetasking`). A further change
  restarts the clock; a new focus or formation within the same order is
  adopted at no cost; switching back to the current task cancels the pending
  change. With τ = 0 the belief is used directly (bit-identical to before).
  Counters: `retasks` (drone re-tasking events) and `orderChanges`
  (published changes of the wing's order).
- **Override hold** (`Squad.overrideHold`, `CONFIG.retask.overrideHold` =
  20 s): after any operator command, the adaptive automation is suppressed
  for the hold time.
- **Dead-time compensation** (`Squad.retaskLeadSpeed`,
  `CONFIG.retask.leadSpeed`, default 230 m/s since FINDINGS §37, was 0): the adaptive policy screens against
  ≥ 4 locusts within R = 1800 m + v_lead·τ instead of 1800 m.
- **Simulated override operators** (`OverrideOperator`, lab
  `overrideOperator`; own RNG stream; lognormal reaction latency with median
  1.5 s, σ = 0.5). *Panicky:* when the leader is hit and the order is not
  Defend, orders Defend. *Erratic:* a uniformly random wing command at
  Poisson rate 1/15 s⁻¹. *Anticipatory:* orders Screen when ≥ 4 locusts are
  within 2.6 km; orders Attack once none is within 3.0 km (hysteresis).
- **Late swarm** (lab `swarmDelay`): all locusts spawn at t = delay, at their
  usual offset from the leader's position at that moment.
- **Adaptive hold** (`Squad.holdAdapt`, `CONFIG.holdAdapt`, default off;
  lab `adaptiveHold`; parameters fixed before testing). The current hold
  h (`holdNow`, initialised to `overrideHold`) is applied to every operator
  command. A *reversion* is the automation replacing the operator's
  standing order. If the operator issues the reverted order again within
  W = 10 s, h ← min(20, 2h) (insist); if not, h ← max(2.5, h/2) (noise).
  Other orders in between are not evidence, so a two-press Defend → Screen
  is handled correctly. Counters: `holdInsist`, `holdNoise`, final `holdEnd`.
- **Dwell-time model.** For an operator who re-issues an order t_r after
  the automation reverts it, the cost rate is (2c + v·h)/(h + t_r), with h
  the hold, c the cost of one order change and v the harm rate of the wrong
  order. ∂/∂h has the sign of v·t_r − 2c, so the optimum is at a boundary: a
  long hold if switching is costly relative to the harm (2c > v·t_r),
  otherwise short. A larger τ raises c. *Missing term (§4, adaptive
  hold):* an order must be held at least as long as it takes to execute
  (T_exec ≈ 2–3 s for a 500 m repositioning at up to 255 m/s, plus the time
  it needs to have an effect). Shorter holds make every override an aborted
  manoeuvre.

### 2.13 Counterfactual override branching (trust calibration) — `src/research/Experiment.js`, `lab/lab.js`

- **Arms.** `OverrideOperator` takes `arms = {k: 'suppress' | h}`. The arm
  applies to the override *episode* starting at attempt k: that attempt and
  any repeat of the same order within 20 s (the default hold). Otherwise a
  persistent operator re-issues a suppressed order about one reaction time
  later and "suppress" measures only a delay. Every attempt is logged (time,
  order before and after, locusts within 2.5 km, hull).
- **Branch runs** (lab `?branchOverrides=1&branchArms=suppress,5`): for each
  seed, the factual run (k = −1, 20 s hold), then one re-run per override and
  arm. Determinism makes each re-run an exact branch at that override
  (`scripts/check.sh` verifies that the 20 s arm reproduces the factual run).
- **Trust value.** A_e = J(episode ignored) − J(held 20 s); A_e > 0 means the
  override helped. Additive engagement-level estimate for arm a:
  Ĵ(a) = J_factual + Σ_e [J(e at a) − J_factual].
- **Policy-level record** (pooled experiment, §4): d_a(s) = J(every
  override at arm a)(s) − J(every override held 20 s)(s), measured by direct
  re-runs of the training engagement (ignore = no operator). It captures
  interactions between overrides that the additive per-override record
  misses. Decision rules: raw argmin; empirical-Bayes shrinkage toward the
  default, d̂ = d̄·A²/(A² + SE²), with A² estimated across all
  operator × τ × arm cells; conservative (switch only if the 95% CI lies
  below 0). `analysis/trust_pooled.py`.
- **Policy.** Per operator and τ, choose argmin_a Ĵ(a) over {ignore, 5 s, 20 s}
  from the training seeds. Score it on the test seeds with the section 15
  grid; ignore = the no-operator cell, because the operator has its own RNG
  stream. `analysis/trust_calibration.py`.

### 2.14 Open-loop counterfactuals from study replays — `src/game/Game.js`, `src/research/Experiment.js`

- **Game tool.** `Game.counterfactualReplay(recording, {dropSquad, hold})`
  plays the recorded pilot controls back open-loop and applies the
  recorded actions at their ticks. `dropSquad` drops every `squad*` action;
  `hold` sets the squad's override hold for the run. It runs headless to
  the recorded end tick or the pilot's destruction and returns
  `runResult` over that window. With no options the end-state hash must
  equal the recording's (`verified`). `scripts/counterfactuals.py` (in the
  browser version, `?counterfactuals=bundle`) applies it to study bundles
  (unchanged / no orders / 5 s).
- **Lab validation harness** (`?openLoop=1`). `recordLeader` wraps the AI
  leader's controller and records its controls. `leaderControls` replaces
  it with a `ReplayController`. `scriptedCommands` plus `scriptedHold`
  re-issue the factual override log at the same ticks (ignore = no
  orders). The 20 s arm reproduces the factual run. Open-loop advantage:
  d_OL(a) = J(open-loop arm a) − J(factual). Closed-loop truth: d_CL(a) from
  policy re-runs on the same seeds (§2.13).
- **Bias correction.** Fit d_CL ≈ α + β·d_OL across operator × τ × arm
  cells (leave the target cell out) and decide on the corrected estimate.
  For human pilots α and β must be re-estimated.

## 3. Methodology

- **Determinism.** The simulation is a pure function of (seed, settings,
  per-tick pilot controls, discrete pilot actions). Recordings replay
  bit-identically, verified by a state hash (FNV-1a over tick, RNG state, and
  every ship's pose and hull). The check runs under 8 drones, lossy comms and
  scripted pilot input (`scripts/check.sh`).
- **Provenance.** Every replay, telemetry file, study bundle and Swarm Lab
  trial records its seed, settings and a simulation version fingerprint,
  `sim-<code>-cfg-<config>`: FNV-1a hashes of the source text of the
  simulation modules (`SIM_FILES` in `src/research/version.js`; UI, HUD,
  audio and input code excluded) and of `CONFIG`. A seed reproduces a run
  only under the same fingerprint; replays and the analysis script warn on a
  mismatch. Results in §4 recorded before 2026-11-28 predate the fingerprint.
  "Fly again" (same seed and settings, flown fresh) is checked to reproduce
  the same state hash under the same scripted inputs.
- **Browser math.** A run also depends on how the JavaScript engine rounds
  `Math.sin`, `cos`, `atan2`, `acos`, `exp` and `log`, which the fingerprint
  does not capture. Chromium 158's V8 takes them from LLVM libc, which rounds
  `sin`, `cos`, `acos`, `exp` and `log` correctly (exact value to the nearest
  double) but not `atan2`: about one argument pair in a million comes out one
  unit in the last place off, and one Swarm Lab trial in 5,600 (S10b, seed
  47069) depended on such a pair. glibc differs from correct rounding in
  about 1 call in 1,000, and Firefox and older Chromium versions use fdlibm,
  which is not correctly rounded either.
  In a dogfight a single last-bit difference changes the trial within
  seconds. The same seed and fingerprint can therefore give a different
  trial in another browser. Results over many seeds should agree
  statistically, but trial-for-trial comparisons need the same browser. The Python port
  (the `swarmwars` package in `src/`, see docs/PYTHON.md) uses correctly rounded math (MPFR) and
  LLVM's `atan2` algorithm, and reproduces Chromium 158 bit for bit.
- **Reproduction in Python** (2026-12-11). The Python port reruns saved browser lab batches and the
  reports built on them (`scripts/reproduce.py`). Every trial row reproduces on the fields the saved row
  carries (later versions add fields, inside nested entries too); the reports are compared line for line.
  Fully rerun: S10b (70 jobs; `followups_s10`), the staggered-attack diagnostic (60; `staggered_diag`), the
  map-rule study (62; `map_rule`, `policy_switch`, `revealed_design_point` candidates, choose and replicate)
  S8 (60 lab jobs; `followups_s8`), value of drones (`vodo`, 7; `value_of_drones envelope`; `vodc`, 10;
  `value_of_drones frontier`), adaptive hold (`aoh` and `aoh2`, 19; `adaptive_hold`), seed heterogeneity
  (`het`, 34; `seed_heterogeneity`), order switching (`osc`, 43; `order_switching`), the split-timing batch
  (`split3`, 28; `split_timing breaks`), the Boyd-cycle study (`ooda`, 25; `ooda all`), S4 (44;
  `followups_s4`, `revealed_design_point` candidates), S7 (38; `followups_s7`) and the trust batch (`trust`,
  48; `trust_calibration`): every report identical. All 43 `osc` jobs but `osc/pilot` (the uncommitted edit below) reproduce, and so do the 11
  `vod` fix and calibration jobs. The restore of the new-contact release's absence was checked on all 32
  staggered-attack designs written before it existed (`split`, `split3`, `stag`): each reproduces in full.
  *Targeted reruns* of the batches not rerun in full (S5, S6, S9, `grs`, `nc`, `ncd`, `split`, `stag`): one
  job for every design structure (the keys a query sets or sweeps, in its era) that no full rerun or first job
  had covered, 45 jobs, plus every `nc/fix_*` design: all reproduce. Two needed explaining. `nc/fix_B` showed
  the new-contact restore's first cutoff (the start of the new-contact work) was 35 minutes too early. In
  S6's early-split feint (`feintMode:3`, 20 jobs) the per-group diagnostic changed layout after the batch
  (18d2a01 lists the half that re-routes as a group of its own; the old record's group is the two merged, as
  their counts confirm), so those rows are compared without `diag`; every other field matches, and so does
  the `followups_s6` report, which reads only the diagnostic's unchanged totals.
  The first job of each of the other older batches reproduces too (S5, S6, S9, the human-trust and trust-pooled batches, the
  new-contact study and its diagnostic, the split, split-scaling, staggered and game-range-study batches).
  The queries of every batch are in `lab/queries/` (2,678 jobs in 27 batches, with when each was written).
  The six 2026-11-28 batches run without a queue script (order switching `osc`, adaptive hold `aoh` and
  `aoh2`, value of drones `vod`, `vodc` and `vodo`) were recovered from their run scripts and that day's
  session log; seed heterogeneity (`het`) had run scripts. Each reproduces in the browser at the commit that
  followed it (71dd641, 69b6a92, 8fbfbfc, aab5550) and its first job in Python at today's code, with two
  exceptions, both cases of code that was never committed: `vod/lam_*` ran the value rule with constants refit
  minutes later (λ = 0 and 40 match, every λ between differs, as the old threshold n* = 1.59·λ predicts), and
  one of 64 rows of the `osc` pilot ran a minute before an edit to the anticipatory operator's release rule.
  `vodc/lam_*` ran the per-group threshold rule before it was renamed (`droneValueThreshold`). Not rerun: the
  study bundles, which the game-layer comparisons cover instead.
  *Analysis port:* rerun on the saved browser data, every report prints as published except two numbers of
  `value_of_drones frontier` that sit on a rounding boundary (pooled win share 57% for 58%, +1.03 for +1.02
  drones): the NumPy port's exactly rounded mean (`statkit.mean`) differs there from the naive sum the report
  was written with. Neither number is quoted in FINDINGS or here.
  Batches written before a default changed need the settings that restore it (ce3536f: `openingHold:0,
  openingHoldMode:0`; 3c98aa2: `splitNewAxis:0,maxAxes:3,retaskLead:0`; f4e33cc: `swarmExit:0`; the
  new-contact release, `splitNewContact:0`). The data rows carry no simulation version, so the write time
  dates a batch, which can mislead near a commit: the new-contact release came in off by default (ebc9e04,
  2026-11-29 01:11) and became the default in e77a199 (02:30), but the batches between them already ran it,
  so its restore uses ebc9e04's time. It acts only where a group arrives late: the staggered scenario of
  `vodo` (38 of its 120 rows, all threat-aware) and the new-contact study's own baselines (`nc/fix_*`, run
  00:40–01:01, before the option was committed) need it. *Lesson learned:* the lab's
  `splitNewAxis` setter turns the threat-aware split on, even at 0, and a query's `set=` applies before its
  sweep, so a swept split key (`splitFilter`, `splitGate`) reshapes the split after it. Added to a design
  without a split, `splitNewAxis:0` changed the experiment (the S8c batch looked as if it no longer
  reproduced); the script therefore applies it after the sweep and only where the split is on.
  *Lesson learned:* V8's `Math.atan2` is not correctly rounded (see Browser math); with correctly rounded
  `atan2` one S10b trial in 5,600 diverged. *Lesson learned:* without gmpy2 the port falls back to the
  platform's libm and drifts from the browser within seconds (a game-range batch differed in 50 of 120
  rows); `scripts/reproduce.py` therefore refuses to run without it.
- **No matrix products in the simulation** (2026-12-21). The vectorized locust boids summed neighbours with `@`,
  which OpenBLAS computes differently by CPU: its AVX-512 code and its other code differ in the last bit, which a
  long fight amplifies (the golden tests failed on a CI runner this way). The sums now use `np.einsum`. Seeds play
  different battles than between 2026-12-16 and this change; golden files regenerated.
- **Numerics: NumPy and SciPy** (2026-12-16). The simulation's math and random numbers, and the lab's
  statistics, moved from browser-exact code to NumPy and SciPy. Before, `core/jsmath.py` gave V8's `Math`
  results bit for bit (correctly rounded through gmpy2/MPFR; `atan2` and `hypot` repeating V8's algorithms) and
  `core/rng.py` was the browser's mulberry32. Now `core/npmath.py` calls NumPy's ufuncs on single numbers (keeping
  JavaScript's out-of-domain results: `log(0)` = −∞, `acos` outside [−1, 1] = NaN), `core/rng.py` is NumPy's
  PCG64 with keyed streams seeded by `SeedSequence(world seed, spawn key = the key's bytes)`, and the lab's mean,
  SD, Wilson interval, exact McNemar test and t critical values are NumPy's and SciPy's. The analysis scripts'
  bootstraps and permutations draw from `np.random.default_rng(seed)`, and `statkit`'s sums are NumPy's.
  *Critical values* (2026-12-18). The analysis scripts' typed-in constants were replaced by SciPy's
  quantiles. The normal ones went from 1.96 to `stats.norm.ppf(0.975)`. The t approximations became
  `stats.t.ppf(0.975, n − 1)`; they had been 2.02 / 2.0 / 1.98, the three-entry tables and `1.96 + 2.4/df`.
  map_rule's co-primary 2.241 became `stats.norm.ppf(1 − 0.025/2)`, and revealed_lambda's χ² cut 3.841 became
  `stats.chi2.ppf(0.95, 1)`. Each interval keeps its distribution (normal or t). Over the 52 report commands
  of `lab/queries/README.md`, 87 printed lines changed, in 12 reports. The largest change was 0.2, and no
  interval moved across zero. The remaining built-in `sum()` calls became NumPy (`statkit.count` / `total`,
  `npmath.count` / `int_sum`). With the critical values held fixed, every report, the golden outputs and
  the lab's trials were byte-identical. On 2026-12-19 the last hand-written float sum in the simulation went
  too: the cluster weights of the squad's screen allocation are now summed by `npmath.total`. NumPy adds
  fewer than eight values left to right, as the loop did. The regenerated golden outputs differ only in their
  fingerprint (`CANON`). The summary statistics computed by hand moved to NumPy the same day:
  - the collective-motion order parameters (`swarm/metrics.py`), now on N × 3 arrays;
  - the lab's wing record;
  - the game's damage-taken sum and mean proposal latency;
  - the raw NASA-TLX score;
  - the stick RMS.

  These measure a run and never feed back into it. Battles and outcomes are unchanged, and a Swarm Lab batch
  writes byte-identical files. In the regenerated golden outputs, 83 order-parameter values changed, all in
  the trace or in lab wing sums, by at most 5.4·10⁻¹⁶ relative (NumPy's summation order). Nothing else
  changed but the fingerprint. The per-agent sums inside the simulation's own decisions (boids, drone
  separation, the simulated operator's group centroids) are still plain arithmetic on 3-vectors. The locust
  boids got a vectorized alternative the same day, the synchronous update `flockSnapshot` (§2.5), off by
  default: computing the sums for the whole flock at once needs a common snapshot, which changes the update
  order, so it is a model option validated with the lab rather than a drop-in replacement. On 2026-12-20 the
  drones' formation separation got the same treatment (`wingSnapshot`, §2.6), both became the default after
  a second validation batch, and the golden outputs were regenerated (the sequential mode stays pinned by
  one golden lab case with `boidsSnapshot` = 0). `scripts/reproduce.py` restores the sequential update for
  batches written before the change. The simulated operators' locust-group centroids moved to NumPy too
  (`experiment._centroid`, the rows summed in order): bit-identical, the lab's files byte for byte.
  *Checks, with only the math changed* (the old generator kept for the inputs, against the browser trace):
  - Single functions agree to 2.6·10⁻¹⁶ relative (one ulp). `clamp`, `lerp`, `damp_factor`, `smoothstep` and
    `segment_sphere` agree to 2.6·10⁻¹⁵.
  - The flight model and pilot are identical over 7,200 ticks.
  - The three 40 s fights and five wing fights of the trace stay within 10⁻⁶ relative at every snapshot,
    with the same shot and missile counts.
  - One display string changed: 1.25 g prints as "1.2 g" (exact halves now round to even).
  *Checks of the statistics on identical inputs* (the trials of the 65 golden lab designs):
  - Means, SDs, rates and McNemar p-values: equal, or within 6·10⁻¹⁵.
  - Wilson bounds: within 4·10⁻⁵ relative (z = 1.959964 instead of 1.96).
  - Paired t-intervals with more than 31 pairs: up to 4 % wider. The browser's table stopped at 30 df and
    used 1.96 beyond; SciPy's t is exact (2.04 at 31 df).
  The random numbers are new, so a seed now plays a different battle: individual trials and seeds do not
  carry over, and earlier results reproduce statistically, not trial for trial (exact reproduction needs commit
  a3de28c).
  *Machines.* NumPy picks its code by CPU at run time. Its AVX-512 versions of `exp`, `log`, `tan`,
  `atan`, `asin`, `acos` and `arctan2` differ from the AVX2 and SSE versions by one ulp for 0.05–9 % of
  arguments (30,000 uniform arguments each; `sin`, `cos`, `sqrt`, `hypot` and array arithmetic agree), while
  the AVX2 and SSE versions agree with each other, on NumPy 2.3.5 and 2.5.5 alike. In a fight these one-ulp
  differences grow: two 40 s wing fights of the trace differed by 2·10⁻⁵ relative after 38 s, and 35 golden
  comparisons failed a 10⁻⁶ tolerance. The golden outputs (`tests/golden/`, regenerated by
  `scripts/rebaseline.py`) are therefore made and checked with the AVX-512 code switched off
  (`NPY_DISABLE_CPU_FEATURES`, set by `tests/__init__.py`), and compared to a relative tolerance (10⁻¹² for
  single functions, 10⁻⁶ for runs; `tests/canon.py`) to absorb what remains (NumPy and libm versions). The
  game and the lab run with whatever the CPU offers: a seed reproduces a battle on the same machine, and
  results agree across machines statistically. The seed-quality checks under Replication across seed sets
  were made with mulberry32 and repeated on PCG64 (2026-12-17, below).
  *Statistical check of the findings* (2026-12-17). A seeded sample of the batches behind the findings was
  rerun with the new code: whole jobs drawn at random (seed 20261217) from each of the 26 batches in
  `lab/queries/` with lab jobs, until each had at least 10 % of its trials. That gave 268 jobs and 28,969
  trials. `scripts/compare_batches.py` compared every cell with the saved browser data:
  - win and loss rates (Fisher's exact test);
  - mean time, leader damage and drones lost (Welch's t-test);
  - each cell's paired effect against its file's first cell, the quantity the findings report (Welch's
    t-test on the paired differences).
  Of 4,196 tests, 3.7 % had p < 0.05 (5 % expected by chance), and Benjamini–Hochberg at 5 % flagged none.
  By kind: rates 2.0–2.6 %, levels 4.2–5.1 %, effects 1.9–5.0 %.
  The rate tests and the win effect fall short of 5 % because those tests are discrete and conservative,
  which is also why a Kolmogorov–Smirnov test of their p-values against U(0, 1) rejects.
  The smallest p-values:
  - `vod/lam_A8` (drones lost, p = 1.0·10⁻⁴): the `vod/lam_*` jobs ran on constants that were never
    committed (lab/queries/README.md).
  - `osc/b1040_op3_tau0` (time to end, p ≈ 3–7·10⁻⁴ in its three cells): the cells share one seed set, so
    this is one draw, and the file's paired effects agree.
  The findings therefore stand with NumPy's random numbers and math.
- **Common random numbers.** Every agent and subsystem has its own keyed RNG
  stream, so a seed is a true paired replicate across conditions. *Lesson
  learned:* a single shared stream made comms conditions appear to differ
  (90% vs 50% wins). With CRN those differences vanished. Any new stochastic
  component must get its own stream.
- **Replication across seed sets** (added after the trust-calibration
  experiment, §4). Independent seed sets can disagree by more than their
  within-set CIs suggest. Effects under about 20 J from one seed set are
  provisional, and important claims are re-checked on an independent set
  (`seedBase`). RNG checks over 20,000 consecutive seeds (block χ²/df ≈ 1.0,
  correlations between neighbouring seeds within ±0.01 for the world RNG and
  every per-agent stream) found no defect in mulberry32. Repeated on NumPy's
  PCG64 (2026-12-17; `scripts/analyze.sh rng_checks`, the first 64 draws of
  the world RNG and 19 keyed streams for seeds 1–20,000; SE of r 0.007):
  χ² per block of 1,000 seeds, mean χ²/df 0.995 over 400 blocks;
  neighbouring-seed correlations (draws 0–7) within ±0.017; correlations
  between streams of one seed (first draw and draws 2–4) within ±0.022;
  lag-1 autocorrelation within ±0.002; Benjamini–Hochberg at 5 % flags none
  of the 1,340 tests, and each family's p-values pass a KS test against
  U(0, 1) (p ≥ 0.37). A dedicated test (§4, seed heterogeneity) found no
  structure: neither run order, seed contiguity nor seed magnitude matters,
  and spread across 31 fresh blocks matches chance. Rerun on PCG64 it gives
  the same answers (§4, Recheck on NumPy's PCG64). The earlier
  disagreement is attributed to sampling noise (per-seed SD of a paired
  ΔJ ≈ 74, so SE ≈ 12 J per 40 seeds) and selection of
  extreme cells. Rule: confirm any effect picked out of a grid on a fresh
  seed set decided in advance. Lab options `seedStride` (spread-out seeds)
  and `seedOrder=reverse` remain available as checks.
- **Paired inference** (Swarm Lab). McNemar's exact test is used for binary
  outcomes and paired t-intervals for continuous ones, both against a baseline
  cell. Wilson intervals are used for proportions.
- **Human studies** (study mode):
  - Within-subjects 2×2 (autonomy × comms).
  - Williams balanced Latin square, so each condition appears once per
    position and first-order carryover is balanced.
  - Fixed per-position seeds, so every participant faces the same engagements.
  - Raw NASA-TLX after each trial.
  - A complete replay per trial enables post-hoc metrics.
  - Analysis: `analysis/analyze_study.py`.
- **Workload measures** (three complementary families per trial):
  - **Subjective:** Raw NASA-TLX.
  - **Supervisory:** operator commands/min, proposal response latency, and
    approval, veto and expiry counts.
  - **Manual control:** computed from the recorded stick signal. Stick RMS
    per axis, the fraction of time the stick is deflected, and stick reversals
    per minute (direction changes larger than 0.1 with hysteresis), a classic
    aviation workload index. These are in `result.control` in study bundles
    and in the debrief.
- **AI proxy caveat.** Swarm Lab replaces the human with a FighterAI leader at
  skill 0.6. Results describe the swarm and policy under a competent but
  non-strategic leader. They do not predict human performance, which is what
  study mode is for.

## 4. Preliminary results (Swarm Lab, n = 16 paired seeds per cell)

| Scenario (8 drones) | Defend | Attack | Auto |
|---|---|---|---|
| 6 raiders: win | 81% [57–93] | 100% [81–100] | 100% [81–100] |
| 6 raiders: time-to-win | 126 s | 69 s | 61 s |
| 2 raiders + 16 locusts: win | 56% [33–77] | 50% [28–72] | 62% [39–82] |

**Paired, against Defend, with 6 raiders.**
- **Attack:** Δtime −67.6 s [−93.5, −41.7]; Δleader damage +14.2 [+4.2, +24.3].
- **Auto:** Δtime −75.5 s [−97.8, −53.3]; Δleader damage +16.1 [+6.7, +25.5].

This is a robust **speed-vs-protection tradeoff**.

**C2 (auto, mixed threat).** Ideal 62% [39–82], degraded 81% [57–93],
contested 88% [64–97]. The CIs overlap. Range sweeps from 300 m to ∞ were
flat (75–81%). The hypothesis that latency damps the adaptive policy's order
switching is untested.

**Crewed–uncrewed asymmetry.** Drones are rarely lost to raiders
(≤ 0.4 per engagement). Raider accuracy against 20 g, 3.5 m-radius drones is
low, while drones carry most of the kills (≈ 90% of raider kills).

**Swarm-size scaling (defend vs 2 raiders + 32 locusts, n = 12).** Win rate
by drone count: 0 → 0%, 4 → 8%, 8 → 8%, 12 → 17%, 16 → 25%, 24 → 25%,
with drone kill share at only 3–20%. Dogfight-style engagement saturates
against kamikaze swarms.

**Latency as damping: not supported.** With auto at 8 drones and latency
swept from 0 to 3 s, win rate was flat at 62–69%. The policy switched orders
only about 3 times per engagement, too rarely for C2 latency to matter.

**Screening (interposition) vs swarms (12 drones, 2 raiders + 32 locusts,
n = 20 paired).**

| | Defend | Screen | Auto (defend vs swarm) | Auto (screen vs swarm) |
|---|---|---|---|---|
| leader loss | 70% [48–85] | **5% [1–24]** | 85% [64–95] | 45% [26–66] |
| leader damage | 198 | 41 | 207 | 160 |
| drones lost | 0.2 | 3.7 | 0.1 | 1.8 |
| wins | 10% | 0% | 5% | 15% |

- **Screen vs Defend:** survival discordance 13/0, McNemar p < 0.001;
  Δdamage −156.6 [−192.5, −120.7]; Δtime +126.8 s (fights time out).
- **Auto (screen) vs Defend:** survival 5/0, p = 0.062. Against raiders only,
  the two auto variants are identical (Δ = 0), so the change is free there.
- **Interpretation:** interposition converts drones into a sacrificial
  shield, which maximizes human survival at the cost of drone attrition and
  mission completion. This is a clean survival-vs-effectiveness Pareto
  tradeoff and a natural axis for operator preference studies.

**LOA spectrum (12 drones vs 2 raiders + 24 locusts, n = 20 paired, simulated
operator median 2.5 s, p_accept = 0.8).** Relative to manual Defend:
- Consent: Δdamage −28.5 [−51.8, −5.2]; loss 60% → 35%.
- Veto: identical to consent here, because the operator answers within the
  veto window.
- Adaptive (screen vs swarm): Δdamage −82.8 [−123.3, −42.3]; loss 30%.

More automation gives more protection, a dose-response.

**Operator latency sweep (consent vs veto).** At a 12 s median response:
- Consent degrades to the manual baseline (loss 60%, damage 204).
- Veto retains part of the benefit (loss 50%, damage 187, 2.1
  auto-executions per engagement).

This direction matches the LOA literature (veto is more robust to slow or
overloaded operators). Intervals are wide, so it is not yet significant.
The human study should include an LOA factor to test it with real operators.

**Screen geometry sweep (12 drones, 2 raiders + 32 locusts, flak on).**
Sweepable as `screenRange` and `screenSpacing` in the Swarm Lab.

| Screen range R | 220 m | 300 m | 400 m | 500 m | 650 m |
|---|---|---|---|---|---|
| Adaptive: pilot damage (n = 40) | 114 | 92 | 55 | **2** | 3 |
| Adaptive: win | 88% | 100% | 92% | 100% | 100% |
| Adaptive: pilot lost | 10% | 0% | 0% | 0% | 0% |
| Screen (pre-deployed): pilot damage (n = 20) | 5 | 18 | 51 | 33 | — |

- **Adaptive, paired against R = 220 (n = 40):** Δdamage at 500 m −113.0
  [−132.7, −93.2]; at 400 m −59.2 [−77.8, −40.7]; at 300 m −22.1
  [−35.0, −9.1]. Survival discordance 4/0 at every R ≥ 300 m. Time to win
  unchanged.
- **Mechanism (trace of 20 seeds).** At R = 220 m all pilot damage came from
  locusts during the screen (104 per trial), and flak killed locusts at a
  median of 158 m from the pilot. At R = 500 m, kills happened at a median of
  384 m and no locust reached the pilot. The adaptive policy deploys the
  screen reactively from escort formation at t ≈ 2.5 s; the first kill comes
  at t ≈ 5 s.
  With R = 220 m, the wing's mean depth along û at the first kill was −26 m
  (still level with the pilot); with R = 500 m it was +121 m, and +332 m at
  10 s. A farther slot gives a larger formation error, so the P-law drives a
  faster outward transit, and it moves the engagement boundary (slot + 420 m)
  outward, so defense starts deeper.
- **Pre-deployment reverses the optimum.** Pure-Screen lab trials spawn the
  drones already on their slots. A pre-deployed screen works best close in
  (5 damage at 220 m vs 33 at 500 m), consistent with angular coverage: the
  12-drone disk (radius ≈ 118 m) subtends ±28° at 220 m but only ±13° at
  500 m. In play, screens are ordered reactively, so 500 m is the default.
- **Disk spacing s = 15–75 m had no detectable effect** (Screen damage 0–12;
  adaptive 80–121, wins 85–95%) at R = 220 m.
- **Design implication:** optimal interposition geometry depends on the
  deployment dynamics, not geometry alone.

**Two-stage screen: not supported.** Optional schedule (`Squad.screenHold`,
`screenContractAfter`, `screenContractTime` = 3 s): deploy at R = 500 m, then
after T s ramp linearly to a hold range R_h. Adaptive policy, n = 40 paired
against single-stage 500 m. Lab `set=` holds parameters fixed across cells.

- **Baseline scenario (12 drones, 32 locusts): ceiling.** Single-stage 500 m
  already gives pilot damage 2, 0% loss, 100% wins. For T ≥ 6 s every
  two-stage cell was identical in damage (Δ = 0.0); at T = 15 s the trials were
  identical outright, because the swarm is destroyed before the contraction
  starts. Contracting at T = 3 s, before contact, was slightly worse (damage 9
  at R_h = 220 m; Δ +7.7 [−2.2, +17.5]).
- **Harder scenario (8 drones, 2 raiders + 48 locusts).** The single-stage
  range effect replicates strongly: 500 m vs 220 m gives pilot lost 5% vs 75%
  (survival discordance 29/1, McNemar p < 0.001), damage 41 vs 200, and wins
  38% vs 10% (12/1, p = 0.003). Two-stage results, Δpilot damage vs 500 m:

  | Hold R_h | 400 m | 300 m | 220 m |
  |---|---|---|---|
  | T = 6 s | −2.4 [−15.5, +10.7] | −5.2 [−13.9, +3.4] | −9.4 [−18.8, −0.1] |
  | T = 10 s | −2.9 [−12.2, +6.5] | −2.4 [−14.5, +9.7] | **+17.6 [+1.7, +33.4]** |

  No survival differences (all discordances ≤ 1). The one marginal benefit
  (T = 6 s, R_h = 220 m) came with fewer wins (22% vs 38%, 3/9, p = 0.146),
  would not survive correction for six comparisons, and reversed sign at
  T = 10 s.
- **Interpretation.** The coverage argument for contracting did not
  materialize. Likely reasons: the swarm attacks along one axis that the
  threat-axis tracking keeps the disk aimed at, and contracting also pulls the
  engagement boundary (slot + 420 m) back toward the pilot, giving up the depth
  that made 500 m work. Single stage at 500 m stays the default (screenHold =
  null). Coverage may matter against multi-axis or staggered attacks, which
  the current scenarios do not produce.

**Multi-axis attacks (adaptive screen at R = 500 m, 2 raiders, n = 40
paired; axes evenly spaced through 360°).**

*Cost of multi-axis attack (single screen):*

| Scenario | 2 axes vs 1 | 3 axes vs 1 |
|---|---|---|
| 12 drones, 36 locusts: Δpilot damage | +13.9 [+0.7, +27.2] | +44.9 [+26.3, +63.4] |
| 12 drones, 36 locusts: wins | 100% → 85% (6/0, p = 0.031) | 100% → 85% (6/0, p = 0.031) |
| 8 drones, 48 locusts: Δpilot damage | +12.2 [−18.5, +42.8] | +79.7 [+44.8, +114.5] |
| 8 drones, 48 locusts: pilot lost | 5% → 12% | 5% → 15% (6/2, p = 0.29) |

The single screen copes with symmetric threats by tracking the
1/d-weighted mean bearing, which swings toward the nearest group, so it
services groups one at a time.

*Split screen vs single screen, 3 axes:*

| Wing vs swarm | Drones per disk | Δpilot damage | Wins single → split | Pilot lost | Drone kill share | Drones lost |
|---|---|---|---|---|---|---|
| 12 vs 36 | 4 | −22.5 [−42.4, −2.6] | 85% → 85% | 0% → 0% | 74% → 61% | 1.0 → 2.2 |
| 8 vs 48 | 2.7 | −37.4 [−68.5, −6.2] | 30% → 10% (12/4, p = 0.077) | 15% → 8% | 52% → 33% | 2.4 → 5.6 |
| 12 vs 48 | 4 | −31.1 [−56.8, −5.3] | 57% → 50% | 10% → 5% | 67% → 46% | 1.3 → 4.1 |
| 18 vs 48 | 6 | −42.5 [−70.8, −14.1] | 65% → 75% | 15% → 2% (6/1, p = 0.125) | 73% → 64% | 1.1 → 2.5 |

- **Other conditions.** 2 axes, 12 vs 36: Δ −10.3 [−23.9, +3.2]. 2 axes,
  8 vs 48: split was worse (Δ +25.2 [−10.3, +60.7]; wins 30% → 12%, 9/2,
  p = 0.065), since each disk then faces 24 locusts with 4 drones. Staggered
  3-axis waves (12 vs 36): stagger 10 s, Δ −11.6 [−28.3, +5.2]; stagger
  20 s, Δ −10.3 [−23.3, +2.6]. Staggering lets the single screen service
  waves in turn, which shrinks the split's advantage.
- **No survival comparison reached significance**; the pilot-damage benefit
  at 3 axes replicated in all four scenarios.
- **Interpretation.** Splitting converts a serial defense (one disk swinging
  between groups) into a parallel one. It always shortens the path from
  threats to the pilot, but it divides fire. With few drones per disk each
  sub-screen is overmatched, so drones die and kills drop. This is consistent
  with Lanchester's square law for aimed fire, where effectiveness grows with
  the square of the concentrated force. The win cost fell as drones per disk
  rose (−20 points at 2.7, −7 at 4, +10 at 6). A split rule gated on drones
  per cluster (for example split only when each disk gets ≥ 5) is the natural
  adaptive policy and the next test.

**Drone–pilot collisions and the safety layer (n = 40 paired, ship
collisions on).**

| Scenario | Fights with a contact, off → on | Contacts / fight | Near misses / fight | Wins | Pilot damage |
|---|---|---|---|---|---|
| Attack, 8 drones vs 6 raiders | 35% → **0%** | 3.2 → 0 | 3.8 → 0 | 88% → 92% | 51 → 44 |
| Defend, 8 vs 6 raiders | 22% → **0%** | 2.6 → 0 | 2.6 → 0 | 48% → 35% | 16 → 11 |
| Defend, 12 vs 2 raiders + 32 locusts | 22% → **0%** | 2.3 → 0 | 3.4 → 0.1 | 72% → 78% | 101 → 111 |
| Adaptive (screen), 12 vs 2 + 32 | 0% → 0% | 0 → 0 | 1.3 → 0.1 | 100% → 100% | 2 → 0 |

- Fights with any contact: 14/0, 9/0 and 9/0 discordant pairs (McNemar
  p < 0.001, 0.004, 0.004). Near misses fell in every scenario (each paired
  CI excludes zero). No win, survival, time or pilot-damage difference was
  significant (largest: defend vs raiders, wins 14/9, p = 0.41; kill share
  86% → 72%).
- Without the layer, contacts happened almost entirely in combat mode, where
  drones use the dogfight AI that ignores the leader. The worst relative
  speed at contact was 223 m/s. Formation keeping's soft 22 m repulsion
  mostly worked; screening kept drones hundreds of metres out.

**Keep-out radius sweep (Δ vs R = 40 m, n = 40 paired).**

| R | Defend vs 6 raiders: Δpilot damage | Defend vs swarm: Δpilot damage | Defend vs swarm: pilot lost |
|---|---|---|---|
| 15 m | +1.2 [−13.3, +15.7] | +5.6 [−8.7, +19.9] | 5% |
| 25 m | −7.9 [−18.8, +3.0] | +0.1 [−12.8, +13.1] | 2% |
| 40 m | — | — | 8% |
| 60 m | +20.0 [+2.1, +37.9] | +25.4 [+9.0, +41.8] | 15% |
| 100 m | +36.0 [+16.7, +55.3] | +57.5 [+42.4, +72.7] | **32%** (11/1, p = 0.006) |

- Every radius prevented all contacts; 15 m still allowed about 2.3 passes
  within 25 m per fight. 25–40 m is the sweet spot. Larger bubbles keep
  defenders away from the threats closest to the pilot: a safety-versus-
  protection trade-off. 40 m stays the default as margin for a human pilot,
  whose manoeuvres the straight-line look-ahead cannot predict.
- Hold fire (on vs off, defend vs swarm): no measurable difference (wins 1/1,
  Δdamage −1.8 [−4.8, +1.2]).
- With collisions on and the layer on, the earlier headline results are
  unchanged where checked (adaptive screen vs swarm: pilot damage 2 → 0,
  100% wins).

**Gated split rule (adaptive screen at 500 m, 2 raiders + 48 locusts,
n = 40 paired; ship collisions and the safety layer on).** Gates
N ∈ {3, 4, 5, 6} drones per disk against single screen (−1) and always split
(0), at 2 and 3 attack directions and 8, 12 and 18 drones.

*3 directions* (pilot damage / drones lost / wins / pilot lost):

| Policy | 8 drones | 12 drones | 18 drones |
|---|---|---|---|
| Single screen | 122 / 2.8 / 18% / 18% | 83 / 2.2 / 60% / 12% | 73 / 2.4 / 72% / 10% |
| Always split | **70** / 5.9 / 12% / 10% | 63 / 5.0 / 50% / 5% | 46 / 3.7 / 68% / 2% |
| Gate 3 | 108 / 3.7 / 28% / 10% | 62 / 5.1 / 48% / 5% | 50 / 3.6 / 75% / 2% |
| Gate 4 | 107 / 3.4 / 32% / 10% | 60 / 5.0 / 48% / 5% | 49 / 3.8 / 75% / 2% |
| Gate 5 | = single | 77 / 3.0 / 45% / 10% | 52 / 4.3 / 60% / 2% |
| Gate 6 | = single | 89 / 2.9 / 50% / 8% | 47 / 4.1 / 68% / 2% |

Δpilot damage vs single screen (95% CI):

| Policy | 8 drones | 12 drones | 18 drones |
|---|---|---|---|
| Always split | −51.9 [−77.2, −26.6] | −20.2 [−45.3, +4.9] | −27.6 [−57.6, +2.4] |
| Gate 3 | −14.3 [−30.0, +1.5] | −21.4 [−43.2, +0.4] | −23.3 [−53.3, +6.8] |
| Gate 4 | −15.3 [−32.0, +1.4] | −23.2 [−46.2, −0.1] | −24.3 [−54.2, +5.5] |
| Gate 5 | 0 (identical) | −6.4 [−23.8, +11.0] | −21.3 [−50.8, +8.2] |
| Gate 6 | 0 (identical) | +5.8 [−9.1, +20.7] | −26.2 [−55.5, +3.0] |

- **The gate selects; it doesn't blend.** With 8 drones, gates 5–6 never
  allow a split (identical to single). Gates 3–4 allow only two-way splits
  (4 + 4), recovering a third of always-split's damage reduction
  (−15 vs −52) at about half its extra drone losses (3.4–3.7 vs 5.9 lost).
  With 18 drones every gate allows the three-way split (6 per disk), so all
  behave like always-split.
- **Pilot survival** improved in the same direction everywhere a split was
  allowed (single 10–18% lost vs 2–10%), but no single cell was significant.
  Pooled over the three wing sizes: always split 14 vs 5 discordant fights
  (exact p = 0.064); gate 4: 12 vs 3 (p = 0.035, not corrected for five gate
  values). Wins: no difference (pooled gate 4: 23 vs 21).
- **Split fights last longer** at 12 drones (+27 to +40 s, every CI excluding
  zero), consistent with diluted fire.
- **2 directions:** no split variant changed damage, wins or survival
  significantly at any wing size (largest: gate 4 with 8 drones, Δ −18.6
  [−40.5, +3.3], wins 25% → 12%, 7/2, p = 0.18). The single screen copes with
  two groups by swinging between them.
- **Compared with the ungated split results above** (measured before ship
  collisions and the safety layer), the protective effect of splitting
  against three directions is smaller now: significant only with 8 drones.
- **Interpretation.** Splitting buys pilot protection with drone attrition
  and slower fights; a drones-per-disk threshold only decides, by wing size,
  whether to buy it. A better rule would condition on the threat (how many
  directions, how close, how big each group is) or on the value placed on
  drones, not on drone count alone. The split stays off by default. The most
  promising candidate (gate 4, three or more directions) needs a dedicated
  confirmatory test with more seeds.

**Threat-aware split rule (adaptive screen at 500 m, 2 raiders + 48 locusts,
n = 40 paired, collisions and safety layer on).** Scenarios: A = 3 even
groups arriving together (8, 12, 18 drones); E = 3 groups 50/25/25 %;
B = 3 even groups staggered 10 s; C = main group 70 % + two 15 % groups;
D = 2 even groups (12 drones unless noted).

*Pilot damage / drones lost / wins:*

| Scenario | Single screen | Always split | Gate 4 | Threat-aware | Urgency only |
|---|---|---|---|---|---|
| A, 8 drones | 122 / 2.8 / 18% | 70 / 5.9 / 12% | 107 / 3.4 / 32% | 73 / 5.0 / 18% | 77 / 5.8 / 12% |
| A, 12 | 83 / 2.2 / 60% | 63 / 5.0 / 50% | 60 / 5.0 / 48% | **48** / 3.8 / 62% | 53 / 5.2 / 45% |
| A, 18 | 73 / 2.4 / 72% | 46 / 3.7 / 68% | 49 / 3.8 / 75% | 35 / 3.0 / 80% | **32** / 3.1 / 88% |
| E (50/25/25) | 56 / 2.8 / 62% | 39 / 5.0 / 55% | 44 / 3.6 / 60% | 30 / 4.0 / 70% | **28** / 4.6 / 72% |
| B (staggered) | 47 / 2.6 / 68% | **24** / 2.8 / 75% | 42 / 2.7 / 72% | 55 / 2.5 / 75% | 26 / 3.2 / 70% |
| C (70/15/15) | 33 / 2.0 / 72% | **14** / 4.1 / 78% | 35 / 2.4 / 65% | 31 / 2.6 / 72% | 17 / 4.7 / 65% |
| D (2 groups) | 15 / 3.0 / 65% | 22 / 5.1 / 62% | 30 / 4.6 / 75% | 22 / 4.2 / 72% | 16 / 5.2 / 62% |

*Threat-aware vs single screen (Δpilot damage):* A8 −49.8 [−75.4, −24.2];
A12 −35.6 [−58.5, −12.7]; A18 −38.1 [−63.2, −12.9]; E −25.6 [−48.1, −3.0];
B +7.7 [−10.1, +25.4]; C −1.1 [−14.3, +12.1]; D +7.3 [−10.9, +25.6]. Pilot
survival pooled over A8, A12, A18, E: 15 vs 3 discordant fights (exact
p = 0.008).

*Threat-aware vs always split (paired):*

| Scenario | Δpilot damage | Δdrones lost | Wins (always-only / threat-only) |
|---|---|---|---|
| A, 8 | +2.1 [−20.8, +25.0] | −0.90 [−1.62, −0.18] | 3 / 5 |
| A, 12 | −15.4 [−36.3, +5.4] | −1.23 [−2.28, −0.17] | 7 / 12 |
| A, 18 | −10.5 [−26.0, +5.1] | −0.72 [−1.72, +0.27] | 6 / 11 |
| E | −9.4 [−22.0, +3.2] | −0.97 [−2.21, +0.26] | 5 / 11 |
| B (staggered) | **+31.1 [+8.5, +53.6]** | −0.35 [−0.99, +0.29] | 7 / 7 |
| C (decoys) | **+17.3 [+2.6, +32.0]** | −1.52 [−2.49, −0.56] | 7 / 5 |
| D | −0.5 [−26.0, +25.1] | −0.93 [−2.06, +0.21] | 7 / 11 |

Pooled wins over A8, A12, A18, E: 21 vs 39 (p = 0.027).

*Ablation: urgency allocation only (filters off) vs always split:* Δpilot
damage A8 +6.2 [−10.9, +23.2]; A12 −10.4 [−27.4, +6.7]; A18 −13.2
[−22.5, −3.9]; E −11.1 [−21.1, −1.1]; B +2.2 [−11.6, +16.1]; C +2.6
[−6.2, +11.4]; D −6.9 [−24.8, +11.0]. Drones lost: no difference anywhere
(−0.57 to +0.62, all CIs include zero). Wins: A18 8 vs 0 (p = 0.008), E 9 vs
2 (p = 0.065); pooled over all seven 51 vs 45 (p = 0.61).

- **Two separable mechanisms.** (1) *Allocation:* weighting drones by urgency
  n/τ with a minimum per disk is never worse than size-proportional
  splitting and better in two of seven scenarios, at no extra drone cost.
  (2) *Selection* (whether to split, and for which groups): the filters that
  ignore later waves and small groups saved drones (up to 1.5 per fight) but
  let those groups reach the pilot. Staggered waves did *not* get serviced in
  turn by a single screen as hypothesized: splitting still protected better.
  Selection therefore moves along the same protection ↔ drone-attrition
  frontier as the drones-per-disk gate.
- **Practical rule.** When the pilot's protection is the priority, split by
  urgency with no filters (`splitRule` 4). When drones are scarce, the full
  threat-aware rule keeps most of the protection in simultaneous attacks and
  loses fewer drones. An explicit value per drone λ (pilot damage vs drone
  loss) would choose between them formally; that is the natural next model.
- Parameters were fixed before running; scenario C's decoy share (15 %) is
  below the 20 % significance threshold by design, so C tests exactly the
  filter's assumption that small groups can be ignored. It can't.
- The always-split, gate-4 and single-screen cells reproduce the
  gated-split experiment exactly (same seeds, same code paths), confirming the
  new code left the existing rules unchanged.

**Value of drones (adaptive screen at 500 m, 2 raiders + 48 locusts,
n = 40 paired, collisions and safety layer on; scenarios A8, A12, A18, E, B,
C and D as in the threat-aware experiment).** Objective
J(λ) = E[D] + λ·E[L]. Analysis: `analysis/value_of_drones.py` on per-trial
rows from `LAB_TRIALS=file scripts/lab.sh …` (now `scripts/lab_py.sh … --out DIR`, labtrials.json).

*Fixed policies, means over the 7 scenarios (D / L / pilot lost):*

| Policy | Seeds 1001–1040 | Seeds 2001–2040 |
|---|---|---|
| Single screen (`splitRule` 0) | 61.3 / 2.54 / 7.9% | 69.8 / 2.44 / 8.9% |
| Threat-aware (3) | 42.0 / 3.56 / 4.3% | 47.2 / 3.40 / 3.2% |
| Urgency split (4) | 35.5 / 4.55 / 2.5% | 40.9 / 4.39 / 2.1% |

*Pooled break-even λ* = ΔD/ΔL* (paired bootstrap over seeds within
scenarios, 2000 draws): urgency → threat-aware 6.5 [0.6, 13.6] | 6.4
[−0.6, 14.1]; threat-aware → single 18.8 [10.6, 29.9] | 23.5 [15.1, 33.9];
urgency → single 12.8 [8.8, 17.7] | 14.8 [10.4, 19.4]. Per-scenario
envelopes did not replicate (e.g. D: single best for all λ on set 1, urgency
best up to 8.5 on set 2; B: urgency up to 37 vs threat-aware up to 52).
Pilot-loss form J = P(lost) + μ·L: break-even 29–55 drones per pilot life
(set 1) and 17–93 (set 2), which is an order-of-magnitude estimate only,
because pilot losses are rare.

*Calibration of the per-group rule* (seeds 2001–2040, 12 drones, 3 groups,
side group m = `swarmSideShare`·48; cover all = `splitMinN` 1 vs skip side
group = `splitMinN` m + 1; paired, damage avoided / extra drones lost by
covering):

| m | Without commitment | With commitment |
|---|---|---|
| 4 | −2.5 [−13.2, +8.1] / +0.60 [−0.33, +1.53] | −4.8 [−15.6, +6.0] / +0.62 [−0.35, +1.60] |
| 8 | +4.0 [−7.0, +15.1] / +0.80 [−0.05, +1.65] | +15.3 [+1.5, +29.1] / +0.82 [−0.05, +1.70] |
| 12 | +5.4 [−10.1, +20.9] / +0.45 [−0.50, +1.40] | +19.9 [+2.6, +37.3] / +0.30 [−0.72, +1.32] |

Without commitment the fit was a = 0.388 (through the origin) and c0 = 0.617
(c1 = 0), so n* = 1.59·λ. With commitment the fit was ΔD = −14.6 (± 10.7) +
3.09 (± 1.24)·n and ΔL = 0.583 [0.05, 1.12]. The intercept model was chosen
because the origin model has the wrong sign at m = 4.

*Validation of the per-group rule (seeds 1001–1040), pooled D / L:*

| λ | 0 | 5 | 10 | 20 | 40 | 80 |
|---|---|---|---|---|---|---|
| With commitment | 38.0 / 4.55 | 39.2 / 4.57 | 39.5 / 4.49 | 42.7 / 4.22 | 47.0 / 3.84 | 62.5 / 2.84 |

Pooled ΔJ(λ) of the committed rule vs threat-aware: −4.1 [−10.4, +2.2]
(λ = 0), +2.3 [−4.2, +8.7] (5), +6.7 [−0.3, +13.7] (10), +13.8 [+4.9, +22.8]
(20), +16.2 [+1.6, +30.7] (40). Versus urgency split, the difference was not
significant for λ ≤ 20. Without commitment (λ = 0, 2.5, 5, 10, 20, 40, i.e.
`splitMinN` = max(1, 1.59 λ) with no commitment) the rule was dominated at
intermediate λ: A12 at λ = 10 gave 60.9 / 5.03 (urgency 52.9 / 5.22,
threat-aware 47.9 / 3.75), and pooled at λ = 10 it was worse than
threat-aware by +10.4 [+3.0, +17.9]. At λ ≥ 20 (n* ≥ 32) it is the single
screen.

- **Interpretation.** Splitting costs drones mainly through the act of
  splitting (≈ 0.6 drones per disk, independent of group size), not through
  which groups are covered, and at most one or two groups per raid are small
  enough to skip. A size threshold therefore moves along a short, poor
  segment of the trade-off. The threat-aware rule reaches a better
  drone-saving point, plausibly through its timing filters (horizon 15 s,
  overlap 6 s); that is untested. Without commitment, a threshold on
  *current* cluster size is harmful: shrinking clusters lose their disks, so
  the wing pays the cost of splitting without the protection.
- **Selector.** `screenSplitRule = 'value'` implements the pooled envelope.
  With λ = 3, 10 and 30 in A12 it reproduced `splitRule` 4, 3 and 0 trial for
  trial (52.9 / 5.2 / 45%, 47.9 / 3.8 / 62%, 83.5 / 2.2 / 60%).
- **Stated λ in study mode.** After each trial, next to the TLX, participants
  rate "how much damage to your own ship would you accept to keep one drone
  from being destroyed" (0–100 points, out of 200; null unless the slider is
  moved). It is stored as `trials[i].droneValue` and summarized by
  `analyze_study.py`. Hypotheses: stated λ is above the 21-point
  single-screen break-even for most participants (people protect their
  drones more than the pilot's damage justifies), and it falls under higher
  automation.

**Revealed value of drones: design and parameter recovery.**

*Design screen* (Swarm Lab, 2 raiders, 40 seeds 1001–1040; break-even λ
between non-dominated policies). D36 3.25 / 7.25; D8 none (single for all λ);
DS none (threat); A24 10 / 17.5; A36 1.25 / 21; E8 8; C18 3; B8 80; C8 none;
E18 5 / 26.75. A24 and E8 were added to the design and rerun on seeds
2001–2040. Pooled over 80 seeds their break-evens moved: A24 to 5 / 42.25 and
E8 to 11 / 12.75. Single-scenario break-evens are therefore noisy at
n = 40. Final design break-evens (shown values): 3.25 (D), 5 and 42.25 (A24),
5.75 (C), 11 and 12.75 (E8), 20.75 (E), 32.5 (A12). The remaining gap is
12.75–20.75.

*Parameter recovery* (`revealed_lambda.py simulate`; 200 logit operators per
cell, seeded; true λ ∈ {2, 4.5, 8, 10, 15, 30, 60}). Ranges over λ ≤ 30:

| β | choices | band correct | CI coverage | median CI width | CI unbounded above |
|---|---|---|---|---|---|
| ∞ | 6 / 12 / 24 | 100% / 100% / 100% | 100% | 6.8 / 5.2 / 5.0 | 0% |
| 0.3 | 6 / 12 / 24 | 79–99% / 82–100% / 88–100% | 78–95% / 91–94% / 87–94% | 9.0 / 7.8 / 6.0 | 8% / 1% / 0% |
| 0.1 | 6 / 12 / 24 | 48–90% / 62–94% / 66–98% | 88–92% / 90–97% / 93–98% | 78 / 17 / 12 | 37% / 19% / 6% |
| 0.03 | 6 / 12 / 24 | 29–62% / 36–71% / 45–78% | 87–98% | 100 / 88 / 74 | 67% / 53% / 35% |

At λ = 60 the CI was unbounded above in 87–100% of simulations: the design
cannot separate values above its highest break-even (42.25). The lowest band
accuracy is for λ = 4.5–8, next to the 6.5 band boundary. A preliminary run
with true λ = 5, exactly at A24's break-even (a tie), gave 0% coverage with
24 deterministic choices. That was an artifact of the tie, so the grid
point was moved to 4.5.

*End to end* (`devtest studyRevealed`, run in `scripts/check.sh`). A
scripted λ = 10 operator chose argmin_k J_kc in all 12 trials, flying hands
off. Choices U T U T S S S S T U T U gave λ̂ = 8.2 [5.8, 11.0]; the
choice-consistent interval is [5.75, 11]. All 12 stored replays verified,
for trials that ended both with the attack cleared and with the pilot
destroyed. The hands-off pilot was destroyed within 15–20 s in most attacks,
so in-game outcomes for a human pilot will differ from the lab values shown.
The revealed λ is relative to the shown information.

*Fix found by this test.* Recordings of runs that ended in the pilot's death
or by clearing the wave hashed the end state inside the event or scenario
update, part-way through the tick, while replays verify at the end of the
tick. Every such replay reported divergence even though per-second state
hashes matched. The end hash is now taken at the end of the ending tick's
`simStep` (`Game._markEnd` / `_finishEnd`). Runs ending on the time limit
were already hashed there and are unaffected.

**Order-switching cost × override hold** (8 drones, 4 raiders, 32 locusts
arriving at t = 25 s, adaptive screen, flak, collisions and safety on;
seeds 1001–1120, n = 120 paired per cell; J = D + 10·L).
`analysis/order_switching.py`.

*No operator* (the hold has no effect; D / L / pilot lost / wins):
τ = 0: 90.3 / 3.37 / 13% / 27%; τ = 2: 126.1 / 2.79 / 31% / 28%;
τ = 5: 104.0 / 2.78 / 28% / 7%. Pilot lost vs τ = 0: 29/8 (p = 0.0008) and
33/15 (p = 0.013). ΔJ: +30.1 [+8.7, +51.4] and +7.8 [−13.9, +29.6]. About 3
order changes and 17–19 drone re-tasking events per fight. Pairing
correlation of J between τ = 0 and τ = 2: r = 0.12; between holds 2.5 and
40 s with the same operator: 0.30 (erratic), 0.38 (panicky), 0.86
(anticipatory).

*ΔJ vs no operator at the same τ, by hold (2.5 / 5 / 10 / 20 / 40 s):*

| Operator | τ = 0 | τ = 2 | τ = 5 |
|---|---|---|---|
| Panicky | +22.1* / +17.7* / +27.6* / +9.4 / +22.3* | +13.5 / −3.3 / −10.4 / −13.0 / −5.4 | −0.1 / −1.1 / +4.5 / −0.8 / −2.8 |
| Erratic | +7.4 / +12.8 / +32.9* / +47.5* / +51.6* | +13.5 / +22.8* / +21.9* / +22.3* / +31.4* | +13.2 / +19.8 / +23.4* / +38.0* / +42.3* |
| Anticipatory | +18.0* / +21.8* / +18.7* / +20.8* / +22.7* | +5.7 / +2.2 / +1.7 / +2.0 / +1.3 | −6.5 / −10.3 / −7.5 / −9.9 / −12.0 |

\* 95% CI excludes 0. Per-seed OLS slope of J in hold time (per 10 s):
panicky −0.4 [−4.9, +4.1] / −3.0 [−7.1, +1.2] / −0.9 [−3.4, +1.6];
erratic +11.5 [+6.9, +16.0] / +3.6 [−0.8, +8.0] / +7.5 [+3.1, +12.0];
anticipatory +0.9 [−0.9, +2.7] / −0.7 [−2.0, +0.6] / −1.1 [−2.5, +0.3]
(τ = 0 / 2 / 5). Order changes fell with longer holds: erratic 17.5 → 8.5,
panicky 5.7 → 3.9, anticipatory 9.2 → 3.9 (2.5 → 40 s, τ = 0). Erratic,
pilot lost at holds of 20 and 40 s vs no operator: 32/9 and 33/9
(p < 0.001).

*Hold vs 20 s, pooled.* Panicky + anticipatory, all τ (n = 720): 2.5 s
+7.4 [+2.3, +12.4], pilot lost 64/23; 5 s +3.1 [−1.3, +7.5], 44/16; 10 s
+4.4 [+0.2, +8.6], 42/15 (all p < 0.001); 40 s +2.9 [−0.5, +6.4], 16/8
(p = 0.15). All three operators at τ = 0 (n = 360): 2.5 s −10.0 [−18.5,
−1.6]; 5 s −8.4 [−16.7, −0.1]; 40 s +6.3 [+0.7, +12.0]. The pooled optimum
therefore depends on the mix of operators.

*Dead-time compensation (no operator).*

| τ | Lead (m/s) | Trigger (km) | D / L / pilot lost | ΔJ vs no lead | Pilot lost vs no lead | ΔJ vs τ = 0 |
|---|---|---|---|---|---|---|
| 2 | 0 | 1.80 | 126.1 / 2.79 / 31% | — | — | +30.1 [+8.7, +51.4] |
| 2 | 115 | 2.03 | 123.2 / 2.64 / 31% | −4.4 [−14.9, +6.2] | 4/4 | +25.7 [+3.4, +48.0] |
| 2 | 230 | 2.26 | 112.9 / 3.09 / 23% | −10.2 [−23.3, +2.9] | 0/9 (p = 0.004) | +19.8 [−1.3, +41.0] |
| 2 | 345 | 2.49 | 124.4 / 3.16 / 29% | +2.0 [−13.0, +17.0] | 8/10 | +32.0 [+10.0, +54.1] |
| 5 | 0 | 1.80 | 104.0 / 2.78 / 28% | — | — | +7.8 [−13.9, +29.6] |
| 5 | 115 | 2.38 | 94.9 / 2.79 / 22% | −9.0 [−27.4, +9.4] | 9/17 (p = 0.17) | −1.1 [−23.7, +21.4] |
| 5 | 230, 345 | ≥ 2.95 | 90.4 / 2.77 / 21% | −13.7 [−31.9, +4.5] | 8/17 (p = 0.11) | −5.9 [−28.2, +16.5] |

The 230 and 345 m/s rows are identical at τ = 5 s: both triggers exceed the
≈ 2.3 km spawn distance, so the screen starts when the swarm appears.

- **Interpretation.** The switching cost is concentrated at the
  attack → screen transition, which is time-critical, so its effect is
  out of proportion to the number of switches. Dead-time compensation
  (lead ≈ the threat's closing speed, as in a Smith predictor or plain
  feed-forward) recovers part of it. The anticipatory operator is a
  2.6 km trigger, about 3.5 s of lead at 230 m/s. It was harmful at τ = 0,
  neutral at 2 s and helpful at 5 s, consistent with lead being useful only
  when it offsets a delay. The best hold time depends on the operator, as the
  dwell-time model predicts: short for erratic overrides (wrong orders do
  more harm than switches cost) and about 20 s for purposeful ones. A
  larger τ moves the erratic operator's slope toward longer holds. 40 s
  was slightly worse than 20 s, which the model (no situation changes) does
  not capture.
- **Defaults unchanged:** τ = 0, hold 20 s, lead 0. The pilot-loss
  increase from τ is large relative to the number of switches. It should be
  checked against how quickly real drone autonomy can re-task before τ is
  made a default.

**Adaptive override hold** (same scenario, operators and seeds as the
order-switching grid; paired against its fixed-hold cells; J = D + 10·L).
`analysis/adaptive_hold.py FIXED_DIR ADAPTIVE_DIR [λ] [start]`. A fixed-hold
cell rerun with the new code reproduced the previous results trial for
trial.

*Start at 20 s (pre-registered).* ΔJ vs fixed 20 s by operator and τ
(0 / 2 / 5): panicky +0.7 / +2.1 / +0.0; erratic +0.0 / +0.0 / +0.5;
anticipatory 0 / 0 / 0, every CI within ±5. Pilot lost vs fixed 20 s: 2/0
discordant fights in all. Final hold (mean): panicky 10–15, erratic 11–12,
anticipatory 15–16 s. Updates per fight (insist / noise): panicky
0.04–0.11 / 0.6–1.2; erratic 0.4–0.5 / 1.7–2.1; anticipatory 0.07–0.14 /
0.4–0.5. Regret vs the best fixed hold for erratic: +40.0 [+21.3, +58.8] /
+8.8 [−9.2, +26.8] / +25.3 [+7.2, +43.4]. Pooled vs fixed: 2.5 s +3.6
[−1.4, +8.6]; 5 s +4.1 [−0.6, +8.8]; 10 s +0.7 [−3.5, +5.0]; 20 s +0.4
[−0.6, +1.3]; 40 s −3.5 [−6.9, −0.2].

*Start at 2.5 s (follow-up, chosen after the first result).* Final hold:
panicky 2.5–2.6 s (insist 0.01–0.07 per fight), erratic 3.4–3.8 s,
anticipatory 3.2–3.7 s. Erratic: regret +3.5 / −1.7 / +0.1 (ΔJ vs fixed
20 s −36.5 [−54.3, −18.7] at τ = 0). Panicky: ΔJ vs fixed 20 s +12.7
[−1.3, +26.7] / +27.8 [+8.2, +47.3] / +0.9; pilot lost 16/5 (p = 0.027) and
33/5 (p < 0.001) at τ = 0 and 2. Pooled vs fixed: 2.5 s +1.5 [−0.3, +3.3];
20 s −1.8 [−6.9, +3.4]; 40 s −5.7 [−10.9, −0.4].

*Mechanism behind the panicky operator's preference for long holds*
(fixed-hold grid, τ = 0). Time in Defend 13.7 / 22.5 / 25.8 / 39.4 /
51.7 s at holds of 2.5 / 5 / 10 / 20 / 40 s. Overrides 1.1–1.4 per fight;
order changes 5.7 → 3.9. Pilot damage 115.9 / 109.1 / 117.2 / 92.9 / 104.9;
drones lost 3.0 → 4.1. This corrects the ping-pong interpretation given for
the order-switching grid above: re-issues within 10 s are rare, and the
difference is whether "cover me" is held long enough to be carried out.

- **Interpretation.** Within one engagement there are too few reversions to
  learn from, and re-issuing an order identifies only operators who give
  orders often. Operators whose orders are rare but purposeful are misread.
  A useful estimate of override reliability needs evidence about each
  override's *effect* (counterfactual replay branching) and has to persist
  across engagements. The hold should never be shorter than the time it
  takes to carry the order out.

**Trust calibration by counterfactual branching** (order-switching scenario;
training seeds 2001–2080 with every override branched; test on the section 15
grid, seeds 1001–1120; J = D + 10·L).

*Per-override trust values* (A = J(ignored) − J(held 20 s), mean [95% CI];
helped / hurt / no effect):

| τ | Panicky | Erratic | Anticipatory |
|---|---|---|---|
| 0 | +10.6 [−5.6, +26.8]; 46/35/19% (n = 104) | −2.1 [−6.7, +2.5]; 22/26/51% (n = 672) | +27.8 [+11.4, +44.2]; 43/27/30% (n = 83) |
| 2 | −1.1 [−18.8, +16.5]; 37/38/24% (n = 115) | −0.5 [−5.1, +4.0]; 21/22/57% (n = 664) | +5.5 [−7.2, +18.2]; 30/30/41% (n = 81) |
| 5 | −3.9 [−24.1, +16.3]; 18/33/48% (n = 60) | +2.9 [−1.8, +7.6]; 22/20/57% (n = 725) | +4.3 [−13.9, +22.5]; 30/36/34% (n = 80) |

*Additivity* (estimated vs direct policy run on the training seeds, J):
panicky τ = 0, ignore 147.2 / 147.1, 5 s 127.3 / 128.8; anticipatory τ = 0,
ignore 149.9 / 147.1, 5 s 128.6 / 128.4; anticipatory τ = 5, ignore
133.1 / 133.0. Erratic deviates: τ = 5 ignore 170.7 / 133.0; τ = 2 5 s
165.0 / 157.2.

*Policy on test seeds* (mean J over the three operators; τ = 0 / 2 / 5):
trust-calibrated 141.0 / 161.1 / 134.6; always ignore 123.9 / 154.0 / 131.8;
always 20 s 149.8 / 157.8 / 140.9; always 5 s 141.4 / 161.2 / 134.6; best arm
per operator chosen in hindsight on the test seeds 123.9 / 149.7 / 128.0.
Learning curve (300 resamples of n training engagements, n = 1–40): the
probability of picking the arm best on the test seeds was 1–58% and did not
rise with n.

*First attempt (attempt-level suppression, superseded).* Suppressing only
the single press let persistent operators re-issue it about 1.5 s later.
That gave anticipatory A = +23.9 at τ = 0 per override, while ignoring the
operator altogether was better at the policy level. Episode-level arms fixed
this (per-override estimates now match direct policy runs).

*Seed-set heterogeneity.* Anticipatory, 20 s hold vs ignore, τ = 0: seeds
1001–1120 +20.8 [+6.6, +35.0]; 2001–2080 −26.0 [−42.3, −9.7]; 3001–3120
−2.4 [−15.9, +11.1]. Permutation test between the first two, p < 2·10⁻⁴
(5,000 shuffles; < 0.004 Bonferroni over 18 cells). Blocks of 20 over all
320 seeds: Q = 33.3 on 15 df (p ≈ 0.004); pooled +0.4 ± 8.7. Also differing
between seed sets: panicky 5 s (−18.3 vs +17.7, p = 0.009) and erratic 5 s at
τ = 2 (−13.8 vs +22.8, p = 0.028). No-operator baseline at τ = 0: pilot lost
26% (2001–2080) vs 13% (1001–1120).

*Replication on seeds 2001–2080* (n = 80): pilot lost, τ = 0 → 2 s, 26% →
42% (28/15, p = 0.066); τ = 0 → 5 s, 26% → 38% (24/15, p = 0.20); at
τ = 2 s, lead 230 m/s vs none, 42% → 31% (1/10, p = 0.012), ΔJ −10.1
[−25.4, +5.1]. Purposeful operators, hold 5 vs 20 s over all τ: pilot lost
30/15 (p = 0.036), ΔJ −2.7 [−7.8, +2.5] (test set: 44/16, +3.1). Erratic,
20 s vs ignore: +19.5 / +3.4 / +11.6 (τ = 0 / 2 / 5; test set +47.5 / +22.3
/ +38.0).

*Pooled over 200 seeds* (both sets; 20 s vs ignore / 5 s vs ignore):
panicky τ = 0 +0.2 / +3.3, τ = 2 −9.3 / −8.6, τ = 5 +1.6 / −0.8; erratic
τ = 0 +36.3 [+21.3, +51.3] / +10.1, τ = 2 +14.7 / +8.1, τ = 5 +27.4 [+11.6,
+43.3] / +13.7; anticipatory τ = 0 +2.1 [−9.0, +13.2] / +5.6, τ = 2
−1.8 / −1.4, τ = 5 −7.6 [−19.4, +4.1] / −8.3. Only the erratic operator's CIs
exclude 0.

- **Interpretation.** Counterfactual branching gives a clean,
  full-information, additive trust signal per override. Whether that signal
  generalises across engagements is limited by heterogeneity between seed
  sets that is larger than paired within-set CIs suggest, so a calibrated
  policy needs evidence pooled across many varied engagements and shrinkage
  toward neutral. Corrections: the anticipatory operator's harm at τ = 0
  (order-switching grid) is withdrawn as not replicated. Its interpretation
  (lead helps only when it offsets a delay) is at most a trend. The
  automation's dead-time compensation replicated.

**Seed heterogeneity** (anticipatory operator, 20 s hold vs no operator,
τ = 0, order-switching scenario; 40 seeds per block; ΔJ paired).
`analysis/seed_heterogeneity.py`.

- *History:* seeds 2001–2040 in reverse order: 40/40 identical to forward
  runs (both conditions). Fresh-page re-runs of 1001–1040 and 2041–2080:
  40/40 identical.
- *Primary (pre-registered):* consecutive blocks at bases 5000–10000:
  −19.2, −14.1, −7.5, −1.8, −9.7, +1.0; Q = 2.5 on 5 df (p = 0.78),
  permutation p = 0.83. Spread-out blocks (stride 7919, bases
  11000–16000): −14.3, +6.0, −19.5, −13.7, −24.4, +2.5; Q = 6.0 on 5 df
  (p = 0.31), permutation p = 0.39. All 12: Q = 8.5 on 11 df (p = 0.67).
  No-operator J: Q = 5.7 on 11 df; pilot-loss rates χ² = 6.7 on 11 df. Pooled
  ΔJ over these 480 seeds −9.6 [−16.2, −2.9]; pilot lost 11 / 39 (p < 0.001).
- *Earlier (selected) seed sets as 40-seed blocks:* +18.2, +18.0, +26.1
  (1001–1120), −9.4, −42.6 (2001–2080), +1.1, −0.2, −8.1 (3001–3120);
  Q = 20.9 on 7 df (p = 0.004).
- *Exploratory low-seed blocks* (bases 0, 400, 1200, 1600, 2400, 3600,
  4400): −15.2, −5.1, +3.2, +17.9, +14.4, +26.8, +10.6; pooled +7.5
  [−1.0, +16.0]. Scenario-defining draws (raider and locust centre
  coordinates) for seeds 1–5000 vs 5000 random seeds above: two-sample KS
  D ≤ 0.018 (critical 0.027).
- *Pre-registered confirmation, low vs high seeds:* low (bases 200, 800,
  2800, 3200, 4000, 4600) −10.9 [−21.0, −0.8]; high (bases 20000, 50000,
  100000, 200000, 500000, 900000) +2.7 [−7.3, +12.7]; difference −13.6,
  z = −1.88 (p = 0.059), opposite in sign to the exploratory hint.
- *All 31 never-selected blocks* (1,240 seeds): Q = 35.4 on 30 df
  (p ≈ 0.23); ΔJ −3.6 [−7.8, +0.6]; pilot lost only with operator / only
  without 52 / 80 (p = 0.018).
- *Recheck on NumPy's PCG64* (2026-12-17; all 34 jobs of `het` rerun, data
  in the same layout; `history_forward.json` from the history job run
  forward, `lab/queries/het_forward.tsv`). History: 40/40 identical.
  Consecutive blocks −14.1, +3.2, −0.2, −11.2, −9.4, −18.3; Q = 3.2 on 5 df (p = 0.66).
  Spread-out blocks −4.8, −11.9, −11.7, −5.0, −21.7, +1.1; Q = 1.8 on 5 df
  (p = 0.87). All 12: Q = 5.1 on 11 df (p = 0.93); ΔJ −8.7 [−15.2, −2.2].
  No-operator J: Q = 5.9 on 11 df; pilot-loss rates χ² = 7.0 on 11 df.
  Exploratory low-seed blocks pooled −6.3 [−15.4, +2.8] (the earlier +7.5
  hint is gone). Confirmation low −8.4 [−18.0, +1.1], high +1.6 [−8.6,
  +11.9], z = −1.41 (p = 0.16). All 31 never-selected blocks: Q = 34.9 on
  30 df (p = 0.25); ΔJ −6.1 [−10.3, −1.9]; discordant pilot losses 42 / 80
  (p = 0.001). Against the saved browser data (`scripts/compare_batches.py`):
  476 tests, 4.0 % with p < 0.05, none flagged by Benjamini–Hochberg at
  5 %. The smallest p is `low_4400`'s loss rate (2 of 40 → 15 of 40 with
  no operator, p = 7·10⁻⁴): the lowest browser loss rate of the batch, in
  both cells, meeting a high draw; flagged only when the 68 loss-rate tests
  are taken alone. Under `SeedSequence` the seed number is hashed, so seed size has
  no route to the outcome.
- **Interpretation.** No determinism, ordering, contiguity or magnitude
  effect. The earlier conflict between seed sets is consistent with
  sampling noise in a heavy-tailed paired outcome (SD ≈ 74 J), amplified
  by attention to extreme cells. Its size (4.5 SE between the original and
  fresh estimates) is unusual but not explained by any mechanism found.

**Pooled trust calibration** (order-switching scenario; training seeds
70001–70400 with every override branched, plus policy-level re-runs;
test seeds 80001–80400 with direct policy runs; n = 400 each per
operator × τ; J = D + 10·L; arms ignore / 5 s / 20 s).

*Test: arm vs ignore (ΔJ, pilot lost with arm vs ignore, McNemar):*

| Operator | τ = 0 | τ = 2 s | τ = 5 s |
|---|---|---|---|
| Panicky, 20 s | −5.7 [−16.0, +4.6]; 14% vs 23%, 30/68 (p < 0.001) | −15.4 [−25.6, −5.2]; 12% vs 28%, 20/83 (p < 0.001) | −1.9 [−8.4, +4.6]; 25% vs 30%, 17/36 (p = 0.013) |
| Panicky, 5 s | −3.3; 36/50 (p = 0.16) | −6.3; 39/61 (p = 0.035) | +0.9; 20/25 |
| Erratic, 20 s | +27.6 [+16.5, +38.8]; 71/54 | +24.0 [+13.0, +35.1]; 64/54 | +34.3 [+24.0, +44.6]; 58/58 |
| Erratic, 5 s | +0.0; 53/53 | +5.6; 58/57 | +11.8 [+1.6, +21.9]; 45/57 |
| Anticipatory, 20 s | −5.3 [−12.8, +2.2]; 11/30 (p = 0.004) | −8.2 [−16.0, −0.5]; 15/40 (p = 0.001) | −3.5; 20/35 (p = 0.058) |
| Anticipatory, 5 s | −5.6; 13/30 (p = 0.014) | −6.5; 14/40 (p = 0.001) | −3.6; 21/35 (p = 0.081) |

No-operator baseline: J 144.1 / 145.9 / 130.7, pilot lost 23% / 28% / 30%.

*Training estimate vs test (d = J(arm) − J(20 s); per-override additive /
policy-level / test):* panicky τ = 2, ignore +15.7 / +18.5 / +15.4;
anticipatory τ = 2, ignore +9.0 / +9.1 / +8.2; erratic τ = 0, ignore
−11.3 / −26.0 / −27.6; erratic τ = 5, ignore +12.3 / −13.1 / −34.3;
erratic τ = 5, 5 s +5.1 / −5.3 / −22.5. Calibration over 18 cell-arms:
per-override slope 0.67 (r = 0.56); per-override for the panicky and
anticipatory operators only, 0.52 (r = 0.76); policy-level 1.02 (r = 0.89).
Empirical-Bayes prior SD of true advantages: 10.4 J.

*Policies, mean test J over operators* (τ = 0 / 2 / 5 / all): per-override
raw 143.0 / 138.0 / 140.3 / 140.4; policy-level raw 143.0 / 138.0 / 128.9
/ 136.6; policy-level conservative 140.4 / 138.0 / 128.9 / 135.8; always
20 s 149.6 / 146.0 / 140.3 / 145.3; always 5 s 141.1 / 143.6 / 133.7 /
139.5; always ignore 144.1 / 145.9 / 130.7 / 140.2; hindsight 140.3 / 138.0
/ 128.8 / 135.7.

*Learning curve* (mean regret over cells, 100 resamples of n training
engagements): per-override raw 4.9, 4.4, 3.9, 4.1, 4.7; policy-level raw
2.8, 2.2, 1.6, 0.9, 0.9; policy-level conservative 7.7, 6.8, 5.2, 3.7, 0.0
(n = 20, 50, 100, 200, 400).

- **Interpretation.** For operators who override about once per
  engagement, additive per-override counterfactuals are calibrated. For
  frequent overriders the overrides substitute for one another: removing
  one barely matters because the next follows, so the additive record
  underestimates the joint effect. Policy-level counterfactuals capture it
  and converge. A few hundred engagements per operator and condition are
  needed. Purposeful overrides held long enough to execute improve pilot
  survival, which corrects the earlier "automation alone never worse"
  conclusion drawn from 80–120 engagements.

**Policy-level trust from open-loop replays** (pooled order-switching
scenario; training seeds 70001–70400, n = 400 per operator × τ; test
seeds 80001–80400; J = D + 10·L). `analysis/human_trust.py validate`.

*Checks:* the 20 s open-loop replay equals the factual run, and the factual
run (with leader recording) equals the closed-loop 20 s policy run, in
3,600 / 3,600 engagements each.

*d (orders removed / held 5 s) − factual: open loop vs closed loop vs test:*

| | τ = 0 | τ = 2 s | τ = 5 s |
|---|---|---|---|
| Panicky, removed | +35.1 / +1.9 / +5.7 | +37.4 / +18.5 / +15.4 | +14.3 / +3.3 / +1.9 |
| Panicky, 5 s | +27.8 / −1.6 / +2.4 | +38.8 / +18.4 / +9.2 | +17.9 / +9.1 / +2.8 |
| Erratic, removed | −3.0 / −26.0 / −27.6 | −4.9 / −18.4 / −24.0 | +4.2 / −13.1 / −34.3 |
| Erratic, 5 s | −5.8 / −29.2 / −27.6 | −1.4 / −15.4 / −18.4 | +12.7 / −5.3 / −22.5 |
| Anticipatory, removed | +4.8 / −0.6 / +5.3 | +16.2 / +9.1 / +8.2 | +18.0 / +7.0 / +3.5 |
| Anticipatory, 5 s | +3.6 / +0.4 / −0.3 | +0.8 / +1.1 / +1.8 | +1.9 / +0.3 / −0.1 |

Per-engagement r(open, closed) = 0.25–0.54. Across the 18 cell-arms:
open-loop → test slope 0.72, intercept −14.3, r = 0.69; closed-loop → test
1.02, −3.2, 0.89; open-loop → closed-loop 0.72, −11.0, 0.78. Leave-one-out
mean bias (open − closed) +12.3 to +15.8.

*Chosen policy, mean test J:* open loop raw 139.6 (τ = 0 / 2 / 5: 140.4 /
138.0 / 140.3); open loop, leave-one-out corrected, 136.1; open loop, arms
ranked with the 20 s default needing to be beaten by the lab bias, 136.1;
closed loop 136.6; hindsight 135.7; always 20 s 145.3.

*Simulated participants* (600 per type and τ; mean expected later-trial J,
regret vs type-best in brackets), τ = 2: per person 143.4 (+5.4), 142.4
(+4.4), 141.6 (+3.6), 141.1 (+3.1) for k = 3, 6, 12, 24; shrunk toward the
population 145.4, 145.0, 143.8, 142.8; one policy for all = always 20 s
146.0. τ = 0: per person 144.5 → 143.5, default 149.6. τ = 5: per person
134.8–135.5, default 140.3.

- **Interpretation.** Open-loop replays carry a status-quo bias: the
  recorded inputs were adapted to the situation that actually happened, so
  any counterfactual pays a penalty for the pilot not adapting. The bias is
  similar across arms, so comparisons between arms survive. Decisions
  against the factual default need a correction. The AI-derived
  correction will not transfer exactly to humans, so a human study should
  estimate its own (for example by having trials re-flown with orders
  disabled).

### Timing-aware split (`analysis/split_timing.py`)

- **Design (fixed before running).** The seven §12 scenarios (2 raiders,
  48 locusts; 3 groups with 8 / 12 / 18 drones, uneven 50/25/25, staggered
  10 s, main 70% + two small, 2 groups; 12 drones unless stated). A1: the
  threat-aware rule's filters as a 2³ factorial (`splitFilter` bitmask:
  size n ≥ max(4, 0.2 N), horizon τ ≤ 15 s, overlap τ − τ_min ≤ 6 s) plus
  the single screen, seeds 4001–4080. A2: size filter off, horizon
  H ∈ {5, 10, 15, 25, 40, ∞} × overlap W ∈ {2, 4, 6, 12, ∞}, same seeds;
  per λ the cell with the lowest pooled J was chosen. A3: the chosen rules,
  the λ selector, timing only and the fixed policies on seeds 5001–5080.
  560 paired engagements per policy and seed set; 31,360 trials in all.
- **A1, pooled damage / drones lost.** Single 69.9 / 2.6; urgency split
  (no filters) 40.3 / 4.5; size 37.8 / 4.4; horizon 44.6 / 4.0; overlap
  43.0 / 3.6; horizon + overlap 42.8 / 3.6; threat-aware 46.1 / 3.7.
  Main effects (on − off, mean over the other two): size Δdamage +1.7
  [−0.9, +4.3], Δlost +0.01 [−0.11, +0.13]; horizon +3.5 [+1.4, +5.6],
  −0.24 [−0.33, −0.15] (break-even λ 14.5); overlap +1.9 [−1.5, +5.3],
  −0.57 [−0.74, −0.40] (break-even 3.3). Horizon × overlap interaction on
  drones lost +0.43 [+0.25, +0.62] (substitutes). The size filter saved
  drones only in the main + small groups scenario (−0.65 for +8.2 damage);
  overlap cost +14.5 [+6.2, +22.9] damage with staggered groups.
- **A2.** Pooled damage / drones lost: W = 2 s 57.5–60.1 / 3.0; 4 s
  50.9–52.1 / 3.3; 6 s 42.8–46.3 / 3.5–3.6; 12 s 42.9–44.5 / 3.6–4.1;
  ∞ 38.2–44.6 / 3.6–4.5 (H ≥ 10 s). H = 5 s ≈ single screen (65 / 2.8)
  for every W. Chosen: λ ≤ 5 → H 25, W ∞; λ 7.5–20 → H 15, W 6; λ 30 →
  H ∞, W 2; λ 40 → H 5, W 4. Grid cells equal to A1 masks reproduced them
  560/560 (four checks).
- **A3, fresh seeds.** Fixed: single 71.7 / 2.62, threat-aware 42.5 /
  3.49, urgency split 39.6 / 4.48. Timing only − urgency split: Δdamage
  +3.9 [−1.0, +8.7], Δlost −1.08 [−1.33, −0.83], ΔJ(10) −6.9 [−12.2,
  −1.7]; timing only − threat-aware: ΔJ(10) +0.1 [−3.6, +3.8]. Timing rule
  − λ selector, ΔJ: λ 0 +0.5, 2.5 +0.5, 5 +0.6, 7.5 +0.3, 10 +0.1, 15 −0.4,
  20 −0.8 (all CIs include 0), 30 −10.6 [−17.3, −3.8], 40 −2.9 [−10.6,
  +4.8]. At λ = 30, also −7.5 [−14.7, −0.3] vs the best fixed policy.
- **Interpretation.** The drone savings of the threat-aware rule come from
  not splitting for later groups (overlap, and to a lesser degree horizon).
  W is a monotone price knob, so a λ → W(λ) map can replace the three-way
  selector; it gains only in the gap the selector jumps over (λ ≈ 21–40).
  The training-seed estimate of the size filter's harm (+4.2 J) was not
  confirmed, an instance of the selection effect of §4 (seed
  heterogeneity).
- **Third seed set (7001–7080) and the four-band selector.** Break-even λ
  (95% bootstrap): threat-aware → W = 2 s: 16.9 [9.5, 27.3], 18.4 [10.5,
  29.1], 27.5 [15.5, 50.6] on seeds 4001 / 5001 / 7001, pooled 20.3 [15.2,
  26.3]; W = 2 s → single: 30.0 [15.3, 55.0], 77.3 [41.3, 447], 22.0 [10.4,
  38.4], pooled 36.6 [26.1, 53.6]; threat-aware → single 21.8, 33.5, 24.9,
  pooled 26.3 [22.3, 31.1]. On seeds 7001–7080 the window is dominated.
  Four-band rule (breaks 6.5 / 20.5 / 36.5) − three-way selector, ΔJ at
  λ = 30: 0.0 ± 7.1, −10.6 ± 6.8, +3.5 ± 6.3. Implemented as an option
  (`CONFIG.droneValue.breaks` with three entries, `narrowOverlap` = 2 s;
  Swarm Lab `valueBands` = 4), verified trial-for-trial against the fixed
  policies; default unchanged.

### Swarm-size scaling with flak (`analysis/swarm_scaling.py`)

- **Design (fixed before running).** Auto-screen, 2 raiders, one attack
  axis, flak on; wing N ∈ {0, 4, …, 24} × swarm M ∈ {8, 16, …, 48}; 80
  paired seeds per cell (6001–6080), 3,360 trials.
- **Threshold.** Win rate rises by 60–82 points in a single 4-drone step for
  every M. The 50% point N₅₀ = 2.7, 3.3, 5.3, 6.3, 6.9, 9.2 for M = 8 … 48,
  so N₅₀ ∝ M^0.68 (sublinear). At a fixed ratio N/M = 0.25: win 60% (4:16),
  85% (8:32), 99% (12:48). Pilot damage vs N is sigmoidal for M ≥ 32
  (an exponential fit D∞ + (D0 − D∞)e^(−N/N0) gives D∞ < 0); for M ≤ 24
  half the avoidable damage is gone by about one drone.
- **Saturation.** For N ≥ 12–16: pilot damage 0–9, pilot loss ≤ 1%, wins
  95–100%; extra drones shorten engagements (M = 48: 148 s at N = 8, 64 s at
  12, 30 s at 24).
- **Loss law.** For N ≥ 12, M ≥ 16 (20 cells), log-log OLS on cell means:
  L ≈ 0.064 · M^1.13 (±0.19) · N^−0.26 (±0.29). This is not the small-loss
  Lanchester square law (L ∝ M²/N); losses scale with the swarm and barely
  with the wing, like a fixed per-locust kill probability. Wings at the
  threshold lose most: N = 8, M = 48 lost 5.4 (68%); N = 4, M ≥ 32 lost
  87–94%.
- **Price per drone.** With no cost of fielding a drone, J(λ) = D + λL is
  minimised by N = 16–24 for every M and λ ∈ [0, 40].
- **Order parameters.** Wing polarization ≈ 0.9 in short engagements
  against M = 8 (formation) and 0.71–0.77 when screening, flat in N from 8
  to 24; no order–disorder transition. N = 4 against M ≥ 32: 0.88–0.92, a
  small-n artefact of few survivors.
- **Interpretation.** Combat outcome has a sharp threshold in N whose
  location grows sublinearly with M (economies of scale, plausibly flak
  blast against denser swarms; untested). Above it, drones are nearly free
  insurance. Experiments on human decision-making should sit near the
  threshold (N = 4–8 for M = 24–48), where single decisions matter.

### Staggered attacks and late release (`analysis/staggered_split.py`)

- **Design (fixed before running).** Nine scenarios: the seven of §12 plus
  3 groups / 12 drones staggered 5 s (S5) and 20 s (S20). Rule: urgency
  allocation, overlap W = 6 s, no size filter, horizon H, and late release
  (a group also qualifies if τ ≤ L; Squad `splitThreat.late`, Swarm Lab
  `splitLate`). Training grid H ∈ {15, 25, 40} × L ∈ {0, 10, 15, 25, 40},
  L ≤ H, seeds 4001–4080; choice by pooled J(10); test seeds 8001–8160
  (160 per scenario). L = 0, H = 15 is timing only; L = H is horizon only
  (both reproduced trial for trial).
- **Training.** Pooled J(10): timing only 75.7, chosen H 25 / L 10 75.3,
  threat-aware 78.8, urgency 82.5, single 89.4; horizon only 79.2–80.4.
  Staggered 10 s: L ≤ 15 50–58 damage, L = H ≥ 25 34–41, urgency 32.
  Horizon only − timing only, simultaneous: Δlost +0.84 to +0.93.
- **Test.** Pooled damage / lost / J(10): single 63.8 / 2.68 / 90.5;
  urgency 39.7 / 4.14 / 81.1; threat-aware 44.3 / 3.42 / 78.5; timing only
  43.5 / 3.34 / 76.9; late release 42.0 / 3.40 / 75.9. Late release −
  timing only: ΔJ(10) −1.0 [−3.0, +1.0] (primary), staggered +0.6 [−2.4,
  +3.7], simultaneous −1.8 [−4.4, +0.8]. Timing only − urgency,
  staggered: Δdamage +10.4 [+5.5, +15.4], ΔJ(10) +7.7 [+2.6, +12.9].
  Stagger curve, damage (single / urgency / timing only): 0 s 100.9 / 47.6
  / 49.4; 5 s 39.2 / 17.4 / 36.3; 10 s 53.6 / 37.2 / 52.0; 20 s 47.1 / 51.3
  / 49.0.
- **Interpretation.** Later waves spawn ≈ 1.5–1.7 km out and arrive ≈ 11 s
  later (60 m/s² to 165 m/s; estimate), shorter than the time to deploy a
  500 m disk after a release at τ ≤ 10–15 s. A first-sight release works
  but cannot distinguish a new wave from a distant known group, so it also
  removes the overlap filter's savings in simultaneous attacks. Next: a
  new-contact rule with persistent cluster identity.

### New-contact split (`analysis/new_contact.py`)

- **Rule.** `Squad._firstSeen` records each locust's first time within
  2500 m; `_contactT0` is the fight's first contact (reset when no locust
  is in range). A locust is new if first seen > t0 + G; a cluster with
  n_new ≥ n/2 bypasses the size, horizon and overlap filters
  (`splitThreat.newContact` = G; Swarm Lab `splitNewContact`). G = 0
  reproduces the base rule trial for trial; a unit test covers it.
- **Design (fixed before running).** G = 2 s, no tuning. Ten scenarios
  (§12's seven + staggered 5, 15, 20 s; 3 groups, 12 drones), seeds
  9001–9160, 1,600 paired engagements per policy; replication on
  10001–10160 for the staggered four. Primary: new contact (timing-only
  base: W = 6 s, H = 15 s, no size filter) − timing only, ΔJ(10), staggered.
- **Results.** Pooled damage / lost, staggered | simultaneous: single 48.5 /
  2.39 | 65.6 / 2.60; urgency 38.3 / 2.87 | 37.9 / 4.62; threat-aware 46.6
  / 2.53 | 40.9 / 3.50; timing only 44.9 / 2.62 | 42.0 / 3.47; new contact
  37.7 / 2.85 | 42.0 / 3.47; threat-aware + new contact 37.9 / 2.87 | 40.9
  / 3.50. Primary −4.9 [−9.0, −0.7] (Δdamage −7.2, Δlost +0.23 [+0.08,
  +0.38]); replication −4.3 [−8.1, −0.4] (Δdamage −6.0, Δlost +0.17).
  Threat-aware + new contact − threat-aware, staggered: −5.3 [−9.7, −0.8],
  replication −2.7 [−6.8, +1.4]. By stagger, Δdamage vs timing only: 5 s
  −10.8 / −9.8, 10 s −13.3 / −7.5, 15 s −2.7 / −3.0, 20 s −1.9 / −3.8
  (test / replication).
- **Interpretation.** First-sight commitment is the only early enough
  release (§23), and first-seen time separates new waves from distant
  known groups, so the rule takes urgency split's behaviour in staggered
  attacks and the timing filters' in simultaneous ones. Untested: a sensor
  that detects parts of a known group late.
- **Follow-up: longer spawn distances.** Correction (2026-11-29): first
  written up as "the game's spawn distances". `swarmRange` sets the swarm's
  z = −swarmRange; the pilot starts at z = +800 m with the swarm 0–800 m to
  the side, so the distance from the pilot is ≈ swarmRange + 800 m: 1500 →
  2.3–2.45 km (inside the game's 1.8–2.6 km), 2200 → 3.0–3.1 km, 2600 →
  3.4–3.5 km (both beyond the game's range and the 2500 m tracking range).
  Numbers below are by `swarmRange`. Swarm Lab `swarmRange` and `Squad.contactRange` (first-seen tracking
  range; default 2500 m, the clustering range). Check, threat-aware base,
  seeds 11001–11080, G = 2 s − off, ΔJ(10): 2200 m simultaneous +3.4 [−2.0,
  +8.8], staggered −4.6 [−10.4, +1.2]; 2600 m simultaneous +8.3 [+3.4,
  +13.2] (Δlost +0.51), staggered −2.2 [−6.5, +2.2]. Parts of a
  simultaneous wave enter the 2500 m range late as the pilot moves and are
  classed as new. Pre-registered fix: G ∈ {2, 4, 6} × contactRange ∈
  {2500, 4000}, same seeds; pooled J(10) off 71.0; G2/2500 73.1, G4/2500
  69.3 (chosen), G6/2500 69.7, contactRange 4000: 70.1–70.2 (simultaneous
  exactly unchanged, smaller staggered gain). Test, seeds 12001–12160,
  G = 4 s − off: primary (2200 + 2600 m, all scenarios, n = 3200) ΔJ(10)
  −0.8 [−2.2, +0.6]; 2200 m simultaneous −0.5 [−2.4, +1.4], staggered −0.4
  [−3.9, +3.1]; 2600 m simultaneous −1.9 [−4.8, +1.0], staggered +0.1
  [−3.2, +3.4]; 1500 m simultaneous identical 960/960, staggered −5.6 [−9.5,
  −1.7] (Δdamage −7.3). Made the default (user decision): no harm found in
  any geometry, benefit shown when waves launch inside tracking range (the
  lab default, a game-like distance).
  Ruled out as the reason the staggered gain vanishes: more warning time for
  the timing filters. With the rule off, staggered pilot damage rises with
  spawn distance (15 s stagger: 38 at 1500 m, 71 at 2200 and 2600 m) while
  simultaneous damage falls (43 → 27–28), and the share of fights the rule
  changes is about the same at every distance.
- **Diagnostic (per-group logging).** Swarm Lab trial rows carry `diag`
  (read-only; reruns reproduce earlier rows exactly): pilot damage by source
  (raiders, each locust group k) and, per group, launch, first-seen (a locust
  ≤ 2500 m), first-covered (≥ 3 screening drones with axis within 45° of the
  group's bearing) and arrival (a locust ≤ 300 m) times.
  `analysis/staggered_diag.py`. Rerun of seeds 12001–12160, 4,800 fights.
  Ruled out: late groups seen before group 0 arrives (0–1% at 2200/2600 m,
  7% at 1500 m); thin disks (6–7 drones on a late group's bearing, on or
  off, every distance); damage from elsewhere (raiders 2–8 of 58–71; arrival
  directions are the 120° design and do not vary with distance). What
  differs: late groups are in tracking range at launch at 1500 m (100%) and
  never at 2200/2600 m (first seen 4.5–7.8 s after launch); warning from
  first sight to arrival shrinks with distance for long staggers (20 s:
  11.2 → 8.4 s); the rule's gain in cover lead time is +0.7–1.3 s at 1500 m
  and +0.2–0.6 s at 2200/2600. The share of late groups reaching the
  pilot (~50%) is unchanged by the rule. Interpretation: the 2500 m
  clustering and screening range (hard-coded in `_updateScreenSplit`) limits
  the rule when waves launch beyond it; consistent with the data, not yet
  tested. Game spawns (1.8–2.6 km) are almost all inside it.
  (Superseded: see the game-range studies below; the gap was most likely
  noise.)

**Map-rule studies (pre-registered in docs/PREREGISTRATION.md, 2026-11-29
second batch; `analysis/map_rule.py`, `analysis/revealed_design_point.py`,
`analysis/policy_switch.py`; FINDINGS §28–§30).**
- *Map gate* (model): `splitThreat.minGroups` = G and `minDrones` = M (both
  off by default): before the threat-aware filters, if fewer than G clusters
  have n_k ≥ max(minN, minShare·N_locusts) or the wing has fewer than M
  drones, keep one screen. `splitRule` 5: G = 3, M = 8.
- *S1* (2/3 directions × 8/12/24 drones × 24/48 locusts, seeds 17001–17160):
  P1 map − threat-aware, 2 directions −3.6 [97.5%: −6.7, −0.4], Δdamage
  +1.1, Δlost −0.46; P2 map − gate 4 −10.5 [−13.6, −7.5]. Against single,
  2 directions: gate +8.0, threat +3.6, map 0.0; 3 directions: gate −8.6,
  threat −21.6, map −21.7 (pilot 64/13). Map − threat, 3 directions −0.1
  [−3.2, +3.1], Δlost −0.28, pilot 10/18 (p = 0.19).
- *S3a* (design seeds 1001–1040, 2001–2040; controls E8 and E reproduce the
  design file): single from λ = 16.25 (E10), 43.5 (E40), 30.25 (A10).
  E10 on 18001–18160: 25 [13.25, 44.25]; pooled 240 seeds 21.75 (20.25
  rounded). Recovery at λ = 15, 12 → 14 choices: interval width 8.2 → 7.5
  (deterministic), 9.8 → 8.2 (β 0.3), 26 → 21 (β 0.1).
- *S3b* (`switchOperator`: new wave / damage ≥ 60 / erratic 15 s; seeds
  19001–19080; 8 attacks × 3 start policies): new wave − none, staggered,
  threat/single start −3.6 [−8.5, +1.4] (primary, not met), Δdamage −5.4,
  Δlost +0.18; all: new wave −0.6, damage −0.5, erratic +1.0 [−1.0, +3.1].
- *Policy switching* (model): pilot action `cyclePolicy` (recorded and
  replayed) → `Squad.setScreenPolicy`, logged as `policyLog` {t, from, to};
  only in runs with `run.policySwitch` (protocol `revealed-drone-value-switch`).

**Game-range studies (pre-registered in docs/PREREGISTRATION.md,
2026-11-29; `analysis/game_range.py`, `analysis/multiaxis_scaling.py`,
`analysis/gate_confirm.py`; FINDINGS §25–§27).** Threat-aware base,
G = 4 s − off unless stated; ΔJ(10) with 95% CIs.
- *A1, game spawn range* (seeds 13001–13160): staggered 1.8 km −0.2 [−3.8,
  +3.3], 2.2 km −4.6 [−8.4, −0.8], 2.6 km −3.6 [−7.4, +0.2]; pooled
  (primary) −2.8 [−5.0, −0.7], Δdamage −4.8, Δlost +0.20, pilot 29/14
  (p = 0.032). Simultaneous +0.1 [−0.0, +0.1], identical 2,871/2,880.
- *A2, detection range* (seeds 14001–14080, `trackRange` = `contactRange`):
  3.0 km 2500 m −6.4 [−11.9, −1.0], 4000 m −2.8; 3.4 km 2500 m −3.7 [−8.0,
  +0.5], 4000 m −0.5. Interaction (primary, staggered) +3.4 [−1.8, +8.7]:
  not supported. 4000 m itself, rule off: staggered +1.7, simultaneous +4.2
  [−0.1, +8.6].
- *A3, simultaneous waves by distance* (rule off): pilot damage 44.0 / 44.6 /
  38.2 / 25.1 / 36.9 at 1.8 / 2.2 / 2.6 / 3.0 / 3.4 km; arrival spread of
  the three groups 11.6 → 18–21 s; drones on a group's bearing at arrival
  8.1 → 10.4; raider damage 1 → 9.
- *A4, sensor delay* (seeds 15001–15080, 2.2 km): simultaneous at D = 5 s
  −0.9 [−3.8, +2.0] (primary no-harm limit +2: not met, upper +2.01), 198 of
  480 fights changed; staggered −5.0 [−10.8, +0.7]. Delay itself, rule off,
  simultaneous: D = 2 s +10.5 [+5.3, +15.7], D = 5 s +21.9 [+15.8, +28.1].
- *B, multi-direction scaling* (§22 grid, seeds 6001–6080, 12,480 runs):
  N₅₀ at 48 locusts 9.2 (1 direction), 9.9 / 10.0 (2, single / split),
  15.6 / 10.6 (3); exponents 0.68, 0.62 / 0.66, 0.84 / 0.71. Split − single,
  3 directions, ≥ 8 drones and ≥ 16 locusts: −8 to −44 (most CIs exclude 0);
  2 directions: −4 to +16. J(10, c) optimum vs 48 locusts: 24 drones at
  c = 0, 12–16 at c = 1–5, for every attack shape.
- *C1, gate confirmation* (3 directions, 48 locusts, seeds 16001–16320):
  gate 4 − single, pilot saved/lost 24/12, 36/10, 29/3 (8 / 12 / 18 drones),
  pooled 89/25 (p ≈ 1 × 10⁻⁹; primary confirmed), ΔJ(10) −8.7 [−13.6,
  −3.8], Δdamage −19.7, Δlost +1.11. Always split − single: 143/30, ΔJ(10)
  −7.0 [−13.0, −1.1], Δlost +2.43.

## 5. Limitations

- Space flight has no aerodynamics, so turn performance is set by thruster
  limits rather than lift. The physiology model is first order, not a
  cardiovascular model.
- The adaptive policy is hand-written. Learned or optimized policies are
  natural next steps.
- C2 order content is low-bandwidth and orders change rarely, which may limit
  the measured impact of comms degradation. Richer tasking (per-drone
  targets, sectors) should be more sensitive to it.
- Swarm Lab results use an AI proxy for the human. Validate with study mode.
- Headless results are deterministic per browser engine. Cross-engine
  floating-point differences are possible (record the browser version in
  studies).

## 6. Suggested next experiments

1. ~~Latency-as-damping~~: done, not supported (§4).
1a. ~~Point defense~~: **done, large effect.** Drones carry a turreted,
   proximity-fused flak gun (520 m/s, 650 m range, ±57° cone, 10 m fuse,
   14 m blast, 10 damage). Results vs 2 raiders + 32 locusts, 12 drones,
   n = 20 paired, without → with flak:

   | | Drone kill share | Win | Leader lost |
   |---|---|---|---|
   | Defend | 12% → 73% | 10% → 80% | 70% → 0% |
   | Adaptive (screen vs swarm) | 5% → 62% | 25% → 95% | 45% → 5% |
   | Screen | 2% → 68% | 0% → 0% | 5% → 0% |

   Under Screen, leader damage fell from 58 to 5. Flak is now the default.

   Previously:  AI gun lead now uses each shooter's own projectile
   speed (drones previously led for 650 m/s instead of 750). This had no
   measurable effect on screening accuracy (about 5%). The limit is geometric:
   head-on shots at 2.5 m targets closing at about 400 m/s. A proximity-fused
   flak weapon for drones is the logical next test.
1b. ~~Screen geometry optimization~~: **done** (§4); default R raised from
   220 to 500 m. Two-stage deploy-then-contract: done, not
   supported (§4). Multi-axis attacks: done (§4); split screen
   implemented (optional). Gated split: done (§4) and confirmed
   (game-range studies, C1). Point-defense firing rule: superseded by the
   flak gun, which leads its targets (1a). Original plan: sweep screen range (100–500 m) and disk
   density, and add a point-defense firing rule (lead with closing speed) to
   raise drone kill share while keeping survival.
1c. ~~Value-of-drones model~~: **done** (§4). A λ selector among urgency
   split, threat-aware and single screen; per-group pricing did not help.
   Stated λ is collected in study mode. Remaining: revealed λ from operator
   choices, and a timing-aware price (done: see 1e).
1d. ~~Revealed value of drones~~: **instrument done** (§2.11, §4). Design
   point between λ = 12.75 and 20.75: searched, not reliably found (E10 did
   not replicate); next candidate the 24/12/12 attack with 9 drones.
   ~~Mid-fight policy switching~~: **done** (protocol variant, §4). Next: run
   both protocols with participants.
1e. ~~Timing-aware split~~: **done** (§4). Timing filters, not size,
   save the drones; the overlap window is a one-parameter price knob, and
   W(λ) beat the λ selector at λ = 30 on one seed set but not on a third,
   so the four-band rule is opt-in.
1f. ~~Staggered attacks, late release~~: **done, negative** (§4). A
   time-to-arrival release is too late (≈ 11 s warning). Next: a
   new-contact rule (a disk for groups that appear mid-fight).
1g. ~~New-contact split~~: **done, positive, replicated** (§4); on by
   default with G = 4 s. ~~Game spawn range, detection range, sensor
   delay~~: **done** (game-range studies): confirmed across 1.8–2.6 km; the
   "neutral beyond tracking range" was noise; a longer detection range adds
   nothing; detection delay is costly in itself. Next: re-check the grace
   period G if the game ever models detection delay.
2. ~~Order-switching cost~~: **done** (§4). Re-tasking dead time, dead-time
   compensation and override hold × operator type.
2a. ~~Adaptive override hold~~: **done, negative** (§4). An
   insistence-based hold did not beat fixed holds. Next: per-operator
   reliability from counterfactual branching, carried across engagements
   (see trust calibration).
2b. ~~Trust calibration~~: **done** (§4). The counterfactual trust record is
   accurate but did not transfer between seed sets. Heterogeneity between
   seed sets: explained as sampling noise (§4, seed heterogeneity). Next:
   human operators via study replays.
2c. ~~Seed-set heterogeneity~~: **done** (§4). No structural cause: noise
   plus selection. Confirm grid-selected effects on fresh, pre-decided
   seed sets.
2d. ~~Pooled trust calibration~~: **done** (§4). The policy-level trust
   record is calibrated and near-optimal at 200–400 engagements. Next:
   human operators via study replays (orders removed, flight inputs kept).
2e. ~~Policy-level trust for human operators~~: **tool done, validated in
   simulation** (§2.14, §4). Next: the human study, with its own estimate of
   the open-loop bias.
3. **Human study pilot:** 8–12 participants on the built-in 2×2 protocol.
   Primary outcomes are survival and damage taken; secondary are commands/min
   and Raw TLX.
4. ~~Swarm-size scaling~~: **done** (§4). A sharp win-rate threshold
   N₅₀ ∝ M^0.68, saturation by 12–16 drones, no transition in wing
   polarization. ~~Multi-axis map with the split screen and a fielding
   cost~~: **done** (game-range studies, B). Next: a gate or value rule
   chosen per cell from this map (where the split pays).
5. ~~Trust calibration~~ (done in 2b–2e): log override events under adaptive autonomy and
   relate them to policy accuracy (whether the override improved the outcome
   counterfactually). **Implemented:** replays can be branched at any tick
   (`Game.branchFromReplay`). Fork at the override tick and fly, or script, the
   alternative. Both branches share the exact prefix state.

## 7. The Boyd Cycle (OODA loop)

Results in FINDINGS §31; pre-registrations in docs/PREREGISTRATION.md (third 2026-11-29 batch);
analysis `analysis/ooda.py` and `analysis/em_diagram.py`.

### 7.1 Framing

Boyd's loop (observe, orient, decide, act; *Patterns of Conflict*, 1986; *The Essence of Winning and
Losing*, 28 June 1995; Osinga, *Science, Strategy and War*, 2007) is made operational here as measured
phase times and dose–response tests, following Brehmer's argument (the dynamic OODA loop, 10th ICCRTS,
2005) that the model needs explicit delays to be testable. Related work: Parasuraman, Sheridan and
Wickens (2000, IEEE Trans. SMC-A 30(3)) on types and levels of automation by information-processing
stage; Endsley (1995, Human Factors 37(1)) on situation awareness; Olsen and Goodrich (2003, PERMIS) on
neglect tolerance and fan-out, and Olsen and Wood (2004, CHI) on fan-out; Walker et al. (2012, IEEE SMC)
on neglect benevolence in human–swarm control.

### 7.2 Models added

- *Value-of-tempo shift* (`Squad.screenAt`, Swarm Lab `?tempoShift=`): the adaptive policy's first
  swarm-response decision is suppressed before t0 + Δt and forced at it (0.01 s tolerance); t0 is the
  factual decision time of the same seed. Δt = 0 reproduces the factual run exactly (check.sh). The
  automation evaluates every 31 ticks (≈ 0.517 s: `_assignTimer` is reset, not accumulated), so a
  requested shift is realized at the next evaluation.
- *Phase timestamps* (`result.ooda`; trial rows with `?ooda=1`): detect (a locust within `trackRange`),
  trigger (≥ 4 within `swarmTrigger`), order (first `squadAuto` swarm response), delivered (`synced` =
  all alive), onStation (≥ 80% of screening drones within 150 m of `slotFor`), arrival (a locust within
  300 m of the leader); sampled at 10 Hz, read-only.
- *Track picture* (`Squad.trackPeriod` = T, `trackNoise` = σ; off by default): hostiles within
  `trackRange` are scanned every T s (all at once), each scan adds N(0, σ²) per axis from the 'tracks'
  stream, and between scans the track is extrapolated at constant velocity: x̂(t) = x(t_k) + v(t_k)(t − t_k).
  The adaptive policy, the threat axis and the split screen use the tracks; drones' own targeting does not.
- *Orienting enemy* (Swarm Lab `feint` = d s, off by default): `FeintPlanner` watches the wing; d s after
  the split screen forms (≥ 2 disks) the last locust group is given a waypoint 300 m beyond the weakest
  other disk (fewest drones, not on its own bearing; `LocustController.via`), reached within 250 m, after
  which it resumes its attack. It decides once.
- *Energy-maneuverability* (analysis only): a = accel; sustained turn acceleration a_t = min(lateral,
  gLimit·g, pilot tolerance·g); ω(V) = min(pitchRate, a_t / V); corner speed V* = a_t / pitchRate.

### 7.3 Results

- *EM:* turn rate at top speed 24°/s (crewed fighter, pilot-limited at 6 g), 28°/s (raider), 51°/s
  (drone), 45°/s (locust); drone/locust 1.12, fighter/locust 0.53, drone/raider 1.84.
- *T2 (late swarm, seeds 20001–20200, medians):* detect → trigger 3.8 s, trigger → order 0.2 s, order →
  delivered 0.0 s (degraded comms 1.3 s), delivered → on station 7.6 s (n = 49 meeting the criterion),
  order → first arrival 8.5 s, detect → arrival 14.2 s. Degraded comms: J(10) 140.5 vs 144.6.
- *T1 (seeds 20001–20200, 197 / 194 seeds with a decision):* ΔJ(10) vs Δt = 0 at τ = 0: −3.1 s +3.1,
  −1.6 s +6.2, +1.0 s +0.6, +2.1 s +7.8, +3.1 s +20.2 [+9.4, +30.9], +4.1 s +20.1 [+9.2, +31.0]; pilot
  lost 25% → 27% → 40%. Primary asymmetry A = +23.2 [+5.6, +40.8] (confirmed). τ = 2 s: −2.9 s −4.7
  [−12.0, +2.5], +1.0 s +10.2 [+1.1, +19.4], +2.1 s +16.1, +3.1 s +20.1; A = +14.7 [+0.7, +28.7].
  Interpretation: the cost of delay sets in when it exceeds the slack between "screen complete" and
  "swarm arrives" (≈ 1–2 s at τ = 0; none at τ = 2 s): a kinematic tempo threshold (H1).
- *T3 (tracks, σ = 25 m; seeds 22001–22160; ΔJ(10) at T = 0 / 1 / 2 s):* (a) autoScreen − auto
  −18.7 / −10.9 / −28.5 [−40.7, −16.2]; (b) splitRule 3 − 0, 3 directions −25.4 / −20.7 / −28.7
  [−41.3, −16.2]; (c) new contact − off, staggered 5/10 s −2.3 / −4.1 / −7.9 [−14.4, −1.5]. Primary:
  all three survive at T = 2 s.
- *T4 (feint; 3 directions, 48 locusts, 12 drones; seeds 23001–23160; ΔJ(10) feint − none at decision
  delay 0 / 3 / 6 s):* commitment off −34.4 / −20.5 / −5.0, on −35.0 / −38.7 / −3.5; pooled (primary 1,
  commitment off) −20.0 [−25.4, −14.5]: reversed, the feint helps the wing (Δlost −0.98, Δdamage
  −10.1). Primary 2 (commitment interaction) −5.8 [−12.1, +0.6]: not supported. The re-route is a detour
  that costs the attacker transit time against a wing that re-evaluates every ≈ 0.5 s.

### 7.4 Follow-ups (FINDINGS §32; fourth 2026-11-29 batch)

- *Models:* `splitRule` 6, latched map rule (`splitThreat.latch`: the map gate is checked until it first
  passes in a fight; reset when no locust is in contact range). `Squad.delayDecision` = {k, until}: the
  adaptive policy's k-th decision (1-based, counted by `autoDecisions`) is not applied before `until`;
  Swarm Lab `?criticality=s` re-runs each fight once per factual decision with until = t_k + s (s = 0
  reproduces the fight; check.sh). Trial results log every automation decision {t, from, to}.
  `feintMode` 1: the waypoint is on the bisector of the disk-axis pair whose bisector has the largest
  minimum angle to all axes, at screen range + 100 m.
- *S4a:* E9 (24/12/12, 9 drones), design seeds: urgency 68/6.0, threat 66/3.8, single 91/2.9; single
  from λ = 28 → not in [13, 20.75], not replicated, protocol unchanged.
- *S4b (3 directions, 8 drones, seeds 25001–25480, 960 fights per rule):* threat − map ΔJ(10) −0.1
  [−3.9, +3.7], pilot 18/26 (p = 0.29; primary not supported); latched − threat −0.1 [−0.3, +0.1];
  threat − map Δlost +0.17. 24 locusts −3.7 [−6.9, −0.4]; 48 locusts +3.6 [−3.3, +10.4].
- *S4c (seeds 26001–26160):* gap feint − none −21.5 (0 s), −15.2 (3 s), pooled −18.4 [−25.5, −11.3]
  (primary not supported); gap − disk +6.8 [−2.7, +16.4] (0 s), +9.5 [+1.7, +17.3] (3 s).
- *S4d (seeds 27001–27200, 571 decisions, held 3 s):* defend→attack −24.2 [−41.5, −6.9] (n 200);
  attack→screen +2.3 [−9.2, +13.8] (187); screen→attack +2.0 (90); defend→screen +61.1 [+26.0, +96.2]
  (26); formUp→defend +80.6 [+28.3, +132.9] (16). Primary: →screen minus other +19.3 [+4.1, +34.5]
  (confirmed). attack→screen pooled with T1's +3 s: +11.5 [+3.6, +19.4] (n 384).

### 7.5 Follow-ups (FINDINGS §33; fifth 2026-11-29 batch)

- *Models:* `Squad.openingHold` h (default 0): while `autoDecisions` = 0 and the recommendation is
  attack, the decision is not applied before t_rec + h, t_rec the first time attack was recommended;
  h = 3 equals `delayDecision` {k: 1, until: t_1 + 3} (check.sh). `LocustController.preyDrones`: target
  choice restricted to drones while any is alive (no 1.6 distance penalty). `feintMode` 2: at the feint
  time the last group sets preyDrones and retargets at once (no waypoint). `feintMode` 3: at the first
  step with the group alive, every second locust gets the waypoint leader + 0.6 d · b̂, b̂ the normalised
  sum of its bearing and the nearest other group's bearing, d its centroid distance (decision delay
  ignored). `?tempoShift` factual rows now carry the decision log.
- *S5a (late swarm, seeds 28001–28400):* h − 0: +5.6 (1 s), +0.9 (2 s), −8.4 [−20.4, +3.5] (3 s,
  primary not confirmed), −16.0 [−27.3, −4.6] (4 s), −28.0 [−40.1, −15.9] (6 s), −26.6 [−38.9, −14.3]
  (8 s); gains are in pilot damage. Seeds 28401–28600, 3 s: raiders only −23.6 [−33.0, −14.2]; swarm at
  start −4.9 [−11.0, +1.3]; three directions +4.9 [−5.0, +14.8] → default stays 0 (decision rule).
- *S5b (seeds 30001–30160):* attack the screen − none −10.3 [−19.4, −1.1] (0 s), +0.6 (3 s), pooled
  −4.8 [−10.6, +0.9] (primary not supported; Δdamage −8.4, Δlost +0.35); split early − none +14.5
  [+3.9, +25.1] (Δdamage +13.9).
- *S5c (seeds 29001–29400, 392 fights):* +3 s − 0 ΔJ(10) +5.3 [−3.1, +13.6] (primary not confirmed);
  Δdamage +11.3 [+2.5, +20.0], Δlost −0.60, pilot 17 saved / 44 lost (p = 0.0007). Replacing attack −0.4
  [−9.2, +8.3] (n 338), replacing defend +41.0 [+18.0, +64.0] (n 54). Pooled with T1 and S4d's first
  screen decisions: +10.2 [+4.4, +16.0] (n 786).

### 7.6 Follow-ups (FINDINGS §34; sixth batch, 2026-11-30)

- *Models:* `openingHoldMode` 1: the opening hold applies only while `_swarmInSight()` (≥ 1 locust in the
  picture within trackRange) is false; its clock t_rec starts before a `delayDecision` hold is checked.
  **Default now h = 6 s, mode 1.** `maxAxes` (default 3): bearing clusters beyond it merge into the
  nearest. `screenReserve` R: while the screen is split, the last R alive drones (if ≥ 2 others remain)
  hold a sunflower disk at `reserveRange` 200 m on the threat axis (k = −1). `forwardEscort` f: while the
  order is defend and ≥ 4 locusts are within trackRange, the first ⌈f·N⌉ drones whose task is defend act
  as screens (slot on the threat-axis disk at screenRange, screen targeting, `orderOf` = screen).
  `defendTriggerExtra` Δ: from defend the swarm trigger is 1800 m + Δ. `splitEarlyAt` (feintMode 3
  waypoint fraction, default 0.6). Diagnostics with `?mech=1`: `raiderDeaths` {t, d, drone},
  `forwardUpdates`, the decision log.
- *S6a (seeds 31001–31400):* h = 6 − 0 ΔJ(10) −27.7 [−39.6, −15.8] (confirmed); mode 0 ≡ mode 1 here
  (40/40). G1 −32.7 [−41.9, −23.5]; G2, G3 mode 1 identical to no hold (200/200 each); mode 0 +2.0, +4.4.
  Adopted. Mechanism (late swarm, h 0 → 6): pilot damage from raiders 35.9 → 7.3; raiders killed before
  25 s 2.46 → 1.71; drone share of raider kills 73% → 62%; median first raider kill 5.8 → 6.5 s. G1:
  median drone kill distance from the pilot 574 → 812 m.
- *S6b (seeds 32001–32160):* split − none: 3 axes +6.3 [−1.5, +14.2]; 4 axes +6.0; reserve 2 −1.1.
  Interactions: 4 axes −0.3 [−6.1, +5.4] (primary not confirmed), reserve −7.5 [−19.1, +4.1]. Counter
  cost without split: 4 axes +1.8, reserve +8.4 [+0.3, +16.5]. Split at 0.3: +15.1 [+5.9, +24.4]; 0.8:
  +9.6.
- *S6c:* C1 (swarm only, seeds 33001–33400): forward escort −5.5 [−12.2, +1.1] (primary not confirmed),
  earlier trigger −6.8 [−13.4, −0.1]; first screen +3 s − 0 +128.9 [+117.6, +140.3], pilots 2 saved / 87
  lost (seeds 33001–33200). C2 (late swarm with raiders, seeds 33401–33800): forward escort +2.0, trigger
  +0.4; screens replacing defend (51): +17.8 [−1.0, +36.7], +6.7. *Flawed arm (§7.8):* the defend-only
  trigger chatters (order changes ≈ 200 per fight in C1, 76 in C2, vs ≈ 3), so −6.8 does not measure an
  earlier screen.

### 7.7 Follow-ups (FINDINGS §35; seventh batch, 2026-11-30)

- *Models:* `openingHoldMode` 2: as mode 1, and also an attack recommended while the order is formUp
  (the hold clock t_rec restarts after every applied decision). `FeintPlanner.retag`: the early-split
  half is re-tagged as group `swarmAxes` in the per-group diagnostic (read-only). `?devtest=gameOpening`
  (URL: seeds, seedBase, arms h:mode, waves, cap, difficulty): the game's combat scenario with the
  player's controller replaced by FighterAI (skill 0.6, stream 'leader'), 8 drones, adaptive, ideal comms;
  rows {seed, h, mode, outcome, time, leaderDamage, dronesLost, wave, holds, decisions}.
- *S7a (game, seeds 34001–34400, to wave 3 cleared or 300 s):* J(10) 78.9 / 78.9 / 94.2 (no hold / mode 1
  / mode 2); mode 1 ≡ no hold 400/400 (first decision is formUp); mode 2 − mode 1 +15.3 [+3.9, +26.7]
  (primary reversed); cleared 52.2% / 44.0%. Lab (34401–34600) mode 2 ≡ mode 1 (200/200 each). Default
  stays mode 1.
- *S7b (seeds 30001–30160, 32001–32160):* split − none +10.4 [+3.8, +17.0]. Re-routed half (8 locusts):
  pilot damage 13.6, cover inbound 4.3, arrival 32.1 s (others 8–19 s), off axis 87°, drone kills 3.4;
  stayed half 9.3 / 5.4 / 18.6 s; whole group without split 17.6 / 6.1 / 19.4 s. Last group's halves −
  whole: +5.3 [+0.1, +10.6].
- *S7c (degraded comms, τ = 2 s, swarm only, seeds 35001–35400):* none J(10) 198.2, pilot lost 60%, on
  station in 22 fights (median 4.9 s after first arrival). Forward escort −0.0 [−0.2, +0.1] (active in
  400/400 but no drone's task was defend: defend phase ≈ 2.3 s < τ). Earlier trigger −4.1 [−7.6, −0.6],
  pilots 75/49 (p = 0.024); flawed arm (chatter: 157 order changes, 735 re-tasks per fight; §7.8).

### 7.8 Follow-ups (FINDINGS §36; eighth batch, 2026-11-30)

- *Models:* new-axis contact (`splitThreat.newAxis` θ, Swarm Lab `splitNewAxis`; off by default). At the
  first split update of a contact (≥ 2 clusters) the cluster axes A₀ are stored (reset with t₀). A later
  cluster c with u_c·a < cos θ for all a ∈ A₀ and nearest locust r > `newAxisRange` (1000 m) has
  nNew = n, so the threat-aware filters keep it. Diagnostic `newAxisUpdates`. `gameOpening&trace=1`:
  per-second [cumulative pilot damage, nearest raider m, mean drone–pilot m, raiders alive, wave, drone
  hold-fire ticks], raider kills {t, by, r}, hold episodes {t0, t1, r0, r1, wave}.
- *S8a (game, seeds 34001–34400, mode-2 holds):* ΔJ(10) − none: 2 s +13.6 [+2.7, +24.6], 4 s +14.3,
  6 s +15.3 (flat). Raider closure during the hold 529 / 1138 / 1601 m. First hold at wave 1 in 400/400;
  pilot damage in the 30 s after it in 283/400 runs (none: 43/400), arriving 5–10 s after the hold starts
  (+13.9 [+10.6, +17.2] for 2 s); later damage unchanged. Nearest raider vs time after the attack call
  (s 0, 3, 6, 8): 2098, 1285, 551, 167 m in every arm. Drone raider kills in the first 10 s 1.99 / 1.79 /
  1.64 / 1.10; drone hold-fire ticks in the first 12 s 6 / 31 / 18 / 11. Mechanism: the merge is on the
  raiders' schedule (≈ 5–8 s); a hold puts the drones behind it.
- *S8b (seeds 36101–36420, early split, 12 drones):* new axis 45° + maxAxes 4 − default −4.1 [−9.8, +1.7]
  (primary not confirmed); − maxAxes 4 alone Δdamage −4.4 [−8.5, −0.2]; fired in 228/320. Misfire: no
  feint −1.1 [−3.6, +1.5], staggered 5 s −0.2 [−2.3, +1.8]. New contact G 0 ≡ G 4 (80/80). Per-locust
  detectors (bearing drift, heading off the leader) misfired on development seeds: lead angles reach
  the detour's ≈ 37°.
- *S8c (degraded comms, τ = 2 s, swarm only, seeds 37001–37400):* trigger 1800 + v·τ. v = 115 / 230 / 350:
  ΔJ(10) −50.0 / −95.5 [−103.2, −87.8] (primary confirmed) / −93.4; pilot lost 53% → 12%. First swarm
  decision is the screen (25.35 s) instead of defend → screen (27.4 s); delivered 26.6 vs 28.2 s;
  locust arrival 32 s.
- *Chatter:* a trigger R(order) with R(defend) > R(screen) makes defend → screen → defend cycle while
  R(screen) < r < R(defend). The stable direction is R(screen) ≤ R(enter) (hysteresis that makes the
  screen harder to leave). `defendTriggerExtra` has the unstable direction; it is kept unchanged so that
  §34–35 reproduce.

### 7.9 Follow-ups (FINDINGS §37; ninth batch, 2026-11-30)

- *Correction:* Swarm Lab geometry: leader at z = 800 m, raiders ≈ z = −1800 m (±600 m lateral, 60–350 m
  spread), so ≈ 2.6 km apart at t = 0, not "in contact" as §35–36 first said. Game wave 1: 3 raiders,
  skill 0.37 (normal difficulty: n = 3 + (w − 1), skill 0.3 + 0.07w).
- *Models:* `openingHoldMode` 3: as mode 2, only while a raider (picture) lies within `openingHoldRange`
  (1000 m). Mode 4: as mode 2, and the wing is ordered to defend while the hold runs (counts as a
  decision). `swarmExit` H: in screen, swarmNow also while ≥ 1 locust within R_trig + H (H = 0 default).
  Defaults changed: `splitThreat.newAxis` 45°; `Squad.maxAxes` null → `axesCap` = 4 for the threat and
  value rules, 3 otherwise; `CONFIG.retask.leadSpeed` 230 m/s (acts only with τ > 0). Reproduce earlier
  results with `set=splitNewAxis:0,maxAxes:3` (and `retaskLead:0` where τ > 0); add `splitNewAxis:0` only where a split
  is set, because on its own it turns the threat-aware split on. `gameOpening`: `comms`,
  `retask` (τ), arms h:mode:lead.
- *S9a:* raiders only, hold 6 − 0: (3, 0.37) −22.1, (3, 0.6) −25.7, (6, 0.37) −35.9, (6, 0.6) −40.7;
  raiders main effect −14.4 [−22.3, −6.6], skill −4.2 [−12.1, +3.6], interaction −1.2. Mode 3: game ≡ no
  hold 400/400 (no hold started); lab mode 3 − 1 +32.3 (late swarm), +35.1 (raiders only).
- *S9e (game, seeds 43001–43400):* J(10) none 71.9, mode 2 93.6, mode 4 80.6; mode 4 − mode 2 −13.0
  [−24.9, −1.1]; mode 4 − none +8.8 [−2.2, +19.7] (primary not confirmed); lab mode 4 ≡ mode 1 (200/200).
- *S9b (seeds 38001–38960):* −4.6 [−7.7, −1.5] (confirmed), fired 705/960; misfire −1.3, +0.1; pooled
  with §36 −4.5 [−7.2, −1.8]. Adopted.
- *S9c (game, degraded, τ = 2 s, seeds 40001–40400):* lead 230 − 0 −17.6 [−23.7, −11.5], pilots 22/4.
  Adopted.
- *S9d:* chattering fights (≥ 3 flip-flops a → b → a within 5 s): three axes 5.5%, staggered 11.5%
  (attack ↔ screen), others ≤ 1.5%; game ≤ 0.5%. *S9f:* H = 300: chattering → 0% in all four
  scenarios; ΔJ(10) +0.8, −0.3, −1.9, −0.1; pooled three-axis +0.2 [−3.5, +4.0], non-inferiority margin
  +3 not met; H stays 0.

### 7.10 Follow-ups (FINDINGS §38; tenth batch, 2026-11-30)

- *Models:* Swarm Lab `startOrder` (0 defend, 1 formUp: the adaptive wing's initial order) and
  `raiderDelay` d (raiders spawned at t = d at their original offset from the leader; same RNG draws).
  Default `Squad.swarmExit` = 300 m (was 0): in screen, swarmNow also while ≥ 1 locust within
  R_trig + 300 m. `set=swarmExit:0` reproduces earlier results.
- *S10a (3 raiders, skill 0.37, 8 drones, seeds 46001–46400):* hold 6 s − none, mode 2 / mode 4 —
  defend, d 0: −21.9 / −21.9; formUp, d 0: +6.3 / −21.8; defend, d 3: +12.0 / −1.5; formUp, d 3: +13.2 /
  −0.3. No-hold J(10) 33.0 (d 0), 7.0 / 6.0 (d 3). Start-order contrast +14.7 [+10.2, +19.3] (confirmed);
  delay +20.4 [+15.8, +24.9]; interaction −27.0 [−36.1, −17.9].
- *S10b (three-axis seeds 47001–48000; others 47001–47400):* chattering 3.0 → 0%, 9.5 → 0%, 0.5 → 0%,
  2.0 → 0%; ΔJ(10) −0.3, −2.9, +0.3, −0.0; pooled three-axis −1.6 [−3.4, +0.3] (non-inferiority met);
  adopted. Game check after adoption (seeds 48001–48400): +0.9 [−0.1, +1.9]; pilot lost 10.5% vs 10.7%;
  wave 3 cleared within 300 s 56.5% vs 52.2%; no chattering run in either arm.

### 7.11 Next

Why the lab's default opening is costly without a hold; the human-side hypotheses H7–H9, an avenue for
future investigation with participants.
