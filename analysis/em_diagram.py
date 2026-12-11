#!/usr/bin/env python3
"""Energy-maneuverability (EM) envelopes of the four ship classes, from src/config.js (stdlib only).

  python3 analysis/em_diagram.py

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

G = 9.81
HERE = os.path.dirname(os.path.abspath(__file__))
CLASSES = ("player", "enemy", "drone", "locust")
NAMES = {"player": "crewed fighter", "enemy": "raider", "drone": "wing drone", "locust": "locust"}


def read_text(path):
    """The text of the file at path (the file is closed afterwards)."""
    with open(path) as fh:
        return fh.read()


def flight_params():
    """{class: {spec: number}} parsed from the makeFlightParams({...}) blocks of src/config.js, in file order."""
    src = read_text(os.path.join(HERE, "..", "src", "config.js"))
    blocks = re.findall(r"makeFlightParams\(\{(.*?)\}\)", src, re.S)
    out = {}
    for name, body in zip(CLASSES, blocks):
        body = re.sub(r"inertia: \[[^\]]*\]|angAccel: \[[^\]]*\]", "", body)
        out[name] = {k: float(v) for k, v in re.findall(r"(\w+):\s*([\d.]+)", body)}
    tol = re.search(r"pilot: \{ tolerance: ([\d.]+)", src)
    out["player"]["pilotTolerance"] = float(tol.group(1)) if tol else None
    return out


def envelope(p):
    """Derived EM quantities for one class (dict)."""
    a_turn = min(p["lateral"], p["gLimit"] * G)
    if p.get("pilotTolerance"):
        a_turn = min(a_turn, p["pilotTolerance"] * G)
    v_max, v_boost = p["maxSpeed"], p["maxSpeed"] * p["boostMultiplier"]

    def omega(v):
        return min(p["pitchRate"], a_turn / v)

    return {
        "accel": p["accel"],
        "v_max": v_max,
        "v_boost": v_boost,
        "t_top": v_max / p["accel"],
        "a_turn": a_turn,
        "g_turn": a_turn / G,
        "corner": a_turn / p["pitchRate"],
        "omega_max": omega(v_max),
        "radius_max": v_max / omega(v_max),
        "reverse_max": math.pi / omega(v_max),
        "omega_boost": omega(v_boost),
        "radius_boost": v_boost / omega(v_boost),
        "ps_max": p["accel"] * v_max,
        "omega": omega,
    }


def main():
    """Print the EM table, ω(V) samples and the pairwise turn-rate ratios that matter for the swarm fight."""
    P = flight_params()
    E = {k: envelope(P[k]) for k in CLASSES}
    print("EM envelopes (no drag, no lift: thrust-limited acceleration, RCS/G/pilot-limited sustained turns)")
    print(
        f"   {'class':<15} {'accel':>7} {'top speed':>10} {'to top':>7} {'turn accel':>11} {'corner':>8} {'ω at top':>10} {'radius':>8} {'180° turn':>10} {'P_s at top':>11}"
    )
    for k in CLASSES:
        e = E[k]
        print(
            f"   {NAMES[k]:<15} {e['accel']:>5.0f} m/s² {e['v_max']:>5.0f} m/s {e['t_top']:>5.1f} s {e['a_turn']:>5.0f} ({e['g_turn']:.1f} g)"
            f" {e['corner']:>5.0f} m/s {math.degrees(e['omega_max']):>6.1f} °/s {e['radius_max']:>5.0f} m {e['reverse_max']:>7.1f} s {e['ps_max'] / 1000:>7.1f} kW/kg"
        )
    print("\n   Sustained turn rate ω(V) in °/s:")
    speeds = (25, 50, 75, 100, 125, 150, 175)
    print(f"   {'class':<15}" + "".join(f"{v:>7} m/s" for v in speeds))
    for k in CLASSES:
        print(f"   {NAMES[k]:<15}" + "".join(f"{math.degrees(E[k]['omega'](v)):>11.1f}" for v in speeds))
    print("\n   Turn-rate ratio at each class's own top speed (> 1: the first out-turns the second):")
    for a, b in (("drone", "locust"), ("player", "locust"), ("drone", "enemy"), ("player", "enemy")):
        print(f"   {NAMES[a]} / {NAMES[b]}: {E[a]['omega_max'] / E[b]['omega_max']:.2f}")


if __name__ == "__main__":
    main()
