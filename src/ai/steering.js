// Steering helpers: convert "fly toward this point" into stick controls.
// Shared by enemy AI and (later) swarm drones.
import * as THREE from 'three';
import { clamp, smoothstep } from '../core/math.js';

const _local = new THREE.Vector3();

/**
 * Writes pitch/yaw/roll into `controls` to turn `ship` toward `point`.
 * Returns the angle (radians) between the nose and the point.
 */
export function steerToward(ship, point, controls, gain = 2.2) {
  ship.toLocal(_local, point);
  const len = _local.length();
  if (len < 1e-3) { controls.pitch = controls.yaw = controls.roll = 0; return 0; }
  _local.divideScalar(len);
  const fwd = -_local.z;
  const angle = Math.acos(clamp(fwd, -1, 1));
  const pitchErr = Math.atan2(_local.y, fwd);
  const yawErr = Math.atan2(_local.x, fwd);
  controls.pitch = clamp(pitchErr * gain, -1, 1);
  controls.yaw = clamp(yawErr * gain, -1, 1);
  // Bank-to-turn: roll so the target sits "above" the nose, then pull up.
  const rollErr = Math.atan2(_local.x, _local.y);
  const bankWeight = smoothstep(0.12, 0.6, angle);
  controls.roll = Math.abs(rollErr) < 2.3 ? clamp(rollErr * 1.6, -1, 1) * bankWeight : 0;
  return angle;
}

/** Angle between ship nose and a world point (radians). */
export function angleTo(ship, point) {
  ship.toLocal(_local, point);
  const len = _local.length();
  if (len < 1e-3) return 0;
  return Math.acos(clamp(-_local.z / len, -1, 1));
}

const _toObs = new THREE.Vector3();
const _fwd = new THREE.Vector3();
const _avoid = new THREE.Vector3();

/**
 * If an obstacle lies ahead within `lookahead` meters, returns a world point to
 * steer toward to avoid it (written into out), else null.
 */
export function avoidObstacles(ship, obstacles, lookahead, out) {
  ship.forward(_fwd);
  let best = null, bestAlong = Infinity;
  for (const o of obstacles) {
    _toObs.copy(o.position).sub(ship.position);
    const along = _toObs.dot(_fwd);
    if (along < 0 || along > lookahead + o.radius) continue;
    const lateral2 = _toObs.lengthSq() - along * along;
    const clear = o.radius + ship.radius + 25;
    if (lateral2 < clear * clear && along < bestAlong) { best = o; bestAlong = along; }
  }
  if (!best) return null;
  // Push sideways, away from the obstacle center.
  _toObs.copy(best.position).sub(ship.position);
  _avoid.copy(_toObs).addScaledVector(_fwd, -_toObs.dot(_fwd));
  if (_avoid.lengthSq() < 1e-4) ship.up(_avoid);
  _avoid.normalize().multiplyScalar(-(best.radius + ship.radius + 80));
  return out.copy(best.position).add(_avoid);
}
