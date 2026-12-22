"""Swarm Wars II in a Panda3D window, driven by the Python simulation.

    scripts/play_py.sh [--wing 8 --autonomy adaptive --comms ideal --difficulty normal --seed N | --school]
    scripts/play_py.sh --replay .smoke/replays/<file>.json      # watch a recording (verified at its end)
    scripts/play_py.sh --offscreen --presim 20 --screenshot .smoke/py.png [--camera chase]

The simulation advances only in Game.sim_step at a fixed 1/60 s (at most 6 steps per frame, as the browser);
pilot input reaches it through Game.input (held controls) and Game.act (discrete actions), so every run is
recorded. Recordings are written to .smoke/replays/ in a source checkout (paths.data_dir(); installed with
pip, ~/.local/share/swarm-wars-ii/replays) when a run ends or the window closes.

Keys: W/S throttle, arrows or Q/E stick, A/D rudder, Space guns, F missile, R/T targets, V flight assist,
Shift afterburner, 1–4 wing orders, N skip lesson, F1 cockpit/chase camera, F2 controller diagnostics,
Esc pause (Q quits while paused), Enter fly again after a run ends.
"""

from __future__ import annotations

import argparse
import copy
import gc
import json
import os
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np
from direct.filter.CommonFilters import CommonFilters
from direct.gui.OnscreenText import OnscreenText
from direct.showbase.ShowBase import ShowBase
from panda3d.core import (
    AmbientLight,
    CardMaker,
    ClockObject,
    ColorBlendAttrib,
    DirectionalLight,
    Geom,
    GeomLines,
    GeomNode,
    GeomPoints,
    GeomTriangles,
    GeomVertexArrayFormat,
    GeomVertexData,
    GeomVertexFormat,
    InternalName,
    NodePath,
    OmniBoundingVolume,
    PerspectiveLens,
    Point3,
    Quat,
    TextNode,
    TransparencyAttrib,
    Vec3,
    loadPrcFileData,
)

from .. import paths
from ..ai.fighter_ai import FighterAI
from ..config import CONFIG
from ..core import npmath
from ..core.jsnum import js_json
from ..core.vec import Quat as SimQuat
from ..core.vec import Vec3 as SimVec3
from ..game.game import Game
from ..research.replay import Recording
from . import coords, geometry
from .audio import Audio
from .cockpit import Cockpit
from .controls import DeviceInput
from .cues import Cues
from .geometry import Mesh, hex_rgba
from .hud import Hud, Proj, control_hints
from .menus import DEFAULT_SETTINGS, Menus, load_settings, save_settings
from .systems import Canvas, Systems
from .voice import Voice

H = 1 / 60
FOV_V = 75.0  # vertical field of view (degrees), as the browser
SUN_DIR = np.array([0.55, 0.35, -0.75]) / np.linalg.norm(
    [0.55, 0.35, -0.75]
)  # world/Environment.js (simulation axes)


# ---------------------------------------------------------------------- NumPy → Panda3D geometry
def _vertex_format() -> GeomVertexFormat:
    """Return the vertex format of geometry.Mesh.interleaved(): position, normal, RGBA (float32)."""
    arr = GeomVertexArrayFormat()
    arr.add_column(InternalName.get_vertex(), 3, Geom.NT_float32, Geom.C_point)
    arr.add_column(InternalName.get_normal(), 3, Geom.NT_float32, Geom.C_normal)
    arr.add_column(InternalName.get_color(), 4, Geom.NT_float32, Geom.C_color)
    return GeomVertexFormat.register_format(arr)


FMT = _vertex_format()


def _fill(vdata: GeomVertexData, rows: np.ndarray) -> None:
    """Copy float32 rows (N×10) into a vertex table."""
    vdata.unclean_set_num_rows(len(rows))
    if len(rows):
        memoryview(vdata.modify_array(0)).cast("B").cast("f")[:] = np.ascontiguousarray(
            rows, dtype=np.float32
        ).ravel()


def _never_cull(node: GeomNode) -> None:
    """Give a node whose vertices are rewritten every frame infinite bounds, so it is always drawn.

    Panda3D caches a Geom's bounds, and writing to its vertex data does not renew them: a layer first
    rendered empty would keep empty bounds and be culled for good.
    """
    node.modify_geom(0).set_bounds(OmniBoundingVolume())
    node.set_bounds(OmniBoundingVolume())
    node.set_final(True)


def mesh_node(name: str, mesh: Mesh) -> NodePath:
    """Return a static node drawing the mesh's triangles."""
    vdata = GeomVertexData(name, FMT, Geom.UH_static)
    _fill(vdata, mesh.interleaved())
    prim = GeomTriangles(Geom.UH_static)
    prim.add_consecutive_vertices(0, len(mesh.p))
    geom = Geom(vdata)
    geom.add_primitive(prim)
    node = GeomNode(name)
    node.add_geom(geom)
    return NodePath(node)


class DynamicLines:
    """Line segments (or points) rebuilt every frame from NumPy arrays: bolts, missiles, flak."""

    def __init__(self, parent: NodePath, name: str, thickness: float, points: bool = False) -> None:
        """Create an empty dynamic geometry node named name under parent.

        thickness is the line width or point size in pixels; points draws points instead of segments.
        """
        self.vdata = GeomVertexData(name, FMT, Geom.UH_dynamic)
        self.prim = GeomPoints(Geom.UH_dynamic) if points else GeomLines(Geom.UH_dynamic)
        geom = Geom(self.vdata)
        geom.add_primitive(self.prim)
        node = GeomNode(name)
        node.add_geom(geom)
        self.np = parent.attach_new_node(node)
        self.np.set_light_off()
        self.np.set_render_mode_thickness(thickness)
        _never_cull(node)

    def set(self, p: np.ndarray, c: np.ndarray) -> None:
        """Draw vertices p (N×3, consecutive pairs for lines) with colours c (N×4)."""
        n = len(p)
        rows = np.zeros((n, 10), dtype=np.float32)
        if n:
            rows[:, 0:3] = p
            rows[:, 6:10] = c
        _fill(self.vdata, rows)
        self.prim.clear_vertices()
        if n:
            self.prim.add_consecutive_vertices(0, n)
        if n:
            self.np.show()
        else:
            self.np.hide()


# Box corners as (±1, ±1, ±1) in (u, v, along) and the 12 triangles of its 6 faces, as corner indices.
_BOX_CORNERS = np.array([[x, y, z] for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)], dtype=float)
_BOX_TRIS = np.array(
    [
        0,
        1,
        3,
        0,
        3,
        2,
        4,
        6,
        7,
        4,
        7,
        5,
        0,
        4,
        5,
        0,
        5,
        1,
        2,
        3,
        7,
        2,
        7,
        6,
        0,
        2,
        6,
        0,
        6,
        4,
        1,
        5,
        7,
        1,
        7,
        3,
    ]
)


