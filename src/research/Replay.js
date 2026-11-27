// Deterministic replays. The simulation is a pure function of (seed, settings,
// per-tick pilot controls, discrete pilot actions), so recording those
// reproduces an engagement exactly — every AI decision, packet loss and
// locust included. A state hash taken at the end verifies determinism.
import { emptyControls } from '../entities/Ship.js';

export const REPLAY_VERSION = 1;

export class Recording {
  constructor(header) {
    this.version = REPLAY_VERSION;
    this.header = header;   // { seed, scenario, difficulty, wing, autonomy, comms, createdAt }
    this.controls = [];     // per tick: [pitch, yaw, roll, throttle, boost, fire, missile]
    this.actions = [];      // { tick, type }
    this.endTick = null;
    this.endHash = null;
  }
  static fromJSON(o) {
    const r = new Recording(o.header);
    Object.assign(r, o);
    return r;
  }
}

/** Wraps the live PlayerController and records what it outputs each tick. */
export class RecordingController {
  constructor(inner, rec) { this.inner = inner; this.rec = rec; }
  get throttle() { return this.inner.throttle; }
  set throttle(v) { this.inner.throttle = v; }
  get boostFuel() { return this.inner.boostFuel; }
  get boostMax() { return this.inner.boostMax; }
  update(ship, dt) {
    const c = this.inner.update(ship, dt);
    this.rec.controls.push([c.pitch, c.yaw, c.roll, c.throttle, c.boost ? 1 : 0, c.firePrimary ? 1 : 0, c.fireSecondary ? 1 : 0]);
    return c;
  }
}

/** Plays recorded controls back, one entry per tick. */
export class ReplayController {
  constructor(rec) { this.rec = rec; this.i = 0; this.c = emptyControls(); this.boostFuel = 100; this.boostMax = 100; this.throttle = 0; }
  update() {
    const r = this.rec.controls[this.i++];
    const c = this.c;
    if (!r) { c.pitch = c.yaw = c.roll = 0; c.boost = c.firePrimary = c.fireSecondary = false; return c; }
    [c.pitch, c.yaw, c.roll, c.throttle] = r;
    c.boost = !!r[4]; c.firePrimary = !!r[5]; c.fireSecondary = !!r[6];
    this.throttle = c.throttle;
    return c;
  }
}

/** Hash of the full simulation state that matters for determinism. */
export function stateHash(world) {
  let s = `${world.tick}|${world.rng.state}|`;
  for (const sh of world.ships) {
    const p = sh.position, q = sh.quaternion;
    s += `${sh.kind}:${sh.alive ? 1 : 0}:${p.x.toFixed(6)},${p.y.toFixed(6)},${p.z.toFixed(6)},${q.w.toFixed(6)},${sh.hull.toFixed(4)};`;
  }
  // FNV-1a 32-bit
  let h = 0x811c9dc5;
  for (let i = 0; i < s.length; i++) { h ^= s.charCodeAt(i); h = Math.imul(h, 0x01000193) >>> 0; }
  return h.toString(16).padStart(8, '0');
}
