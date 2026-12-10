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
import { createRaider } from '../../src/game/factory.js';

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
 * rounds them (Chromium 158: correctly rounded; Math.hypot by V8's own algorithm).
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

/** Display formatting of fixed values. */
function unitsCase() {
  const vals = [0, 0.5, 1.5, 2.5, -0.5, -2.5, 12.345, 999.4, 999.5, 1000, 1234.5, 9999.9, 10000, 10050, 12345.678,
    -1500, 0.125, 1.005, 1e6, 2.5e6, 0.7853981633974483, 3.141592653589793, 1.25, 1.35];
  return vals.map((x) => [x, fmtDistance(x), fmtSpeed(x), fmtAccel(x), fmtG(x), fmtMass(x), fmtForce(x), fmtAngle(x)]);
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

let out;
try {
  out = { kind: 'swarmwars-trace', part: 'core-flight-combat', simVersion: SIM_VERSION,
    rng: rngCase(), stream: streamCase(), math: mathCase(), units: unitsCase(), libm: libmCase(), params: paramsCase(), flight: flightCase(), combat: combatCase() };
} catch (e) { out = { error: String(e && e.stack || e) }; }
document.getElementById('trace').textContent = JSON.stringify(out);
