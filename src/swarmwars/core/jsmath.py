"""JavaScript's Math functions, bit for bit as the reference browser computes them.

The reference traces come from Chromium 158, whose V8 takes Math.sin, cos, acos, exp, log and atan2
from LLVM libc (V8 src/base/ieee754.cc). LLVM's sin, cos, acos, exp and log are *correctly rounded*:
a fast pass, then Ziv's rounding test and a 128-bit pass when the fast result might round wrongly. So
they return the exact value rounded to the nearest double (no difference from MPFR in 1,000,000 random
arguments per function), and any correctly rounded library reproduces them. Python's ``math`` module
calls glibc, which misses correct rounding in roughly 1 call in 1,000, and a single last-bit
difference, fed into a chaotic dogfight, changes the outcome. These functions use MPFR (through
gmpy2) at double precision, which guarantees correct rounding.

Math.atan2 is not correctly rounded: LLVM's atan2 has no accurate pass and misses in about one argument
pair in a million (found when one Swarm Lab trial in 5,600 diverged), so ``atan2`` repeats LLVM's
algorithm operation for operation and needs no gmpy2. Math.hypot is not correctly rounded either: V8
scales by the largest magnitude and sums squares with Kahan compensation (src/builtins/math.tq).
``hypot`` repeats that algorithm.

Without gmpy2 the functions fall back to ``math`` (``EXACT`` is False): fine for exploring, but
runs then drift from the JavaScript after a few seconds of combat. Arithmetic, ``math.sqrt``,
``math.floor`` and friends are exact in both languages and need no replacement.

Older Chromium versions and Firefox use fdlibm instead, which is not correctly rounded, so the
same seed can play out differently in those browsers (docs/RESEARCH_NOTES.md §3, Browser math).
"""

from __future__ import annotations

import math
import struct
from collections.abc import Callable
from typing import Any

try:
    import gmpy2

    _CTX: Any = gmpy2.context(precision=53, emin=-1073, emax=1024, subnormalize=True)
    EXACT = True
except ImportError:  # pragma: no cover - exercised only without gmpy2
    _CTX = None
    EXACT = False


def _cr1(name: str, fallback: Callable[[float], float]) -> Callable[[float], float]:
    """Return a correctly rounded one-argument function (MPFR), or fallback without gmpy2."""
    if _CTX is None:
        return fallback
    f = getattr(_CTX, name)

    def cr(x: float) -> float:
        """Return f(x) correctly rounded to a double (MPFR evaluates f exactly, then rounds once)."""
        return float(f(x))

    cr.__name__ = name
    cr.__doc__ = f"Return Math.{name}(x), correctly rounded."
    return cr


def _math_log(x: float) -> float:
    """math.log with JavaScript's results outside the domain (−inf at 0, NaN below)."""
    if x > 0 or math.isnan(x):
        return math.log(x)
    return -math.inf if x == 0 else math.nan


def _math_acos(x: float) -> float:
    """math.acos with NaN outside [−1, 1], as in JavaScript."""
    return math.acos(x) if -1 <= x <= 1 else math.nan


def _math_exp(x: float) -> float:
    """math.exp with +inf on overflow, as in JavaScript."""
    try:
        return math.exp(x)
    except OverflowError:
        return math.inf


sin = _cr1("sin", math.sin)
cos = _cr1("cos", math.cos)
tan = _cr1("tan", math.tan)
asin = _cr1("asin", lambda x: math.asin(x) if -1 <= x <= 1 else math.nan)
acos = _cr1("acos", _math_acos)
atan = _cr1("atan", math.atan)
exp = _cr1("exp", _math_exp)
log = _cr1("log", _math_log)


# ---------------------------------------------------------------------------------------------- atan2
# Math.atan2 is LLVM libc's atan2 (llvm-project libc/src/__support/math/atan2.h), which V8 calls from
# base::ieee754::atan2. It evaluates atan in double-double arithmetic and rounds hi + lo once, without the
# correct-rounding fallback LLVM's sin, cos, acos, exp and log have, so about one argument pair in a million
# comes out one unit in the last place from the correctly rounded value. Chromium's x86-64 build has no FMA,
# so products use Dekker's splitting. Checked against Chromium 158 on 3,000,000 pairs (special values,
# subnormals, extreme ratios, near-halfway cases): no difference.

