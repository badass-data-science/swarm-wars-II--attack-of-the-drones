// Wave director: spawns escalating enemy waves, handles breaks and rearming.
import * as THREE from 'three';
import { CONFIG } from '../config.js';
import { Flock } from '../swarm/Flock.js';
const ORIGIN = new THREE.Vector3();

const _dir = new THREE.Vector3();
const _q = new THREE.Quaternion();
const _e = new THREE.Euler();

export class Waves {
  constructor(game, difficulty) {
    this.game = game;
    this.kind = 'combat';
    this.difficulty = difficulty;
    this.reset();
  }
  reset() { this.wave = 0; this.state = 'break'; this.timer = 3; }
  start() { this.reset(); const fw = this.game.run && this.game.run.firstWave; if (fw > 1) this.wave = fw - 1; }
  hudInfo() { return null; }
  /** Play area: warn beyond `radius` of `center`. */
  get area() { return { center: ORIGIN, radius: CONFIG.arenaRadius, label: 'combat area' }; }
  dispose() {}

  step(dt) {
    const g = this.game, w = g.world;
    if (!g.player || !g.player.alive) return;
    if (this.state === 'break') {
      this.timer -= dt;
      if (this.timer <= 0) this.spawnWave();
    } else if (w.hostilesOf('blue').length === 0) {
      this.state = 'break';
      this.timer = CONFIG.waves.breakTime;
      g.onWaveCleared(this.wave);
    }
  }

  spawnWave() {
    const g = this.game, rng = g.world.rng, cfg = CONFIG.waves;
    this.wave++;
    this.state = 'fighting';
    const d = this.difficulty;
    const n = Math.min(d.max, d.first + d.perWave * (this.wave - 1));
    const skill = Math.min(d.skillCap, 0.3 + 0.07 * this.wave + (d.skillBonus || 0));
    // Spawn as a group in a sector roughly ahead of the player.
    _e.set(rng.range(-0.4, 0.4), rng.range(-1.2, 1.2), 0, 'YXZ');
    _q.setFromEuler(_e).premultiply(g.player.quaternion);
    const center = new THREE.Vector3(0, 0, -1).applyQuaternion(_q).multiplyScalar(rng.range(cfg.spawnMin, cfg.spawnMax)).add(g.player.position);
    const swarmWave = this.wave % 3 === 0;
    const raiders = swarmWave ? Math.max(1, Math.floor(n / 2)) : n;
    for (let i = 0; i < raiders; i++) {
      const pos = rng.unitVector(_dir).multiplyScalar(rng.range(60, 350)).add(center);
      g.spawnEnemy(pos, skill, this.wave, i);
    }
    let locusts = 0;
    if (swarmWave) {
      // Every 3rd wave: a locust swarm from a different bearing.
      locusts = Math.min(36, Math.round((8 + 4 * this.wave) * (d.enemyDamage < 1 ? 0.5 : 1)));
      const flock = new Flock(g.world);
      _e.set(rng.range(-0.3, 0.3), rng.range(-2.5, 2.5), 0, 'YXZ');
      _q.setFromEuler(_e).premultiply(g.player.quaternion);
      const sc = new THREE.Vector3(0, 0, -1).applyQuaternion(_q).multiplyScalar(rng.range(cfg.spawnMin, cfg.spawnMax)).add(g.player.position);
      for (let i = 0; i < locusts; i++) g.spawnLocust(flock, rng.unitVector(_dir).multiplyScalar(rng.range(10, 120)).add(sc), i);
    }
    g.onWaveStarted(this.wave, raiders, locusts);
  }
}
