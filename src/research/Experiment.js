// Headless experiment runner ("Swarm Lab"). Runs complete engagements with no
// rendering: an AI proxy flies the crewed leader, a drone squad follows a fixed
// order, and raiders attack. Returns per-trial metrics for statistics.
import * as THREE from 'three';
import { CONFIG } from '../config.js';
import { World } from '../core/World.js';
import { Rng } from '../core/rng.js';
import { Ship } from '../entities/Ship.js';
import { FighterAI } from '../ai/FighterAI.js';
import { LaserCannons } from '../combat/Weapons.js';
import { Squad } from '../swarm/Squad.js';
import { createRaider, createDrone, createLocust } from '../game/factory.js';
import { Flock } from '../swarm/Flock.js';
import { SIM_VERSION } from './version.js';
import { Environment } from '../world/Environment.js';
import { createPlayerModel } from '../world/models.js';
import { ReplayController } from './Replay.js';
import { orderParameters } from '../swarm/metrics.js';

let sharedObstacles = null;
function obstacles(scene) {
  if (!sharedObstacles) {
    const env = new Environment(scene, new Rng(0xa57e01d)); // same field as the game
    sharedObstacles = env.buildAsteroids().map((o) => ({ position: o.position.clone(), radius: o.radius }));
  }
  return sharedObstacles;
}

const _v = new THREE.Vector3();

/**
 * Prepare a trial. Returns {step(n) → done?, result()} so the caller can run it
 * in chunks (keeps the browser responsive).
 */
