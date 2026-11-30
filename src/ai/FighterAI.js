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

/**
 * G-aware stick limiting for AI pilots of crewed ships. Centripetal acceleration a ≈ ω·v, so
 * the commanded pitch rate is capped at ω_max = a_budget / v. The budget is
 * below the pilot's tolerance and shrinks as strain accumulates; negative G
 * (nose-down) gets its own, smaller budget. Hard turns also pull the throttle
 * back toward "corner speed" (tighter turn radius r = v²/a at the same G).
 */
export function limitG(ship, c) {
  const pl = ship.pilot, f = ship.flight.p;
  const v = Math.max(25, ship.flight.speed);
  const g0 = 9.81;
  const posBudget = Math.max(1.5, pl.p.tolerance - 0.6 - pl.strain * 4) * g0;
  const negBudget = Math.max(0.8, pl.p.negTolerance - 0.5 - pl.redout * 2) * g0;
  const kUp = Math.min(1, posBudget / v / f.pitchRate);
  const kDown = Math.min(1, negBudget / v / f.pitchRate);
  c.pitch = c.pitch > 0 ? Math.min(c.pitch, kUp) : Math.max(c.pitch, -kDown);
  // Lateral (yaw) G is weighted 0.6 in the strain model.
  const kYaw = Math.min(1, posBudget / 0.6 / v / f.yawRate);
  c.yaw = Math.max(-kYaw, Math.min(kYaw, c.yaw));
  if (kUp < 0.6 && Math.abs(c.roll) > 0.3) c.throttle = Math.min(c.throttle, 0.6);
}

export class FighterAI {
  /**
   * @param {object} opts
   * @param {import('../core/World.js').World} opts.world
   * @param {number} [opts.skill] 0..1, affects aim error, reaction and fire discipline
   * @param {string|null} [opts.rngKey] key of this pilot's random stream (world.stream)
   */
  constructor({ world, skill = 0.5, rngKey = null }) {
    this.world = world;
    this.rng = rngKey ? world.stream(rngKey) : world.rng;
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

  /** When hit, sometimes start evading (more often for lower skill). */
  onDamaged(ship) {
    if (this.state !== 'evade' && this.rng.next() < 0.35 + 0.3 * (1 - this.skill)) this.setState('evade');
  }

  /** This tick's controls from the current state (attack, breakoff, evade) and its transitions. */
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
        const boltSpeed = ship.weapons[0] && ship.weapons[0].cfg ? ship.weapons[0].cfg.speed : 650;
        const lead = leadPoint(_aim, ship.position, ship.velocity, t.position, t.velocity, boltSpeed, _a, _b) || _aim.copy(t.position);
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

    if (ship.pilot) limitG(ship, c);

    // Obstacle avoidance overrides steering.
    const look = ship.flight.speed * 1.6 + 40;
    if (avoidObstacles(ship, this.world.obstacles, look, _avoid)) {
      steerToward(ship, _avoid, c, 3);
      c.firePrimary = false;
    }
    return c;
  }

  /** Pick a random break-turn direction perpendicular to the nose. */
  _planBreak(ship) {
    ship.forward(_fwd);
    this.rng.unitVector(_a);
    _a.addScaledVector(_fwd, -_a.dot(_fwd)).normalize();
    this.breakPoint.copy(ship.position).addScaledVector(_fwd, 500).addScaledVector(_a, 600);
  }
}
