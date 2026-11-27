// Player target selection and missile lock-on.
import { angleTo } from '../ai/steering.js';

export class Targeting {
  constructor(cfg) {
    this.cfg = cfg;
    this.target = null;
    this.lock = 0;       // 0..1 progress
    this.locked = false;
  }

  candidates(world, ship) {
    return world.hostilesOf(ship.team).sort((a, b) => a.distanceTo(ship) - b.distanceTo(ship));
  }

  nearestToCrosshair(world, ship) {
    let best = null, bestScore = Infinity;
    for (const s of world.hostilesOf(ship.team)) {
      const ang = angleTo(ship, s.position);
      const score = ang + ship.distanceTo(s) / 20000;
      if (score < bestScore) { bestScore = score; best = s; }
    }
    this.setTarget(best);
  }

  cycle(world, ship) {
    const list = this.candidates(world, ship);
    if (!list.length) { this.setTarget(null); return; }
    const i = list.indexOf(this.target);
    this.setTarget(list[(i + 1) % list.length]);
  }

  setTarget(t) {
    if (t !== this.target) { this.target = t; this.lock = 0; this.locked = false; }
  }

  step(world, ship, dt) {
    if (this.target && !this.target.alive) {
      this.setTarget(null);
      // Auto-select the next hostile closest to the nose.
      if (world.hostilesOf(ship.team).length) this.nearestToCrosshair(world, ship);
    }
    const t = this.target;
    const wasLocked = this.locked;
    if (t) {
      const inCone = angleTo(ship, t.position) < this.cfg.lockCone && ship.distanceTo(t) < this.cfg.lockRange;
      if (inCone) this.lock = Math.min(1, this.lock + dt / this.cfg.lockTime);
      else this.lock = Math.max(0, this.lock - dt * 1.5);
    } else this.lock = 0;
    this.locked = this.lock >= 1;
    if (this.locked && !wasLocked) world.events.emit('missileLocked', { ship, target: t });
    return this.locked ? t : null;
  }
}
