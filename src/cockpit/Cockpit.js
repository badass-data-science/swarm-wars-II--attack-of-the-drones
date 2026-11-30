// The 3D cockpit, rendered in its own scene with its own camera so it never
// clips into the world and can use a tiny near plane. Instruments are canvas
// textures redrawn ~15 Hz.
import * as THREE from 'three';
import { drawStatus, drawTarget, drawRadar } from './displays.js';

/** A tube mesh of the given radius along a smooth curve through `points` ([x, y, z] in m). */
function tube(points, radius, mat, segs = 40) {
  const curve = new THREE.CatmullRomCurve3(points.map((p) => new THREE.Vector3(...p)));
  return new THREE.Mesh(new THREE.TubeGeometry(curve, segs, radius, 8, false), mat);
}

/** A cockpit display: a canvas redrawn by drawFn(ctx, w, h, state) and shown as a texture on a plane of `size` m. */
class Screen {
  constructor(w, h, drawFn, size) {
    this.canvas = document.createElement('canvas');
    this.canvas.width = w; this.canvas.height = h;
    this.ctx = this.canvas.getContext('2d');
    this.draw = drawFn;
    this.texture = new THREE.CanvasTexture(this.canvas);
    this.texture.colorSpace = THREE.SRGBColorSpace;
    this.texture.anisotropy = 4;
    const mat = new THREE.MeshBasicMaterial({ map: this.texture, toneMapped: false });
    this.mesh = new THREE.Mesh(new THREE.PlaneGeometry(size[0], size[1]), mat);
  }
  update(state) {
    this.draw(this.ctx, this.canvas.width, this.canvas.height, state);
    this.texture.needsUpdate = true;
  }
}

export class Cockpit {
  constructor() {
    this.scene = new THREE.Scene();
    this.camera = new THREE.PerspectiveCamera(75, 1, 0.01, 10);
    this.scene.add(this.camera);
    this.rig = new THREE.Group(); // everything that is the cockpit
    this.scene.add(this.rig);

    const metal = new THREE.MeshStandardMaterial({ color: 0x2a2f36, metalness: 0.7, roughness: 0.45 });
    const dark = new THREE.MeshStandardMaterial({ color: 0x15181d, metalness: 0.4, roughness: 0.7 });
    const trim = new THREE.MeshStandardMaterial({ color: 0x3a4250, metalness: 0.8, roughness: 0.3 });
    this.materials = { metal, dark, trim };

    // Canopy frame: front arch, side rails, center rib.
    this.rig.add(tube([[-1.05, -0.36, -1.15], [-0.95, 0.35, -1.05], [-0.5, 0.78, -1.0], [0, 0.88, -1.0],
      [0.5, 0.78, -1.0], [0.95, 0.35, -1.05], [1.05, -0.36, -1.15]], 0.035, metal, 64));
    this.rig.add(tube([[-1.05, -0.36, -1.15], [-1.1, -0.3, -0.4], [-1.05, -0.28, 0.4]], 0.04, metal));
    this.rig.add(tube([[1.05, -0.36, -1.15], [1.1, -0.3, -0.4], [1.05, -0.28, 0.4]], 0.04, metal));
    this.rig.add(tube([[0, 0.88, -1.0], [0, 1.0, -0.4], [0, 0.98, 0.4]], 0.03, metal));
    // Rear arch (mostly out of view, catches light at the edges).
    this.rig.add(tube([[-1.05, -0.28, 0.2], [-0.8, 0.7, 0.2], [0, 1.0, 0.2], [0.8, 0.7, 0.2], [1.05, -0.28, 0.2]], 0.05, metal));

    // Dashboard shelf and instrument cowl.
    const shelf = new THREE.Mesh(new THREE.BoxGeometry(2.3, 0.08, 0.7), new THREE.MeshStandardMaterial({ color: 0x0d0f12, metalness: 0.2, roughness: 0.9 }));
    shelf.position.set(0, -0.62, -0.85);
    this.rig.add(shelf);
    const cowl = new THREE.Group();
    cowl.position.set(0, -0.43, -1.0);
    cowl.rotation.x = -0.55;
    this.rig.add(cowl);
    const panel = new THREE.Mesh(new THREE.BoxGeometry(1.75, 0.36, 0.05), dark);
    panel.position.y = -0.01;
    cowl.add(panel);
    const lip = new THREE.Mesh(new THREE.BoxGeometry(1.8, 0.03, 0.12), trim);
    lip.position.set(0, 0.18, 0.04);
    cowl.add(lip);

    // Screens on the cowl.
    this.screens = {
      status: new Screen(320, 224, drawStatus, [0.42, 0.294]),
      target: new Screen(320, 224, drawTarget, [0.42, 0.294]),
      radar: new Screen(320, 224, drawRadar, [0.42, 0.294]),
    };
    this.screens.status.mesh.position.set(-0.56, 0, 0.03);
    this.screens.target.mesh.position.set(0, -0.005, 0.03);
    this.screens.radar.mesh.position.set(0.56, 0, 0.03);
    for (const s of Object.values(this.screens)) {
      cowl.add(s.mesh);
      const bezel = new THREE.Mesh(new THREE.BoxGeometry(0.45, 0.32, 0.02), trim);
      bezel.position.copy(s.mesh.position); bezel.position.z -= 0.012;
      cowl.add(bezel);
    }

    // Warning lights along the lip.
    this.lights = {};
    /** @type {[string, number, number][]} name, x, colour */
    const lightDefs = [['lock', -0.25, 0xff3322], ['incoming', -0.08, 0xffaa22], ['shield', 0.08, 0x33aaff], ['assist', 0.25, 0x33ff88]];
    for (const [name, x, color] of lightDefs) {
      const m = new THREE.Mesh(new THREE.BoxGeometry(0.06, 0.018, 0.02), new THREE.MeshBasicMaterial({ color: 0x111111, toneMapped: false }));
      m.position.set(x, 0.2, 0.09);
      m.userData.on = new THREE.Color(color).multiplyScalar(2.2);
      m.userData.off = new THREE.Color(color).multiplyScalar(0.12);
      cowl.add(m);
      this.lights[name] = m;
    }

    // Side consoles, throttle lever and flight stick.
    for (const side of [-1, 1]) {
      const con = new THREE.Mesh(new THREE.BoxGeometry(0.45, 0.25, 1.0), dark);
      con.position.set(side * 0.86, -0.62, -0.1);
      this.rig.add(con);
    }
    this.throttle = new THREE.Group();
    this.throttle.position.set(-0.74, -0.5, -0.4);
    const tStem = new THREE.Mesh(new THREE.BoxGeometry(0.025, 0.14, 0.025), trim); tStem.position.y = 0.07;
    const tGrip = new THREE.Mesh(new THREE.BoxGeometry(0.07, 0.05, 0.09), metal); tGrip.position.y = 0.15;
    this.throttle.add(tStem, tGrip);
    this.rig.add(this.throttle);
    this.stick = new THREE.Group();
    this.stick.position.set(0.74, -0.5, -0.4); // F-16 style side-stick
    this.stick.scale.setScalar(0.8);
    const sStem = new THREE.Mesh(new THREE.CylinderGeometry(0.014, 0.02, 0.24, 8), trim); sStem.position.y = 0.12;
    const sGrip = new THREE.Mesh(new THREE.CylinderGeometry(0.03, 0.028, 0.1, 10), dark); sGrip.position.y = 0.27;
    const sBtn = new THREE.Mesh(new THREE.BoxGeometry(0.02, 0.012, 0.02), new THREE.MeshBasicMaterial({ color: 0xff3322, toneMapped: false }));
    sBtn.position.set(0, 0.325, -0.01);
    this.stick.add(sStem, sGrip, sBtn);
    this.rig.add(this.stick);

    // Lighting (the sun light is re-oriented each frame to match the world).
    this.scene.add(new THREE.AmbientLight(0x445566, 0.8));
    this.sun = new THREE.DirectionalLight(0xfff0dd, 2.2);
    this.scene.add(this.sun);
    this.screenGlow = new THREE.PointLight(0x66ccff, 0.6, 2.2, 1.5);
    this.screenGlow.position.set(0, -0.15, -0.9);
    this.scene.add(this.screenGlow);
    this.alarm = new THREE.PointLight(0xff2211, 0, 3, 1.5);
    this.alarm.position.set(0, 0.5, -0.3);
    this.scene.add(this.alarm);
    this.flash = new THREE.PointLight(0xffaa66, 0, 4, 1.2);
    this.flash.position.set(0, 0.6, -1.5);
    this.scene.add(this.flash);

    this._screenTimer = 0;
    this._sunLocal = new THREE.Vector3();
    this._qInv = new THREE.Quaternion();
  }

