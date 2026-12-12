// Reference traces for the Python port (python/). Runs the JavaScript simulation modules on
// fixed inputs and writes the results as JSON into <pre id="trace">; scripts/trace.sh saves it to
// python/tests/golden/. The Python tests replay the same inputs and require identical doubles.
// Inputs come from Rng streams (integer arithmetic only), so both sides can rebuild them exactly.
import * as THREE from 'three';
import { clamp, lerp, dampFactor, smoothstep, segmentSphere } from '../../src/core/math.js';
import { Rng } from '../../src/core/rng.js';
import { World } from '../../src/core/World.js';
import { fmtDistance, fmtSpeed, fmtAccel, fmtG, fmtMass, fmtForce, fmtAngle } from '../../src/core/units.js';
import { FlightModel, makeFlightParams } from '../../src/flight/FlightModel.js';
import { Pilot } from '../../src/flight/Pilot.js';
import { CONFIG } from '../../src/config.js';
import { SIM_VERSION } from '../../src/research/version.js';
import { Ship } from '../../src/entities/Ship.js';
import { Targeting } from '../../src/entities/Targeting.js';
import { FighterAI } from '../../src/ai/FighterAI.js';
import { LaserCannons, MissileRack, FlakGun } from '../../src/combat/Weapons.js';
import { createRaider, createDrone, createLocust } from '../../src/game/factory.js';
import { Squad } from '../../src/swarm/Squad.js';
import { Flock } from '../../src/swarm/Flock.js';
import { orderParameters } from '../../src/swarm/metrics.js';
import { createTrial, SWEEPABLE } from '../../src/research/Experiment.js';
import { bindingLabel, padStyle } from '../../src/input/labels.js';

const v3 = (v) => [v.x, v.y, v.z];
const q4 = (q) => [q.x, q.y, q.z, q.w];

/** Rng sequences: next, range, int, sign and unitVector draws for several seeds. */
function rngCase() {
  const seeds = [0, 1, 42, 7, 123456789, 2147483648, 4294967295, -5, 3.7];
  return seeds.map((seed) => {
    const r = new Rng(seed), v = new THREE.Vector3();
    const next = Array.from({ length: 40 }, () => r.next());
    const range = Array.from({ length: 10 }, () => r.range(-250, 900));
    const int = Array.from({ length: 20 }, () => r.int(-3, 7));
    const sign = Array.from({ length: 10 }, () => r.sign());
    const unit = Array.from({ length: 40 }, () => v3(r.unitVector(v)));
    return { seed, initialSeed: r.initialSeed, next, range, int, sign, unit };
  });
}

/** Keyed streams (World.stream): seed of the stream and its first draws. */
function streamCase() {
  const keys = ['', 'operator', 'overrideOperator', 'switcher', 'drone:3', 'locust:17', 'ünï-ćødé'];
  const out = [];
  for (const seed of [1, 42, 2001, 4294967295]) {
    const w = new World({ add() {}, remove() {} }, seed);
    for (const key of keys) {
      const r = w.stream(key);
      out.push({ seed, key, initialSeed: r.initialSeed, next: [r.next(), r.next(), r.next()] });
    }
  }
  return out;
}

/** Scalar math helpers and segmentSphere on random inputs drawn from Rng(99). */
function mathCase() {
  const r = new Rng(99), rows = [];
  for (let i = 0; i < 300; i++) {
    const a = r.range(-50, 50), b = r.range(-50, 50), t = r.range(-0.5, 1.5);
    const p0 = { x: r.range(-20, 20), y: r.range(-20, 20), z: r.range(-20, 20) };
    const p1 = { x: r.range(-20, 20), y: r.range(-20, 20), z: r.range(-20, 20) };
    const c = { x: r.range(-10, 10), y: r.range(-10, 10), z: r.range(-10, 10) }, rad = r.range(0.5, 12);
    rows.push([clamp(a, -10, 10), lerp(a, b, t), dampFactor(Math.abs(a), Math.abs(t) / 60), smoothstep(-20, 30, a),
      segmentSphere(p0, p1, c, rad)]);
  }
  return rows;
}

