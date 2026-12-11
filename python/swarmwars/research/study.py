"""Human-subjects study protocols (port of src/research/Study.js).

Counterbalanced within-subjects designs with NASA-TLX workload ratings after each trial. Every trial stores
its full deterministic replay.
"""

from __future__ import annotations

import copy
import re
from typing import TYPE_CHECKING, Any

from .telemetry import iso_now
from .version import sim_version

if TYPE_CHECKING:
    from ..game.game import Game


def williams_row(n: int, row: int) -> list[int]:
    """Return row `row` of the balanced Latin square (Williams design) for n conditions (n even)."""
    # Williams' first row for even n: 0, 1, n−1, 2, n−2, …; row r adds r (mod n). Across n rows every
    # condition appears once in each position and follows every other condition exactly once (first-order
    # carryover balanced).
    first = [0]
    a, b = 1, n - 1
    for k in range(1, n):
        if k % 2 == 1:
            first.append(a)
            a += 1
        else:
            first.append(b)
            b -= 1
    return [(c + row) % n for c in first]


DEFAULT_PROTOCOL: dict[str, Any] = {
    "name": "autonomy-x-comms-2x2",
    "description": (
        "Within-subjects 2×2: wing autonomy (manual, adaptive) × C2 comms (ideal, contested). 8 drones, "
        "Normal difficulty, 150 s trials."
    ),
    "trialSeconds": 150,
    "wing": 8,
    "difficulty": "normal",
    "conditions": [
        {"id": "M-I", "autonomy": "manual", "comms": "ideal"},
        {"id": "A-I", "autonomy": "adaptive", "comms": "ideal"},
        {"id": "M-C", "autonomy": "manual", "comms": "contested"},
        {"id": "A-C", "autonomy": "adaptive", "comms": "contested"},
    ],
    "seedBase": 5000,  # trial k uses seed seedBase + k (same scenarios for every participant)
}

LOA_PROTOCOL: dict[str, Any] = {
    "name": "loa-4level",
    "description": (
        "Within-subjects, 4 levels of automation (manual, consent, veto, adaptive), ideal comms. 8 drones, "
        "Normal difficulty, 150 s trials with locust swarms."
    ),
    "trialSeconds": 150,
    "wing": 8,
    "difficulty": "normal",
    "conditions": [
        {"id": "MAN", "autonomy": "manual", "comms": "ideal"},
        {"id": "CON", "autonomy": "consent", "comms": "ideal"},
        {"id": "VET", "autonomy": "veto", "comms": "ideal"},
        {"id": "ADA", "autonomy": "adaptive", "comms": "ideal"},
    ],
    "seedBase": 6000,
    "firstWave": 3,  # start at the swarm wave so automation choices matter immediately
}

# Screen policies an operator can choose before a trial (revealed value-of-drones protocol).
SCREEN_POLICIES: list[dict[str, str]] = [
    {
        "id": "urgency",
        "label": "Cover every group",
        "hint": "A separate drone screen for every attacking group.",
    },
    {
        "id": "threat",
        "label": "Cover the big groups arriving together",
        "hint": (
            "Separate screens only for large groups that arrive at about the same time; the rest are left to "
            "the nearest screen."
        ),
    },
    {
        "id": "single",
        "label": "One screen",
        "hint": "The whole wing forms one screen that swings toward the nearest threat.",
    },
]


def _cond(
    id_: str, wing: int, swarm: dict[str, Any], intel: str, expected: dict[str, list[float]]
) -> dict[str, Any]:
    """Return a revealed-protocol condition (adaptive wing, ideal comms) in the JavaScript's key order."""
    return {
        "id": id_,
        "autonomy": "adaptive",
        "comms": "ideal",
        "wing": wing,
        "swarm": swarm,
        "intel": intel,
        "expected": expected,
    }


