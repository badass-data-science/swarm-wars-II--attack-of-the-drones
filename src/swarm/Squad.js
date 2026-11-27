// The player's drone wing: holds the drones, the current order, the formation
// geometry, and target assignment. Orders come from the pilot (D-pad / 1-4).
//
// Orders
//   attack  : all drones focus the pilot's current target (else nearest hostile
//             to the pilot); continues to the next target until none remain.
//   defend  : engage threats near the pilot (< defendRadius) or targeting the
//             pilot; threats are distributed round-robin. No threat → formation.
//   formUp  : fly in formation on the pilot; pressing again cycles the shape.
//   recall  : tight escort formation, weapons hold.
import * as THREE from 'three';

export const ORDERS = {
  attack: { label: 'ATTACK MY TARGET', combat: true },
  defend: { label: 'DEFEND ME', combat: true },
  formUp: { label: 'FORM UP', combat: false },
  recall: { label: 'RECALL — WEAPONS HOLD', combat: false },
};

export const FORMATIONS = ['wedge', 'line', 'column', 'ring'];

/**
 * Levels of automation (after Sheridan & Verplank / Parasuraman et al.):
 *   manual   — drones execute only the operator's orders.
 *   adaptive — the squad selects its own order from a threat assessment;
 *              an operator order takes precedence for `overrideHold` seconds
 *              (management by exception), then autonomy resumes.
 */
export const AUTONOMY = ['manual', 'adaptive'];


export class Squad {
  constructor(world, leader, { defendRadius = 1400 } = {}) {
    this.world = world;
    this.leader = leader;
    this.drones = [];
    this.order = 'defend';
    this.formation = 'wedge';
    this.spacing = 32;
    this.defendRadius = defendRadius;
    this.focus = null;          // attack-order target
    this.assignments = new Map(); // drone -> target
    this.commandCount = 0;
    this.autonomy = 'manual';
    this.overrideHold = 20;
    this.overrideTimer = 0;
    this.autoDecisions = 0;
    this.pilotTarget = null;
    this.orderTime = { attack: 0, defend: 0, formUp: 0, recall: 0 };
    this._assignTimer = 0;
  }

  get alive() { return this.drones.filter((d) => d.alive); }

  add(drone) { this.drones.push(drone); drone.squad = this; }

  /** @returns {string} human-readable acknowledgement */
  command(cmd, pilotTarget) {
    this.commandCount++;
    this.overrideTimer = this.overrideHold;
    let ack;
    if (cmd === 'squadAttack') {
      this.order = 'attack';
      this.focus = pilotTarget && pilotTarget.alive ? pilotTarget : null;
      ack = this.focus ? `ATTACKING ${this.focus.name.toUpperCase()}` : 'ENGAGING NEAREST HOSTILE';
    } else if (cmd === 'squadDefend') { this.order = 'defend'; ack = 'DEFENDING YOU'; }
    else if (cmd === 'squadFormUp') {
      if (this.order === 'formUp') this.formation = FORMATIONS[(FORMATIONS.indexOf(this.formation) + 1) % FORMATIONS.length];
      this.order = 'formUp'; ack = `FORMING ${this.formation.toUpperCase()}`;
    } else if (cmd === 'squadRecall') { this.order = 'recall'; ack = 'REGROUPING — WEAPONS HOLD'; }
    this._assignTimer = 0;
    this.world.events.emit('squadCommand', { command: this.order, formation: this.formation, target: this.focus });
    return ack;
  }

  /** Formation slot offset (leader-local frame) for the i-th drone of n. */
  slotOffset(i, n, out) {
    const s = this.spacing * (this.order === 'recall' ? 0.7 : 1);
    switch (this.formation) {
      case 'line': {
        const k = Math.floor(i / 2) + 1, side = i % 2 ? 1 : -1;
        return out.set(side * k * s * 1.2, 0, 6);
      }
      case 'column':
        return out.set(0, -4, (i + 1) * s * 1.1);
      case 'ring': {
        const a = (i / n) * Math.PI * 2;
        return out.set(Math.cos(a) * s * 1.6, Math.sin(a) * s * 1.6, 10);
      }
      default: { // wedge (V)
        const k = Math.floor(i / 2) + 1, side = i % 2 ? 1 : -1;
        return out.set(side * k * s, -3 * k, k * s * 0.9);
      }
    }
  }

  /** World-space slot position for a drone. */
  slotFor(drone, out) {
    const alive = this.alive;
    const i = alive.indexOf(drone);
    this.slotOffset(Math.max(0, i), alive.length, out);
    return out.applyQuaternion(this.leader.quaternion).add(this.leader.position);
  }

  /** Is the drone currently flying a combat order with a valid target? */
  targetFor(drone) { return this.assignments.get(drone) || null; }

  /** Adaptive policy: pick an order from the current threat picture. */
  _autoSelect() {
    const L = this.leader.position;
    const hostiles = this.world.hostilesOf(this.leader.team);
    const near = (h, r) => h.position.distanceTo(L) < r;
    const swarm = hostiles.filter((h) => h.kind === 'locust' && near(h, 1800)).length;
    const raiders = hostiles.filter((h) => h.kind !== 'locust');
    let order, focus = null;
    if (!hostiles.length) order = 'formUp';
    else if (swarm >= 4) order = 'defend';                    // close swarm: protect the manned ship
    else if (this.pilotTarget && this.pilotTarget.alive && this.pilotTarget.kind !== 'locust') { order = 'attack'; focus = this.pilotTarget; }
    else if (raiders.length && raiders.length <= this.alive.length) order = 'attack'; // outnumber them: focus fire
    else order = 'defend';
    if (order !== this.order || (focus && focus !== this.focus)) {
      this.order = order;
      if (order === 'attack') this.focus = focus;
      this.autoDecisions++;
      this.world.events.emit('squadAuto', { command: order, formation: this.formation, target: focus });
    }
  }

  step(dt) {
    this.orderTime[this.order] += dt;
    this.overrideTimer = Math.max(0, this.overrideTimer - dt);
    if (this.autonomy === 'adaptive' && this.overrideTimer <= 0 && this._assignTimer - dt <= 0) this._autoSelect();
    this._assignTimer -= dt;
    if (this._assignTimer > 0) return;
    this._assignTimer = 0.5;
    this.assignments.clear();
    if (!this.leader.alive) return;
    const hostiles = this.world.hostilesOf(this.leader.team);
    const drones = this.alive;
    if (!hostiles.length || !drones.length) {
      if (this.order === 'attack' && !hostiles.length) this.focus = null;
      return;
    }
    const L = this.leader.position;
    if (this.order === 'attack') {
      if (!this.focus || !this.focus.alive) {
        this.focus = hostiles.reduce((a, b) => (a.position.distanceToSquared(L) < b.position.distanceToSquared(L) ? a : b));
      }
      for (const d of drones) this.assignments.set(d, this.focus);
    } else if (this.order === 'defend') {
      const threats = hostiles
        .filter((h) => h.position.distanceTo(L) < this.defendRadius || (h.controller && h.controller.target === this.leader))
        .sort((a, b) => a.position.distanceToSquared(L) - b.position.distanceToSquared(L));
      if (threats.length) drones.forEach((d, i) => this.assignments.set(d, threats[i % threats.length]));
    }
  }

  /** Compact status for the HUD. */
  status() {
    const alive = this.alive.length;
    return { alive, total: this.drones.length, order: this.order, label: ORDERS[this.order].label, formation: this.formation, engaged: this.assignments.size,
      autonomy: this.autonomy, override: this.overrideTimer };
  }
}
