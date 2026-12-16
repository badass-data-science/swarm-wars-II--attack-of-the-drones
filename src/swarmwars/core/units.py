"""Metric (SI) formatting for displays (port of src/core/units.js). The simulation itself is SI."""

from __future__ import annotations

from . import npmath
from .jsnum import js_round, js_str, to_fixed


def fmt_distance(m: float) -> str:
    """Format meters as "850 m" or "1.25 km" (one decimal from 10 km)."""
    if abs(m) >= 1000:
        return f"{to_fixed(m / 1000, 1 if m >= 10000 else 2)} km"
    return f"{js_str(js_round(m))} m"


def fmt_speed(mps: float) -> str:
    """Format a speed in m/s."""
    return f"{js_str(js_round(mps))} m/s"


def fmt_accel(mps2: float) -> str:
    """Format an acceleration in m/s²."""
    return f"{js_str(js_round(mps2))} m/s²"


def fmt_g(g: float) -> str:
    """Format a load factor in g, one decimal."""
    return f"{to_fixed(g, 1)} g"


def fmt_mass(kg: float) -> str:
    """Format a mass in kg, or t from 1000 kg."""
    return f"{to_fixed(kg / 1000, 1)} t" if kg >= 1000 else f"{js_str(js_round(kg))} kg"


def fmt_force(n: float) -> str:
    """Format a force in N, kN or MN."""
    if n >= 1e6:
        return f"{to_fixed(n / 1e6, 2)} MN"
    if n >= 1000:
        return f"{js_str(js_round(n / 1000))} kN"
    return f"{js_str(js_round(n))} N"


def fmt_angle(rad: float) -> str:
    """Format radians as whole degrees."""
    return f"{js_str(js_round((rad * 180) / npmath.PI))}°"
