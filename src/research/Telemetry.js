// Records simulation state and events for offline analysis (swarm research).
// Snapshots at a fixed tick interval + every event, exportable as JSON.
import { BUTTON_ACTIONS } from '../input/bindings.js';
import { orderParameters } from '../swarm/metrics.js';

export class Telemetry {
  constructor(world, { everyTicks = 6, maxSnapshots = 36000 } = {}) {
    this.world = world;
    this.everyTicks = everyTicks; // 60 Hz / 6 = 10 Hz snapshots
    this.maxSnapshots = maxSnapshots;
    this.enabled = true;
    this.reset({});
    world.events.on('*', (type, p) => this._onEvent(type, p));
  }

  reset(meta) {
    this.meta = { createdAt: new Date().toISOString(), seed: this.world.rng.initialSeed, simHz: 60, ...meta };
    this.snapshots = [];
    this.events = [];
  }

  _onEvent(type, p) {
    if (!this.enabled) return;
    if (type === 'missileTrail' || type === 'laserFired') return; // too chatty
    const e = { t: +this.world.time.toFixed(3), tick: this.world.tick, type };
    if (p && p.ship) e.ship = p.ship.id;
    if (p && p.source) e.source = p.source.id;
    if (p && p.target) e.target = p.target.id;
    if (p && p.amount !== undefined) e.amount = +p.amount.toFixed(2);
    if (p && p.command) { e.command = p.command; e.formation = p.formation; }
    if (p && p.how) e.how = p.how;
    if (p && p.latency !== undefined && p.latency !== null) e.latency = +p.latency.toFixed(3);
    if (p && p.mode) e.mode = p.mode;
    if (p && p.a && p.b) { e.a = p.a.id; e.b = p.b.id; }
    if (p && typeof p.speed === 'number') e.speed = +p.speed.toFixed(1);
    if (p && typeof p.distance === 'number') e.distance = +p.distance.toFixed(1);
    this.events.push(e);
  }

  sample() {
    const w = this.world;
    if (!this.enabled || w.tick % this.everyTicks !== 0) return;
    if (this.snapshots.length >= this.maxSnapshots) return;
    const r = (v) => Math.round(v * 100) / 100;
    // Order parameters of the living ships of one kind: polarization P, milling M, dispersion R, NND.
    const op = (kind) => {
      const o = orderParameters(w.ships.filter((s) => s.alive && s.kind === kind));
      return o ? { n: o.n, P: r(o.polarization), M: r(o.milling), R: r(o.dispersion), nnd: r(o.nnd) } : null;
    };
    this.snapshots.push({
      t: +w.time.toFixed(3), tick: w.tick,
      swarm: { drones: op('drone'), locusts: op('locust') },
      ships: w.ships.filter((s) => s.alive).map((s) => ({
        id: s.id, team: s.team, kind: s.kind,
        p: [r(s.position.x), r(s.position.y), r(s.position.z)],
        v: [r(s.velocity.x), r(s.velocity.y), r(s.velocity.z)],
        q: [r(s.quaternion.x * 100) / 100, r(s.quaternion.y * 100) / 100, r(s.quaternion.z * 100) / 100, r(s.quaternion.w * 100) / 100],
        hull: r(s.hull), shield: r(s.shield),
        c: [r(s.controls.pitch), r(s.controls.yaw), r(s.controls.roll), r(s.controls.throttle), s.controls.firePrimary ? 1 : 0],
        state: s.controller && (s.controller.mode === 'formation' ? 'formation' : s.controller.state),
        g: r(s.flight.gLoad), strain: s.pilot ? r(s.pilot.strain) : undefined,
      })),
    });
  }

  toJSON() {
    return { meta: this.meta, actions: BUTTON_ACTIONS.map((a) => a.id), snapshots: this.snapshots, events: this.events };
  }

  download() {
    const blob = new Blob([JSON.stringify(this.toJSON())], { type: 'application/json' });
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = `starfighter-telemetry-${Date.now()}.json`;
    document.body.appendChild(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  }
}
