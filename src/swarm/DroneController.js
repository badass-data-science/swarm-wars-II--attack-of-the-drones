// Brain of an unmanned wing drone. Combat behaviour is inherited from
// FighterAI; formation keeping is a PD-style position/speed controller on the
// assigned slot, plus boids-like separation from neighbours.
import * as THREE from 'three';
import { FighterAI } from '../ai/FighterAI.js';
import { steerToward, avoidObstacles } from '../ai/steering.js';
import { clamp } from '../core/math.js';

const _slot = new THREE.Vector3();
const _aim = new THREE.Vector3();
const _fwd = new THREE.Vector3();
const _sep = new THREE.Vector3();
const _d = new THREE.Vector3();
const _up = new THREE.Vector3();
const _qi = new THREE.Quaternion();
const _avoid = new THREE.Vector3();

export class DroneController extends FighterAI {
  constructor({ world, skill = 0.8, rngKey = null }) {
    super({ world, skill, rngKey });
    this.mode = 'formation';
  }

  selectTarget(ship) { return ship.squad ? ship.squad.targetFor(ship) : super.selectTarget(ship); }

  onDamaged(ship) {
    if (this.mode === 'combat') super.onDamaged(ship);
  }

  update(ship, dt) {
    const sq = ship.squad;
    const assigned = sq ? sq.targetFor(ship) : null;
    if (assigned) {
      if (this.mode !== 'combat') { this.mode = 'combat'; this.setState('attack'); }
      if (this.target !== assigned) { this.target = assigned; this.retarget = 0.5; }
      const c = super.update(ship, dt);
      // Point defense: request flak against small fast targets in reach.
      c.fireSecondary = assigned.kind === 'locust' && ship.position.distanceToSquared(assigned.position) < 650 * 650;
      if (sq.orderOf(ship) === 'recall') c.firePrimary = c.fireSecondary = false;
      return c;
    }
    this.mode = 'formation';
    this.target = null;
    return this._formation(ship, dt);
  }

  _formation(ship, dt) {
    const c = this.controls;
    const sq = ship.squad;
    const leader = sq.leader;
    c.firePrimary = false; c.fireSecondary = false; c.boost = false;
    sq.slotFor(ship, _slot);
    // Lead the slot by the leader's velocity (feed-forward).
    _slot.addScaledVector(leader.velocity, 0.35);

    // Separation from neighbouring drones (boids rule 1).
    _sep.set(0, 0, 0);
    for (const o of sq.drones) {
      if (o === ship || !o.alive) continue;
      _d.copy(ship.position).sub(o.position);
      const dist = _d.length();
      if (dist < 28 && dist > 1e-3) _sep.addScaledVector(_d, (28 - dist) / dist);
    }
    _d.copy(ship.position).sub(leader.position);
    const dl = _d.length();
    if (dl < 22 && dl > 1e-3) _sep.addScaledVector(_d, (22 - dl) * 2 / dl);
    _slot.addScaledVector(_sep, 3);

    const err = _d.copy(_slot).sub(ship.position);
    const dist = err.length();
    sq.facingFor(ship, _fwd);
    const screening = sq.orderOf(ship) === 'screen';
    const leaderSpeed = Math.max(0, leader.velocity.dot(_fwd));
    const vMax = ship.flight.p.maxSpeed;

    if (dist > 160) {
      // Rejoin: fly straight to the slot.
      steerToward(ship, _slot, c);
      c.throttle = 1;
      c.boost = dist > 500;
    } else {
      // Station-keeping: point along the leader's heading, offset toward the slot.
      _aim.copy(_slot).addScaledVector(_fwd, 220);
      const ang = steerToward(ship, _aim, c, 2.6);
      // PD speed control along the leader's forward axis.
      const along = err.dot(_fwd);
      const closing = _d.copy(ship.velocity).sub(leader.velocity).dot(_fwd);
      const vCmd = leaderSpeed + 0.9 * along - 0.4 * closing;
      c.throttle = clamp(vCmd / vMax, 0, 1);
      // Match the leader's roll when settled (tidy formations).
      if (ang < 0.25 && !screening) {
        _up.set(0, 1, 0).applyQuaternion(leader.quaternion).applyQuaternion(_qi.copy(ship.quaternion).invert());
        c.roll = clamp(Math.atan2(_up.x, _up.y) * 1.5, -1, 1);
      }
    }

    const look = ship.flight.speed * 1.5 + 40;
    if (avoidObstacles(ship, this.world.obstacles, look, _avoid)) steerToward(ship, _avoid, c, 3);
    return c;
  }
}
