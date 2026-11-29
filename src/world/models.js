// Procedural low-poly ship models. Intentionally simple and readable.
import * as THREE from 'three';

/** Enemy "Raider": dagger fuselage, forward-swept wings, twin red engines. */
export function createRaiderModel() {
  const g = new THREE.Group();
  const hull = new THREE.MeshStandardMaterial({ color: 0x6a6e78, metalness: 0.6, roughness: 0.45, flatShading: true });
  const accent = new THREE.MeshStandardMaterial({ color: 0x9a1c1c, metalness: 0.4, roughness: 0.5, flatShading: true, emissive: 0x220000 });
  const canopy = new THREE.MeshStandardMaterial({ color: 0x220808, metalness: 0.9, roughness: 0.1, emissive: 0x551111 });
  const glow = new THREE.MeshBasicMaterial({ color: 0xff5533, toneMapped: false });

  const fus = new THREE.Mesh(new THREE.CylinderGeometry(0.35, 1.5, 10, 6).rotateX(-Math.PI / 2), hull);
  g.add(fus);
  const cp = new THREE.Mesh(new THREE.SphereGeometry(0.9, 8, 6), canopy);
  cp.scale.set(0.9, 0.6, 1.8); cp.position.set(0, 0.8, -0.5); g.add(cp);

  for (const side of [-1, 1]) {
    const wing = new THREE.Mesh(new THREE.BoxGeometry(6, 0.2, 2.4), accent);
    wing.position.set(side * 3.6, 0, 1.0);
    wing.rotation.y = side * 0.38;
    g.add(wing);
    const fin = new THREE.Mesh(new THREE.BoxGeometry(0.2, 2.6, 1.8), hull);
    fin.position.set(side * 6.4, 0.4, -0.6);
    fin.rotation.y = side * 0.38;
    g.add(fin);
    const eng = new THREE.Mesh(new THREE.CylinderGeometry(0.55, 0.7, 3, 8).rotateX(Math.PI / 2), hull);
    eng.position.set(side * 1.3, -0.2, 4.0); g.add(eng);
    const nozzle = new THREE.Mesh(new THREE.CircleGeometry(0.5, 10), glow);
    nozzle.position.set(side * 1.3, -0.2, 5.52); g.add(nozzle);
    const gun = new THREE.Mesh(new THREE.BoxGeometry(0.2, 0.2, 2.5), hull);
    gun.position.set(side * 1.2, 0, -4.2); g.add(gun);
  }
  g.userData.engines = [new THREE.Vector3(-1.3, -0.2, 5.6), new THREE.Vector3(1.3, -0.2, 5.6)];
  g.userData.engineColor = new THREE.Color(0xff6633);
  return g;
}

/** Placeholder for future swarm drones: small tetra-wing, cyan engine. */
export function createDroneModel() {
  const g = new THREE.Group();
  const hull = new THREE.MeshStandardMaterial({ color: 0x8fa3b8, metalness: 0.6, roughness: 0.4, flatShading: true });
  const glow = new THREE.MeshBasicMaterial({ color: 0x55ddff, toneMapped: false });
  const body = new THREE.Mesh(new THREE.ConeGeometry(1.2, 4, 3).rotateX(-Math.PI / 2), hull);
  g.add(body);
  const e = new THREE.Mesh(new THREE.CircleGeometry(0.5, 8), glow);
  e.position.z = 2.05; g.add(e);
  g.userData.engines = [new THREE.Vector3(0, 0, 2.1)];
  g.userData.engineColor = new THREE.Color(0x55ddff);
  return g;
}

/** Training target: orange octahedron with a glowing band. */
export function createTargetModel() {
  const g = new THREE.Group();
  const body = new THREE.Mesh(new THREE.OctahedronGeometry(4, 0),
    new THREE.MeshStandardMaterial({ color: 0xff8a2a, metalness: 0.3, roughness: 0.5, flatShading: true, emissive: 0x401800 }));
  g.add(body);
  const band = new THREE.Mesh(new THREE.TorusGeometry(4.4, 0.25, 6, 24), new THREE.MeshBasicMaterial({ color: 0xffaa44, toneMapped: false }));
  band.rotation.x = Math.PI / 2;
  g.add(band);
  return g;
}

/** Enemy locust micro-drone: small glowing tetra-dart. */
export function createLocustModel() {
  const g = new THREE.Group();
  const body = new THREE.Mesh(new THREE.ConeGeometry(1.1, 3.2, 3).rotateX(-Math.PI / 2),
    new THREE.MeshStandardMaterial({ color: 0x3a2020, metalness: 0.5, roughness: 0.5, flatShading: true, emissive: 0x330800 }));
  g.add(body);
  const eye = new THREE.Mesh(new THREE.SphereGeometry(0.45, 6, 4), new THREE.MeshBasicMaterial({ color: 0xff3311, toneMapped: false }));
  eye.position.z = -1.2; g.add(eye);
  g.userData.engines = [new THREE.Vector3(0, 0, 1.7)];
  g.userData.engineColor = new THREE.Color(0xff3311);
  return g;
}

/** The player's fighter (seen only in external replay cameras). */
export function createPlayerModel() {
  const g = new THREE.Group();
  const hull = new THREE.MeshStandardMaterial({ color: 0x8a96a8, metalness: 0.65, roughness: 0.4, flatShading: true });
  const accent = new THREE.MeshStandardMaterial({ color: 0x2a6f9a, metalness: 0.5, roughness: 0.45, flatShading: true });
  const canopy = new THREE.MeshStandardMaterial({ color: 0x0a1a24, metalness: 0.9, roughness: 0.08, emissive: 0x0a3040 });
  const glow = new THREE.MeshBasicMaterial({ color: 0x66ccff, toneMapped: false });
  const fus = new THREE.Mesh(new THREE.CylinderGeometry(0.4, 1.6, 11, 8).rotateX(-Math.PI / 2), hull);
  g.add(fus);
  const cp = new THREE.Mesh(new THREE.SphereGeometry(1, 10, 8), canopy);
  cp.scale.set(0.8, 0.6, 2); cp.position.set(0, 0.9, -1.5); g.add(cp);
  // Delta wing
  const wingShape = new THREE.Shape();
  // Wing planform outline (m): nose point, out to the tips, flat trailing edge.
  wingShape.moveTo(0, -2); wingShape.lineTo(7, 4); wingShape.lineTo(7, 5); wingShape.lineTo(0, 5);
  wingShape.lineTo(-7, 5); wingShape.lineTo(-7, 4); wingShape.closePath();
  const wing = new THREE.Mesh(new THREE.ExtrudeGeometry(wingShape, { depth: 0.25, bevelEnabled: false }).rotateX(Math.PI / 2), accent);
  wing.position.set(0, -0.1, 0); g.add(wing);
  for (const side of [-1, 1]) {
    const fin = new THREE.Mesh(new THREE.BoxGeometry(0.2, 2.4, 2.2), hull);
    fin.position.set(side * 1.6, 1.3, 3.8); fin.rotation.z = side * -0.25; g.add(fin);
    const noz = new THREE.Mesh(new THREE.CircleGeometry(0.55, 10), glow);
    noz.position.set(side * 0.7, 0, 5.52); g.add(noz);
  }
  g.userData.engines = [new THREE.Vector3(-0.7, 0, 5.6), new THREE.Vector3(0.7, 0, 5.6)];
  g.userData.engineColor = new THREE.Color(0x66ccff);
  return g;
}
