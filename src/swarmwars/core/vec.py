"""Vectors and quaternions with the exact arithmetic of Three.js r170.

The JavaScript simulation does its vector math through Three.js. Floating-point results depend
on the order of operations, so each method here repeats the Three.js formula term for term
(for example ``divide_scalar`` multiplies by ``1/s`` rather than dividing, as Three.js does).
That keeps Python trajectories bit-identical to JavaScript ones. Methods mutate in place and
return ``self`` so chains read like the JavaScript (``v.copy(a).sub(b).normalize()``).

Only the methods the simulation uses are ported; add more by copying the Three.js formula.
"""

from __future__ import annotations

import sys

from . import npmath


class Vec3:
    """A mutable 3-vector (Three.js ``Vector3``)."""

    __slots__ = ("x", "y", "z")

    def __init__(self, x: float = 0.0, y: float = 0.0, z: float = 0.0) -> None:
        """Create the vector (x, y, z); default zero."""
        self.x = x
        self.y = y
        self.z = z

    def __repr__(self) -> str:
        """Return the constructor call that rebuilds this vector."""
        return f"Vec3({self.x!r}, {self.y!r}, {self.z!r})"

    def set(self, x: float, y: float, z: float) -> Vec3:
        """Set the components; returns self."""
        self.x = x
        self.y = y
        self.z = z
        return self

    def copy(self, v: Vec3) -> Vec3:
        """Copy another vector's components into this one; returns self."""
        self.x = v.x
        self.y = v.y
        self.z = v.z
        return self

    def clone(self) -> Vec3:
        """Return a new vector with the same components."""
        return Vec3(self.x, self.y, self.z)

    def to_list(self) -> list[float]:
        """Return [x, y, z]."""
        return [self.x, self.y, self.z]

    def add(self, v: Vec3) -> Vec3:
        """Add v in place (self += v); return self."""
        self.x += v.x
        self.y += v.y
        self.z += v.z
        return self

    def sub(self, v: Vec3) -> Vec3:
        """Subtract v in place (self −= v); return self."""
        self.x -= v.x
        self.y -= v.y
        self.z -= v.z
        return self

    def add_vectors(self, a: Vec3, b: Vec3) -> Vec3:
        """Set self to a + b; return self."""
        self.x = a.x + b.x
        self.y = a.y + b.y
        self.z = a.z + b.z
        return self

    def sub_vectors(self, a: Vec3, b: Vec3) -> Vec3:
        """Set self to a − b; return self."""
        self.x = a.x - b.x
        self.y = a.y - b.y
        self.z = a.z - b.z
        return self

    def add_scaled_vector(self, v: Vec3, s: float) -> Vec3:
        """Add v scaled by s in place (self += v·s); return self."""
        self.x += v.x * s
        self.y += v.y * s
        self.z += v.z * s
        return self

    def multiply_scalar(self, s: float) -> Vec3:
        """Scale in place (self *= s); return self."""
        self.x *= s
        self.y *= s
        self.z *= s
        return self

    def divide_scalar(self, s: float) -> Vec3:
        """Divide in place by multiplying by 1/s, as Three.js does (not by dividing); return self."""
        # JavaScript's 1 / 0 is ±Infinity, where Python raises ZeroDivisionError: give the IEEE result
        # explicitly.
        return self.multiply_scalar(1 / s if s != 0 else npmath.copysign(npmath.INF, s))

    def negate(self) -> Vec3:
        """Negate in place (self = −self); return self."""
        self.x = -self.x
        self.y = -self.y
        self.z = -self.z
        return self

    def dot(self, v: Vec3) -> float:
        """Return self · v."""
        return self.x * v.x + self.y * v.y + self.z * v.z

    def length_sq(self) -> float:
        """Return |self|²."""
        return self.x * self.x + self.y * self.y + self.z * self.z

    def length(self) -> float:
        """Return |self|."""
        # math.sqrt is correctly rounded on both sides (IEEE 754 requires it), so it may be used here; the
        # transcendental functions go through jsmath instead.
        return npmath.sqrt(self.x * self.x + self.y * self.y + self.z * self.z)

    def normalize(self) -> Vec3:
        """Scale to unit length (a zero vector stays zero); returns self."""
        return self.divide_scalar(self.length() or 1)

    def set_length(self, s: float) -> Vec3:
        """Scale to length s; returns self."""
        return self.normalize().multiply_scalar(s)

    def distance_to_squared(self, v: Vec3) -> float:
        """Return |self − v|²."""
        dx = self.x - v.x
        dy = self.y - v.y
        dz = self.z - v.z
        return dx * dx + dy * dy + dz * dz

    def distance_to(self, v: Vec3) -> float:
        """Return |self − v|."""
        return npmath.sqrt(self.distance_to_squared(v))

    def lerp(self, v: Vec3, alpha: float) -> Vec3:
        """Move toward v by the fraction alpha; returns self."""
        self.x += (v.x - self.x) * alpha
        self.y += (v.y - self.y) * alpha
        self.z += (v.z - self.z) * alpha
        return self

    def angle_to(self, v: Vec3) -> float:
        """Return the angle between self and v in radians (π/2 if either is zero)."""
        # Three.js r170: clamp the cosine to [−1, 1] before acos, because rounding can push |cos θ| just past
        # 1 for (anti)parallel vectors.
        denominator = npmath.sqrt(self.length_sq() * v.length_sq())
        if denominator == 0:
            return npmath.PI / 2
        theta = self.dot(v) / denominator
        return npmath.acos(max(-1.0, min(1.0, theta)))

    def cross_vectors(self, a: Vec3, b: Vec3) -> Vec3:
        """Set self to the cross product a × b; return self."""
        ax, ay, az = a.x, a.y, a.z
        bx, by, bz = b.x, b.y, b.z
        self.x = ay * bz - az * by
        self.y = az * bx - ax * bz
        self.z = ax * by - ay * bx
        return self

    def cross(self, v: Vec3) -> Vec3:
        """Set self to the cross product self × v; return self."""
        return self.cross_vectors(self, v)

    def apply_axis_angle(self, axis: Vec3, angle: float) -> Vec3:
        """Rotate by angle (rad) about the unit vector axis; returns self."""
        return self.apply_quaternion(_q_axis.set_from_axis_angle(axis, angle))

    def apply_quaternion(self, q: Quat) -> Vec3:
        """Rotate by the unit quaternion q (Three.js r170 formula: v + 2w(q×v) + 2q×(q×v)); returns self."""
        vx, vy, vz = self.x, self.y, self.z
        qx, qy, qz, qw = q.x, q.y, q.z, q.w
        # t = 2 (q_vec × v); then v' = v + w·t + q_vec × t. Same terms, same order as Three.js.
        tx = 2 * (qy * vz - qz * vy)
        ty = 2 * (qz * vx - qx * vz)
        tz = 2 * (qx * vy - qy * vx)
        self.x = vx + qw * tx + qy * tz - qz * ty
        self.y = vy + qw * ty + qz * tx - qx * tz
        self.z = vz + qw * tz + qx * ty - qy * tx
        return self


