"""Rigid-body flight model shared by every ship (port of src/flight/FlightModel.js).

Physics::

    m dv/dt = F                 (world frame)   Newton's 2nd law
    I dω/dt = τ − ω × (I ω)     (body frame)    Euler's rotation equations
    dq/dt  = ½ q ⊗ ω                            attitude kinematics

Linear approximations (all ships run every tick):

* Axes are decoupled: the gyroscopic term ω × (Iω) is dropped unless ``params.gyroscopic``
  (linearization about small body rates).
* Attitude uses a first-order step q ← normalize(q + ½ q⊗ω dt) instead of the exponential map.
* Semi-implicit Euler at the fixed sim rate (``CONFIG['simHz']``).

Flight computer:

* Attitude: proportional rate controller τ = I·Kω·(ω_cmd − ω), saturated per axis.
* Velocity (assist on): F = m·Kv·(v_cmd − v) in the body frame with v_cmd = nose·throttle·vMax;
  each body axis clamped to its thruster limit, so hard turns slide when lateral RCS saturates.
* G-limiter: the force vector is scaled so |F|/m ≤ g_limit·g0.
* Assist off: throttle maps straight to main-engine force; no damping.

Controls (all ships): pitch +1 nose up, yaw +1 nose right, roll +1 right, throttle 0..1,
boost. Forward is local −Z. Arithmetic follows the JavaScript term for term (see core/vec.py).
"""

from __future__ import annotations

from dataclasses import dataclass, field

from ..core import npmath
from ..core.vec import Body, Quat, Vec3

G0 = 9.81


@dataclass(slots=True)
class FlightParams:
    """Physical flight parameters (SI). Build them from intuitive targets with ``make_flight_params``."""

    mass: float
    inertia: list[float]
    max_speed: float
    boost_multiplier: float
    pitch_rate: float
    yaw_rate: float
    roll_rate: float
    rate_gain: float
    velocity_gain: float
    g_limit: float
    gyroscopic: bool
    main_thrust: float
    retro_thrust: float
    rcs_thrust: float
    max_torque: list[float]


@dataclass(slots=True)
class Controls:
    """The control struct every controller returns (see AGENTS.md, Key conventions)."""

    pitch: float = 0.0
    yaw: float = 0.0
    roll: float = 0.0
    throttle: float = 0.0
    boost: bool = False
    fire_primary: bool = False
    fire_secondary: bool = False


@dataclass(slots=True)
class Saturation:
    """Which actuators saturated on the last step."""

    lateral: bool = False
    torque: bool = False


def _clamp_abs(v: float, m: float) -> float:
    """Return v limited to [−m, m]."""
    return m if v > m else (-m if v < -m else v)