_F64 = struct.Struct("<d")
_U64 = struct.Struct("<Q")
_H = float.fromhex
_ABS = 0x7FFFFFFFFFFFFFFF
_INF_BITS = 0x7FF0000000000000

# ATAN_I[i] = atan(i/64) as a double-double (hi, lo), from atan_utils.h.
_ATAN_I: tuple[tuple[float, float], ...] = tuple(
    (_H(hi), _H(lo) if lo != "0.0" else 0.0)
    for hi, lo in (
        ("0x0p+0", "0.0"),
        ("0x1.fff555bbb729bp-7", "-0x1.220c39d4dff5p-61"),
        ("0x1.ffd55bba97625p-6", "-0x1.5ec431444912cp-60"),
        ("0x1.7fb818430da2ap-5", "-0x1.86ef8f794f105p-63"),
        ("0x1.ff55bb72cfdeap-5", "-0x1.c934d86d23f1dp-60"),
        ("0x1.3f59f0e7c559dp-4", "0x1.ac4ce285df847p-58"),
        ("0x1.7ee182602f10fp-4", "-0x1.cfb654c0c3d98p-58"),
        ("0x1.be39ebe6f07c3p-4", "0x1.f7b8f29a05987p-58"),
        ("0x1.fd5ba9aac2f6ep-4", "-0x1.cd37686760c17p-59"),
        ("0x1.1e1fafb043727p-3", "-0x1.b485914dacf8cp-59"),
        ("0x1.3d6eee8c6626cp-3", "0x1.61a3b0ce9281bp-57"),
        ("0x1.5c9811e3ec26ap-3", "-0x1.054ab2c010f3dp-58"),
        ("0x1.7b97b4bce5b02p-3", "0x1.347b0b4f881cap-58"),
        ("0x1.9a6a8e96c8626p-3", "0x1.cf601e7b4348ep-59"),
        ("0x1.b90d7529260a2p-3", "0x1.17b10d2e0e5abp-61"),
        ("0x1.d77d5df205736p-3", "0x1.c648d1534597ep-57"),
        ("0x1.f5b75f92c80ddp-3", "0x1.8ab6e3cf7afbdp-57"),
        ("0x1.09dc597d86362p-2", "0x1.62e47390cb865p-56"),
        ("0x1.18bf5a30bf178p-2", "0x1.30ca4748b1bf9p-57"),
        ("0x1.278372057ef46p-2", "-0x1.077cdd36dfc81p-56"),
        ("0x1.362773707ebccp-2", "-0x1.963a544b672d8p-57"),
        ("0x1.44aa436c2af0ap-2", "-0x1.5d5e43c55b3bap-56"),
        ("0x1.530ad9951cd4ap-2", "-0x1.2566480884082p-57"),
        ("0x1.614840309cfe2p-2", "-0x1.a725715711fp-56"),
        ("0x1.6f61941e4def1p-2", "-0x1.c63aae6f6e918p-56"),
        ("0x1.7d5604b63b3f7p-2", "0x1.69c885c2b249ap-56"),
        ("0x1.8b24d394a1b25p-2", "0x1.b6d0ba3748fa8p-56"),
        ("0x1.98cd5454d6b18p-2", "0x1.9e6c988fd0a77p-56"),
        ("0x1.a64eec3cc23fdp-2", "-0x1.24dec1b50b7ffp-56"),
        ("0x1.b3a911da65c6cp-2", "0x1.ae187b1ca504p-56"),
        ("0x1.c0db4c94ec9fp-2", "-0x1.cc1ce70934c34p-56"),
        ("0x1.cde53432c1351p-2", "-0x1.a2cfa4418f1adp-56"),
        ("0x1.dac670561bb4fp-2", "0x1.a2b7f222f65e2p-56"),
        ("0x1.e77eb7f175a34p-2", "0x1.0e53dc1bf3435p-56"),
        ("0x1.f40dd0b541418p-2", "-0x1.a3992dc382a23p-57"),
        ("0x1.0039c73c1a40cp-1", "-0x1.b32c949c9d593p-55"),
        ("0x1.0657e94db30dp-1", "-0x1.d5b495f6349e6p-56"),
        ("0x1.0c6145b5b43dap-1", "0x1.974fa13b5404fp-58"),
        ("0x1.1255d9bfbd2a9p-1", "-0x1.2bdaee1c0ee35p-58"),
        ("0x1.1835a88be7c13p-1", "0x1.c621cec00c301p-55"),
        ("0x1.1e00babdefeb4p-1", "-0x1.928df287a668fp-58"),
        ("0x1.23b71e2cc9e6ap-1", "0x1.c421c9f38224ep-57"),
        ("0x1.2958e59308e31p-1", "-0x1.09e73b0c6c087p-56"),
        ("0x1.2ee628406cbcap-1", "0x1.c5d5e9ff0cf8dp-55"),
        ("0x1.345f01cce37bbp-1", "0x1.1021137c71102p-55"),
        ("0x1.39c391cd4171ap-1", "-0x1.2304331d8bf46p-55"),
        ("0x1.3f13fb89e96f4p-1", "0x1.ecf8b492644fp-56"),
        ("0x1.445065b795b56p-1", "-0x1.f76d0163f79c8p-56"),
        ("0x1.4978fa3269ee1p-1", "0x1.2419a87f2a458p-56"),
        ("0x1.4e8de5bb6ec04p-1", "0x1.4a33dbeb3796cp-55"),
        ("0x1.538f57b89061fp-1", "-0x1.1bb74abda520cp-55"),
        ("0x1.587d81f732fbbp-1", "-0x1.5e5c9d8c5a95p-56"),
        ("0x1.5d58987169b18p-1", "0x1.0028e4bc5e7cap-57"),
        ("0x1.6220d115d7b8ep-1", "-0x1.2b785350ee8c1p-57"),
        ("0x1.66d663923e087p-1", "-0x1.6ea6febe8bbbap-56"),
        ("0x1.6b798920b3d99p-1", "-0x1.a80386188c50ep-55"),
        ("0x1.700a7c5784634p-1", "-0x1.8c34d25aadef6p-56"),
        ("0x1.748978fba8e0fp-1", "0x1.7b2a6165884a1p-59"),
        ("0x1.78f6bbd5d315ep-1", "0x1.406a08980374p-55"),
        ("0x1.7d528289fa093p-1", "0x1.560821e2f3aa9p-55"),
        ("0x1.819d0b7158a4dp-1", "-0x1.bf76229d3b917p-56"),
        ("0x1.85d69576cc2c5p-1", "0x1.6b66e7fc8b8c3p-57"),
        ("0x1.89ff5ff57f1f8p-1", "-0x1.55b9a5e177a1bp-55"),
        ("0x1.8e17aa99cc05ep-1", "-0x1.ec182ab042f61p-56"),
        ("0x1.921fb54442d18p-1", "0x1.1a62633145c07p-55"),
    )
)
_DD_PI = (_H("0x1.921fb54442d18p+1"), _H("0x1.1a62633145c07p-53"))
_DD_PI_2 = (_H("0x1.921fb54442d18p0"), _H("0x1.1a62633145c07p-54"))
_DD_PI_4 = (_H("0x1.921fb54442d18p-1"), _H("0x1.1a62633145c07p-55"))
_DD_3PI_4 = (_H("0x1.2d97c7f3321d2p+1"), _H("0x1.a79394c9e8a0ap-54"))
_DD_ZERO = (0.0, 0.0)
_DD_MZERO = (-0.0, -0.0)
_DD_MPI = (-_DD_PI[0], -_DD_PI[1])
_DD_MPI_2 = (-_DD_PI_2[0], -_DD_PI_2[1])
# Constant term by [x negative][y negative][|x| < |y|] (CONST_ADJ).
_CONST_ADJ = (
    ((_DD_ZERO, _DD_MPI_2), (_DD_MZERO, _DD_MPI_2)),
    ((_DD_MPI, _DD_PI_2), (_DD_MPI, _DD_PI_2)),
)
# Result for a zero or infinite input by [y kind][x kind][x negative], kind 0 zero, 1 finite, 2 infinite.
_EXCEPTS = (
    ((_DD_ZERO, _DD_PI), (_DD_ZERO, _DD_PI), (_DD_ZERO, _DD_PI)),
    ((_DD_PI_2, _DD_PI_2), (_DD_ZERO, _DD_ZERO), (_DD_ZERO, _DD_PI)),
    ((_DD_PI_2, _DD_PI_2), (_DD_PI_2, _DD_PI_2), (_DD_PI_4, _DD_3PI_4)),
)
_SPLIT = float((1 << 27) + 1)  # Dekker's splitter for doubles
_C5 = _H("0x1.999999999999ap-3")  # 1/5
_C3 = _H("0x1.5555555555555p-2")  # 1/3
_C9 = _H("0x1.c71c71c71c71cp-4")  # 1/9
_C7 = _H("0x1.2492492492492p-3")  # 1/7
_TWO52 = 2.0**52


