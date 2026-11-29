// A Ship is a body (flight model, health, weapons) plus a controller that
// produces controls each tick. The player, raiders, wing drones and locusts are all
// Ships with different controllers. Controllers implement: update(ship, dt) -> controls.
import * as THREE from 'three';
import { FlightModel } from '../flight/FlightModel.js';
import { Pilot } from '../flight/Pilot.js';

let nextId = 1;
const _v = new THREE.Vector3();

/** Controls with every input neutral (see AGENTS.md for the sign conventions). */
export function emptyControls() {
  return { pitch: 0, yaw: 0, roll: 0, throttle: 0, boost: false, firePrimary: false, fireSecondary: false };
}

/**
 * Any craft in the world: the player, raiders, wing drones and locusts. Health is a regenerating shield
 * over a hull (shield regenerates after shieldRegenDelay s without damage); a crewed ship also has a Pilot.
 */
export class Ship {
  constructor({ world, team, kind, name, stats, mesh = null, controller = null, pilot = null }) {
    this.id = nextId++;
    this.world = world;
    this.team = team;            // 'blue' (player, Swarm Lab leader, wing drones) | 'red' (raiders, locusts)
    this.kind = kind;            // 'player' | 'leader' | 'raider' | 'drone' | 'locust' | 'target' (Flight School)
    this.name = name || `${kind}-${this.id}`;
    this.object = new THREE.Object3D();
    if (mesh) this.object.add(mesh);
    this.mesh = mesh;
    this.flight = new FlightModel(stats.flight);
    this.radius = stats.radius;
    this.maxShield = stats.shield; this.shield = stats.shield;
    this.maxHull = stats.hull; this.hull = stats.hull;
    this.shieldRegen = stats.shieldRegen; this.shieldRegenDelay = stats.shieldRegenDelay;
    this.sinceDamage = 99;
    this.controller = controller;
    this.controls = emptyControls();
    this.weapons = [];
    this.alive = true;
    this.lastAttacker = null;
    // Crewed ships carry a Pilot (G-tolerance). Uncrewed drones: null.
    this.pilot = pilot ? new Pilot(pilot) : null;
  }

  get position() { return this.object.position; }
  get quaternion() { return this.object.quaternion; }
  get velocity() { return this.flight.velocity; }
  forward(out) { return out.set(0, 0, -1).applyQuaternion(this.object.quaternion); }
  up(out) { return out.set(0, 1, 0).applyQuaternion(this.object.quaternion); }

  /** Convert a world point into this ship's local frame (no matrix needed). */
  toLocal(out, worldPoint) {
    return out.copy(worldPoint).sub(this.object.position).applyQuaternion(_q.copy(this.object.quaternion).invert());
  }

  /** One simulation step: controller → (G-LOC override) → flight model → pilot strain → weapons → shield regen. */
  step(dt) {
    if (!this.alive) return;
    if (this.controller) this.controls = this.controller.update(this, dt) || this.controls;
    if (this.pilot && !this.pilot.conscious) {
      // G-LOC: unconscious pilot, hands off the stick. Flight computer holds throttle.
      const c = this.controls;
      c.pitch = c.yaw = c.roll = 0; c.firePrimary = c.fireSecondary = false; c.boost = false;
    }
    this.flight.step(this.object, this.controls, dt);
    if (this.pilot && this.pilot.step(this.flight.force, this.flight.p.mass, dt) === 'gloc') {
      this.world.events.emit('pilotGLOC', { ship: this });
    }
    for (const w of this.weapons) w.step(this, dt);
    this.sinceDamage += dt;
    if (this.sinceDamage > this.shieldRegenDelay && this.shield < this.maxShield) {
      this.shield = Math.min(this.maxShield, this.shield + this.shieldRegen * dt);
    }
  }

  /** Take damage: the shield absorbs first, the rest hits the hull; destroyed at hull ≤ 0. Emits shipDamaged. */
  applyDamage(amount, source, point) {
    if (!this.alive) return;
    this.sinceDamage = 0;
    this.lastAttacker = source || null;
    const total = amount;
    let shieldHit = false;
    if (this.shield > 0) {
      const absorbed = Math.min(this.shield, amount);
      this.shield -= absorbed; amount -= absorbed; shieldHit = true;
    }
    this.hull -= amount;
    this.world.events.emit('shipDamaged', { ship: this, amount: total, hullDamage: amount, shieldHit, source, point });
    if (this.controller && this.controller.onDamaged) this.controller.onDamaged(this, source);
    if (this.hull <= 0) this.destroy(source);
  }

  /** Mark the ship dead (once) and emit shipDestroyed with the source credited for the kill. */
  destroy(source) {
    if (!this.alive) return;
    this.alive = false;
    this.hull = 0;
    this.world.events.emit('shipDestroyed', { ship: this, source });
  }

  distanceTo(other) { return _v.copy(other.position).sub(this.position).length(); }
}
const _q = new THREE.Quaternion();
