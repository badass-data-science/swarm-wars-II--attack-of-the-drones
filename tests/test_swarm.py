"""Unit tests of the swarm layer.

Ported from the C2, LOA, screen, split, safety and re-tasking tests in tests/tests.js.
"""

from __future__ import annotations

import ast
import unittest
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import numpy as np

from swarmwars.config import CONFIG
from swarmwars.core import npmath
from swarmwars.core.vec import Vec3
from swarmwars.core.world import World
from swarmwars.entities.ship import Ship
from swarmwars.flight.flight_model import Controls
from swarmwars.game.factory import create_locust
from swarmwars.swarm import flock as flock_mod
from swarmwars.swarm.comms import CommsNet
from swarmwars.swarm.drone_controller import DroneController
from swarmwars.swarm.flock import Flock, boids_terms
from swarmwars.swarm.metrics import order_parameters
from swarmwars.swarm.squad import Message, Squad
from tests.test_combat import mini_world


def msg(version: int) -> Message:
    """Return a bare order message of a version (as the JavaScript tests' {version})."""
    return Message(version, "defend", "wedge", None)


def wing(n: int = 12, seed: int = 3) -> tuple[Any, Any, Squad, list[Ship]]:
    """Return (world, mk, squad, drones): a leader at the origin and n drones screening with a split.

    The drones start 10 m on.
    """
    w, mk = mini_world(seed)
    lead = mk("blue", "leader", 0)
    ds = [mk("blue", "drone", 10 + i) for i in range(n)]
    sq = Squad(w, lead)
    for d in ds:
        sq.add(d)
    sq.screen_split = True
    return w, mk, sq, ds


def line_groups(mk: Any, groups: list[tuple[float, int]]) -> None:
    """Add n locusts in a line from x outward per (x, n), each flying toward the origin at 120 m/s."""
    for x, n in groups:
        sgn = 1 if x > 0 else -1
        for i in range(n):
            h = mk("red", "locust", x + sgn * i * 5)
            h.velocity.set(-sgn * 120, 0, 0)


class TestMetrics(unittest.TestCase):
    """Collective-motion order parameters."""

    def test_order_parameters(self) -> None:
        """An aligned flock has P = 1; a tangentially flying ring has M ≈ 1, P ≈ 0 and dispersion = radius."""

        def mk(p: list[float], v: list[float]) -> Any:
            """Return a stand-in ship with the given position and velocity."""
            return SimpleNamespace(position=Vec3(*p), velocity=Vec3(*v))

        aligned = [mk([0, 0, 0], [1, 0, 0]), mk([10, 0, 0], [2, 0, 0]), mk([0, 10, 0], [5, 0, 0])]
        self.assertAlmostEqual(order_parameters(aligned)["polarization"], 1, places=9)  # type: ignore[index]
        ring = []
        for i in range(12):
            a = (i / 12) * np.pi * 2
            ring.append(mk([npmath.cos(a) * 50, 0, npmath.sin(a) * 50], [-npmath.sin(a), 0, npmath.cos(a)]))
        o = order_parameters(ring)
        assert o is not None
        self.assertAlmostEqual(o["milling"], 1, places=9)
        self.assertAlmostEqual(o["polarization"], 0, places=9)
        self.assertAlmostEqual(o["dispersion"], 50, places=9)
        # Adjacent ring members are 2·50·sin(π/12) apart.
        self.assertAlmostEqual(o["nnd"], 100 * np.sin(np.pi / 12), places=9)
        self.assertIsNone(order_parameters(ring[:1]))
        # A ship at rest has no heading: it adds nothing to the polarization but still counts in N.
        still = [mk([0, 0, 0], [1, 0, 0]), mk([3, 4, 0], [0, 0, 0])]
        o = order_parameters(still)
        assert o is not None
        self.assertAlmostEqual(o["polarization"], 0.5, places=12)
        self.assertAlmostEqual(o["nnd"], 5, places=12)
        self.assertEqual(o["centroid"], [1.5, 2.0, 0.0])


def xyz(v: Vec3) -> list[float]:
    """Return a vector's components as a list."""
    return [v.x, v.y, v.z]