def _bits(x: float) -> int:
    """Return the IEEE 754 bit pattern of a double."""
    return int(_U64.unpack(_F64.pack(x))[0])


def _from_bits(u: int) -> float:
    """Return the double with this bit pattern."""
    return float(_F64.unpack(_U64.pack(u))[0])


_NORM_LO = 2.0**-895  # smallest magnitude with biased exponent ≥ 128 (LLVM's rescaling bound)
_NORM_HI = 2.0**897  # magnitudes from here have biased exponent > 0x7FF − 128


def atan2(y: float, x: float) -> float:
    """Return Math.atan2(y, x) as V8 computes it (LLVM libc's atan2, operation for operation).

    The common case (both magnitudes in [2^-895, 2^897), so no zero, infinity, NaN or rescaling) reads signs,
    order and the exponent difference from float operations, which give the same answers as LLVM's bit tests
    there; every other input takes _atan2_bits, the bit-level transcription.
    """
    ax = abs(x)
    ay = abs(y)
    if ay > ax:
        num, den, recip = ax, ay, 1
    else:
        num, den, recip = ay, ax, 0
    if not (_NORM_LO <= num and den < _NORM_HI):  # also catches NaN (comparisons false)
        return _atan2_bits(y, x)
    x_neg = 1 if x < 0.0 else 0
    y_neg = 1 if y < 0.0 else 0
    final_sign = -1.0 if (x_neg != y_neg) != recip else 1.0
    c_hi, c_lo = _CONST_ADJ[x_neg][y_neg][recip]
    if math.frexp(den)[1] - math.frexp(num)[1] > 54:  # biased exponents differ by the same amount
        return final_sign * c_hi + final_sign * (c_lo + num / den)
    return _atan2_core(num, den, final_sign, c_hi, c_lo)


