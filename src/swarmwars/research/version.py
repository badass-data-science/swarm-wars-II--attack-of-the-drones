"""Simulation version fingerprint, stamped into replays, telemetry, study bundles and Swarm Lab results.

A seed reproduces a fight only with the same simulation code and settings, so results carry
``py-<code hash>-cfg-<config hash>``: FNV-1a (32-bit, over UTF-16 code units, as the browser's version.js
computed it) of each file in SIM_FILES (path, then source text) and of the JSON of CONFIG. UI, HUD, audio,
menus and input code are left out, so cosmetic changes do not change it; tests/test_version.py fails if a
module of a simulation package is missing from SIM_FILES. Module docstrings and comments are hashed too, so a
comment-only edit changes the fingerprint.

Until 2026-12-12 the JavaScript was the reference and results carried the browser's ``sim-…`` fingerprint of
the JavaScript sources. The last one, JS_FINAL, is the simulation the Python port was verified bit-identical
to; the Python port took over from it unchanged. On 2026-12-16 the simulation moved to NumPy's math and
random numbers, and the golden outputs in tests/golden/ were regenerated from Python (scripts/rebaseline.py).
They carry CANON, the fingerprint they were made with.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any

from ..config import CONFIG
from ..core.jsnum import imul, js_json

PKG = Path(__file__).resolve().parents[1]  # src/swarmwars

# The browser's last fingerprint (commit 3dd4889): the simulation the golden outputs were recorded with.
JS_FINAL = "sim-49488c51-cfg-0d38f2c8"

# The fingerprint the golden outputs carry (written by scripts/rebaseline.py).
CANON = "py-396fb2bc-cfg-7394a259"

# Modules that affect a simulation's outcome (paths relative to src/swarmwars).
SIM_PACKAGES = ("ai", "combat", "core", "entities", "flight", "swarm")
SIM_FILES = [
    "ai/fighter_ai.py",
    "ai/steering.py",
    "combat/ballistics.py",
    "combat/guidance.py",
    "combat/projectiles.py",
    "combat/weapons.py",
    "core/events.py",
    "core/npmath.py",
    "core/jsnum.py",
    "core/mathutil.py",
    "core/obstacles.py",
    "core/rng.py",
    "core/units.py",
    "core/vec.py",
    "core/world.py",
    "entities/player_controller.py",
    "entities/ship.py",
    "entities/targeting.py",
    "flight/flight_model.py",
    "flight/pilot.py",
    "swarm/comms.py",
    "swarm/drone_controller.py",
    "swarm/flock.py",
    "swarm/metrics.py",
    "swarm/squad.py",
    "config.py",
    "game/game.py",
    "game/waves.py",
    "game/factory.py",
    "game/flight_school.py",
    "research/experiment.py",
    "research/replay.py",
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

    id is "py-<code hash>-cfg-<config hash>" ("py-unknown-…" without sources).
    """
    config_hash = _hex(fnv1a(js_json(CONFIG)))
    try:
        h = 0x811C9DC5
        for f in SIM_FILES:
            h = fnv1a(f, h)
            h = fnv1a((PKG / f).read_text(encoding="utf-8"), h)
        return {"id": f"py-{_hex(h)}-cfg-{config_hash}", "files": len(SIM_FILES), "configHash": config_hash}
    except OSError:
        return {"id": f"py-unknown-cfg-{config_hash}", "files": 0, "configHash": config_hash}


def from_golden(text: str) -> str:
    """Return golden output text with the fingerprint it was made with (CANON) replaced by the current one.

    Outputs carry the fingerprint of the code that made them, which changes with any edit to a simulation
    file; the tests compare results, so the recorded fingerprint stands for the current one. Any change to the
    simulation's results still shows as a difference. JS_FINAL (the browser era's) is replaced the same way.
    """
    now = sim_version()["id"]
    return text.replace(CANON, now).replace(JS_FINAL, now)