/** Parameters the Swarm Lab can sweep, and how each is applied to a trial. */
export const SWEEPABLE = {
  loss: {
    label: 'packet loss (0–1)',
    apply: (o, v) => {
      o.commsOver = { ...(o.commsOver || {}), loss: v, relay: true, range: o.commsOver?.range ?? 1200, latency: o.commsOver?.latency ?? 0.6 };
    }
  },
  latency: {
    label: 'latency per hop (s)',
    apply: (o, v) => { o.commsOver = { ...(o.commsOver || {}), latency: v, relay: true, range: o.commsOver?.range ?? 1200, loss: o.commsOver?.loss ?? 0.15 }; }
  },
  range: {
    label: 'radio range (m)',
    apply: (o, v) => { o.commsOver = { ...(o.commsOver || {}), range: v, relay: true, latency: o.commsOver?.latency ?? 0.6, loss: o.commsOver?.loss ?? 0.15 }; }
  },
  droneG: { label: 'drone G-limit (g)', apply: (o, v) => { o.droneGLimit = v; } },
  drones: { label: 'drone count', apply: (o, v) => { o.drones = v; } },
  raiderSkill: { label: 'raider skill (0–1)', apply: (o, v) => { o.raiderSkill = v; } },
  locusts: { label: 'locust swarm size', apply: (o, v) => { o.locusts = v; } },
  opLatency: { label: 'operator response latency, median (s)', apply: (o, v) => { o.opLatency = v; } },
  opAccept: { label: 'operator approval probability', apply: (o, v) => { o.opAccept = v; } },
  flak: { label: 'drone flak (0 = off, 1 = on)', apply: (o, v) => { o.flak = !!v; } },
  screenRange: { label: 'screen range from leader (m)', apply: (o, v) => { o.screenRange = v; } },
  screenSpacing: { label: 'screen disk spacing (m)', apply: (o, v) => { o.screenSpacing = v; } },
  screenHold: { label: 'two-stage screen: hold range (m)', apply: (o, v) => { o.screenHold = v; } },
  screenContractAfter: { label: 'two-stage screen: contract after (s)', apply: (o, v) => { o.screenContractAfter = v; } },
  swarmAxes: { label: 'swarm attack axes (groups)', apply: (o, v) => { o.swarmAxes = v; } },
  swarmSpread: { label: 'swarm axes azimuth spread (deg)', apply: (o, v) => { o.swarmSpread = v; } },
  swarmRange: {
    label: 'swarm launch point z = −value (m; default 1500); distance from the leader ≈ value + 800 (the game spawns at 1800–2600 from the pilot)',
    apply: (o, v) => { o.swarmRange = v; }
  },
  swarmStagger: { label: 'swarm group arrival stagger (s)', apply: (o, v) => { o.swarmStagger = v; } },
  screenSplit: { label: 'split screen across threat axes (0/1)', apply: (o, v) => { o.screenSplit = !!v; } },
  splitRule: {
    label: 'split rule: 0 single, 1 always split, 2 gate 4/disk, 3 threat-aware, 4 urgency allocation only (no filters), 5 map rule (threat-aware only against ≥ 3 directions with ≥ 8 drones), 6 map rule latched (the gate is checked only until the split first forms)',
    apply: (o, v) => {
      o.screenSplit = v >= 1;
      o.screenSplitMin = v === 2 ? 4 : 0;
      o.screenSplitRule = v >= 3 ? 'threat' : 'proportional';
      if (v === 4) o.splitThreat = { minShare: 0, minN: 1, overlap: Infinity, horizon: Infinity, newContact: 0 };
      if (v === 5) o.splitThreat = { minGroups: 3, minDrones: 8 };
      if (v === 6) o.splitThreat = { minGroups: 3, minDrones: 8, latch: true };
    }
  },
  splitFilter: {
    label: 'threat-aware split filters as a bitmask: +1 size (≥ 4 and 20%), +2 horizon (due within 15 s), +4 overlap (within 6 s of the first); 0 = urgency split, 7 = threat-aware',
    apply: (o, v) => {
      o.screenSplit = true;
      o.screenSplitMin = 0;
      o.screenSplitRule = 'threat';
      o.splitThreat = { minShare: v & 1 ? 0.2 : 0, minN: v & 1 ? 4 : 1, horizon: v & 2 ? 15 : Infinity, overlap: v & 4 ? 6 : Infinity, newContact: 0 };
    }
  },
  splitHorizon: {
    label: 'urgency split, cover only groups due within H s (≥ 1000 = no limit)',
    apply: (o, v) => {
      o.screenSplit = true;
      o.screenSplitMin = 0;
      o.screenSplitRule = 'threat';
      o.splitThreat = { minShare: 0, minN: 1, overlap: Infinity, newContact: 0, ...(o.splitThreat || {}), horizon: v >= 1000 ? Infinity : v };
    }
  },
  splitOverlap: {
    label: 'urgency split, cover only groups due within W s of the first (≥ 1000 = no limit)',
    apply: (o, v) => {
      o.screenSplit = true;
      o.screenSplitMin = 0;
      o.screenSplitRule = 'threat';
      o.splitThreat = { minShare: 0, minN: 1, horizon: Infinity, newContact: 0, ...(o.splitThreat || {}), overlap: v >= 1000 ? Infinity : v };
    }
  },
  splitLate: {
    label: 'late release: a later group also gets a disk once it is within L s of arriving (with the overlap filter; 0 = off)',
    apply: (o, v) => {
      o.screenSplit = true;
      o.screenSplitMin = 0;
      o.screenSplitRule = 'threat';
      o.splitThreat = { minShare: 0, minN: 1, horizon: Infinity, overlap: Infinity, newContact: 0, ...(o.splitThreat || {}), late: v > 0 ? v : -Infinity };
    }
  },
  splitNewContact: {
    label: 'new contact: a group that appears more than G s after the first contact gets its own disk at once (G in s; default 4 for the threat-aware and value rules; 0 = off). With no split set, any value, 0 included, also turns on the threat-aware split',
    apply: (o, v) => {
      if (!o.screenSplit) {
        o.screenSplit = true;
        o.screenSplitMin = 0;
        o.screenSplitRule = 'threat';
      } o.splitThreat = { ...(o.splitThreat || {}), newContact: v > 0 ? v : 0 };
    }
  },
  splitNewAxis: {
    label: 'new axis: a bearing cluster more than θ° from every cluster at the first split counts as a new contact (θ in °; default 45 for the threat-aware and value rules; 0 = off). With no split set, any value, 0 included, also turns on the threat-aware split',
    apply: (o, v) => {
      if (!o.screenSplit) {
        o.screenSplit = true;
        o.screenSplitMin = 0;
        o.screenSplitRule = 'threat';
      } o.splitThreat = { ...(o.splitThreat || {}), newAxis: v > 0 ? v : 0 };
    }
  },
  contactRange: {
    label: 'new-contact timing: range within which locusts count as seen (m; default 2500, the clustering range)',
    apply: (o, v) => { o.contactRange = v; }
  },
  screenPolicy: {
    label: 'fixed screen policy, as chosen in the revealed drone-value protocol: 1 urgency (cover every group), 2 threat-aware, 3 single (0 = none)',
    apply: (o, v) => { o.screenPolicy = [null, 'urgency', 'threat', 'single'][v] || null; },
  },
  switchOperator: {
    label: 'simulated mid-fight policy switcher (with screenPolicy): 0 none, 1 new wave → cover every group, 2 pilot damage ≥ 60 → cover every group, 3 erratic (random switch, mean 15 s)',
    apply: (o, v) => { o.switchOperator = v; },
  },
  trackRange: { label: 'wing sensor range for the threat axis and split clustering (m; default 2500)', apply: (o, v) => { o.trackRange = v; } },
  sensorDelay: {
    label: 'split-screen sensor: mean detection delay per locust after it comes within contact range (s, exponential; default 0 = instant)',
    apply: (o, v) => { o.sensorDelay = v; }
  },
  splitMinN: {
    label: 'urgency split, cover only groups of ≥ N locusts (size threshold)',
    apply: (o, v) => {
      o.screenSplit = true;
      o.screenSplitMin = 0;
      o.screenSplitRule = 'threat';
      o.splitThreat = { minShare: 0, minN: v, overlap: Infinity, horizon: Infinity, newContact: 0 };
    }
  },
  droneValue: {
    label: 'value-of-drones split (policy selector: urgency, threat-aware, 2 s window, single): λ = pilot damage points per drone',
    apply: (o, v) => { o.screenSplit = true; o.screenSplitMin = 0; o.screenSplitRule = 'value'; o.droneValue = v; }
  },
  valueBands: {
    label: 'value-of-drones selector bands: 3 (default: urgency, threat-aware, single) or 4 (adds the 2 s window between threat-aware and single)',
    apply: (o, v) => { o.droneValueModel = { ...(o.droneValueModel || {}), breaks: v >= 4 ? [6.5, 20.5, 36.5] : [6.5, 21] }; }
  },
  droneValueThreshold: {
    label: 'value-of-drones per-group threshold rule (ablation): λ = pilot damage points per drone',
    apply: (o, v) => { o.screenSplit = true; o.screenSplitMin = 0; o.screenSplitRule = 'valueThreshold'; o.droneValue = v; }
  },
  trackPeriod: { label: 'automation sensor: track scan period (s; 0 = perfect, current picture)', apply: (o, v) => { o.trackPeriod = v; } },
  trackNoise: { label: 'automation sensor: track position noise per axis (m, Gaussian; with trackPeriod)', apply: (o, v) => { o.trackNoise = v; } },
  openingHoldMode: { label: 'opening hold mode: 0 always, 1 only while no locust is within track range (default 1), 2 as 1 and also each attack after a form-up, 3 as 2 but only while a raider is within openingHoldRange, 4 as 2 but the wing escorts (defend) during the hold', apply: (o, v) => { o.openingHoldMode = v; } },
  defendTriggerExtra: { label: 'tempo counter: from defend, screen a swarm this many m earlier (0 = off; chatters between defend and screen, FINDINGS §36)', apply: (o, v) => { o.defendTriggerExtra = v; } },
  forwardEscort: { label: 'forward escort: share of defending drones that take screen stations once a swarm is in sight (0 = off)', apply: (o, v) => { o.forwardEscort = v; } },
  maxAxes: { label: 'split screen: most bearing clusters (default 4 for the threat-aware and value rules, 3 otherwise)', apply: (o, v) => { o.maxAxes = v; } },
  screenReserve: { label: 'split screen: drones kept out of a split as a reserve disk 200 m out (0 = off)', apply: (o, v) => { o.screenReserve = v; } },
  splitEarlyAt: { label: 'early-split feint (feintMode 3): waypoint at this fraction of the group\'s distance (default 0.6)', apply: (o, v) => { o.splitEarlyAt = v; } },
  swarmExit: { label: 'swarm-trigger hysteresis: once screening, keep screening while any locust is within trigger + H m (default 300 since FINDINGS §38; 0 = off)', apply: (o, v) => { o.swarmExit = v; } },
  openingHoldRange: { label: 'opening hold mode 3: hold only while a raider is within this range (m; default 1000)', apply: (o, v) => { o.openingHoldRange = v; } },
  openingHold: { label: 'opening hold: the automation\'s first attack order waits this many s (default 6 since FINDINGS §34; 0 = off, as before)', apply: (o, v) => { o.openingHold = v; } },
  feintMode: { label: 'feint: 0 re-route through the weakest disk, 1 through the gap, 2 attack the screen (target drones), 3 split early (half via a gap, at once)', apply: (o, v) => { o.feintMode = v; } },
  feint: { label: 'orienting enemy: the last locust group re-routes through the weakest disk this many s after the split forms (< 0 = off)', apply: (o, v) => { o.feint = v; } },
  splitCommit: { label: 'split commitment: a group keeps its disk once given one (0/1)', apply: (o, v) => { o.splitCommit = !!v; } },
  swarmSideShare: { label: 'share of locusts in the last (side) group, rest even (0 = even groups)', apply: (o, v) => { o.swarmSideShare = v; } },
  swarmMainShare: { label: 'share of locusts in the main group (0 = even groups)', apply: (o, v) => { o.swarmMainShare = v; } },
  splitGate: {
    label: 'split gate: −1 single screen, 0 always split, N split only if every disk gets ≥ N drones',
    apply: (o, v) => { o.screenSplit = v >= 0; o.screenSplitMin = Math.max(0, v); }
  },
  safety: { label: 'drone safety layer around leader (0/1)', apply: (o, v) => { o.safety = { ...(o.safety || {}), enabled: !!v }; } },
  safetyRadius: { label: 'safety keep-out radius (m)', apply: (o, v) => { o.safety = { ...(o.safety || {}), radius: v }; } },
  holdFire: { label: 'hold fire when leader near line of fire (0/1)', apply: (o, v) => { o.safety = { ...(o.safety || {}), holdFire: !!v }; } },
  overrideHold: { label: 'override hold: s an operator order suppresses adaptive automation', apply: (o, v) => { o.overrideHold = v; } },
  retaskDelay: { label: 're-tasking delay τ per drone and order change (s)', apply: (o, v) => { o.retaskDelay = v; } },
  adaptiveHold: { label: 'adaptive override hold from operator insistence (0/1)', apply: (o, v) => { o.adaptiveHold = !!v; } },
  retaskLead: { label: 'dead-time compensation: screen a swarm lead·τ m earlier (lead in m/s; default 230 since FINDINGS §37, acts only with a re-tasking delay; 0 = off)', apply: (o, v) => { o.retaskLead = v; } },
  overrideOperator: {
    label: 'simulated override operator: 0 none, 1 panicky, 2 random, 3 anticipatory',
    apply: (o, v) => { o.overrideOperator = ['none', 'panic', 'random', 'anticipate'][v] || 'none'; }
  },
  startOrder: { label: 'adaptive wing\'s starting order: 0 defend (default), 1 form up (as at the start of a game wave)', apply: (o, v) => { o.startOrder = v; } },
  raiderDelay: { label: 'raiders arrive this many s after the start (spawned relative to the leader then; 0 = at the start)', apply: (o, v) => { o.raiderDelay = v; } },
  swarmDelay: { label: 'swarm arrives this many s after the start (spawned relative to the leader then)', apply: (o, v) => { o.swarmDelay = v; } },
  shipCollisions: { label: 'ship–ship collisions (0/1)', apply: (o, v) => { o.shipCollisions = !!v; } },
};