# Revealed value of drones: before each trial the operator picks a screen policy, shown with the expected
# pilot damage and drones lost for that attack (Swarm Lab means, docs/FINDINGS.md section 14). Source of truth
# for the conditions: analysis/revealed_design.json.
REVEALED_PROTOCOL: dict[str, Any] = {
    "name": "revealed-drone-value",
    "description": (
        "Within-subjects, 6 swarm attacks of different shapes, each flown twice (12 trials). Before each one "
        "you choose how the adaptive wing screens you, seeing what each choice is expected to cost. 2 "
        "raiders + a locust swarm, ideal comms, up to 150 s per trial."
    ),
    "blocks": 2,
    "trialSeconds": 150,
    "wing": 12,
    "difficulty": "normal",
    "choosePolicy": True,
    "showExpected": True,
    "endAfterWave": True,
    "firstWave": 3,
    "conditions": [
        _cond(
            "D",
            12,
            {"axes": 2, "locusts": 48},
            "48 locusts in two groups of 24, from opposite directions, arriving together.",
            {"urgency": [12, 4.7], "threat": [23, 3.7], "single": [18, 2.8]},
        ),
        _cond(
            "C",
            12,
            {"axes": 3, "locusts": 48, "mainShare": 0.7},
            "48 locusts: a main group of 34 and two groups of 7, from three directions, arriving together.",
            {"urgency": [19, 4.9], "threat": [41, 2.6], "single": [33, 2.4]},
        ),
        _cond(
            "E8",
            8,
            {"axes": 3, "locusts": 48, "mainShare": 0.5},
            "48 locusts: groups of 24, 12 and 12 from three directions, arriving together. Your wing has "
            "only 8 drones.",
            {"urgency": [63, 5.8], "threat": [75, 4.7], "single": [90, 3.5]},
        ),
        _cond(
            "A24",
            12,
            {"axes": 3, "locusts": 24},
            "24 locusts in three groups of 8, from three directions, arriving together.",
            {"urgency": [19, 1.6], "threat": [18, 1.8], "single": [40, 1.1]},
        ),
        _cond(
            "E",
            12,
            {"axes": 3, "locusts": 48, "mainShare": 0.5},
            "48 locusts: groups of 24, 12 and 12 from three directions, arriving together.",
            {"urgency": [32, 4.9], "threat": [30, 4.0], "single": [61, 2.5]},
        ),
        _cond(
            "A12",
            12,
            {"axes": 3, "locusts": 48},
            "48 locusts in three groups of 16, from three directions, arriving together.",
            {"urgency": [57, 5.1], "threat": [56, 3.5], "single": [98, 2.2]},
        ),
    ],
    "seedBase": 7000,
}

# Variant in which the pilot may also switch the screen policy mid-fight (cyclePolicy; FINDINGS §30).
REVEALED_SWITCH_PROTOCOL: dict[str, Any] = {
    **REVEALED_PROTOCOL,
    "name": "revealed-drone-value-switch",
    "description": (
        f"{REVEALED_PROTOCOL['description']} During each trial you may also switch the screen policy (next "
        f"screen policy)."
    ),
    "policySwitch": True,
}

PROTOCOLS: dict[str, dict[str, Any]] = {
    p["name"]: p for p in (DEFAULT_PROTOCOL, LOA_PROTOCOL, REVEALED_PROTOCOL, REVEALED_SWITCH_PROTOCOL)
}

TLX_SCALES: list[dict[str, str]] = [
    {"id": "mental", "label": "Mental demand", "hint": "How mentally demanding was the task?"},
    {"id": "physical", "label": "Physical demand", "hint": "How physically demanding was the task?"},
    {"id": "temporal", "label": "Temporal demand", "hint": "How hurried or rushed was the pace?"},
    {
        "id": "performance",
        "label": "Performance",
        "hint": "How successful were you? (0 = perfect, 100 = failure)",
    },
    {
        "id": "effort",
        "label": "Effort",
        "hint": "How hard did you have to work to reach your level of performance?",
    },
    {
        "id": "frustration",
        "label": "Frustration",
        "hint": "How insecure, discouraged, irritated, stressed and annoyed were you?",
    },
]

# Stated value-of-drones item, asked after each trial with the TLX (λ in docs/RESEARCH_NOTES.md).
DRONE_VALUE_ITEM: dict[str, Any] = {
    "label": "Value of a drone",
    "hint": (
        "To keep one of your drones from being destroyed, how much damage to your own ship would you accept? "
        "Your ship has 200 points (shield 100 + hull 100)."
    ),
    "min": 0,
    "max": 100,
    "step": 5,
}


