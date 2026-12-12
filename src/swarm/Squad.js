// The player's drone wing: the operator's intent (order, formation, focus),
// each drone's *belief* of that intent (delivered over the C2 network, see
// Comms.js), formation geometry, and target assignment.
//
// Orders
//   attack  : focus the designated target (else nearest hostile to the
//             pilot); continue to the next target until none remain.
//   defend  : engage threats near the pilot (< defendRadius) or targeting the
//             pilot, distributed round-robin. No threat → formation.
//   formUp  : formation flight on the pilot; repeating the order cycles shape.
//   recall  : tight escort, weapons hold.
//   screen  : interpose — a disk of drones on the threat axis (leader→threat
//             centroid) at screenRange, facing the threat; engage hostiles
//             that come within reach of the screen (head-on shots).
import * as THREE from 'three';
import { CommsNet } from './Comms.js';
import { CONFIG } from '../config.js';

const _u = new THREE.Vector3(), _a = new THREE.Vector3(), _b = new THREE.Vector3(), _c = new THREE.Vector3();
const GOLDEN = Math.PI * (3 - Math.sqrt(5));

export const ORDERS = {
  attack: { label: 'ATTACK MY TARGET', combat: true },
  defend: { label: 'DEFEND ME', combat: true },
  formUp: { label: 'FORM UP', combat: false },
  recall: { label: 'RECALL — WEAPONS HOLD', combat: false },
  screen: { label: 'SCREEN — INTERPOSE', combat: true },
};

export const FORMATIONS = ['wedge', 'line', 'column', 'ring'];

/**
 * Levels of automation (after Sheridan & Verplank 1978; Parasuraman et al. 2000):
 *   manual   (LOA 1–4) — drones execute only the operator's orders.
 *   consent  (LOA 5)   — the squad proposes an order; it executes only if the
 *                        operator approves (presses that order). Expires in 10 s.
 *   veto     (LOA 6)   — the squad announces an order and executes it after
 *                        `vetoWindow` s unless the operator issues any order.
 *   adaptive (LOA 7+)  — the squad selects and executes orders itself; an
 *                        operator order takes precedence for `overrideHold` s.
 */
export const AUTONOMY = ['manual', 'consent', 'veto', 'adaptive'];
export const AUTONOMY_LABEL = { manual: 'Manual', consent: 'Consent (proposes, you approve)', veto: 'Veto (acts unless you object)', adaptive: 'Adaptive (acts on its own)' };
const FAMILY = { squadAttack: ['attack'], squadDefend: ['defend', 'screen'], squadFormUp: ['formUp'], squadRecall: ['recall'] };

