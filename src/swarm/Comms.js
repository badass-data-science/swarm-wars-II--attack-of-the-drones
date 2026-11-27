// Command-and-control (C2) radio model for the drone wing.
//
// Orders are versioned messages. The leader (operator) transmits; each
// transmission to a node within `range` is delivered after `latency` seconds
// unless lost (probability `loss`, drawn from the sim RNG, so deterministic).
// With `relay`, a node that adopts a newer version rebroadcasts it once
// (multi-hop mesh flooding). The leader re-transmits its current order every
// `heartbeat` seconds so lost messages are eventually repaired.
export const COMMS_MODES = {
  ideal: { label: 'Ideal', range: Infinity, latency: 0, loss: 0, relay: false, heartbeat: 2 },
  degraded: { label: 'Degraded', range: 1200, latency: 0.6, loss: 0.15, relay: true, heartbeat: 2 },
  contested: { label: 'Contested (jammed)', range: 700, latency: 1.0, loss: 0.35, relay: true, heartbeat: 2 },
};

export class CommsNet {
  constructor(world, mode = 'ideal') {
    this.world = world;
    this.rng = world.stream('comms'); // own stream: loss draws don't perturb the rest of the sim
    this.setMode(mode);
    this.inflight = []; // {to, at, msg}
    this.sent = 0; this.lost = 0; this.delivered = 0;
    this._hb = 0;
  }

  setMode(mode) { this.mode = mode; this.p = { ...(COMMS_MODES[mode] || COMMS_MODES.ideal) }; }
  /** Override individual parameters (range, latency, loss, relay, heartbeat). */
  configure(over) { Object.assign(this.p, over); if (over && Object.keys(over).length) this.mode = 'custom'; }

  inRange(a, b) { return this.p.range === Infinity || a.position.distanceToSquared(b.position) <= this.p.range * this.p.range; }

  /** Transmit `msg` from node `from` to all `nodes` in range. */
  broadcast(from, nodes, msg) {
    for (const n of nodes) {
      if (n === from || !n.alive || !this.inRange(from, n)) continue;
      this.sent++;
      if (this.p.loss > 0 && this.rng.next() < this.p.loss) { this.lost++; continue; }
      if (this.p.latency === 0) this._deliver(n, msg, nodes);
      else this.inflight.push({ to: n, at: this.world.time + this.p.latency, msg });
    }
  }

  _deliver(node, msg, nodes) {
    this.delivered++;
    if (msg.version <= node.belief.version) return;
    node.belief = msg;
    if (this.p.relay) this.broadcast(node, nodes, msg);
  }

  step(dt, leader, nodes, currentMsg) {
    const t = this.world.time;
    if (this.inflight.length) {
      const due = this.inflight.filter((m) => m.at <= t);
      this.inflight = this.inflight.filter((m) => m.at > t);
      for (const m of due) if (m.to.alive) this._deliver(m.to, m.msg, nodes);
    }
    this._hb -= dt;
    if (this._hb <= 0) { this._hb = this.p.heartbeat; this.broadcast(leader, nodes, currentMsg); }
  }
}
