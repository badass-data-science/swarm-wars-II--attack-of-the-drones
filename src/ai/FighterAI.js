// Dogfighting brain for AI-controlled fighters. Designed to be reused by swarm
// drones: target selection is overridable (selectTarget) and everything else is
// expressed in terms of the shared steering helpers and Ship controls.
import * as THREE from 'three';
import { emptyControls } from '../entities/Ship.js';
import { steerToward, avoidObstacles } from './steering.js';
import { leadPoint } from '../combat/ballistics.js';

const _aim = new THREE.Vector3();
const _a = new THREE.Vector3();
const _b = new THREE.Vector3();
const _avoid = new THREE.Vector3();
const _fwd = new THREE.Vector3();

export class FighterAI {
  /**
   * @param {object} opts
   * @param {World} opts.world
   * @param {number} opts.skill 0..1, affects aim error, reaction and fire discipline
   */
  constructor({ world, skill = 0.5 }) {
    this.world = world;
    this.rng = world.rng;
    this.skill = skill;
    this.controls = emptyControls();
    this.state = 'attack';
    this.stateTime = 0;
    this.target = null;
    this.retarget = 0;
    this.breakPoint = new THREE.Vector3();
    this.aimError = new THREE.Vector3();
    this.aimErrorTimer = 0;
    this.jink = { pitch: 0, roll: 0, timer: 0 };
  }

  /** Override for drones/squads. Default: nearest living hostile. */
  selectTarget(ship) {
    let best = null, bestD = Infinity;
    for (const s of this.world.ships) {
      if (!s.alive || s.team === ship.team) continue;
      const d = s.position.distanceToSquared(ship.position);
      if (d < bestD) { bestD = d; best = s; }
    }
    return best;
  }

  setState(s) { this.state = s; this.stateTime = 0; }

  onDamaged(ship) {
    if (this.state !== 'evade' && this.rng.next() < 0.35 + 0.3 * (1 - this.skill)) this.setState('evade');
  }

  update(ship, dt) {
    const c = this.controls;
    c.firePrimary = false; c.fireSecondary = false; c.boost = false;
    this.stateTime += dt;
    this.retarget -= dt;
    if (!this.target || !this.target.alive || this.retarget <= 0) {
      this.target = this.selectTarget(ship);
      this.retarget = 2 + this.rng.next() * 2;
    }
    const t = this.target;

    if (!t) { // idle patrol
      c.throttle = 0.3; c.pitch = c.yaw = c.roll = 0;
      return c;
    }

    const dist = ship.distanceTo(t);

    switch (this.state) {
      case 'attack': {
        const lead = leadPoint(_aim, ship.position, ship.velocity, t.position, t.velocity, 650, _a, _b) || _aim.copy(t.position);
        // Slowly wandering aim error, smaller for skilled pilots.
        this.aimErrorTimer -= dt;
        if (this.aimErrorTimer <= 0) {
          this.rng.unitVector(this.aimError).multiplyScalar((1 - this.skill) * 18 + 4);
          this.aimErrorTimer = 0.6 + this.rng.next();
        }
        lead.add(this.aimError);
        const ang = steerToward(ship, lead, c);
        c.throttle = dist > 900 ? 1 : dist < 300 ? 0.55 : 0.8;
        c.boost = dist > 1600;
        const fireCone = 0.05 + (1 - this.skill) * 0.04;
        c.firePrimary = ang < fireCone && dist < 950;
        if (dist < 140 || this.stateTime > 9 + this.rng.next() * 4) {
          this._planBreak(ship);
          this.setState('breakoff');
        }
        break;
      }
      case 'breakoff': {
        steerToward(ship, this.breakPoint, c);
        c.throttle = 1; c.boost = true;
        if (this.stateTime > 2.5 + this.rng.next() * 0.02) this.setState('attack');
        break;
      }
      case 'evade': {
        this.jink.timer -= dt;
        if (this.jink.timer <= 0) {
          this.jink.pitch = this.rng.range(0.4, 1) * this.rng.sign();
          this.jink.roll = this.rng.range(0.3, 1) * this.rng.sign();
          this.jink.timer = 0.35 + this.rng.next() * 0.4;
        }
        c.pitch = this.jink.pitch; c.roll = this.jink.roll; c.yaw = 0;
        c.throttle = 1; c.boost = true;
        if (this.stateTime > 1.4 + this.rng.next() * 0.1) this.setState('attack');
        break;
      }
    }

    // Manned AI pilots ease off the stick as G-strain builds (self-preservation).
    if (ship.pilot && ship.pilot.strain > 0.55) {
      const k = Math.max(0.25, 1 - (ship.pilot.strain - 0.55) * 2.2);
      c.pitch *= k; c.yaw *= k;
    }

    // Obstacle avoidance overrides steering.
    const look = ship.flight.speed * 1.6 + 40;
    if (avoidObstacles(ship, this.world.obstacles, look, _avoid)) {
      steerToward(ship, _avoid, c, 3);
      c.firePrimary = false;
    }
    return c;
  }

  _planBreak(ship) {
    ship.forward(_fwd);
    this.rng.unitVector(_a);
    _a.addScaledVector(_fwd, -_a.dot(_fwd)).normalize();
    this.breakPoint.copy(ship.position).addScaledVector(_fwd, 500).addScaledVector(_a, 600);
  }
}