/**
 * Math functions the simulation uses, on random arguments over several scales. Pins down how this browser
 * rounds them (Chromium 158: LLVM libc, correctly rounded except atan2; Math.hypot by V8's own algorithm).
 */
function libmCase() {
  const r = new Rng(2024), n = 1500, scales = [1e-3, 0.5, 1, 4, 40, 1e3];
  const rows = { sin: [], cos: [], acos: [], atan2: [], exp: [], log: [], hypot: [] };
  for (let i = 0; i < n; i++) {
    const s = scales[i % scales.length], x = r.range(-s, s), y = r.range(-s, s), z = r.range(-s, s), u = r.range(-1, 1);
    rows.sin.push(Math.sin(x)); rows.cos.push(Math.cos(x)); rows.acos.push(Math.acos(u)); rows.atan2.push(Math.atan2(y, x));
    rows.exp.push(Math.exp(Math.min(x, 700))); rows.log.push(Math.log(Math.abs(x))); rows.hypot.push(Math.hypot(x, y, z));
  }
  return rows;
}

/**
 * Math.atan2 where V8's LLVM libc atan2 is not correctly rounded (the exact value lies within 1e-6 ulp of a
 * halfway point; the first diverged Swarm Lab seed 47069), and at zeros, infinities, NaN and subnormals of
 * both signs. Results as IEEE bit patterns (hex), since JSON loses −0, NaN and infinities.
 */
function atan2HardCase() {
  const hex = (v) => { const d = new DataView(new ArrayBuffer(8)); d.setFloat64(0, v); return d.getBigUint64(0).toString(16).padStart(16, '0'); };
  const sp = [0, -0, 1, -1, Infinity, -Infinity, NaN, 5e-324, -5e-324, 2.2250738585072014e-308, 1e300, -1e300, 1.7976931348623157e308, 2 ** -30, 0.5, 3];
  const pairs = [[-0.036115745136706144, 0.999246694313824], [0.11272905079713208, 12.92407846712139]];
  for (const y of sp) for (const x of sp) pairs.push([y, x]);
  return pairs.map(([y, x]) => [hex(y), hex(x), hex(Math.atan2(y, x))]);
}

/** Display formatting of fixed values. */
function unitsCase() {
  const vals = [0, 0.5, 1.5, 2.5, -0.5, -2.5, 12.345, 999.4, 999.5, 1000, 1234.5, 9999.9, 10000, 10050, 12345.678,
    -1500, 0.125, 1.005, 1e6, 2.5e6, Math.PI / 4, Math.PI, 1.25, 1.35];
  return vals.map((x) => [x, fmtDistance(x), fmtSpeed(x), fmtAccel(x), fmtG(x), fmtMass(x), fmtForce(x), fmtAngle(x)]);
}

/**
 * Control labels (input/labels.js) for every kind of binding on every controller style, short and long, as
 * [gamepad, binding, long, axis, style, label]. The Python front end names controls with the port
 * (python/swarmwars/frontend/labels.py) and must give the same text.
 */
function labelsCase() {
  const pads = [null, { id: '046d-c216-Logitech Dual Action', mapping: 'standard' },
    { id: 'Logitech Dual Action (Vendor: 046d Product: c216)', mapping: '' },
    { id: 'Xbox 360 Controller (XInput STANDARD GAMEPAD)', mapping: 'standard' }, { id: 'Thrustmaster T.16000M', mapping: '' }];
  const binds = [null];
  for (let i = 0; i < 18; i++) binds.push({ kind: 'button', index: i });
  for (let i = 0; i < 7; i++) for (const dir of [-1, 1]) binds.push({ kind: 'axis', index: i, dir });
  for (let i = 0; i < 7; i++) binds.push({ index: i, invert: i % 2 === 1 });
  const out = [];
  for (const gp of pads) for (const b of binds) for (const long of [false, true]) for (const axis of [false, true]) {
    out.push([gp, b, long, axis, padStyle(gp), bindingLabel(gp, b, { long, axis })]);
  }
  return out;
}

