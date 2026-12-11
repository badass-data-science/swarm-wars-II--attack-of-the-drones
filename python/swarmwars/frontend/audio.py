"""Sound playback through Panda3D (OpenAL): the browser's AudioEngine API over clips rendered by sounds.py.

One-shot sounds come from small pools (a sound can overlap itself); pitch is the playback rate, stereo pan the
balance. The engine and the lock tone loop and are adjusted every frame (update).
"""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any

from panda3d.core import Filename

from . import sounds


class Audio:
    """Sound effects; silent (every method a no-op) if no audio device is available."""

    def __init__(self, base: Any, cache: Path, volume: float = 0.6) -> None:
        """Load the sound pools at volume 0..1; sounds are pre-rendered into the cache directory."""
        self.base = base
        self.volume = volume
        mgr = base.sfxManagerList[0] if getattr(base, "sfxManagerList", None) else None
        self.enabled = bool(mgr is not None and mgr.is_valid())
        self.pools: dict[str, list[Any]] = {}
        self._next: dict[str, int] = {}
        if not self.enabled:
            return
        paths = sounds.write_clips(cache)
        sizes = {"laser": 12, "explosion": 6, "thump": 4, "hit-shield": 3, "hit-hull": 3, "missile": 3}
        for name, path in paths.items():
            if name in ("engine", "lock"):
                continue
            self.pools[name] = [
                base.loader.load_sfx(Filename.from_os_specific(str(path))) for _ in range(sizes.get(name, 2))
            ]
            self._next[name] = 0
        self.engine = base.loader.load_sfx(Filename.from_os_specific(str(paths["engine"])))
        self.lock = base.loader.load_sfx(Filename.from_os_specific(str(paths["lock"])))
        for s in (self.engine, self.lock):
            s.set_loop(True)
            s.set_volume(0)
            s.play()
        self._engine_gain = 0.0

    def _play(self, name: str, gain: float, pan: float = 0.0, rate: float = 1.0) -> None:
        """Play the next sound of a pool."""
        if not self.enabled or name not in self.pools:
            return
        pool = self.pools[name]
        i = self._next[name]
        self._next[name] = (i + 1) % len(pool)
        s = pool[i]
        s.stop()
        s.set_volume(max(0.0, min(1.0, gain * self.volume)))
        s.set_balance(max(-1.0, min(1.0, pan)))
        s.set_play_rate(rate)
        s.play()

    def laser(self, pan: float = 0, gain: float = 0.18, pitch: float = 1) -> None:
        """Play a laser shot (pitch 1 for the player, 0.7 for others)."""
        self._play("laser", gain * 3, pan, pitch)

    def explosion(self, gain: float = 0.8, pan: float = 0) -> None:
        """Play an explosion."""
        self._play("explosion", gain, pan)

    def thump(self, gain: float = 0.15, pan: float = 0) -> None:
        """Play a distant flak burst."""
        self._play("thump", gain * 2, pan)

    def hit(self, shield: bool) -> None:
        """Play a hit on the player's shield or hull."""
        self._play("hit-shield" if shield else "hit-hull", 0.35 if shield else 0.6)

    def blip(self, freq: float = 660, dur: float = 0.08, gain: float = 0.12, kind: str = "sine") -> None:
        """Play a tone (one of sounds.BLIPS; others play the nearest pre-rendered one, re-pitched)."""
        name = sounds.blip_name(freq, dur, kind)
        if name in self.pools:
            self._play(name, gain * 2.5)
            return
        f, d, k = min(sounds.BLIPS, key=lambda b: abs(b[0] - freq) + (0 if b[2] == kind else 1e4))
        self._play(sounds.blip_name(f, d, k), gain * 2.5, rate=freq / f)

    def missile_launch(self) -> None:
        """Play a missile leaving the rail."""
        self._play("missile", 0.5)

    def update(
        self,
        active: bool,
        throttle: float = 0,
        boost: bool = False,
        lock: float = 0,
        locked: bool = False,
        incoming: int = 0,
    ) -> None:
        """Update the continuous sounds, once per frame: engine level and pitch, and the lock tone.

        The lock tone beeps slowly while locking, holds while locked and beeps fast for an incoming missile.
        """
        if not self.enabled:
            return
        thr = throttle if active else 0
        target = 0.12 + thr * 0.25 + (0.15 if boost else 0) if active else 0.0
        self._engine_gain += (target - self._engine_gain) * 0.15
        self.engine.set_volume(self._engine_gain * self.volume * 2)
        self.engine.set_play_rate((45 + thr * 35 + (25 if boost else 0)) / 55)
        t = time.monotonic()
        g, f = 0.0, 1000.0
        if active:
            if incoming > 0:
                g, f = (0.07 if (t * 10) % 1 < 0.5 else 0.0), 1200
            elif locked:
                g, f = 0.05, 1050
            elif lock > 0:
                g, f = (0.04 if (t * 5) % 1 < 0.3 else 0.0), 800
        self.lock.set_volume(g * self.volume * 4)
        self.lock.set_play_rate(f / 1000)

    def set_volume(self, v: float) -> None:
        """Master volume 0..1."""
        self.volume = v