export class Squad {
  constructor(world, leader, { defendRadius = 1400, comms = 'ideal' } = {}) {
    this.world = world;
    this.leader = leader;
    this.drones = [];
    // Operator intent (what the leader has ordered).
    this.order = 'defend';
    this.formation = 'wedge';
    this.focus = null;
    this.version = 0;
    this.spacing = 32;
    this.defendRadius = defendRadius;
    this.assignments = new Map(); // drone -> target
    this.commandCount = 0;
    this.autonomy = 'manual';
    this.overrideHold = CONFIG.retask.overrideHold; // s an operator order suppresses the automation
    this.overrideTimer = 0;
    // Adaptive hold (see _holdEvidence): current hold, the operator's standing order, a pending reversion.
    this.holdAdapt = { ...CONFIG.holdAdapt };
    this.holdNow = this.overrideHold;
    this._opOrder = null;
    this._reverted = null;   // { order, t } after the automation replaced the operator's order
    this.holdStats = { insist: 0, noise: 0, min: Infinity, max: -Infinity };
    // Order-switching cost: re-tasking dead time per drone and order change (see taskOf).
    this.retaskDelay = CONFIG.retask.delay;
    this.retasks = 0;         // drone re-tasking events
    this.swarmTrigger = 1800; // m: the adaptive policy screens against ≥ 4 locusts within this range
    // Value-of-tempo experiments (FINDINGS §31): move the automation's first swarm-response decision to
    // this simulated time (s): not before it, and at it even if the trigger has not fired. null = off.
    this.screenAt = null;
    // Decision-criticality experiments (FINDINGS §32): hold the k-th automation decision (1-based) until this
    // time (s); the automation then decides afresh. null = off.
    this.delayDecision = null; this._mapLatched = false;
    // Opening hold (FINDINGS §33): the adaptive automation's first decision, if it is an attack order, waits
    // this many s after it was first recommended (a screen order is never held). 0 = off.
    // Default since FINDINGS §34 (pre-registered, adopted by its decision rule): hold 6 s, mode 1, i.e. only
    // while no locust is in the picture within trackRange. Before that it was 0 (off): Swarm Lab
    // set=openingHold:0 reproduces earlier results.
    // Mode 2 (FINDINGS §35): as mode 1, and also every attack order that follows a form-up (a new engagement
    // after a lull, as at the start of each of the game's waves).
    this.openingHold = 6; this._openingT0 = null;
    this.openingHoldMode = 1;
    // m: swarm-trigger hysteresis (see _recommend). 300 by default since FINDINGS §38 (removes attack ↔ screen
    // chatter; non-inferiority confirmed). Swarm Lab set=swarmExit:0 reproduces earlier results. 0 = off.
    this.swarmExit = 300;
    this.openingHoldRange = 1000; // m: mode 3 holds only while a raider is within this range (FINDINGS §37)
    // Tempo counters (FINDINGS §34), off by default. defendTriggerExtra: from defend, screen a swarm this many
    // m earlier. Caution: it raises the trigger only while defending, so the wing chatters between defend and
    // screen (FINDINGS §36); kept as is so §34–35 reproduce. For an earlier screen use retaskLeadSpeed. forwardEscort f: while the wing defends and ≥ 4 locusts are within trackRange, the first
    // ⌈f·N⌉ drones already take screen stations on the threat axis (the rest keep escorting).
    this.defendTriggerExtra = 0; this.forwardEscort = 0; this._forward = new Map(); this.forwardUpdates = 0;
    // Split-screen counters (FINDINGS §34): at most maxAxes bearing clusters (was fixed at 3); screenReserve R
    // drones stay out of a split and hold a disk reserveRange m out on the threat axis. maxAxes null (default
    // since FINDINGS §37): 4 for the threat-aware and value rules (with the new-axis rule), 3 otherwise.
    this.maxAxes = null; this.screenReserve = 0; this.reserveRange = 200;
    this.retaskLeadSpeed = CONFIG.retask.leadSpeed; // m/s (230 by default, FINDINGS §37); 0 = no dead-time compensation
    this.orderChanges = 0;    // published changes of the wing's order
    this._lastPublished = this.order;
    this.autoDecisions = 0;
    this.pilotTarget = null;
    // Consent / veto proposals and trust metrics.
    this.proposal = null; // { order, focus, t0, deadline }
    this.vetoWindow = 5;
    this.consentWindow = 10;
    this.proposalStats = { proposed: 0, accepted: 0, vetoed: 0, autoExecuted: 0, expired: 0, latencies: [] };
    this.orderTime = { attack: 0, defend: 0, formUp: 0, recall: 0, screen: 0 };
    this.screenRange = 500;   // m, disk centre distance from the leader along the threat axis (sweep-optimized; see RESEARCH_NOTES §4)
    // Two-stage screen (optional): deploy at screenRange, then after screenContractAfter s
    // ramp linearly over screenContractTime s to screenHold (null = single stage).
    this.screenHold = null;          // m
    this.screenContractAfter = 8;    // s since the screen order
    this.screenContractTime = 3;     // s
    this._screenSince = null;
    this.screenSpacing = 34;
    // Split screen (optional): cluster incoming locusts by bearing (45° gate, ≤ 3 axes),
    // give each cluster a share of the wing proportional to its size, one disk per axis.
    this.screenSplit = false;
    this.screenSplitMin = 0;         // gated split: split only if every disk would get ≥ this many drones (0 = always)
    // 'proportional' (drones ∝ group size, all groups) or 'threat' (see _threatSplit).
    this.screenSplitRule = 'proportional';
    // newContact: a group that appears more than 4 s after the fight's first contact gets its own disk at once
    // (FINDINGS §24: helps against staggered waves launched inside tracking range, as at the game's spawn
    // distances; neutral when they launch beyond it; 0 = off).
    // newAxis: a bearing cluster more than this many degrees from every cluster present when the wing first split
    // counts as a new contact (a group that changed direction mid-fight; FINDINGS §36). 45° by default since
    // FINDINGS §37 (replicated); Swarm Lab set=splitNewAxis:0,maxAxes:3 reproduces earlier results (splitNewAxis only
    // where a split is set: on its own it turns the threat-aware split on). 0 = off.
    this.splitThreat = { horizon: 15, overlap: 6, minShare: 0.2, minN: 4, minPerDisk: 3, newContact: 4, newAxis: 45 };
    // Value-of-drones rules. λ = pilot damage points one drone is worth (CONFIG.droneValue).
    // 'value': choose the split policy that minimizes E[pilot damage] + λ·E[drones lost] (breakpoints measured
    // in the Swarm Lab): λ < breaks[0] urgency split, λ < breaks[1] threat-aware, λ < breaks[2] narrow
    // (split only for groups arriving within narrowOverlap s of the first), else single screen. With two
    // breaks there is no narrow band (the earlier three-way selector).
    // 'valueThreshold' (ablation): a group of n locusts gets a disk iff a0 + a·n ≥ λ·(c0 + c1·n) (_valueThreshold).
    this.droneValue = CONFIG.droneValue.lambda;
    /** @type {{lambda?: number, breaks?: number[], narrowOverlap?: number, a0: number, a: number, c0: number, c1: number}} */
    this.droneValueModel = { ...CONFIG.droneValue };
    // Operator's chosen split policy ('urgency' | 'threat' | 'narrow' | 'single'); overrides λ in the 'value' rule (study mode).
    this.screenPolicy = null;
    this.policyLog = [];   // mid-fight screen-policy switches: { t, from, to } (setScreenPolicy)
    // Commitment: a group that already has a disk keeps it while it lasts, whatever its size now.
    // null = rule default ('valueThreshold' commits, others do not); true/false forces it (Swarm Lab: splitCommit).
    this.splitCommit = null;
    // Drone safety layer around the leader (see DroneController._safety); per-squad copy so the lab can vary it.
    this.safety = { ...CONFIG.safety };
    this.nearMisses = 0;             // drones entering safety.nearMiss of the leader (rising edges)
    this._near = new Set();
    this.screenAxes = [];            // unit vectors, one per cluster (empty = single disk on threatAxis)
    // New-contact tracking for the split (splitThreat.newContact): locust → time first seen within 2500 m,
    // and the time of the fight's first contact (reset when no locust is in range).
    this._firstSeen = new Map(); this._contactT0 = null;
    this._knownAxes = null;     // newAxis rule: cluster axes at the fight's first split (reset with _contactT0)
    this.newAxisUpdates = 0;    // diagnostic: split updates in which a cluster counted as a new axis
    this.newAxisRange = 1000;   // m: only clusters whose nearest locust is farther out can count as a new axis
    this.contactRange = 2500; // m, range within which locusts count as contacts for new-contact timing
    // The wing's sensor picture: hostiles beyond trackRange are ignored by the threat axis and the split
    // screen's clustering (was a fixed 2500 m; FINDINGS §25 varies it).
    this.trackRange = 2500;
    // Optional track picture for the automation (FINDINGS §31): hostiles within trackRange are scanned every
    // trackPeriod s (all at once, like a radar sweep) with Gaussian position noise trackNoise m per axis from
    // the 'tracks' stream; between scans each track is extrapolated at constant velocity. The adaptive
    // policy, the threat axis and the split screen then act on tracks, not truth. 0 = perfect, current picture.
    this.trackPeriod = 0; this.trackNoise = 0;
    this._tracks = new Map(); this._nextScan = 0; this._trackRng = world.stream('tracks'); this._pictureTick = -1; this._pictureList = null;
    // Optional sensor model for the split screen (FINDINGS §25): each locust is detected only sensorDelay·X s
    // after it first comes within contactRange, X ~ Exp(1) drawn per locust from its own stream. 0 = instant.
    this.sensorDelay = 0;
    this._sensor = new Map();   // locust → { since, delay }
    this._sensorRng = world.stream('sensor');
    this._screenGroup = new Map();   // drone → { k: axis index, j: index within that disk }  // m, sunflower-disk spacing constant (slot i at radius spacing·√(i+½))
    // Adaptive policy's response to a close swarm. 'screen' chosen on evidence:
    // vs 32 locusts it cut leader losses 85% → 45% at no cost vs raiders (docs/RESEARCH_NOTES.md §4).
    this.swarmResponse = 'screen';
    this.threatAxis = new THREE.Vector3(0, 0, -1);
    this._assignTimer = 0;
    this.net = new CommsNet(world, comms);
  }