def locust_world(snapshot: bool, reverse: bool = False, n: int = 24) -> tuple[World, list[Ship]]:
    """Return a world with a target ship at the origin and a clump of n locusts 600 m off, flying at it.

    snapshot: the flock's synchronous mode. reverse: add the locusts to the world's ship list in reverse order
    (the flock's member order stays the same).
    """
    w = World(5)
    target = Ship(world=w, team="blue", kind="leader", name="leader", stats=CONFIG["drone"])
    w.add_ship(target)
    fl = Flock(w, {"snapshot": snapshot})
    rng = np.random.default_rng(11)
    locusts = [
        create_locust(w, fl, position=Vec3(*(rng.normal(0, 15, 3) + [0, 0, -600])), look_at=Vec3(), index=i)
        for i in range(n)
    ]
    # create_locust only joins the flock; the world steps ships in its own list order.
    for sh in reversed(locusts) if reverse else locusts:
        w.add_ship(sh)
    return w, locusts


class TestFlockSnapshot(unittest.TestCase):
    """The synchronous, vectorized boids (flock parameter snapshot)."""

    def test_matches_sequential_on_frozen_state(self) -> None:
        """boids_terms gives the sequential loop's sums when no locust has moved."""
        w, locusts = locust_world(False)
        locusts[3].destroy(None)  # dead members are not neighbours
        locusts[5].object.position.copy(locusts[6].position)  # coincident (< 1e-3 m): not neighbours
        fl = locusts[0].flock
        v_max = np.array([m.flight.p.max_speed for m in fl.members])
        pos = np.array([xyz(m.position) for m in fl.members])
        vel = np.array([xyz(m.velocity) for m in fl.members])
        alive = np.array([m.alive for m in fl.members])
        sep, ali, coh, n = boids_terms(pos, vel, alive, v_max, fl.p["neighborRadius"], fl.p["sepRadius"])
        self.assertGreater(int((sep != 0).any(axis=1).sum()), 4)  # the clump is tight enough to separate
        for i, sh in enumerate(fl.members):
            if not sh.alive:
                continue
            k = sh.controller._boids_loop(sh, sh.flight.p.max_speed, fl.p)
            self.assertEqual(k, n[i])
            for got, want in ((sep[i], flock_mod._sep), (ali[i], flock_mod._ali), (coh[i], flock_mod._coh)):
                np.testing.assert_allclose(got, xyz(want), rtol=1e-12, atol=1e-9)

    def test_one_snapshot_per_tick(self) -> None:
        """Every locust reads the start-of-tick snapshot, a ship added later gets its own row."""
        w, locusts = locust_world(True)
        fl = locusts[0].flock
        before = fl.snapshot_terms(locusts[1])
        locusts[0].object.position.add(Vec3(5, 5, 5))  # moving a member mid-tick changes nothing
        again = fl.snapshot_terms(locusts[1])
        for a, b in zip(before, again, strict=True):
            np.testing.assert_array_equal(a, b)
        w.tick += 1  # the next tick takes a new snapshot
        moved = fl.snapshot_terms(locusts[1])
        self.assertFalse(np.array_equal(before[2], moved[2]))
        late = create_locust(w, fl, position=locusts[2].position.clone(), look_at=Vec3(), index=99)
        # The newcomer sits on locust 2, so (closer than 1e-3 m, not neighbours) it sees what locust 2 sees.
        _, _, coh, n = fl.snapshot_terms(late)
        _, _, coh2, n2 = fl.snapshot_terms(locusts[2])
        self.assertEqual(n, n2)
        np.testing.assert_allclose(coh, coh2, rtol=1e-12)

    def test_independent_of_ship_order(self) -> None:
        """With the snapshot, the world's ship order does not change the flight; sequentially it does."""

        def fly(snapshot: bool, reverse: bool) -> np.ndarray:
            """Return the locusts' positions after 3 s of flight."""
            w, locusts = locust_world(snapshot, reverse)
            for _ in range(180):
                w.step(1 / 60)
            return np.array([xyz(sh.position) for sh in locusts])

        np.testing.assert_array_equal(fly(True, False), fly(True, True))
        self.assertFalse(np.array_equal(fly(False, False), fly(False, True)))


