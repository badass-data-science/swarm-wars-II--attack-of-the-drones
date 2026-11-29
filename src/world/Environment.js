// Backdrop and static geometry: nebula sky, stars, sun, planet, asteroid field.
import * as THREE from 'three';

export const SUN_DIR = new THREE.Vector3(0.55, 0.35, -0.75).normalize();

const skyVert = /* glsl */`
varying vec3 vDir;
void main() {
  vDir = normalize(position);
  vec4 p = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
  gl_Position = p.xyww; // push to far plane
}`;
const skyFrag = /* glsl */`
varying vec3 vDir;
uniform vec3 uSun;
float hash(vec3 p) { p = fract(p * 0.3183099 + 0.1); p *= 17.0; return fract(p.x * p.y * p.z * (p.x + p.y + p.z)); }
float noise(vec3 x) {
  vec3 i = floor(x); vec3 f = fract(x); f = f * f * (3.0 - 2.0 * f);
  return mix(mix(mix(hash(i), hash(i + vec3(1,0,0)), f.x), mix(hash(i + vec3(0,1,0)), hash(i + vec3(1,1,0)), f.x), f.y),
             mix(mix(hash(i + vec3(0,0,1)), hash(i + vec3(1,0,1)), f.x), mix(hash(i + vec3(0,1,1)), hash(i + vec3(1,1,1)), f.x), f.y), f.z);
}
float fbm(vec3 p) { float v = 0.0, a = 0.5; for (int i = 0; i < 5; i++) { v += a * noise(p); p *= 2.03; a *= 0.5; } return v; }
void main() {
  vec3 d = normalize(vDir);
  float n = fbm(d * 2.5 + vec3(3.1, 1.7, 0.4));
  float n2 = fbm(d * 5.0 - vec3(1.3));
  float band = exp(-pow(d.y * 2.2 + 0.3 * sin(d.x * 3.0), 2.0));
  vec3 col = vec3(0.004, 0.006, 0.014);
  col += vec3(0.20, 0.06, 0.28) * pow(n, 3.0) * band * 1.4;
  col += vec3(0.03, 0.16, 0.22) * pow(n2, 4.0) * 1.2;
  float s = max(dot(d, uSun), 0.0);
  col += vec3(1.0, 0.8, 0.55) * (pow(s, 600.0) * 4.0 + pow(s, 30.0) * 0.08);
  gl_FragColor = vec4(col, 1.0);
}`;

/** Backdrop: sky gradient, star field, lights and a distant planet with an atmosphere rim. Cosmetic only. */
export class Environment {
  constructor(scene, rng) {
    this.scene = scene;
    this.rng = rng;
    this.followers = new THREE.Group(); // things that stay centered on the camera
    scene.add(this.followers);
    this.obstacles = [];
    this.asteroids = [];
    this._buildSky();
    this._buildStars();
    this._buildLights();
    this._buildPlanet();
  }

  _buildSky() {
    const geo = new THREE.SphereGeometry(1000, 48, 32);
    const mat = new THREE.ShaderMaterial({
      vertexShader: skyVert, fragmentShader: skyFrag, side: THREE.BackSide,
      depthWrite: false, uniforms: { uSun: { value: SUN_DIR } },
    });
    const sky = new THREE.Mesh(geo, mat);
    sky.renderOrder = -10;
    sky.frustumCulled = false;
    this.followers.add(sky);
  }

  _buildStars() {
    // Cosmetic: uses Math.random so the sim RNG sequence is unaffected.
    const layers = [[5000, 1.2, 0.7], [1400, 2.0, 0.9], [250, 3.0, 1.0]];
    for (const [count, size, bright] of layers) {
      const pos = new Float32Array(count * 3), col = new Float32Array(count * 3);
      const c = new THREE.Color();
      for (let i = 0; i < count; i++) {
        const z = Math.random() * 2 - 1, a = Math.random() * Math.PI * 2, r = Math.sqrt(1 - z * z);
        pos[i * 3] = r * Math.cos(a) * 900; pos[i * 3 + 1] = z * 900; pos[i * 3 + 2] = r * Math.sin(a) * 900;
        c.setHSL(0.55 + (Math.random() - 0.5) * 0.5, 0.4 * Math.random(), (0.5 + Math.random() * 0.5) * bright);
        col.set([c.r, c.g, c.b], i * 3);
      }
      const geo = new THREE.BufferGeometry();
      geo.setAttribute('position', new THREE.BufferAttribute(pos, 3));
      geo.setAttribute('color', new THREE.BufferAttribute(col, 3));
      const pts = new THREE.Points(geo, new THREE.PointsMaterial({ size, sizeAttenuation: false, vertexColors: true, depthWrite: false, toneMapped: false }));
      pts.renderOrder = -9;
      pts.frustumCulled = false;
      this.followers.add(pts);
    }
  }

  _buildLights() {
    this.scene.add(new THREE.AmbientLight(0x334055, 0.6));
    this.scene.add(new THREE.HemisphereLight(0x5566aa, 0x221811, 0.5));
    const sun = new THREE.DirectionalLight(0xfff0dd, 3.2);
    sun.position.copy(SUN_DIR).multiplyScalar(1000);
    this.scene.add(sun);
    this.sun = sun;
  }