  get alive() { return this.drones.filter((d) => d.alive); }
  get message() { return { version: this.version, order: this.order, formation: this.formation, focus: this.focus }; }

  add(drone) {
    this.drones.push(drone);
    drone.squad = this;
    drone.belief = this.message; // freshly deployed drones are briefed
  }

  /** Publish the current intent over the C2 network. */
  _publish() {
    if (this.order !== this._lastPublished) { this.orderChanges++; this._lastPublished = this.order; }
    this.version++;
    this._assignTimer = 0;
    this.net.broadcast(this.leader, this.drones, this.message);
  }

  /** Force a specific order (used by experiments / setup), briefed to all. */
  setOrder(order) { this.order = order; this.version++; for (const d of this.drones) d.belief = this.message; }

  /** @returns {string} human-readable acknowledgement */
  command(cmd, pilotTarget) {
    this.commandCount++;
    this.overrideTimer = this.holdAdapt.enabled ? this.holdNow : this.overrideHold;
    let ack;
    // A pending proposal: pressing its order family approves it; anything else vetoes it.
    const pr = this.proposal;
    if (pr) {
      const latency = this.world.time - pr.t0;
      if (FAMILY[cmd] && FAMILY[cmd].includes(pr.order)) {
        this._resolveProposal('accepted', latency);
        this._apply(pr.order, pr.focus);
        this._publish();
        this.world.events.emit('squadCommand', { command: this.order, formation: this.formation, target: this.focus, approved: true });
        return `APPROVED: ${ORDERS[pr.order].label}`;
      }
      this._resolveProposal('vetoed', latency);
    }
    if (cmd === 'squadAttack') {
      this.order = 'attack';
      this.focus = pilotTarget && pilotTarget.alive ? pilotTarget : null;
      ack = this.focus ? `ATTACKING ${this.focus.name.toUpperCase()}` : 'ENGAGING NEAREST HOSTILE';
    } else if (cmd === 'squadDefend') {
      // Pressing Defend again toggles between escort-defend and screen.
      if (this.order === 'defend') { this.order = 'screen'; ack = 'SCREENING — INTERPOSING ON THREAT AXIS'; }
      else { this.order = 'defend'; ack = 'DEFENDING YOU'; }
    }
    else if (cmd === 'squadFormUp') {
      if (this.order === 'formUp') this.formation = FORMATIONS[(FORMATIONS.indexOf(this.formation) + 1) % FORMATIONS.length];
      this.order = 'formUp'; ack = `FORMING ${this.formation.toUpperCase()}`;
    } else if (cmd === 'squadRecall') { this.order = 'recall'; ack = 'REGROUPING — WEAPONS HOLD'; }
    if (this.holdAdapt.enabled) this._holdCommand();
    this._publish();
    this.world.events.emit('squadCommand', { command: this.order, formation: this.formation, target: this.focus });
    return ack;
  }

  /** Formation slot offset (leader-local frame) for the i-th of n drones. */
  slotOffset(i, n, out, formation = this.formation, order = this.order) {
    const s = this.spacing * (order === 'recall' ? 0.7 : 1);
    switch (formation) {
      case 'line': {
        const k = Math.floor(i / 2) + 1, side = i % 2 ? 1 : -1;
        return out.set(side * k * s * 1.2, 0, 6);
      }
      case 'column':
        return out.set(0, -4, (i + 1) * s * 1.1);
      case 'ring': {
        const a = (i / n) * Math.PI * 2;
        return out.set(Math.cos(a) * s * 1.6, Math.sin(a) * s * 1.6, 10);
      }
      default: { // wedge (V)
        const k = Math.floor(i / 2) + 1, side = i % 2 ? 1 : -1;
        return out.set(side * k * s, -3 * k, k * s * 0.9);
      }
    }
  }

