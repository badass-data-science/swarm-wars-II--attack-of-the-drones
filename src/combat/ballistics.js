// Intercept math for lead indicators and AI aiming.

/**
 * Time for a projectile of `speed` to reach a target at relative position
 * `relPos` moving with relative velocity `relVel`. Returns null if impossible.
 */
export function interceptTime(relPos, relVel, speed) {
  const a = relVel.dot(relVel) - speed * speed;
  const b = 2 * relPos.dot(relVel);
  const c = relPos.dot(relPos);
  if (Math.abs(a) < 1e-6) {
    if (Math.abs(b) < 1e-6) return null;
    const t = -c / b;
    return t > 0 ? t : null;
  }
  const disc = b * b - 4 * a * c;
  if (disc < 0) return null;
  const s = Math.sqrt(disc);
  const t1 = (-b - s) / (2 * a), t2 = (-b + s) / (2 * a);
  let t = Math.min(t1, t2);
  if (t <= 0) t = Math.max(t1, t2);
  return t > 0 ? t : null;
}

/**
 * Point to aim at so a projectile (which inherits shooter velocity) hits the
 * target. Writes into `out`; returns out, or null if no solution.
 */
export function leadPoint(out, shooterPos, shooterVel, targetPos, targetVel, speed, tmpA, tmpB) {
  const relPos = tmpA.copy(targetPos).sub(shooterPos);
  const relVel = tmpB.copy(targetVel).sub(shooterVel);
  const t = interceptTime(relPos, relVel, speed);
  if (t === null) return null;
  return out.copy(targetPos).addScaledVector(relVel, t);
}
