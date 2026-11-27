// The simulation world: ships, obstacles, projectiles, events, seeded RNG.
// Systems needing rendering (scene) get it via world.scene.
import { Events } from './Events.js';
import { Rng } from './rng.js';
import { ProjectileSystem } from '../combat/Projectiles.js';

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

  addShip(ship) {
    this.ships.push(ship);
    this.scene.add(ship.object);
    this.events.emit('shipSpawned', { ship });
    return ship;
  }

  removeShip(ship) {
    const i = this.ships.indexOf(ship);
    if (i >= 0) this.ships.splice(i, 1);
    this.scene.remove(ship.object);
  }

  shipsOfTeam(team) { return this.ships.filter((s) => s.alive && s.team === team); }
  hostilesOf(team) { return this.ships.filter((s) => s.alive && s.team !== team); }

  step(dt) {
    this.time += dt;
    this.tick++;
    for (const s of this.ships) s.step(dt);
    this.projectiles.step(dt);
    this._collideObstacles(dt);
  }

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

  clearShips() {
    for (const s of [...this.ships]) this.removeShip(s);
    this.projectiles.clear();
  }
}
