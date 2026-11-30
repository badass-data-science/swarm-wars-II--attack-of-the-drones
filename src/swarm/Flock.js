// Enemy "Locust" swarm: Reynolds boids (separation, alignment, cohesion) plus
// pursuit-with-lead and obstacle avoidance. Uncrewed kamikaze micro-drones.
//
// Desired velocity for each agent i:
//   v_des = w_p·pursuit + w_s·Σ sep + w_a·(v̄_nbr − v_i) + w_c·(x̄_nbr − x_i)
// Steering then flies toward x_i + v_des·τ with throttle |v_des|/v_max, using
// the same rigid-body flight model and rate controller as every other ship.
import * as THREE from 'three';
import { emptyControls } from '../entities/Ship.js';
import { steerToward, avoidObstacles } from '../ai/steering.js';
import { clamp } from '../core/math.js';
import { pnAccel } from '../combat/guidance.js';

const _a = new THREE.Vector3();

const _des = new THREE.Vector3(), _sep = new THREE.Vector3(), _ali = new THREE.Vector3(), _coh = new THREE.Vector3();
const _d = new THREE.Vector3(), _pt = new THREE.Vector3(), _avoid = new THREE.Vector3();

export class Flock {
  constructor(world, params = {}) {
    this.world = world;
    this.members = [];
    this.p = {
      neighborRadius: 90, sepRadius: 22, wPursuit: 1.0, wSep: 1.6, wAli: 0.5, wCoh: 0.35, blastDamage: 18,
      blastRadius: 8, terminalRange: 450, navGain: 4, ...params
    };
  }
  add(ship) { this.members.push(ship); ship.flock = this; }
  get alive() { return this.members.filter((m) => m.alive); }
}

export class LocustController {
  constructor(world, flock) {
    this.world = world;
    this.flock = flock;
    this.c = emptyControls();
    this.target = null;
    this.retarget = 0;
    this.state = 'swarm';
    this.via = null;   // optional mid-course waypoint (a feint, FINDINGS §31): () → Vector3, or null
    this.preyDrones = false;   // attack the screen (FINDINGS §33): target the nearest drone instead of the pilot
  }

  _pickTarget(ship) {
    let best = null, bd = Infinity;
    const drones = this.preyDrones && this.world.ships.some((s) => s.alive && s.team !== ship.team && s.kind === 'drone');
    for (const s of this.world.ships) {
      if (!s.alive || s.team === ship.team) continue;
      if (drones && s.kind !== 'drone') continue;   // drones only, while any are left
      // Prefer crewed ships (the "high-value" target): distance penalty for drones.
      const d = s.position.distanceTo(ship.position) * (s.kind === 'drone' ? 1.6 : 1);
      if (d < bd) { bd = d; best = s; }
    }
    return best;
  }

  update(ship, dt) {
    const c = this.c, P = this.flock.p;
    this.retarget -= dt;
    if (!this.target || !this.target.alive || this.retarget <= 0) { this.target = this._pickTarget(ship); this.retarget = 1.5; }
    const t = this.target;
    const vMax = ship.flight.p.maxSpeed;
    _des.set(0, 0, 0);

    if (t) {
      // Kamikaze: detonate on proximity.
      const dist = ship.position.distanceTo(t.position);
      if (dist < ship.radius + t.radius + P.blastRadius) {
        t.applyDamage(P.blastDamage, ship, ship.position);
        ship.destroy(null);
        this.world.events.emit('locustDetonated', { ship, target: t });
        return c;
      }
      const via = this.via ? this.via() : null;
      if (via && ship.position.distanceTo(via) < 250) this.via = null;   // waypoint reached: resume the attack
      if (via && this.via) {
        // Feint: fly to the waypoint first.
        _pt.copy(via).sub(ship.position).normalize().multiplyScalar(vMax * P.wPursuit);
      } else if (dist > P.terminalRange) {
        // Mid-course: lead pursuit (time-to-go ≈ dist / own top speed).
        const tgo = Math.min(3, dist / Math.max(60, vMax));
        _pt.copy(t.position).addScaledVector(t.velocity, tgo).sub(ship.position).normalize().multiplyScalar(vMax * P.wPursuit);
      } else {
        // Terminal: proportional navigation toward a collision course.
        this.state = 'terminal';
        pnAccel(_a, ship.position, ship.velocity, t.position, t.velocity, P.navGain);
        _pt.copy(t.position).sub(ship.position).normalize().multiplyScalar(vMax).addScaledVector(_a, 0.8);
      }
      _des.add(_pt);
    }

    // Boids terms over neighbours.
    _sep.set(0, 0, 0); _ali.set(0, 0, 0); _coh.set(0, 0, 0);
    let n = 0;
    for (const o of this.flock.members) {
      if (o === ship || !o.alive) continue;
      _d.copy(ship.position).sub(o.position);
      const d = _d.length();
      if (d > P.neighborRadius || d < 1e-3) continue;
      n++;
      if (d < P.sepRadius) _sep.addScaledVector(_d, ((P.sepRadius - d) / P.sepRadius) * (vMax / d));
      _ali.add(o.velocity);
      _coh.add(o.position);
    }
    _des.addScaledVector(_sep, P.wSep);
    if (n) {
      _ali.divideScalar(n).sub(ship.velocity).multiplyScalar(P.wAli);
      _coh.divideScalar(n).sub(ship.position).multiplyScalar(P.wCoh);
      _des.add(_ali).add(_coh);
    }

    _pt.copy(ship.position).addScaledVector(_des, 1.0);
    steerToward(ship, _pt, c, 3);
    c.throttle = clamp(_des.length() / vMax, 0.4, 1);
    c.boost = !!t && (ship.position.distanceTo(t.position) > 700 || this.state === 'terminal');
    c.firePrimary = false;
    if (avoidObstacles(ship, this.world.obstacles, ship.flight.speed * 1.2 + 30, _avoid)) steerToward(ship, _avoid, c, 3);
    return c;
  }
}