  /**
   * Threat-aware split. For each bearing cluster k: size n_k, nearest range
   * r_k, mean closing speed v̄_k, time to arrival τ_k = r_k / max(v̄_k, 30 m/s),
   * urgency w_k = n_k / max(τ_k, 1 s). A cluster is a significant threat if
   * n_k ≥ max(minN, minShare · N_locusts) and τ_k ≤ horizon. Split only across
   * significant clusters that arrive together (τ_k − τ_min ≤ overlap); later
   * waves and small decoy groups are left to the single screen's tracking. With T.late, a later wave
   * still gets its own disk once τ_k ≤ late (late release, for staggered attacks). With T.newContact, a
   * group that appeared mid-fight (a new wave) gets a disk as soon as it is seen.
   * With T.commit, a cluster that already had a disk passes the filters.
   * Each disk gets minPerDisk drones, the rest ∝ urgency (largest remainder);
   * if the wing can't cover every disk, the least urgent cluster is dropped.
   * Fewer than two clusters left → single screen.
   */
  _threatSplit(cl, drones, nLocusts, T = this.splitThreat) {
    const N = drones.length;
    for (const c of cl) { c.tau = c.minD / Math.max(30, c.closing / c.n); c.wt = c.n / Math.max(1, c.tau); }
    // committed: already has a disk, keeps it. New contact (T.newContact > 0): a group most of whose locusts
    // appeared after the fight began gets a disk at first sight, bypassing the size, horizon and overlap filters.
    const kept = (c) => (T.commit && c.covered) || ((T.newContact > 0 || T.newAxis > 0) && 2 * c.nNew >= c.n);
    // Map gate (optional; FINDINGS §28): split only against at least minGroups attack directions of
    // significant size, and only with at least minDrones drones; otherwise keep one screen. Off by default.
    // With T.latch, the gate is checked only until it first passes in a fight (FINDINGS §32): after that the
    // wing keeps the threat-aware split even if a group is depleted, until no locust is in range.
    if ((T.minGroups > 2 || T.minDrones > 0) && !(T.latch && this._mapLatched)) {
      const sig = cl.filter((c) => c.n >= Math.max(T.minN, T.minShare * nLocusts)).length;
      if (sig < (T.minGroups || 2) || N < (T.minDrones || 0)) { this.screenAxes = []; return; }
      if (T.latch) this._mapLatched = true;
    }
    let use = cl.filter((c) => kept(c) || (c.n >= Math.max(T.minN, T.minShare * nLocusts) && c.tau <= T.horizon));
    // late (optional): a later group also qualifies once it is within `late` s of arriving (staggered attacks).
    if (use.length) {
      const t0 = Math.min(...use.map((c) => c.tau));
      use = use.filter((c) => kept(c) || c.tau - t0 <= T.overlap || c.tau <= (T.late ?? -Infinity));
    }
    while (use.length >= 2 && N < T.minPerDisk * use.length) use = use.filter((c) => c !== use.reduce((a, b) => (b.wt < a.wt ? b : a)));
    if (use.length < 2) { this.screenAxes = []; return; }
    const spare = N - T.minPerDisk * use.length, W = use.reduce((s, c) => s + c.wt, 0);
    const share = use.map((c) => spare * c.wt / W);
    const q = share.map((x) => T.minPerDisk + Math.floor(x));
    let extra = N - q.reduce((s, x) => s + x, 0);
    const byRem = use.map((c, k) => k).sort((a, b) => (share[b] - Math.floor(share[b])) - (share[a] - Math.floor(share[a])));
    for (let t = 0; extra > 0; t++) { q[byRem[t % byRem.length]]++; extra--; }
    this.screenAxes = use.map((c) => c.u);
    let k = 0, j = 0;
    for (const d of drones) { while (j >= q[k]) { k++; j = 0; } this._screenGroup.set(d, { k, j }); j++; }
  }

  /**
   * Value-of-drones rule. With linear marginal models for giving a group of n
   * locusts its own disk (fitted in the Swarm Lab, RESEARCH_NOTES §4):
   *   pilot damage avoided  ΔD(n) = a0 + a·n,   extra drones lost  ΔL(n) = c0 + c1·n,
   * covering is worth it iff ΔD ≥ λ·ΔL, i.e. n ≥ n*(λ) = (λ·c0 − a0) / (a − λ·c1)
   * (never if a ≤ λ·c1). Large λ keeps one screen. a0 < 0: a small group is
   * better left to the neighbouring disks even when drones cost nothing.
   */
  /**
   * Switch the fixed screen policy mid-fight ('urgency' | 'threat' | 'single'; revealed value-of-drones
   * protocol with policy switching, FINDINGS §30). Logged in policyLog; returns false for an unknown id.
   */
  setScreenPolicy(id) {
    if (!['urgency', 'threat', 'single'].includes(id) || id === this.screenPolicy) return false;
    this.policyLog.push({ t: +this.world.time.toFixed(2), from: this.screenPolicy, to: id });
    this.screenPolicy = id;
    return true;
  }

  /** Value-of-drones policy selector: 'urgency' | 'threat' | 'narrow' | 'single' for the current λ. */
  valuePolicy() {
    if (this.screenPolicy) return this.screenPolicy;
    const [b1, b2, b3 = b2] = this.droneValueModel.breaks, lam = Math.max(0, this.droneValue);
    return lam < b1 ? 'urgency' : lam < b2 ? 'threat' : lam < b3 ? 'narrow' : 'single';
  }

  _valueThreshold() {
    const { a0 = 0, a, c0, c1 } = this.droneValueModel, lam = Math.max(0, this.droneValue);
    if (a <= lam * c1) return Infinity;
    return Math.max(1, (lam * c0 - a0) / (a - lam * c1));
  }

  /** Count drones entering the near-miss radius of the leader (hysteresis 20%). */
  _trackNearMisses() {
    const L = this.leader, R = this.safety.nearMiss;
    if (!L || !L.alive) return;
    for (const d of this.drones) {
      if (!d.alive) { this._near.delete(d); continue; }
      const dist = d.position.distanceTo(L.position);
      if (dist < R && !this._near.has(d)) {
        this._near.add(d); this.nearMisses++;
        this.world.events.emit('wingNearMiss', { ship: d, distance: dist, speed: d.velocity.distanceTo(L.velocity) });
      } else if (dist > R * 1.2) this._near.delete(d);
    }
  }

  /** Current screen range (m): screenRange, or the two-stage schedule when screenHold is set. */
  screenRangeNow() {
    if (this.screenHold === null || this._screenSince === null) return this.screenRange;
    const f = Math.min(1, Math.max(0, (this.world.time - this._screenSince - this.screenContractAfter) / this.screenContractTime));
    return this.screenRange + (this.screenHold - this.screenRange) * f;
  }

  /** World-space slot for a drone, using the formation that drone believes in. */
  slotFor(drone, out) {
    const alive = this.alive;
    let i = alive.indexOf(drone);
    const b = this.taskOf(drone);
    if (this._screening(drone, b)) {
      // Sunflower disk perpendicular to the threat axis (or this drone's split-screen axis), centred screenRange
      // out; a reserve drone (k = −1) on the threat axis at reserveRange; a forward-escort drone by its index.
      const g = this._screenGroup.get(drone);
      const u = g && g.k >= 0 ? this.screenAxes[g.k] : this.threatAxis;
      if (g) i = g.j;
      else if (b.order !== 'screen') i = this._forward.get(drone);
      const range = g && g.k < 0 ? this.reserveRange : this.screenRangeNow();
      _a.set(0, 1, 0).cross(u); if (_a.lengthSq() < 1e-6) _a.set(1, 0, 0).cross(u);
      _a.normalize(); _b.crossVectors(u, _a);
      const r = this.screenSpacing * Math.sqrt(Math.max(0, i) + 0.5), th = Math.max(0, i) * GOLDEN;
      return out.copy(this.leader.position).addScaledVector(u, range).addScaledVector(_a, r * Math.cos(th)).addScaledVector(_b, r * Math.sin(th));
    }
    this.slotOffset(Math.max(0, i), alive.length, out, b.formation, b.order);
    return out.applyQuaternion(this.leader.quaternion).add(this.leader.position);
  }

