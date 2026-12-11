"""Human pilot G-tolerance model, linear and first-order (port of src/flight/Pilot.js).

Felt specific force in the body frame (space has no gravity, so felt G equals the ship's
acceleration): Gz = a_y/g0 (+ pushes the pilot into the seat), Gx = −a_z/g0 (forward,
"eyeballs in"), Gy = a_x/g0 (lateral).

Effective load (weights reflect human tolerance by axis)::

    L = max(Gz, 0) + kNeg·max(−Gz, 0) + kX·|Gx| + kY·|Gy|

Strain S (0..1+) integrates linearly::

    dS/dt = (L − Ltol)/τ_onset   when L > Ltol
    dS/dt = −1/τ_recover          otherwise

Greyout as S rises; G-LOC (unconscious, no control) at S ≥ 1 for ``glocDuration`` seconds,
then strain resets to ``glocRecoverTo``. Negative G uses a separate redout accumulator with
the same structure. Parameter keys stay camelCase to match CONFIG['pilot'].
"""

from __future__ import annotations

from typing import Any

from ..core.vec import Vec3
from .flight_model import G0

DEFAULTS: dict[str, float] = {
    "tolerance": 6,  # sustainable effective g (with anti-G suit + straining)
    "negTolerance": 2.5,  # sustainable negative g
    "kNeg": 1,
    "kX": 0.25,
    "kY": 0.6,
    "onsetTau": 6,  # g·s of excess load to reach G-LOC (e.g. 1 g over for 6 s)
    "recoverTau": 4,  # seconds to fully recover from S = 1
    "glocDuration": 4,
    "glocRecoverTo": 0.6,
}


class Pilot:
    """G-tolerance state of a crewed ship's pilot.

    ``step`` returns 'gloc' on the tick consciousness is lost.
    """

    def __init__(self, params: dict[str, Any] | None = None) -> None:
        """Create a rested, conscious pilot; params override DEFAULTS."""
        self.p: dict[str, Any] = {**DEFAULTS, **(params or {})}
        self.strain = 0.0  # positive-G strain 0..1
        self.redout = 0.0  # negative-G strain 0..1
        self.gloc = 0.0  # remaining seconds unconscious
        self.load = 0.0
        self.gz = 0.0
        self.gx = 0.0
        self.gy = 0.0

    def reset(self) -> None:
        """Return to a rested, conscious pilot."""
        self.strain = 0.0
        self.redout = 0.0
        self.gloc = 0.0
        self.load = 0.0
        self.gz = 0.0
        self.gx = 0.0
        self.gy = 0.0

    @property
    def conscious(self) -> bool:
        """Return True unless in G-LOC."""
        return self.gloc <= 0

    @property
    def capacity(self) -> float:
        """Return 0..1, how much the pilot can act (degrades near G-LOC)."""
        # Full capacity up to S = 0.85, then falling linearly to 0.4 at S = 1 (greyout); none while
        # unconscious.
        return 0.0 if self.gloc > 0 else 1 - max(0.0, self.strain - 0.85) * 4

    def step(self, body_force: Vec3, mass: float, dt: float) -> str | None:
        """Integrate strain for one tick under the body-frame force.

        Return 'gloc' on the tick G-LOC begins, else None.
        """
        p = self.p
        # Body frame: +Y up (through the seat), −Z forward, +X right. Specific force per unit mass, in g.
        gz = body_force.y / mass / G0
        gx = -body_force.z / mass / G0
        gy = body_force.x / mass / G0
        self.gz = gz
        self.gx = gx
        self.gy = gy
        # Positive-G load, with forward and lateral G weighted by kX and kY; negative G (redout) is tracked
        # separately.
        pos = max(gz, 0.0) + p["kX"] * abs(gx) + p["kY"] * abs(gy)
        neg = max(-gz, 0.0)
        self.load = pos + neg * p["kNeg"]

        # While unconscious the strain is frozen; on waking it drops to glocRecoverTo, not to zero.
        if self.gloc > 0:
            self.gloc -= dt
            if self.gloc <= 0:
                self.strain = p["glocRecoverTo"]
            return None
        tol = p["tolerance"]
        # Explicit Euler step of dS/dt (see the module docstring), floored at 0 below.
        self.strain += ((pos - tol) / p["onsetTau"]) * dt if pos > tol else -dt / p["recoverTau"]
        ntol = p["negTolerance"]
        self.redout += ((neg - ntol) / p["onsetTau"]) * dt if neg > ntol else -dt / p["recoverTau"]
        self.strain = max(0.0, self.strain)
        self.redout = max(0.0, self.redout)
        # Either accumulator reaching 1 means G-LOC for glocDuration s.
        if self.strain >= 1 or self.redout >= 1:
            self.gloc = p["glocDuration"]
            self.strain = 1.0
            self.redout = min(self.redout, 1)
            return "gloc"
        return None