/**
 * Simulated operator who overrides an adaptive wing (management by exception).
 * Each override is a squad command; the automation then stays suppressed for
 * `overrideHold` s. Reaction latency lognormal (median `latency` s, σ = 0.5),
 * own RNG stream. Types:
 *   panic      — "cover me": when the leader is hit and the order isn't Defend, orders Defend.
 *   random     — a uniformly random wing command at Poisson rate `rate` (1/s).
 *   anticipate — orders Screen as soon as ≥ 4 locusts are within `early` m (the automation
 *                waits for 1.8 km); orders Attack once no locust is within early + 400 m while
 *                screening (hysteresis, so it cannot alternate at the boundary).
 */
class OverrideOperator {
  /**
   * @param {any} world
   * @param {any} squad
   * @param {any} leader
   * @param {{type?: string, latency?: number, rate?: number, early?: number, arms?: any}} [opts]
   */
  constructor(world, squad, leader, { type, latency = 1.5, rate = 1 / 15, early = 2600, arms = null } = {}) {
    this.world = world; this.squad = squad; this.leader = leader; this.type = type; this.latency = latency; this.rate = rate; this.early = early;
    this.rng = world.stream('overrideOperator'); this.pending = null; this.hit = false; this.overrides = 0;
    // Counterfactual arms for trust calibration: { k: 'suppress' | hold s } for the episode starting at attempt k.
    this.arms = arms || {}; this.attempts = 0; this.suppressed = 0; this.log = []; this.episode = null;
    this.nextRandom = this._exp();
    world.events.on('shipDamaged', ({ ship }) => { if (ship === leader) this.hit = true; });
  }
  _exp() { return -Math.log(Math.max(1e-12, this.rng.next())) / this.rate; }
  _lat() {
    const u1 = Math.max(1e-12, this.rng.next()), u2 = this.rng.next();
    return this.latency * Math.exp(0.5 * Math.sqrt(-2 * Math.log(u1)) * Math.cos(2 * Math.PI * u2));
  }
  _press(cmds) {
    const k = this.attempts++, sq = this.squad, L = this.leader.position, t = this.world.time, key = cmds.join('+');
    // An arm applies to the whole override *episode*: override k and any repeat of the same
    // order within the 20 s it would have held. Otherwise a persistent operator would simply
    // re-issue a suppressed order a moment later, and 'suppress' would only measure a delay.
    let arm;
    if (this.episode && this.episode.key === key && t < this.episode.until) arm = this.episode.arm;
    else { arm = this.arms[k]; this.episode = arm !== undefined ? { key, until: t + 20, arm } : null; }
    const near = this.world.hostilesOf('blue').filter((h) => h.kind === 'locust' && h.position.distanceTo(L) < 2500).length;
    this.log.push({
      k, tick: this.world.tick, t: +this.world.time.toFixed(2), cmds, orderBefore: sq.order,
      locustsNear: near, hullBefore: +this.leader.hull.toFixed(1), arm: arm ?? null
    });
    if (arm === 'suppress') { this.suppressed++; return; }
    for (const c of cmds) sq.command(c, null);
    this.log[this.log.length - 1].orderAfter = sq.order;
    if (typeof arm === 'number') sq.overrideTimer = arm;
    this.overrides++;
  }
  step() {
    const t = this.world.time, sq = this.squad;
    if (!this.leader.alive) return;
    if (this.pending) { if (t >= this.pending.at) { const p = this.pending; this.pending = null; if (p.when()) this._press(p.cmds()); } return; }
    if (this.type === 'panic') {
      if (this.hit && sq.order !== 'defend') this.pending = { at: t + this._lat(), when: () => sq.order !== 'defend', cmds: () => ['squadDefend'] };
      this.hit = false;
    } else if (this.type === 'random') {
      if (t >= this.nextRandom) {
        const c = ['squadAttack', 'squadDefend', 'squadFormUp', 'squadRecall'][Math.floor(this.rng.next() * 4)];
        this._press([c]); this.nextRandom = t + this._exp();
      }
    } else if (this.type === 'anticipate') {
      const L = this.leader.position, loc = this.world.hostilesOf('blue').filter((h) => h.kind === 'locust');
      const near = loc.filter((h) => h.position.distanceTo(L) < this.early).length;
      if (near >= 4 && sq.order !== 'screen') this.pending = {
        at: t + this._lat(), when: () => sq.order !== 'screen',
        cmds: () => (sq.order === 'defend' ? ['squadDefend'] : ['squadDefend', 'squadDefend'])
      };
      else if (sq.order === 'screen' && !loc.some((h) => h.position.distanceTo(L) < this.early + 400) && this.world.hostilesOf('blue').length) this.pending = {
        at: t + this._lat(), when: () => sq.order === 'screen', cmds: () => ['squadAttack']
      };
    }
  }
}

/**
 * Replays recorded operator orders open-loop (counterfactuals for human study
 * replays, where the operator cannot react to the changed situation): each
 * entry {tick, cmds} is issued at that tick. `hold` (s) replaces the hold of
 * every replayed order; null keeps the squad's own.
 */
class ScriptedOperator {
  constructor(world, squad, script, hold = null) {
    this.world = world;
    this.squad = squad;
    this.script = script;
    this.hold = hold;
    this.i = 0;
    this.overrides = 0;
    this.log = [];
  }
  step() {
    const tk = this.world.tick, sq = this.squad;
    while (this.i < this.script.length && this.script[this.i].tick <= tk) {
      const e = this.script[this.i++];
      if (e.tick < tk) continue; // a tick the replay skipped (cannot happen with identical stepping)
      for (const c of e.cmds) sq.command(c, null);
      if (this.hold !== null) sq.overrideTimer = this.hold;
      this.overrides++; this.log.push({ k: this.overrides - 1, tick: tk, cmds: e.cmds });
    }
  }
}

/** Records what the leader's controller outputs each tick (same format as replay recordings). */
/**
 * Simulated pilot who switches the screen policy mid-fight (FINDINGS §30), standing in for the
 * revealed drone-value protocol's policy switching. Kinds: 1 'new wave': when locusts appear after the
 * first second, switch to covering every group; 2 'damage': once the pilot has taken 60 points, switch
 * to covering every group; 3 'erratic': switch to a random other policy at exponential intervals (mean
 * 15 s), from its own 'switcher' stream.
 */