/**
 * Flight model trajectories: piecewise-constant controls drawn from Rng(seed) every 30 ticks. Records the
 * full state every `every` ticks. A crewed run also steps a Pilot on the applied body force.
 */
function flightRun(name, params, { seed, ticks = 1800, every = 15, assist = true, pilot = null }) {
  const fm = new FlightModel(params), o = new THREE.Object3D(), r = new Rng(seed);
  fm.assist = assist;
  o.position.set(r.range(-100, 100), r.range(-100, 100), r.range(-100, 100));
  o.quaternion.set(r.range(-1, 1), r.range(-1, 1), r.range(-1, 1), r.range(-1, 1)).normalize();
  fm.velocity.set(r.range(-60, 60), r.range(-60, 60), r.range(-60, 60));
  const pl = pilot ? new Pilot(pilot) : null;
  const controls = { pitch: 0, yaw: 0, roll: 0, throttle: 0, boost: false };
  const rows = [], events = [];
  for (let i = 0; i < ticks; i++) {
    if (i % 30 === 0) {
      controls.pitch = r.range(-1, 1); controls.yaw = r.range(-1, 1); controls.roll = r.range(-1, 1);
      controls.throttle = r.next(); controls.boost = r.next() < 0.25;
      if (r.next() < 0.3) controls.pitch = r.sign(); // full stick: drive the G limiter and the pilot
    }
    fm.step(o, controls, 1 / 60);
    const ev = pl ? pl.step(fm.force, params.mass, 1 / 60) : null;
    if (ev) events.push([i, ev]);
    if (i % every === every - 1) {
      const row = [i, ...v3(o.position), ...q4(o.quaternion), ...v3(fm.velocity), ...v3(fm.angularVelocity),
        ...v3(fm.force), ...v3(fm.torque), ...v3(fm.acceleration),
        +fm.saturated.lateral, +fm.saturated.torque, +fm.gLimited, +fm.boosting];
      if (pl) row.push(pl.strain, pl.redout, pl.gloc, pl.load, pl.gz, pl.gx, pl.gy, pl.capacity);
      rows.push(row);
    }
  }
  return { name, seed, assist, pilot, rows, events };
}

function flightCase() {
  const gyro = { ...CONFIG.player.flight, gyroscopic: true };
  const hot = { tolerance: 4, onsetTau: 2 }; // reach G-LOC within a short run
  return [
    flightRun('player', CONFIG.player.flight, { seed: 11, pilot: {} }),
    flightRun('player-hot', CONFIG.player.flight, { seed: 12, pilot: hot }),
    flightRun('enemy', CONFIG.enemy.flight, { seed: 13 }),
    flightRun('drone', CONFIG.drone.flight, { seed: 14 }),
    flightRun('locust', CONFIG.locust.flight, { seed: 15 }),
    flightRun('player-gyro', gyro, { seed: 16, pilot: hot }),
    flightRun('player-noassist', CONFIG.player.flight, { seed: 17, assist: false }),
    flightRun('drone-long', CONFIG.drone.flight, { seed: 18, ticks: 7200, every: 60 }),
  ];
}

/** makeFlightParams output for each ship type, plus a custom spec with defaults. */
function paramsCase() {
  const custom = makeFlightParams({ mass: 777, inertia: [10, 20, 30], maxSpeed: 99, boostMultiplier: 1.3, accel: 11,
    retro: 7.5, lateral: 13, pitchRate: 1.1, yawRate: 0.7, rollRate: 2.2, angAccel: [3, 4, 5] });
  return { player: CONFIG.player.flight, enemy: CONFIG.enemy.flight, drone: CONFIG.drone.flight,
    locust: CONFIG.locust.flight, custom };
}

