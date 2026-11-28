// Rigid-body flight model shared by every ship (player, enemies, future drones).
//
// Physics:  m dv/dt = F (world frame)            -- Newton's 2nd law
//           I dω/dt = τ - ω × (I ω) (body frame)  -- Euler's rotation equations
//           dq/dt  = ½ q ⊗ ω                       -- attitude kinematics
//
// Linear approximations (for speed; all ships run every tick):
//   * Axes are decoupled: the gyroscopic term ω×(Iω) is dropped unless
//     params.gyroscopic is true (linearization about small body rates).
//   * Attitude uses a first-order quaternion step q ← normalize(q + ½ q⊗ω dt)
//     instead of the exact exponential map (no trig per tick).
//   * Semi-implicit Euler integration at the fixed sim rate (CONFIG.simHz).
// Actuators: main engine (+boost), retro thrusters, lateral/vertical RCS,
//            and per-axis torque limits. Every command is saturated.
//
// Control (the "flight computer" / flight assist):
//   * Attitude: proportional rate controller  τ = I·Kω·(ω_cmd − ω), saturated.
//     The pilot's stick commands body *rates*, as in fly-by-wire fighters.
//   * Velocity (assist ON): P controller  F = m·Kv·(v_cmd − v) in the body frame,
//     with v_cmd = nose · throttle · vMax. Each body axis is clamped to its
//     thruster's limit, so hard turns slide when lateral RCS saturates.
//   * G-limiter: the total commanded acceleration is scaled so |F|/m ≤ gLimit·g0
//     (fly-by-wire style). Crewed craft ~9 g; uncrewed drones can be far higher.
//   * Assist OFF: throttle maps directly to main-engine force; no damping, so
//     the ship coasts (Newton's 1st law) and can fly sideways.
//
// Controls convention (all ships): pitch +1 nose up, yaw +1 nose right,
// roll +1 roll right, throttle 0..1, boost bool. Forward = local −Z.
import * as THREE from 'three';

const _f = new THREE.Vector3();
const _vb = new THREE.Vector3();
const _err = new THREE.Vector3();
const _qInv = new THREE.Quaternion();
const _Iw = new THREE.Vector3();
const _gyro = new THREE.Vector3();

const clampAbs = (v, m) => (v > m ? m : v < -m ? -m : v);

export class FlightModel {
  /**
   * params: mass, inertia [Ix,Iy,Iz], maxTorque [x,y,z], mainThrust, retroThrust,
   * rcsThrust, maxSpeed, boostMultiplier, pitchRate, yawRate, rollRate,
   * rateGain (Kω, 1/s), velocityGain (Kv, 1/s)
   */
  constructor(params) {
    this.p = params;
    this.velocity = new THREE.Vector3();        // world frame, m/s
    this.angularVelocity = new THREE.Vector3(); // body frame, rad/s (x pitch-up, y yaw-left, z roll-left)
    this.force = new THREE.Vector3();           // last applied force, body frame (N)
    this.torque = new THREE.Vector3();          // last applied torque, body frame (N·m)
    this.acceleration = new THREE.Vector3();    // last linear acceleration, world (m/s²)
    this.assist = true;
    this.boosting = false;
    this.saturated = { lateral: false, torque: false };
  }

  get speed() { return this.velocity.length(); }
  /** Felt acceleration in g (for HUD / research logs). */
  get gLoad() { return this.acceleration.length() / 9.81; }

