"""The combat scenario (port of src/game/Waves.js): escalating waves of raiders.

Every third wave brings a locust swarm, growing with the wave number; breaks between waves rearm the player.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING, Any

from ..config import CONFIG
from ..core import npmath
from ..core.jsnum import js_round
from ..core.vec import Quat, Vec3
from ..swarm.flock import Flock

if TYPE_CHECKING:
    from .game import Game

ORIGIN = Vec3()
_dir = Vec3()
_q = Quat()


class Waves:
    """Wave director: break → wave → cleared, with staggered locust groups spawned when due."""

    kind = "combat"

    def __init__(self, game: Game, difficulty: dict[str, Any]) -> None:
        """Create the director for game with the difficulty multipliers; waves start at the first."""
        self.game = game
        self.difficulty = difficulty
        self.reset()

    def reset(self) -> None:
        """Back to wave 0, a 3 s break, nothing pending."""
        self.wave = 0
        self.state = "break"
        self.timer: float = 3
        self.pending: list[tuple[float, Callable[[], Any]]] = []  # (at, spawn), sorted by at
        self.time = 0.0

    def start(self) -> None:
        """Reset; a run's firstWave (study protocols) starts there."""
        self.reset()
        run = self.game.run
        fw = run.get("firstWave") if run else None
        if fw is not None and fw > 1:
            # Start one wave early: the first spawn_wave() then brings wave firstWave.
            self.wave = fw - 1

    @property
    def area(self) -> dict[str, Any]:
        """Play area: warn beyond `radius` of `center`."""
        return {"center": ORIGIN, "radius": CONFIG["arenaRadius"], "label": "combat area"}

    def dispose(self) -> None:
        """Nothing to clean up."""

    def step(self, dt: float) -> None:
        """Spawn pending (staggered) locust groups, then run the break → wave → cleared cycle."""
        g = self.game
        w = g.world
        if g.player is None or not g.player.alive:
            return
        self.time += dt
        # Staggered locust groups due by now, in due-time order.
        while self.pending and self.time >= self.pending[0][0]:
            self.pending.pop(0)[1]()
        if self.state == "break":
            self.timer -= dt
            if self.timer <= 0:
                self.spawn_wave()
        # The wave is cleared when no hostile is alive and no group is still to launch.
        elif len(w.hostiles_of("blue")) == 0 and not self.pending:
            self.state = "break"
            self.timer = CONFIG["waves"]["breakTime"]
            g.on_wave_cleared(self.wave)
            # Study trials that test one engagement end when it is cleared.
            run = g.run
            if run and run.get("endAfterWave") and self.wave >= (run.get("firstWave") or 1):
                g.end_run("cleared")

    def spawn_wave(self) -> None:
        """Spawn the next wave 1.8–2.6 km ahead of the player within a random cone (CONFIG waves)."""
        g = self.game
        rng = g.world.rng
        cfg = CONFIG["waves"]
        player = g.player
        assert player is not None
        self.wave += 1
        self.state = "fighting"
        d = self.difficulty
        # Wave size grows by perWave per wave up to the difficulty's max; skill grows 0.07 per wave up to
        # skillCap.
        n = min(d["max"], d["first"] + d["perWave"] * (self.wave - 1))
        skill = min(d["skillCap"], 0.3 + 0.07 * self.wave + (d.get("skillBonus") or 0))
        # Spawn as a group in a sector roughly ahead of the player.
        # A random bearing within ±0.4 rad of elevation and ±1.2 rad of azimuth from the player's nose (Euler
        # YXZ in the player's frame).
        ex = rng.range(-0.4, 0.4)
        ey = rng.range(-1.2, 1.2)
        _q.set_from_euler_yxz(ex, ey, 0).premultiply(player.quaternion)
        center = (
            Vec3(0, 0, -1)
            .apply_quaternion(_q)
            .multiply_scalar(rng.range(cfg["spawnMin"], cfg["spawnMax"]))
            .add(player.position)
        )
        # Every third wave is a swarm wave: half the raiders (at least one) plus locusts.
        swarm_wave = self.wave % 3 == 0
        raiders = max(1, npmath.floor(n / 2)) if swarm_wave else n
        for i in range(raiders):
            pos = rng.unit_vector(_dir).multiply_scalar(rng.range(60, 350)).add(center)
            g.spawn_enemy(pos, skill, self.wave, i)
        locusts = 0
        if swarm_wave:
            # Every 3rd wave: a locust swarm from a different bearing.
            # 8 + 4 per wave locusts, at most 36, halved on Trainee (the only setting with enemyDamage < 1).
            locusts = int(min(36, js_round((8 + 4 * self.wave) * (0.5 if d["enemyDamage"] < 1 else 1))))
            # Optional multi-axis swarm (run.swarm = {axes, stagger, mainShare, locusts}; the Swarm Lab's
            # geometry): group k's centre is the swarm centre rotated about the player's vertical by k·360°/K
            # and launches k·stagger s late; locust i joins group i mod K, or a main group of mainShare·N with
            # the rest spread.
            sw = g.run.get("swarm") if g.run else None
            if sw and sw.get("locusts"):
                locusts = int(sw["locusts"])
            flock = Flock(g.world)
            # The swarm comes from a wider sector than the raiders: ±2.5 rad of azimuth.
            ex = rng.range(-0.3, 0.3)
            ey = rng.range(-2.5, 2.5)
            _q.set_from_euler_yxz(ex, ey, 0).premultiply(player.quaternion)
            sc = (
                Vec3(0, 0, -1)
                .apply_quaternion(_q)
                .multiply_scalar(rng.range(cfg["spawnMin"], cfg["spawnMax"]))
                .add(player.position)
            )
            n_axes = int(max(1, js_round(sw.get("axes") or 1))) if sw else 1
            main_share = (sw.get("mainShare") or 0) if sw else 0
            n_main = int(js_round(main_share * locusts)) if sw and main_share > 0 and n_axes > 1 else 0
            rel0 = sc.clone().sub(player.position)
            up = Vec3(0, 1, 0)
            p0 = player.position.clone()
            stagger = (sw.get("stagger") or 0) if sw else 0
            for i in range(locusts):
                k = (0 if i < n_main else 1 + ((i - n_main) % (n_axes - 1))) if n_main else i % n_axes
                # The jitter is drawn for every locust whatever its group, so the rng sequence does not depend
                # on the number of groups.
                jitter = rng.unit_vector(_dir).multiply_scalar(rng.range(10, 120))
                pos = (
                    jitter.add(sc)
                    if k == 0
                    # Group 0 spawns around the drawn centre; group k around that centre rotated k·360°/K
                    # about the vertical through the player.
                    else rel0.clone().apply_axis_angle(up, k * 2 * npmath.PI / n_axes).add(jitter).add(p0)
                )
                at = k * stagger
                if at > 0:
                    # A late group spawns at the position computed now (not relative to where the player will
                    # be).
                    self.pending.append((self.time + at, _spawner(g, flock, pos, i)))
                else:
                    g.spawn_locust(flock, pos, i)
            self.pending.sort(key=lambda e: e[0])
        g.on_wave_started(self.wave, raiders, locusts)


def _spawner(g: Game, flock: Flock, pos: Vec3, i: int) -> Callable[[], Any]:
    """Return a deferred spawn of locust i at pos."""
    return lambda: g.spawn_locust(flock, pos, i)