class DynamicBolts:
    """Laser bolts as glowing boxes along their velocity, rebuilt every frame (the browser's Projectiles.js).

    Each bolt is two additive boxes: a 0.9 × 0.9 × 9 m glow in the laser's colour at 45 % and a 0.22 × 0.22
    × 7 m core, its colour 60 % of the way to white. Boxes, not lines, so a bolt seen end on (the pilot's own
    shots, flying away from the guns) still shows as a bright square that shrinks with range.
    """

    SIZES = ((0.45, 4.5), (0.11, 3.5))  # (half-width, half-length) m: glow, core

    def __init__(self, parent: NodePath, name: str) -> None:
        """Create an empty, unlit, additive layer named name under parent."""
        self.vdata = GeomVertexData(name, FMT, Geom.UH_dynamic)
        self.prim = GeomTriangles(Geom.UH_dynamic)
        geom = Geom(self.vdata)
        geom.add_primitive(self.prim)
        node = GeomNode(name)
        node.add_geom(geom)
        self.np = parent.attach_new_node(node)
        self.np.set_light_off()
        self.np.set_two_sided(True)
        self.np.set_depth_write(False)
        self.np.set_attrib(
            ColorBlendAttrib.make(
                ColorBlendAttrib.M_add, ColorBlendAttrib.O_incoming_alpha, ColorBlendAttrib.O_one
            )
        )
        self.np.set_bin("fixed", 10)
        _never_cull(node)

    def set(self, pos: np.ndarray, vel: np.ndarray, rgb: np.ndarray) -> None:
        """Draw bolts centred at pos (N×3, Panda axes) moving along vel (N×3) in colours rgb (N×3, 0..1)."""
        n = len(pos)
        if n == 0:
            self.np.hide()
            return
        d = vel / np.maximum(np.linalg.norm(vel, axis=1, keepdims=True), 1e-9)
        # Any two unit vectors perpendicular to the flight direction (up is Panda +Z; +X when d is vertical).
        ref = np.where(np.abs(d[:, 2:3]) > 0.9, [[1.0, 0.0, 0.0]], [[0.0, 0.0, 1.0]])
        u = np.cross(d, ref)
        u /= np.linalg.norm(u, axis=1, keepdims=True)
        v = np.cross(d, u)
        white = np.ones_like(rgb)
        colours = (np.c_[rgb, np.full(n, 0.45)], np.c_[rgb + (white - rgb) * 0.6, np.ones(n)])
        rows = []
        for (hw, hl), col in zip(self.SIZES, colours, strict=True):
            c = _BOX_CORNERS[_BOX_TRIS]  # 36 × 3
            pts = (
                pos[:, None, :]
                + c[None, :, 0:1] * hw * u[:, None, :]
                + c[None, :, 1:2] * hw * v[:, None, :]
                + c[None, :, 2:3] * hl * d[:, None, :]
            )
            r = np.zeros((n, 36, 10), dtype=np.float32)
            r[:, :, 0:3] = pts
            r[:, :, 6:10] = col[:, None, :]
            rows.append(r.reshape(-1, 10))
        _fill(self.vdata, np.concatenate(rows))
        self.prim.clear_vertices()
        self.prim.add_consecutive_vertices(0, 72 * n)
        self.np.show()


class FrontGame(Game):
    """The game, with control names for lesson texts taken from the connected controller."""

    def action_label(self, action: str, long: bool = True) -> str | None:
        """Return the control bound to an action as printed on the controller."""
        inp = self.input
        return inp.label(action, long) if isinstance(inp, DeviceInput) else None

    def pad_style(self, gp: Any) -> str | None:
        """Return 'dualAction' for the Logitech Dual Action."""
        return "dualAction" if gp is not None else None