class PolicySwitcher {
  constructor(world, squad, damageTaken, kind) {
    this.world = world; this.squad = squad; this.damageTaken = damageTaken; this.kind = kind;
    this.seen = new Set(); this.rng = world.stream('switcher'); this.next = this._interval();
  }
  _interval() { return -15 * Math.log(1 - this.rng.next()); }
  step() {
    const sq = this.squad, t = this.world.time;
    if (this.kind === 1) {
      let fresh = false;
      for (const s of this.world.ships) if (s.kind === 'locust' && !this.seen.has(s)) { this.seen.add(s); if (t > 1) fresh = true; }
      if (fresh) sq.setScreenPolicy('urgency');
    } else if (this.kind === 2) {
      if (this.damageTaken() >= 60) sq.setScreenPolicy('urgency');
    } else if (this.kind === 3 && t >= this.next) {
      const others = ['urgency', 'threat', 'single'].filter((p) => p !== sq.screenPolicy);
      sq.setScreenPolicy(others[Math.floor(this.rng.next() * others.length)]);
      this.next = t + this._interval();
    }
  }
}

/**
 * An orienting enemy (FINDINGS §31): locust group `group` observes the wing and, `delay` s after the wing's
 * split screen has formed (two or more disks), re-routes every one of its locusts through the weakest other
 * disk (the one with the fewest drones, not on the group's own bearing): each flies to a point 300 m beyond
 * that disk, then resumes its attack. It decides once. Modes (FINDINGS §32–33): 0 that route; 1 through the gap
 * between disks instead; 2 attack the screen (no new route: the group's locusts target the nearest drone);
 * 3 split early (at once, half the group re-routes; see _splitEarly).
 */
class FeintPlanner {
  constructor(world, squad, leader, group, delay, mode = 0, earlyAt = 0.6) {
    this.world = world; this.squad = squad; this.leader = leader; this.group = group; this.delay = delay; this.mode = mode; this.earlyAt = earlyAt;
    /** @type {((ship: any) => void) | null} diagnostic hook: re-tag a locust of the early-split half */
    this.retag = null;
    this.since = null; this.firedAt = null; this._via = new THREE.Vector3();
  }
  step() {
    if (this.firedAt !== null) return;
    const sq = this.squad, t = this.world.time;
    if (this.mode === 3) { this._splitEarly(t); return; }
    if (sq.screenAxes.length >= 2) { if (this.since === null) this.since = t; } else this.since = null;
    if (this.since === null || t - this.since < this.delay) return;
    const mine = this.world.ships.filter((s) => s.alive && s.swarmGroup === this.group);
    if (!mine.length) return;
    const c = new THREE.Vector3();
    for (const s of mine) c.add(s.position);
    c.multiplyScalar(1 / mine.length).sub(this.leader.position).normalize();   // the group's own bearing
    if (this.mode === 2) {
      // Attack the screen: no change of route; every locust of the group now targets the nearest drone.
      for (const s of mine) if (s.controller) { s.controller.preyDrones = true; s.controller.retarget = 0; }
      this.firedAt = +t.toFixed(2);
      return;
    }
    if (this.mode === 1) {
      // Gap feint: aim for the bisector of two disk axes that lies farthest from every disk, just outside them.
      const axes = sq.screenAxes.map((u) => u.clone().normalize());
      let best = null, bestMin = -Infinity;
      for (let i = 0; i < axes.length; i++) for (let j = i + 1; j < axes.length; j++) {
        const b = axes[i].clone().add(axes[j]);
        if (b.lengthSq() < 0.01) continue;
        b.normalize();
        const minAngle = Math.min(...axes.map((u) => Math.acos(Math.max(-1, Math.min(1, u.dot(b))))));
        if (minAngle > bestMin) { bestMin = minAngle; best = b; }
      }
      if (!best) return;
      const R = sq.screenRangeNow() + 100;
      const via = () => this._via.copy(this.leader.position).addScaledVector(best, R);
      for (const s of mine) if (s.controller) s.controller.via = via;
      this.firedAt = +t.toFixed(2);
      return;
    }
    const counts = sq.screenAxes.map(() => 0);
    for (const [, g] of sq._screenGroup) counts[g.k]++;
    let k = -1;
    sq.screenAxes.forEach((u, i) => {
      if (u.clone().normalize().dot(c) > 0.7) return;   // not its own disk
      if (k < 0 || counts[i] < counts[k]) k = i;
    });
    if (k < 0) return;
    const u = sq.screenAxes[k].clone().normalize(), R = sq.screenRangeNow() + 300;
    const via = () => this._via.copy(this.leader.position).addScaledVector(u, R);
    for (const s of mine) if (s.controller) s.controller.via = via;
    this.firedAt = +t.toFixed(2);
  }

  /**
   * Early split (mode 3): as soon as the group is in the fight, before the wing has seen it, every second
   * locust of it re-routes via a point on the bisector of its own bearing and the nearest other group's,
   * at earlyAt (default 0.6) of its distance from the pilot; the group thus arrives as two. The decision delay is ignored.
   */
  _splitEarly(t) {
    const L = this.leader.position;
    const centroid = (g) => {
      const c = new THREE.Vector3();
      const m = this.world.ships.filter((s) => s.alive && s.swarmGroup === g);
      for (const s of m) c.add(s.position);
      return m.length ? { m, c: c.multiplyScalar(1 / m.length) } : null;
    };
    const own = centroid(this.group);
    if (!own) return;
    const u = own.c.clone().sub(L).normalize(), R = this.earlyAt * own.c.distanceTo(L);
    let best = null;
    for (let g = 0; g < this.group; g++) {
      const o = centroid(g);
      if (!o) continue;
      const v = o.c.clone().sub(L).normalize();
      if (!best || v.dot(u) > best.dot(u)) best = v;
    }
    if (!best) return;
    const b = u.clone().add(best);
    if (b.lengthSq() < 0.01) return;
    b.normalize();
    const via = () => this._via.copy(this.leader.position).addScaledVector(b, R);
    own.m.forEach((s, i) => { if (i % 2 && s.controller) { s.controller.via = via; if (this.retag) this.retag(s); } });
    this.firedAt = +t.toFixed(2);
  }
}

class LeaderRecorder {
  constructor(inner) { this.inner = inner; this.controls = []; }
  get target() { return this.inner.target; }
  get state() { return this.inner.state; }
  onDamaged(ship, source) { if (this.inner.onDamaged) this.inner.onDamaged(ship, source); }
  update(ship, dt) {
    const c = this.inner.update(ship, dt);
    this.controls.push([c.pitch, c.yaw, c.roll, c.throttle, c.boost ? 1 : 0, c.firePrimary ? 1 : 0, c.fireSecondary ? 1 : 0]);
    return c;
  }
}

/**
 * Simulated human operator for consent/veto automation levels: responds to
 * each wing proposal after a lognormal latency (median `latency` s, σ=0.5) and
 * approves with probability `accept` (else rejects/vetoes). Own RNG stream.
 */
