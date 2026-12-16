"""Tests of the simulation, the game layer, the lab and the analysis, with NumPy on its portable code paths.

NumPy picks the code for ``exp``, ``log``, ``tan``, ``atan``, ``asin``, ``acos`` and ``arctan2`` by CPU at run
time. Its AVX-512 versions differ from the others in the last bit for up to 9 % of arguments, and a long
fight amplifies that past the golden files' tolerance. Its other versions (AVX2, SSE) give the same bits as
each other, on NumPy 2.3 and 2.5 alike. So the tests, and ``scripts/rebaseline.py``, which imports this
package before NumPy, turn the AVX-512 code off: every x86 machine then computes the golden outputs alike.
The setting must be made before NumPy is imported (it is read once, at import), and is checked below.
"""

import os
import sys

# Feature names of NumPy 2.3 (AVX512F … AVX512_SPR) and 2.5 (the X86_V4 group); each ignores the other's.
PORTABLE = "AVX512F AVX512CD AVX512_SKX AVX512_CLX AVX512_CNL AVX512_ICL AVX512_SPR X86_V4"
_LATE = "numpy" in sys.modules
if not os.environ.get("NPY_DISABLE_CPU_FEATURES"):
    os.environ["NPY_DISABLE_CPU_FEATURES"] = PORTABLE

import numpy as np  # noqa: E402  (after the setting, which NumPy reads at import)

if _LATE and np._core._multiarray_umath.__cpu_features__.get("AVX512_SKX"):
    raise RuntimeError(
        "NumPy was imported before the tests package, with its AVX-512 code on; the golden tests would "
        f"fail on long runs. Set NPY_DISABLE_CPU_FEATURES='{PORTABLE}' in the environment."
    )
