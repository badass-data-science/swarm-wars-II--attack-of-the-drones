// Brain of an uncrewed wing drone. Combat behaviour is inherited from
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
const _r = new THREE.Vector3();
const _v = new THREE.Vector3();
const _m = new THREE.Vector3();
const _f = new THREE.Vector3();
const _t = new THREE.Vector3();

export class DroneController extends FighterAI {
  constructor({ world, skill = 0.8, rngKey = null }) {
    super({ world, skill, rngKey });
    this.mode = 'formation';
    this.safetyActive = false; // safety layer overriding the mission this tick
    this.safetyOverrides = 0;  // rising edges
    this.holdFires = 0;        // ticks a shot was withheld because the leader was near the line of fire
  }

  selectTarget(ship) { return ship.squad ? ship.squad.targetFor(ship) : super.selectTarget(ship); }

  /** Evasion on being hit applies only while dogfighting, not while holding a formation slot or screening. */
  onDamaged(ship) {
    if (this.mode === 'combat') super.onDamaged(ship);
  }

  /** This tick's controls: the mission (formation or combat), then the safety layer around the leader. */
  update(ship, dt) {
    const c = this._mission(ship, dt);
    return ship.squad ? this._safety(ship, c) : c;
  }

  /**
   * Safety layer around the crewed leader, applied after the mission
   * controller in every mode. With r, v the drone's position and velocity
   * relative to the leader and R the keep-out radius:
   *   barrier  h = |r|² − R²; the drone must satisfy ḣ + αh = 2 r·v + α(|r|² − R²) ≥ 0
   *            (a control barrier function; the condition is linear in v)
   *   look-ahead  straight-line closest approach t* = −r·v/|v|² (clamped to the
   *            horizon); predicted miss m = r + v t*; threat if |m| < R while closing
   * On a threat the drone dodges along m̂ (sideways is the cheapest escape for a
   * 20 g airframe; braking head-on needs v²/2a), blended with r̂ inside the bubble.
   * It also withholds fire when the leader is close to the line of fire.
   */
  _safety(ship, c) {
    const sq = ship.squad, S = sq.safety, L = sq.leader;
    if (!S || !S.enabled || !L || !L.alive) { this.safetyActive = false; return c; }
    _r.copy(ship.position).sub(L.position);
    _v.copy(ship.velocity).sub(L.velocity);
    const R = S.radius, rr = _r.lengthSq(), rv = _r.dot(_v), vv = _v.lengthSq();
    const h = rr - R * R;
    const barrier = 2 * rv + S.alpha * h;
    const tStar = vv > 1e-6 ? clamp(-rv / vv, 0, S.horizon) : 0;
    _m.copy(_r).addScaledVector(_v, tStar);
    const threat = barrier < 0 || (rv < 0 && _m.length() < R);
    if (threat) {
      if (_m.lengthSq() < 1) { // dead head-on: dodge toward the drone's own "up", made perpendicular to v
        _m.set(0, 1, 0).applyQuaternion(ship.quaternion);
        if (vv > 1e-6) _m.addScaledVector(_v, -_m.dot(_v) / vv);
      }
      _m.normalize();
      if (h < 0) _m.add(_t.copy(_r).normalize()).normalize();
      steerToward(ship, _t.copy(ship.position).addScaledVector(_m, 200), c, 3);
      c.throttle = 1; c.boost = false;
      if (!this.safetyActive) { this.safetyOverrides++; this.world.events.emit('wingSafety', { ship, distance: Math.sqrt(rr) }); }
    }
    this.safetyActive = threat;
    if (S.holdFire) {
      const clear = (dir, maxAlong, width) => {
        _t.copy(L.position).sub(ship.position);
        const along = _t.dot(dir);
        return !(along > 0 && along < maxAlong && _t.addScaledVector(dir, -along).length() < width);
      };
      if (c.firePrimary && !clear(ship.forward(_f), 1000, S.laserClear)) { c.firePrimary = false; this.holdFires++; }
      if (c.fireSecondary && this.target && this.target.alive) {
        _f.copy(this.target.position).sub(ship.position);
        const dT = _f.length();
        if (dT > 1e-3 && !clear(_f.divideScalar(dT), dT + 20, S.flakClear)) { c.fireSecondary = false; this.holdFires++; }
      }
    }
    return c;
  }

  /** Fight the assigned target when the squad gives one, else fly the formation or screen slot. */
  _mission(ship, dt) {
    const sq = ship.squad;
    const assigned = sq ? sq.targetFor(ship) : null;
    if (assigned) {
      if (this.mode !== 'combat') { this.mode = 'combat'; this.setState('attack'); }
      if (this.target !== assigned) { this.target = assigned; this.retarget = 0.5; }
      const c = super.update(ship, dt);
      // Point defense: request flak against small fast targets in reach.
      c.fireSecondary = assigned.kind === 'locust' && ship.position.distanceToSquared(assigned.position) < 650 * 650;
      if (sq.orderOf(ship) === 'recall' || sq.isRetasking(ship)) c.firePrimary = c.fireSecondary = false;
      return c;
    }
    this.mode = 'formation';
    this.target = null;
    return this._formation(ship, dt);
  }

  /** Station-keeping on the drone's slot: PD control on position, boids-style separation from other drones. */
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