def _atan2_bits(y: float, x: float) -> float:
    """Return LLVM libc's atan2 for any input, reading signs and exponents from the bit patterns."""
    xb = _bits(x)
    yb = _bits(y)
    x_neg = xb >> 63
    y_neg = yb >> 63
    x_abs = xb & _ABS
    y_abs = yb & _ABS
    recip = 1 if x_abs < y_abs else 0
    min_abs, max_abs = (x_abs, y_abs) if recip else (y_abs, x_abs)
    min_exp = min_abs >> 52
    max_exp = max_abs >> 52
    num = _from_bits(min_abs)
    den = _from_bits(max_abs)
    if max_exp > 0x7FF - 128 or min_exp < 128:
        # Zero, infinite or NaN inputs, or ones close to overflow or underflow.
        if x_abs > _INF_BITS or y_abs > _INF_BITS:
            return math.nan
        x_kind = 0 if x == 0.0 else (2 if x_abs == _INF_BITS else 1)
        y_kind = 0 if y == 0.0 else (2 if y_abs == _INF_BITS else 1)
        if x_kind != 1 or y_kind != 1:
            hi, lo = _EXCEPTS[y_kind][x_kind][x_neg]
            s = -1.0 if y_neg else 1.0
            return s * hi + s * lo  # multiply_add without FMA
        # Rescale by 2^±64 so a subnormal or near-overflow input is normal.
        scale_up = min_exp < 128
        scale_down = max_exp > 0x7FF - 128
        if scale_up:
            num *= 2.0**64
            if not scale_down:
                den *= 2.0**64
        elif scale_down:
            den *= 2.0**-64
            num *= 2.0**-64
        min_exp = _bits(num) >> 52
        max_exp = _bits(den) >> 52
    final_sign = -1.0 if (x_neg != y_neg) != recip else 1.0
    c_hi, c_lo = _CONST_ADJ[x_neg][y_neg][recip]
    if max_exp - min_exp > 54:  # n/d < 2^-53: atan(n/d) = n/d to double precision
        return final_sign * c_hi + final_sign * (c_lo + num / den)
    return _atan2_core(num, den, final_sign, c_hi, c_lo)