  targetFor(drone) { return this.assignments.get(drone) || null; }
  /** Direction a station-keeping drone should face (leader heading, or threat axis when screening). */
  facingFor(drone, out) {
    if (!this._screening(drone)) return this.leader.forward(out);
    const g = this._screenGroup.get(drone);
    return out.copy(g && g.k >= 0 ? this.screenAxes[g.k] : this.threatAxis);
  }
  orderOf(drone) { return this._screening(drone) ? 'screen' : this.taskOf(drone).order; }

  /**
   * The order a drone is actually executing. With a re-tasking delay τ (retaskDelay > 0),
   * a drone whose believed order changes keeps executing its previous task for τ s and
   * cannot fire meanwhile (isRetasking); a further change restarts the clock. A new focus
   * within the same order costs nothing. τ = 0: the belief itself (no switching cost).
   */
  taskOf(drone) {
    if (!(this.retaskDelay > 0)) return drone.belief || this.message;
    return (drone.task && drone.task.belief) || drone.belief || this.message;
  }
  isRetasking(drone) { return this.retaskDelay > 0 && !!drone.task && drone.task.until > this.world.time; }

  _updateTasks() {
    const t = this.world.time;
    for (const d of this.drones) {
      if (!d.alive) continue;
      const b = d.belief || this.message;
      if (!d.task) { d.task = { belief: b, until: -Infinity, pending: null }; continue; }
      const T = d.task;
      const target = T.pending || T.belief;
      if (b !== target && b.version !== target.version) {
        if (b.order === T.belief.order && !T.pending) T.belief = b;          // same task, new details: no cost
        else if (b.order === T.belief.order) { T.belief = b; T.pending = null; T.until = -Infinity; } // switched back before it took effect
        else if (T.pending && b.order === T.pending.order) T.pending = b;                             // same new task, new details: clock runs on
        else { T.pending = b; T.until = t + this.retaskDelay; this.retasks++; }
      }
      if (T.pending && t >= T.until) { T.belief = T.pending; T.pending = null; }
    }
  }
  /** Drones whose belief matches the current intent. */
  get synced() { return this.alive.filter((d) => d.belief && d.belief.version === this.version).length; }

  /**
   * The automation's picture of the hostiles: the true ships (trackPeriod 0) or one persistent track per
   * scanned hostile, extrapolated at constant velocity from its last scan. Cached per tick.
   */
  _picture(hostiles) {
    if (!(this.trackPeriod > 0)) return hostiles;
    const w = this.world, t = w.time;
    if (this._pictureTick === w.tick) return this._pictureList;
    if (t >= this._nextScan) {
      const L = this.leader.position, sig = this.trackNoise, rng = this._trackRng;
      const gauss = () => Math.sqrt(-2 * Math.log(1 - rng.next())) * Math.cos(2 * Math.PI * rng.next());
      for (const h of hostiles) {
        if (h.position.distanceTo(L) > this.trackRange) continue;
        let tr = this._tracks.get(h);
        if (!tr) {
          tr = { ref: h, kind: h.kind, t: t, p: new THREE.Vector3(), v: new THREE.Vector3(), position: new THREE.Vector3(), velocity: new THREE.Vector3(), controller: h.controller };
          Object.defineProperty(tr, 'alive', { get: () => h.alive });
          this._tracks.set(h, tr);
        }
        tr.t = t; tr.p.copy(h.position); tr.v.copy(h.velocity);
        if (sig > 0) tr.p.x += sig * gauss(), tr.p.y += sig * gauss(), tr.p.z += sig * gauss();
      }
      this._nextScan = t + this.trackPeriod;
    }
    const list = [];
    for (const [h, tr] of this._tracks) {
      if (!h.alive) { this._tracks.delete(h); continue; }
      tr.position.copy(tr.p).addScaledVector(tr.v, t - tr.t);
      tr.velocity.copy(tr.v);
      list.push(tr);
    }
    this._pictureTick = w.tick; this._pictureList = list;
    return list;
  }

  _updateThreatAxis(hostiles) {
    const L = this.leader.position;
    _u.set(0, 0, 0); let w = 0;
    for (const h of hostiles) {
      const d = h.position.distanceTo(L);
      if (d > this.trackRange || d < 1) continue;
      const k = (h.kind === 'locust' ? 1 : 0.5) / d; // nearer threats weigh more
      _u.addScaledVector(_a.copy(h.position).sub(L).divideScalar(d), k); w += k;
    }
    if (w > 0 && _u.lengthSq() > 1e-8) this.threatAxis.lerp(_u.normalize(), 0.5).normalize();
    else this.leader.forward(this.threatAxis);
  }

  /**
   * Sensor model for the split screen: whether locust h at range d is detected. With sensorDelay = 0 every
   * locust in range is. Otherwise its detection clock starts the first time it is within contactRange and it
   * is detected once its own exponential delay has passed (drawn once, from the 'sensor' stream).
   */
  _detected(h, d) {
    if (!(this.sensorDelay > 0)) return true;
    let s = this._sensor.get(h);
    if (!s) {
      if (d > this.contactRange) return false;
      s = { since: this.world.time, delay: -this.sensorDelay * Math.log(1 - this._sensorRng.next()) };
      this._sensor.set(h, s);
    }
    return this.world.time - s.since >= s.delay;
  }

