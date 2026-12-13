#!/usr/bin/env python3
"""Energy-maneuverability (EM) envelopes of the four ship classes, from the simulation config (stdlib only).

Usage: python3 analysis/em_diagram.py

Boyd and Christie's EM theory compares fighters by their specific excess power and turn performance over
the speed range. In this testbed there is no aerodynamics (no drag, no lift), so:

  * acceleration a = accel (main engine, m/s²), constant up to maxSpeed (× boostMultiplier when boosting);
    time to top speed from rest t = maxSpeed / accel; "specific excess power" P_s = a · V (W/kg = m²/s³);
  * a sustained turn needs a centripetal acceleration V·ω from the lateral thrusters, limited per axis by
    `lateral` and in total by the G limit: a_turn = min(lateral, gLimit · g), and for the crewed fighter by
    the pilot's sustained tolerance (CONFIG.pilot.tolerance, in g);
  * attitude rate limits the turn at low speed: ω(V) = min(pitchRate, a_turn / V); the corner speed, where
    the two limits meet, is V* = a_turn / pitchRate; turn radius r = V / ω.

This is the "Act" capability of each loop in the OODA analysis (FINDINGS §31).
"""

import math
import os
import re
from dataclasses import dataclass

G = 9.81
"""Standard gravity (m/s²), the unit of the G limit and the pilot's tolerance."""
HERE = os.path.dirname(os.path.abspath(__file__))
CLASSES = ("player", "enemy", "drone", "locust")
"""The ship classes in the order of their make_flight_params calls in python/swarmwars/config.py."""
NAMES = {"player": "crewed fighter", "enemy": "raider", "drone": "wing drone", "locust": "locust"}


def read_text(path: str) -> str:
    """Return the text of the file at path (local, not labdata's, so this script needs only the stdlib)."""
    with open(path) as fh:
        return fh.read()


def _camel(name: str) -> str:
    """Return a snake_case keyword as the camelCase spec name (max_speed → maxSpeed)."""
    head, *rest = name.split("_")
    return head + "".join(w.title() for w in rest)


def flight_params() -> dict[str, dict[str, float]]:
    """Return {class: {spec: number}} parsed from the make_flight_params(...) calls of the config.

    The calls in python/swarmwars/config.py are matched to CLASSES in file order; keywords are named as the
    specs (maxSpeed, gLimit, …). The vector specs inertia and ang_accel are dropped (only scalar specs are
    kept). The crewed fighter also gets pilotTolerance (g), from CONFIG["pilot"]["tolerance"], if present.
    """
    src = read_text(os.path.join(HERE, "..", "python", "swarmwars", "config.py"))
    blocks = re.findall(r"make_flight_params\((.*?)\)", src, re.S)
    out: dict[str, dict[str, float]] = {}
    for name, body in zip(CLASSES, blocks):
        body = re.sub(r"inertia=\[[^\]]*\]|ang_accel=\[[^\]]*\]", "", body)
        out[name] = {_camel(k): float(v) for k, v in re.findall(r"(\w+)=\s*([\d.]+)", body)}
    tol = re.search(r'"pilot": \{"tolerance": ([\d.]+)', src)
    if tol:
        out["player"]["pilotTolerance"] = float(tol.group(1))
    return out


@dataclass(frozen=True)
class Envelope:
    """The derived EM quantities of one ship class (SI units: m/s, m/s², rad/s, m, s)."""

    accel: float
    """Main-engine acceleration (m/s²)."""
    v_max: float
    """Top speed (m/s)."""
    v_boost: float
    """Top speed while boosting (m/s)."""
    a_turn: float
    """Largest sustained centripetal acceleration (m/s²): the least of lateral thrust, G limit and pilot."""
    pitch_rate: float
    """Attitude-rate limit (rad/s)."""

    def omega(self, v: float) -> float:
        """Return the sustained turn rate (rad/s) at speed v (m/s): min(pitchRate, a_turn / v)."""
        return min(self.pitch_rate, self.a_turn / v)

    @property
    def t_top(self) -> float:
        """Time from rest to top speed (s)."""
        return self.v_max / self.accel

    @property
    def g_turn(self) -> float:
        """The sustained turn acceleration in g."""
        return self.a_turn / G

    @property
    def corner(self) -> float:
        """Corner speed V* = a_turn / pitchRate (m/s), where the two turn limits meet."""
        return self.a_turn / self.pitch_rate

    @property
    def omega_max(self) -> float:
        """Sustained turn rate at top speed (rad/s)."""
        return self.omega(self.v_max)

    @property
    def radius_max(self) -> float:
        """Turn radius at top speed (m)."""
        return self.v_max / self.omega(self.v_max)

    @property
    def reverse_max(self) -> float:
        """Time for a 180° turn at top speed (s)."""
        return math.pi / self.omega(self.v_max)

    @property
    def ps_max(self) -> float:
        """Specific excess power at top speed, P_s = a · V (W/kg)."""
        return self.accel * self.v_max


def envelope(p: dict[str, float]) -> Envelope:
    """Return the EM envelope of one class from its flight specs."""
    a_turn = min(p["lateral"], p["gLimit"] * G)
    if p.get("pilotTolerance"):
        a_turn = min(a_turn, p["pilotTolerance"] * G)
    return Envelope(
        accel=p["accel"],
        v_max=p["maxSpeed"],
        v_boost=p["maxSpeed"] * p["boostMultiplier"],
        a_turn=a_turn,
        pitch_rate=p["pitchRate"],
    )


def main() -> None:
    """Print the EM table, ω(V) samples and the pairwise turn-rate ratios that matter for the swarm fight."""
    P = flight_params()
    E = {k: envelope(P[k]) for k in CLASSES}
    print("EM envelopes (no drag, no lift: thrust-limited acceleration, RCS/G/pilot-limited sustained turns)")
    print(
        f"   {'class':<15} {'accel':>7} {'top speed':>10} {'to top':>7} {'turn accel':>11} {'corner':>8}"
        f" {'ω at top':>10} {'radius':>8} {'180° turn':>10} {'P_s at top':>11}"
    )
    for k in CLASSES:
        e = E[k]
        print(
            f"   {NAMES[k]:<15} {e.accel:>5.0f} m/s² {e.v_max:>5.0f} m/s {e.t_top:>5.1f} s"
            f" {e.a_turn:>5.0f} ({e.g_turn:.1f} g) {e.corner:>5.0f} m/s {math.degrees(e.omega_max):>6.1f} °/s"
            f" {e.radius_max:>5.0f} m {e.reverse_max:>7.1f} s {e.ps_max / 1000:>7.1f} kW/kg"
        )
    print("\n   Sustained turn rate ω(V) in °/s:")
    speeds = (25, 50, 75, 100, 125, 150, 175)
    print(f"   {'class':<15}" + "".join(f"{v:>7} m/s" for v in speeds))
    for k in CLASSES:
        print(f"   {NAMES[k]:<15}" + "".join(f"{math.degrees(E[k].omega(v)):>11.1f}" for v in speeds))
    print("\n   Turn-rate ratio at each class's own top speed (> 1: the first out-turns the second):")
    for a, b in (("drone", "locust"), ("player", "locust"), ("drone", "enemy"), ("player", "enemy")):
        print(f"   {NAMES[a]} / {NAMES[b]}: {E[a].omega_max / E[b].omega_max:.2f}")


if __name__ == "__main__":
    main()
