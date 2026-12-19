"""Flight School (port of src/game/FlightSchool.js): a guided, no-threat tutorial.

It teaches the control system one concept at a time. Each lesson has a measurable completion check computed
from simulation state (rates, positions, pilot strain, …). Gate rings are data here (`gates`); a front end
draws them.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING, Any

from ..ai.steering import steer_toward
from ..config import CONFIG
from ..core import npmath
from ..core.vec import Quat, Vec3
from ..entities.ship import Ship, empty_controls
from ..flight.flight_model import Controls

if TYPE_CHECKING:
    from .game import Game

# Clear airspace far from the asteroid field.
START = Vec3(0, 2600, 3200)
_v = Vec3()
_v2 = Vec3()


def _sign(x: float) -> float:
    """Return Math.sign(x)."""
    return 1 if x > 0 else -1 if x < 0 else x


class OrbitController:
    """Flies a circle of `radius` around `center` at throttle `speed` (the moving-target lesson)."""

    def __init__(self, center: Vec3, radius: float, speed: float) -> None:
        """Create the controller: circle `radius` m around `center` at throttle `speed`."""
        self.center = center
        self.radius = radius
        self.speed = speed
        self.angle = 0.0
        self.c = empty_controls()

    def update(self, ship: Ship, dt: float) -> Controls:
        """Steer toward a point 0.35 rad ahead on the circle."""
        rel = _v.copy(ship.position).sub(self.center)
        self.angle = npmath.atan2(rel.z, rel.x) + 0.35
        aim = _v2.set(npmath.cos(self.angle) * self.radius, 0, npmath.sin(self.angle) * self.radius).add(
            self.center
        )
        steer_toward(ship, aim, self.c, 2)
        self.c.throttle = self.speed
        return self.c


class Lesson:
    """A Flight School lesson: title, instructions, optional setup and a completion check.

    text(gp) returns the instruction lines (gp: the gamepad, None on keyboard); check(player, dt) returns
    progress 0..1.
    """

    def __init__(
        self,
        title: str,
        text: Callable[[Any], list[str]],
        check: Callable[[Any, float], float],
        setup: Callable[[], None] | None = None,
    ) -> None:
        """Create a lesson from its title, text(gp) instructions, check(player, dt) and optional setup()."""
        self.title = title
        self.text = text
        self.check = check
        self.setup = setup


class FlightSchool:
    """The Flight School scenario: lessons with measurable completion checks, inside its own training area."""

    kind = "school"

    def __init__(self, game: Game) -> None:
        """Create the scenario for game; no lesson started yet."""
        self.game = game
        self.lesson_index = -1
        self.objects: list[Ship] = []
        self.gates: list[dict[str, Any]] = []
        self.data: dict[str, Any] = {}
        self.progress: float = 0
        self.done_timer: float = -1
        self.lessons = self._lessons()

    def start(self) -> None:
        """Place the player at the start and begin the first lesson."""
        p = self.game.player
        p.object.position.copy(START)
        p.object.quaternion.identity()
        p.velocity.set(0, 0, -40)
        self.game.player_controller.throttle = 0.3
        self.next()

    @property
    def lesson(self) -> Lesson | None:
        """The current lesson (None when the school is finished)."""
        i = self.lesson_index
        return self.lessons[i] if 0 <= i < len(self.lessons) else None

    @property
    def area(self) -> dict[str, Any]:
        """Training area: warn beyond warnRadius of START (the student is returned beyond returnRadius)."""
        return {"center": START, "radius": CONFIG["school"]["warnRadius"], "label": "training area"}

    def next(self) -> None:
        """Clean up the current lesson and start the next one (or finish the school)."""
        self._cleanup()
        self.lesson_index += 1
        lesson = self.lesson
        if lesson is None:
            return
        self.progress = 0
        self.data = {}
        self.done_timer = -1
        if lesson.setup is not None:
            lesson.setup()
        self.game.on_message(f"LESSON {self.lesson_index + 1}: {lesson.title.upper()}", "#79c9ff")
        self.game.on_cue("lessonStarted", {"index": self.lesson_index})

    def skip(self) -> None:
        """Skip the current lesson."""
        if self.lesson is not None:
            self.next()

    def step(self, dt: float) -> None:
        """Run the current lesson's check; after it passes, wait briefly, then move on."""
        lesson = self.lesson
        if lesson is None:
            return
        p = self.game.player
        if self.done_timer >= 0:
            self.done_timer -= dt
            if self.done_timer < 0:
                self.next()
            return
        self.progress = min(1, lesson.check(p, dt))
        if self.progress >= 1:
            self.done_timer = 2.2
            self.game.on_message("WELL DONE", "#7dffc4")
            self.game.on_cue("lessonPassed", {"index": self.lesson_index})
        # Keep the student near the school area if they wander off.
        if p.position.distance_to(START) > CONFIG["school"]["returnRadius"]:
            self.game.on_message("Returning you to the training area", "#ffc04d")
            p.object.position.copy(START)
            p.velocity.set(0, 0, -40)
            p.object.quaternion.identity()

    def hud_info(self, gp: Any = None) -> dict[str, Any]:
        """Info for the lesson panel and the HUD waypoint."""
        lesson = self.lesson
        n = len(self.lessons)
        if lesson is None:
            return {
                "title": "Flight School complete",
                "lines": [
                    "You are qualified. Try Combat on Trainee difficulty next.",
                    "Press Pause (Start / Esc) for the menu.",
                ],
                "progress": 1,
                "index": n,
                "total": n,
            }
        return {
            "title": lesson.title,
            "lines": lesson.text(gp),
            "progress": self.progress,
            "index": self.lesson_index + 1,
            "total": n,
            "waypoint": self.data.get("waypoint"),
            "done": self.done_timer >= 0,
        }

    def _cleanup(self) -> None:
        """Remove this lesson's target drones and gates."""
        for o in self.objects:
            if o.alive:
                o.alive = False
            self.game.world.remove_ship(o)
        self.objects = []
        self.gates = []

    def dispose(self) -> None:
        """End the school."""
        self._cleanup()
        self.lesson_index = len(self.lessons)

    def _spawn_target(self, pos: Vec3, controller: Any = None, name: str = "Target drone") -> Ship:
        """Add a target drone for a gunnery lesson (stationary unless a controller is given)."""
        w = self.game.world
        ship = Ship(
            world=w,
            team="red",
            kind="target",
            name=name,
            stats={**CONFIG["enemy"], "shield": 0, "hull": 30},
            controller=controller,
        )
        ship.object.position.copy(pos)
        w.add_ship(ship)
        self.objects.append(ship)
        return ship

    def _ahead(self, dist: float, right: float = 0, up: float = 0, q: Quat | None = None) -> Vec3:
        """Return the point `dist` ahead of the player (or along frame q), offset right/up in that frame."""
        p = self.game.player
        q = p.quaternion if q is None else q
        return (
            Vec3(0, 0, -1)
            .apply_quaternion(q)
            .multiply_scalar(dist)
            .add(Vec3(1, 0, 0).apply_quaternion(q).multiply_scalar(right))
            .add(Vec3(0, 1, 0).apply_quaternion(q).multiply_scalar(up))
            .add(p.position)
        )

    def _course_frame(self, points: list[tuple[float, float, float]]) -> Quat:
        """Return the orientation for laying out a course of points (dist, right, up).

        The player's heading if every point fits inside the training area (with a margin), otherwise a frame
        aimed at the area's centre.
        """
        p = self.game.player
        school = CONFIG["school"]
        limit = max(school["warnRadius"] - school["courseMargin"], p.position.distance_to(START))

        def fits(q: Quat) -> bool:
            """Return True if, in frame q, every course point lies within `limit` of the area centre START.

            limit: the warning radius less the course margin, or the player's current distance if that is
            larger.
            """
            return all(self._ahead(d, r, u, q).distance_to(START) <= limit for d, r, u in points)

        if fits(p.quaternion):
            return p.quaternion
        up = Vec3(0, 1, 0)
        to_c = START.clone().sub(p.position)
        if to_c.length_sq() < 1:
            return p.quaternion
        if abs(to_c.clone().normalize().dot(up)) > 0.98:
            up.set(0, 0, 1).apply_quaternion(p.quaternion)
        return Quat().set_from_look_at(p.position, START, up)  # −Z toward START

    # ------------------------------------------------------------------ lessons
    def _lessons(self) -> list[Lesson]:
        """Return the lesson list."""
        g = self.game

        def label(action: str, long: bool = True) -> str | None:
            """Return the bound control's name for an action (None when unbound)."""
            return g.action_label(action, long)

        def pad(gp: Any, pad_text: str, kb_text: str) -> str:
            """Return pad_text with a gamepad connected, else kb_text."""
            return pad_text if gp else kb_text

        def control_text(gp: Any, action: str, kb_text: str, long: bool = True) -> str:
            """Return the bound control's name with a gamepad connected, else the keyboard text kb_text."""
            return (label(action, long) if gp else None) or kb_text

        def is_pad(gp: Any) -> bool:
            """Return True for a gamepad with a known layout (Dual Action or Xbox style)."""
            return g.pad_style(gp) in ("dualAction", "xbox")

        def throttle_text(gp: Any) -> str:
            """Return how to work the throttle with the current bindings."""
            up, dn = label("throttleUp"), label("throttleDown")
            if up and dn:
                return f"Hold {up} to raise throttle and {dn} to lower it."
            return "Move the throttle slider (or lever) on your stick."

        def rudder_text(gp: Any) -> str:
            """Return how to work the rudder (yaw) with the current bindings."""
            left, right = label("yawLeft"), label("yawRight")
            if left and right:
                return f"{left[0].upper() + left[1:]} = rudder left, {right} = rudder right."
            a = g.axis_label("yaw")
            return f"Twist the stick for rudder{f' ({a})' if a else ''}."

        def rate(p: Any) -> Vec3:
            """Return the player's body angular velocity (rad/s; x pitch, y yaw, z roll)."""
            return p.flight.angular_velocity

        d = self  # lesson state lives in self.data, reset per lesson

        # Throttle
        def throttle_check(p: Any, dt: float) -> float:
            """Return throttle-lesson progress: push the throttle above 80%, then pull it below 20%.

            Progress is half for reaching full throttle, the rest for bringing it back down.
            """
            t = p.controls.throttle
            if t > 0.8:
                d.data["high"] = True
            if d.data.get("high") and t < 0.2:
                return 1
            return 0.5 + 0.5 * (1 - (t - 0.2) / 0.6) if d.data.get("high") else t / 0.8 * 0.5

        # Pitch
        def pitch_check(p: Any, dt: float) -> float:
            """Return pitch-lesson progress: 90° of nose-up rotation (60%) and 45° nose-down (40%).

            Rotation in each direction is accumulated separately from the pitch rate.
            """
            w = rate(p).x
            d.data["up"] = (d.data.get("up") or 0) + max(0, w) * dt
            d.data["down"] = (d.data.get("down") or 0) + max(0, -w) * dt
            return (
                min(1, d.data["up"] / (npmath.PI / 2)) * 0.6 + min(1, d.data["down"] / (npmath.PI / 4)) * 0.4
            )

        # Roll
        def roll_check(p: Any, dt: float) -> float:
            """Return roll-lesson progress: one full roll (2π rad, either direction, net)."""
            d.data["roll"] = (d.data.get("roll") or 0) + rate(p).z * dt
            return abs(d.data["roll"]) / (npmath.PI * 2)

        # Rudder
        def yaw_check(p: Any, dt: float) -> float:
            """Return yaw-lesson progress: 0.52 rad (30°) of rudder each way, half the credit each."""
            w = rate(p).y
            d.data["l"] = (d.data.get("l") or 0) + max(0, w) * dt
            d.data["r"] = (d.data.get("r") or 0) + max(0, -w) * dt
            return min(1, d.data["l"] / 0.52) * 0.5 + min(1, d.data["r"] / 0.52) * 0.5

        # Gates
        def gates_setup() -> None:
            """Lay out the six-ring course, rings 450 m apart ahead of the player.

            The course frame is turned back into the training area if needed (_course_frame).
            """
            p = g.player
            offsets = [(0, 0), (120, 60), (260, -40), (140, -160), (-120, -60), (-60, 120)]
            q = self._course_frame([(450 * (i + 1), r, u) for i, (r, u) in enumerate(offsets)])
            d.data["gates"] = self.gates
            d.data["courseTurned"] = q is not p.quaternion
            prev = p.position.clone()
            for i, (r, u) in enumerate(offsets):
                pos = self._ahead(450 * (i + 1), r, u, q)
                n = pos.clone().sub(prev).normalize()
                # The ring's attitude (for drawing): its +Z axis along n.
                self.gates.append(
                    {
                        "pos": pos,
                        "normal": n,
                        "radius": 32,
                        "quaternion": Quat().set_from_unit_vectors(Vec3(0, 0, 1), n),
                        "passed": False,
                    }
                )
                prev = pos
            d.data["gi"] = 0
            d.data["lastSide"] = None

        def gates_check(p: Any, dt: float) -> float:
            """Return ring-course progress: the fraction of rings flown through, in order.

            A ring counts when the player crosses its plane from the back to the front (along its normal)
            within 34 m of its centre; crossing farther out is a miss and the ring must be flown again.
            """
            gates, gi = d.data["gates"], d.data["gi"]
            gate = gates[gi] if gi < len(gates) else None
            if gate is None:
                return 1
            d.data["waypoint"] = gate["pos"]
            rel = _v.copy(p.position).sub(gate["pos"])
            side = _sign(rel.dot(gate["normal"]))
            if d.data["lastSide"] == -1 and side == 1:
                lateral = rel.add_scaled_vector(gate["normal"], -rel.dot(gate["normal"])).length()
                if lateral < 34:
                    gate["passed"] = True
                    d.data["gi"] += 1
                    g.on_message(f"GATE {d.data['gi']}/{len(gates)}", "#33ddff")
                    g.on_cue("gatePassed", {"gate": d.data["gi"]})
                else:
                    g.on_message("Missed — come around and try again", "#ffc04d")
            d.data["lastSide"] = side
            if d.data["gi"] >= len(gates):
                d.data["waypoint"] = None
                return 1
            return d.data["gi"] / len(gates)

        def gates_text(gp: Any) -> list[str]:
            """Return the ring-course instructions."""
            return [
                "Fly through the 6 rings. The cyan diamond on the HUD marks the next one;",
                "an arrow at the screen edge points to it when it is off-screen.",
                'Tip: roll so the gate is "above" your nose, then pull back. Use ~50% throttle.',
                *(
                    [
                        "The course is laid out back toward the training area, so turn around and follow the "
                        "arrow."
                    ]
                    if d.data.get("courseTurned")
                    else []
                ),
            ]

        # Flight assist
        def assist_check(p: Any, dt: float) -> float:
            """Return flight-assist progress: slip 30° with assist off, then turn assist back on.

            Slip is the angle between the nose and the velocity vector, sampled while moving faster than 10
            m/s; 0.52 rad is needed.
            """
            if not p.flight.assist and p.flight.speed > 10:
                ang = p.forward(_v).angle_to(_v2.copy(p.velocity).normalize())
                d.data["maxSlip"] = max(d.data.get("maxSlip") or 0, ang)
            slip_ok = (d.data.get("maxSlip") or 0) >= 0.52
            if slip_ok and p.flight.assist:
                return 1
            return min(0.9, (d.data.get("maxSlip") or 0) / 0.52 * 0.9)

        # Guns
        def guns_setup() -> None:
            """Place three stationary targets 600–800 m ahead."""
            pts = [self._ahead(600, -80, 20), self._ahead(700, 90, -30), self._ahead(800, 0, 70)]
            d.data["targets"] = [
                self._spawn_target(pos, None, f"Target {i + 1}") for i, pos in enumerate(pts)
            ]

        def guns_check(p: Any, dt: float) -> float:
            """Return guns-lesson progress: the fraction of the three targets destroyed."""
            return npmath.count([not t.alive for t in d.data["targets"]]) / 3

        # Missiles
        def missiles_setup() -> None:
            """Place one target circling 300 m around a point 900 m ahead."""
            center = self._ahead(900, 0, 0)
            t = self._spawn_target(
                center.clone().add(Vec3(300, 0, 0)), OrbitController(center, 300, 0.45), "Moving target"
            )
            t.velocity.set(0, 0, -50)
            d.data["target"] = t
            assert g.targeting is not None
            g.targeting.set_target(t)

        def missiles_check(p: Any, dt: float) -> float:
            """Return missile-lesson progress: lock (half), then destroy the circling target.

            The rack is refilled whenever fewer than two missiles remain, so the lesson cannot run dry.
            """
            if p.missiles.count < 2:
                p.missiles.rearm()
            tg = g.targeting
            assert tg is not None
            if not d.data["target"].alive:
                return 1
            return 0.5 if tg.locked else tg.lock * 0.5

        # Drone wing
        def wing_text(gp: Any) -> list[str]:
            """Return the wing-lesson instructions, one line per step."""
            steps = [
                f"Open the tactical map: {control_text(gp, 'toggleMap', 'M')}. Leave it open or closed as "
                "you like.",
                f"Order FORM UP: {control_text(gp, 'squadFormUp', 'key 3')}. Drones take slots behind you.",
                "Press FORM UP again to cycle the formation (wedge → line → column → ring).",
                f"Select the orange drone with {control_text(gp, 'targetNearest', 'R', False)}, then order "
                f"ATTACK: {control_text(gp, 'squadAttack', 'key 1', False)}.",
                f"Order RECALL: {control_text(gp, 'squadRecall', 'key 4', False)} (weapons hold, tight "
                "escort).",
            ]
            k = d.data.get("step") or 0
            return [
                "Your 4 uncrewed drones pull 20 g (you: 9 g). You give orders; they fly themselves.",
                *[f"{'✓' if i < k else '▶' if i == k else '·'} {t}" for i, t in enumerate(steps)],
            ]

        def wing_setup() -> None:
            """Deploy a wing of four drones, defending."""
            g.deploy_wing(4)
            g.squad.set_order("defend")
            d.data["step"] = 0

        def wing_check(p: Any, dt: float) -> float:
            """Return wing-lesson progress: five steps in order, each worth 1/5.

            Open the tactical map; order Form Up; change the formation (Form Up again); order the wing to
            attack a target that then appears (selecting it makes it the wing's focus) until it is destroyed;
            order Recall.
            """
            sq = g.squad
            dd = d.data
            if sq is None:
                return 0
            step = dd["step"]
            if step == 0:
                if g.views["map"]:
                    dd["step"] = 1
            elif step == 1:
                if sq.order == "formUp":
                    dd["step"] = 2
                    dd["form0"] = sq.formation
            elif step == 2:
                if sq.order == "formUp" and sq.formation != dd["form0"]:
                    dd["step"] = 3
                    dd["target"] = self._spawn_target(self._ahead(700, 150, 40), None, "Wing target")
            elif step == 3:
                assert g.targeting is not None
                if not dd["target"].alive:
                    dd["step"] = 4
                elif (
                    sq.order == "attack"
                    and sq.focus is not dd["target"]
                    and g.targeting.target is dd["target"]
                ):
                    sq.focus = dd["target"]
            elif step == 4:
                if sq.order == "recall":
                    dd["step"] = 5
            return dd["step"] / 5

        # G-force
        def g_check(p: Any, dt: float) -> float:
            """Return G-lesson progress: strain above 0.45, then recovery below 0.1 while conscious."""
            s = p.pilot.strain
            if s > 0.45:
                d.data["peak"] = True
            if d.data.get("peak") and s < 0.1 and p.pilot.conscious:
                return 1
            return 0.6 + 0.4 * (1 - s) if d.data.get("peak") else s / 0.45 * 0.6

        return [
            Lesson(
                "Throttle",
                lambda gp: [
                    "The throttle sets the speed the flight computer holds (not thrust directly).",
                    pad(gp, throttle_text(gp), "Hold W to raise throttle, S to lower it. X cuts it to zero."),
                    "Goal: throttle above 80%, then back below 20%. Watch the SPD tape on the left.",
                ],
                throttle_check,
            ),
            Lesson(
                "Pitch",
                lambda gp: [
                    "Pitch moves the nose up and down. Like real aircraft: pull BACK for nose UP.",
                    pad(
                        gp,
                        "Left stick back = nose up, forward = nose down."
                        if is_pad(gp)
                        else "Stick back = nose up, forward = nose down.",
                        "Mouse up/down (click the view first), or ↓ = nose up, ↑ = nose down.",
                    ),
                    "Goal: pitch up through a total of 90°, then down 45°.",
                ],
                pitch_check,
            ),
            Lesson(
                "Roll",
                lambda gp: [
                    "Roll rotates you around the nose. Fighters roll first, then pull, to turn.",
                    pad(
                        gp,
                        "Left stick left/right." if is_pad(gp) else "Stick left/right.",
                        "A/D are rudder; roll with ←/→ or Q/E.",
                    ),
                    "Goal: one full roll (360°) in either direction.",
                ],
                roll_check,
            ),
            Lesson(
                "Rudder (yaw)",
                lambda gp: [
                    "Rudder swings the nose left/right without banking. Slow, but precise for aiming.",
                    pad(gp, rudder_text(gp), "A = rudder left, D = rudder right (or mouse left/right)."),
                    "Goal: yaw 30° left and 30° right.",
                ],
                yaw_check,
            ),
            Lesson("Gates", gates_text, gates_check, gates_setup),
            Lesson(
                "Flight assist",
                lambda gp: [
                    "The flight computer normally makes you travel where the nose points.",
                    f"Turn it OFF with {control_text(gp, 'toggleAssist', 'the V key')}, then turn hard: "
                    "momentum carries you sideways (Newton's 1st law).",
                    "The circle-with-wings symbol shows where you are actually going (velocity vector).",
                    "Goal: with assist OFF, get 30° between nose and velocity. Then turn assist back ON.",
                ],
                assist_check,
            ),
            Lesson(
                "Guns",
                lambda gp: [
                    f"Fire lasers with {control_text(gp, 'fire', 'Space or left mouse')}. Lasers converge "
                    "450 m ahead of the reticle.",
                    f"Target the nearest drone with {control_text(gp, 'targetNearest', 'R')}. Moving "
                    "targets: aim at the small LEAD circle.",
                    "Goal: destroy the 3 orange target drones. They are harmless.",
                ],
                guns_check,
                guns_setup,
            ),
            Lesson(
                "Missiles",
                lambda gp: [
                    "Missiles home on a LOCKED target. Select it, keep it inside the reticle area",
                    'until the diamond closes and turns red ("LOCK" + steady tone),',
                    f"then fire with {control_text(gp, 'missile', 'F or right mouse')}. Goal: destroy the "
                    "circling drone.",
                ],
                missiles_check,
                missiles_setup,
            ),
            Lesson("Commanding your drone wing", wing_text, wing_check, wing_setup),
            Lesson(
                "G-force",
                lambda gp: [
                    "You are human: hard turns at speed press you into your seat (positive G).",
                    "Too much for too long and vision greys out, then G-LOC (blackout) for 4 s.",
                    "Turn radius r = v²/a: SLOWER speed lets you turn tighter at the same G.",
                    "Goal: throttle up and pull hard until the edges grey out, then release and recover.",
                ],
                g_check,
            ),
        ]
