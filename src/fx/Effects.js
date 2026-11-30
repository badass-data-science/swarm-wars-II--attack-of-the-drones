// Cosmetic effects: particles (explosions, sparks, engine trails), shield
// flashes, explosion lights and speed dust. Uses Math.random (not sim RNG).
import * as THREE from 'three';

const MAX_PARTICLES = 6000;

const particleVert = /* glsl */`
attribute vec4 aColor;
attribute float aSize;
varying vec4 vColor;
void main() {
  vColor = aColor;
  vec4 mv = modelViewMatrix * vec4(position, 1.0);
  gl_PointSize = aSize * (600.0 / max(1.0, -mv.z));
  gl_Position = projectionMatrix * mv;
}`;
const particleFrag = /* glsl */`
varying vec4 vColor;
void main() {
  vec2 d = gl_PointCoord - 0.5;
  float r = length(d) * 2.0;
  if (r > 1.0) discard;
  float a = (1.0 - r) * (1.0 - r);
  gl_FragColor = vec4(vColor.rgb * a * vColor.a, 1.0);
}`;

/**
 * Pooled particle system (a ring buffer of MAX_PARTICLES points drawn additively) plus pooled shield
 * bubbles and explosion lights. Purely cosmetic: never read by the simulation.
 */
export class Effects {
  constructor(scene) {
    this.scene = scene;
    const geo = new THREE.BufferGeometry();
    this.pos = new Float32Array(MAX_PARTICLES * 3);
    this.col = new Float32Array(MAX_PARTICLES * 4);
    this.size = new Float32Array(MAX_PARTICLES);
    this.vel = new Float32Array(MAX_PARTICLES * 3);
    this.life = new Float32Array(MAX_PARTICLES);
    this.maxLife = new Float32Array(MAX_PARTICLES);
    this.baseSize = new Float32Array(MAX_PARTICLES);
    this.growth = new Float32Array(MAX_PARTICLES);
    this.baseColor = new Float32Array(MAX_PARTICLES * 3);
    geo.setAttribute('position', new THREE.BufferAttribute(this.pos, 3).setUsage(THREE.DynamicDrawUsage));
    geo.setAttribute('aColor', new THREE.BufferAttribute(this.col, 4).setUsage(THREE.DynamicDrawUsage));
    geo.setAttribute('aSize', new THREE.BufferAttribute(this.size, 1).setUsage(THREE.DynamicDrawUsage));
    geo.boundingSphere = new THREE.Sphere(new THREE.Vector3(), 1e9);
    this.geo = geo;
    const mat = new THREE.ShaderMaterial({
      vertexShader: particleVert, fragmentShader: particleFrag,
      blending: THREE.AdditiveBlending, depthWrite: false, transparent: true,
    });
    this.points = new THREE.Points(geo, mat);
    this.points.frustumCulled = false;
    scene.add(this.points);
    this.cursor = 0;
    this.activeCount = 0;

    // Shield bubbles (pooled)
    this.shieldGeo = new THREE.SphereGeometry(1, 20, 14);
    this.shields = [];
    // Explosion lights (pooled)
    /** @type {{light: THREE.PointLight, t: number, scale?: number}[]} */
    this.lights = [];
    for (let i = 0; i < 4; i++) {
      const l = new THREE.PointLight(0xffaa66, 0, 400, 1.5);
      scene.add(l);
      this.lights.push({ light: l, t: 0 });
    }
    this._lightCursor = 0;
    this._tmp = new THREE.Vector3();
  }

  /** Spawn one particle at p with velocity v (m/s), color, size, lifetime (s) and size growth (per s). */
  emit(p, v, color, size, life, growth = 0) {
    const i = this.cursor;
    this.cursor = (this.cursor + 1) % MAX_PARTICLES;
    this.pos[i * 3] = p.x; this.pos[i * 3 + 1] = p.y; this.pos[i * 3 + 2] = p.z;
    this.vel[i * 3] = v.x; this.vel[i * 3 + 1] = v.y; this.vel[i * 3 + 2] = v.z;
    this.baseColor[i * 3] = color.r; this.baseColor[i * 3 + 1] = color.g; this.baseColor[i * 3 + 2] = color.b;
    this.life[i] = life; this.maxLife[i] = life;
    this.baseSize[i] = size; this.growth[i] = growth;
  }

