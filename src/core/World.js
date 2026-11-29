// The simulation world: ships, obstacles, projectiles, events, seeded RNG.
// Systems needing rendering (scene) get it via world.scene.
import { Events } from './Events.js';
import { Rng } from './rng.js';
import { ProjectileSystem } from '../combat/Projectiles.js';
import { CONFIG } from '../config.js';

/**
 * The simulated world: ships, obstacles, projectiles, the event bus and the seeded random numbers (world.rng
 * for scenario draws, world.stream(key) for per-agent streams). step(dt) is one simulation tick.
 */
export class World {
  constructor(scene, seed = 1) {
    this.scene = scene;
    this.events = new Events();
    this.rng = new Rng(seed);
    this.ships = [];
    this.obstacles = []; // { position: Vector3, radius, mesh }
    this.time = 0;
    this.tick = 0;
    this.projectiles = new ProjectileSystem(this);
    this.shipCollisions = CONFIG.collisions.ships; // ship–ship contact (locusts excluded: they detonate)
  }

  /**
   * Independent, keyed RNG stream (common random numbers): each subsystem or
   * agent draws from its own stream, so changing one factor (e.g. packet
   * loss) does not perturb the random sequence seen by everything else.
   */
  stream(key) {
    let h = 0x811c9dc5 ^ this.rng.initialSeed;
    for (let i = 0; i < key.length; i++) { h ^= key.charCodeAt(i); h = Math.imul(h, 0x01000193) >>> 0; }
    return new Rng(h);
  }

  /** Add a ship (and its 3D object) and emit shipSpawned. */
  addShip(ship) {
    this.ships.push(ship);
    this.scene.add(ship.object);
    this.events.emit('shipSpawned', { ship });
    return ship;
  }

  /** Remove a ship and its 3D object. */
  removeShip(ship) {
    const i = this.ships.indexOf(ship);
    if (i >= 0) this.ships.splice(i, 1);
    this.scene.remove(ship.object);
  }

  /** Living ships of a team / of every other team. */
  shipsOfTeam(team) { return this.ships.filter((s) => s.alive && s.team === team); }
  hostilesOf(team) { return this.ships.filter((s) => s.alive && s.team !== team); }

  /** One tick: every ship, then projectiles, then ship–obstacle and (if enabled) ship–ship collisions. */
  step(dt) {
    this.time += dt;
    this.tick++;
    for (const s of this.ships) s.step(dt);
    this.projectiles.step(dt);
    this._collideObstacles(dt);
    if (this.shipCollisions) this._collideShips();
  }

  /**
   * Ship–ship contact between spheres. Overlap is removed in proportion to the
   * other ship's mass; the normal relative velocity gets a perfectly inelastic
   * impulse (momentum conserved); each ship takes damage linear in the closing
   * speed above a threshold, the same law as obstacle hits. Locusts are skipped
   * (they detonate by proximity in Flock).
   */
  _collideShips() {
    const S = this.ships, C = CONFIG.collisions;
    for (let i = 0; i < S.length; i++) {
      const a = S[i];
      if (!a.alive || a.kind === 'locust') continue;
      for (let j = i + 1; j < S.length; j++) {
        const b = S[j];
        if (!b.alive || b.kind === 'locust') continue;
        const dx = a.position.x - b.position.x, dy = a.position.y - b.position.y, dz = a.position.z - b.position.z;
        const minD = a.radius + b.radius, d2 = dx * dx + dy * dy + dz * dz;
        if (d2 >= minD * minD) continue;
        const d = Math.sqrt(d2) || 1e-6, nx = dx / d, ny = dy / d, nz = dz / d;
        const ma = a.flight.p.mass, mb = b.flight.p.mass, wa = mb / (ma + mb), wb = ma / (ma + mb);
        const pen = minD - d;
        a.position.x += nx * pen * wa; a.position.y += ny * pen * wa; a.position.z += nz * pen * wa;
        b.position.x -= nx * pen * wb; b.position.y -= ny * pen * wb; b.position.z -= nz * pen * wb;
        const vn = (a.velocity.x - b.velocity.x) * nx + (a.velocity.y - b.velocity.y) * ny + (a.velocity.z - b.velocity.z) * nz;
        if (vn >= 0) continue; // already separating
        // Inelastic: remove the normal relative velocity, split by mass.
        a.velocity.x -= vn * nx * wa; a.velocity.y -= vn * ny * wa; a.velocity.z -= vn * nz * wa;
        b.velocity.x += vn * nx * wb; b.velocity.y += vn * ny * wb; b.velocity.z += vn * nz * wb;
        const speed = -vn, dmg = Math.max(0, speed - C.threshold) * C.damagePerMps;
        this.events.emit('shipsCollided', { a, b, speed });
        if (dmg > 0) { a.applyDamage(dmg, b, a.position); if (b.alive) b.applyDamage(dmg, a, b.position); }
      }
    }
  }

  /**
   * Asteroid contact: push the ship out to the surface, bounce it (normal velocity reversed at 0.6
   * restitution, then speed halved) and damage it 0.6 per m/s of impact speed above 15 m/s.
   */
  _collideObstacles() {
    for (const s of this.ships) {
      if (!s.alive) continue;
      for (const o of this.obstacles) {
        const dx = s.position.x - o.position.x, dy = s.position.y - o.position.y, dz = s.position.z - o.position.z;
        const minD = o.radius + s.radius;
        const d2 = dx * dx + dy * dy + dz * dz;
        if (d2 >= minD * minD) continue;
        const d = Math.sqrt(d2) || 1;
        const nx = dx / d, ny = dy / d, nz = dz / d;
        s.position.set(o.position.x + nx * minD, o.position.y + ny * minD, o.position.z + nz * minD);
        const v = s.velocity;
        const vn = v.x * nx + v.y * ny + v.z * nz;
        if (vn < 0) {
          v.x -= 1.6 * vn * nx; v.y -= 1.6 * vn * ny; v.z -= 1.6 * vn * nz;
          v.multiplyScalar(0.5);
          const dmg = Math.max(0, -vn - 15) * 0.6;
          this.events.emit('shipCollided', { ship: s, obstacle: o, speed: -vn });
          if (dmg > 0) s.applyDamage(dmg, null, s.position);
        }
      }
    }
  }

  /** Remove every ship and projectile (new scenario). */
  clearShips() {
    for (const s of [...this.ships]) this.removeShip(s);
    this.projectiles.clear();
  }
}