/** FighterAI plus the player's targeting: missiles fire on lock, flak (fireSecondary) inside 600 m. */
class BlueAI extends FighterAI {
  constructor(opts, rack) { super(opts); this.rack = rack; this.targeting = new Targeting(CONFIG.player.missiles); }
  update(ship, dt) {
    const c = super.update(ship, dt);
    this.targeting.setTarget(this.target);
    const locked = this.targeting.step(this.world, ship, dt);
    if (this.rack) this.rack.lockTarget = locked;
    c.fireSecondary = !!locked || (!!this.target && ship.distanceTo(this.target) < 600);
    return c;
  }
}

/**
 * A 40 s fight: five raiders (FighterAI, crewed) against three crewed blue fighters with lasers and flak (BlueAI;
 * missiles on Blue 1 only) and one uncrewed blue drone that starts on a collision course with Blue 3, among
 * asteroids. Records every ship's state every 60 ticks, the projectile pool, and every event except the per-tick
 * laserFired / missileTrail (counted instead).
 */
function combatRun(seed, { asteroids = true, ticks = 2400 } = {}) {
  const w = new World({ add() {}, remove() {} }, seed), r = w.rng;
  if (asteroids) {
    for (let i = 0; i < 8; i++) {
      w.obstacles.push({ position: new THREE.Vector3(r.range(-900, 900), r.range(-300, 300), r.range(-1500, -300)), radius: r.range(30, 120) });
    }
  }
  for (let i = 0; i < 5; i++) {
    const position = new THREE.Vector3(r.range(-600, 600), r.range(-200, 200), r.range(-2200, -1600));
    w.addShip(createRaider(w, { position, lookAt: new THREE.Vector3(), skill: r.range(0.3, 1), wave: 1 + (i % 2), index: i,
      d: i === 4 ? CONFIG.difficulty.ace : CONFIG.difficulty.normal, withMesh: false }));
  }
  for (let i = 0; i < 4; i++) {
    const crewed = i < 3;
    const rack = i === 0 ? new MissileRack(CONFIG.player.missiles) : null;
    const ai = new BlueAI({ world: w, skill: r.range(0.5, 1), rngKey: `blue:${i}` }, rack);
    const ship = new Ship({ world: w, team: 'blue', kind: crewed ? 'leader' : 'drone', name: `Blue ${i + 1}`,
      stats: crewed ? CONFIG.player : CONFIG.drone, controller: ai, pilot: crewed ? CONFIG.pilot : null });
    ship.object.position.set(r.range(-300, 300), r.range(-100, 100), r.range(-100, 100));
    ship.velocity.set(0, 0, -80);
    if (!crewed) { // start just ahead of Blue 3 and slower: a ship-ship collision in the first ticks
      ship.object.position.copy(w.ships[w.ships.length - 1].position).add(new THREE.Vector3(0.5, 0, -6));
      ship.velocity.set(0, 0, -20);
    }
    ship.weapons.push(new LaserCannons(crewed ? CONFIG.player.lasers : CONFIG.drone.lasers));
    if (rack) ship.weapons.push(rack);
    ship.weapons.push(new FlakGun(CONFIG.drone.flak));
    w.addShip(ship);
  }
  const events = [], counts = { laserFired: 0, missileTrail: 0 };
  const nm = (s) => (s && s.name) || null;
  w.events.on('*', (type, p) => {
    if (type in counts) { counts[type]++; return; }
    events.push([w.tick, type, nm(p.ship || p.a), nm(p.source || p.victim || p.target || p.b),
      p.amount ?? p.speed ?? null, p.hullDamage ?? null]);
  });
  const states = ['attack', 'breakoff', 'evade'], snaps = [];
  for (let i = 0; i < ticks; i++) {
    w.step(1 / 60);
    if (i % 60 === 59) {
      const ships = w.ships.map((s) => [+s.alive, ...v3(s.position), ...q4(s.quaternion), ...v3(s.velocity), s.shield, s.hull,
        s.pilot ? s.pilot.strain : -1, states.indexOf(s.controller.state), s.weapons[0].energy]);
      const P = w.projectiles, bolts = P.bolts.filter((b) => b.active);
      snaps.push({ tick: w.tick, ships, cursor: P._boltCursor, bolts: bolts.length,
        boltSum: bolts.reduce((a, b) => a + b.pos.x + b.pos.y + b.pos.z, 0),
        missiles: P.missiles.map((m) => [...v3(m.pos), ...v3(m.vel), m.life]), flak: P.flak.map((f) => [...v3(f.pos), f.life]) });
    }
  }
  return { seed, asteroids, ticks, names: w.ships.map((s) => s.name), events, counts, snaps };
}