class TestWingSnapshot(unittest.TestCase):
    """The synchronous, vectorized formation separation of the drones (Squad.separation_terms)."""

    def test_matches_sequential_loop(self) -> None:
        """separation_terms gives the sequential loop's sum for every drone on a frozen state."""
        w, _, sq, ds = wing(10)
        for i, d in enumerate(ds):  # a jittered clump, some pairs inside 28 m and some outside
            d.object.position.set(7.0 * i, 3.0 * (i % 3), -2.0 * (i % 4))
        ds[4].destroy(None)
        ds[6].object.position.copy(ds[7].position)  # coincident: not neighbours
        for d in ds:
            if not d.alive:
                continue
            want = Vec3()
            for o in sq.drones:
                if o is d or not o.alive:
                    continue
                v = d.position.clone().sub(o.position)
                dist = v.length()
                if 1e-3 < dist < 28:
                    want.add_scaled_vector(v, (28 - dist) / dist)
            np.testing.assert_allclose(sq.separation_terms(d, 28), xyz(want), rtol=1e-12, atol=1e-12)
        self.assertEqual(sq.separation_terms(ds[4], 28), [0.0, 0.0, 0.0])  # dead: not in the snapshot

    def test_one_snapshot_per_tick(self) -> None:
        """Moving a drone mid-tick does not change the others' sums until the next tick."""
        w, _, sq, ds = wing(4)
        before = sq.separation_terms(ds[1])
        ds[0].object.position.add(Vec3(3, 0, 0))
        self.assertEqual(sq.separation_terms(ds[1]), before)
        w.tick += 1
        self.assertNotEqual(sq.separation_terms(ds[1]), before)


class TestComms(unittest.TestCase):
    """The C2 radio network."""

    def test_latency_range_relay(self) -> None:
        """Latency delays delivery; range limits it; a relay hop reaches a drone out of the leader's range."""
        w, mk = mini_world()
        lead, a, b = mk("blue", "leader", 0), mk("blue", "drone", 500), mk("blue", "drone", 1000)
        for n in (a, b):
            n.belief = msg(0)
        net = CommsNet(w, "ideal")
        net.configure({"range": 600, "latency": 1, "loss": 0, "relay": True})
        net.broadcast(lead, [a, b], msg(1))
        self.assertEqual(a.belief.version, 0, "not yet delivered")
        w.time = 1.01
        net._hb = 99
        net.step(0.01, lead, [a, b], msg(1))
        self.assertEqual(a.belief.version, 1, "a delivered after latency")
        self.assertEqual(b.belief.version, 0, "b out of leader range, relay pending")
        w.time = 2.02
        net.step(0.01, lead, [a, b], msg(1))
        self.assertEqual(b.belief.version, 1, "b reached by relay from a")

    def test_loss_own_stream(self) -> None:
        """Loss draws from the network's own stream: deterministic, and the world RNG is untouched."""

        def run() -> tuple[int, bool]:
            """Broadcast 20 messages over a 50%-loss link; return the losses.

            Also return whether world.rng is untouched (loss draws come from the link's own stream).
            """
            w, mk = mini_world(9)
            lead = mk("blue", "leader", 0)
            ds = [mk("blue", "drone", i * 10) for i in range(1, 6)]
            for d in ds:
                d.belief = msg(0)
            net = CommsNet(w, "ideal")
            net.configure({"loss": 0.5, "latency": 0, "range": np.inf, "relay": False})
            before = w.rng.state
            for v in range(1, 21):
                net.broadcast(lead, ds, msg(v))
            return net.lost, w.rng.state == before

        r1, r2 = run(), run()
        self.assertEqual(r1, r2)
        self.assertTrue(20 < r1[0] < 80, r1)
        self.assertTrue(r1[1], "world RNG not consumed by comms")