@dataclass(slots=True)
class FlightModel:
    """Rigid body plus flight computer. ``step(body, controls, dt)`` advances one tick and moves ``body``."""

    p: FlightParams
    velocity: Vec3 = field(default_factory=Vec3)  # world frame, m/s
    angular_velocity: Vec3 = field(
        default_factory=Vec3
    )  # body frame, rad/s (x pitch-up, y yaw-left, z roll-left)
    force: Vec3 = field(default_factory=Vec3)  # last applied force, body frame (N)
    torque: Vec3 = field(default_factory=Vec3)  # last applied torque, body frame (N·m)
    acceleration: Vec3 = field(default_factory=Vec3)  # last linear acceleration, world frame (m/s²)
    assist: bool = True
    boosting: bool = False
    g_limited: bool = False
    saturated: Saturation = field(default_factory=Saturation)
    # Scratch vectors (the JavaScript keeps module-level temporaries).
    _vb: Vec3 = field(default_factory=Vec3, repr=False)
    _f: Vec3 = field(default_factory=Vec3, repr=False)
    _q_inv: Quat = field(default_factory=Quat, repr=False)

    @property
    def speed(self) -> float:
        """Return |v| in m/s."""
        return self.velocity.length()

    @property
    def g_load(self) -> float:
        """Return the felt acceleration in g (HUD and research logs)."""
        return self.acceleration.length() / G0

    def step(self, obj: Body, controls: Controls, dt: float) -> None:
        """Advance attitude, velocity and position of obj by one tick of dt seconds under controls."""
        p = self.p
        inertia = p.inertia
        w = self.angular_velocity

        # ---------- Attitude: rate controller + Euler's equations ----------
        # Commanded body rates (rad/s). Rotation about +X pitches the nose up; positive yaw (nose right) and
        # positive roll (right wing down) are negative rotations about +Y and +Z.
        cmd_x = controls.pitch * p.pitch_rate
        cmd_y = -controls.yaw * p.yaw_rate
        cmd_z = -controls.roll * p.roll_rate
        # Rate P-control: torque = I·K·(ω_cmd − ω) about each axis, saturated at the reaction-control limit
        # max_torque.
        tx = _clamp_abs(inertia[0] * p.rate_gain * (cmd_x - w.x), p.max_torque[0])
        ty = _clamp_abs(inertia[1] * p.rate_gain * (cmd_y - w.y), p.max_torque[1])
        tz = _clamp_abs(inertia[2] * p.rate_gain * (cmd_z - w.z), p.max_torque[2])
        self.torque.set(tx, ty, tz)
        self.saturated.torque = (
            abs(tx) >= p.max_torque[0] or abs(ty) >= p.max_torque[1] or abs(tz) >= p.max_torque[2]
        )
        if p.gyroscopic:
            # ω × Iω (nonlinear coupling, optional)
            iwx, iwy, iwz = inertia[0] * w.x, inertia[1] * w.y, inertia[2] * w.z
            gx = w.y * iwz - w.z * iwy
            gy = w.z * iwx - w.x * iwz
            gz = w.x * iwy - w.y * iwx
        else:
            gx = gy = gz = 0.0
        # Euler's equations I·dω/dt = τ − ω × Iω (diagonal inertia), explicit Euler step.
        w.x += ((tx - gx) / inertia[0]) * dt
        w.y += ((ty - gy) / inertia[1]) * dt
        w.z += ((tz - gz) / inertia[2]) * dt

        # First-order attitude update: q ← normalize(q + ½ q⊗(0,ω) dt).
        qq = obj.quaternion
        h = 0.5 * dt
        qx, qy, qz, qw = qq.x, qq.y, qq.z, qq.w
        qq.set(
            qx + h * (qw * w.x + qy * w.z - qz * w.y),
            qy + h * (qw * w.y + qz * w.x - qx * w.z),
            qz + h * (qw * w.z + qx * w.y - qy * w.x),
            qw - h * (qx * w.x + qy * w.y + qz * w.z),
        ).normalize()

        # ---------- Translation ----------
        self.boosting = bool(controls.boost)
        mult = p.boost_multiplier if self.boosting else 1
        q = obj.quaternion
        # Body-frame velocity: rotate the world velocity by the inverse attitude.
        vb = self._vb.copy(self.velocity).apply_quaternion(self._q_inv.copy(q).invert())
        f = self._f

        if self.assist:
            v_cmd = controls.throttle * p.max_speed * mult
            # v_cmd − v in the body frame (v_cmd = (0, 0, −vCmd)), times m·Kv
            f.set(-vb.x, -vb.y, -v_cmd - vb.z).multiply_scalar(p.mass * p.velocity_gain)
            lat = p.rcs_thrust
            self.saturated.lateral = abs(f.x) > lat or abs(f.y) > lat
            f.x = _clamp_abs(f.x, lat)
            f.y = _clamp_abs(f.y, lat)
            # −Z is forward: negative z force = main engine, positive = retro.
            f.z = max(-p.main_thrust * mult, min(p.retro_thrust, f.z))
        else:
            f.set(0, 0, -controls.throttle * p.main_thrust * mult)
            self.saturated.lateral = False
        # G-limiter (linear scaling of the force vector).
        a_max = (p.g_limit or npmath.INF) * G0 * p.mass
        fl = f.length()
        self.g_limited = fl > a_max
        if self.g_limited:
            f.multiply_scalar(a_max / fl)
        self.force.copy(f)

        # Newton's 2nd law in the world frame.
        self.acceleration.copy(f).apply_quaternion(q).divide_scalar(p.mass)
        # Semi-implicit Euler: velocity first, then position with the new velocity.
        self.velocity.add_scaled_vector(self.acceleration, dt)
        # Safety cap (game-design limit, not physics): keeps assist-off sane.
        cap = p.max_speed * p.boost_multiplier * 1.25
        if self.velocity.length_sq() > cap * cap:
            self.velocity.set_length(cap)
        obj.position.add_scaled_vector(self.velocity, dt)


def make_flight_params(
    *,
    mass: float,
    inertia: list[float],
    max_speed: float,
    boost_multiplier: float,
    accel: float,
    retro: float,
    lateral: float,
    pitch_rate: float,
    yaw_rate: float,
    roll_rate: float,
    ang_accel: list[float],
    rate_gain: float = 8,
    velocity_gain: float = 2.5,
    g_limit: float = 9,
    gyroscopic: bool = False,
) -> FlightParams:
    """Return physical flight params from intuitive targets.

    Linear accelerations (accel, retro, lateral) in m/s², angular ones in rad/s².
    """
    return FlightParams(
        mass=mass,
        inertia=inertia,
        max_speed=max_speed,
        boost_multiplier=boost_multiplier,
        pitch_rate=pitch_rate,
        yaw_rate=yaw_rate,
        roll_rate=roll_rate,
        rate_gain=rate_gain,
        velocity_gain=velocity_gain,
        g_limit=g_limit,
        gyroscopic=gyroscopic,
        main_thrust=mass * accel,
        retro_thrust=mass * retro,
        rcs_thrust=mass * lateral,
        max_torque=[inertia[0] * ang_accel[0], inertia[1] * ang_accel[1], inertia[2] * ang_accel[2]],
    )