function combatCase() {
  return [combatRun(7), combatRun(2001), combatRun(31, { asteroids: false })];
}

/**
 * A wing fight as the Swarm Lab steps it (world, then squad, then remove the dead): leader (FighterAI) with a
 * drone wing under `cfg.squad` settings, raiders and locust groups, and scripted operator commands at given
 * ticks. Records ships and squad state every 120 ticks, a position checksum every 30 ticks, and the events.
 */
function swarmRun(seed, cfg) {
  const w = new World({ add() {}, remove() {} }, seed), r = w.rng, h = 1 / 60;
  for (let i = 0; i < 6; i++) {
    w.obstacles.push({ position: new THREE.Vector3(r.range(-1200, 1200), r.range(-300, 300), r.range(-2500, 0)), radius: r.range(30, 110) });
  }
  const leaderCtl = new FighterAI({ world: w, skill: 0.6, rngKey: 'leader' });
  const leader = new Ship({ world: w, team: 'blue', kind: 'leader', name: 'Leader', stats: CONFIG.player, controller: leaderCtl, pilot: CONFIG.pilot });
  leader.object.position.set(0, 0, 800); leader.velocity.set(0, 0, -60);
  leader.weapons.push(new LaserCannons(CONFIG.player.lasers));
  w.addShip(leader);
  const squad = new Squad(w, leader, { comms: cfg.comms || 'ideal' });
  for (const [k, v] of Object.entries(cfg.squad || {})) squad[k] = v;
  for (let i = 0; i < cfg.drones; i++) {
    const d = createDrone(w, { name: `D${i + 1}`, withMesh: false });
    d.object.position.copy(leader.position).add(new THREE.Vector3(r.range(-80, 80), r.range(-30, 30), r.range(20, 120)));
    d.velocity.set(0, 0, -60);
    squad.add(d); w.addShip(d);
  }
  for (let i = 0; i < cfg.raiders; i++) {
    const position = new THREE.Vector3(r.range(-700, 700), r.range(-200, 200), r.range(-2600, -1600));
    w.addShip(createRaider(w, { position, lookAt: leader.position, skill: r.range(0.4, 0.9), index: i, withMesh: false }));
  }
  const flock = new Flock(w);
  let idx = 0;
  for (const g of cfg.groups || []) {
    const center = new THREE.Vector3(Math.sin(g.bearing) * g.range, r.range(-100, 100), 800 - Math.cos(g.bearing) * g.range);
    for (let i = 0; i < g.n; i++) {
      const pos = center.clone().add(new THREE.Vector3(r.range(-120, 120), r.range(-60, 60), r.range(-120, 120)));
      const l = createLocust(w, flock, { position: pos, lookAt: leader.position, index: idx++, withMesh: false });
      if (g.prey) l.controller.preyDrones = true;
      if (g.via) { const wp = new THREE.Vector3(...g.via); l.controller.via = () => wp; }
      w.addShip(l);
    }
  }
  const script = new Map((cfg.script || []).map(([t, c]) => [t, c]));
  const events = [], counts = { laserFired: 0, missileTrail: 0 };
  const nm = (x) => (x && x.name) || null;
  w.events.on('*', (type, p) => {
    if (type in counts) { counts[type]++; return; }
    events.push([w.tick, type, nm(p.ship || p.a), nm(p.source || p.victim || p.target || p.b),
      p.amount ?? p.speed ?? p.distance ?? null, p.command ?? p.how ?? null]);
  });
  const names = w.ships.map((x) => x.name), byName = new Map(w.ships.map((x) => [x.name, x]));
  const snaps = [], chk = [];
  for (let i = 0; i < cfg.ticks; i++) {
    w.step(h);
    squad.step(h);
    if (script.has(w.tick)) squad.command(script.get(w.tick), leaderCtl.target);
    for (const x of [...w.ships]) if (!x.alive && x !== leader) w.removeShip(x);
    if (cfg.everyTick) chk.push(w.ships.map((x) => [x.name, ...v3(x.position), ...q4(x.quaternion), ...v3(x.velocity), ...v3(x.flight.angularVelocity)]));
    else if (w.tick % 30 === 0) { let c = 0; for (const x of w.ships) c += x.position.x + x.position.y + x.position.z; chk.push(c); }
    if (w.tick % 120 === 0) {
      const ships = names.map((n) => { const x = byName.get(n); return [+x.alive, ...v3(x.position), ...v3(x.velocity), x.hull, x.shield]; });
      const ctl = squad.drones.map((d) => [d.controller.mode, d.controller.safetyOverrides, d.controller.holdFires, d.controller.state]);
      const op = orderParameters(squad.drones.filter((d) => d.alive));
      const st = squad.proposalStats;
      snaps.push({ tick: w.tick, ships, ctl,
        squad: [squad.order, squad.formation, squad.version, squad.autoDecisions, squad.orderChanges, squad.retasks, squad.nearMisses,
          squad.synced, squad.holdNow, squad.overrideTimer, squad.newAxisUpdates, squad.forwardUpdates, squad.net.sent, squad.net.lost,
          squad.net.delivered, squad.net.inflight.length, st.proposed, st.accepted, st.vetoed, st.autoExecuted, st.expired],
        axes: [...v3(squad.threatAxis), ...squad.screenAxes.flatMap(v3)],
        assign: [...squad.assignments].map(([d, t]) => [d.name, t.name]),
        metrics: op ? [op.polarization, op.milling, op.dispersion, op.nnd] : null });
    }
  }
  return { seed, cfg: { ...cfg, squad: undefined }, names, events, counts, snaps, chk };
}

