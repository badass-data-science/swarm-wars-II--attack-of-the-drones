"""Screenshots for the blog posts and report.md, from the Python game rendered offscreen (Panda3D, OpenGL).

Writes 01 to 09 and 11 in blog-posts/images/ (or the directory given); make_lab_figure.py draws 10. The runs
are seeded, and a scripted pilot (sine-wave stick, three wing orders) flies the G-LOC and debrief shots.
Usage: PYTHONPATH=src python3 blog-posts/make_screenshots.py [OUT_DIR [cockpit|wing]]
"""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

import numpy as np
from panda3d.core import Filename, Point3, Vec3

from swarmwars.core import npmath
from swarmwars.frontend import coords
from swarmwars.frontend.app import SwarmWarsApp, parse_args, spectate_options
from swarmwars.research.study import DEFAULT_PROTOCOL

os.environ["XDG_DATA_HOME"] = tempfile.mkdtemp()  # recordings and study files stay out of the user's data
OUT = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).parent / "images").resolve()
PART = sys.argv[2] if len(sys.argv) > 2 else "all"  # cockpit | wing | all
SEED = 7
TRIAL = "seed=1003&drones=12&order=screen&raiders=2&locusts=32"  # the spectated Swarm Lab trial
FIGHT = 5.4  # s into it: the screen meets the swarm
ORDERS = {6 * 60: "squadAttack", 14 * 60: "squadFormUp", 21 * 60: "squadDefend"}  # tick → wing order

app = SwarmWarsApp(parse_args(["--offscreen", "--mute", "--size", "1600 900"]))


def shoot(name: str) -> None:
    """Render the present state (the simulation held) and save it as name."""
    paused, app.paused = app.paused, True
    app._sys_t = 0.0
    for _ in range(3):
        app.task_mgr.step()
    app.graphicsEngine.render_frame()
    app.win.save_screenshot(Filename.from_os_specific(str(OUT / name)))
    app.paused = paused
    print("wrote", name, flush=True)


def start(scenario: str, **settings: object) -> None:
    """Start a seeded run in the cockpit."""
    app.settings.update(settings)
    app.apply_settings()
    app.args.seed = SEED
    app.messages.clear()
    app.start_run(scenario)
    app.cam_mode = "cockpit"


def fly(ticks: int, scripted: bool = False) -> None:
    """Advance the run; the scripted pilot pulls hard on a sine-wave stick at full throttle."""
    g = app.game
    for _ in range(ticks):
        t = g.world.tick
        if scripted:
            s = t / 60
            app.input.axes.update(
                pitch=0.95 * npmath.sin(0.9 * s), roll=0.6 * npmath.sin(0.55 * s), yaw=0.3 * npmath.sin(0.7 * s)
            )
            app.input.down["throttleUp"] = t < 120
            if t in ORDERS:
                g.act(ORDERS[t])
        app._step()


def clear_flashes() -> None:
    """Remove the explosion flashes, which fade by the wall clock."""
    for node, *_ in app.fx:
        node.remove_node()
    app.fx = []


def side_camera(dt: float, p: object) -> None:
    """Stand off to the side of the leader and the locusts, framing both (an orbit view held still)."""
    w = app.world
    lead = np.array(coords.pos(p.position))
    swarm = np.mean([coords.pos(s.position) for s in w.ships if s.alive and s.kind == "locust"], axis=0)
    axis = (swarm - lead) / np.linalg.norm(swarm - lead)
    side = np.cross(axis, [0.0, 0.0, 1.0])
    app.camera.reparent_to(app.render)
    app.camera.set_pos(*(lead - axis * 45 - side * 28 + [0.0, 0.0, 16.0]))
    app.camera.look_at(Point3(*(lead + axis * 260)), Vec3(0, 0, 1))


def cockpit_shots() -> None:
    """Splash, Flight School, cockpit, G-LOC and debrief."""
    app.menus.splash()
    shoot("01-splash.png")

    start("school")
    fly(60)
    shoot("02-flight-school.png")

    start("combat", wing=8, autonomy="manual")
    fly(5 * 60)
    shoot("03-cockpit.png")

    start("combat", wing=8, autonomy="manual")
    app.systems.view = "control"
    app.messages.clear()
    fly(20 * 60, scripted=True)
    p = app.game.player
    app.messages.clear()  # they time out by the wall clock, which this run outpaces
    while not 0 < p.pilot.gloc <= 3.0 and app.game.world.tick < 60 * 60:  # until the middle of the next blackout
        fly(1, scripted=True)
    print("G-LOC at", app.game.world.time, [m[0] for m in app.messages])
    shoot("04-gloc-scope.png")
    fly(60 * 60 - app.game.world.tick, scripted=True)
    app.menus.show_debrief()
    shoot("09-debrief.png")
    app.menus.hide()
    app.systems.view = None


def wing_shots() -> None:
    """Consent proposal, the spectated screen, the map, the order parameters and the TLX."""
    start("combat", wing=8, autonomy="consent")
    while app.game.squad.proposal is None and app.game.world.tick < 120 * 60:
        fly(1)
    fly(60)
    print("proposal", app.game.squad.proposal)
    shoot("05-consent-proposal.png")

    app.start_spectate(spectate_options(TRIAL))
    app.game.spectate.step(round(FIGHT * 60) - 30)
    clear_flashes()
    for _ in range(30):  # half a second of explosions, about what the eye sees at once
        app.game.spectate.step(1)
        app.systems.after_step()
    app.messages.clear()
    app.cam_mode = "orbit"
    app._external_camera = side_camera
    shoot("06-swarm-screen-orbit.png")
    app.cam_mode = "cockpit"
    app.game.views["map"] = True
    shoot("07-tactical-map-screen.png")
    app.game.views["map"] = False

    app.start_spectate(spectate_options(TRIAL))  # again from the start, for the scope's full history
    for _ in range(round((FIGHT + 6) * 60)):
        app.game.spectate.step(1)
        app.systems.after_step()
    clear_flashes()
    app.messages.clear()
    app.cam_mode = "cockpit"
    app.systems.view = "swarm"
    shoot("08-order-parameters.png")
    app.systems.view = None

    app.start_study("7", DEFAULT_PROTOCOL)
    app.start_study_trial()
    fly(60)
    app.game.end_run("time")  # close the trial early: the questionnaire needs a recorded result
    app.menus.tlx()
    shoot("11-nasa-tlx.png")


for part, shots in (("cockpit", cockpit_shots), ("wing", wing_shots)):
    if PART in ("all", part):
        shots()
app.destroy()
