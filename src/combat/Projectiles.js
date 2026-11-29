// Pooled laser bolts and homing missiles with swept-sphere collision.
import * as THREE from 'three';
import { segmentSphere } from '../core/math.js';
import { CONFIG } from '../config.js';
import { pnAccel } from './guidance.js';

const _acc = new THREE.Vector3();

const MAX_BOLTS = 400;
const _prev = new THREE.Vector3();
const _hit = new THREE.Vector3();
const _z = new THREE.Vector3(0, 0, 1);
const _dir = new THREE.Vector3();
const _desired = new THREE.Vector3();
const _q = new THREE.Quaternion();

/**
 * All projectiles in flight: a fixed pool of MAX_BOLTS laser bolts (reused round-robin), homing missiles and
 * flak shells. step(dt) moves each one and tests it against ships and obstacles with a swept sphere (the
 * segment travelled this tick against each target's radius), so fast bolts cannot tunnel through targets.
 */
export class ProjectileSystem {
  constructor(world) {
    this.world = world;
    this.bolts = [];
    this.missiles = [];
    this.flak = [];
    const coreGeo = new THREE.BoxGeometry(0.22, 0.22, 7);
    const glowGeo = new THREE.BoxGeometry(0.9, 0.9, 9);
    this.materials = new Map();
    this.coreGeo = coreGeo; this.glowGeo = glowGeo;
    for (let i = 0; i < MAX_BOLTS; i++) {
      const g = new THREE.Group();
      const core = new THREE.Mesh(coreGeo, this._mat(0xffffff, 1));
      const glow = new THREE.Mesh(glowGeo, this._mat(0xffffff, 0.35));
      g.add(core, glow);
      g.visible = false;
      world.scene.add(g);
      this.bolts.push({ mesh: g, core, glow, active: false, pos: g.position, vel: new THREE.Vector3(), life: 0, owner: null, team: '', damage: 0 });
    }
    this._boltCursor = 0;
    this.missileGeo = new THREE.CylinderGeometry(0.25, 0.35, 2.6, 6).rotateX(-Math.PI / 2);
    this.missileMat = new THREE.MeshStandardMaterial({ color: 0xcccccc, metalness: 0.6, roughness: 0.4 });
    this.missileGlowMat = new THREE.MeshBasicMaterial({ color: 0xffaa55, toneMapped: false });
  }

  /** Shared additive material per (color, opacity), created on first use. */
  _mat(color, opacity) {
    const key = `${color}-${opacity}`;
    if (!this.materials.has(key)) {
      this.materials.set(key, new THREE.MeshBasicMaterial({
        color, transparent: opacity < 1, opacity, blending: THREE.AdditiveBlending,
        depthWrite: false, toneMapped: false,
      }));
    }
    return this.materials.get(key);
  }

  /** Fire a laser bolt: takes the next free pool slot (silently dropped if all 400 are in flight). */
  spawnBolt({ position, velocity, owner, team, damage, life, color }) {
    let b = null;
    for (let i = 0; i < MAX_BOLTS; i++) {
      const c = this.bolts[(this._boltCursor + i) % MAX_BOLTS];
      if (!c.active) { b = c; this._boltCursor = (this._boltCursor + i + 1) % MAX_BOLTS; break; }
    }
    if (!b) return;
    b.active = true; b.mesh.visible = true;
    b.pos.copy(position); b.vel.copy(velocity);
    b.life = life; b.owner = owner; b.team = team; b.damage = damage;
    b.glow.material = this._mat(color, 0.45);
    b.core.material = this._mat(new THREE.Color(color).lerp(new THREE.Color(0xffffff), 0.6).getHex(), 1);
    b.mesh.quaternion.setFromUnitVectors(_z, _dir.copy(velocity).normalize());
  }

  /** Fire a flak shell; it bursts within `fuse` m of a hostile or when its `life` (s) runs out. */
  spawnFlak({ position, velocity, owner, team, life, fuse, blast, damage }) {
    this.flak.push({ pos: position.clone(), vel: velocity.clone(), owner, team, life, fuse, blast, damage });
  }

  /** Flak burst: damage to every hostile within `blast` m of its surface, falling linearly to 0 at the edge. */
  _detonateFlak(f) {
    const world = this.world;
    for (const s of world.ships) {
      if (!s.alive || s.team === f.team) continue;
      const d = s.position.distanceTo(f.pos) - s.radius;
      if (d < f.blast) s.applyDamage(f.damage * (1 - Math.max(0, d) / f.blast), f.owner, f.pos);
    }
    world.events.emit('flakBurst', { position: f.pos.clone(), owner: f.owner });
  }

  /** Launch a homing missile at `target`: ejected below and ahead of the owner with the owner's velocity. */
  spawnMissile({ position, owner, team, target }) {
    const g = new THREE.Group();
    g.add(new THREE.Mesh(this.missileGeo, this.missileMat));
    const glow = new THREE.Mesh(new THREE.SphereGeometry(0.5, 6, 6), this.missileGlowMat);
    glow.position.z = 1.5; g.add(glow);
    g.position.copy(position);
    g.quaternion.copy(owner.quaternion);
    this.world.scene.add(g);
    const vel = owner.velocity.clone().add(new THREE.Vector3(0, -8, -40).applyQuaternion(owner.quaternion));
    this.missiles.push({ mesh: g, pos: g.position, vel, owner, team, target, life: CONFIG.missile.life, trail: 0 });
  }