class TestAutomation(unittest.TestCase):
    """Levels of automation, re-tasking and the adaptive override hold."""

    def test_consent_and_veto(self) -> None:
        """Consent: a matching order approves the proposal; veto: it executes after the window."""
        for mode in ("consent", "veto"):
            w, mk = mini_world()
            lead = mk("blue", "leader", 0)
            mk("blue", "drone", 30)
            sq = Squad(w, lead)
            sq.add(w.ships[1])
            sq.autonomy = mode
            sq.order = "defend"
            sq.step(0.5)  # no hostiles → the policy recommends formUp
            self.assertTrue(sq.proposal is not None and sq.proposal.order == "formUp", mode)
            if mode == "consent":
                w.time += 2
                sq.command("squadFormUp", None)
                st = sq.proposal_stats
                self.assertTrue(sq.order == "formUp" and st.accepted == 1 and abs(st.latencies[0] - 2) < 1e-9)
            else:
                w.time += 5.1
                sq._assign_timer = 0
                sq.step(0.01)
                self.assertTrue(sq.order == "formUp" and sq.proposal_stats.auto_executed == 1)

    def test_other_order_vetoes(self) -> None:
        """Any other order vetoes a pending proposal."""
        w, mk = mini_world()
        lead = mk("blue", "leader", 0)
        d = mk("blue", "drone", 30)
        sq = Squad(w, lead)
        sq.add(d)
        sq.autonomy = "veto"
        sq.order = "defend"
        sq.step(0.5)
        sq.command("squadRecall", None)
        self.assertTrue(sq.order == "recall" and sq.proposal is None and sq.proposal_stats.vetoed == 1)

    def test_retask_delay(self) -> None:
        """A drone keeps its old task for τ s; same-order changes and switching back cost nothing."""
        w, mk = mini_world()
        lead, d = mk("blue", "leader", 0), mk("blue", "drone", 50)
        sq = Squad(w, lead)
        sq.add(d)
        sq.retask_delay = 3

        def brief(order: str) -> None:
            """Issue `order` and deliver it to the drone at once."""
            sq.order = order
            sq.version += 1
            d.belief = sq.message

        def tick(t: float) -> None:
            """Run the squad's task update at time t (s)."""
            w.time = t
            sq._update_tasks()

        brief("defend")
        tick(0)
        self.assertTrue(sq.order_of(d) == "defend" and not sq.is_retasking(d), "initial task")
        brief("attack")
        tick(1)
        self.assertTrue(sq.order_of(d) == "defend" and sq.is_retasking(d), "old task while re-tasking")
        sq.focus = lead
        sq.version += 1
        d.belief = sq.message
        tick(2)
        self.assertTrue(
            sq.order_of(d) == "defend" and sq.retasks == 1, "pending details: clock not restarted"
        )
        tick(4.01)
        self.assertTrue(sq.order_of(d) == "attack" and not sq.is_retasking(d), "new task after τ")
        brief("screen")
        tick(5)
        brief("attack")
        tick(5.5)
        self.assertTrue(
            sq.order_of(d) == "attack" and not sq.is_retasking(d) and sq.retasks == 2, "switch back: free"
        )
        sq.retask_delay = 0
        brief("defend")
        self.assertEqual(sq.order_of(d), "defend", "τ = 0: belief used directly")

    def test_adaptive_hold(self) -> None:
        """Re-issuing a reverted order doubles the hold, letting it go halves it; bounded; off = fixed."""
        w, mk = mini_world()
        lead = mk("blue", "leader", 0)
        mk("blue", "drone", 50)
        sq = Squad(w, lead)
        sq.add(w.ships[1])
        sq.autonomy = "adaptive"
        sq.hold_adapt["enabled"] = True
        sq.hold_now = 10

        def revert(t: float, to: str) -> None:
            """Make the automation switch to `to` at time t, after the operator's order."""
            w.time = t
            sq._op_order = sq.order
            sq.override_timer = 0
            sq._recommend = lambda: {"order": to, "focus": None}  # type: ignore[method-assign]
            sq._automate()

        sq.set_order("attack")
        sq.command("squadDefend")
        self.assertTrue(sq.order == "defend" and sq.override_timer == 10)
        revert(10, "screen")
        self.assertTrue(sq.order == "screen" and sq._reverted is not None and sq._reverted.order == "defend")
        w.time = 14
        sq.command("squadDefend")
        self.assertTrue(sq.hold_now == 20 and sq.override_timer == 20 and sq.hold_stats["insist"] == 1)
        revert(40, "screen")
        w.time = 51
        sq.step(0)
        self.assertTrue(sq.hold_now == 10 and sq.hold_stats["noise"] == 1)
        for k in range(4):
            sq.command("squadAttack")
            revert(100 + 20 * k, "screen")
            w.time = 111 + 20 * k
            sq.step(0)
        self.assertEqual(sq.hold_now, 2.5, "bounded below")
        sq.command("squadAttack")
        revert(300, "screen")
        w.time = 302
        sq.command("squadDefend")
        sq.command("squadDefend")
        w.time = 305
        sq.command("squadAttack")
        self.assertEqual(sq.hold_now, 5, "a two-press order in between is not evidence; the re-issue counts")
        sq2 = Squad(w, lead)
        sq2.override_hold = 20
        sq2.command("squadAttack")
        self.assertTrue(sq2.override_timer == 20 and sq2._reverted is None, "disabled: fixed hold")


