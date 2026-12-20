"""Central tunables (port of src/config.js). Units: SI (meters, seconds, kilograms, radians).

CONFIG is a nested dict whose keys keep the JavaScript camelCase spelling, so parameter paths
such as ``safety.radius`` mean the same thing in the Python and JavaScript labs and in JSON
files. Flight parameters are ``FlightParams`` objects built by ``make_flight_params``.

Experiments change CONFIG in place (sweeps, held parameters); ``fresh_config()`` returns an
untouched copy for code that needs the defaults.
"""

from __future__ import annotations

import copy
from typing import Any

from .flight.flight_model import make_flight_params


def _build() -> dict[str, Any]:
    """Return a new CONFIG dict with the default values."""
    return {
        "simHz": 60,  # fixed simulation step rate
        "arenaRadius": 5000,  # combat: warning beyond this distance from origin
        # Flight School training area, centred on its start point: warn, then return the student.
        "school": {"warnRadius": 5000, "returnRadius": 6000, "courseMargin": 400},
        "player": {
            "radius": 5,
            "shield": 100,
            "hull": 100,
            "shieldRegen": 10,
            "shieldRegenDelay": 3,
            # ~12 t crewed fighter. Main engine 4 g (7 g boosted), retro 3 g,
            # lateral RCS 7 g; flight computer G-limit 9 g (human pilot).
            "flight": make_flight_params(
                mass=12000,
                inertia=[60000, 80000, 30000],
                max_speed=140,
                boost_multiplier=1.8,
                accel=40,
                retro=30,
                lateral=70,
                g_limit=9,
                pitch_rate=1.8,
                yaw_rate=1.1,
                roll_rate=3.0,
                ang_accel=[9, 4.5, 14],
            ),
            "boost": {"max": 100, "drain": 35, "regen": 14},
            "lasers": {
                "hardpoints": [[-3.2, -1.4, -2], [3.2, -1.4, -2]],
                "cooldown": 0.11,
                "speed": 750,
                "damage": 10,
                "life": 1.6,
                "energyMax": 100,
                "energyCost": 3.2,
                "energyRegen": 22,
                "convergence": 450,
                "color": 0x55FFCC,
            },
            "missiles": {"count": 8, "cooldown": 0.8, "lockTime": 1.1, "lockCone": 0.2, "lockRange": 2600},
        },
        "enemy": {
            "radius": 7,
            "shield": 20,
            "hull": 40,
            "shieldRegen": 4,
            "shieldRegenDelay": 4,
            "flight": make_flight_params(
                mass=9000,
                inertia=[40000, 55000, 20000],
                max_speed=125,
                boost_multiplier=1.6,
                accel=36,
                retro=28,
                lateral=60,
                g_limit=9,
                pitch_rate=1.5,
                yaw_rate=0.9,
                roll_rate=2.6,
                ang_accel=[7, 3.5, 11],
            ),
            "lasers": {
                "hardpoints": [[-1.2, 0, -4], [1.2, 0, -4]],
                "cooldown": 0.32,
                "speed": 650,
                "damage": 6,
                "life": 1.8,
                "energyMax": 60,
                "energyCost": 4,
                "energyRegen": 10,
                "convergence": 400,
                "color": 0xFF4422,
            },
        },
        # Uncrewed wing drone: light, agile, no pilot → 20 g limit.
        "drone": {
            "radius": 3.5,
            "shield": 15,
            "hull": 25,
            "shieldRegen": 5,
            "shieldRegenDelay": 3,
            "flight": make_flight_params(
                mass=1500,
                inertia=[2000, 2500, 1200],
                max_speed=170,
                boost_multiplier=1.5,
                accel=60,
                retro=50,
                lateral=150,
                g_limit=20,
                pitch_rate=2.6,
                yaw_rate=1.6,
                roll_rate=4,
                ang_accel=[16, 9, 22],
            ),
            "lasers": {
                "hardpoints": [[0, -0.5, -2.5]],
                "cooldown": 0.28,
                "speed": 750,
                "damage": 4,
                "life": 1.6,
                "energyMax": 60,
                "energyCost": 3,
                "energyRegen": 14,
                "convergence": 400,
                "color": 0x66DDFF,
            },
            # Turreted proximity flak for point defense against small fast targets.
            # Enabled on evidence: vs 32 locusts it raised drone kill share 2–12% → 62–73% (RESEARCH_NOTES
            # §4).
            "flak": {
                "enabled": True,
                "speed": 520,
                "range": 650,
                "coneRad": 1.0,
                "cooldown": 0.8,
                "fuse": 10,
                "blast": 14,
                "damage": 10,
            },
        },
        "wingSizes": [0, 4, 8, 12],
        # Ship–ship contact (World._collide_ships): damage = max(0, v_n − threshold) · damagePerMps,
        # same law as asteroid hits. Locusts are excluded (they detonate by proximity).
        "collisions": {"ships": True, "threshold": 15, "damagePerMps": 0.6},
        # Update order of the boids sums (docs/RESEARCH_NOTES.md §2.5, §2.6). True: synchronous, every agent
        # reads one start-of-tick snapshot and NumPy computes all the sums at once (flock.boids_terms,
        # Squad.separation_terms); False: sequential, each agent reads its neighbours as the ship loop has
        # left them. flockSnapshot: the locusts' separation, alignment and cohesion; wingSnapshot: the drones'
        # formation separation. Synchronous by default since 2026-12-20 (validated with the lab:
        # lab/queries/snap.tsv, lab/queries/boids.tsv).
        "boids": {"flockSnapshot": True, "wingSnapshot": True},
        # Value-of-drones split rules (Squad.screenSplitRule 'value' / 'valueThreshold'). λ: pilot damage
        # points (shield + hull, 200 in all) one drone is worth. breaks: λ where the best split policy changes
        # (urgency split → threat-aware → single screen), pooled break-even points from two seed sets.
        # Optional fourth band (off by default): breaks: [6.5, 20.5, 36.5] puts a 'narrow' policy between
        # threat-aware and the single screen (split only for groups arriving within narrowOverlap s of the
        # first). Its gain did not replicate on a third seed set (FINDINGS §21), so the default stays
        # three-way. a0, a, c0, c1: marginal model of one extra disk for the threshold ablation (12 drones,
        # seeds 2001–2040, with commitment). See RESEARCH_NOTES §4.
        "droneValue": {
            "lambda": 10,
            "breaks": [6.5, 21],
            "narrowOverlap": 2,
            "a0": -14.6,
            "a": 3.09,
            "c0": 0.583,
            "c1": 0,
        },
        # Order switching (Squad): overrideHold = s an operator order suppresses adaptive automation;
        # delay = re-tasking dead time τ per drone and order change (0 = no switching cost);
        # leadSpeed = dead-time compensation, screen a swarm leadSpeed·τ m earlier (0 = off). RESEARCH_NOTES
        # §4.
        # 230 m/s (the locusts' boost speed) by default since FINDINGS §37; it acts only when delay > 0.
        "retask": {"overrideHold": 20, "delay": 0, "leadSpeed": 230},
        # Adaptive override hold (off by default): after the automation reverts an operator order, a re-issue
        # of that order within `window` s multiplies the hold by `factor` (max `max`); no re-issue divides it
        # (min `min`). Starts at overrideHold. Parameters fixed before testing (RESEARCH_NOTES §4).
        "holdAdapt": {"enabled": False, "min": 2.5, "max": 20, "factor": 2, "window": 10},
        # Drone safety layer around the crewed leader (DroneController._safety), active in every mode.
        #  • barrier: h = |r|² − R², require ḣ + α·h ≥ 0 (control barrier function, linear in v)
        #  • look-ahead: straight-line closest approach within `horizon` s closer than R → dodge sideways
        #  • hold fire when the leader is near the line of fire
        "safety": {
            "enabled": True,
            "radius": 40,
            "alpha": 2,
            "horizon": 2,
            "holdFire": True,
            "laserClear": 12,
            "flakClear": 25,
            "nearMiss": 25,
        },
        # Enemy kamikaze micro-drone (flocks via boids; see swarm/flock.py).
        "locust": {
            "radius": 2.5,
            "shield": 0,
            "hull": 8,
            "shieldRegen": 0,
            "shieldRegenDelay": 99,
            "flight": make_flight_params(
                mass=400,
                inertia=[300, 350, 200],
                max_speed=165,
                boost_multiplier=1.4,
                accel=60,
                retro=40,
                lateral=130,
                g_limit=15,
                pitch_rate=2.4,
                yaw_rate=1.6,
                roll_rate=4,
                ang_accel=[14, 9, 20],
            ),
        },
        # Human pilot G tolerance (see flight/pilot.py).
        "pilot": {"tolerance": 6, "negTolerance": 2.5, "onsetTau": 6, "recoverTau": 4, "glocDuration": 4},
        "missile": {
            "speed": 320,
            "accel": 260,
            "turnRate": 2.8,
            "life": 7,
            "damage": 85,
            "fuse": 6,
            "navGain": 4,
            "pursuitBias": 0.6,
        },
        # Difficulty presets. Multipliers apply to enemies unless noted.
        "difficulty": {
            "trainee": {
                "label": "Trainee",
                "skillCap": 0.25,
                "enemyDamage": 0.35,
                "enemyFireRate": 0.5,
                "enemySpeed": 0.8,
                "first": 1,
                "perWave": 1,
                "max": 4,
                "playerShieldRegen": 2.5,
                "pilotTolerance": 8,
                "autoTarget": True,
            },
            "normal": {
                "label": "Normal",
                "skillCap": 0.95,
                "enemyDamage": 1,
                "enemyFireRate": 1,
                "enemySpeed": 1,
                "first": 3,
                "perWave": 1,
                "max": 12,
                "playerShieldRegen": 1,
                "pilotTolerance": 6,
                "autoTarget": False,
            },
            "ace": {
                "label": "Ace",
                "skillCap": 1,
                "enemyDamage": 1.35,
                "enemyFireRate": 1.25,
                "enemySpeed": 1.08,
                "first": 4,
                "perWave": 2,
                "max": 16,
                "playerShieldRegen": 0.8,
                "pilotTolerance": 6,
                "autoTarget": False,
                "skillBonus": 0.2,
            },
        },
        "waves": {"first": 3, "perWave": 1, "max": 12, "breakTime": 5, "spawnMin": 1800, "spawnMax": 2600},
    }


CONFIG: dict[str, Any] = _build()


def fresh_config() -> dict[str, Any]:
    """Return a deep copy of the default CONFIG (unaffected by in-place experiment changes)."""
    return copy.deepcopy(_build())