class SimOperator {
  constructor(world, squad, { latency = 2.5, accept = 0.8 } = {}) {
    this.world = world; this.squad = squad; this.latency = latency; this.accept = accept;
    this.rng = world.stream('operator'); this.pending = null;
  }
  step() {
    const sq = this.squad, pr = sq.proposal, t = this.world.time;
    if (!pr) { this.pending = null; return; }
    if (!this.pending || this.pending.pr !== pr) {
      const u1 = Math.max(1e-12, this.rng.next()), u2 = this.rng.next();
      const z = Math.sqrt(-2 * Math.log(u1)) * Math.cos(2 * Math.PI * u2);
      this.pending = { pr, at: t + this.latency * Math.exp(0.5 * z), ok: this.rng.next() < this.accept };
    }
    if (t < this.pending.at) return;
    const fam = { attack: 'squadAttack', defend: 'squadDefend', screen: 'squadDefend', formUp: 'squadFormUp', recall: 'squadRecall' }[pr.order];
    if (this.pending.ok) sq.command(fam, pr.focus);
    else sq.vetoProposal();
    this.pending = null;
  }
}

export function createTrial({
  seed = 1, drones = 0, order = 'defend', formation = 'wedge', raiders = 6, locusts = 0, comms = 'ideal',
  commsOver = null, droneGLimit = null, opLatency = 2.5, opAccept = 0.8, flak = CONFIG.drone.flak.enabled,
  raiderSkill = 0.6, leaderSkill = 0.6, screenRange = null, screenSpacing = null, screenHold = null,
  screenContractAfter = null, swarmAxes = 1, swarmSpread = 360, swarmStagger = 0, screenSplit = false,
  screenSplitMin = 0, screenSplitRule = 'proportional', splitThreat = null, droneValue = null,
  droneValueModel = null, splitCommit = null, swarmMainShare = 0, swarmSideShare = 0, swarmRange = null,
  contactRange = null, trackRange = null, sensorDelay = null, screenPolicy = null, switchOperator = 0, screenAt = null, delayDecision = null, openingHold = null, openingHoldMode = null, openingHoldRange = null, swarmExit = null, defendTriggerExtra = 0, forwardEscort = 0, maxAxes = null, screenReserve = 0, splitEarlyAt = 0.6, trackPeriod = 0, trackNoise = 0, feint = null, feintMode = 0, overrideHold = null, retaskDelay = null,
  retaskLead = null, adaptiveHold = null, overrideOperator = 'none', overrideArms = null, recordLeader = false,
  leaderControls = null, scriptedCommands = null, scriptedHold = null, swarmDelay = 0, raiderDelay = 0, startOrder = 0, safety = null,
  shipCollisions = CONFIG.collisions.ships, maxTime = 180, withAsteroids = true, world: hostWorld = null,
  withMesh = false
}) {
  // Headless by default; the game passes its own world (withMesh) to spectate a trial in 3D.
  let world;
  if (hostWorld) {
    world = hostWorld;
    world.clearShips(); world.rng.seed(seed); world.time = 0; world.tick = 0;
    if (!withAsteroids) world.obstacles = [];
  } else {
    world = new World(new THREE.Scene(), seed);
    world.obstacles = withAsteroids ? obstacles(new THREE.Scene()) : [];
  }
  const rng = world.rng;

  // Leader controller: the AI pilot; optionally recorded (recordLeader) or replaced by an
  // open-loop replay of recorded controls (leaderControls), as for a human study replay.
  /** @type {FighterAI | ReplayController | LeaderRecorder} */
  let leaderCtl = leaderControls ? new ReplayController({ controls: leaderControls }) : new FighterAI({ world, skill: leaderSkill, rngKey: 'leader' });
  if (recordLeader && !leaderControls) leaderCtl = new LeaderRecorder(leaderCtl);
  const leader = new Ship({
    world, team: 'blue', kind: 'leader', name: 'Leader', stats: CONFIG.player,
    mesh: withMesh ? createPlayerModel() : null, controller: leaderCtl, pilot: CONFIG.pilot
  });
  leader.object.position.set(0, 0, 800);
  leader.velocity.set(0, 0, -60);
  leader.weapons.push(new LaserCannons(CONFIG.player.lasers));
  world.addShip(leader);

  const squad = new Squad(world, leader, { comms });
  if (commsOver) squad.net.configure(commsOver);
  // 'auto' = original adaptive policy (defend vs swarms); 'autoScreen' = current default (screen vs swarms).
  if (order === 'auto' || order === 'autoScreen') {
    squad.autonomy = 'adaptive';
    squad.order = startOrder === 1 ? 'formUp' : 'defend';   // startOrder (FINDINGS §38): form up, as at a game wave's start
    squad.swarmResponse = order === 'auto' ? 'defend' : 'screen';
  }
  else if (order === 'consent' || order === 'veto') { squad.autonomy = order; squad.order = 'defend'; }
  else squad.order = order;
  const operator = (order === 'consent' || order === 'veto') ? new SimOperator(world, squad, { latency: opLatency, accept: opAccept }) : null;
  const overrider = scriptedCommands ? new ScriptedOperator(world, squad, scriptedCommands, scriptedHold)
    : overrideOperator && overrideOperator !== 'none' ? new OverrideOperator(world, squad, leader, { type: overrideOperator, arms: overrideArms }) : null;
  squad.formation = formation;
  if (screenRange !== null) squad.screenRange = screenRange;
  if (screenSpacing !== null) squad.screenSpacing = screenSpacing;
  if (screenHold !== null) squad.screenHold = screenHold;
  if (screenContractAfter !== null) squad.screenContractAfter = screenContractAfter;
  squad.screenSplit = screenSplit;
  squad.screenSplitMin = screenSplitMin;
  squad.screenSplitRule = screenSplitRule;
  if (splitThreat) Object.assign(squad.splitThreat, splitThreat);
  if (contactRange) squad.contactRange = contactRange;
  if (trackRange) squad.trackRange = trackRange;
  if (sensorDelay) squad.sensorDelay = sensorDelay;
  // Fixed screen policy (revealed drone-value protocol) and an optional simulated mid-fight switcher.
  if (screenPolicy) { squad.screenSplit = true; squad.screenSplitRule = 'value'; squad.screenPolicy = screenPolicy; }
  if (screenAt !== null) squad.screenAt = screenAt;
  if (delayDecision) squad.delayDecision = delayDecision;
  if (openingHold !== null) squad.openingHold = openingHold;
  if (openingHoldMode !== null) squad.openingHoldMode = openingHoldMode;
  if (openingHoldRange !== null) squad.openingHoldRange = openingHoldRange;
  if (swarmExit !== null) squad.swarmExit = swarmExit;
  squad.defendTriggerExtra = defendTriggerExtra; squad.forwardEscort = forwardEscort;
  if (maxAxes !== null) squad.maxAxes = maxAxes;
  squad.screenReserve = screenReserve;
  if (trackPeriod > 0) { squad.trackPeriod = trackPeriod; squad.trackNoise = trackNoise || 0; }
  const feinter = feint !== null && feint >= 0 && locusts && swarmAxes > 1 ? new FeintPlanner(world, squad, leader, Math.round(swarmAxes) - 1, feint, feintMode, splitEarlyAt) : null;
  const switcher = screenPolicy && switchOperator ? new PolicySwitcher(world, squad, () => m.leaderDamage, switchOperator) : null;
  if (droneValue !== null) squad.droneValue = droneValue;
  if (droneValueModel) Object.assign(squad.droneValueModel, droneValueModel);
  if (splitCommit !== null) squad.splitCommit = splitCommit;
  if (overrideHold !== null) { squad.overrideHold = overrideHold; squad.holdNow = overrideHold; }
  if (adaptiveHold !== null) squad.holdAdapt.enabled = adaptiveHold;
  if (retaskDelay !== null) squad.retaskDelay = retaskDelay;
  if (retaskLead !== null) squad.retaskLeadSpeed = retaskLead;
  if (safety) Object.assign(squad.safety, safety);
  world.shipCollisions = shipCollisions;
  for (let i = 0; i < drones; i++) {
    const d = createDrone(world, { name: `D${i + 1}`, withMesh, flak });
    if (droneGLimit) d.flight.p = { ...d.flight.p, gLimit: droneGLimit, rcsThrust: d.flight.p.mass * Math.min(150, droneGLimit * 9.81) };
    squad.add(d);
    squad.slotFor(d, d.object.position);
    d.velocity.copy(leader.velocity);
    world.addShip(d);
  }

  const center = new THREE.Vector3(rng.range(-600, 600), rng.range(-300, 300), -1800);
  const pendingRaiders = [];   // raiderDelay > 0: spawned later at the same offset from the leader (same RNG draws)
  for (let i = 0; i < raiders; i++) {
    const pos = rng.unitVector(_v).multiplyScalar(rng.range(60, 350)).add(center).clone();
    if (raiderDelay > 0) {
      const rel = pos.clone().sub(leader.position);
      pendingRaiders.push({ at: raiderDelay, spawn: () => world.addShip(createRaider(world, { position: rel.clone().add(leader.position), lookAt: leader.position, skill: raiderSkill, index: i, withMesh })) });
    } else world.addShip(createRaider(world, { position: pos, lookAt: leader.position, skill: raiderSkill, index: i, withMesh }));
  }

  // Locust swarm. Multi-axis attacks: locust i joins group i % swarmAxes; group k's
  // centre is the single-swarm centre rotated about the leader by azimuth k·Δ
  // (Δ = spread/K for a full circle, else spread/(K−1)), and it launches k·stagger s
  // late, at the same offset from the leader. RNG draws are identical for any K.
  const pendingLocusts = [];
  let onTagged = null;   // set once the diagnostic exists (locusts launched at t = 0 are counted then)
  if (locusts) {
    const flock = new Flock(world);
    const lc = new THREE.Vector3(rng.range(-800, 800), rng.range(-300, 300), -(swarmRange || 1500));
    const K = Math.max(1, Math.round(swarmAxes));
    const dAz = K === 1 ? 0 : (swarmSpread >= 360 ? 2 * Math.PI / K : (swarmSpread * Math.PI / 180) / (K - 1));
    const az0 = swarmSpread >= 360 ? 0 : -dAz * (K - 1) / 2;
    const rel0 = lc.clone().sub(leader.position), yAxis = new THREE.Vector3(0, 1, 0);
    for (let i = 0; i < locusts; i++) {
      // Even groups (i mod K), or a main group of swarmMainShare·N with the rest spread over the others.
      // Or a side group (the last) of swarmSideShare·N with the rest spread evenly over the others.
      const nMain = swarmMainShare > 0 && K > 1 ? Math.round(swarmMainShare * locusts) : 0;
      const nSide = !nMain && swarmSideShare > 0 && K > 1 ? Math.round(swarmSideShare * locusts) : 0;
      const k = nMain ? (i < nMain ? 0 : 1 + ((i - nMain) % (K - 1))) : nSide ? (i < nSide ? K - 1 : (i - nSide) % (K - 1)) : i % K;
      const jitter = rng.unitVector(_v).multiplyScalar(rng.range(10, 120)).clone();
      const a = az0 + k * dAz;
      const rel = rel0.clone().applyAxisAngle(yAxis, a).add(jitter);
      // Unrotated groups use the original expression exactly (bit-identical to single-swarm trials).
      // swarmGroup: read-only tag for the per-group diagnostic (never read by the simulation).
      const tag = (sh) => { sh.swarmGroup = k; if (onTagged) onTagged(sh); return sh; };
      const spawn = () => tag(world.addShip(createLocust(
        world, flock,
        { position: a === 0 ? lc.clone().add(jitter) : rel.clone().add(leader.position), lookAt: leader.position, index: i, withMesh }
      )));
      // Late swarm: spawn relative to where the leader is when it arrives.
      if (swarmDelay > 0) pendingLocusts.push({ at: swarmDelay + k * Math.max(0, swarmStagger), spawn: () => tag(world.addShip(createLocust(
        world, flock,
        { position: rel.clone().add(leader.position), lookAt: leader.position, index: i, withMesh }
      ))) });
      else if (k === 0 || swarmStagger <= 0) spawn(); else pendingLocusts.push({ at: k * swarmStagger, spawn });
    }
    pendingLocusts.sort((x, y) => x.at - y.at);
  }
  if (pendingRaiders.length) { pendingLocusts.push(...pendingRaiders); pendingLocusts.sort((x, y) => x.at - y.at); }   // one pending-spawn queue

  const m = {
    seed, drones, order, formation, raiders, locusts, comms, raiderSkill, leaderSkill,
    outcome: 'timeout', time: 0, raidersKilled: 0, killsByLeader: 0, killsByDrones: 0, dronesLost: 0,
    leaderDamage: 0, droneDamage: 0, glocs: 0, maxLeaderStrain: 0,
    shots: { blue: 0, red: 0 }, hits: { blue: 0, red: 0 }, firstKillTime: null,
    leaderDroneContacts: 0, maxContactSpeed: 0, leaderRammed: 0,
    wing: { samples: 0, polarization: 0, milling: 0, dispersion: 0, nnd: 0, alive: 0 },
    // Per-group diagnostic (read-only): pilot damage by source, and for each locust group k its spawn,
    // first-seen, first-covered and arrival times, screening drones on its bearing, and how its locusts died.
    diag: { dmgRaider: 0, dmgOther: 0, groups: [] },
  };
  const grp = (k) => {
    const G = m.diag.groups;
    while (G.length <= k) G.push({
      n: 0, spawnT: null, seenT: null, coverT: null, arriveT: null, coverSeen: null, coverArrive: null,
      coverSum: 0, coverN: 0, dmg: 0, hits: 0, killedDrone: 0, killedLeader: 0, expended: 0, offAxis: null,
      travel: null
    });
    return G[k];
  };
  const onSpawn = (ship) => { if (ship.swarmGroup === undefined) return; const g = grp(ship.swarmGroup); g.n++; if (g.spawnT === null) g.spawnT = world.time; };
  for (const s of world.ships) onSpawn(s);   // groups launched at t = 0
  onTagged = onSpawn;
  // Early split (feintMode 3): the half that re-routes is tagged as its own group (index swarmAxes) for the
  // per-group diagnostic, so its damage, cover and arrival can be traced (FINDINGS §35; read-only).
  if (feinter) feinter.retag = (s) => { grp(s.swarmGroup).n--; s.swarmGroup = Math.round(swarmAxes); const g = grp(s.swarmGroup); g.n++; if (g.spawnT === null) g.spawnT = world.time; };
  const ev = world.events;
  ev.on('laserFired', ({ ship }) => { m.shots[ship.team]++; });
  ev.on('boltHit', ({ bolt }) => { m.hits[bolt.team]++; });
  ev.on('shipDamaged', ({ ship, amount, source }) => {
    if (ship === leader) {
      m.leaderDamage += amount;
      if (source && source.swarmGroup !== undefined) { const g = grp(source.swarmGroup); g.dmg += amount; g.hits++; }
      else if (source && source.kind === 'raider') m.diag.dmgRaider += amount; else m.diag.dmgOther += amount;
    } else if (ship.kind === 'drone') m.droneDamage += amount;
  });
  ev.on('pilotGLOC', ({ ship }) => { if (ship === leader) m.glocs++; });
  ev.on('shipsCollided', ({ a, b, speed }) => {
    const other = a === leader ? b : b === leader ? a : null;
    if (!other) return;
    if (other.kind === 'drone') { m.leaderDroneContacts++; m.maxContactSpeed = Math.max(m.maxContactSpeed, speed); } else m.leaderRammed++;
  });
  // Where raiders die (FINDINGS §34 mechanism): time, distance from the leader, killed by a drone?
  const raiderDeaths = [];
  ev.on('shipDestroyed', ({ ship, source }) => {
    if (ship.kind === 'raider') raiderDeaths.push({ t: +world.time.toFixed(2), d: Math.round(ship.position.distanceTo(leader.position)), drone: !!(source && source.kind === 'drone') });
    if (ship.team === 'red') {
      m.raidersKilled++;
      if (m.firstKillTime === null) m.firstKillTime = world.time;
      if (source === leader) m.killsByLeader++; else if (source && source.kind === 'drone') m.killsByDrones++;
      if (ship.swarmGroup !== undefined) {
        const g = grp(ship.swarmGroup);
        if (source === leader) g.killedLeader++;
        else if (source && source.kind === 'drone') g.killedDrone++;
        else g.expended++;
      }
    } else if (ship.kind === 'drone') m.dronesLost++;
  });

  // Diagnostic sampler (10 Hz, read-only). Bearing of group k = unit vector from the leader to its locusts' centroid.
  // A drone covers group k if it is on a screen order and its screen axis is within 45° of that bearing.
  // Seen: a locust within the contact range; arrived: a locust within 300 m of the leader.
  const _c = new THREE.Vector3(), _ax = new THREE.Vector3(), cos45 = Math.SQRT1_2, start = leader.position.clone();
  const firstAxis = [];
  // OODA phase timestamps of the automation's response to the swarm (read-only; FINDINGS §31): first
  // locust within the wing's sensor range (observe), ≥ 4 within the trigger range (orient), the screen
  // order (decide), every drone holding it (delivered), ≥ 80% of screening drones within 150 m of their
  // slot (act complete), and the first locust within 300 m of the pilot (arrival).
  const ooda = { detect: null, trigger: null, order: null, delivered: null, onStation: null, arrival: null };
  world.events.on('squadAuto', ({ command }) => { if (ooda.order === null && command === squad.swarmResponse) ooda.order = +world.time.toFixed(2); });
  // Every automation decision in order (decision criticality, FINDINGS §32): time, previous order, new order.
  const decisions = []; let lastOrder = squad.order;
  world.events.on('squadAuto', ({ command }) => { decisions.push({ t: +world.time.toFixed(2), from: lastOrder, to: command }); lastOrder = command; });
  const _slot = new THREE.Vector3();
  function sampleOoda() {
    const t = +world.time.toFixed(2), L = leader.position;
    const loc = world.ships.filter((s) => s.alive && s.kind === 'locust');
    if (!loc.length) return;
    const dists = loc.map((s) => s.position.distanceTo(L));
    if (ooda.detect === null && dists.some((x) => x <= squad.trackRange)) ooda.detect = t;
    if (ooda.trigger === null && dists.filter((x) => x < squad.swarmTrigger).length >= 4) ooda.trigger = t;
    if (ooda.arrival === null && dists.some((x) => x <= 300)) ooda.arrival = t;
    if (ooda.order !== null && ooda.delivered === null && squad.alive.length && squad.synced === squad.alive.length) ooda.delivered = t;
    if (ooda.order !== null && ooda.onStation === null) {
      const scr = squad.alive.filter((d) => squad.orderOf(d) === 'screen');
      const near = scr.filter((d) => d.position.distanceTo(squad.slotFor(d, _slot)) < 150).length;
      if (scr.length && near >= 0.8 * scr.length) ooda.onStation = t;
    }
  }

  function sampleGroups() {
    const G = m.diag.groups; if (!G.length) return;
    const R = squad.contactRange ?? 2500, live = squad.drones.filter((d) => d.alive);
    for (let k = 0; k < G.length; k++) {
      const g = G[k]; _c.set(0, 0, 0); let n = 0, dmin = Infinity;
      for (const s of world.ships) if (s.alive && s.swarmGroup === k) {
        _c.add(s.position);
        n++;
        dmin = Math.min(dmin, s.position.distanceTo(leader.position));
      }
      if (!n) continue;
      _c.multiplyScalar(1 / n).sub(leader.position).normalize();
      let cov = 0;
      for (const d of live) if (squad.orderOf(d) === 'screen' && squad.facingFor(d, _ax).dot(_c) >= cos45) cov++;
      if (g.seenT === null && dmin <= R) { g.seenT = world.time; g.coverSeen = cov; }
      if (g.seenT !== null && g.arriveT === null) { g.coverSum += cov; g.coverN++; if (g.coverT === null && cov >= 3) g.coverT = world.time; }
      if (g.arriveT === null && dmin <= 300) {
        g.arriveT = world.time; g.coverArrive = cov; g.travel = +leader.position.distanceTo(start).toFixed(0);
        firstAxis[k] = _c.clone();
        if (firstAxis[0]) g.offAxis = +(Math.acos(Math.max(-1, Math.min(1, _c.dot(firstAxis[0])))) * 180 / Math.PI).toFixed(1);
      }
    }
  }

  const h = 1 / CONFIG.simHz;
  let done = false;
  return {
    world, squad, leader, maxTime,
    get done() { return done; }, get outcome() { return m.outcome; },
    step(n) {
      for (let i = 0; i < n && !done; i++) {
        world.step(h);
        while (pendingLocusts.length && world.time >= pendingLocusts[0].at) pendingLocusts.shift().spawn();
        if (operator) operator.step();
        if (overrider) overrider.step();
        if (switcher) switcher.step();
        if (feinter) feinter.step();
        squad.step(h);
        for (const s of [...world.ships]) if (!s.alive && s !== leader) world.removeShip(s);
        if (leader.pilot) m.maxLeaderStrain = Math.max(m.maxLeaderStrain, leader.pilot.strain);
        // Wing order parameters, sampled at 1 Hz (read-only; no effect on the simulation).
        if (world.tick % CONFIG.simHz === 0 && squad.drones.length) {
          const op = orderParameters(squad.drones.filter((d) => d.alive));
          if (op) {
            const w = m.wing;
            w.samples++;
            w.polarization += op.polarization;
            w.milling += op.milling;
            w.dispersion += op.dispersion;
            w.nnd += op.nnd;
            w.alive += op.n;
          }
        }
        if (world.tick % (CONFIG.simHz / 10) === 0) { sampleGroups(); sampleOoda(); }
        if (!leader.alive) { m.outcome = 'loss'; done = true; }
        else if (!world.hostilesOf('blue').length && !pendingLocusts.length) { m.outcome = 'win'; done = true; }
        else if (world.time >= maxTime) done = true;
      }
      m.time = world.time;
      return done;
    },
    result() {
      const ps = squad.proposalStats;
      const dc = squad.drones.map((d) => d.controller);
      return {
        ...m, simVersion: SIM_VERSION.id, overrides: overrider ? overrider.overrides : 0,
        overrideLog: overrider ? overrider.log : [],
        leaderControls: recordLeader && /** @type {LeaderRecorder} */ (leaderCtl).controls ? /** @type {LeaderRecorder} */ (leaderCtl).controls : undefined,
        commands: squad.commandCount, orderChanges: squad.orderChanges, retasks: squad.retasks, ...(squad.newAxisUpdates ? { newAxisUpdates: squad.newAxisUpdates } : {}),
        orderTime: { ...squad.orderTime }, holdEnd: squad.holdNow, holdInsist: squad.holdStats.insist,
        holdNoise: squad.holdStats.noise, nearMisses: squad.nearMisses,
        safetyOverrides: dc.reduce((s, c) => s + (c.safetyOverrides || 0), 0),
        holdFires: dc.reduce((s, c) => s + (c.holdFires || 0), 0), autoDecisions: squad.autoDecisions,
        proposals: ps.proposed, approved: ps.accepted, vetoed: ps.vetoed, autoExecuted: ps.autoExecuted,
        expired: ps.expired, msgsSent: squad.net.sent, msgsLost: squad.net.lost,
        leaderHullEnd: Math.max(0, leader.hull), accuracyBlue: m.shots.blue ? m.hits.blue / m.shots.blue : 0,
        accuracyRed: m.shots.red ? m.hits.red / m.shots.red : 0,
        policySwitches: squad.policyLog.length || undefined,
        ooda: { ...ooda },
        decisions: decisions.slice(),
        raiderDeaths: raiderDeaths.slice(), forwardUpdates: squad.forwardUpdates,
        feintAt: feinter ? feinter.firedAt : undefined
      };
    },
  };
}

