// Guidance laws (shared by missiles and kamikaze drones).
//
// True proportional navigation (PN):
//   r = x_t − x_m,  v = v_t − v_m
//   Ω   = (r × v) / |r|²          line-of-sight (LOS) rotation rate
//   V_c = −(r · v) / |r|          closing speed
//   a   = N · V_c · (Ω × r̂)       commanded lateral acceleration, N ≈ 3–5
// PN drives the LOS rate to zero, i.e. a collision course, and is the
// textbook law for homing interceptors.
const _r = { x: 0, y: 0, z: 0 };

export function pnAccel(out, selfPos, selfVel, tgtPos, tgtVel, N = 4) {
  const rx = tgtPos.x - selfPos.x, ry = tgtPos.y - selfPos.y, rz = tgtPos.z - selfPos.z;
  const vx = tgtVel.x - selfVel.x, vy = tgtVel.y - selfVel.y, vz = tgtVel.z - selfVel.z;
  const r2 = rx * rx + ry * ry + rz * rz;
  if (r2 < 1e-6) return out.set(0, 0, 0);
  const r = Math.sqrt(r2);
  // Ω = r × v / |r|²
  const ox = (ry * vz - rz * vy) / r2, oy = (rz * vx - rx * vz) / r2, oz = (rx * vy - ry * vx) / r2;
  const vc = -(rx * vx + ry * vy + rz * vz) / r;
  _r.x = rx / r; _r.y = ry / r; _r.z = rz / r;
  // Ω × r̂
  const k = N * Math.max(vc, 0);
  return out.set(k * (oy * _r.z - oz * _r.y), k * (oz * _r.x - ox * _r.z), k * (ox * _r.y - oy * _r.x));
}