  _buildPlanet() {
    const cv = document.createElement('canvas');
    cv.width = 512; cv.height = 256;
    const ctx = cv.getContext('2d');
    for (let y = 0; y < 256; y++) {
      const t = y / 256;
      const band = Math.sin(t * 38 + Math.sin(t * 7) * 2) * 0.5 + 0.5;
      const r = 70 + band * 60, g = 90 + band * 50, b = 140 + band * 60;
      ctx.fillStyle = `rgb(${r | 0},${g | 0},${b | 0})`;
      ctx.fillRect(0, y, 512, 1);
    }
    for (let i = 0; i < 260; i++) {
      ctx.fillStyle = `rgba(255,255,255,${Math.random() * 0.12})`;
      const y = Math.random() * 256;
      ctx.fillRect(Math.random() * 512, y, 40 + Math.random() * 160, 1 + Math.random() * 3);
    }
    const tex = new THREE.CanvasTexture(cv);
    tex.colorSpace = THREE.SRGBColorSpace;
    const planet = new THREE.Mesh(
      new THREE.SphereGeometry(6000, 64, 48),
      new THREE.MeshStandardMaterial({ map: tex, roughness: 1, metalness: 0 })
    );
    planet.position.set(-14000, -5000, -16000);
    planet.rotation.z = 0.35;
    this.scene.add(planet);
    const atmo = new THREE.Mesh(
      new THREE.SphereGeometry(6250, 64, 48),
      new THREE.ShaderMaterial({
        transparent: true, blending: THREE.AdditiveBlending, depthWrite: false, side: THREE.BackSide,
        uniforms: { uSun: { value: SUN_DIR } },
        vertexShader: `varying vec3 vN; varying vec3 vV; void main(){ vN = normalize(normalMatrix*normal); vec4 mv = modelViewMatrix*vec4(position,1.0); vV = normalize(-mv.xyz); gl_Position = projectionMatrix*mv; }`,
        fragmentShader: `varying vec3 vN; varying vec3 vV; void main(){ float f = pow(1.0 - abs(dot(vN, vV)), 3.0); gl_FragColor = vec4(vec3(0.3,0.6,1.0)*f*1.2, 1.0); }`,
      })
    );
    atmo.position.copy(planet.position);
    this.scene.add(atmo);
    this.planet = planet;
  }

  /** Asteroid field. Uses the sim RNG because asteroids are gameplay obstacles. */
  buildAsteroids(count = 170, center = new THREE.Vector3(0, 0, -600), spread = 2200) {
    const rng = this.rng;
    const variants = [];
    for (let v = 0; v < 8; v++) {
      const geo = new THREE.IcosahedronGeometry(1, 2);
      const p = geo.attributes.position;
      const seed = v * 13.37;
      for (let i = 0; i < p.count; i++) {
        const x = p.getX(i), y = p.getY(i), z = p.getZ(i);
        const n = 1 + 0.22 * Math.sin(x * 3.1 + seed) * Math.cos(y * 2.7 - seed) + 0.12 * Math.sin(z * 5.3 + seed * 2);
        p.setXYZ(i, x * n, y * n * (0.8 + (v % 3) * 0.1), z * n);
      }
      geo.computeVertexNormals();
      variants.push(geo);
    }
    const mats = [0x6b625a, 0x5a5550, 0x7a6a5a].map((c) => new THREE.MeshStandardMaterial({ color: c, roughness: 0.95, metalness: 0.05, flatShading: true }));
    for (let i = 0; i < count; i++) {
      const pos = new THREE.Vector3(rng.range(-1, 1), rng.range(-0.35, 0.35), rng.range(-1, 1)).multiplyScalar(spread).add(center);
      // keep the spawn area clear
      if (pos.distanceTo(new THREE.Vector3(0, 0, 800)) < 450) continue;
      const big = rng.next() < 0.08;
      const r = big ? rng.range(80, 160) : rng.range(6, 45);
      const m = new THREE.Mesh(variants[rng.int(0, variants.length - 1)], mats[rng.int(0, mats.length - 1)]);
      m.position.copy(pos);
      m.scale.setScalar(r);
      m.rotation.set(rng.range(0, 6.28), rng.range(0, 6.28), rng.range(0, 6.28));
      this.scene.add(m);
      const spin = new THREE.Vector3(rng.range(-1, 1), rng.range(-1, 1), rng.range(-1, 1)).multiplyScalar(0.15 / Math.sqrt(r));
      const ob = { position: m.position, radius: r * 0.92, mesh: m, spin };
      this.asteroids.push(ob);
      this.obstacles.push(ob);
    }
    return this.obstacles;
  }

  update(dt, cameraPos) {
    this.followers.position.copy(cameraPos);
    for (const a of this.asteroids) {
      a.mesh.rotation.x += a.spin.x * dt;
      a.mesh.rotation.y += a.spin.y * dt;
    }
  }
}