class Quat:
    """A mutable quaternion (Three.js ``Quaternion``), components x, y, z (vector part) and w."""

    __slots__ = ("x", "y", "z", "w")

    def __init__(self, x: float = 0.0, y: float = 0.0, z: float = 0.0, w: float = 1.0) -> None:
        """Create the quaternion (x, y, z, w); default the identity rotation."""
        self.x = x
        self.y = y
        self.z = z
        self.w = w

    def __repr__(self) -> str:
        """Return the constructor call that rebuilds this quaternion."""
        return f"Quat({self.x!r}, {self.y!r}, {self.z!r}, {self.w!r})"

    def set(self, x: float, y: float, z: float, w: float) -> Quat:
        """Set the components; returns self."""
        self.x = x
        self.y = y
        self.z = z
        self.w = w
        return self

    def copy(self, q: Quat) -> Quat:
        """Copy another quaternion; returns self."""
        self.x = q.x
        self.y = q.y
        self.z = q.z
        self.w = q.w
        return self

    def clone(self) -> Quat:
        """Return a new quaternion with the same components."""
        return Quat(self.x, self.y, self.z, self.w)

    def to_list(self) -> list[float]:
        """Return [x, y, z, w]."""
        return [self.x, self.y, self.z, self.w]

    def length(self) -> float:
        """Return the quaternion norm."""
        return npmath.sqrt(self.x * self.x + self.y * self.y + self.z * self.z + self.w * self.w)

    def normalize(self) -> Quat:
        """Scale to unit norm (zero becomes the identity); returns self."""
        n = self.length()
        # A zero quaternion has no direction: Three.js resets it to the identity rather than dividing by zero.
        if n == 0:
            self.x = 0.0
            self.y = 0.0
            self.z = 0.0
            self.w = 1.0
        else:
            # Multiply by the reciprocal (one division), as Three.js does; dividing each component would round
            # differently.
            n = 1 / n
            self.x = self.x * n
            self.y = self.y * n
            self.z = self.z * n
            self.w = self.w * n
        return self

    def invert(self) -> Quat:
        """Conjugate (the inverse of a unit quaternion, as in Three.js); returns self."""
        self.x *= -1
        self.y *= -1
        self.z *= -1
        return self

    def multiply_quaternions(self, a: Quat, b: Quat) -> Quat:
        """Set self to the quaternion product a ⊗ b; return self."""
        ax, ay, az, aw = a.x, a.y, a.z, a.w
        bx, by, bz, bw = b.x, b.y, b.z, b.w
        self.x = ax * bw + aw * bx + ay * bz - az * by
        self.y = ay * bw + aw * by + az * bx - ax * bz
        self.z = az * bw + aw * bz + ax * by - ay * bx
        self.w = aw * bw - ax * bx - ay * by - az * bz
        return self

    def multiply(self, q: Quat) -> Quat:
        """Post-multiply in place (self = self ⊗ q); return self."""
        return self.multiply_quaternions(self, q)

    def premultiply(self, q: Quat) -> Quat:
        """Pre-multiply in place (self = q ⊗ self); return self."""
        return self.multiply_quaternions(q, self)

    def set_from_axis_angle(self, axis: Vec3, angle: float) -> Quat:
        """Set to the rotation by angle (rad) about the unit vector axis; returns self."""
        half = angle / 2
        s = npmath.sin(half)
        self.x, self.y, self.z, self.w = axis.x * s, axis.y * s, axis.z * s, npmath.cos(half)
        return self

    def set_from_euler_yxz(self, x: float, y: float, z: float) -> Quat:
        """Set from Euler angles in order 'YXZ' (Three.js setFromEuler)."""
        c1 = npmath.cos(x / 2)
        c2 = npmath.cos(y / 2)
        c3 = npmath.cos(z / 2)
        s1 = npmath.sin(x / 2)
        s2 = npmath.sin(y / 2)
        s3 = npmath.sin(z / 2)
        self.x = s1 * c2 * c3 + c1 * s2 * s3
        self.y = c1 * s2 * c3 - s1 * c2 * s3
        self.z = c1 * c2 * s3 - s1 * s2 * c3
        self.w = c1 * c2 * c3 + s1 * s2 * s3
        return self

    def identity(self) -> Quat:
        """Set to the identity rotation; returns self."""
        self.x, self.y, self.z, self.w = 0.0, 0.0, 0.0, 1.0
        return self

    def set_from_look_at(self, eye: Vec3, target: Vec3, up: Vec3) -> Quat:
        """Set to the rotation whose −Z axis points from eye to target; return self.

        Three.js Matrix4.lookAt followed by Quaternion.setFromRotationMatrix.
        """
        # Build the rotation matrix of Matrix4.lookAt: z points from target to eye (the camera looks down −Z),
        # x = up × z, y = z × x.
        z = Vec3().sub_vectors(eye, target)
        # eye == target: no direction, so look along +Z as Three.js does.
        if z.length_sq() == 0:
            z.z = 1
        z.normalize()
        x = Vec3().cross_vectors(up, z)
        # up parallel to the view direction: nudge z slightly so the cross product is defined (Three.js's
        # fix).
        if x.length_sq() == 0:
            if abs(up.z) == 1:
                z.x += 0.0001
            else:
                z.z += 0.0001
            z.normalize()
            x.cross_vectors(up, z)
        x.normalize()
        y = Vec3().cross_vectors(z, x)
        # The columns of the rotation matrix are the basis vectors x, y, z (mRC = row R, column C).
        m11, m12, m13 = x.x, y.x, z.x
        m21, m22, m23 = x.y, y.y, z.y
        m31, m32, m33 = x.z, y.z, z.z
        # Quaternion.setFromRotationMatrix (Shoemake): branch on the largest diagonal term for numerical
        # stability.
        trace = m11 + m22 + m33
        if trace > 0:
            s = 0.5 / npmath.sqrt(trace + 1.0)
            self.w = 0.25 / s
            self.x = (m32 - m23) * s
            self.y = (m13 - m31) * s
            self.z = (m21 - m12) * s
        elif m11 > m22 and m11 > m33:
            s = 2.0 * npmath.sqrt(1.0 + m11 - m22 - m33)
            self.w = (m32 - m23) / s
            self.x = 0.25 * s
            self.y = (m12 + m21) / s
            self.z = (m13 + m31) / s
        elif m22 > m33:
            s = 2.0 * npmath.sqrt(1.0 + m22 - m11 - m33)
            self.w = (m13 - m31) / s
            self.x = (m12 + m21) / s
            self.y = 0.25 * s
            self.z = (m23 + m32) / s
        else:
            s = 2.0 * npmath.sqrt(1.0 + m33 - m11 - m22)
            self.w = (m21 - m12) / s
            self.x = (m13 + m31) / s
            self.y = (m23 + m32) / s
            self.z = 0.25 * s
        return self

    def set_from_unit_vectors(self, v_from: Vec3, v_to: Vec3) -> Quat:
        """Set to the shortest rotation taking unit vector v_from to unit vector v_to; returns self."""
        # r = 1 + cos θ between the vectors; near 0 the vectors are opposite and the cross product vanishes.
        r = v_from.dot(v_to) + 1
        if r < sys.float_info.epsilon:  # opposite vectors: any perpendicular axis
            r = 0
            if abs(v_from.x) > abs(v_from.z):
                self.x, self.y, self.z, self.w = -v_from.y, v_from.x, 0.0, r
            else:
                self.x, self.y, self.z, self.w = 0.0, -v_from.z, v_from.y, r
        else:
            # Otherwise the quaternion (v_from × v_to, 1 + cos θ), normalised below, is the half-angle
            # rotation.
            self.x = v_from.y * v_to.z - v_from.z * v_to.y
            self.y = v_from.z * v_to.x - v_from.x * v_to.z
            self.z = v_from.x * v_to.y - v_from.y * v_to.x
            self.w = r
        return self.normalize()


# Scratch quaternion for apply_axis_angle (module-level, like the JavaScript's, to avoid allocating per call).
_q_axis = Quat()


class Body:
    """Position and attitude of a simulated object.

    The parts of a Three.js ``Object3D`` that the simulation uses.
    """

    __slots__ = ("position", "quaternion")

    def __init__(self) -> None:
        """Create a body at the origin with the identity attitude."""
        self.position = Vec3()
        self.quaternion = Quat()