// ---------- statistics helpers
export function mean(xs) { return xs.length ? xs.reduce((a, b) => a + b, 0) / xs.length : NaN; }
export function sd(xs) { if (xs.length < 2) return 0; const m = mean(xs); return Math.sqrt(xs.reduce((a, b) => a + (b - m) ** 2, 0) / (xs.length - 1)); }
/** Wilson score interval for a binomial proportion (95%). */
export function wilson(k, n, z = 1.96) {
  if (!n) return [0, 0];
  const p = k / n, d = 1 + (z * z) / n;
  const c = (p + (z * z) / (2 * n)) / d;
  const e = (z * Math.sqrt((p * (1 - p)) / n + (z * z) / (4 * n * n))) / d;
  return [Math.max(0, c - e), Math.min(1, c + e)];
}

export function summarize(trials) {
  const n = trials.length;
  const wins = trials.filter((t) => t.outcome === 'win');
  const [lo, hi] = wilson(wins.length, n);
  return {
    n, winRate: wins.length / n, winCI: [lo, hi],
    lossRate: trials.filter((t) => t.outcome === 'loss').length / n,
    lossCI: wilson(trials.filter((t) => t.outcome === 'loss').length, n),
    timeToWin: mean(wins.map((t) => t.time)), timeToWinSd: sd(wins.map((t) => t.time)),
    dronesLost: mean(trials.map((t) => t.dronesLost)), dronesLostSd: sd(trials.map((t) => t.dronesLost)),
    leaderDamage: mean(trials.map((t) => t.leaderDamage)), leaderDamageSd: sd(trials.map((t) => t.leaderDamage)),
    droneKillShare: mean(trials.map((t) => (t.raidersKilled ? t.killsByDrones / t.raidersKilled : 0))),
    glocs: mean(trials.map((t) => t.glocs)),
    accBlue: mean(trials.map((t) => t.accuracyBlue)), accRed: mean(trials.map((t) => t.accuracyRed)),
    autoDecisions: mean(trials.map((t) => t.autoDecisions || 0)),
    proposals: mean(trials.map((t) => t.proposals || 0)),
    contacts: mean(trials.map((t) => t.leaderDroneContacts || 0)), contactTrials: trials.filter((t) => t.leaderDroneContacts > 0).length / n,
    nearMisses: mean(trials.map((t) => t.nearMisses || 0)), safetyOverrides: mean(trials.map((t) => t.safetyOverrides || 0)),
    holdFires: mean(trials.map((t) => t.holdFires || 0)), rammed: mean(trials.map((t) => t.leaderRammed || 0)),
  };
}