def _atan2_core(num: float, den: float, final_sign: float, c_hi: float, c_lo: float) -> float:
    """Return LLVM's atan2 from magnitudes num ≤ den, the result's sign and the constant c_hi + c_lo."""
    # k = round(64·n/d), ties to even (nearest_integer), and atan(n/d) = atan(k/64) + atan(q) with
    # q = (n − d·k/64) / (d + n·k/64), evaluated in double-double.
    t = 64.0 * num / den
    k = (t + _TWO52) - _TWO52
    idx = int(k)
    k *= 2.0**-6
    # num·k and den·k exactly as hi + lo: Dekker's product (double_double.h exact_mult without FMA), inlined;
    # k's split is computed once, since it depends only on k.
    sp = _SPLIT * k
    kh = sp + (k - sp)
    kl = k - kh
    sp = _SPLIT * num
    ah = sp + (num - sp)
    al = num - ah
    nk_hi = num * k
    nk_lo = al * kl + (al * kh + (ah * kl + (ah * kh - nk_hi)))
    sp = _SPLIT * den
    ah = sp + (den - sp)
    al = den - ah
    dk_hi = den * k
    dk_lo = al * kl + (al * kh + (ah * kl + (ah * kh - dk_hi)))
    a = num - dk_hi  # num_dd = exact_add(num − den_k.hi, −den_k.lo)
    n_hi = a - dk_lo
    n_lo = -dk_lo - (n_hi - a)
    d_hi = den + nk_hi  # den_dd = exact_add(den, num_k.hi), then lo += num_k.lo
    d_lo = nk_hi - (d_hi - den) + nk_lo
    # q = num_dd / den_dd (double_double.h div without FMA).
    r = 1.0 / d_hi
    q_hi = n_hi * r
    # d_hi·(−q_hi) and d_lo·(−q_hi) exactly, the same way, splitting −q_hi once.
    mq = -q_hi
    sp = _SPLIT * mq
    bh = sp + (mq - sp)
    bl = mq - bh
    sp = _SPLIT * d_hi
    ah = sp + (d_hi - sp)
    al = d_hi - ah
    p_hi = d_hi * mq
    p_lo = al * bl + (al * bh + (ah * bl + (ah * bh - p_hi)))
    sp = _SPLIT * d_lo
    ah = sp + (d_lo - sp)
    al = d_lo - ah
    l_hi = d_lo * mq
    l_lo = al * bl + (al * bh + (ah * bl + (ah * bh - l_hi)))
    q_lo = r * (((n_hi + p_hi) + p_lo) + ((n_lo + l_hi) + l_lo))
    # atan(q) ≈ q − q³/3 + q⁵/5 − q⁷/7 + q⁹/9 (atan_eval).
    sq = q_hi * q_hi
    c0 = sq * _C5 - _C3
    c1 = sq * _C9 - _C7
    q4 = sq * sq
    d1 = (q4 - sq) * q_lo + q_lo
    at_lo = (sq * q_hi) * (q4 * c1 + c0) + d1
    # r = const + (ATAN_I[idx] + p): double-double additions (Fast2Sum).
    i_hi, i_lo = _ATAN_I[idx]
    s_hi = i_hi + q_hi
    s_lo = q_hi - (s_hi - i_hi)
    s_lo = s_lo + (i_lo + at_lo)
    u_hi = s_hi + s_lo
    u_lo = s_lo - (u_hi - s_hi)
    v_hi = c_hi + u_hi
    v_lo = u_hi - (v_hi - c_hi)
    v_lo = v_lo + (c_lo + u_lo)
    w_hi = v_hi + v_lo
    w_lo = v_lo - (w_hi - v_hi)
    return w_hi * final_sign + w_lo * final_sign


def hypot(*args: float) -> float:
    """Return Math.hypot(...args), as V8 computes it.

    V8 scales by the largest magnitude and sums the squares with Kahan compensation.
    """
    if not args:
        return 0.0
    one_nan = False
    mx = 0.0
    absv = []
    for v in args:
        if math.isnan(v):
            one_nan = True
            absv.append(0.0)
        else:
            a = abs(v)
            absv.append(a)
            if a > mx:
                mx = a
    if mx == math.inf:
        return math.inf
    if one_nan:
        return math.nan
    if mx == 0:
        return 0.0
    total = 0.0
    compensation = 0.0
    for a in absv:
        n = a / mx
        summand = n * n - compensation
        preliminary = total + summand
        compensation = (preliminary - total) - summand
        total = preliminary
    return math.sqrt(total) * mx
