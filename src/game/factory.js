// Ship construction shared by the game and the headless Swarm Lab.
import * as THREE from 'three';
import { CONFIG } from '../config.js';
import { Ship } from '../entities/Ship.js';
import { FighterAI } from '../ai/FighterAI.js';
import { LaserCannons, FlakGun } from '../combat/Weapons.js';
import { createRaiderModel, createDroneModel, createLocustModel } from '../world/models.js';
import { LocustController } from '../swarm/Flock.js';
import { DroneController } from '../swarm/DroneController.js';

const _v = new THREE.Vector3(), _z = new THREE.Vector3(0, 0, -1);

/**
 * Enemy raider facing `lookAt`, using difficulty multipliers `d`.
 * @param {any} world
 * @param {{position: any, lookAt: any, skill: number, wave?: number, index?: number, d?: any, name?: string, withMesh?: boolean}} opts
 */
export function createRaider(world, { position, lookAt, skill, wave = 1, index = 0, d = CONFIG.difficulty.normal, name, withMesh = true }) {
  const ai = new FighterAI({ world, skill, rngKey: `raider:${wave}:${index}` });
  const stats = { ...CONFIG.enemy, flight: { ...CONFIG.enemy.flight, maxSpeed: CONFIG.enemy.flight.maxSpeed * d.enemySpeed } };
  const ship = new Ship({
    world, team: 'red', kind: 'raider', name: name || `Raider ${index + 1}`, stats,
    mesh: withMesh ? createRaiderModel() : null, controller: ai, pilot: CONFIG.pilot
  });
  ship.object.position.copy(position);
  _v.copy(lookAt).sub(position).normalize();
  ship.object.quaternion.setFromUnitVectors(_z, _v);
  ship.velocity.copy(_v).multiplyScalar(90);
  const lasers = new LaserCannons({ ...CONFIG.enemy.lasers, cooldown: CONFIG.enemy.lasers.cooldown / d.enemyFireRate });
  lasers.damageScale = (1 + 0.08 * (wave - 1)) * d.enemyDamage;
  ship.weapons.push(lasers);
  return ship;
}

/** Uncrewed wing drone (caller adds it to a Squad and positions it). */
export function createDrone(world, { name, withMesh = true, flak = CONFIG.drone.flak.enabled }) {
  const d = new Ship({
    world, team: 'blue', kind: 'drone', name, stats: CONFIG.drone, mesh: withMesh ? createDroneModel() : null,
    controller: new DroneController({ world, rngKey: `drone:${name}` })
  });
  d.weapons.push(new LaserCannons(CONFIG.drone.lasers));
  if (flak) d.weapons.push(new FlakGun(CONFIG.drone.flak));
  return d;
}

/** Enemy locust micro-drone belonging to `flock`. */
export function createLocust(world, flock, { position, lookAt, index = 0, withMesh = true }) {
  const ship = new Ship({
    world, team: 'red', kind: 'locust', name: `Locust ${index + 1}`, stats: CONFIG.locust,
    mesh: withMesh ? createLocustModel() : null, controller: new LocustController(world, flock)
  });
  ship.object.position.copy(position);
  _v.copy(lookAt).sub(position).normalize();
  ship.object.quaternion.setFromUnitVectors(_z, _v);
  ship.velocity.copy(_v).multiplyScalar(100);
  flock.add(ship);
  return ship;
}
