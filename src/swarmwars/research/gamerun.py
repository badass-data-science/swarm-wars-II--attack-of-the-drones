"""Fly the game's own combat scenario with an AI pilot, once per seed and arm (the "game" jobs).

Ported from the gameOpening devtest (tests/devtests.js at 3dd4889), which ran these jobs in the browser
(FINDINGS §35-§38). Each run is the combat scenario (waves.py) with an adaptive wing of 8 drones and the
player's ship flown by FighterAI (skill 0.6, as the Swarm Lab leader), until wave `waves` is cleared, the
pilot dies, or `cap` seconds pass. Rows keep the browser's field names, so the analysis scripts read them
unchanged.
"""

from __future__ import annotations

from collections.abc import Callable
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from typing import Any
from urllib.parse import parse_qsl

from ..ai.fighter_ai import FighterAI
from ..core import npmath
from ..core.jsnum import js_round, to_fixed
from ..game.game import Game

# Older defaults a game job can restore (Swarm Lab keys), and keys its arms set anyway.
ERA_KEYS = ("splitNewContact", "splitNewAxis", "maxAxes", "swarmExit", "flockSnapshot", "wingSnapshot")
ARM_KEYS = ("openingHold", "openingHoldMode", "retaskLead")


def parse_query(query: str) -> dict[str, Any]:
    """Return the options of a game job's query.

    seeds, seedBase; arms "h:mode[:lead]" (opening hold h s in that mode, and a dead-time compensation lead
    speed in m/s); comms; retask (re-tasking delay, s); exit (swarm-trigger hysteresis, m; default: the
    game's); waves; cap (s); trace=1 (per-second samples, raider kills and hold episodes); difficulty.
    set=key:value,… (and eraAfter=, as scripts/reproduce.py writes them) restores older defaults, ERA_KEYS.
    """
    q = dict(parse_qsl(query, keep_blank_values=True))
    arms = []
    for a in q.get("arms", "0:0,6:1,6:2").split(","):
        v = [float(x) for x in a.split(":")] + [0.0, 0.0]
        arms.append({"h": _num(v[0]), "m": _num(v[1]), "v": _num(v[2])})
    era: dict[str, float] = {}
    for k in ("set", "eraAfter"):
        for kv in q.get(k, "").split(","):
            key, _, value = kv.partition(":")
            if not key or key in ARM_KEYS:
                continue
            if key not in ERA_KEYS:
                raise ValueError(f"game jobs cannot set {key}")
            era[key] = float(value)
    return {
        "era": era,
        "seeds": int(q.get("seeds", "2")),
        "base": int(q.get("seedBase", "34000")),
        "arms": arms,
        "comms": q.get("comms", "ideal"),
        "retask": float(q.get("retask", "0")),
        "exit": float(q["exit"] or "0") if "exit" in q else None,
        "waves": int(q.get("waves", "3")),
        "cap": float(q.get("cap", "300")),
        "trace": q.get("trace") == "1",
        "difficulty": q.get("difficulty"),
    }


def _num(x: float) -> float | int:
    """Return x as an int when it is whole, as JavaScript writes it."""
    return int(x) if x == int(x) else x


def _fixed(x: float, digits: int = 2) -> float | int:
    """Return x rounded as JavaScript's ``+x.toFixed(digits)``."""
    return _num(float(to_fixed(x, digits)))


def restore(game: Game, era: dict[str, float]) -> None:
    """Set the older defaults in era on the run's wing and on any locust flock in the world."""
    sq = game.squad
    assert sq is not None
    if "splitNewContact" in era:
        sq.split_threat["newContact"] = era["splitNewContact"]
    if "splitNewAxis" in era:
        sq.split_threat["newAxis"] = era["splitNewAxis"]
    if "maxAxes" in era:
        sq.max_axes = int(era["maxAxes"])
    if "swarmExit" in era:
        sq.swarm_exit = era["swarmExit"]
    if "wingSnapshot" in era:
        sq.separation_snapshot = bool(era["wingSnapshot"])
    if "flockSnapshot" in era:
        for ship in game.world.ships:
            if ship.kind == "locust":
                ship.controller.flock.p["snapshot"] = bool(era["flockSnapshot"])


