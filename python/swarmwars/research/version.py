"""Simulation version fingerprint (port of src/research/version.js).

The JavaScript stamps every replay, study bundle and Swarm Lab result with ``sim-<code hash>-cfg-<config
hash>``: FNV-1a (32-bit, over UTF-16 code units) of each file in SIM_FILES (path, then source text) and of
``JSON.stringify(CONFIG)``. While the JavaScript is the reference, the Python port is held bit-identical to
it, so Python results carry the same fingerprint, computed here from the same JavaScript sources: a Python
result and a JavaScript result with equal fingerprints come from the same simulation. The config hash is
computed from the Python CONFIG, so a port whose CONFIG drifted shows a different fingerprint.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any

from ..config import CONFIG
from ..core.jsnum import imul, js_json

ROOT = Path(__file__).resolve().parents[3]  # repository root (python/swarmwars/research → ../../..)

SIM_FILES = [
    "src/ai/FighterAI.js",
    "src/ai/steering.js",
    "src/combat/Projectiles.js",
    "src/combat/Weapons.js",
    "src/combat/ballistics.js",
    "src/combat/guidance.js",
    "src/core/Events.js",
    "src/core/World.js",
    "src/core/math.js",
    "src/core/rng.js",
    "src/core/units.js",
    "src/entities/PlayerController.js",
    "src/entities/Ship.js",
    "src/entities/Targeting.js",
    "src/flight/FlightModel.js",
    "src/flight/Pilot.js",
    "src/swarm/Comms.js",
    "src/swarm/DroneController.js",
    "src/swarm/Flock.js",
    "src/swarm/Squad.js",
    "src/swarm/metrics.js",
    "src/config.js",
    "src/game/Game.js",
    "src/game/Waves.js",
    "src/game/factory.js",
    "src/game/FlightSchool.js",
    "src/research/Experiment.js",
    "src/research/Replay.js",
    "vendor/three.module.min.js",
]


def fnv1a(text: str, h: int = 0x811C9DC5) -> int:
    """Return the 32-bit FNV-1a hash of text's UTF-16 code units, continuing from h (as version.js)."""
    data = text.encode("utf-16-le", "surrogatepass")
    for i in range(0, len(data), 2):
        h = imul(h ^ (data[i] | data[i + 1] << 8), 0x01000193)
    return h


def _hex(h: int) -> str:
    """Return h as 8 lowercase hex digits."""
    return format(h, "08x")


@lru_cache(maxsize=1)
def sim_version() -> dict[str, Any]:
    """Return {id, files, configHash}.

    id is "sim-<code hash>-cfg-<config hash>" ("sim-unknown-…" without sources).
    """
    config_hash = _hex(fnv1a(js_json(CONFIG)))
    try:
        h = 0x811C9DC5
        for f in SIM_FILES:
            h = fnv1a(f, h)
            h = fnv1a((ROOT / f).read_text(encoding="utf-8"), h)
        return {"id": f"sim-{_hex(h)}-cfg-{config_hash}", "files": len(SIM_FILES), "configHash": config_hash}
    except OSError:
        return {"id": f"sim-unknown-cfg-{config_hash}", "files": 0, "configHash": config_hash}