class TestScreen(unittest.TestCase):
    """Screen geometry and the split-screen rules."""

    def test_disk(self) -> None:
        """Screen slots lie on a disk perpendicular to the threat axis at screen_range."""
        w, mk, sq, ds = wing(6)
        sq.screen_split = False
        mk("red", "locust", 2000)
        sq.set_order("screen")
        for _ in range(30):
            sq._update_threat_axis(w.hostiles_of("blue"))
        for d in ds:
            self.assertAlmostEqual(sq.slot_for(d, Vec3()).x, sq.screen_range, delta=1)

    def test_two_stage(self) -> None:
        """The range ramps from screen_range to screen_hold on schedule."""
        w, mk = mini_world()
        sq = Squad(w, mk("blue", "leader", 0))
        sq.add(mk("blue", "drone", 10))
        sq.screen_range, sq.screen_hold, sq.screen_contract_after, sq.screen_contract_time = 500, 200, 8, 3
        self.assertAlmostEqual(sq.screen_range_now(), 500, places=9)
        sq.set_order("screen")
        w.time = 1
        sq.step(0)
        for t, r in ((9, 500), (10.5, 350), (21, 200)):
            w.time = t
            self.assertAlmostEqual(sq.screen_range_now(), r, places=9)
        sq.screen_hold = None
        self.assertAlmostEqual(sq.screen_range_now(), 500, places=9)

    def test_proportional_split_and_gate(self) -> None:
        """Two opposite clusters get one disk each, drones split by size; the gate and the switch work."""
        w, mk, sq, ds = wing(6)
        for x in (2000, 2010, -2000, -2010):
            mk("red", "locust", x)
        sq.set_order("screen")
        sq._update_screen_split(w.hostiles_of("blue"))
        self.assertEqual(len(sq.screen_axes), 2)
        xs = [sq.slot_for(d, Vec3()).x for d in ds]
        self.assertEqual(len([x for x in xs if abs(x - sq.screen_range) < 1]), 3)
        self.assertEqual(len([x for x in xs if abs(x + sq.screen_range) < 1]), 3)
        sq.screen_split_min = 4
        sq._update_screen_split(w.hostiles_of("blue"))
        self.assertTrue(not sq.screen_axes and not sq._screen_group, "gate: 3 per disk < 4 → single disk")
        sq.screen_split_min = 3
        sq._update_screen_split(w.hostiles_of("blue"))
        self.assertEqual(len(sq.screen_axes), 2)
        sq.screen_split = False
        sq._update_screen_split(w.hostiles_of("blue"))
        self.assertTrue(not sq.screen_axes and not sq._screen_group)

    def _split(self, groups: list[tuple[float, int]], rule: str = "threat", **attrs: Any) -> Squad:
        """Return a 12-drone screening squad after one split update against line groups."""
        w, mk, sq, _ = wing()
        line_groups(mk, groups)
        sq.screen_split_rule = rule
        for k, v in attrs.items():
            setattr(sq, k, v)
        sq.set_order("screen")
        sq._update_screen_split(w.hostiles_of("blue"))
        return sq

    def test_threat_aware(self) -> None:
        """The threat-aware split ignores decoys and later waves and splits for big simultaneous groups."""
        self.assertEqual(len(self._split([(1200, 16), (-1200, 3)]).screen_axes), 0)
        both = self._split([(1200, 10), (-1300, 10)])
        self.assertTrue(len(both.screen_axes) == 2 and len(both._screen_group) == 12)
        self.assertEqual(len(self._split([(800, 10), (-2400, 10)]).screen_axes), 0)
        self.assertEqual(len(self._split([(1200, 10), (-1300, 10)], "proportional").screen_axes), 2)

    def test_value_selector(self) -> None:
        """λ picks the urgency split, threat-aware, narrow or single screen at the breakpoints."""
        w, mk, sq, _ = wing()
        line_groups(mk, [(1200, 16), (-1300, 3)])
        sq.screen_split_rule = "value"
        sq.set_order("screen")
        sq.drone_value_model = {**sq.drone_value_model, "breaks": [6.5, 21]}

        def at(lam: float) -> tuple[str, int]:
            """Return the value policy and the number of screen axes at drone value lam."""
            sq.drone_value = lam
            sq.screen_axes = []
            sq._update_screen_split(w.hostiles_of("blue"))
            return sq.value_policy(), len(sq.screen_axes)

        self.assertEqual(at(0), ("urgency", 2))
        self.assertEqual(at(10), ("threat", 0))
        self.assertEqual(at(30), ("single", 0))
        model = {**sq.drone_value_model, "breaks": [6.5, 18, 47], "narrowOverlap": 2}
        together: list[tuple[float, int]] = [(1200, 10), (-1300, 10)]
        staggered: list[tuple[float, int]] = [(1200, 10), (-1700, 10)]

        def four(groups: list[tuple[float, int]], lam: float) -> Squad:
            """Return a value-rule squad facing the groups at drone value lam."""
            return self._split(groups, "value", drone_value_model=dict(model), drone_value=lam)

        self.assertEqual(four(together, 30).value_policy(), "narrow")
        self.assertEqual(len(four(together, 30).screen_axes), 2)
        self.assertEqual(len(four(staggered, 30).screen_axes), 0)
        self.assertEqual(len(four(staggered, 10).screen_axes), 2)
        self.assertEqual(four(together, 50).value_policy(), "single")

    def test_value_threshold(self) -> None:
        """n* = (λ·c0 − a0)/(a − λ·c1); λ = 0 covers every group, a large λ keeps one screen."""

        def setup(groups: list[tuple[float, int]], lam: float) -> Squad:
            """Return a value-threshold squad facing the groups at drone value lam."""
            return self._split(
                groups,
                "valueThreshold",
                drone_value_model={"a0": 0, "a": 1, "c0": 1, "c1": 0.1},
                drone_value=lam,
            )

        sq = setup([], 5)
        self.assertAlmostEqual(sq._value_threshold(), 10, places=9)
        sq.drone_value = 10
        self.assertEqual(sq._value_threshold(), np.inf)
        sq.drone_value = 0
        self.assertEqual(sq._value_threshold(), 1)
        sq.drone_value_model = {"a0": -4, "a": 1, "c0": 1, "c1": 0}
        sq.drone_value = 2
        self.assertAlmostEqual(sq._value_threshold(), 6, places=9)
        self.assertEqual(len(setup([(1200, 16), (-1300, 3)], 0).screen_axes), 2)
        self.assertEqual(len(setup([(1200, 16), (-1300, 3)], 5).screen_axes), 0)
        self.assertEqual(len(setup([(1200, 12), (-1300, 12)], 5).screen_axes), 2)
        self.assertEqual(len(setup([(800, 12), (-2400, 12)], 5).screen_axes), 2)
        self.assertEqual(len(setup([(1200, 12), (-1300, 12)], 50).screen_axes), 0)

    def test_new_contact(self) -> None:
        """A group appearing mid-fight gets a disk at once; the same groups present from the start do not."""

        def run(staggered: bool) -> int:
            """Return the number of screen axes for a near and a far group.

            staggered: the far group appears 5 s later.
            """
            w, mk, sq, _ = wing()
            sq.screen_split_rule = "threat"
            sq.set_order("screen")
            sq.split_threat = {
                **sq.split_threat,
                "minShare": 0,
                "minN": 1,
                "horizon": 15,
                "overlap": 6,
                "newContact": 2,
            }
            line_groups(mk, [(800, 10)])
            if not staggered:
                line_groups(mk, [(-2400, 10)])
            sq._update_screen_split(w.hostiles_of("blue"))
            if staggered:
                w.time = 5
                line_groups(mk, [(-2400, 10)])
                sq._update_screen_split(w.hostiles_of("blue"))
            return len(sq.screen_axes)

        self.assertEqual(run(False), 0)
        self.assertEqual(run(True), 2)

    def test_new_axis_and_defaults(self) -> None:
        """A small group off every known axis gets a disk mid-fight; split defaults match the JavaScript."""

        def run(new_axis: float, dist: float = 1500) -> int:
            """Return the number of screen axes for two opposite groups at the given newAxis setting."""
            w, mk, sq, _ = wing()
            sq.screen_split_rule = "threat"
            sq.set_order("screen")
            sq.max_axes = 4
            sq.split_threat = {**sq.split_threat, "newAxis": new_axis}
            line_groups(mk, [(1200, 10), (-1200, 10)])
            sq._update_screen_split(w.hostiles_of("blue"))
            for i in range(4):
                h = mk("red", "locust", 0)
                h.position.set(i * 5, 0, -dist)
                h.velocity.set(0, 0, 120)
            w.time = 1
            sq._update_screen_split(w.hostiles_of("blue"))
            return len(sq.screen_axes)

        self.assertEqual(run(0), 2)
        self.assertEqual(run(45), 3)
        self.assertEqual(run(45, 800), 2)
        w, mk = mini_world()
        sq = Squad(w, mk("blue", "leader", 0))
        self.assertEqual(
            (sq.split_threat["newAxis"], sq.split_threat["newContact"], sq.swarm_exit), (45, 4, 300)
        )
        self.assertEqual(sq.axes_cap, 3)
        sq.screen_split_rule = "threat"
        self.assertEqual(sq.axes_cap, 4)
        sq.max_axes = 3
        self.assertEqual(sq.axes_cap, 3)

    def test_map_gate_and_latch(self) -> None:
        """The swarm options minGroups and minDrones gate the split screen, and the latch holds it.

        minGroups 3 splits against three directions but not two; minDrones keeps small wings on one screen;
        the latch keeps a split going when a group is depleted.
        """

        def ring(mk: Any, angles: list[float]) -> list[list[Ship]]:
            """Place a group of 10 locusts about 1250 m out at each azimuth (rad); return the groups."""
            out = []
            for a in angles:
                g = []
                for i in range(10):
                    h = mk("red", "locust", 0)
                    r = 1250 + i * 5
                    h.object.position.set(npmath.cos(a) * r, 0, npmath.sin(a) * r)
                    h.velocity.set(-npmath.cos(a) * 120, 0, -npmath.sin(a) * 120)
                    g.append(h)
                out.append(g)
            return out

        def setup(angles: list[float], drones: int = 12, threat: dict[str, Any] | None = None) -> int:
            """Return the number of screen axes for groups at the given azimuths and threat settings."""
            w, mk, sq, _ = wing(drones)
            ring(mk, angles)
            sq.screen_split_rule = "threat"
            sq.set_order("screen")
            sq.split_threat.update(threat or {})
            sq._update_screen_split(w.hostiles_of("blue"))
            return len(sq.screen_axes)

        two, three = [0, np.pi], [0, 2 * np.pi / 3, 4 * np.pi / 3]
        gate = {"minGroups": 3, "minDrones": 8}
        self.assertEqual((setup(two), setup(three)), (2, 3))
        self.assertEqual(setup(two, 12, gate), 0)
        self.assertEqual(setup(three, 12, gate), 3)
        self.assertEqual(setup(three, 6, gate), 0)
        w, mk = mini_world()
        lead = mk("blue", "leader", 0)
        ds = [mk("blue", "drone", 10 + i) for i in range(12)]
        groups = ring(mk, three)

        def latched(latch: bool) -> tuple[int, int]:
            """Return the axis counts before and after one group drops out of a scan.

            latch: the threat rule's latch setting.
            """
            sq = Squad(w, lead)
            for d in ds:
                sq.add(d)
            sq.screen_split = True
            sq.screen_split_rule = "threat"
            sq.set_order("screen")
            sq.split_threat.update({**gate, "latch": latch})
            sq._update_screen_split(w.hostiles_of("blue"))
            first = len(sq.screen_axes)
            for h in groups[2]:
                h.alive = False
            sq._update_screen_split(w.hostiles_of("blue"))
            for h in groups[2]:
                h.alive = True
            return first, len(sq.screen_axes)

        self.assertEqual(latched(False), (3, 0))
        self.assertEqual(latched(True), (3, 2))

    def test_policy_switch(self) -> None:
        """set_screen_policy logs valid changes and ignores unknown or unchanged ones."""
        w, mk = mini_world()
        sq = Squad(w, mk("blue", "leader", 0))
        sq.screen_policy = "single"
        w.time = 3
        self.assertTrue(sq.set_screen_policy("urgency") and sq.screen_policy == "urgency")
        self.assertFalse(sq.set_screen_policy("urgency") or sq.set_screen_policy("bogus"))
        self.assertEqual(sq.policy_log, [{"t": 3, "from": "single", "to": "urgency"}])

    def test_track_picture(self) -> None:
        """Tracks are scanned every track_period s and extrapolated; new contacts wait for the next scan."""
        w, mk = mini_world()
        lead = mk("blue", "leader", 0)
        sq = Squad(w, lead)
        sq.track_period = 1
        a = mk("red", "locust", 1000)
        a.velocity.set(-100, 0, 0)
        pic = sq._picture(w.hostiles_of("blue"))
        self.assertTrue(len(pic) == 1 and pic[0].position.x == 1000 and pic[0].ref is a)
        w.tick += 1
        w.time = 0.5
        a.object.position.x = 950
        b = mk("red", "locust", 1200)
        pic = sq._picture(w.hostiles_of("blue"))
        self.assertTrue(len(pic) == 1 and abs(pic[0].position.x - 950) < 1e-9)
        w.tick += 1
        w.time = 1.0
        pic = sq._picture(w.hostiles_of("blue"))
        self.assertTrue(len(pic) == 2 and any(t.ref is b for t in pic))
        a.destroy(None)
        w.tick += 1
        self.assertTrue(all(t.ref is not a for t in sq._picture(w.hostiles_of("blue"))))
        self.assertTrue(all(isinstance(h, Ship) for h in Squad(w, lead)._picture(w.hostiles_of("blue"))))

    def test_sensor_picture(self) -> None:
        """track_range limits split clustering; sensor_delay hides a locust until its own delay has passed."""

        def setup(**attrs: Any) -> tuple[Any, Squad]:
            """Return a screening wing facing a near (1 km) and a far (3 km) group.

            The squad attributes in attrs are set first.
            """
            w, mk, sq, _ = wing()
            sq.set_order("screen")
            for x in (1000, -3000):
                sgn = 1 if x > 0 else -1
                for i in range(10):
                    mk("red", "locust", x + sgn * i * 5)
            for k, v in attrs.items():
                setattr(sq, k, v)
            return w, sq

        w, sq = setup()
        self.assertEqual((sq.track_range, sq.sensor_delay), (2500, 0))
        sq._update_screen_split(w.hostiles_of("blue"))
        self.assertEqual(len(sq.screen_axes), 0)
        w, sq = setup(track_range=4000, contact_range=4000)
        sq._update_screen_split(w.hostiles_of("blue"))
        self.assertEqual(len(sq.screen_axes), 2)
        w, sq = setup(track_range=4000, contact_range=4000, sensor_delay=5)
        sq._update_screen_split(w.hostiles_of("blue"))
        self.assertEqual(len(sq.screen_axes), 0)
        w.time = 200
        sq._update_screen_split(w.hostiles_of("blue"))
        self.assertEqual(len(sq.screen_axes), 2)


