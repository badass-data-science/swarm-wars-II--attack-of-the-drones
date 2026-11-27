// Collective-motion order parameters (cf. Vicsek 1995; Couzin et al. 2002).
//   polarization P = |Σ v̂_i| / N                 (1 = aligned, 0 = disordered)
//   milling      M = |Σ r̂_i × v̂_i| / N           (1 = coherent rotation/vortex)
//   dispersion   R = sqrt(mean |r_i|²)  [m]       (r_i relative to the centroid)
//   nnd          mean nearest-neighbour distance [m]
export function orderParameters(ships) {
  const n = ships.length;
  if (n < 2) return null;
  let cx = 0, cy = 0, cz = 0;
  for (const s of ships) { cx += s.position.x; cy += s.position.y; cz += s.position.z; }
  cx /= n; cy /= n; cz /= n;
  let px = 0, py = 0, pz = 0, mx = 0, my = 0, mz = 0, r2 = 0, nnd = 0;
  for (const s of ships) {
    const v = s.velocity, vl = v.length() || 1;
    const ux = v.x / vl, uy = v.y / vl, uz = v.z / vl;
    px += ux; py += uy; pz += uz;
    const rx = s.position.x - cx, ry = s.position.y - cy, rz = s.position.z - cz;
    const rl = Math.hypot(rx, ry, rz) || 1;
    r2 += rl * rl;
    const ax = rx / rl, ay = ry / rl, az = rz / rl;
    mx += ay * uz - az * uy; my += az * ux - ax * uz; mz += ax * uy - ay * ux;
    let best = Infinity;
    for (const o of ships) {
      if (o === s) continue;
      const d = s.position.distanceToSquared(o.position);
      if (d < best) best = d;
    }
    nnd += Math.sqrt(best);
  }
  return {
    n, polarization: Math.hypot(px, py, pz) / n, milling: Math.hypot(mx, my, mz) / n,
    dispersion: Math.sqrt(r2 / n), nnd: nnd / n, centroid: [cx, cy, cz],
  };
}