const HOLD = { ...CONFIG.holdAdapt, enabled: true };
/** Swarm trace runs by seed (python/tests/test_equivalence.py _swarm_cfg mirrors this table). */
const SWARM_CFGS = {
  11: { drones: 8, comms: 'degraded', raiders: 3, ticks: 2400, squad: { safety: { ...CONFIG.safety, nearMiss: 60 } },
      script: [[60, 'squadAttack'], [600, 'squadDefend'], [900, 'squadDefend'], [1300, 'squadFormUp'], [1400, 'squadFormUp'],
        [1500, 'squadFormUp'], [1600, 'squadFormUp'], [1800, 'squadRecall'], [2100, 'squadDefend']] },
  12: { drones: 12, raiders: 2, ticks: 3000, squad: { autonomy: 'adaptive', screenSplit: true, screenSplitRule: 'threat' },
      groups: [{ bearing: 0, range: 2600, n: 14 }, { bearing: 1.6, range: 2400, n: 10 }, { bearing: -1.9, range: 3400, n: 8 }] },
  13: { drones: 8, comms: 'contested', raiders: 3, ticks: 3000,
      squad: { autonomy: 'adaptive', retaskDelay: 2, holdAdapt: HOLD, trackPeriod: 1, trackNoise: 20, sensorDelay: 1, screenSplit: true,
        screenSplitRule: 'value', screenReserve: 2, forwardEscort: 0.25, overrideHold: 6, holdNow: 6 },
      script: [[300, 'squadDefend'], [420, 'squadDefend'], [900, 'squadDefend'], [930, 'squadDefend'], [1500, 'squadAttack'], [1560, 'squadAttack']],
      groups: [{ bearing: 0.3, range: 2700, n: 12, prey: true }, { bearing: -1.2, range: 3000, n: 12 }] },
  14: { drones: 6, raiders: 4, ticks: 2400, squad: { autonomy: 'veto', screenSplit: true, screenHold: 300 },
      script: [[200, 'squadDefend'], [1600, 'squadRecall'], [1900, 'squadDefend']],
      groups: [{ bearing: 0.8, range: 2500, n: 6, via: [900, 0, -400] }, { bearing: -0.8, range: 2500, n: 6 }] },
  15: { drones: 6, comms: 'degraded', raiders: 2, ticks: 2400,
      squad: { autonomy: 'consent', screenSplit: true, screenSplitRule: 'valueThreshold', maxAxes: 3, openingHoldMode: 2, droneValue: 0 },
      script: [[300, 'squadDefend'], [1500, 'squadAttack'], [1900, 'squadFormUp']],
      groups: [{ bearing: 0, range: 2600, n: 10 }, { bearing: 2.4, range: 2600, n: 5 }] },
};