  /** Split screen: cluster locust bearings, smooth axes against the previous ones, allocate drones. */
  _updateScreenSplit(hostiles) {
    this._screenGroup.clear();
    if (!this.screenSplit || this.order !== 'screen') { this.screenAxes = []; return; }
    const L = this.leader.position;
    /** @type {{u: THREE.Vector3, w: number, d: number, closing: number, h: any, seen?: number, isNew?: number}[]} */
    const items = [];
    for (const h of hostiles) {
      if (h.kind !== 'locust') continue;
      const d = h.position.distanceTo(L);
      if (d > this.trackRange || d < 1 || !this._detected(h, d)) continue;
      const u = h.position.clone().sub(L).divideScalar(d);
      items.push({ u, w: 1 / d, d, closing: -h.velocity.clone().sub(this.leader.velocity).dot(u), h });
    }
    // Contacts for new-contact timing: locusts within contactRange (may exceed the 2500 m clustering range).
    let nContacts = 0, minSeen = Infinity;
    for (const h of hostiles) {
      if (h.kind !== 'locust') continue;
      const d = h.position.distanceTo(L);
      if (d > this.contactRange || d < 1 || !this._detected(h, d)) continue;
      if (!this._firstSeen.has(h)) this._firstSeen.set(h, this.world.time);
      nContacts++; minSeen = Math.min(minSeen, this._firstSeen.get(h));
    }
    for (const it of items) it.seen = this._firstSeen.get(it.h) ?? this.world.time;
    for (const k of this._firstSeen.keys()) if (!k.alive) this._firstSeen.delete(k);
    for (const k of this._sensor.keys()) if (!k.alive) this._sensor.delete(k);
    if (!nContacts) { this._contactT0 = null; this._mapLatched = false; this._knownAxes = null; }
    else if (this._contactT0 === null) this._contactT0 = minSeen;
    // A locust is a new contact if it was first seen more than newContact s after the fight's first contact.
    const grace = this.splitThreat.newContact, t0 = this._contactT0;
    for (const it of items) it.isNew = grace > 0 && it.seen > t0 + grace ? 1 : 0;
    items.sort((a, c) => c.w - a.w);
    /** @type {{u: THREE.Vector3, n: number, nNew: number, minD: number, closing: number, covered?: boolean, az?: number}[]} bearing clusters */
    const cl = [];
    for (const it of items) {
      let best = null, bc = -2;
      for (const c of cl) { const cd = c.u.dot(it.u) / c.u.length(); if (cd > bc) { bc = cd; best = c; } }
      if (best && (bc > Math.SQRT1_2 || cl.length >= this.axesCap)) {
        best.u.addScaledVector(it.u, it.w);
        best.n++;
        best.nNew += it.isNew;
        best.minD = Math.min(best.minD, it.d);
        best.closing += it.closing;
      }
      else cl.push({ u: it.u.clone().multiplyScalar(it.w), n: 1, nNew: it.isNew, minD: it.d, closing: it.closing });
    }
    // A screen reserve (screenReserve R) sits out of the split: the last R drones, if at least 2 others remain.
    const all = this.alive, R = this.screenReserve > 0 && all.length >= this.screenReserve + 2 ? this.screenReserve : 0;
    const drones = R ? all.slice(0, all.length - R) : all;
    if (cl.length < 2 || drones.length < 2) { this.screenAxes = []; return; }
    const prev = this.screenAxes;
    for (const c of cl) {
      c.u.normalize();
      let p = null, bd = 0.5;
      for (const a of prev) { const dd = a.dot(c.u); if (dd > bd) { bd = dd; p = a; } }
      if (p) c.u.copy(p).lerp(c.u, 0.5).normalize();
      c.covered = !!p; // matches an axis that had a disk at the last update
      c.az = Math.atan2(c.u.x, -c.u.z); // stable ordering so drones keep their disk
    }
    // New axis (optional): remember the clusters at the fight's first split; a later cluster more than newAxis°
    // from all of them, still inbound (nearest locust beyond newAxisRange), is a new contact (all its locusts count as new).
    if (this.splitThreat.newAxis > 0) {
      if (!this._knownAxes) this._knownAxes = cl.map((c) => c.u.clone());
      else {
        const cosA = Math.cos(this.splitThreat.newAxis * Math.PI / 180);
        let any = false;
        for (const c of cl) if (c.minD > this.newAxisRange && this._knownAxes.every((a) => a.dot(c.u) < cosA)) { c.nNew = c.n; any = true; }
        if (any) this.newAxisUpdates++;
      }
    }
    cl.sort((a, c) => a.az - c.az);
    if (this.screenSplitRule === 'threat') { this._threatSplit(cl, drones, items.length, { ...this.splitThreat, commit: this.splitCommit ?? false }); return; }
    if (this.screenSplitRule === 'value') {
      const policy = this.valuePolicy();
      if (policy === 'single') { this.screenAxes = []; return; }
      // urgency: every group; narrow: only groups arriving within narrowOverlap s of the first (timing only,
      // no size filter or horizon; FINDINGS §21); threat: the threat-aware filters.
      const T = policy === 'urgency' ? { ...this.splitThreat, minShare: 0, minN: 1, overlap: Infinity, horizon: Infinity }
        : policy === 'narrow' ? { ...this.splitThreat, minShare: 0, minN: 1, horizon: Infinity, overlap: this.droneValueModel.narrowOverlap ?? 2 }
        : this.splitThreat;
      this._threatSplit(cl, drones, items.length, { ...T, commit: this.splitCommit ?? false }); return;
    }
    if (this.screenSplitRule === 'valueThreshold') {
      this._threatSplit(
        cl, drones, items.length,
        {
          ...this.splitThreat, minShare: 0, minN: this._valueThreshold(), overlap: Infinity,
          horizon: Infinity, newContact: 0, newAxis: 0, commit: this.splitCommit ?? true
        }
      );
      return;
    }
    // Largest-remainder allocation proportional to cluster size, at least one drone each.
    const N = drones.length, tot = cl.reduce((s, c) => s + c.n, 0);
    const q = cl.map((c) => Math.max(1, Math.floor(N * c.n / tot)));
    let extra = N - q.reduce((s, x) => s + x, 0);
    const order = cl.map((c, k) => k).sort((a, c) => (N * cl[c].n / tot - Math.floor(N * cl[c].n / tot)) - (N * cl[a].n / tot - Math.floor(N * cl[a].n / tot)));
    for (let t = 0; extra > 0; t++) { q[order[t % order.length]]++; extra--; }
    for (let t = 0; extra < 0; t++) { const k = q.indexOf(Math.max(...q)); q[k]--; extra++; }
    if (Math.min(...q) < this.screenSplitMin) { this.screenAxes = []; return; } // gate: too thin to split, keep one screen
    this.screenAxes = cl.map((c) => c.u);
    let k = 0, j = 0;
    for (const d of drones) { while (j >= q[k]) { k++; j = 0; } this._screenGroup.set(d, { k, j }); j++; }
  }

