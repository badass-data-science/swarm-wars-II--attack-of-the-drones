// Ship-mounted weapons. Weapons read ship.controls and spawn projectiles via world.
import * as THREE from 'three';
import { leadPoint } from './ballistics.js';

const _lp = new THREE.Vector3(), _la = new THREE.Vector3(), _lb = new THREE.Vector3();

const _hp = new THREE.Vector3();
const _conv = new THREE.Vector3();
const _dir = new THREE.Vector3();
const _vel = new THREE.Vector3();

/**
 * Alternating laser hardpoints converging `convergence` m ahead. Each shot costs energy; energy regenerates
 * (at 35% of the rate while the trigger is held) and the guns fire only when cooled down and charged.
 */
export class LaserCannons {
  constructor(cfg) {
    this.cfg = cfg;
    this.hardpoints = cfg.hardpoints.map(([x, y, z]) => new THREE.Vector3(x, y, z));
    this.energy = cfg.energyMax;
    this.cooldown = 0;
    this.next = 0;
    this.damageScale = 1;
  }
  step(ship, dt) {
    const c = this.cfg;
    this.cooldown -= dt;
    if (!ship.controls.firePrimary) this.energy = Math.min(c.energyMax, this.energy + c.energyRegen * dt);
    else this.energy = Math.min(c.energyMax, this.energy + c.energyRegen * 0.35 * dt);
    if (ship.controls.firePrimary && this.cooldown <= 0 && this.energy >= c.energyCost) {
      this.fire(ship);
    }
  }
  /** Fire the next hardpoint toward the convergence point, inheriting the ship's velocity. */
  fire(ship) {
    const c = this.cfg;
    const hp = this.hardpoints[this.next];
    this.next = (this.next + 1) % this.hardpoints.length;
    _hp.copy(hp).applyQuaternion(ship.quaternion).add(ship.position);
    _conv.set(0, 0, -c.convergence).applyQuaternion(ship.quaternion).add(ship.position);
    _dir.copy(_conv).sub(_hp).normalize();
    _vel.copy(ship.velocity).addScaledVector(_dir, c.speed);
    ship.world.projectiles.spawnBolt({
      position: _hp, velocity: _vel, owner: ship, team: ship.team,
      damage: c.damage * this.damageScale, life: c.life, color: c.color,
    });
    this.energy -= c.energyCost;
    this.cooldown = c.cooldown;
    ship.world.events.emit('laserFired', { ship, position: _hp });
  }
}

/** Homing missile rack. Firing requires a locked target supplied by the controller. */
export class MissileRack {
  constructor(cfg) {
    this.cfg = cfg;
    this.count = cfg.count;
    this.cooldown = 0;
    this.lockTarget = null; // set by targeting logic when lock is complete
  }
  rearm() { this.count = this.cfg.count; }
  step(ship, dt) {
    this.cooldown -= dt;
    if (ship.controls.fireSecondary && this.cooldown <= 0) {
      if (this.count <= 0) { ship.world.events.emit('missileEmpty', { ship }); this.cooldown = 0.4; return; }
      if (!this.lockTarget || !this.lockTarget.alive) { ship.world.events.emit('missileNoLock', { ship }); this.cooldown = 0.3; return; }
      this.count--;
      this.cooldown = this.cfg.cooldown;
      _hp.set(0, -2, -2).applyQuaternion(ship.quaternion).add(ship.position);
      ship.world.projectiles.spawnMissile({ position: _hp, owner: ship, team: ship.team, target: this.lockTarget });
      ship.world.events.emit('missileFired', { ship, target: this.lockTarget });
    }
  }
}

/**
 * Turreted proximity-fused flak (point defense). Fires at the controller's
 * target when ship.controls.fireSecondary is set: the shell leads the target
 * (intercept solution) within a ±coneRad turret cone and detonates within
 * `fuse` metres of any hostile, or at the predicted intercept time.
 */
export class FlakGun {
  constructor(cfg) { this.cfg = cfg; this.cooldown = 0; }
  step(ship, dt) {
    const c = this.cfg;
    this.cooldown -= dt;
    const t = ship.controller && ship.controller.target;
    if (!ship.controls.fireSecondary || this.cooldown > 0 || !t || !t.alive) return;
    if (!leadPoint(_lp, ship.position, ship.velocity, t.position, t.velocity, c.speed, _la, _lb)) return;
    const dir = _la.copy(_lp).sub(ship.position);
    const dist = dir.length();
    if (dist > c.range) return;
    dir.divideScalar(dist);
    if (ship.forward(_lb).angleTo(dir) > c.coneRad) return;
    const vel = _lb.copy(ship.velocity).addScaledVector(dir, c.speed);
    const timeFuse = dist / c.speed + 0.15;
    ship.world.projectiles.spawnFlak({ position: ship.position, velocity: vel, owner: ship, team: ship.team, life: timeFuse, ...c });
    this.cooldown = c.cooldown;
    ship.world.events.emit('flakFired', { ship });
  }
}