function swarmCase() { return Object.keys(SWARM_CFGS).map((seed) => swarmRun(+seed, SWARM_CFGS[seed])); }

/**
 * Swarm Lab trials (python/tests/test_equivalence.py LAB_CASES mirrors this table): base options, then SWEEPABLE
 * applications as the lab applies ?set= and sweep values. Each case records the options and result() as JSON text.
 * @type {Array<[Record<string, any>, Array<[string, number]>]>}
 */
const LAB_CASES = [
  [{ seed: 1001, drones: 8, order: 'defend', raiders: 6, maxTime: 45 }, []],
  [{ seed: 1002, drones: 12, order: 'autoScreen', raiders: 4, locusts: 36, maxTime: 50 }, [['swarmAxes', 3], ['swarmStagger', 4], ['splitRule', 3]]],
  [{ seed: 1003, drones: 8, order: 'consent', comms: 'degraded', raiders: 4, locusts: 20, maxTime: 45 }, [['droneG', 12], ['opLatency', 1.5]]],
  [{ seed: 1004, drones: 8, order: 'veto', raiders: 3, maxTime: 45 }, [['loss', 0.3], ['latency', 0.4], ['flak', 0], ['safetyRadius', 90]]],
  [{ seed: 1005, drones: 10, order: 'autoScreen', raiders: 3, locusts: 30, maxTime: 50, recordLeader: true },
    [['swarmAxes', 2], ['swarmRange', 2600], ['overrideOperator', 3], ['retaskDelay', 0.5], ['adaptiveHold', 1], ['screenHold', 300]]],
  [{ seed: 1006, drones: 10, order: 'autoScreen', raiders: 3, locusts: 30, maxTime: 50 },
    [['swarmAxes', 3], ['splitRule', 3], ['feint', 2], ['swarmDelay', 4], ['raiderDelay', 3], ['swarmSpread', 150]]],
  [{ seed: 1007, drones: 10, order: 'autoScreen', raiders: 2, locusts: 30, maxTime: 50 },
    [['swarmAxes', 3], ['splitFilter', 0], ['feint', 1], ['feintMode', 1], ['swarmMainShare', 0.5], ['trackPeriod', 1], ['trackNoise', 15]]],
  [{ seed: 1008, drones: 10, order: 'autoScreen', raiders: 2, locusts: 30, maxTime: 50 },
    [['swarmAxes', 2], ['droneValue', 0], ['feint', 1], ['feintMode', 2], ['swarmSideShare', 0.3], ['sensorDelay', 1], ['screenReserve', 2]]],
  [{ seed: 1009, drones: 10, order: 'autoScreen', raiders: 2, locusts: 30, maxTime: 50 },
    [['swarmAxes', 3], ['screenPolicy', 2], ['switchOperator', 3], ['feint', 0], ['feintMode', 3], ['splitEarlyAt', 0.5], ['maxAxes', 3]]],
  [{ seed: 1010, drones: 8, order: 'autoScreen', raiders: 4, locusts: 20, maxTime: 50 },
    [['startOrder', 1], ['openingHoldMode', 4], ['forwardEscort', 0.25], ['defendTriggerExtra', 200], ['swarmDelay', 10], ['swarmExit', 0],
      ['splitRule', 5], ['valueBands', 4], ['shipCollisions', 0]]],
  [{ seed: 1016, drones: 6, order: 'auto', raiders: 5, maxTime: 50, withAsteroids: false }, [['overrideOperator', 2], ['overrideHold', 6], ['range', 800]]],
  [{ seed: 1012, drones: 6, order: 'attack', formation: 'ring', raiders: 5, locusts: 12, maxTime: 40 },
    [['overrideOperator', 1], ['screenPolicy', 1], ['switchOperator', 1], ['splitNewAxis', 30], ['splitNewContact', 2], ['splitHorizon', 12], ['droneValueThreshold', 3]]],
];

