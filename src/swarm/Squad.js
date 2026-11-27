// The player's drone wing: the operator's intent (order, formation, focus),
// each drone's *belief* of that intent (delivered over the C2 network, see
// Comms.js), formation geometry, and target assignment.
//
// Orders
//   attack  : focus the designated target (else nearest hostile to the
//             pilot); continue to the next target until none remain.
//   defend  : engage threats near the pilot (< defendRadius) or targeting the
//             pilot, distributed round-robin. No threat → formation.
//   formUp  : formation flight on the pilot; repeating the order cycles shape.
//   recall  : tight escort, weapons hold.
import { CommsNet } from './Comms.js';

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
 *   adaptive — the squad selects its own order from a threat assessment; an
 *              operator order takes precedence for `overrideHold` seconds
 *              (management by exception), then autonomy resumes.
 */
export const AUTONOMY = ['manual', 'adaptive'];

export class Squad {
  constructor(world, leader, { defendRadius = 1400, comms = 'ideal' } = {}) {
    this.world = world;
    this.leader = leader;
    this.drones = [];
    // Operator intent (what the leader has ordered).
    this.order = 'defend';
    this.formation = 'wedge';
    this.focus = null;
    this.version = 0;
    this.spacing = 32;
    this.defendRadius = defendRadius;
    this.assignments = new Map(); // drone -> target
    this.commandCount = 0;
    this.autonomy = 'manual';
    this.overrideHold = 20;
    this.overrideTimer = 0;
    this.autoDecisions = 0;
    this.pilotTarget = null;
    this.orderTime = { attack: 0, defend: 0, formUp: 0, recall: 0 };
    this._assignTimer = 0;
    this.net = new CommsNet(world, comms);
  }

  get alive() { return this.drones.filter((d) => d.alive); }
  get message() { return { version: this.version, order: this.order, formation: this.formation, focus: this.focus }; }

  add(drone) {
    this.drones.push(drone);
    drone.squad = this;
    drone.belief = this.message; // freshly deployed drones are briefed
  }

  /** Publish the current intent over the C2 network. */
  _publish() {
    this.version++;
    this._assignTimer = 0;
    this.net.broadcast(this.leader, this.drones, this.message);
  }

  /** Force a specific order (used by experiments / setup), briefed to all. */
  setOrder(order) { this.order = order; this.version++; for (const d of this.drones) d.belief = this.message; }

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
    this._publish();
    this.world.events.emit('squadCommand', { command: this.order, formation: this.formation, target: this.focus });
    return ack;
  }

  /** Formation slot offset (leader-local frame) for the i-th of n drones. */
  slotOffset(i, n, out, formation = this.formation, order = this.order) {
    const s = this.spacing * (order === 'recall' ? 0.7 : 1);
    switch (formation) {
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

  /** World-space slot for a drone, using the formation that drone believes in. */
  slotFor(drone, out) {
    const alive = this.alive;
    const i = alive.indexOf(drone);
    const b = drone.belief || this.message;
    this.slotOffset(Math.max(0, i), alive.length, out, b.formation, b.order);
    return out.applyQuaternion(this.leader.quaternion).add(this.leader.position);
  }

  targetFor(drone) { return this.assignments.get(drone) || null; }
  orderOf(drone) { return (drone.belief || this.message).order; }
  /** Drones whose belief matches the current intent. */
  get synced() { return this.alive.filter((d) => d.belief && d.belief.version === this.version).length; }

  /** Adaptive policy: choose an order from the current threat picture. */
  _autoSelect() {
    const L = this.leader.position;
    const hostiles = this.world.hostilesOf(this.leader.team);
    const swarm = hostiles.filter((h) => h.kind === 'locust' && h.position.distanceTo(L) < 1800).length;
    const raiders = hostiles.filter((h) => h.kind !== 'locust');
    let order, focus = null;
    if (!hostiles.length) order = 'formUp';
    else if (swarm >= 4) order = 'defend';
    else if (this.pilotTarget && this.pilotTarget.alive && this.pilotTarget.kind !== 'locust') { order = 'attack'; focus = this.pilotTarget; }
    else if (raiders.length && raiders.length <= this.alive.length) order = 'attack';
    else order = 'defend';
    if (order !== this.order || (focus && focus !== this.focus)) {
      this.order = order;
      if (order === 'attack') this.focus = focus;
      this.autoDecisions++;
      this._publish();
      this.world.events.emit('squadAuto', { command: order, formation: this.formation, target: focus });
    }
  }

  step(dt) {
    this.orderTime[this.order] += dt;
    this.overrideTimer = Math.max(0, this.overrideTimer - dt);
    this.net.step(dt, this.leader, this.drones, this.message);
    this._assignTimer -= dt;
    if (this._assignTimer > 0) return;
    this._assignTimer = 0.5;
    if (this.autonomy === 'adaptive' && this.overrideTimer <= 0) this._autoSelect();
    this.assignments.clear();
    if (!this.leader.alive) return;
    const hostiles = this.world.hostilesOf(this.leader.team);
    const drones = this.alive;
    if (!hostiles.length || !drones.length) return;
    const L = this.leader.position;
    const nearestToLeader = () => hostiles.reduce((a, b) => (a.position.distanceToSquared(L) < b.position.distanceToSquared(L) ? a : b));
    let threats = null, defenders = 0;
    for (const d of drones) {
      const b = d.belief;
      if (b.order === 'attack') {
        const f = b.focus && b.focus.alive ? b.focus : (this.focus && this.focus.alive && b.version === this.version ? this.focus : nearestToLeader());
        this.assignments.set(d, f);
      } else if (b.order === 'defend') {
        if (!threats) {
          threats = hostiles
            .filter((h) => h.position.distanceTo(L) < this.defendRadius || (h.controller && h.controller.target === this.leader))
            .sort((a, c) => a.position.distanceToSquared(L) - c.position.distanceToSquared(L));
        }
        if (threats.length) this.assignments.set(d, threats[defenders++ % threats.length]);
      }
    }
    if (this.order === 'attack' && this.focus && !this.focus.alive) this.focus = null;
  }

  status() {
    const alive = this.alive.length;
    return { alive, total: this.drones.length, order: this.order, label: ORDERS[this.order].label, formation: this.formation, engaged: this.assignments.size,
      autonomy: this.autonomy, override: this.overrideTimer, synced: this.synced, comms: this.net.mode, inflight: this.net.inflight.length };
  }
}