  /** Fireball, debris sparks and a flash of light at `position`; scale grows all of them. */
  explosion(position, scale = 1) {
    const v = this._tmp;
    const c = new THREE.Color();
    for (let i = 0; i < 26; i++) { // fireball
      randDir(v).multiplyScalar(Math.random() * 25 * scale);
      c.setHSL(0.06 + Math.random() * 0.06, 1, 0.55 + Math.random() * 0.2);
      this.emit(position, v, c, (6 + Math.random() * 6) * scale, 0.6 + Math.random() * 0.6, 14 * scale);
    }
    for (let i = 0; i < 70; i++) { // sparks
      randDir(v).multiplyScalar((40 + Math.random() * 120) * scale);
      c.setHSL(0.1 + Math.random() * 0.05, 1, 0.7);
      this.emit(position, v, c, 1.2 * scale, 0.5 + Math.random() * 1.0);
    }
    for (let i = 0; i < 18; i++) { // smoke-ish debris
      randDir(v).multiplyScalar((10 + Math.random() * 30) * scale);
      c.setRGB(0.25, 0.2, 0.18);
      this.emit(position, v, c, (3 + Math.random() * 4) * scale, 1.5 + Math.random() * 1.5, 4 * scale);
    }
    c.setRGB(1, 0.95, 0.8);
    this.emit(position, v.set(0, 0, 0), c, 30 * scale, 0.25, 120 * scale); // flash
    const L = this.lights[this._lightCursor];
    this._lightCursor = (this._lightCursor + 1) % this.lights.length;
    L.light.position.copy(position); L.t = 1; L.scale = scale;
  }

  /** A burst of `count` short-lived sparks (e.g. a bolt hitting a hull). */
  sparks(position, color = 0xffcc88, count = 10) {
    const v = this._tmp, c = new THREE.Color(color);
    for (let i = 0; i < count; i++) {
      randDir(v).multiplyScalar(30 + Math.random() * 60);
      this.emit(position, v, c, 0.9, 0.25 + Math.random() * 0.3);
    }
    this.emit(position, v.set(0, 0, 0), c, 5, 0.12, 30);
  }

  /** Flak shell burst: dark smoke puff with a brief orange core. */
  flakBurst(position) {
    const v = this._tmp, c = new THREE.Color();
    c.setRGB(1, 0.7, 0.35); this.emit(position, v.set(0, 0, 0), c, 9, 0.12, 60);
    for (let i = 0; i < 10; i++) {
      randDir(v).multiplyScalar(8 + Math.random() * 10);
      c.setRGB(0.32, 0.3, 0.3);
      this.emit(position, v, c, 4 + Math.random() * 3, 0.8 + Math.random() * 0.6, 6);
    }
    for (let i = 0; i < 8; i++) { randDir(v).multiplyScalar(60 + Math.random() * 60); c.setRGB(1, 0.8, 0.5); this.emit(position, v, c, 0.8, 0.25); }
  }

  /** One engine-trail particle that stays where it was emitted. */
  trail(position, color, size = 1.4, life = 0.4) {
    this.emit(position, this._tmp.set(0, 0, 0), color, size, life, -size / life * 0.5);
  }

  /** Briefly show the shield bubble around a ship that was hit. */
  shieldFlash(ship, point) {
    let s = this.shields.find((x) => x.t <= 0);
    if (!s) {
      const mat = new THREE.MeshBasicMaterial({
        color: 0x66aaff, transparent: true, opacity: 0, blending: THREE.AdditiveBlending,
        depthWrite: false, toneMapped: false, wireframe: true,
      });
      s = { mesh: new THREE.Mesh(this.shieldGeo, mat), t: 0, ship: null };
      this.scene.add(s.mesh);
      this.shields.push(s);
    }
    s.ship = ship; s.t = 1;
    s.mesh.scale.setScalar(ship.radius * 1.25);
    s.mesh.visible = true;
  }

