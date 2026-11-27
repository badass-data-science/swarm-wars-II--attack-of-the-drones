// Metric (SI) formatting for all displays. The simulation itself is SI:
// meters, seconds, kilograms, newtons, radians.
export function fmtDistance(m) {
  return Math.abs(m) >= 1000 ? `${(m / 1000).toFixed(m >= 10000 ? 1 : 2)} km` : `${Math.round(m)} m`;
}
export const fmtSpeed = (mps) => `${Math.round(mps)} m/s`;
export const fmtAccel = (mps2) => `${Math.round(mps2)} m/s²`;
export const fmtG = (g) => `${g.toFixed(1)} g`;
export const fmtMass = (kg) => (kg >= 1000 ? `${(kg / 1000).toFixed(1)} t` : `${Math.round(kg)} kg`);
export const fmtForce = (n) => (n >= 1e6 ? `${(n / 1e6).toFixed(2)} MN` : n >= 1000 ? `${Math.round(n / 1000)} kN` : `${Math.round(n)} N`);
export const fmtAngle = (rad) => `${Math.round((rad * 180) / Math.PI)}°`;
