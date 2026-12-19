"""The game's simulation core (port of the simulation side of src/game/Game.js), without a window.

What it keeps from the browser's Game: runs and their recordings, the combat scenario (Waves), the player's
ship and wing, discrete pilot actions (`act`, recorded and replayed), the fixed 60 Hz `sim_step`, scoring,
run results, replays with state-hash verification and counterfactual re-simulation, telemetry, and study
sessions. What it leaves out is presentation: renderer, cockpit, HUD, audio, voice and menus. A front end
subscribes to `world.events` (and `on_message` for the HUD lines the browser shows) and calls `sim_step`.

    g = Game()
    g.start_game({'scenario': 'combat', 'overrides': {'seed': 7, 'wing': 8, 'autonomy': 'adaptive'}})
    while g.mode == 'playing': g.input.axes['pitch'] = 0.3; g.sim_step(1 / 60)
    rec = g.recording                                  # replay it: g.replay(rec) is True when deterministic
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from ..combat.weapons import LaserCannons, MissileRack
from ..config import CONFIG
from ..core import npmath
from ..core.jsnum import to_fixed, u32
from ..core.vec import Vec3
from ..core.world import World
from ..entities.player_controller import Input, PlayerController, ScriptedInput
from ..entities.ship import Ship
from ..entities.targeting import Targeting
from ..research.replay import Recording, RecordingController, ReplayController, control_activity, state_hash
from ..research.study import SCREEN_POLICIES, Study
from ..research.telemetry import Telemetry, iso_now
from ..research.version import sim_version
from ..swarm.flock import Flock
from ..swarm.squad import Squad
from ..world.environment import shared_obstacles
from .factory import create_drone, create_locust, create_raider
from .flight_school import FlightSchool
from .waves import Waves

NATO = [
    "Alpha",
    "Bravo",
    "Charlie",
    "Delta",
    "Echo",
    "Foxtrot",
    "Golf",
    "Hotel",
    "India",
    "Juliet",
    "Kilo",
    "Lima",
]
SIM_ACTIONS = (
    "toggleMap",
    "targetNearest",
    "targetNext",
    "toggleAssist",
    "skipLesson",
    "cyclePolicy",
    "squadAttack",
    "squadDefend",
    "squadFormUp",
    "squadRecall",
)
_origin = Vec3()


def _fx(x: float, d: int) -> float:
    """Return +x.toFixed(d)."""
    return float(to_fixed(x, d))


class Game:
    """Runs, recordings, replays and the fixed-step simulation of the game (combat and Flight School).

    `mode` is 'menu', 'playing', 'dead' (the player was destroyed or the time ran out), 'replay' or
    'studyBreak'.
    """

    def __init__(
        self,
        seed: int | None = None,
        inp: Input | None = None,
        difficulty: str = "normal",
        settings: dict[str, Any] | None = None,
    ) -> None:
        """Create a game with no run started.

        seed: the first fresh mission's seed (None: from the clock). inp: the pilot's input (None: a
        ScriptedInput). difficulty: 'trainee', 'normal' or 'ace'. settings: wing size, autonomy, comms and
        other run options over the defaults.
        """
        self.settings: dict[str, Any] = {
            "wing": 0,
            "autonomy": "manual",
            "comms": "ideal",
            **(settings or {}),
        }
        self.base_seed = u32(seed if seed is not None else 1)
        self.run_index = 0
        self._seed_cursor = (
            self.base_seed
        )  # seed of the next fresh mission; replays, fly-again and study trials don't advance it
        self.world = World(self.base_seed)
        self.world.obstacles = shared_obstacles()
        self._field = self.world.obstacles
        self.spectate: Any = None  # the Swarm Lab Trial being watched
        self.input: Input = inp if inp is not None else ScriptedInput()
        self.telemetry = Telemetry(self.world)
        self.difficulty_id = difficulty
        self.scenario: Any = None
        self.last_start: dict[str, Any] = {"scenario": "combat"}
        self.mode = "menu"
        self.player: Any = None
        self.player_controller: Any = None
        self.targeting: Targeting | None = None
        self.squad: Any = None
        self.study: Study | None = None
        self.run: dict[str, Any] = {}
        self.recording: Recording | None = None
        self.replay_rec: Recording | None = None
        self.last_recording: Recording | None = None
        self.replay_verified: bool | None = None
        self._verified = False
        self._run_ended = False
        self._end_hash_pending = False
        self.stats: dict[str, Any] = {"score": 0, "kills": 0, "shots": 0, "hits": 0}
        self.views = {"map": False}
        # HUD lines (text, colour): the browser shows them; a front end may set this.
        self.on_message: Callable[[str, str], None] = lambda text, colour: None
        # Presentation cues with no world event (wave started, wing order, lesson passed, …): sounds and
        # voice.
        self.on_cue: Callable[[str, dict[str, Any]], None] = lambda cue, info: None
        self._wire_events()

    # ------------------------------------------------------------------ settings
    @property
    def difficulty(self) -> dict[str, Any]:
        """The chosen difficulty preset (CONFIG difficulty)."""
        return CONFIG["difficulty"][self.difficulty_id]

    @property
    def waves(self) -> Any:
        """The combat scenario, or an object with wave 0 outside combat."""
        return self.scenario if self.scenario is not None and self.scenario.kind == "combat" else _NoWaves

    @property
    def next_seed(self) -> int:
        """Seed of the next mission started fresh."""
        return self._seed_cursor

    def set_next_seed(self, n: int) -> None:
        """Choose the seed of the next mission; later missions continue from it (n + 1, n + 2, …)."""
        self._seed_cursor = u32(n)

    # Names of bound controls for lesson texts (input/labels.js in the browser); a front end overrides these.
    def action_label(self, action: str, long: bool = True) -> str | None:
        """Return the name of the control bound to an action on the connected device, or None."""
        return None

    def axis_label(self, axis: str) -> str | None:
        """Return the name of the stick axis bound to an axis action, or None."""
        return None

    def pad_style(self, gp: Any) -> str | None:
        """Return the connected gamepad's style ('dualAction', 'xbox', …), or None."""
        return None

    # ------------------------------------------------------------------ runs
    def start_game(self, opts: dict[str, Any] | None = None) -> None:
        """Start a run.

        opts: {scenario 'combat', wing, overrides (seed, difficulty, autonomy, comms, timeLimit, firstWave,
        swarm, endAfterWave, screenPolicy, policySwitch, policyOrder, …), replay (a Recording)}.
        """
        # No opts: fly the last mission again (fly-again uses the same settings and seed).
        opts = self.last_start if opts is None else opts
        replay: Recording | None = opts.get("replay")
        self.world.obstacles = self._field  # a spectated trial may have run without asteroids
        self.spectate = None
        if replay is None:
            self.last_start = opts
        w = self.world
        if self.scenario is not None:
            self.scenario.dispose()
        w.clear_ships()
        self.run_index += 1
        overrides = opts.get("overrides") or {}
        # A replay takes everything (seed, scenario, wing, …) from the recording's header; a fresh run builds
        # its header from the settings and overrides. simVersion is written last so it always describes this
        # code.
        if replay is not None:
            run = dict(replay.header)
        else:
            school0 = opts.get("scenario") == "school"
            run = {
                "seed": overrides["seed"] if "seed" in overrides else self._seed_cursor,
                "scenario": opts.get("scenario") or "combat",
                "difficulty": self.difficulty_id,
                "wing": opts["wing"] if "wing" in opts else (0 if school0 else self.settings["wing"]),
                "autonomy": self.settings["autonomy"],
                "comms": self.settings["comms"],
                "createdAt": iso_now(),
                **overrides,
                "simVersion": sim_version()["id"],
            }
            # Fresh missions advance the seed cursor; explicit seeds (replays, fly-again, study trials) leave
            # it alone.
            if "seed" not in overrides:
                self._seed_cursor = u32(self._seed_cursor + 1)
        self._run_ended = False
        self._end_hash_pending = False
        self.run = run
        # Restart the world's clock and random numbers: from here the run is a function of the header and the
        # pilot's inputs.
        w.rng.seed(run["seed"])
        w.time = 0
        w.tick = 0
        self.telemetry.reset(
            {
                "run": self.run_index,
                "baseSeed": self.base_seed,
                **run,
                **({"replayOf": replay.header.get("createdAt")} if replay is not None else {}),
                "pageSimVersion": sim_version()["id"],
            }
        )
        self.stats = {"score": 0, "kills": 0, "shots": 0, "hits": 0}
        school = run.get("scenario") == "school"
        # Flight School always uses the trainee settings.
        diff = (
            CONFIG["difficulty"]["trainee"]
            if school
            else CONFIG["difficulty"].get(run.get("difficulty")) or self.difficulty
        )
        self.telemetry.meta["scenario"] = run["scenario"]
        self.telemetry.meta["difficulty"] = "school" if school else run.get("difficulty")

        self.replay_rec = replay
        self.recording = None if replay is not None else Recording(run)
        pc: Any
        # The player is flown by the recorded controls (replay) or by live input that is recorded tick by
        # tick.
        if replay is not None:
            pc = ReplayController(replay.controls)
        else:
            live = PlayerController(self.input)
            live.boost_cfg = CONFIG["player"]["boost"]
            assert self.recording is not None
            pc = RecordingController(live, self.recording)
        player = Ship(
            world=w,
            team="blue",
            kind="player",
            name="You",
            stats=CONFIG["player"],
            controller=pc,
            pilot={
                **CONFIG["pilot"],
                "tolerance": CONFIG["pilot"]["tolerance"] if school else diff["pilotTolerance"],
            },
        )
        player.shield_regen *= diff["playerShieldRegen"]
        # The player starts 800 m behind the origin, flying at 50 m/s toward −Z.
        player.object.position.set(0, 0, 800)
        player.lasers = LaserCannons(CONFIG["player"]["lasers"])  # type: ignore[attr-defined]
        player.missiles = MissileRack(CONFIG["player"]["missiles"])  # type: ignore[attr-defined]
        player.weapons.extend([player.lasers, player.missiles])  # type: ignore[attr-defined]
        player.velocity.set(0, 0, -50)
        w.add_ship(player)
        self.player = player
        self.player_controller = pc
        self.targeting = Targeting(CONFIG["player"]["missiles"])
        self.mode = "replay" if replay is not None else "playing"
        self._verified = False
        self.replay_verified = None
        self.views["map"] = False
        self.scenario = FlightSchool(self) if school else Waves(self, diff)
        self.scenario.start()
        self.squad = None
        if run.get("wing", 0) > 0:
            self.deploy_wing(run["wing"])

    def start_spectate(self, opts: dict[str, Any]) -> Any:
        """Watch a Swarm Lab trial (Game.startSpectate); return it.

        The same deterministic engagement the lab measures, run in this game's world with its AI leader as the
        player. Step it with self.spectate.step(1).
        """
        from ..research.experiment import Trial

        if self.scenario is not None:
            self.scenario.dispose()
        self.scenario = None
        self.replay_rec = None
        self.recording = None
        self.world.obstacles = self._field
        trial = Trial(dict(opts), world=self.world)
        self.spectate = trial
        self.player = trial.leader
        self.squad = trial.squad
        self.player_controller = None
        self.targeting = Targeting(CONFIG["player"]["missiles"])
        self.stats = {"score": 0, "kills": 0, "shots": 0, "hits": 0}
        self.run = {"seed": opts.get("seed"), "spectate": True, "simVersion": sim_version()["id"]}
        self.views["map"] = False
        self.mode = "spectate"
        self.on_message("SWARM LAB TRIAL", "#79c9ff")
        self.on_message(
            f"seed {opts.get('seed')} · {opts.get('drones')} drones · {opts.get('order')} · "
            f"{opts.get('comms') or 'ideal'} comms",
            "#79c9ff",
        )
        return trial

    def to_main_menu(self) -> None:
        """Leave the run for the main menu (Game.toMainMenu).

        Keeps the recording as the last one and clears the ships.
        """
        if self.recording is not None:
            self.last_recording = self.recording
        self.replay_rec = None
        self.recording = None
        self.scenario = None
        self.squad = None
        self.world.clear_ships()
        self.world.obstacles = self._field
        self.spectate = None
        self.study = None
        self.player = None
        self.mode = "menu"

    def fly_again(self) -> None:
        """Fly the current (or last) run's scenario again: same seed and settings, flown fresh."""
        r = self.run
        if not r:
            return
        keep = [
            "seed",
            "difficulty",
            "wing",
            "autonomy",
            "comms",
            "timeLimit",
            "firstWave",
            "swarm",
            "endAfterWave",
            "screenPolicy",
            "policySwitch",
            "policyOrder",
        ]
        self.start_game(
            {"scenario": r.get("scenario") or "combat", "overrides": {k: r[k] for k in keep if k in r}}
        )

    def deploy_wing(self, n: int) -> int:
        """Deploy (or top up to) n drones in formation around the player; return how many were made."""
        w = self.world
        p = self.player
        if self.squad is None:
            sq = Squad(w, p, comms=self.run.get("comms", "ideal"))
            sq.size = n  # type: ignore[attr-defined]
            sq.autonomy = self.run.get("autonomy", "manual")
            # Operator-chosen screen policy (revealed value-of-drones protocol): split screen via the 'value'
            # rule.
            if self.run.get("screenPolicy"):
                sq.screen_split = True
                sq.screen_split_rule = "value"
                sq.screen_policy = self.run["screenPolicy"]
            self.squad = sq
        sq = self.squad
        made = 0
        while len(sq.alive) < n:
            idx = len(sq.drones) + 1
            d = create_drone(w, name=f"Drone {idx}")
            sq.drones = [x for x in sq.drones if x.alive]
            sq.add(d)
            sq.slot_for(d, d.object.position)
            d.object.quaternion.copy(p.quaternion)
            d.velocity.copy(p.velocity)
            w.add_ship(d)
            made += 1
        return made

    def spawn_enemy(self, position: Vec3, skill: float, wave: int, index: int) -> Ship:
        """Create a raider (difficulty-scaled) aimed at the player and add it to the world."""
        d = getattr(self.scenario, "difficulty", None) or self.difficulty
        ship = create_raider(
            self.world,
            position=position,
            look_at=self.player.position,
            skill=skill,
            wave=wave,
            index=index,
            d=d,
            name=f"Raider {NATO[(wave - 1) % len(NATO)]}-{index + 1}",
        )
        self.world.add_ship(ship)
        return ship

    def spawn_locust(self, flock: Flock, position: Vec3, index: int) -> Ship:
        """Create a locust in flock and add it to the world."""
        ship = create_locust(self.world, flock, position=position, look_at=self.player.position, index=index)
        self.world.add_ship(ship)
        return ship

    def on_wave_started(self, wave: int, n: int, locusts: int = 0) -> None:
        """Announce a new wave."""
        self.on_message(f"WAVE {wave}", "#ff5040")
        self.on_message(f"{n} hostile raiders inbound", "#ffc04d")
        self.on_cue("waveStarted", {"wave": wave, "raiders": n, "locusts": locusts})
        if locusts:
            self.on_message(f"SWARM WARNING: {locusts} kamikaze locusts", "#ff5040")

    def on_wave_cleared(self, wave: int) -> None:
        """Reward a cleared wave: score bonus, missiles rearmed, +30 hull, wing resupplied."""
        p = self.player
        self.stats["score"] += 250 * wave
        p.missiles.rearm()
        p.hull = min(p.max_hull, p.hull + 30)
        made = self.deploy_wing(self.squad.size) if self.squad is not None else 0
        self.on_message("WAVE CLEARED", "#7dffc4")
        self.on_message("Missiles rearmed, hull repaired +30", "#79c9ff")
        if made:
            self.on_message(f"WING RESUPPLIED: +{made} DRONES", "#7dffc4")
        self.on_cue("waveCleared", {"wave": wave})

    # ------------------------------------------------------------------ pilot actions
    def act(self, type_: str) -> None:
        """Perform a discrete pilot action: executed and recorded (live), or replayed."""
        p = self.player
        w = self.world
        # Record before executing, at this tick: a replay re-issues the action at the same tick, before the
        # same simulation step, so live and replayed runs stay identical.
        if self.recording is not None and self.mode == "playing":
            self.recording.actions.append({"tick": w.tick, "type": type_})
        assert self.targeting is not None
        if type_ == "toggleMap":
            self.views["map"] = not self.views["map"]
        elif type_ == "targetNearest":
            self.targeting.nearest_to_crosshair(w, p)
        elif type_ == "targetNext":
            self.targeting.cycle(w, p)
        elif type_ == "toggleAssist":
            p.flight.assist = not p.flight.assist
            self.on_message(
                "FLIGHT ASSIST ON" if p.flight.assist else "FLIGHT ASSIST OFF — Newtonian drift",
                "#7dffc4" if p.flight.assist else "#ffc04d",
            )
        elif type_ == "skipLesson":
            skip = getattr(self.scenario, "skip", None)
            if skip is not None:
                skip()
        elif type_ == "cyclePolicy":
            self._cycle_policy()
        # Wing orders (squadAttack, squadDefend, squadFormUp, squadRecall) go to the squad with the current
        # target.
        elif type_.startswith("squad"):
            self.on_squad_command(type_)

    def _cycle_policy(self) -> None:
        """Next screen policy, in the study's display order (only in runs that allow mid-fight switching)."""
        sq = self.squad
        r = self.run
        if sq is None or not r or not r.get("policySwitch") or not sq.screen_policy:
            return
        order = r.get("policyOrder") or [p["id"] for p in SCREEN_POLICIES]
        i = order.index(sq.screen_policy) if sq.screen_policy in order else -1
        sq.set_screen_policy(order[(i + 1) % len(order)])

    def on_squad_command(self, cmd: str) -> None:
        """Squad orders from the pilot."""
        if self.squad is None or not self.squad.alive:
            self.on_message("NO DRONE WING DEPLOYED", "rgba(125,255,196,0.6)")
            return
        assert self.targeting is not None
        ack = self.squad.command(cmd, self.targeting.target)
        self.on_message(f"WING: {ack}", "#7dffc4")
        self.on_cue("squadCommand", {"command": cmd, "formation": self.squad.formation})

    # ------------------------------------------------------------------ events
    def _wire_events(self) -> None:
        """Score the run and end it from world events.

        The browser also drives effects, audio and HUD here.
        """
        ev = self.world.events

        def laser_fired(p: dict[str, Any]) -> None:
            """Count the player's laser shots (for accuracy)."""
            if p["ship"] is self.player:
                self.stats["shots"] += 1

        def bolt_hit(p: dict[str, Any]) -> None:
            """Count the player's bolt hits (for accuracy)."""
            if p["bolt"].owner is self.player:
                self.stats["hits"] += 1

        def ship_destroyed(p: dict[str, Any]) -> None:
            """End the run if the player died; score kills by the player and its drones."""
            ship, source = p["ship"], p.get("source")
            if ship is self.player:
                self.on_message("FIGHTER DESTROYED", "#ff5040")
                self.game_over()
            # Losing one of your own drones scores nothing.
            elif ship.kind == "drone":
                pass
            # Kills by the player or any blue ship (its drones) score; locusts are worth 25 points, raiders
            # 100, times the wave number.
            elif source is self.player or (source is not None and source.team == "blue"):
                self.stats["kills"] += 1
                if source is not self.player:
                    self.stats["droneKills"] = self.stats.get("droneKills", 0) + 1
                self.stats["score"] += (25 if ship.kind == "locust" else 100) * max(1, self.waves.wave)

        ev.on("laserFired", laser_fired)
        ev.on("boltHit", bolt_hit)
        ev.on("shipDestroyed", ship_destroyed)

    # ------------------------------------------------------------------ simulation
    def sim_step(self, h: float) -> None:
        """Advance one fixed simulation step (the only place the simulation advances).

        In order: world, targeting and lock, scenario, wing, removal of destroyed ships, telemetry, the run's
        time limit, and the end-of-run hash.
        """
        w = self.world
        w.step(h)
        p = self.player
        if p is not None and p.alive:
            tg = self.targeting
            assert tg is not None
            d = getattr(self.scenario, "difficulty", None)
            # Trainee difficulty (autoTarget): re-acquire a target automatically twice a second if none is
            # selected.
            if d and d.get("autoTarget") and tg.target is None and w.tick % 30 == 0:
                tg.nearest_to_crosshair(w, p)
            # Missile lock progresses toward the current target; the rack fires only at a completed lock.
            locked = tg.step(w, p, h)
            p.missiles.lock_target = locked
            if self.scenario is not None:
                self.scenario.step(h)
            if self.squad is not None:
                # The wing's "engage my target" orders follow the pilot's current target.
                self.squad.pilot_target = tg.target
                self.squad.step(h)
        # Remove destroyed non-player ships.
        for s in list(w.ships):
            if not s.alive and s is not p:
                w.remove_ship(s)
        self.telemetry.sample()
        # The time limit (study trials) ends the run only while flying live, not in a replay (mode "replay"),
        # which runs to its recorded end.
        tl = self.run.get("timeLimit") if self.run else None
        if tl and w.time >= tl and self.mode == "playing":
            self.end_run("time")
        # If the run ended during this tick, hash the state now, at the end of the tick, where replay
        # verification checks it (see AGENTS.md, "Ending a run mid-tick").
        self._finish_end()

    def _mark_end(self) -> None:
        """Mark the recording's end at the current tick.

        The hash is taken at the end of this tick's sim_step.
        """
        if self.recording is not None and self.recording.end_tick is None:
            self.recording.end_tick = self.world.tick
            self._end_hash_pending = True

    def _finish_end(self) -> None:
        """After the tick in which a run ended, store the end-state hash for replay verification."""
        if self._end_hash_pending and self.recording is not None:
            self.recording.end_hash = state_hash(self.world)
        self._end_hash_pending = False

    def game_over(self) -> None:
        """End the run because the player was destroyed.

        Replays keep going to their recorded end.
        """
        self._mark_end()
        if self.replay_rec is not None:
            return
        self.mode = "dead"
        # A study trial's result is taken on the tick of the pilot's death, as in the browser (which then lets
        # the aftermath play for 2.5 s before the NASA-TLX form; the result does not depend on it).
        if self.study is not None and not self._run_ended:
            self.end_run("destroyed")

    def end_run(self, reason: str) -> None:
        """End the current run (time limit, destruction, or the wave cleared in a study trial)."""
        if self._run_ended or self.replay_rec is not None:
            return
        self._run_ended = True
        self._mark_end()
        if self.study is not None:
            self.study.record_trial(self.run_result(reason), self.recording)
            self.mode = "studyBreak"
        elif reason == "time":
            self.mode = "dead"

    def run_result(self, reason: str) -> dict[str, Any]:
        """Summary metrics for a finished run (as the browser's runResult)."""
        p = self.player
        st = self.stats
        w = self.world
        sq = self.squad
        # Rates per minute use at least one tick of time, so a run that ends at once does not divide by zero.
        mins = max(1 / 60, w.time / 60)
        ev = self.telemetry.events
        pid = p.id if p is not None else None
        # Damage taken sums the telemetry's shipDamaged events, whose amounts are already rounded to 0.01 (as
        # the browser computes it); left-to-right sum as in JavaScript.
        dmg = 0.0
        for e in ev:
            if e["type"] == "shipDamaged" and e.get("ship") == pid:
                dmg = dmg + (e.get("amount") or 0)
        glocs = npmath.count([e["type"] == "pilotGLOC" and e.get("ship") == pid for e in ev])
        # Contacts: collisions between the player and one of its own drones.
        contacts = 0
        if sq is not None:
            ids = {d.id for d in sq.drones}
            for e in ev:
                if e["type"] == "shipsCollided" and (e.get("a") == pid or e.get("b") == pid):
                    other = e.get("b") if e.get("a") == pid else e.get("a")
                    if other in ids:
                        contacts += 1
        proposals = None
        if sq is not None:
            ps = sq.proposal_stats
            lat = ps.latencies
            total = 0.0
            for x in lat:
                total = total + x
            proposals = {
                "proposed": ps.proposed,
                "accepted": ps.accepted,
                "vetoed": ps.vetoed,
                "autoExecuted": ps.auto_executed,
                "expired": ps.expired,
                "latencies": list(lat),
                "meanLatency": _fx(total / len(lat), 2) if lat else None,
            }
        return {
            "reason": reason,
            "survived": bool(p is not None and p.alive),
            "time": _fx(w.time, 2),
            "score": st["score"],
            "kills": st["kills"],
            "droneKills": st.get("droneKills", 0),
            "accuracy": _fx(st["hits"] / st["shots"], 3) if st["shots"] else 0,
            "hullEnd": _fx(max(0, p.hull), 1) if p is not None else 0,
            "damageTaken": _fx(dmg, 1),
            "glocs": glocs,
            "wingNearMisses": sq.near_misses if sq is not None else 0,
            "wingContacts": contacts,
            "commands": sq.command_count if sq is not None else 0,
            "commandsPerMin": _fx(sq.command_count / mins, 2) if sq is not None else 0,
            "autoDecisions": sq.auto_decisions if sq is not None else 0,
            # Dead drones still in the wing's list. A resupply (deploy_wing) removes the dead from the list,
            # so this counts the drones lost since the last resupply.
            "dronesLost": npmath.count([not d.alive for d in sq.drones]) if sq is not None else 0,
            "proposals": proposals,
            "orderTime": dict(sq.order_time) if sq is not None else None,
            "wave": self.waves.wave,
            "screenPolicy": self.run.get("screenPolicy") or None,
            "policySwitches": list(sq.policy_log) if sq is not None else [],
            "control": control_activity(self.recording.controls) if self.recording is not None else None,
        }

    # ------------------------------------------------------------------ replays
    def replay(self, rec: Recording, until: int | None = None) -> bool | None:
        """Play a recording back; return whether its state hash matches.

        Runs to the recording's end (or tick `until`), with replayed actions at their ticks and the state hash
        checked at the recorded end. Returns True if it matches, False if not, None without a stored hash.
        """
        self.start_game({"replay": rec})
        w = self.world
        end = rec.end_tick if rec.end_tick is not None else len(rec.controls)
        stop = end if until is None else until
        while w.tick < stop:
            for a in rec.actions:
                if a["tick"] == w.tick:
                    self.act(a["type"])
            self.sim_step(1 / CONFIG["simHz"])
        if w.tick == end and not self._verified:
            self._verify_replay()
        return self.replay_verified

    def branch_from_replay(self) -> bool:
        """Take control in a replay (Game.branchFromReplay).

        A new recording keeps the replay's controls and actions up to this tick, then records live input; the
        run carries on as a fresh mission from here.
        """
        rec, p, w = self.replay_rec, self.player, self.world
        if rec is None or p is None or not p.alive:
            return False
        rc = p.controller
        nrec = Recording(
            {
                **rec.header,
                "branchOf": rec.header.get("createdAt"),
                "branchTick": w.tick,
                "createdAt": iso_now(),
                "simVersion": sim_version()["id"],
            }
        )
        # Keep exactly what has been simulated so far: controls up to the replay controller's cursor and the
        # actions before this tick; live input is appended from here.
        nrec.controls = rec.controls[: rc.i]
        nrec.actions = [a for a in rec.actions if a["tick"] < w.tick]
        # The live controller takes over at the replay's current throttle, so the branch starts without a
        # jump.
        live = PlayerController(self.input)
        live.boost_cfg = CONFIG["player"]["boost"]
        live.throttle = p.controls.throttle
        p.controller = RecordingController(live, nrec)
        self.player_controller = p.controller
        self.recording = nrec
        self.replay_rec = None
        self.mode = "playing"
        self._run_ended = False
        self._end_hash_pending = False
        self.on_message(f"BRANCHED AT t = {w.time:.1f} s — YOU HAVE CONTROL", "#ffc04d")
        return True

    def _verify_replay(self) -> None:
        """At a replay's recorded end, compare the world's state hash with the recording's."""
        self._verified = True
        rec = self.replay_rec
        if rec is None or not rec.end_hash:
            return
        self.replay_verified = state_hash(self.world) == rec.end_hash

    def counterfactual_replay(
        self, recording: Recording | dict[str, Any], drop_squad: bool = False, hold: float | None = None
    ) -> dict[str, Any]:
        """Re-simulate a recorded run open-loop with its wing orders changed; return the run's metrics.

        Open-loop: the pilot's controls cannot react to the changed situation. drop_squad removes every wing
        order; hold (s) gives every replayed order that override hold. Runs to the recorded end tick (or until
        the pilot is destroyed); the metrics cover that window, with `verified` (state hash) when nothing was
        changed.
        """
        # A private copy: the caller's recording is never modified.
        rec = Recording.from_json(recording if isinstance(recording, dict) else recording.to_json())
        study = self.study
        # Detach any study session so the re-simulation does not record a study trial.
        self.study = None
        self.start_game({"replay": rec})
        # hold: every replayed wing order gets this override hold (s), during which the adaptive automation
        # does not countermand it.
        if hold is not None and self.squad is not None:
            self.squad.override_hold = hold
            self.squad.hold_now = hold
        w = self.world
        h = 1 / CONFIG["simHz"]
        end = rec.end_tick if rec.end_tick is not None else len(rec.controls)
        while w.tick < end and self.player is not None and self.player.alive:
            # Replay the recorded actions at their ticks, before that tick's simulation step, as in live play;
            # drop_squad skips the wing orders.
            for a in rec.actions:
                if a["tick"] == w.tick and not (drop_squad and a["type"].startswith("squad")):
                    self.act(a["type"])
            self.sim_step(h)
        out: dict[str, Any] = {
            **self.run_result("counterfactual"),
            "endTick": w.tick,
            "dropSquad": drop_squad,
            "hold": hold,
        }
        # Only an unchanged re-simulation can be checked against the recorded hash.
        if not drop_squad and hold is None:
            out["verified"] = state_hash(w) == rec.end_hash if rec.end_hash else None
        self.replay_rec = None
        self.mode = "menu"
        self.study = study
        return out

    # ------------------------------------------------------------------ study sessions
    def start_study(self, participant: str | int, protocol: dict[str, Any] | None = None) -> Study:
        """Begin a study session for a participant (research/study.py)."""
        self.study = Study(self, participant, protocol) if protocol is not None else Study(self, participant)
        return self.study

    def start_study_trial(self) -> None:
        """Start the study's current trial."""
        assert self.study is not None
        self.start_game({"scenario": "combat", "overrides": self.study.run_overrides()})

    def bounds_status(self, ship: Ship | None = None) -> dict[str, Any]:
        """Return whether the ship (default: the player) is outside the scenario's play area."""
        ship = ship or self.player
        a = (
            self.scenario.area
            if self.scenario is not None
            else {"center": _origin, "radius": CONFIG["arenaRadius"], "label": "combat area"}
        )
        d = ship.position.distance_to(a["center"]) if ship is not None else 0
        return {"out": d > a["radius"], "distance": d, "radius": a["radius"], "label": a["label"]}


class _NoWaves:
    """Stands in for the wave counter outside combat."""

    wave = 0