  /**
   * Advance all projectiles by dt s. Bolts: fly straight, hit the first ship (then obstacle) their path crosses.
   * Flak: proximity fuse against hostiles, else the time fuse. Missiles: proportional navigation plus a small
   * pursuit bias, lateral acceleration limited to turnRate·speed, proximity fuse `CONFIG.missile.fuse`.
   */
  step(dt) {
    const world = this.world;
    for (const b of this.bolts) {
      if (!b.active) continue;
      b.life -= dt;
      if (b.life <= 0) { this._kill(b); continue; }
      _prev.copy(b.pos);
      b.pos.addScaledVector(b.vel, dt);
      let hit = false;
      for (const s of world.ships) {
        if (!s.alive || s.team === b.team) continue;
        const t = segmentSphere(_prev, b.pos, s.position, s.radius);
        if (t >= 0) {
          _hit.copy(_prev).lerp(b.pos, t);
          s.applyDamage(b.damage, b.owner, _hit);
          world.events.emit('boltHit', { bolt: b, ship: s, point: _hit, shieldHit: s.shield > 0 });
          hit = true; break;
        }
      }
      if (!hit) {
        for (const o of world.obstacles) {
          const t = segmentSphere(_prev, b.pos, o.position, o.radius);
          if (t >= 0) {
            _hit.copy(_prev).lerp(b.pos, t);
            world.events.emit('boltHitObstacle', { bolt: b, obstacle: o, point: _hit });
            hit = true; break;
          }
        }
      }
      if (hit) this._kill(b);
    }

    // Flak shells: proximity fuse against any hostile, else time fuse.
    for (let i = this.flak.length - 1; i >= 0; i--) {
      const f = this.flak[i];
      _prev.copy(f.pos);
      f.pos.addScaledVector(f.vel, dt);
      f.life -= dt;
      let boom = f.life <= 0;
      if (!boom) {
        for (const s of world.ships) {
          if (!s.alive || s.team === f.team) continue;
          if (segmentSphere(_prev, f.pos, s.position, s.radius + f.fuse) >= 0) { boom = true; break; }
        }
      }
      if (boom) { this._detonateFlak(f); this.flak.splice(i, 1); }
    }

    const m = CONFIG.missile;
    for (let i = this.missiles.length - 1; i >= 0; i--) {
      const ms = this.missiles[i];
      ms.life -= dt;
      const tgt = ms.target && ms.target.alive ? ms.target : null;
      // Proportional navigation with a lateral-acceleration limit (turnRate·speed).
      const speed = Math.min(m.speed + ms.owner.flight.p.maxSpeed, ms.vel.length() + m.accel * dt);
      if (tgt) {
        pnAccel(_acc, ms.pos, ms.vel, tgt.position, tgt.velocity, m.navGain);
        // Small pursuit bias helps at launch when closing speed is still low.
        _desired.copy(tgt.position).sub(ms.pos).normalize().multiplyScalar(m.pursuitBias * speed);
        _acc.add(_desired.sub(_dir.copy(ms.vel).normalize().multiplyScalar(_dir.dot(_desired))));
        const aMax = m.turnRate * speed;
        if (_acc.lengthSq() > aMax * aMax) _acc.setLength(aMax);
        ms.vel.addScaledVector(_acc, dt);
      }
      _dir.copy(ms.vel).normalize();
      ms.vel.copy(_dir).multiplyScalar(speed);
      _prev.copy(ms.pos);
      ms.pos.addScaledVector(ms.vel, dt);
      _q.setFromUnitVectors(_z, _dir);
      ms.mesh.quaternion.copy(_q).multiply(new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(0, 1, 0), Math.PI));
      ms.trail += dt;
      if (ms.trail > 0.016) { ms.trail = 0; world.events.emit('missileTrail', { position: ms.pos }); }

      let detonate = ms.life <= 0;
      let victim = null;
      for (const s of world.ships) {
        if (!s.alive || s.team === ms.team) continue;
        if (segmentSphere(_prev, ms.pos, s.position, s.radius + m.fuse) >= 0) { detonate = true; victim = s; break; }
      }
      if (!detonate) {
        for (const o of world.obstacles) {
          if (segmentSphere(_prev, ms.pos, o.position, o.radius) >= 0) { detonate = true; break; }
        }
      }
      if (detonate) {
        if (victim) victim.applyDamage(m.damage, ms.owner, ms.pos);
        world.events.emit('missileDetonated', { position: ms.pos.clone(), victim });
        world.scene.remove(ms.mesh);
        this.missiles.splice(i, 1);
      }
    }
  }

  /** Return a bolt to the pool. */
  _kill(b) { b.active = false; b.mesh.visible = false; }

  /** Remove every projectile (new scenario). */
  clear() {
    this._boltCursor = 0; // pool order affects collision order → reset for determinism
    for (const b of this.bolts) this._kill(b);
    for (const ms of this.missiles) this.world.scene.remove(ms.mesh);
    this.missiles.length = 0;
    this.flak.length = 0;
  }

  /** Missiles currently homing on `ship` (for warnings). */
  incomingFor(ship) { return this.missiles.filter((m) => m.target === ship); }
}