# ---------------------------------------------------------------------- the app
class SwarmWarsApp(ShowBase):
    """Window, scene, cockpit, HUD and the fixed-step loop around a FrontGame."""

    def __init__(self, args: argparse.Namespace) -> None:
        """Open the window and build the scene, cockpit, HUD, menus and sound from the command-line args."""
        loadPrcFileData(
            "",
            f'window-title Swarm Wars II (Python, Panda3D trial)\nwin-size {args.size}\n'
            'framebuffer-multisample 1\nmultisamples 4\nsync-video 1\n'
            f"audio-library-name {'null' if args.offscreen or args.mute else 'p3openal_audio'}\n"
            'notify-level-glxdisplay error\nnotify-level warning\n'
            + ("window-type offscreen\n" if args.offscreen else ""),
        )
        super().__init__()
        self.args = args
        self.disable_mouse()
        self.set_background_color(0.01, 0.012, 0.022, 1)
        # Saved settings (not for offscreen runs, which must not depend on this machine's choices), then the
        # command line on top.
        self.persist = not args.offscreen
        self.settings = load_settings() if self.persist else copy.deepcopy(DEFAULT_SETTINGS)
        for key, val in (
            ("wing", args.wing),
            ("autonomy", args.autonomy),
            ("comms", args.comms),
            ("difficulty", args.difficulty),
        ):
            if val is not None:
                self.settings[key] = val
        if args.invert_pitch:
            self.settings["invertPitch"] = True
        if args.no_bloom:
            self.settings["bloom"] = False
        if args.no_voice:
            self.settings["voice"] = False
        self.input = DeviceInput(
            self,
            invert_pitch=self.settings["invertPitch"],
            store=self.settings["bindings"],
            on_change=lambda: self._save_settings(),
        )
        st = self.settings
        self.game = FrontGame(
            seed=args.seed if args.seed is not None else int(time.time()) & 0x7FFFFFFF,
            inp=self.input,
            difficulty=st["difficulty"],
            settings={"wing": st["wing"], "autonomy": st["autonomy"], "comms": st["comms"]},
        )
        if args.seed is None and isinstance(st.get("nextSeed"), int):
            self.game.set_next_seed(st["nextSeed"])
        self.messages: list[tuple[str, tuple[float, float, float, float], float]] = []
        self.game.on_message = self._message
        self.world = self.game.world
        self.world.events.on("shipDestroyed", self._on_destroyed)
        self.world.events.on("boltHit", self._on_bolt_hit)
        self.world.events.on("locustDetonated", self._on_locust_detonated)
        self.audio = Audio(self, paths.cache_dir() / "sounds")
        self.voice = Voice(enabled=not (args.offscreen or args.mute))
        self.voice.enabled = self.voice.enabled and self.settings["voice"]
        self.audio.set_volume(self.settings["volume"])
        self.cues = Cues(self.game, self.audio, self.voice)
        self.systems = Systems(self.game)
        self.paused = False
        self.acc = 0.0
        self.cam_mode = args.camera
        self.head = [0.0, 0.0]  # head look yaw, pitch (rad)
        self.shake_rng = np.random.default_rng()  # cosmetic camera shake, unseeded
        self.show_diag = False
        self.autopilot: FighterAI | None = None
        self.replay: Recording | None = None
        self._saved: Recording | None = None
        self._fov_size = (0, 0)
        self._gates_key: Any = None
        self.spectate_opts: dict[str, Any] | None = None
        self.speed = 1.0  # spectating: simulated seconds per real second
        self._ext: dict[str, Any] | None = None  # orbit / tactical camera state
        self._hud_t = 0.0
        self._sys_t = 0.0
        self._fps = 0.0

        self._build_lights()
        self._build_world()
        self._build_hud()
        self._build_cockpit()
        self.filters = CommonFilters(self.win, self.cam)
        self.bloom = False
        self._set_bloom(self.settings["bloom"])
        self.menus = Menus(self, Canvas(self.pixel2d, self._font, sort=60))
        self._end_t: float | None = None  # wall time when the run (or replay) ended, for the end-of-run menu

        for kind, stats in (
            ("player", "player"),
            ("raider", "enemy"),
            ("drone", "drone"),
            ("locust", "locust"),
            ("target", "enemy"),
        ):
            self._template(kind, CONFIG[stats]["radius"]).prepare_scene(
                self.win.get_gsg()
            )  # no first-use hitch
        if args.study is not None:
            from ..research.study import DEFAULT_PROTOCOL, PROTOCOLS

            self.start_study(args.study, PROTOCOLS[args.protocol] if args.protocol else DEFAULT_PROTOCOL)
        elif args.spectate is not None:
            self.start_spectate(spectate_options(args.spectate))
        elif args.replay:
            self.watch_replay(Path(args.replay))
        elif (
            args.school
            or args.autopilot
            or args.presim
            or args.screenshot
            or args.seed is not None
            or args.time_limit
        ):
            self.start_run("school" if args.school else "combat")
        else:
            self.menus.splash()
        self.task_mgr.add(self._update, "update")
        gc.collect()
        gc.freeze()  # the scene and asteroid field are permanent: keep them out of full collections

    # ------------------------------------------------------------------ runs
    def start_run(self, scenario: str | None) -> None:
        """Start a fresh mission: 'combat', 'school', or None for the same kind as the last one.

        The command-line seed and time limit apply to the first run only.
        """
        a = self.args
        overrides: dict[str, Any] = {}
        if a.seed is not None:
            overrides["seed"] = a.seed
            a.seed = None
        if a.time_limit:
            overrides["timeLimit"] = a.time_limit
        self.save_recording()
        self.replay = None
        if scenario is None:
            scenario = self.game.last_start.get("scenario") or "combat"
        self.game.start_game({"scenario": scenario, "overrides": overrides})
        self._after_start()
        self._save_settings()

    def fly_again(self) -> None:
        """Repeat the current mission with the same seed and setup."""
        self.save_recording()
        if self.replay is not None or not self.game.run:
            self.start_run(None)
            return
        self.game.fly_again()
        self._after_start()

    def watch_replay(self, src: Path | Recording | None) -> None:
        """Watch a recording; its state hash is checked at its end.

        The recording is a file (from the browser or Python) or a Recording.
        """
        if src is None:
            return
        self.save_recording()
        try:
            rec = Recording.from_json(json.loads(src.read_text())) if isinstance(src, Path) else src
        except (OSError, ValueError, KeyError) as e:
            self._message(f"Cannot read replay: {e}", "#ff5040")
            return
        self.replay = rec
        self.game.start_game({"replay": rec})
        self.cam_mode = "chase"
        self._after_start()
        self._message(f"REPLAY {src.name if isinstance(src, Path) else 'of the last run'}", "#79c9ff")

    def start_spectate(self, opts: dict[str, Any]) -> None:
        """Watch a Swarm Lab trial in 3D (the same engagement the lab measures, step for step)."""
        self.save_recording()
        self.replay = None
        self.spectate_opts = dict(opts)
        self.game.start_spectate(opts)
        self.cam_mode = "chase"
        self.speed = 1.0
        self._after_start()
        self.messages = self.messages[-2:]  # keep the trial's title lines, not the launch line

    def branch(self) -> None:
        """Take control at this point of the replay; the new recording keeps everything up to here."""
        if self.game.branch_from_replay():
            self.replay = None
            self.cam_mode = "cockpit"
            self.acc = 0.0
            self._end_t = None
            self._saved = None
            self.resume()

    # ------------------------------------------------------------------ study mode
    def study_dir(self) -> Path:
        """Return the directory where sessions are saved as they go.

        $XDG_DATA_HOME/swarm-wars-ii/studies (the browser keeps them in localStorage).
        """
        base = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share")
        return base / "swarm-wars-ii" / "studies"

    def _study_name(self) -> str:
        """Return the session's file name, as the browser downloads it."""
        st = self.game.study
        assert st is not None
        return f"starfighter-study-{st.protocol['name']}-P{st.participant}.json"

    def start_study(self, participant: str, protocol: dict[str, Any]) -> None:
        """Begin a study session and show the first briefing."""
        self.save_recording()
        self.replay = None
        self.paused = False
        self.game.start_study(participant, protocol)
        self.menus.study_brief()

    def start_study_trial(self) -> None:
        """Fly the study's current trial."""
        self.save_recording()
        self.replay = None
        self.game.start_study_trial()
        self.cam_mode = "cockpit"
        self._after_start()

    def save_study(self) -> Path | None:
        """Save the session so far (after every trial and every rating; overwrites the participant's file)."""
        if self.game.study is None:
            return None
        d = self.study_dir()
        try:
            d.mkdir(parents=True, exist_ok=True)
            p = d / self._study_name()
            p.write_text(js_json(self.game.study.bundle()), encoding="utf-8")
            return p
        except OSError as e:
            self._message(f"Could not save the study session: {e}", "#ff5040")
            return None

    def download_study(self) -> Path | None:
        """Export the session as one JSON file to the downloads folder (the browser's study download)."""
        if self.game.study is None:
            return None
        p = self.downloads() / self._study_name()
        p.write_text(js_json(self.game.study.bundle()), encoding="utf-8")
        self._message(f"Study data saved: {p}", "#7dffc4")
        print(f"study data saved: {p}")
        return p

    def abort_study(self) -> None:
        """Stop the study, keeping its data (saved and exported), and go to the main menu."""
        self.save_recording()
        self.save_study()
        self.download_study()
        self.to_main_menu()

    def resume(self) -> None:
        """Close the menu and carry on."""
        self.menus.hide()
        self.paused = False

    def to_main_menu(self) -> None:
        """Leave the run for the main menu."""
        self.save_recording()
        self.replay = None
        self.paused = False
        self.game.to_main_menu()
        for np_ in list(self.ship_nodes.values()):
            np_.remove_node()
        self.ship_nodes.clear()
        self.messages.clear()
        self.voice.cancel()
        self.menus.main()

    def last_recording(self) -> Recording | None:
        """Return the most recent run's recording (the current one, else the last finished one)."""
        return self.game.recording or self.game.last_recording

    def set_next_seed(self, n: int) -> None:
        """Choose the next mission's seed."""
        self.game.set_next_seed(n)
        self._save_settings()

    def apply_settings(self) -> None:
        """Apply the settings (after a menu change) and save them."""
        st, g = self.settings, self.game
        g.settings.update(wing=st["wing"], autonomy=st["autonomy"], comms=st["comms"])
        g.difficulty_id = st["difficulty"]
        self.audio.set_volume(st["volume"])
        self.voice.enabled = st["voice"] and self.voice.cmd is not None and not self.args.mute
        if self.voice.enabled:
            self.voice.say("Voice warnings on.", key="voiceOn", cooldown=0)
        self.input.invert_pitch = st["invertPitch"]
        self._set_bloom(st["bloom"])
        self._save_settings()

    def _save_settings(self) -> None:
        """Write the settings file (interactive runs only), with the seed cursor."""
        if self.persist:
            self.settings["nextSeed"] = self.game.next_seed
            save_settings(self.settings)

    def _set_bloom(self, on: bool) -> None:
        """Turn bloom on or off."""
        if on and not self.bloom:
            self.bloom = bool(
                self.filters.set_bloom(
                    blend=(0.3, 0.4, 0.3, 0.0),
                    mintrigger=0.72,
                    maxtrigger=1.0,
                    desat=0.4,
                    intensity=1.6,
                    size="medium",
                )
            )
        elif not on and self.bloom:
            self.filters.del_bloom()
            self.bloom = False

    # ------------------------------------------------------------------ files
    def downloads(self) -> Path:
        """Where exports go: ~/Downloads if it exists (as the browser), else paths.data_dir()."""
        return paths.downloads()

    def replay_dirs(self) -> list[Path]:
        """Folders searched for recordings."""
        return [paths.data_dir() / "replays", self.downloads()]

    def replay_files(self) -> list[Path]:
        """Return the recordings in replay_dirs: this front end's and exported ones."""
        out: list[Path] = []
        for d in self.replay_dirs():
            if d.is_dir():
                out += [
                    p for p in d.glob("*.json") if p.name.startswith(("py-replay-", "starfighter-replay-"))
                ]
        return out

    def export_replay(self, rec: Recording | None = None) -> None:
        """Write a recording where the browser downloads it (starfighter-replay-<seed>-<ms>.json)."""
        g = self.game
        rec = rec or g.recording or g.last_recording
        if rec is None:
            self._message("No recording to export", "#ffc04d")
            return
        if rec is g.recording and rec.end_tick is None:
            from ..research.replay import state_hash

            rec = Recording.from_json(rec.to_json())  # a snapshot of the run so far, ending now
            rec.end_tick, rec.end_hash = g.world.tick, state_hash(g.world)
        path = self.downloads() / f"starfighter-replay-{rec.header['seed']}-{int(time.time() * 1000)}.json"
        path.write_text(js_json(rec.to_json()))
        self._message(f"Replay saved: {path}", "#7dffc4")

    def export_telemetry(self) -> None:
        """Write the run's telemetry (starfighter-telemetry-<ms>.json)."""
        path = self.downloads() / f"starfighter-telemetry-{int(time.time() * 1000)}.json"
        path.write_text(js_json(self.game.telemetry.to_json()))
        self._message(f"Telemetry saved: {path}", "#7dffc4")

    def _step(self) -> None:
        """One simulation tick, then sample the scopes."""
        self.game.sim_step(H)
        self.systems.after_step()

    def _after_start(self) -> None:
        """Reset per-run front-end state."""
        self.acc = 0.0
        self.systems.clear()
        self._end_t = None
        self.paused = False
        self.menus.hide()
        self._saved = None
        self._gates_key = None
        self._ext = None
        self.autopilot = (
            FighterAI(world=self.world, skill=0.6, rng_key="autopilot") if self.args.autopilot else None
        )
        for np_ in list(self.ship_nodes.values()):
            np_.remove_node()
        self.ship_nodes.clear()
        g = self.game
        self._message(
            f"{'FLIGHT SCHOOL' if g.run.get('scenario') == 'school' else 'LAUNCH'} · seed {g.run['seed']}",
            "#7dffc4",
        )

    def save_recording(self) -> Path | None:
        """Write the current live run's recording to paths.data_dir()/replays (once per run)."""
        g = self.game
        rec = g.recording
        if rec is None or rec is self._saved or not rec.controls:
            return None
        if rec.end_tick is None:
            from ..research.replay import state_hash

            rec.end_tick, rec.end_hash = g.world.tick, state_hash(g.world)
        out = paths.data_dir() / "replays"
        out.mkdir(parents=True, exist_ok=True)
        path = out / f"py-replay-{rec.header['seed']}-{int(time.time())}.json"
        path.write_text(js_json(rec.to_json()))
        self._saved = rec
        print(f"recording saved: {path}")
        return path

    # ------------------------------------------------------------------ scene
    def _build_lights(self) -> None:
        """Sun and ambient light for the world."""
        sun = DirectionalLight("sun")
        sun.set_color((1.25, 1.18, 1.08, 1))
        self.sun_np = self.render.attach_new_node(sun)
        sx, sy, sz = SUN_DIR
        self.sun_np.look_at(Vec3(-sx, sz, -sy))  # shines from the sun toward the scene (Panda3D axes)
        amb = AmbientLight("ambient")
        amb.set_color((0.16, 0.19, 0.26, 1))
        self.render.set_light(self.sun_np)
        self.render.set_light(self.render.attach_new_node(amb))

    def _build_world(self) -> None:
        """Stars, the asteroid field, projectile layers and ship templates."""
        p, c = geometry.stars()
        rows = np.zeros((len(p), 10), dtype=np.float32)
        rows[:, 0:3], rows[:, 6:10] = p, c
        vdata = GeomVertexData("stars", FMT, Geom.UH_static)
        _fill(vdata, rows)
        prim = GeomPoints(Geom.UH_static)
        prim.add_consecutive_vertices(0, len(p))
        geom = Geom(vdata)
        geom.add_primitive(prim)
        gn = GeomNode("stars")
        gn.add_geom(geom)
        self.stars = self.camera.attach_new_node(gn)
        self.stars.set_compass()
        self.stars.set_light_off()
        self.stars.set_bin("background", 0)
        self.stars.set_depth_write(False)
        self.stars.set_depth_test(False)
        self.stars.set_render_mode_thickness(2)

        obs = self.world.obstacles
        centers = np.array([coords.pos(o.position) for o in obs], dtype=float)
        radii = np.array([o.radius for o in obs], dtype=float)
        self.asteroids = mesh_node("asteroids", geometry.asteroid_field(centers, radii))
        self.asteroids.reparent_to(self.render)

        self.bolts = DynamicBolts(self.render, "bolts")
        self.trails = DynamicLines(self.render, "missiles", 3.0)
        self.flak = DynamicLines(self.render, "flak", 6.0, points=True)
        self.ship_nodes: dict[int, NodePath] = {}
        self._templates: dict[tuple[str, float], NodePath] = {}
        self.gate_root = self.render.attach_new_node("gates")
        self.fx_root = self.render.attach_new_node("fx")
        self.fx_root.set_light_off()
        self.fx_root.set_transparency(TransparencyAttrib.M_alpha)
        self.fx_root.set_depth_write(False)
        self.fx: list[tuple[NodePath, float, float]] = []
        v, f = geometry.icosphere(1)
        self._boom = mesh_node("boom", geometry.triangles(v, f, hex_rgba(0xFFB060)))
        self.player_np = self.render.attach_new_node("player-frame")

        self.cam_lens = self.camLens
        self.cam_lens.set_near_far(0.5, 60000)

    def _template(self, kind: str, radius: float) -> NodePath:
        """Return the model for a ship kind and size (built once)."""
        key = (kind, radius)
        if key not in self._templates:
            body, glow = geometry.ship(kind, radius)
            root = NodePath(f"ship-{kind}")
            mesh_node("body", body).reparent_to(root)
            g = mesh_node("glow", glow)
            g.reparent_to(root)
            g.set_light_off()
            self._templates[key] = root
        return self._templates[key]

    def _build_cockpit(self) -> None:
        """Build the cockpit: a separate scene drawn after the world with the depth buffer cleared.

        As the browser does.
        """
        self.cockpit = NodePath("cockpit")
        lens = PerspectiveLens()
        lens.set_near_far(0.01, 10)
        self.cockpit_lens = lens
        cam = self.cockpit.attach_new_node(_camera_node("cockpit-cam", lens))
        self.cockpit_cam = cam
        dr = self.win.make_display_region()
        dr.set_sort(5)  # after the world (0), before the 2D HUD layer (10)
        dr.set_clear_depth_active(True)
        dr.set_camera(cam)
        self.cockpit_dr = dr
        sun = DirectionalLight("cockpit-sun")
        sun.set_color((0.9, 0.85, 0.8, 1))
        self.cockpit_sun = self.cockpit.attach_new_node(sun)
        amb = AmbientLight("cockpit-amb")
        amb.set_color((0.22, 0.24, 0.3, 1))
        self.cockpit.set_light(self.cockpit_sun)
        self.cockpit.set_light(self.cockpit.attach_new_node(amb))
        self.cockpit_rig = Cockpit(self.cockpit, self.win, self._font, mesh_node)

    def _build_hud(self) -> None:
        """Build the HUD canvas (hud.py), the message and status text and the G-vision overlay."""
        font = None
        for path in (
            "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
            "/usr/share/fonts/TTF/DejaVuSansMono.ttf",
        ):
            if Path(path).exists():
                font = self.loader.load_font(path)
                font.set_pixels_per_unit(48)
                break
        self._font = font
        self.canvas = Canvas(self.pixel2d, font)
        self.hud_canvas = Canvas(self.pixel2d, font, sort=45)
        self.hud = Hud(self.game)

        def text(
            pos: tuple[float, float],
            parent: NodePath,
            align: int,
            scale: float = 0.045,
            wrap: float | None = None,
        ) -> OnscreenText:
            """Return an empty HUD text node (Panda3D OnscreenText) at pos under parent."""
            return OnscreenText(
                text="",
                pos=pos,
                parent=parent,
                align=align,
                scale=scale,
                fg=(0.49, 1, 0.77, 0.95),
                shadow=(0, 0, 0, 0.8),
                mayChange=True,
                font=font,
                wordwrap=wrap,
            )

        self.t_info = text((-0.05, -0.07), self.a2dTopRight, TextNode.A_right, 0.035)
        self.t_info.setFg((0.49, 1, 0.77, 0.4))
        self.t_msgs = [
            text((0, -0.15 - 0.065 * i), self.a2dTopCenter, TextNode.A_center, 0.055) for i in range(4)
        ]
        self.t_center = text((0, 0.25), self.aspect2d, TextNode.A_center, 0.08)
        self.t_diag = text((0.05, -0.3), self.a2dTopLeft, TextNode.A_left, 0.035)
        cm = CardMaker("vision")
        cm.set_frame(-1, 1, -1, 1)
        self.vision = self.render2d.attach_new_node(cm.generate())
        self.vision.set_transparency(TransparencyAttrib.M_alpha)
        self.vision.set_color(0, 0, 0, 0)

    # ------------------------------------------------------------------ events
    def _message(self, text: str, colour: str) -> None:
        """Show a HUD line for 3 s (the browser's hud.message)."""
        c = colour.lstrip("#")
        rgba = (
            (int(c[0:2], 16) / 255, int(c[2:4], 16) / 255, int(c[4:6], 16) / 255, 1.0)
            if len(c) == 6
            else (0.49, 1, 0.77, 0.7)
        )
        self.messages.append((text, rgba, time.monotonic() + 3))
        self.messages = self.messages[-4:]

    def _on_bolt_hit(self, e: dict[str, Any]) -> None:
        """Flash the cockpit light when a bolt hits the player (dimmer when the shield takes it)."""
        if e["ship"] is self.game.player:
            self.cockpit_rig.pulse(2 if e["shieldHit"] else 5)

    def _on_locust_detonated(self, e: dict[str, Any]) -> None:
        """Flash the cockpit light when a locust detonates on the player."""
        if e["target"] is self.game.player:
            self.cockpit_rig.pulse(8)

    def _on_destroyed(self, p: dict[str, Any]) -> None:
        """Show an explosion flash where a ship died (and light the cockpit when it was within 400 m)."""
        s = p["ship"]
        pl = self.game.player
        if pl is not None and (s is pl or s.distance_to(pl) < 400):
            self.cockpit_rig.pulse(8)
        size = 2.0 if s is self.game.player else 0.6 if s.kind == "locust" else 1.4
        node = self._boom.copy_to(self.fx_root)
        node.set_pos(*coords.pos(s.position))
        self.fx.append((node, time.monotonic(), size * s.radius))

    # ------------------------------------------------------------------ loop
    def _update(self, task: Any) -> Any:
        """One frame: input, actions, fixed simulation steps, then the scene and HUD."""
        dt = min(0.1, ClockObject.get_global_clock().get_dt())
        g = self.game
        self.input.poll()
        if self.autopilot is not None and g.player is not None and g.player.alive and g.mode == "playing":
            self._fly_autopilot()
        pressed = self.input.just_pressed()
        hud_on = not self.menus.active
        if self.aspect2d.is_hidden() == hud_on:  # the HUD and overlays hide behind an open menu
            (self.aspect2d.show if hud_on else self.aspect2d.hide)()
            (self.canvas.root.show if hud_on else self.canvas.root.hide)()
            (self.hud_canvas.root.show if hud_on else self.hud_canvas.root.hide)()
        if self.menus.active:
            self.menus.update(dt, pressed)
        else:
            for a in pressed:
                self._handle(a)
            if g.mode == "spectate":
                self._spectate_speed()
            self._check_end()
        if not self.paused and g.mode != "menu":
            if g.mode == "spectate":
                self._spectate_steps(dt)
            elif self.replay is not None:
                self._replay_steps(dt)
            elif g.mode in ("playing", "dead"):  # the world stands still in a study break, as in the browser
                self.acc += dt
                steps = 0
                while self.acc >= H and steps < 6:
                    self._step()
                    self.acc -= H
                    steps += 1
                if steps == 6:
                    self.acc = 0.0
                if (
                    g.recording is not None
                    and g.recording.end_tick is not None
                    and self._saved is not g.recording
                ):
                    self.save_recording()
        self._sync(dt)
        return task.cont

    def _spectate_steps(self, dt: float) -> None:
        """Advance a spectated trial at the chosen speed.

        Announce its outcome and offer the menu after it ends.
        """
        tr = self.game.spectate
        self.acc += dt * self.speed
        steps = 0
        while self.acc >= H and steps < 60 and not tr.done:
            tr.step(1)
            self.systems.after_step()
            self.acc -= H
            steps += 1
        if steps == 60:
            self.acc = 0.0
        if tr.done:
            if self._end_t is None:
                self._end_t = time.monotonic()
                o = tr.outcome
                self._message(
                    "TRIAL OUTCOME: WIN"
                    if o == "win"
                    else "TRIAL OUTCOME: LEADER LOST"
                    if o == "loss"
                    else "TRIAL OUTCOME: TIME",
                    "#7dffc4" if o == "win" else "#ff5040",
                )
            elif time.monotonic() - self._end_t > 3 and not self.menus.active:
                self.menus.spectate_menu(True)

    def _check_end(self) -> None:
        """Open the end-of-run menu a moment after the run (or replay) ends, as the browser does.

        After a study trial, save the session and open the NASA-TLX.
        """
        g = self.game
        if g.mode == "spectate":
            return
        if g.mode == "studyBreak":
            now = time.monotonic()
            if self._end_t is None:
                self._end_t = now
                self.voice.cancel()
            p = g.player
            if now - self._end_t >= (2.5 if p is not None and not p.alive else 1.0):
                self.save_recording()
                self.save_study()
                self.menus.tlx()
            return
        ended = (g.mode == "dead" and self.replay is None) or (self.replay is not None and g._verified)
        if not ended:
            self._end_t = None
            return
        now = time.monotonic()
        if self._end_t is None:
            self._end_t = now
        p = g.player
        delay = 2.5 if p is not None and not p.alive else 1.0
        if now - self._end_t >= delay:
            self.save_recording()
            if self.replay is not None:
                self.menus.replay_menu(True)
            else:
                self.menus.game_over("FIGHTER DESTROYED" if p is not None and not p.alive else "TIME")

    def _replay_steps(self, dt: float) -> None:
        """Advance a replay in real time: recorded actions at their ticks, hash check at the recorded end."""
        g, rec, w = self.game, self.replay, self.world
        assert rec is not None
        end = rec.end_tick if rec.end_tick is not None else len(rec.controls)
        self.acc += dt
        steps = 0
        while self.acc >= H and steps < 6 and w.tick < end:
            for a in rec.actions:
                if a["tick"] == w.tick:
                    g.act(a["type"])
            self._step()
            self.acc -= H
            steps += 1
        if w.tick >= end and not g._verified:
            g._verify_replay()
            ok = g.replay_verified
            self._message(
                "REPLAY VERIFIED: deterministic"
                if ok
                else "REPLAY DIVERGED"
                if ok is False
                else "REPLAY END",
                "#7dffc4" if ok else "#ff5040",
            )

    def _fly_autopilot(self) -> None:
        """Let an AI pilot hold the stick (through the same input path as a human)."""
        g = self.game
        assert self.autopilot is not None
        c = self.autopilot.update(g.player, H)
        ax, dn = self.input.axes, self.input.down
        ax["pitch"], ax["yaw"], ax["roll"] = c.pitch, c.yaw, c.roll
        th = g.player_controller.throttle
        dn["fire"], dn["boost"] = c.fire_primary, c.boost
        dn["throttleUp"], dn["throttleDown"] = c.throttle > th + 0.02, c.throttle < th - 0.02

    def _handle(self, action: str) -> None:
        """Handle a pressed action: the app's own (pause, camera, diagnostics, restart) or a pilot action."""
        g = self.game
        if g.mode == "spectate":
            self._spectate_action(action)
            return
        if action == "pause":
            if g.mode == "playing" and self.replay is None:
                self.paused = True
                self.menus.pause()
            elif self.replay is not None:
                self.paused = True
                self.menus.replay_menu(False)
            return
        if action == "camera":
            self.cam_mode = "chase" if self.cam_mode == "cockpit" else "cockpit"
            return
        if action == "diagnostics":
            self.show_diag = not self.show_diag
            return
        if action == "toggleScope":
            self.systems.cycle_scope()
            return
        if action == "toggleMap" and self.replay is not None:
            g.views["map"] = not g.views["map"]  # watching a replay: the map is the viewer's, not recorded
            return
        if action == "restart":
            return
        if self.paused and action == "toggleMap":
            return
        if g.mode == "playing" and self.replay is None and action not in ("restart",):
            g.act(action)

    def _spectate_action(self, action: str) -> None:
        """Keys while watching a trial: pause menu, cameras (target buttons), views, F1/F2/F3."""
        g = self.game
        if action == "pause":
            self.paused = True
            self.menus.spectate_menu(bool(g.spectate.done))
        elif action in ("targetNext", "targetNearest", "camera"):
            modes = ["chase", "orbit", "tactical", "cockpit"]
            self.cam_mode = (
                modes[(modes.index(self.cam_mode) + 1) % len(modes)] if self.cam_mode in modes else "chase"
            )
            self._ext = None
            self._message(f"CAMERA: {self.cam_mode.upper()}", "#79c9ff")
        elif action == "toggleMap":
            g.views["map"] = not g.views["map"]
        elif action == "toggleScope":
            self.systems.cycle_scope()
        elif action == "diagnostics":
            self.show_diag = not self.show_diag

    def _spectate_speed(self) -> None:
        """Throttle up / down while watching: faster or slower (0.25× to 8×)."""
        speeds = [0.25, 0.5, 1.0, 2.0, 4.0, 8.0]
        for action, k in (("throttleUp", 1), ("throttleDown", -1)):
            if self.input.pressed_now(action):
                i = speeds.index(self.speed) if self.speed in speeds else 2
                self.speed = speeds[max(0, min(len(speeds) - 1, i + k))]
                self._message(f"SPEED ×{self.speed:g}", "#79c9ff")

    def _external_camera(self, dt: float, p: Any) -> None:
        """Place the damped external cameras (Game._externalCamera).

        Orbit circles the leader; tactical looks down on the fight's centroid.
        """
        ext = self._ext
        if ext is None:
            ext = self._ext = {"t": 0.0, "pos": None, "look": None}
        ext["t"] += dt
        if self.cam_mode == "orbit":
            a = ext["t"] * 0.25
            desired = SimVec3(npmath.cos(a) * 150, 45, npmath.sin(a) * 150).add(p.position)
            look = p.position.clone()
        else:
            look = p.position.clone()
            n = 1
            for s in self.world.ships:
                if s.alive and s is not p and s.position.distance_to(p.position) < 2500:
                    look.add(s.position)
                    n += 1
            look.divide_scalar(n)
            desired = SimVec3(0, 1300, 700).add(look)
        if ext["pos"] is None:
            ext["pos"], ext["look"] = desired, look
        else:
            k = 1 - npmath.exp(-2.5 * dt)
            ext["pos"].lerp(desired, k)
            ext["look"].lerp(look, k)
        self.camera.reparent_to(self.render)
        self.camera.set_pos(*coords.pos(ext["pos"]))
        self.camera.look_at(Point3(*coords.pos(ext["look"])), Vec3(0, 0, 1))

    # ------------------------------------------------------------------ drawing
    def _sync(self, dt: float) -> None:
        """Move every node to the simulation's state; update camera, cockpit, effects and HUD."""
        g, w = self.game, self.world
        p = g.player
        alive_ids = set()
        for s in w.ships:
            if not s.alive:
                continue
            alive_ids.add(s.id)
            node = self.ship_nodes.get(s.id)
            if node is None:
                node = self._template(s.kind, s.radius).copy_to(self.render)
                self.ship_nodes[s.id] = node
            node.set_pos_quat(Point3(*coords.pos(s.position)), Quat(*coords.quat(s.quaternion)))
        for sid in [k for k in self.ship_nodes if k not in alive_ids]:
            self.ship_nodes.pop(sid).remove_node()

        if p is not None:
            self.player_np.set_pos_quat(Point3(*coords.pos(p.position)), Quat(*coords.quat(p.quaternion)))
            pnode = self.ship_nodes.get(p.id)
            cockpit = self.cam_mode == "cockpit" and p.alive
            if pnode is not None:
                pnode.hide() if cockpit else pnode.show()
            self.camera.reparent_to(self.player_np)
            if self.cam_mode in ("orbit", "tactical"):
                self._external_camera(dt, p)
            elif cockpit:
                self.camera.set_pos(0, 0, 0)
                head = self._head_quat(dt, p)
                self.camera.set_quat(head)
                self.cockpit_cam.set_quat(head)
            else:
                self.camera.set_pos(0, -42, 11)
                self.camera.set_hpr(0, -10, 0)
            self.cockpit_dr.set_active(cockpit)
            self.cockpit_rig.set_active(cockpit)
            if cockpit:
                self.cockpit_rig.update(dt, g)
            self.cockpit_sun.set_quat(self.sun_np.get_quat(self.player_np))
        else:  # main menu: a slow cinematic drift around the field (the browser's)
            t = time.monotonic()
            self.camera.reparent_to(self.render)
            self.camera.set_pos(
                *coords.pos(
                    SimVec3(
                        npmath.sin(t * 0.05) * 900,
                        120 + npmath.sin(t * 0.07) * 80,
                        npmath.cos(t * 0.05) * 900,
                    )
                )
            )
            self.camera.look_at(Point3(*coords.pos(SimVec3(0, 0, -400))))
            self.cockpit_dr.set_active(False)
            self.cockpit_rig.set_active(False)
        self._sync_fov()
        self._sync_projectiles()
        self._sync_gates()
        now = time.monotonic()
        keep = []
        for node, t0, size in self.fx:
            k = (now - t0) / 0.7
            if k >= 1:
                node.remove_node()
                continue
            node.set_scale(size * (0.6 + 2.4 * k))
            node.set_alpha_scale(1 - k)
            keep.append((node, t0, size))
        self.fx = keep
        self._sync_hud(dt)
        inc = len(w.projectiles.incoming_for(p)) if p is not None and p.alive else 0
        self._sys_t -= dt
        if self._sys_t <= 0:  # the overlays redraw at 30 Hz
            self._sys_t = 1 / 30
            self.systems.draw(self.canvas, self.win.get_x_size(), self.win.get_y_size())
        self.cues.update(
            dt, {"incoming": inc, "bounds": g.bounds_status() if p is not None else {"out": False}}
        )

    def _head_quat(self, dt: float, p: Any) -> Quat:
        """Return the head's rotation in the cockpit (the browser's updateVisuals).

        Head look with spring-back (right stick), lag behind the ship's rotation under G, and shake from hits.
        Cosmetic (uses Python's random).
        """
        k = 1 - npmath.exp(-8 * dt)  # dampFactor(8, dt)
        self.head[0] += (-self.input.axes["lookX"] * 1.7 - self.head[0]) * k
        self.head[1] += (-self.input.axes["lookY"] * 0.9 - self.head[1]) * k
        av = p.flight.angular_velocity
        sh = self.cues.shake * self.cues.shake * 0.03
        jx, jy, jz = (self.shake_rng.random(3) - 0.5).tolist()
        q = SimQuat().set_from_euler_yxz(
            self.head[1] - av.x * 0.025 + jx * sh,
            self.head[0] - av.y * 0.025 + jy * sh,
            -av.z * 0.012 + jz * sh * 0.5,
        )
        return Quat(*coords.quat(q))

    def _sync_fov(self) -> None:
        """Keep a 75° vertical field of view for the window's aspect ratio (world and cockpit cameras)."""
        size = (self.win.get_x_size(), self.win.get_y_size())
        if size == self._fov_size or not size[1]:
            return
        self._fov_size = size
        aspect = size[0] / size[1]
        h = npmath.degrees(2 * npmath.atan(npmath.tan(npmath.radians(FOV_V / 2)) * aspect))
        for lens in (self.cam_lens, self.cockpit_lens):
            lens.set_fov(h, FOV_V)

    def _sync_projectiles(self) -> None:
        """Bolts as glowing boxes, missiles as smoke-white streaks, flak shells as points."""
        pr = self.world.projectiles
        bolts = [b for b in pr.bolts if b.active]
        if bolts:
            pos = np.array([coords.pos(b.pos) for b in bolts])
            vel = np.array([coords.pos(b.vel) for b in bolts])
            rgb = (
                np.array([((b.color >> 16) & 255, (b.color >> 8) & 255, b.color & 255) for b in bolts]) / 255
            )
            self.bolts.set(pos, vel, rgb)
        else:
            self.bolts.set(np.zeros((0, 3)), np.zeros((0, 3)), np.zeros((0, 3)))
        ms = pr.missiles
        if ms:
            head = np.array([coords.pos(m.pos) for m in ms])
            vel = np.array([coords.pos(m.vel) for m in ms])
            pts = np.empty((2 * len(ms), 3))
            pts[0::2], pts[1::2] = head - vel * 0.12, head
            col = np.tile([[0.6, 0.6, 0.6, 1.0], [1.0, 0.95, 0.8, 1.0]], (len(ms), 1))
            self.trails.set(pts, col)
        else:
            self.trails.set(np.zeros((0, 3)), np.zeros((0, 4)))
        fl = pr.flak
        if fl:
            self.flak.set(
                np.array([coords.pos(f.pos) for f in fl]), np.tile([1.0, 0.85, 0.5, 1.0], (len(fl), 1))
            )
        else:
            self.flak.set(np.zeros((0, 3)), np.zeros((0, 4)))

    def _sync_gates(self) -> None:
        """Flight School rings: rebuilt when the lesson lays out a new course; the next ring brightest."""
        sc = self.game.scenario
        gates = getattr(sc, "gates", None) or []
        key = id(gates) if gates else None
        if key != self._gates_key:
            self.gate_root.get_children().detach()
            ring = geometry.torus(32, 1.6, hex_rgba(0x33DDFF))
            for gt in gates:
                n = mesh_node("gate", ring)
                n.reparent_to(self.gate_root)
                n.set_pos(*coords.pos(gt["pos"]))
                n.set_quat(
                    Quat(*coords.quat(gt["quaternion"]))
                )  # the ring's axis (±Y here) along the gate normal
                n.set_light_off()
            self.gate_root.set_transparency(TransparencyAttrib.M_alpha)
            self._gates_key = key
        if gates:
            gi = sc.data.get("gi", 0)
            for i, n in enumerate(self.gate_root.get_children()):
                n.set_alpha_scale(1.0 if i == gi else 0.12 if i < gi else 0.35)

    def _proj(self, sim_point: SimVec3) -> Proj:
        """Return a world point on the screen in pixels (y down), as the browser's Hud.project.

        Behind the camera only its direction from the view axis is meaningful (for edge arrows).
        """
        p3 = self.cam.get_relative_point(self.render, Point3(*coords.pos(sim_point)))
        w, h = self.win.get_x_size(), self.win.get_y_size()
        fov = self.cam_lens.get_fov()
        tx, ty = npmath.tan(npmath.radians(fov[0] / 2)), npmath.tan(npmath.radians(fov[1] / 2))
        d = max(abs(p3.y), 1e-6)
        nx, ny = p3.x / (d * tx), p3.z / (d * ty)
        if p3.y <= 1e-6:
            return Proj(0.0, 0.0, True, nx, ny)
        return Proj((nx + 1) / 2 * w, (1 - ny) / 2 * h, False, nx, ny)

    def _sync_hud(self, dt: float) -> None:
        """Draw the HUD canvas and the G-vision overlay (every frame); update messages and status (10 Hz)."""
        g = self.game
        p = g.player
        cv = self.hud_canvas
        cv.begin()
        live = g.mode == "playing" and self.replay is None
        if (
            p is not None
            and p.alive
            and (live or (g.mode in ("playing", "spectate") and self.cam_mode == "cockpit"))
        ):
            self.hud.draw(
                cv,
                self.win.get_x_size(),
                self.win.get_y_size(),
                self._proj,
                dt,
                control_hints(lambda a: self.input.label(a, long=False)),
            )
        cv.end()
        if p is not None and p.pilot is not None:
            pil = p.pilot
            a = 0.92 if not pil.conscious else max(0.0, min(0.85, (pil.strain - 0.55) * 2.2))
            self.vision.set_color(0, 0, 0, a)
        self._fps = 0.9 * self._fps + 0.1 * (1 / dt if dt > 0 else 0)
        self._hud_t -= dt
        if self._hud_t > 0:
            return
        self._hud_t = 0.1
        now = time.monotonic()
        self.messages = [m for m in self.messages if m[2] > now]
        top = (
            -1.55 if g.views.get("map") and p is not None and p.alive else -0.15
        )  # below the open tactical map
        for i, t in enumerate(self.t_msgs):
            t.setPos(0, top - 0.065 * i)
            if i < len(self.messages):
                t.setText(self.messages[i][0])
                t.setFg(self.messages[i][1])
            else:
                t.setText("")
        w = self.world
        self.t_info.setText(
            f'{self._fps:4.0f} fps · {self.input.status} · {"bloom" if self.bloom else "no bloom"}\n'
            f't {w.time:6.1f} s · tick {w.tick} · seed {g.run.get("seed")}'
            + (" · AUTOPILOT" if self.autopilot else "")
            + (" · REPLAY" if self.replay else "")
            + (f" · SPECTATING ×{self.speed:g} · {self.cam_mode} camera" if g.mode == "spectate" else "")
        )
        self.t_diag.setText(self.input.diagnostics() if self.show_diag else "")
        if p is None or g.mode == "menu":
            self.t_center.setText("")
            self.t_info.setText("")
            return
        self.t_center.setText("")

    def quit(self) -> None:
        """Save the recording and close."""
        self.save_recording()
        self.userExit()