  step(obj, controls, dt) {
    const p = this.p;
    const I = p.inertia;
    const w = this.angularVelocity;

    // ---------- Attitude: rate controller + Euler's equations ----------
    const cmdX = controls.pitch * p.pitchRate;
    const cmdY = -controls.yaw * p.yawRate;
    const cmdZ = -controls.roll * p.rollRate;
    const tx = clampAbs(I[0] * p.rateGain * (cmdX - w.x), p.maxTorque[0]);
    const ty = clampAbs(I[1] * p.rateGain * (cmdY - w.y), p.maxTorque[1]);
    const tz = clampAbs(I[2] * p.rateGain * (cmdZ - w.z), p.maxTorque[2]);
    this.torque.set(tx, ty, tz);
    this.saturated.torque = Math.abs(tx) >= p.maxTorque[0] || Math.abs(ty) >= p.maxTorque[1] || Math.abs(tz) >= p.maxTorque[2];
    if (p.gyroscopic) {
      _Iw.set(I[0] * w.x, I[1] * w.y, I[2] * w.z);
      _gyro.crossVectors(w, _Iw); // ω × Iω (nonlinear coupling, optional)
    } else _gyro.set(0, 0, 0);
    w.x += ((tx - _gyro.x) / I[0]) * dt;
    w.y += ((ty - _gyro.y) / I[1]) * dt;
    w.z += ((tz - _gyro.z) / I[2]) * dt;

    // First-order attitude update: q ← normalize(q + ½ q⊗(0,ω) dt).
    const qq = obj.quaternion, h = 0.5 * dt;
    const qx = qq.x, qy = qq.y, qz = qq.z, qw = qq.w;
    qq.set(
      qx + h * (qw * w.x + qy * w.z - qz * w.y),
      qy + h * (qw * w.y + qz * w.x - qx * w.z),
      qz + h * (qw * w.z + qx * w.y - qy * w.x),
      qw - h * (qx * w.x + qy * w.y + qz * w.z),
    ).normalize();

    // ---------- Translation ----------
    this.boosting = !!controls.boost;
    const mult = this.boosting ? p.boostMultiplier : 1;
    const q = obj.quaternion;
    _qInv.copy(q).invert();
    _vb.copy(this.velocity).applyQuaternion(_qInv); // body-frame velocity

    if (this.assist) {
      const vCmd = controls.throttle * p.maxSpeed * mult;
      _err.set(-_vb.x, -_vb.y, -vCmd - _vb.z);       // v_cmd − v in body frame (v_cmd = (0,0,−vCmd))
      _f.copy(_err).multiplyScalar(p.mass * p.velocityGain);
      const lat = p.rcsThrust;
      this.saturated.lateral = Math.abs(_f.x) > lat || Math.abs(_f.y) > lat;
      _f.x = clampAbs(_f.x, lat);
      _f.y = clampAbs(_f.y, lat);
      // −Z is forward: negative z force = main engine, positive = retro.
      _f.z = Math.max(-p.mainThrust * mult, Math.min(p.retroThrust, _f.z));
    } else {
      _f.set(0, 0, -controls.throttle * p.mainThrust * mult);
      this.saturated.lateral = false;
    }
    // G-limiter (linear scaling of the force vector).
    const aMax = (p.gLimit || Infinity) * 9.81 * p.mass;
    const fl = _f.length();
    this.gLimited = fl > aMax;
    if (this.gLimited) _f.multiplyScalar(aMax / fl);
    this.force.copy(_f);

    // Newton's 2nd law in the world frame.
    this.acceleration.copy(_f).applyQuaternion(q).divideScalar(p.mass);
    this.velocity.addScaledVector(this.acceleration, dt);
    // Safety cap (game-design limit, not physics): keeps assist-off sane.
    const cap = p.maxSpeed * p.boostMultiplier * 1.25;
    if (this.velocity.lengthSq() > cap * cap) this.velocity.setLength(cap);
    obj.position.addScaledVector(this.velocity, dt);
  }
}

/**
 * Build physical flight params from intuitive targets.
 * accel/retro/lateral in m/s², angular accelerations in rad/s².
 */
export function makeFlightParams({ mass, inertia, maxSpeed, boostMultiplier, accel, retro, lateral,
  pitchRate, yawRate, rollRate, angAccel, rateGain = 8, velocityGain = 2.5, gLimit = 9, gyroscopic = false }) {
  return {
    mass, inertia, maxSpeed, boostMultiplier, pitchRate, yawRate, rollRate, rateGain, velocityGain, gLimit, gyroscopic,
    mainThrust: mass * accel, retroThrust: mass * retro, rcsThrust: mass * lateral,
    maxTorque: [inertia[0] * angAccel[0], inertia[1] * angAccel[1], inertia[2] * angAccel[2]],
  };
}
