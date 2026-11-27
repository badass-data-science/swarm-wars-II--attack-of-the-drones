// Headless experiment runner ("Swarm Lab"). Runs complete engagements with no
// rendering: an AI proxy flies the manned leader, a drone squad follows a fixed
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
import { Environment } from '../world/Environment.js';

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
  loss: { label: 'packet loss (0–1)', apply: (o, v) => { o.commsOver = { ...(o.commsOver || {}), loss: v, relay: true, range: o.commsOver?.range ?? 1200, latency: o.commsOver?.latency ?? 0.6 }; } },
  latency: { label: 'latency per hop (s)', apply: (o, v) => { o.commsOver = { ...(o.commsOver || {}), latency: v, relay: true, range: o.commsOver?.range ?? 1200, loss: o.commsOver?.loss ?? 0.15 }; } },
  range: { label: 'radio range (m)', apply: (o, v) => { o.commsOver = { ...(o.commsOver || {}), range: v, relay: true, latency: o.commsOver?.latency ?? 0.6, loss: o.commsOver?.loss ?? 0.15 }; } },
  droneG: { label: 'drone G-limit (g)', apply: (o, v) => { o.droneGLimit = v; } },
  drones: { label: 'drone count', apply: (o, v) => { o.drones = v; } },
  raiderSkill: { label: 'raider skill (0–1)', apply: (o, v) => { o.raiderSkill = v; } },
  locusts: { label: 'locust swarm size', apply: (o, v) => { o.locusts = v; } },
};

export function createTrial({ seed = 1, drones = 0, order = 'defend', formation = 'wedge', raiders = 6, locusts = 0, comms = 'ideal', commsOver = null, droneGLimit = null, raiderSkill = 0.6, leaderSkill = 0.6, maxTime = 180, withAsteroids = true }) {
  const scene = new THREE.Scene();
  const world = new World(scene, seed);
  world.obstacles = withAsteroids ? obstacles(new THREE.Scene()) : [];
  const rng = world.rng;

  const leader = new Ship({ world, team: 'blue', kind: 'leader', name: 'Leader', stats: CONFIG.player, controller: new FighterAI({ world, skill: leaderSkill, rngKey: 'leader' }), pilot: CONFIG.pilot });
  leader.object.position.set(0, 0, 800);
  leader.velocity.set(0, 0, -60);
  leader.weapons.push(new LaserCannons(CONFIG.player.lasers));
  world.addShip(leader);

  const squad = new Squad(world, leader, { comms });
  if (commsOver) squad.net.configure(commsOver);
  if (order === 'auto') { squad.autonomy = 'adaptive'; squad.order = 'defend'; } else squad.order = order;
  squad.formation = formation;
  for (let i = 0; i < drones; i++) {
    const d = createDrone(world, { name: `D${i + 1}`, withMesh: false });
    if (droneGLimit) d.flight.p = { ...d.flight.p, gLimit: droneGLimit, rcsThrust: d.flight.p.mass * Math.min(150, droneGLimit * 9.81) };
    squad.add(d);
    squad.slotFor(d, d.object.position);
    d.velocity.copy(leader.velocity);
    world.addShip(d);
  }

  const center = new THREE.Vector3(rng.range(-600, 600), rng.range(-300, 300), -1800);
  for (let i = 0; i < raiders; i++) {
    const pos = rng.unitVector(_v).multiplyScalar(rng.range(60, 350)).add(center).clone();
    world.addShip(createRaider(world, { position: pos, lookAt: leader.position, skill: raiderSkill, index: i, withMesh: false }));
  }

  if (locusts) {
    const flock = new Flock(world);
    const lc = new THREE.Vector3(rng.range(-800, 800), rng.range(-300, 300), -1500);
    for (let i = 0; i < locusts; i++) world.addShip(createLocust(world, flock, { position: rng.unitVector(_v).multiplyScalar(rng.range(10, 120)).add(lc).clone(), lookAt: leader.position, index: i, withMesh: false }));
  }

  const m = {
    seed, drones, order, formation, raiders, locusts, comms, raiderSkill, leaderSkill,
    outcome: 'timeout', time: 0, raidersKilled: 0, killsByLeader: 0, killsByDrones: 0, dronesLost: 0,
    leaderDamage: 0, droneDamage: 0, glocs: 0, maxLeaderStrain: 0,
    shots: { blue: 0, red: 0 }, hits: { blue: 0, red: 0 }, firstKillTime: null,
  };
  const ev = world.events;
  ev.on('laserFired', ({ ship }) => { m.shots[ship.team]++; });
  ev.on('boltHit', ({ bolt }) => { m.hits[bolt.team]++; });
  ev.on('shipDamaged', ({ ship, amount }) => { if (ship === leader) m.leaderDamage += amount; else if (ship.kind === 'drone') m.droneDamage += amount; });
  ev.on('pilotGLOC', ({ ship }) => { if (ship === leader) m.glocs++; });
  ev.on('shipDestroyed', ({ ship, source }) => {
    if (ship.team === 'red') {
      m.raidersKilled++;
      if (m.firstKillTime === null) m.firstKillTime = world.time;
      if (source === leader) m.killsByLeader++; else if (source && source.kind === 'drone') m.killsByDrones++;
    } else if (ship.kind === 'drone') m.dronesLost++;
  });

  const h = 1 / CONFIG.simHz;
  let done = false;
  return {
    world, squad, leader,
    step(n) {
      for (let i = 0; i < n && !done; i++) {
        world.step(h);
        squad.step(h);
        for (const s of [...world.ships]) if (!s.alive && s !== leader) world.removeShip(s);
        if (leader.pilot) m.maxLeaderStrain = Math.max(m.maxLeaderStrain, leader.pilot.strain);
        if (!leader.alive) { m.outcome = 'loss'; done = true; }
        else if (!world.hostilesOf('blue').length) { m.outcome = 'win'; done = true; }
        else if (world.time >= maxTime) done = true;
      }
      m.time = world.time;
      return done;
    },
    result() {
      return { ...m, autoDecisions: squad.autoDecisions, msgsSent: squad.net.sent, msgsLost: squad.net.lost, leaderHullEnd: Math.max(0, leader.hull), accuracyBlue: m.shots.blue ? m.hits.blue / m.shots.blue : 0, accuracyRed: m.shots.red ? m.hits.red / m.shots.red : 0 };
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
    timeToWin: mean(wins.map((t) => t.time)), timeToWinSd: sd(wins.map((t) => t.time)),
    dronesLost: mean(trials.map((t) => t.dronesLost)), dronesLostSd: sd(trials.map((t) => t.dronesLost)),
    leaderDamage: mean(trials.map((t) => t.leaderDamage)), leaderDamageSd: sd(trials.map((t) => t.leaderDamage)),
    droneKillShare: mean(trials.map((t) => (t.raidersKilled ? t.killsByDrones / t.raidersKilled : 0))),
    glocs: mean(trials.map((t) => t.glocs)),
    accBlue: mean(trials.map((t) => t.accuracyBlue)), accRed: mean(trials.map((t) => t.accuracyRed)),
  };
}
