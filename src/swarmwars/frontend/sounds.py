"""Synthesized sound effects (the browser's audio/AudioEngine.js), as NumPy waveforms filtered with SciPy.

The browser builds each sound live from WebAudio oscillators, noise, biquad filters and exponential envelopes.
Here each one is rendered once to a WAV clip with the same recipe; per-play variation (pitch, gain, stereo
pan) is applied at playback (audio.py). Filters whose cutoff sweeps over time are run in short blocks, each
with its own biquad coefficients and the filter state carried over. Cosmetic only (NumPy's generator, never
the simulation's random streams).
"""

from __future__ import annotations

import hashlib
import io
from pathlib import Path

import numpy as np
from scipy import signal
from scipy.io import wavfile

SR = 44100
_rng = np.random.default_rng(12345)


def _t(dur: float) -> np.ndarray:
    """Return sample times 0..dur s."""
    return np.arange(int(dur * SR)) / SR


def env(n: int, attack: float, peak: float, dur: float) -> np.ndarray:
    """Return WebAudio's exponential attack–decay: 0.0001 → peak at `attack` s → 0.0001 at `dur` s, then 0."""
    t = np.arange(n) / SR
    rise = 0.0001 * (peak / 0.0001) ** np.clip(t / attack, 0, 1)
    fall = peak * (0.0001 / peak) ** np.clip((t - attack) / (dur - attack), 0, 1)
    out = np.where(t < attack, rise, fall)
    out[t > dur] = 0
    return out


def sweep(f0: float, f1: float, ramp: float, n: int) -> np.ndarray:
    """Return an exponential frequency ramp f0 → f1 over `ramp` s, then held.

    As WebAudio's exponentialRampToValueAtTime.
    """
    t = np.arange(n) / SR
    return f0 * (f1 / f0) ** np.clip(t / ramp, 0, 1)


def osc(kind: str, freq: np.ndarray | float, n: int) -> np.ndarray:
    """Return an oscillator following a frequency (Hz, per sample).

    Wave shapes: 'sine', 'square', 'sawtooth', 'triangle'.
    """
    f = np.broadcast_to(np.asarray(freq, dtype=float), (n,))
    phase = np.cumsum(f) / SR % 1.0
    if kind == "sine":
        return np.sin(2 * np.pi * phase)
    if kind == "square":
        return np.where(phase < 0.5, 1.0, -1.0)
    if kind == "sawtooth":
        return 2 * phase - 1
    return 1 - 4 * np.abs(phase - 0.5)  # triangle


def noise(n: int) -> np.ndarray:
    """Return white noise in −1..1."""
    return _rng.uniform(-1, 1, n)


def biquad(
    x: np.ndarray, kind: str, freq: np.ndarray | float, q: float = 0.7071, block: int = 256
) -> np.ndarray:
    """Filter x with a WebAudio-style biquad ('lowpass' or 'bandpass').

    A time-varying cutoff runs block by block.
    """
    f = np.broadcast_to(np.asarray(freq, dtype=float), (len(x),))
    out = np.empty_like(x)
    zi = np.zeros(2)
    for i in range(0, len(x), block):
        fc = min(float(f[i]), SR * 0.45)
        if kind == "lowpass":
            b, a = signal.iirfilter(2, fc, btype="lowpass", ftype="butter", fs=SR)
        else:
            b, a = signal.iirpeak(fc, q, fs=SR)
        out[i : i + block], zi = signal.lfilter(b, a, x[i : i + block], zi=zi)
    return out


# ---------------------------------------------------------------------- the sounds (AudioEngine.js recipes)
def laser() -> np.ndarray:
    """Return the laser sound: a square wave 1400 → 180 Hz in 0.12 s.

    Low-passed at 3.5 kHz, 0.14 s envelope (gain applied at playback).
    """
    n = int(0.16 * SR)
    x = osc("square", sweep(1400, 180, 0.12, n), n)
    return biquad(x, "lowpass", 3500) * env(n, 0.005, 1.0, 0.14)


def explosion() -> np.ndarray:
    """Noise low-passed 1800 → 80 Hz over 1.4 s, plus a sine boom 90 → 25 Hz."""
    n = int(1.7 * SR)
    rumble = biquad(noise(n), "lowpass", sweep(1800, 80, 1.4, n)) * env(n, 0.01, 1.0, 1.6)
    boom = osc("sine", sweep(90, 25, 0.8, n), n) * env(n, 0.01, 0.9, 0.9)
    return rumble + boom


