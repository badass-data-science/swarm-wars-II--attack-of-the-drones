// Wave director: spawns escalating enemy waves, handles breaks and rearming.
import * as THREE from 'three';
import { CONFIG } from '../config.js';
import { Flock } from '../swarm/Flock.js';
const ORIGIN = new THREE.Vector3();

const _dir = new THREE.Vector3();
const _q = new THREE.Quaternion();
const _e = new THREE.Euler();

/** The combat scenario: waves of raiders, every third wave with a locust swarm, growing with the wave number. */
export class Waves {
  constructor(game, difficulty) {
    this.game = game;
    this.kind = 'combat';
    this.difficulty = difficulty;
    this.reset();
  }
  reset() { this.wave = 0; this.state = 'break'; this.timer = 3; this.pending = []; this.time = 0; }
  start() { this.reset(); const fw = this.game.run && this.game.run.firstWave; if (fw > 1) this.wave = fw - 1; }
  hudInfo() { return null; }
  /** Play area: warn beyond `radius` of `center`. */
  get area() { return { center: ORIGIN, radius: CONFIG.arenaRadius, label: 'combat area' }; }
  dispose() {}

  /** Spawn pending (staggered) locust groups, then run the break → wave → cleared cycle. */
  step(dt) {
    const g = this.game, w = g.world;
    if (!g.player || !g.player.alive) return;
    this.time += dt;
    while (this.pending.length && this.time >= this.pending[0].at) this.pending.shift().spawn();
    if (this.state === 'break') {
      this.timer -= dt;
      if (this.timer <= 0) this.spawnWave();
    } else if (w.hostilesOf('blue').length === 0 && !this.pending.length) {
      this.state = 'break';
      this.timer = CONFIG.waves.breakTime;
      g.onWaveCleared(this.wave);
      // Study trials that test one engagement end when it is cleared.
      if (g.run && g.run.endAfterWave && this.wave >= (g.run.firstWave || 1)) g.endRun('cleared');
    }
  }

  /** Spawn the next wave 1.8–2.6 km ahead of the player within a random cone (CONFIG.waves). */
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
      // Optional multi-axis swarm (run.swarm = {axes, stagger, mainShare, locusts}; same geometry as the Swarm Lab):
      // group k's centre is the swarm centre rotated about the player's vertical by k·360°/K and launches
      // k·stagger s late; locust i joins group i mod K, or a main group of mainShare·N with the rest spread.
      const sw = g.run && g.run.swarm;
      if (sw && sw.locusts) locusts = sw.locusts;
      const flock = new Flock(g.world);
      _e.set(rng.range(-0.3, 0.3), rng.range(-2.5, 2.5), 0, 'YXZ');
      _q.setFromEuler(_e).premultiply(g.player.quaternion);
      const sc = new THREE.Vector3(0, 0, -1).applyQuaternion(_q).multiplyScalar(rng.range(cfg.spawnMin, cfg.spawnMax)).add(g.player.position);
      const K = sw ? Math.max(1, Math.round(sw.axes || 1)) : 1;
      const nMain = sw && sw.mainShare > 0 && K > 1 ? Math.round(sw.mainShare * locusts) : 0;
      const rel0 = sc.clone().sub(g.player.position), up = new THREE.Vector3(0, 1, 0), p0 = g.player.position.clone();
      for (let i = 0; i < locusts; i++) {
        const k = nMain ? (i < nMain ? 0 : 1 + ((i - nMain) % (K - 1))) : i % K;
        const jitter = rng.unitVector(_dir).multiplyScalar(rng.range(10, 120));
        const pos = k === 0 ? jitter.add(sc) : rel0.clone().applyAxisAngle(up, k * 2 * Math.PI / K).add(jitter).add(p0);
        const at = k * ((sw && sw.stagger) || 0);
        if (at > 0) this.pending.push({ at: this.time + at, spawn: () => g.spawnLocust(flock, pos, i) });
        else g.spawnLocust(flock, pos, i);
      }
      this.pending.sort((a, b) => a.at - b.at);
    }
    g.onWaveStarted(this.wave, raiders, locusts);
  }
}