// ---------- paired statistics (valid because seeds are common random numbers)
function logChoose(n, k) { let s = 0; for (let i = 1; i <= k; i++) s += Math.log((n - k + i) / i); return s; }
/** McNemar exact (two-sided) on discordant counts b, c. */
export function mcnemarExact(b, c) {
  const n = b + c;
  if (!n) return 1;
  let p = 0;
  for (let k = 0; k <= Math.min(b, c); k++) p += Math.exp(logChoose(n, k) - n * Math.LN2);
  return Math.min(1, 2 * p);
}
const T975 = [NaN, 12.71, 4.303, 3.182, 2.776, 2.571, 2.447, 2.365, 2.306, 2.262, 2.228, 2.201, 2.179, 2.160, 2.145, 2.131, 2.120, 2.110, 2.101, 2.093, 2.086, 2.080, 2.074, 2.069, 2.064, 2.060, 2.056, 2.052, 2.048, 2.045, 2.042];
export const tCrit = (df) => (df <= 0 ? NaN : df < T975.length ? T975[df] : 1.96);
/** Mean paired difference with 95% t-interval. */
export function pairedDiff(a, b) {
  const d = a.map((x, i) => b[i] - x).filter(Number.isFinite);
  const m = mean(d), s = sd(d), n = d.length, h = tCrit(n - 1) * s / Math.sqrt(n);
  return { n, mean: m, lo: m - h, hi: m + h };
}
/** Compare condition B against baseline A, pairing trials by seed. */
export function pairedCompare(A, B) {
  const bySeed = new Map(A.map((t) => [t.seed, t]));
  const pairs = B.map((t) => [bySeed.get(t.seed), t]).filter(([a]) => a);
  let b = 0, c = 0, sb = 0, sc = 0;
  for (const [x, y] of pairs) {
    const wx = x.outcome === 'win', wy = y.outcome === 'win'; if (wx && !wy) b++; if (!wx && wy) c++;
    const vx = x.outcome !== 'loss', vy = y.outcome !== 'loss'; if (vx && !vy) sb++; if (!vx && vy) sc++;
  }
  return {
    n: pairs.length, aOnlyWins: b, bOnlyWins: c, pMcNemar: mcnemarExact(b, c),
    aOnlySurv: sb, bOnlySurv: sc, pSurvival: mcnemarExact(sb, sc),
    dTime: pairedDiff(pairs.map(([x]) => x.time), pairs.map(([, y]) => y.time)),
    dLeaderDamage: pairedDiff(pairs.map(([x]) => x.leaderDamage), pairs.map(([, y]) => y.leaderDamage)),
    dContacts: pairedDiff(pairs.map(([x]) => x.leaderDroneContacts || 0), pairs.map(([, y]) => y.leaderDroneContacts || 0)),
    dNearMisses: pairedDiff(pairs.map(([x]) => x.nearMisses || 0), pairs.map(([, y]) => y.nearMisses || 0)),
    dDronesLost: pairedDiff(pairs.map(([x]) => x.dronesLost), pairs.map(([, y]) => y.dronesLost)),
    dWins: pairs.reduce((a, [x, y]) => a + Number(y.outcome === 'win') - Number(x.outcome === 'win'), 0),
  };
}