def thump() -> np.ndarray:
    """Distant flak: noise low-passed 700 → 90 Hz over 0.35 s."""
    n = int(0.45 * SR)
    return biquad(noise(n), "lowpass", sweep(700, 90, 0.35, n)) * env(n, 0.005, 1.0, 0.4)


def hit(shield: bool) -> np.ndarray:
    """Impact: band-passed noise at 2.4 kHz (shield) or low-passed at 600 Hz (hull)."""
    n = int(0.3 * SR)
    x = biquad(noise(n), "bandpass", 2400, q=4) if shield else biquad(noise(n), "lowpass", 600)
    return x * env(n, 0.003, 0.35 if shield else 0.6, 0.25)


def blip(freq: float, dur: float, kind: str = "sine") -> np.ndarray:
    """Return a short tone with the exponential envelope."""
    n = int((dur + 0.02) * SR)
    return osc(kind, freq, n) * env(n, 0.005, 1.0, dur)


def missile_launch() -> np.ndarray:
    """Noise band-passed 400 → 2500 Hz over 0.6 s."""
    n = int(1.0 * SR)
    return biquad(noise(n), "bandpass", sweep(400, 2500, 0.6, n), q=1.5) * env(n, 0.02, 0.5, 0.9)


def engine() -> np.ndarray:
    """Engine loop (2 s): noise low-passed at 300 Hz plus a 55 Hz sawtooth low-passed at 200 Hz.

    Pitch and level follow throttle and afterburner at playback.
    """
    n = 2 * SR
    x = biquad(noise(n), "lowpass", 300) + 0.08 * 4 * biquad(osc("sawtooth", 55, n), "lowpass", 200)
    fade = np.minimum(1, np.minimum(np.arange(n), n - 1 - np.arange(n)) / 400)  # seamless loop
    return x * fade


def lock_tone() -> np.ndarray:
    """Lock tone loop: a 1 kHz square wave (rate sets 800/1050/1200 Hz at playback)."""
    return osc("square", 1000, SR // 2) * 0.5


# Blips the game plays (freq, dur, kind): waves, lock, proposals, wing orders, lessons, gates.
BLIPS = [
    (440, 0.25, "triangle"),
    (880, 0.3, "triangle"),
    (1300, 0.1, "square"),
    (990, 0.08, "triangle"),
    (1500, 0.05, "sine"),
    (1900, 0.05, "sine"),
    (660, 0.15, "triangle"),
    (990, 0.2, "triangle"),
    *[(880 + 80 * k, 0.1, "sine") for k in range(1, 7)],
]


def blip_name(freq: float, dur: float, kind: str) -> str:
    """Return the clip name of a blip."""
    return f"blip-{kind}-{freq:g}-{dur:g}"


def catalogue() -> dict[str, np.ndarray]:
    """Return every clip by name, normalized to a peak of 0.9."""
    clips = {
        "laser": laser(),
        "explosion": explosion(),
        "thump": thump(),
        "hit-shield": hit(True),
        "hit-hull": hit(False),
        "missile": missile_launch(),
        "engine": engine(),
        "lock": lock_tone(),
    }
    for f, d, k in BLIPS:
        clips[blip_name(f, d, k)] = blip(f, d, k)
    return {k: 0.9 * v / max(1e-9, float(np.abs(v).max())) for k, v in clips.items()}


def write_clips(directory: Path) -> dict[str, Path]:
    """Render the catalogue to 16-bit WAV files in `directory`; return their paths.

    Rendered once per version of this module.
    """
    version = hashlib.sha1(Path(__file__).read_bytes()).hexdigest()[:10]
    d = directory / version
    names = [
        "laser",
        "explosion",
        "thump",
        "hit-shield",
        "hit-hull",
        "missile",
        "engine",
        "lock",
        *[blip_name(*b) for b in BLIPS],
    ]
    paths = {n: d / f"{n}.wav" for n in names}
    if all(p.exists() for p in paths.values()):
        return paths
    d.mkdir(parents=True, exist_ok=True)
    for name, x in catalogue().items():
        buf = io.BytesIO()
        wavfile.write(buf, SR, (x * 32767).astype(np.int16))
        paths[name].write_bytes(buf.getvalue())
    return paths
