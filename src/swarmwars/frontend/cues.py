"""Which sound and callout each game event makes, over audio.Audio and voice.Voice.

The browser's Game._wireEvents, onWaveStarted, onWaveCleared, onSquadCommand and _voiceWarnings. Cosmetic: it
only listens.
"""

from __future__ import annotations

from typing import Any

from ..core.vec import Vec3
from .audio import Audio
from .voice import Voice

PROPOSAL_WORDS = {
    "attack": "attack",
    "defend": "defend you",
    "screen": "screen",
    "formUp": "form up",
    "recall": "regroup",
}
RADIO = {
    "squadAttack": "Wing copies. Engaging your target.",
    "squadDefend": "Copy. Covering you.",
    "squadRecall": "Copy. Weapons hold, regrouping.",
}


class Cues:
    """Subscribes to a game's world events and presentation cues; plays sounds and speaks callouts."""

    def __init__(self, game: Any, audio: Audio, voice: Voice) -> None:
        """Subscribe to game's events; play its sounds on audio and its callouts on voice."""
        self.game = game
        self.audio = audio
        self.voice = voice
        self.shake = 0.0  # camera shake 0..1 (read by the app, decays there)
        self._laser_pan = 0.35
        self._warn = {"shields": False, "hull": False}
        self._pending: list[tuple[float, float]] = []  # delayed blips (due time on the world clock, freq)
        # Simulation events (the browser's camelCase names) and the handler that sounds each one.
        handlers = {
            "laserFired": self._on_laser_fired,
            "boltHit": self._on_bolt_hit,
            "shipDestroyed": self._on_ship_destroyed,
            "missileFired": self._on_missile_fired,
            "flakBurst": self._on_flak_burst,
            "missileLocked": self._on_missile_locked,
            "shipCollided": self._on_ship_collided,
            "locustDetonated": self._on_locust_detonated,
            "squadProposal": self._on_squad_proposal,
            "pilotGLOC": self._on_pilot_gloc,
        }
        ev = game.world.events
        for name, handler in handlers.items():
            ev.on(name, handler)
        game.on_cue = self._cue

    # ------------------------------------------------------------------ helpers
    def _pan(self, pos: Vec3) -> float:
        """Stereo pan (−1 left … 1 right) of a world position as heard from the cockpit."""
        p = self.game.player
        if p is None:
            return 0.0
        v = p.to_local(Vec3(), pos)
        return max(-1.0, min(1.0, v.x / (abs(v.z) + abs(v.x) + 1)))

    def _player_live(self) -> bool:
        """Return whether the player is in a live run (sounds of the fight are heard)."""
        return self.game.player is not None

    # ------------------------------------------------------------------ world events
    def _on_laser_fired(self, e: dict[str, Any]) -> None:
        """Play a laser shot: the player's alternate left and right; others fade with distance.

        Shots more than 1.5 km away are silent.
        """
        p = self.game.player
        if e["ship"] is p:
            self._laser_pan = -self._laser_pan
            self.audio.laser(self._laser_pan, 0.12, 1)
        elif p is not None:
            d = e["ship"].distance_to(p)
            if d < 1500:
                self.audio.laser(self._pan(e["ship"].position), 0.1 * min(1, 200 / (d + 1)), 0.7)

    def _on_bolt_hit(self, e: dict[str, Any]) -> None:
        """Play a hit and shake the cockpit when a bolt hits the player (less when the shield takes it)."""
        if e["ship"] is self.game.player:
            self.audio.hit(e["shieldHit"])
            self.shake = min(1.0, self.shake + (0.25 if e["shieldHit"] else 0.5))

    def _on_ship_destroyed(self, e: dict[str, Any]) -> None:
        """Play an explosion, louder and with shake when close; announce a lost drone on the radio."""
        p = self.game.player
        s = e["ship"]
        if p is None:
            return
        d = 0.0 if s is p else s.distance_to(p)
        self.audio.explosion(min(1, 400 / (d + 50)), self._pan(s.position))
        if d < 400:
            self.shake = min(1.0, self.shake + 0.4)
        if s.kind == "drone" and s is not p:
            self.voice.say(f"{s.name} is down.", key="droneLost", cooldown=3, priority=1, kind="radio")

    def _on_missile_fired(self, e: dict[str, Any]) -> None:
        """Play the missile-launch sound."""
        self.audio.missile_launch()

    def _on_flak_burst(self, e: dict[str, Any]) -> None:
        """Play a flak burst's thump, panned and fading with distance (silent beyond 900 m)."""
        p = self.game.player
        if p is not None:
            d = e["position"].distance_to(p.position)
            if d < 900:
                self.audio.thump(min(0.25, 60 / (d + 40)), self._pan(e["position"]))

    def _on_missile_locked(self, e: dict[str, Any]) -> None:
        """Play the lock tone; say "Lock" when the player locks on."""
        self.audio.blip(1300, 0.1, 0.1, "square")
        if e["ship"] is self.game.player:
            self.voice.say("Lock", cooldown=2, priority=1)

    def _on_ship_collided(self, e: dict[str, Any]) -> None:
        """Shake the cockpit hard and play a hit when the player collides."""
        if e["ship"] is self.game.player:
            self.shake = 1.0
            self.audio.hit(False)

    def _on_locust_detonated(self, e: dict[str, Any]) -> None:
        """Shake the cockpit and call "Impact!" when a locust detonates on the player."""
        if e["target"] is self.game.player:
            self.shake = min(1.0, self.shake + 0.6)
            self.voice.say("Impact!", key="impact", priority=2, cooldown=3)

    def _on_squad_proposal(self, e: dict[str, Any]) -> None:
        """Announce an automation proposal on the radio (veto: it runs in five seconds unless overridden)."""
        words = PROPOSAL_WORDS.get(e["command"], e["command"])
        text = f"Wing will {words} in five." if e["mode"] == "veto" else f"Wing requests {words}."
        self.voice.say(text, key="proposal", priority=2, cooldown=1, kind="radio")
        self.audio.blip(990, 0.08, 0.1, "triangle")

    def _on_pilot_gloc(self, e: dict[str, Any]) -> None:
        """Silence the voice while the player is unconscious (G-LOC)."""
        if e["ship"] is self.game.player:
            self.voice.cancel()

    # ------------------------------------------------------------------ presentation cues
    def _cue(self, cue: str, info: dict[str, Any]) -> None:
        """Sounds for game-layer cues with no world event."""
        if cue == "waveStarted":
            self.voice.say(
                "Warning. Swarm inbound." if info["locusts"] else f"Wave {info['wave']}. Bandits inbound.",
                priority=2,
            )
            self.audio.blip(440, 0.25, 0.15, "triangle")
        elif cue == "waveCleared":
            self.voice.say("Area clear. Rearming.", priority=1, kind="radio")
            self.audio.blip(880, 0.3, 0.12, "triangle")
        elif cue == "squadCommand":
            radio = RADIO.get(info["command"]) or (
                f"Forming {info['formation']}." if info["command"] == "squadFormUp" else None
            )
            if radio:
                self.voice.say(radio, key="wing", priority=2, cooldown=0.5, kind="radio")
            self.audio.blip(1500, 0.05, 0.08, "sine")
            self._pending.append((self.game.world.time + 0.07, 1900))
        elif cue == "lessonStarted":
            self.audio.blip(660, 0.15, 0.12, "triangle")
        elif cue == "lessonPassed":
            self.audio.blip(990, 0.2, 0.12, "triangle")
        elif cue == "gatePassed":
            self.audio.blip(880 + 80 * info["gate"], 0.1, 0.12, "sine")

    # ------------------------------------------------------------------ per frame
    def update(self, dt: float, hud: dict[str, Any]) -> None:
        """Update continuous sounds and edge-triggered warnings, once per frame.

        `hud` carries incoming (missiles) and bounds.
        """
        g = self.game
        p = g.player
        now = g.world.time
        # Play the delayed tones that have come due, then keep only those still pending.
        for _due, f in [x for x in self._pending if x[0] <= now]:
            self.audio.blip(f, 0.05, 0.08, "sine")
        self._pending = [x for x in self._pending if x[0] > now]
        self.shake = max(0.0, self.shake - dt * 2)
        active = p is not None and p.alive and g.mode == "playing"
        tg = g.targeting
        self.audio.update(
            active,
            p.controls.throttle if p is not None else 0,
            bool(p is not None and p.flight.boosting),
            tg.lock if tg is not None else 0,
            bool(tg is not None and tg.locked),
            hud["incoming"],
        )
        if not active or p is None:
            return
        shields_down = p.shield < 1
        if shields_down and not self._warn["shields"]:
            self.voice.say("Shields down", priority=2)
        self._warn["shields"] = shields_down
        hull_crit = p.hull / p.max_hull < 0.3
        if hull_crit and not self._warn["hull"]:
            self.voice.say("Warning. Hull critical.", priority=3)
        self._warn["hull"] = hull_crit
        if p.pilot is not None and p.pilot.strain > 0.6:
            self.voice.say("Over G. Over G.", key="overg", priority=3, cooldown=5)
        if hud["incoming"] > 0:
            self.voice.say("Missile. Missile.", key="missile", priority=3, cooldown=4)
        if hud["bounds"]["out"]:
            self.voice.say(f"Leaving {hud['bounds']['label']}.", key="bounds", priority=1, cooldown=12)