  setAspect(aspect, fov) { this.camera.aspect = aspect; this.camera.fov = fov; this.camera.updateProjectionMatrix(); }

  /**
   * @param state screen + animation state assembled by the Game each frame
   */
  update(dt, state, sunDirWorld, shipQuat) {
    // Sun direction in cockpit (ship-local) space.
    this._qInv.copy(shipQuat).invert();
    this._sunLocal.copy(sunDirWorld).applyQuaternion(this._qInv);
    this.sun.position.copy(this._sunLocal).multiplyScalar(5);

    // Animate controls
    this.stick.rotation.x = -state.input.pitch * 0.35;
    this.stick.rotation.z = -state.input.roll * 0.35;
    this.stick.rotation.y = -state.input.yaw * 0.3;
    this.throttle.position.z = -0.3 - state.throttle * 0.2;
    this.throttle.rotation.x = -0.3 + state.throttle * 0.6;

    const set = (name, on) => this.lights[name].material.color.copy(on ? this.lights[name].userData.on : this.lights[name].userData.off);
    const blink = (state.time * 4) % 1 < 0.5;
    set('lock', state.screens.locked || (state.screens.lock > 0 && blink));
    set('incoming', state.incoming > 0 && blink);
    set('shield', state.screens.shield > 0.02);
    set('assist', state.screens.assist);

    this.alarm.intensity = state.screens.hull < 0.3 ? (Math.sin(state.time * 8) * 0.5 + 0.5) * 1.5 : 0;
    this.flash.intensity = Math.max(0, this.flash.intensity - dt * 30);

    this._screenTimer -= dt;
    if (this._screenTimer <= 0) {
      this._screenTimer = 1 / 15;
      this.screens.status.update(state.screens);
      this.screens.target.update(state.screens);
      this.screens.radar.update(state.screens);
    }
  }

  /** Flash cockpit light (nearby explosion / hit). */
  pulse(intensity = 6) { this.flash.intensity = Math.max(this.flash.intensity, intensity); }
}