def _camera_node(name: str, lens: PerspectiveLens) -> Any:
    """Return a Camera node with this lens."""
    from panda3d.core import Camera

    cam = Camera(name)
    cam.set_lens(lens)
    return cam


def spectate_options(query: str) -> dict[str, Any]:
    """Return trial options from a spectate query (src/main.js ?spectate).

    Keys: seed, drones, order, comms, raiders, locusts, rskill, lskill, maxTime, flak, operator and screen
    settings, and any Swarm Lab SWEEPABLE key.
    """
    from urllib.parse import parse_qsl

    from ..research.experiment import SWEEPABLE

    q = dict(parse_qsl(query.lstrip("?"), keep_blank_values=True))

    def num(k: str, d: float) -> float:
        """Return query option k as a number, or d when absent or empty."""
        return float(q[k]) if k in q and q[k] != "" else d

    sp: dict[str, Any] = {
        "seed": int(num("seed", 1001)),
        "drones": int(num("drones", 8)),
        "order": q.get("order") or "defend",
        "comms": q.get("comms") or "ideal",
        "raiders": int(num("raiders", 2)),
        "locusts": int(num("locusts", 16)),
        "raiderSkill": num("rskill", 0.6),
        "leaderSkill": num("lskill", 0.6),
        "maxTime": num("maxTime", 180),
    }
    if "flak" in q:
        sp["flak"] = q["flak"] != "0"
    for k, d in (
        ("opLatency", 2.5),
        ("screenRange", 500),
        ("screenSpacing", 34),
        ("screenHold", 220),
        ("screenContractAfter", 8),
        ("opAccept", 0.8),
    ):
        if k in q:
            sp[k] = num(k, d)
    for k, spec in SWEEPABLE.items():
        if k in q:
            try:
                v = float(q[k])
            except ValueError:
                continue
            spec["apply"](sp, v)
    return sp


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Return the command-line options."""
    ap = argparse.ArgumentParser(prog="swarmwars-play", description="Swarm Wars II, Python + Panda3D")
    ap.add_argument("--seed", type=int, default=None, help="mission seed (default: from the clock)")
    ap.add_argument(
        "--wing", type=int, default=None, help="drones in the wing (0 = none; default: saved setting, 8)"
    )
    ap.add_argument("--autonomy", default=None, choices=["manual", "consent", "veto", "adaptive"])
    ap.add_argument("--comms", default=None, choices=["ideal", "degraded", "contested"])
    ap.add_argument("--difficulty", default=None, choices=list(CONFIG["difficulty"]))
    ap.add_argument("--school", action="store_true", help="Flight School instead of combat")
    ap.add_argument("--time-limit", type=float, default=0, help="end the run after this many seconds")
    ap.add_argument("--replay", default=None, help="watch a recording (.json, browser or Python)")
    ap.add_argument(
        "--study",
        default=None,
        metavar="PARTICIPANT",
        help="start a research study session for a participant",
    )
    ap.add_argument(
        "--protocol",
        default=None,
        help="study protocol (default autonomy-x-comms-2x2; also loa-4level, "
        "revealed-drone-value, revealed-drone-value-switch)",
    )
    ap.add_argument(
        "--spectate",
        default=None,
        metavar="QUERY",
        help=(
            'watch a Swarm Lab trial, e.g. "seed=1001&drones=12&order=screen&locusts=32" (a lab ▶ link\'s '
            "query)"
        ),
    )
    ap.add_argument("--autopilot", action="store_true", help="an AI pilot flies (through the input path)")
    ap.add_argument("--invert-pitch", action="store_true", help="invert the controller pitch axis")
    ap.add_argument("--camera", default="cockpit", choices=["cockpit", "chase"])
    ap.add_argument("--size", default="1600 900", help='window size "W H"')
    ap.add_argument("--no-bloom", action="store_true")
    ap.add_argument("--mute", action="store_true", help="no sound or voice")
    ap.add_argument("--no-voice", action="store_true", help="sound effects but no spoken callouts")
    ap.add_argument("--offscreen", action="store_true", help="render without a window (with --screenshot)")
    ap.add_argument(
        "--presim", type=float, default=0, help="simulate this many seconds (autopilot) before showing"
    )
    ap.add_argument("--screenshot", default=None, help="save one frame to this file after --presim and exit")
    return ap.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    """Run the game (or, with --screenshot, render one frame and exit)."""
    args = parse_args(argv)
    if args.screenshot or args.presim:
        args.autopilot = args.autopilot or bool(args.screenshot)
    app = SwarmWarsApp(args)
    if args.presim:
        g = app.game
        for _ in range(round(args.presim * 60)):
            app.input.poll()
            if app.autopilot is not None and g.player.alive:
                app._fly_autopilot()
            if g.mode not in ("playing", "dead"):
                break
            app._step()
    if args.screenshot:
        from panda3d.core import Filename

        for _ in range(3):
            app.task_mgr.step()
        app.graphicsEngine.render_frame()
        ok = app.win.save_screenshot(Filename.from_os_specific(str(Path(args.screenshot).resolve())))
        print(
            f'screenshot {"saved" if ok else "FAILED"}: {args.screenshot}'
            f" (fps n/a, bloom {app.bloom}, ships {len(app.world.ships)})"
        )
        app.destroy()
        sys.exit(0 if ok else 1)
    app.run()


if __name__ == "__main__":
    main()