  /** Screen reserve: while the screen is split, drones left out of the split hold the reserve disk (k = −1). */
  _assignReserve() {
    if (!(this.screenReserve > 0) || this.screenAxes.length < 2) return;
    let j = 0;
    for (const d of this.alive) if (!this._screenGroup.has(d)) this._screenGroup.set(d, { k: -1, j: j++ });
  }

  /** Explicit veto of a pending proposal (counts as an operator command). */
  vetoProposal() {
    if (!this.proposal) return;
    this.commandCount++;
    this.overrideTimer = this.overrideHold;
    this._resolveProposal('vetoed', this.world.time - this.proposal.t0);
  }

  _apply(order, focus) { this.order = order; if (order === 'attack') this.focus = focus; }

  _resolveProposal(how, latency = null) {
    const pr = this.proposal;
    if (!pr) return;
    this.proposal = null;
    const st = this.proposalStats;
    st[how === 'auto' ? 'autoExecuted' : how]++;
    if (latency !== null && (how === 'accepted' || how === 'vetoed')) st.latencies.push(latency);
    this.world.events.emit('squadProposalResolved', { command: pr.order, how, latency });
  }

  /** The adaptive policy's recommendation, or null if it matches the current order. */
  _recommend() {
    const L = this.leader.position;
    const hostiles = this._picture(this.world.hostilesOf(this.leader.team));
    // Dead-time compensation (optional): with re-tasking delay τ, start screening a swarm
    // leadSpeed·τ earlier, i.e. the distance it closes while the drones re-task.
    const trigger = this.swarmTrigger + this.retaskLeadSpeed * Math.max(0, this.retaskDelay) + (this.order === 'defend' ? this.defendTriggerExtra : 0);
    const swarm = hostiles.filter((h) => h.kind === 'locust' && h.position.distanceTo(L) < trigger).length;
    const raiders = hostiles.filter((h) => h.kind !== 'locust');
    let order, focus = null;
    // Shifted first swarm decision (screenAt): suppress it before the set time, force it at that time.
    const shifted = this.screenAt !== null;
    // (0.01 s tolerance: screenAt is given to 0.01 s, less than one 1/60 s step)
    const early = shifted && this.world.time >= this.screenAt - 0.01 && hostiles.some((h) => h.kind === 'locust');
    // Hysteresis (swarmExit H > 0, FINDINGS §37): once screening, keep screening while any locust is within
    // trigger + H, so the screen is harder to leave than to enter (no attack ↔ screen chatter).
    const stay = this.swarmExit > 0 && this.order === this.swarmResponse
      && hostiles.some((h) => h.kind === 'locust' && h.position.distanceTo(L) < trigger + this.swarmExit);
    const swarmNow = shifted ? early : swarm >= 4 || stay;
    if (!hostiles.length) order = 'formUp';
    else if (swarmNow) order = this.swarmResponse;
    else if (this.pilotTarget && this.pilotTarget.alive && this.pilotTarget.kind !== 'locust') { order = 'attack'; focus = this.pilotTarget; }
    else if (raiders.length && raiders.length <= this.alive.length) order = 'attack';
    else order = 'defend';
    if (order !== this.order || (focus && focus !== this.focus)) return { order, focus };
    return null;
  }

  /** Most bearing clusters for the split screen: maxAxes, or by default 4 for the threat-aware and value rules, else 3. */
  get axesCap() { return this.maxAxes ?? (this.screenSplitRule === 'threat' || this.screenSplitRule === 'value' ? 4 : 3); }

  /** True if the automation's picture holds a raider (any non-locust hostile) within r m of the leader. */
  _raiderWithin(r) {
    const L = this.leader.position;
    return this._picture(this.world.hostilesOf(this.leader.team)).some((h) => h.kind !== 'locust' && h.position.distanceTo(L) < r);
  }

  /** True if the automation's picture holds at least `n` locusts within trackRange of the leader. */
  _swarmInSight(n = 1) {
    const L = this.leader.position;
    return this._picture(this.world.hostilesOf(this.leader.team)).filter((h) => h.kind === 'locust' && h.position.distanceTo(L) < this.trackRange).length >= n;
  }

  /** Forward escort (forwardEscort > 0): which defending drones hold screen stations now, drone → index. */
  _updateForward() {
    this._forward.clear();
    if (!(this.forwardEscort > 0) || this.order !== 'defend' || !this._swarmInSight(4)) return;
    const a = this.alive, n = Math.ceil(this.forwardEscort * a.length);
    a.slice(0, n).forEach((d, j) => this._forward.set(d, j));
    this.forwardUpdates++;   // diagnostic: 0.5 s updates with a forward escort out
  }

  /** Whether a drone acts as a screen: screen order, or a forward-escort drone whose task is defend. */
  _screening(drone, b = this.taskOf(drone)) { return b.order === 'screen' || (this._forward.has(drone) && b.order === 'defend'); }