function labCase() {
  const out = [];
  for (const [base, sweeps] of LAB_CASES) {
    const opts = { ...base };
    for (const [k, v] of sweeps) SWEEPABLE[k].apply(opts, v);
    const tr = createTrial(opts);
    while (!tr.step(1200));
    const r = tr.result();
    /** @type {Record<string, any>} */
    const row = { opts: JSON.stringify(opts), result: JSON.stringify(r), obstacles: tr.world.obstacles.length,
      ob3: tr.world.obstacles.slice(0, 3).map((o) => [...v3(o.position), o.radius]) };
    if (opts.recordLeader) {
      // Open-loop replay (lab ?openLoop): the recorded controls and the operator's orders, held 5 s.
      const script = r.overrideLog.map((e) => ({ tick: e.tick, cmds: e.cmds }));
      const ol = { ...opts, recordLeader: false, overrideOperator: 'none', leaderControls: r.leaderControls, scriptedCommands: script, scriptedHold: 5 };
      const t2 = createTrial(ol);
      while (!t2.step(1200));
      row.openLoop = JSON.stringify(t2.result());
    }
    if (opts.overrideOperator === 'random' || opts.overrideOperator === 'anticipate') {
      // Counterfactual branches (lab ?branchOverrides): the first override suppressed, the second held 5 s.
      row.branches = [{ 0: 'suppress' }, { 1: 5 }].map((arms) => {
        const t3 = createTrial({ ...opts, recordLeader: false, overrideArms: arms });
        while (!t3.step(1200));
        return JSON.stringify(t3.result());
      });
    }
    out.push(row);
  }
  return out;
}

let out;
const q = new URLSearchParams(location.search);
try {
  if (q.has('swarmSeed')) { // diagnostic: every ship's state every tick (scripts/trace.sh out.json.gz "swarmSeed=11&ticks=60")
    const seed = +q.get('swarmSeed');
    out = { kind: 'swarmwars-trace-debug', swarm: [swarmRun(seed, { ...SWARM_CFGS[seed], ticks: +(q.get('ticks') || 60), everyTick: true })] };
  } else {
    out = { kind: 'swarmwars-trace', part: 'core-flight-combat-swarm-lab', simVersion: SIM_VERSION,
      rng: rngCase(), stream: streamCase(), math: mathCase(), units: unitsCase(), libm: libmCase(), atan2Hard: atan2HardCase(), labels: labelsCase(), params: paramsCase(),
      flight: flightCase(), combat: combatCase(), swarm: swarmCase(), lab: labCase() };
  }
} catch (e) { out = { error: String(e && e.stack || e) }; }
document.getElementById('trace').textContent = JSON.stringify(out);