def fly(o: dict[str, Any], run: tuple[int, dict[str, Any]]) -> dict[str, Any]:
    """Return the row of one run: run is (seed, arm), o the job's options (parse_query)."""
    seed, arm = run
    game = Game(seed=seed)
    if o["difficulty"]:
        game.difficulty_id = o["difficulty"]
    game.settings["autonomy"] = "adaptive"
    game.settings["comms"] = o["comms"]
    game.start_game({"scenario": "combat", "wing": 8, "overrides": {"seed": seed}})
    w, sq, p, sc = game.world, game.squad, game.player, game.scenario
    assert sq is not None and p is not None and sc is not None
    restore(game, o["era"])
    sq.opening_hold, sq.opening_hold_mode = arm["h"], arm["m"]
    sq.retask_delay, sq.retask_lead_speed = o["retask"], arm["v"]
    if o["exit"] is not None:
        sq.swarm_exit = o["exit"]
    p.controller = FighterAI(world=w, skill=0.6, rng_key="leader")

    decisions: list[dict[str, Any]] = []
    samples: list[list[Any]] = []
    kills: list[dict[str, Any]] = []
    hold_log: list[dict[str, Any]] = []
    state: dict[str, Any] = {"order": sq.order, "damage": 0.0}

    def on_auto(e: dict[str, Any]) -> None:
        """Log an automation decision."""
        decisions.append({"t": _fixed(w.time), "from": state["order"], "to": e["command"]})
        state["order"] = e["command"]

    def on_damage(e: dict[str, Any]) -> None:
        """Add up the damage to the player's ship."""
        if e["ship"] is p:
            state["damage"] += e["amount"]

    def raiders() -> list[Any]:
        """Return the live hostiles that are not locusts."""
        return [h for h in w.hostiles_of(p.team) if h.alive and h.kind != "locust"]

    def nearest() -> int | None:
        """Return the nearest raider's distance to the player (m, rounded), or None."""
        r = raiders()
        return int(js_round(min(h.position.distance_to(p.position) for h in r))) if r else None

    def on_destroyed(e: dict[str, Any]) -> None:
        """Log a raider's death: when, by whom, how far from the player."""
        ship, source = e["ship"], e.get("source")
        if ship.team == p.team or ship.kind == "locust":
            return
        by = "pilot" if source is p else "drone" if source and source in sq.drones else "other"
        kills.append(
            {"t": _fixed(w.time), "by": by, "r": int(js_round(ship.position.distance_to(p.position)))}
        )

    offs: list[Callable[[], None]] = [
        w.events.on("squadAuto", on_auto),
        w.events.on("shipDamaged", on_damage),
    ]
    if o["trace"]:
        offs.append(w.events.on("shipDestroyed", on_destroyed))
    holds, was_held, next_sample = 0, False, 0
    while p.alive and w.time < o["cap"] and not (sc.wave >= o["waves"] and sc.state == "break"):
        game.sim_step(1 / 60)
        if "flockSnapshot" in o["era"]:  # each wave brings a new flock
            restore(game, {"flockSnapshot": o["era"]["flockSnapshot"]})
        held = sq._opening_t0 is not None
        if held and not was_held:
            holds += 1
            if o["trace"]:
                hold_log.append({"t0": _fixed(w.time), "r0": nearest(), "wave": sc.wave})
        if not held and was_held and o["trace"]:
            hold_log[-1].update(t1=_fixed(w.time), r1=nearest())
        was_held = held
        if o["trace"] and w.time >= next_sample:
            next_sample += 1
            alive = [d for d in sq.drones if d.alive]
            hold_fires = sum(getattr(d.controller, "hold_fires", 0) or 0 for d in sq.drones)
            spread = (
                int(js_round(npmath.mean([d.position.distance_to(p.position) for d in alive])))
                if alive
                else None
            )
            samples.append(
                [_fixed(state["damage"], 1), nearest(), spread, len(raiders()), sc.wave, hold_fires]
            )
    for off in offs:
        off()
    cleared = sc.wave >= o["waves"] and sc.state == "break"
    row: dict[str, Any] = {
        "seed": seed,
        "h": arm["h"],
        "mode": arm["m"],
        "lead": arm["v"],
        "exit": _num(sq.swarm_exit),
        "outcome": "loss" if not p.alive else "cleared" if cleared else "timeout",
        "time": _fixed(w.time),
        "leaderDamage": _fixed(state["damage"]),
        "dronesLost": sum(1 for d in sq.drones if not d.alive),
        "wave": sc.wave,
        "holds": holds,
        "decisions": decisions,
        "retasks": sq.retasks,
    }
    if o["trace"]:
        row.update(samples=samples, kills=kills, holdLog=hold_log)
    return row


def run_game_job(query: str, jobs: int = 1) -> list[dict[str, Any]]:
    """Return one row per seed and arm of a game job's query, in that order, using `jobs` processes."""
    o = parse_query(query)
    runs = [(o["base"] + i, arm) for i in range(1, o["seeds"] + 1) for arm in o["arms"]]
    if jobs <= 1:
        return [fly(o, r) for r in runs]
    with ProcessPoolExecutor(max_workers=jobs) as pool:
        return list(pool.map(partial(fly, o), runs))