  /** Run the automation at the configured level. */
  _automate() {
    const now = this.world.time;
    const pr = this.proposal;
    if (pr) {
      if (this.autonomy === 'veto' && now >= pr.deadline) {
        this._resolveProposal('auto');
        this._apply(pr.order, pr.focus); this.autoDecisions++; this._publish();
        this.world.events.emit('squadAuto', { command: pr.order, formation: this.formation, target: pr.focus });
      } else if (this.autonomy === 'consent' && now >= pr.deadline) this._resolveProposal('expired');
      return;
    }
    if (this.overrideTimer > 0) return;
    const rec = this._recommend();
    if (!rec) return;
    if (this.autonomy === 'adaptive') {
      // Opening hold: its clock starts when an attack is first recommended, even while decision 1 is held back.
      // mode 4: as mode 2, but the wing escorts the pilot (defend) while the hold runs (FINDINGS §37)
      const escorting = this.openingHoldMode === 4 && this._openingT0 !== null && this.order === 'defend';
      const fresh = !this.autoDecisions || (this.openingHoldMode >= 2 && (this.order === 'formUp' || escorting));
      // mode 3: as mode 2, but only once the merge has begun (a raider within openingHoldRange)
      const merged = this.openingHoldMode !== 3 || this._raiderWithin(this.openingHoldRange);
      const opening = this.openingHold > 0 && fresh && merged && rec.order === 'attack' && !(this.openingHoldMode >= 1 && this._swarmInSight());
      if (opening && this._openingT0 === null) this._openingT0 = now;
      const dd = this.delayDecision;
      if (dd && this.autoDecisions + 1 === dd.k && now < dd.until - 0.01) return;   // decision k held back
      if (opening && now < this._openingT0 + this.openingHold - 0.01) {   // the opening attack waits
        if (this.openingHoldMode === 4 && this.order === 'formUp') {        // mode 4: escort meanwhile
          this._apply('defend', null); this.autoDecisions++; this._publish();
          this.world.events.emit('squadAuto', { command: 'defend', formation: this.formation, target: null });
        }
        return;
      }
      if (this.holdAdapt.enabled && this._opOrder && this.order === this._opOrder && rec.order !== this.order) this._reverted = { order: this.order, t: this.world.time };
      if (rec.order !== this.order) this._opOrder = null;
      if (rec.order === this.swarmResponse) this.screenAt = null;   // only the first swarm decision is shifted
      this._openingT0 = null;   // a later opening (mode 2) starts its own clock
      this._apply(rec.order, rec.focus); this.autoDecisions++; this._publish();
      this.world.events.emit('squadAuto', { command: rec.order, formation: this.formation, target: rec.focus });
    } else {
      this.proposal = { order: rec.order, focus: rec.focus, t0: now, deadline: now + (this.autonomy === 'veto' ? this.vetoWindow : this.consentWindow) };
      this.proposalStats.proposed++;
      this.world.events.emit('squadProposal', { command: rec.order, target: rec.focus, mode: this.autonomy });
    }
  }

  /**
   * Adaptive override hold. Evidence comes from what the operator does after the
   * automation reverts their order. Re-issuing the same order within `window` s
   * means they insist: reverting only causes ping-pong (two order changes per
   * cycle), so the hold is multiplied by `factor`. Not re-issuing it means the
   * override no longer mattered, so the hold is divided by `factor`. This
   * follows the dwell-time model (RESEARCH_NOTES §2.12): a long hold pays when
   * the operator would re-issue soon after a reversion.
   */
  _holdCommand() {
    const A = this.holdAdapt, r = this._reverted;
    // Insist = the reverted order is re-issued within the window; other orders in between are
    // not evidence (a two-press order such as Defend → Screen passes through Defend).
    if (r && this.world.time - r.t <= A.window && this.order === r.order) this._holdEvidence(true);
    this._opOrder = this.order;
    this.overrideTimer = this.holdNow;
  }

  _holdEvidence(insist) {
    const A = this.holdAdapt;
    this.holdNow = insist ? Math.min(A.max, this.holdNow * A.factor) : Math.max(A.min, this.holdNow / A.factor);
    this.holdStats[insist ? 'insist' : 'noise']++;
    this.holdStats.min = Math.min(this.holdStats.min, this.holdNow); this.holdStats.max = Math.max(this.holdStats.max, this.holdNow);
    this._reverted = null;
  }

  step(dt) {
    if (this._reverted && this.world.time - this._reverted.t > this.holdAdapt.window) this._holdEvidence(false);
    this.orderTime[this.order] += dt;
    if (this.order !== 'screen') this._screenSince = null;
    else if (this._screenSince === null) this._screenSince = this.world.time;
    this.overrideTimer = Math.max(0, this.overrideTimer - dt);
    this.net.step(dt, this.leader, this.drones, this.message);
    if (this.retaskDelay > 0) this._updateTasks();
    this._trackNearMisses();
    this._assignTimer -= dt;
    if (this._assignTimer > 0) return;
    this._assignTimer = 0.5;
    if (this.autonomy !== 'manual') this._automate();
    this.assignments.clear();
    if (!this.leader.alive) return;
    const hostiles = this.world.hostilesOf(this.leader.team);
    const picture = this._picture(hostiles);   // tracks (optional) for the automation's situation picture
    this._updateThreatAxis(picture);
    this._updateScreenSplit(picture);
    this._assignReserve();
    this._updateForward();
    const drones = this.alive;
    if (!hostiles.length || !drones.length) return;
    const L = this.leader.position;
    const nearestToLeader = () => hostiles.reduce((a, b) => (a.position.distanceToSquared(L) < b.position.distanceToSquared(L) ? a : b));
    let threats = null, defenders = 0;
    for (const d of drones) {
      const b = this.taskOf(d);
      if (b.order === 'attack') {
        const f = b.focus && b.focus.alive ? b.focus : (this.focus && this.focus.alive && b.version === this.version ? this.focus : nearestToLeader());
        this.assignments.set(d, f);
      } else if (this._screening(d, b)) {
        // Engage the nearest threat that has come within reach of this drone's screen slot.
        const slot = this.slotFor(d, _c);
        let best = null, bd = 420 * 420;
        for (const h of hostiles) {
          if (h.position.distanceTo(L) > 1100) continue;
          const dd = h.position.distanceToSquared(slot);
          const taken = [...this.assignments.values()].filter((x) => x === h).length;
          const score = dd * (1 + taken * 0.8);
          if (dd < 420 * 420 && score < bd) { bd = score; best = h; }
        }
        if (best) this.assignments.set(d, best);
      } else if (b.order === 'defend') {
        if (!threats) {
          threats = hostiles
            .filter((h) => h.position.distanceTo(L) < this.defendRadius || (h.controller && h.controller.target === this.leader))
            .sort((a, c) => a.position.distanceToSquared(L) - c.position.distanceToSquared(L));
        }
        if (threats.length) this.assignments.set(d, threats[defenders++ % threats.length]);
      }
    }
    if (this.order === 'attack' && this.focus && !this.focus.alive) this.focus = null;
  }

  status() {
    const alive = this.alive.length;
    return { alive, total: this.drones.length, order: this.order, label: ORDERS[this.order].label, formation: this.formation, engaged: this.assignments.size,
      autonomy: this.autonomy, override: this.overrideTimer, synced: this.synced, comms: this.net.mode, inflight: this.net.inflight.length,
      proposal: this.proposal ? {
        order: this.proposal.order, label: ORDERS[this.proposal.order].label,
        remaining: Math.max(0, this.proposal.deadline - this.world.time)
      } : null };
  }
}