  /** Advance particles (drift with drag, grow, fade), shield bubbles and lights by dt s. */
  step(dt) {
    let active = 0;
    for (let i = 0; i < MAX_PARTICLES; i++) {
      if (this.life[i] <= 0) { this.col[i * 4 + 3] = 0; this.size[i] = 0; continue; }
      active++;
      this.life[i] -= dt;
      const k = Math.max(0, this.life[i] / this.maxLife[i]);
      const j = i * 3;
      this.pos[j] += this.vel[j] * dt; this.pos[j + 1] += this.vel[j + 1] * dt; this.pos[j + 2] += this.vel[j + 2] * dt;
      const drag = Math.exp(-1.2 * dt);
      this.vel[j] *= drag; this.vel[j + 1] *= drag; this.vel[j + 2] *= drag;
      this.baseSize[i] = Math.max(0, this.baseSize[i] + this.growth[i] * dt);
      this.size[i] = this.baseSize[i];
      this.col[i * 4] = this.baseColor[j]; this.col[i * 4 + 1] = this.baseColor[j + 1]; this.col[i * 4 + 2] = this.baseColor[j + 2];
      this.col[i * 4 + 3] = k;
    }
    this.activeCount = active;
    this.geo.attributes.position.needsUpdate = true;
    this.geo.attributes.aColor.needsUpdate = true;
    this.geo.attributes.aSize.needsUpdate = true;

    for (const s of this.shields) {
      if (s.t <= 0) continue;
      s.t -= dt * 3;
      s.mesh.material.opacity = Math.max(0, s.t) * 0.6;
      if (s.ship) s.mesh.position.copy(s.ship.position);
      if (s.t <= 0) s.mesh.visible = false;
    }
    for (const L of this.lights) {
      if (L.t <= 0) { L.light.intensity = 0; continue; }
      L.t -= dt * 2.5;
      L.light.intensity = Math.max(0, L.t) * 40000 * (L.scale || 1);
    }
  }

  /** Remove all particles and bubbles (new scenario). */
  clear() {
    this.life.fill(0);
    for (const s of this.shields) { s.t = 0; s.mesh.visible = false; }
  }
}

/** Set v to a uniformly random unit vector and return it. */
function randDir(v) {
  const z = Math.random() * 2 - 1, a = Math.random() * Math.PI * 2, r = Math.sqrt(1 - z * z);
  return v.set(r * Math.cos(a), r * Math.sin(a), z);
}

/** Streaking dust around the camera to convey speed. */
export class SpaceDust {
  constructor(scene, count = 500, extent = 160) {
    this.count = count; this.extent = extent;
    this.points = new Float32Array(count * 3);
    for (let i = 0; i < count * 3; i++) this.points[i] = (Math.random() - 0.5) * 2 * extent;
    this.line = new Float32Array(count * 6);
    const geo = new THREE.BufferGeometry();
    geo.setAttribute('position', new THREE.BufferAttribute(this.line, 3).setUsage(THREE.DynamicDrawUsage));
    geo.boundingSphere = new THREE.Sphere(new THREE.Vector3(), 1e9);
    this.geo = geo;
    this.mesh = new THREE.LineSegments(geo, new THREE.LineBasicMaterial({ color: 0x8899aa, transparent: true, opacity: 0.5, depthWrite: false }));
    this.mesh.frustumCulled = false;
    scene.add(this.mesh);
  }
  update(cameraPos, velocity) {
    const e = this.extent, P = this.points, L = this.line;
    const sx = velocity.x * 0.04, sy = velocity.y * 0.04, sz = velocity.z * 0.04;
    for (let i = 0; i < this.count; i++) {
      const j = i * 3;
      for (let a = 0; a < 3; a++) {
        const c = a === 0 ? cameraPos.x : a === 1 ? cameraPos.y : cameraPos.z;
        const d = P[j + a] - c;
        if (d > e || d < -e) P[j + a] = c + (((d + e) % (2 * e)) + 2 * e) % (2 * e) - e;
      }
      L[i * 6] = P[j]; L[i * 6 + 1] = P[j + 1]; L[i * 6 + 2] = P[j + 2];
      L[i * 6 + 3] = P[j] - sx - 0.05; L[i * 6 + 4] = P[j + 1] - sy; L[i * 6 + 5] = P[j + 2] - sz;
    }
    this.geo.attributes.position.needsUpdate = true;
  }
}