class TestSafety(unittest.TestCase):
    """The drone safety layer around the leader."""

    def test_safety_layer(self) -> None:
        """Dodges a collision course, ignores a safe pass, holds fire across the leader, can be disabled."""
        w, mk = mini_world()
        lead = mk("blue", "leader", 0)
        d = mk("blue", "drone", 0)
        d.object.position.set(0, 0, 200)
        d.velocity.set(0, 0, -100)
        dc = DroneController(world=w)
        d.controller = dc
        sq = Squad(w, lead)
        sq.add(d)

        def neutral() -> Controls:
            """Return mission controls that fly straight at half throttle, guns firing."""
            return Controls(
                pitch=0, yaw=0, roll=0, throttle=0.5, boost=False, fire_primary=True, fire_secondary=False
            )

        c = dc._safety(d, neutral())
        self.assertTrue(dc.safety_active and abs(c.pitch) + abs(c.yaw) > 0.1, "head-on: dodge")
        self.assertTrue(not c.fire_primary and dc.hold_fires == 1, "leader dead ahead: hold fire")
        d.object.position.set(300, 0, 200)
        c = dc._safety(d, neutral())
        self.assertTrue(not dc.safety_active and c.fire_primary, "safe pass")
        d.object.position.set(0, 0, 60)
        d.velocity.set(0, 0, 100)
        dc._safety(d, neutral())
        self.assertFalse(dc.safety_active, "receding")
        sq.safety["enabled"] = False
        d.object.position.set(0, 0, 200)
        d.velocity.set(0, 0, -100)
        dc._safety(d, neutral())
        self.assertFalse(dc.safety_active, "disabled")


class TestPortableSums(unittest.TestCase):
    """Simulation sums must not depend on the CPU."""

    def test_no_blas_products(self) -> None:
        """No matrix products (OpenBLAS picks its code by CPU) in the simulation packages."""
        src = Path(__file__).resolve().parent.parent / "src" / "swarmwars"
        for package in ("core", "flight", "entities", "ai", "combat", "swarm"):
            for f in (src / package).glob("*.py"):
                for node in ast.walk(ast.parse(f.read_text(encoding="utf-8"))):
                    self.assertFalse(
                        isinstance(node, ast.BinOp) and isinstance(node.op, ast.MatMult),
                        f"{f.name}:{getattr(node, 'lineno', 0)} uses @",
                    )


if __name__ == "__main__":
    unittest.main()