class Study:
    """One participant's study session.

    Condition order (Williams row, reversed in a second block), trials with their results and replays, TLX
    ratings; bundle() is the JSON the browser downloads.
    """

    def __init__(
        self, game: Game | None, participant: str | int, protocol: dict[str, Any] = DEFAULT_PROTOCOL
    ) -> None:
        """Create a session for participant under protocol, its condition order from the participant number.

        game runs the trials (None: protocol bookkeeping only, as in tests).
        """
        self.game = game
        self.protocol = protocol
        self.participant = str(participant)
        # The participant number is the digits of the participant id ("P07" → 7; none → 0); it picks the
        # Latin-square row.
        digits = re.sub(r"\D", "", self.participant)
        self.pnum = int(digits) if digits else 0
        self.choice: str | None = None
        n = len(protocol["conditions"])
        row = williams_row(n, self.pnum % n)
        # With two blocks the second runs the row in reverse (ABBA), balancing practice effects across the
        # session.
        self.order = [*row, *reversed(row)] if (protocol.get("blocks") or 1) > 1 else row
        self.trials: list[dict[str, Any]] = []
        self.index = 0
        self.started_at = iso_now()

    @property
    def done(self) -> bool:
        """Return whether all trials have been run."""
        return self.index >= len(self.order)

    @property
    def current(self) -> dict[str, Any]:
        """The current trial's condition."""
        return self.protocol["conditions"][self.order[self.index]]

    def run_overrides(self) -> dict[str, Any]:
        """Return the run settings of the current trial (Game.start_game overrides)."""
        c = self.current
        protocol = self.protocol
        out: dict[str, Any] = {
            # Trial k of every participant uses the same seed, so all participants face the same engagements
            # in each position.
            "seed": protocol["seedBase"] + self.index,
            "wing": c.get("wing") or protocol["wing"],
            "difficulty": protocol["difficulty"],
            "autonomy": c["autonomy"],
            "comms": c["comms"],
            "timeLimit": protocol["trialSeconds"],
            "studyCondition": c["id"],
            "firstWave": protocol.get("firstWave") or 1,
        }
        if c.get("swarm"):
            out["swarm"] = c["swarm"]
        if protocol.get("endAfterWave"):
            out["endAfterWave"] = True
        if protocol.get("choosePolicy") and self.choice:
            out["screenPolicy"] = self.choice
        if protocol.get("choosePolicy") and protocol.get("policySwitch"):
            out["policySwitch"] = True
            out["policyOrder"] = self.policy_order
        return out

    @property
    def policy_order(self) -> list[str]:
        """Return the order the screen policies are listed in for this participant.

        Reversed for odd participant numbers.
        """
        ids = [p["id"] for p in SCREEN_POLICIES]
        # Counterbalance the list order of the screen-policy menu across participants (a position bias would
        # otherwise look like a preference).
        return ids[::-1] if self.pnum % 2 else ids

    def choose_policy(self, id_: str) -> None:
        """Operator's screen-policy choice for the next trial (revealed value-of-drones protocol)."""
        if not any(p["id"] == id_ for p in SCREEN_POLICIES):
            raise ValueError(f"unknown screen policy {id_}")
        self.choice = id_

    def record_trial(self, result: dict[str, Any], recording: Any) -> None:
        """Store a finished trial (called by the Game when a trial ends)."""
        protocol = self.protocol
        t: dict[str, Any] = {
            "index": self.index,
            "condition": self.current,
            "seed": protocol["seedBase"] + self.index,
            "result": result,
            "replay": recording,  # the Recording; its end hash is set at the end of the tick
            "tlx": None,
            "comment": "",
        }
        if protocol.get("choosePolicy"):
            t.update(
                policy=self.choice,
                policyOrder=self.policy_order,
                shown=self.current.get("expected") if protocol.get("showExpected") else None,
            )
        self.trials.append(t)
        # A choice applies to one trial only; the next trial asks again.
        self.choice = None

    def record_tlx(self, tlx: dict[str, float], comment: str, drone_value: float | None = None) -> None:
        """Store the last trial's NASA-TLX ratings, comment and stated drone value.

        Raw TLX is the unweighted mean of the subscales.
        """
        t = self.trials[-1]
        t["droneValue"] = drone_value
        total: float = 0
        for s in TLX_SCALES:
            total = total + tlx[s["id"]]
        t["tlx"] = {**tlx, "raw": total / len(TLX_SCALES)}
        t["comment"] = comment
        # The TLX form closes the trial: advance to the next condition.
        self.index += 1

    def bundle(self) -> dict[str, Any]:
        """Return the session's JSON bundle (kind 'starfighter-study', kept for old files)."""
        return {
            "kind": "starfighter-study",
            "version": 1,
            "simVersion": sim_version()["id"],
            "protocol": copy.deepcopy(self.protocol),
            "participant": self.participant,
            "order": [self.protocol["conditions"][i]["id"] for i in self.order],
            "startedAt": self.started_at,
            "finishedAt": iso_now() if self.done else None,
            "trials": [
                {**t, "replay": t["replay"].to_json() if t["replay"] is not None else None}
                for t in self.trials
            ],
        }
