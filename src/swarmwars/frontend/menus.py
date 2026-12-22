"""Menu screens (the browser's ui/Menus.js).

Splash, main, mission briefing, pause, debrief, game over, replay, settings and controls, recent replays.
Panels are drawn on the 2D canvas; the focus moves with the stick, D-pad, arrow keys or mouse, and fire, Enter
or a click picks. A link drawn in a panel's body opens in the system's web browser when clicked. Settings
persist in a JSON file (the browser keeps them in localStorage).
"""

from __future__ import annotations

import copy
import json
import os
import textwrap
import time
import webbrowser
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np

from ..config import CONFIG
from ..research.study import DEFAULT_PROTOCOL, DRONE_VALUE_ITEM, PROTOCOLS, SCREEN_POLICIES, TLX_SCALES
from ..swarm.comms import COMMS_MODES
from ..swarm.squad import AUTONOMY, AUTONOMY_LABEL
from . import debrief
from .controls import AXIS_ACTIONS, BUTTON_ACTIONS, DUAL_ACTION_BUTTONS, KEYBOARD
from .story import BOOKS, STORY, SUBTITLE, TEASER, TITLE
from .systems import Canvas, css

MOUSE_MOVE = 4.0  # pixels the pointer must travel to take the focus (ignores a jittering mouse)

Body = Callable[[Canvas, float, float, float], float]  # draws at (x, y) in width w; returns the height used

DEFAULT_SETTINGS: dict[str, Any] = {
    "difficulty": "normal",
    "wing": 8,
    "autonomy": "adaptive",
    "comms": "ideal",
    "volume": 0.6,
    "voice": True,
    "bloom": True,
    "invertPitch": False,
    "bindings": {},
}  # controller profile key → bindings (controls.py)


def settings_path() -> Path:
    """Return the settings file ($XDG_CONFIG_HOME/swarm-wars-ii/settings.json)."""
    base = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    return base / "swarm-wars-ii" / "settings.json"


def load_settings() -> dict[str, Any]:
    """Return the saved settings over the defaults (defaults if the file is missing or unreadable)."""
    try:
        saved = json.loads(settings_path().read_text())
    except (OSError, ValueError):
        saved = {}
    return copy.deepcopy(
        {**DEFAULT_SETTINGS, **{k: v for k, v in saved.items() if k in DEFAULT_SETTINGS or k == "nextSeed"}}
    )


def save_settings(s: dict[str, Any]) -> None:
    """Write the settings file (silently skipped if it cannot be written)."""
    try:
        p = settings_path()
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(s, indent=1))
    except OSError:
        pass


def wrap(
    cv: Canvas, text: str, x: float, y: float, w: float, c: Any, size: float = 13, gap: float = 1.45
) -> float:
    """Draw word-wrapped text (monospace: about 0.62 em per character); return the height used."""
    lines = textwrap.wrap(text, max(10, int(w / (size * 0.62))))
    for i, ln in enumerate(lines):
        cv.text(ln, x, y + size * 0.7 + i * size * gap, c, size)
    return len(lines) * size * gap


@dataclass
class Slider:
    """A menu row holding a number (NASA-TLX scales): left/right or a click on its bar sets it."""

    get: Callable[[], float | None]  # None: not answered yet
    set: Callable[[float], None]
    lo: float = 0
    hi: float = 100
    step: float = 5
    lo_label: str = "low"
    hi_label: str = "high"
    unit: str = ""

    def nudge(self, k: int) -> None:
        """Move one step (k = ±1); an unanswered slider starts from the middle."""
        v = self.get()
        v = (self.lo + self.hi) / 2 if v is None else v + k * self.step
        self.set(max(self.lo, min(self.hi, v)))

    def at(self, frac: float) -> None:
        """Set from a position along the bar (0..1), snapped to the step."""
        v = self.lo + max(0.0, min(1.0, frac)) * (self.hi - self.lo)
        self.set(round(v / self.step) * self.step)


@dataclass
class Screen:
    """One menu panel: title, optional subtitle, buttons (label, action) and optional body.

    Wide panels put the body beside the buttons.
    """

    name: str
    title: str
    subtitle: str | None
    items: list[tuple[str, Callable[[], None]]]
    body: Body | None = None
    wide: bool = False
    row_h: float = 36  # button pitch in pixels
    rects: list[tuple[float, float, float, float]] = field(default_factory=list)
    width: float | None = None  # panel width in pixels (default 640, wide 1180)
    sliders: dict[int, Slider] = field(default_factory=dict)  # row index → slider
    bar_x: float = 0.55  # where a slider's bar starts, as a fraction of the row's width
    links: list[tuple[tuple[float, float, float, float], str]] = field(
        default_factory=list
    )  # (x, y, w, h), URL


class Menus:
    """The menu overlay for a SwarmWarsApp."""

    def __init__(self, app: Any, canvas: Canvas) -> None:
        """Create the overlay for app, drawn on canvas; no menu open."""
        self.app = app
        self.cv = canvas
        self.screen: Screen | None = None
        self.focus = 0
        self._nav = 0.0
        self._fire_was = True  # ignore a fire button still held when a menu opens
        self.entry: str | None = None  # text being typed, None when not editing
        self.entry_row = -1  # the row being edited
        self.entry_prompt = ""
        self.entry_digits = True
        self.entry_max = 10
        self._entry_done: Callable[[str], None] = lambda text: None
        self._slide = 0.0
        self.study_form: dict[str, str] = {"id": "", "protocol": DEFAULT_PROTOCOL["name"], "error": ""}
        self.capture_status = ""
        self.focus_before_clear = 0
        self._clear: Callable[[], None] = lambda: None
        self.link_status = ""  # result of the last attempt to open a link
        self._mouse_ref: tuple[float, float] | None = None  # pointer position when it last took the focus
        app.accept("mouse1", self._click)
        app.accept("keystroke", self._key)

    @property
    def active(self) -> bool:
        """Return whether a menu is open."""
        return self.screen is not None

    def show(self, screen: Screen, focus: int = 0) -> None:
        """Open a panel."""
        self.screen = screen
        self.focus = max(0, min(focus, len(screen.items) - 1))
        self._fire_was = True
        self.entry = None
        self.entry_row = -1
        self._mouse_ref = self._mouse()  # a pointer resting on the new panel does not take the focus

    def edit(
        self,
        row: int,
        prompt: str,
        done: Callable[[str], None],
        digits: bool = True,
        max_len: int = 10,
        initial: str = "",
    ) -> None:
        """Start typing into a row: Enter applies (done(text)), Escape cancels."""
        self.entry = initial
        self.entry_row = row
        self.entry_prompt = prompt
        self.entry_digits = digits
        self.entry_max = max_len
        self._entry_done = done

    def hide(self) -> None:
        """Close the menu."""
        self.screen = None
        self.cv.begin()
        self.cv.end()

    # ------------------------------------------------------------------ input
    def update(self, dt: float, pressed: list[str]) -> None:
        """Navigate (stick, D-pad, arrows), pick (fire, Enter) or go back (pause key); then draw."""
        sc = self.screen
        if sc is None:
            return
        inp = self.app.input
        if inp.capturing:
            if inp.escape_down():
                inp.cancel_capture()
                self.capture_status = "Cancelled."
            self.draw()
            return
        if self.entry is None and sc.items:
            y = inp.axes["pitch"]  # pull back / arrow down = +1 = down the list
            down = y > 0.6 or "squadDefend" in pressed
            up = y < -0.6 or "squadAttack" in pressed
            self._nav -= dt
            if (up or down) and (self._nav <= 0 or "squadDefend" in pressed or "squadAttack" in pressed):
                self.focus = (self.focus + (1 if down else -1)) % len(sc.items)
                self._nav = 0.22
            if not (up or down):
                self._nav = min(self._nav, 0.0)
            sl = sc.sliders.get(self.focus)
            if sl is not None:
                x = inp.axes["roll"]
                left = x < -0.6 or "squadFormUp" in pressed
                right = x > 0.6 or "squadRecall" in pressed
                self._slide -= dt
                if (left or right) and (
                    self._slide <= 0 or "squadFormUp" in pressed or "squadRecall" in pressed
                ):
                    sl.nudge(1 if right else -1)
                    self._slide = 0.12
                if not (left or right):
                    self._slide = min(self._slide, 0.0)
            fire = inp.is_down("fire")
            if (fire and not self._fire_was) or "restart" in pressed:
                self._pick(self.focus)
            self._fire_was = fire
            if "pause" in pressed and self.screen is sc:
                self._back()
        self.draw()

    def _pick(self, i: int) -> None:
        """Run button i's action."""
        if self.screen is not None and 0 <= i < len(self.screen.items):
            self.screen.items[i][1]()

    def _back(self) -> None:
        """Handle the pause key: press the panel's 'Resume' or 'Back' button if it has one."""
        sc = self.screen
        if sc is None:
            return
        for i, (label, _) in enumerate(sc.items):
            if label in ("Resume", "Back"):
                self._pick(i)
                return

    def _mouse(self) -> tuple[float, float] | None:
        """Return the mouse position in window pixels (None outside the window)."""
        mw = self.app.mouseWatcherNode
        if mw is None or not mw.has_mouse():
            return None
        m = mw.get_mouse()
        return (m.x + 1) / 2 * self.app.win.get_x_size(), (1 - m.y) / 2 * self.app.win.get_y_size()

    def _mouse_moved(self, pos: tuple[float, float] | None) -> bool:
        """Return whether the pointer, now at pos, has moved since it last took the focus.

        Only a moving pointer takes the focus. One resting on a button would otherwise take it back every
        frame, undoing each D-pad or key press.
        """
        ref = self._mouse_ref
        still = (
            pos is not None and ref is not None and np.hypot(pos[0] - ref[0], pos[1] - ref[1]) < MOUSE_MOVE
        )
        if still:
            return False
        self._mouse_ref = pos
        return pos is not None

    def _click(self) -> None:
        """Mouse click: pick the button under the pointer."""
        pos = self._mouse()
        if self.screen is None or pos is None or self.entry is not None or self.app.input.capturing:
            return
        sc = self.screen
        for (x, y, w, h), url in sc.links:
            if x <= pos[0] <= x + w and y <= pos[1] <= y + h:
                self.open_url(url)
                return
        for i, (x, y, w, h) in enumerate(sc.rects):
            if x <= pos[0] <= x + w and y <= pos[1] <= y + h:
                self.focus = i
                sl = sc.sliders.get(i)
                if sl is not None:
                    bx = x + w * sc.bar_x + 4
                    sl.at((pos[0] - bx) / (x + w - 64 - bx))
                    return
                self._pick(i)
                return

    def open_url(self, url: str) -> None:
        """Open url in the system's web browser and note in link_status whether that worked."""
        try:
            ok = webbrowser.open(url)
        except webbrowser.Error:
            ok = False
        self.link_status = (
            "Opened in your web browser." if ok else "Could not open a web browser; the address is above."
        )

    def link(self, cv: Canvas, url: str, x: float, y: float, size: float = 13) -> float:
        """Draw url as a link that a click opens (underlined under the pointer); return the height used.

        Call it from a panel's body while the panel is drawn: it registers the hit box in the screen's links.
        """
        w, h = len(url) * size * 0.62, size * 1.45  # monospace: about 0.62 em per character
        mouse = self._mouse()
        hover = mouse is not None and x <= mouse[0] <= x + w and y <= mouse[1] <= y + h
        col = css("#e8fff5") if hover else css("#79c9ff")
        cv.text(url, x, y + size * 0.7, col, size)
        cv.line(x, y + size * 1.3, x + w, y + size * 1.3, col if hover else css("#79c9ff", 0.6))
        if self.screen is not None:
            self.screen.links.append(((x, y, w, h), url))
        return h

    def _key(self, ch: str) -> None:
        """Handle typed keys: seed editing, and clearing a binding on the bindings screen.

        While editing the seed: digits, Backspace, Enter (apply), Escape (cancel). On the bindings screen
        Delete or Backspace clears the focused row.
        """
        if self.entry is None:
            if (
                self.screen is not None
                and self.screen.name == "bindings"
                and ch in ("\b", "\x7f")
                and not self.app.input.capturing
            ):
                self.focus_before_clear = self.focus
                self._clear()
            return
        if ch in ("\r", "\n"):
            text = self.entry
            self.entry = None
            self.entry_row = -1
            self._entry_done(text)
        elif ch == "\x1b":
            self.entry = None
            self.entry_row = -1
        elif ch in ("\b", "\x7f"):
            self.entry = self.entry[:-1]
        elif (ch.isdigit() if self.entry_digits else ch.isprintable()) and len(self.entry) < self.entry_max:
            self.entry += ch

    # ------------------------------------------------------------------ drawing
    def draw(self) -> None:
        """Draw the current panel centred in the window."""
        sc = self.screen
        cv = self.cv
        cv.begin()
        if sc is None:
            cv.end()
            return
        win_w, win_h = self.app.win.get_x_size(), self.app.win.get_y_size()
        cv.fill_rect(0, 0, win_w, win_h, (0, 0, 0, 0.55))
        pw = min(win_w - 40, sc.width or (1180 if sc.wide else 640))
        px = (win_w - pw) / 2
        py = max(20.0, win_h * 0.06)
        n_tris, n_lines = len(cv.tris), len(cv.lines)
        cv.text(sc.title, px + pw / 2, py + 34, css("#7dffc4"), 26, "center")
        y = py + 62
        if sc.subtitle:
            y += wrap(cv, sc.subtitle, px + 30, y, pw - 60, css("#79c9ff"), 13) + 8
        longest = max((len(label) for label, _ in sc.items), default=0)
        bw = (
            min(pw * 0.45, max(340.0, longest * 8.7 + 28)) if sc.wide else pw - 60
        )  # 14 px monospace ≈ 8.7 px a character
        sc.rects = []
        sc.links = []
        mouse = self._mouse()
        moved = self._mouse_moved(mouse)
        by = y + 6
        bh = sc.row_h - 6
        for i, (label, _) in enumerate(sc.items):
            r = (px + 30, by, bw, bh)
            hover = mouse is not None and r[0] <= mouse[0] <= r[0] + r[2] and r[1] <= mouse[1] <= r[1] + r[3]
            if hover and moved:
                self.focus = i
            on = i == self.focus
            cv.fill_rect(*r, css("#7dffc4", 0.22) if on else css("#7dffc4", 0.06))
            cv.rect(*r, css("#7dffc4", 0.9) if on else css("#7dffc4", 0.25))
            text = label
            if self.entry is not None and i == self.entry_row:
                text = f"{self.entry_prompt}: {self.entry}▌  (Enter to set, Esc to cancel)"
            sl = sc.sliders.get(i)
            col = css("#e8fff5") if on else css("#cfe9ff", 0.85)
            if sl is None:
                cv.text(text, px + 42, by + bh / 2, col, 14 if bh >= 26 else 12)
            else:
                self._draw_slider(cv, sl, label, r, sc.bar_x, col, on)
            sc.rects.append(r)
            by += sc.row_h
        bottom = by
        if sc.body is not None:
            if sc.wide:
                bottom = max(bottom, y + 6 + sc.body(cv, px + 60 + bw, y + 6, pw - bw - 90))
            else:
                bottom = by + 14 + sc.body(cv, px + 30, by + 14, pw - 60)
        ph = min(win_h - 2 * py, bottom - py + 24)  # the panel fits its content; drawn underneath it
        body_tris, body_lines = cv.tris[n_tris:], cv.lines[n_lines:]
        del cv.tris[n_tris:], cv.lines[n_lines:]
        cv.fill_rect(px, py, pw, ph, (6 / 255, 16 / 255, 24 / 255, 0.92))
        cv.rect(px, py, pw, ph, css("#79c9ff", 0.45))
        cv.tris += body_tris
        cv.lines += body_lines
        cv.end()

    def _draw_slider(
        self,
        cv: Canvas,
        sl: Slider,
        label: str,
        r: tuple[float, float, float, float],
        bar_x: float,
        col: Any,
        on: bool,
    ) -> None:
        """Draw a slider row: its label, then lo label, bar, hi label and value.

        A second line of the label, after a newline, is the hint.
        """
        x, y, w, h = r
        head, _, hint = label.partition("\n")
        cv.text(head, x + 12, y + (h * 0.3 if hint else h / 2), col, 14)
        if hint:
            wrap(cv, hint, x + 12, y + h * 0.48, w * bar_x - 70, css("#cfe9ff", 0.55), 10, 1.25)
        bs, be = x + w * bar_x + 4, x + w - 64
        cy = y + h / 2
        v = sl.get()
        cv.text(sl.lo_label, bs - 10, cy, css("#cfe9ff", 0.6), 10, "right")
        cv.text(sl.hi_label, be + 10, cy - 8, css("#cfe9ff", 0.6), 10)
        cv.line(bs, cy, be, cy, css("#79c9ff", 0.5))
        for k in range(11):  # ticks every tenth of the range
            tx = bs + (be - bs) * k / 10
            cv.line(tx, cy - (5 if k % 5 == 0 else 3), tx, cy + (5 if k % 5 == 0 else 3), css("#79c9ff", 0.4))
        if v is not None:
            fx = bs + (be - bs) * (v - sl.lo) / (sl.hi - sl.lo)
            cv.line(bs, cy, fx, cy, css("#7dffc4", 0.9))
            cv.fill_rect(fx - 4, cy - 8, 8, 16, css("#7dffc4") if on else css("#7dffc4", 0.7))
        cv.text("—" if v is None else f"{v:g}{sl.unit}", be + 10, cy + 9, col, 12)

    # ------------------------------------------------------------------ screens
    def splash(self) -> None:
        """First screen: title, teaser, any key."""

        def body(cv: Canvas, x: float, y: float, w: float) -> float:
            """Draw the splash body (teaser and prompt); return its height (px)."""
            h = wrap(cv, TEASER, x, y, w, css("#cfe9ff", 0.85), 14)
            cv.text(
                "Press fire, Enter or click to begin", x + w / 2, y + h + 40, css("#7dffc4"), 18, "center"
            )
            return h + 60

        self.show(Screen("splash", TITLE.upper(), SUBTITLE, [("Begin", self.main)], body))

    def main(self, focus: int = 0) -> None:
        """Show the main menu: scenarios, settings that cycle in place, replays, controls."""
        a = self.app
        s = a.settings
        ids = list(CONFIG["difficulty"])
        diff = CONFIG["difficulty"][s["difficulty"]]["label"]

        def cycle(key: str, values: list[Any]) -> Callable[[], None]:
            """Return an action that steps setting `key` to its next value in `values` (wrapping round)."""

            def go() -> None:
                """Step the setting, apply it and redraw the menu."""
                s[key] = values[(values.index(s[key]) + 1) % len(values)] if s[key] in values else values[0]
                a.apply_settings()
                self.main(self.focus)

            return go

        def edit_seed() -> None:
            """Ask for the next mission's seed (typed); an empty answer keeps the cursor."""

            def done(text: str) -> None:
                """Set the next seed (if one was typed) and redraw."""
                if text:
                    a.set_next_seed(int(text))
                self.main(self.focus)

            self.edit(self.focus, "Next mission seed", done)

        items: list[tuple[str, Callable[[], None]]] = [
            ("Mission briefing (the story so far)", self.story),
            ("Flight School (start here)", lambda: a.start_run("school")),
            (f"Combat — {diff}", lambda: a.start_run("combat")),
            (f"Difficulty: {diff}  (change)", cycle("difficulty", ids)),
            (
                f"Drone wing: {str(s['wing']) + ' drones' if s['wing'] else 'Off'}  (change)",
                cycle("wing", CONFIG["wingSizes"]),
            ),
        ]
        if s["wing"]:
            items += [
                (
                    f"Wing autonomy: {AUTONOMY_LABEL.get(s['autonomy'], s['autonomy'])}  (change)",
                    cycle("autonomy", AUTONOMY),
                ),
                (
                    f"Wing comms (C2): {COMMS_MODES[s['comms']]['label']}  (change)",
                    cycle("comms", list(COMMS_MODES)),
                ),
            ]
        items += [
            ("Research study mode…", self.study_start),
            (f"Next mission seed: {a.game.next_seed}  (set…)", edit_seed),
            ("Settings & controls", lambda: self.controls("main")),
        ]
        if a.last_recording() is not None:
            items.append(("Watch last replay", lambda: a.watch_replay(a.last_recording())))
        items += [("Load replay file…", self.replays), ("Quit", a.quit)]

        def body(cv: Canvas, x: float, y: float, w: float) -> float:
            """Draw the main menu body (input status, simulation version); return its height (px)."""
            h = wrap(cv, a.input.status, x, y, w, css("#cfe9ff", 0.6), 12)
            from ..research.version import sim_version

            cv.text(f"Simulation version {sim_version()['id']}", x, y + h + 12, css("#cfe9ff", 0.45), 11)
            return h + 24

        self.show(
            Screen("main", TITLE.upper(), f"{SUBTITLE} — a Secret Lab™ swarm research testbed", items, body),
            focus,
        )

    def story(self) -> None:
        """Show the fictional backstory."""

        def body(cv: Canvas, x: float, y: float, w: float) -> float:
            """Draw the story; return its height (px)."""
            h = wrap(cv, TEASER, x, y, w, css("#ffc04d", 0.9), 13) + 10
            for t in STORY:
                h += wrap(cv, t, x, y + h, w, css("#cfe9ff", 0.9), 13) + 10
            h += wrap(
                cv, f"{BOOKS['before']}{BOOKS['title']}{BOOKS['after']}", x, y + h, w, css("#79c9ff"), 13
            )
            h += self.link(cv, BOOKS["url"], x, y + h + 2, 13) + 2
            if self.link_status:
                h += wrap(cv, self.link_status, x, y + h + 6, w, css("#cfe9ff", 0.6), 12) + 6
            return h

        self.link_status = ""
        items: list[tuple[str, Callable[[], None]]] = [
            ("Back", self.main),
            ("Open the book series in your web browser", lambda: self.open_url(BOOKS["url"])),
        ]
        self.show(Screen("story", "MISSION BRIEFING", f"{TITLE}: {SUBTITLE}", items, body))

    def pause(self) -> None:
        """Pause menu during a run."""
        a = self.app
        g = a.game
        items: list[tuple[str, Callable[[], None]]] = [("Resume", a.resume)]
        if (
            g.study is not None
        ):  # a study trial: nothing that would leave or restart it, except aborting the study
            st = g.study
            items += [
                ("Settings & controls", lambda: self.controls("pause")),
                ("Abort study (keeps data)", a.abort_study),
            ]
            self.show(
                Screen(
                    "pause",
                    "PAUSED",
                    f"Study trial {st.index + 1} of {len(st.order)} — participant {st.participant}",
                    items,
                    lambda cv, x, y, w: wrap(cv, a.input.status, x, y, w, css("#cfe9ff", 0.6), 12),
                )
            )
            return
        if g.scenario is not None and g.scenario.kind == "school":

            def skip() -> None:
                """Skip the current Flight School lesson (a recorded action) and resume."""
                g.act("skipLesson")
                a.resume()

            items.append(("Skip this lesson", skip))
        items += [
            ("Settings & controls", lambda: self.controls("pause")),
            ("Mission debrief", self.show_debrief),
            ("Export replay", a.export_replay),
            ("Export telemetry (JSON)", a.export_telemetry),
            ("Restart (new scenario)", lambda: a.start_run(None)),
            ("Fly this scenario again (same seed)", a.fly_again),
            ("Main menu", a.to_main_menu),
        ]
        self.show(
            Screen(
                "pause",
                "PAUSED",
                None,
                items,
                lambda cv, x, y, w: wrap(cv, a.input.status, x, y, w, css("#cfe9ff", 0.6), 12),
            )
        )

    def _debrief_body(self) -> Body:
        """Return a body drawing this run's setup line and debrief (analysed once)."""
        g = self.app.game
        rec = g.recording or g.replay_rec
        a = debrief.analyze(g.telemetry, g.player.id, g.stats, rec)
        r = g.run or {}
        parts = [
            f"Seed {r.get('seed')}",
            "Flight School" if r.get("scenario") == "school" else f"combat · {r.get('difficulty')}",
            f"wing {r['wing']} · {r['autonomy']} · {r['comms']} comms" if r.get("wing") else "no wing",
        ]
        head = f"{' · '.join(parts)} · {r.get('simVersion') or 'unversioned'}"

        def body(cv: Canvas, x: float, y: float, w: float) -> float:
            """Draw the run's setup line and debrief; return its height (px)."""
            cv.text(head, x, y + 8, css("#79c9ff"), 12)
            avail = self.app.win.get_y_size() * 0.94 - 16 - (y + 22)
            return 22 + debrief.draw(cv, a, x, y + 22, w, avail)

        return body

    def show_debrief(self) -> None:
        """Debrief opened from the pause menu."""
        self.show(
            Screen(
                "debrief", "MISSION DEBRIEF", None, [("Back", self.pause)], self._debrief_body(), wide=True
            )
        )

    def game_over(self, title: str) -> None:
        """End of a run: score line, debrief and what next."""
        a = self.app
        g = a.game
        st = g.stats
        acc = round(100 * st["hits"] / st["shots"]) if st["shots"] else 0
        sub = f"Score {st['score']} — Wave {g.waves.wave} — Kills {st['kills']} — Accuracy {acc}%"
        items: list[tuple[str, Callable[[], None]]] = [
            ("Relaunch (new scenario)", lambda: a.start_run(None)),
            ("Fly this scenario again (same seed)", a.fly_again),
            ("Watch replay", lambda: a.watch_replay(g.recording)),
            ("Export replay", a.export_replay),
            ("Export telemetry (JSON)", a.export_telemetry),
            ("Main menu", a.to_main_menu),
        ]
        self.show(Screen("over", title, sub, items, self._debrief_body(), wide=True))

    def replay_menu(self, ended: bool) -> None:
        """Replay paused or ended."""
        a = self.app
        g = a.game
        v = g.replay_verified
        sub = (
            "Determinism verified: state hash matches the original run."
            if v is True
            else "Warning: replay diverged from the original run."
            if v is False
            else None
        )
        items: list[tuple[str, Callable[[], None]]] = [] if ended else [("Resume", a.resume)]
        if not ended and g.player is not None and g.player.alive:
            items.append(("Take control from here (counterfactual branch)", a.branch))
        items += [
            ("Restart replay", lambda: a.watch_replay(a.replay)),
            ("Export replay", lambda: a.export_replay(a.replay)),
            ("Main menu", a.to_main_menu),
        ]
        self.show(Screen("replay", "REPLAY ENDED" if ended else "REPLAY PAUSED", sub, items))

    def spectate_menu(self, ended: bool) -> None:
        """Watching a Swarm Lab trial: paused, or ended with its outcome."""
        a = self.app
        tr = a.game.spectate
        sub = None
        if ended and tr is not None:
            r = tr.result()
            sub = (
                f"Outcome: {r['outcome']} · {r['time']:.1f} s · raiders killed {r.get('raidersKilled', '—')} "
                f"· drones lost {r.get('dronesLost', '—')}"
            )
        items: list[tuple[str, Callable[[], None]]] = [] if ended else [("Resume", a.resume)]
        items += [
            ("Watch this trial again", lambda: a.start_spectate(a.spectate_opts or {})),
            ("Main menu", a.to_main_menu),
        ]

        def body(cv: Canvas, x: float, y: float, w: float) -> float:
            """Draw the spectated trial's options; return its height (px)."""
            o = a.spectate_opts or {}
            return (
                wrap(
                    cv,
                    "Trial options: "
                    + " · ".join(f"{k}={v}" for k, v in o.items() if not isinstance(v, dict | list)),
                    x,
                    y,
                    w,
                    css("#cfe9ff", 0.6),
                    12,
                )
                + wrap(
                    cv,
                    "While watching: throttle up/down = speed · target buttons = camera (chase, orbit, "
                    "tactical, cockpit) · map and F3 scopes as in a mission.",
                    x,
                    y + 60,
                    w,
                    css("#cfe9ff", 0.45),
                    11,
                )
                + 40
            )

        self.show(Screen("spectate", "TRIAL ENDED" if ended else "TRIAL PAUSED", sub, items, body))

    # ------------------------------------------------------------------ study mode
    def study_start(self, focus: int = 0) -> None:
        """Study start: participant ID (typed) and protocol."""
        a = self.app
        f = self.study_form
        names = list(PROTOCOLS)

        def edit_id() -> None:
            """Ask for the participant ID (typed)."""

            def done(text: str) -> None:
                """Store the typed ID and redraw."""
                f["id"] = text.strip()
                f["error"] = ""
                self.study_start(0)

            self.edit(0, "Participant ID", done, digits=False, max_len=24, initial=f["id"])

        def protocol() -> None:
            """Step to the next study protocol."""
            f["protocol"] = names[(names.index(f["protocol"]) + 1) % len(names)]
            self.study_start(1)

        def begin() -> None:
            """Start the study session (a participant ID is required)."""
            if not f["id"]:
                f["error"] = "Enter a participant ID."
                self.study_start(0)
                return
            a.start_study(f["id"], PROTOCOLS[f["protocol"]])

        items: list[tuple[str, Callable[[], None]]] = [
            (f"Participant ID: {f['id'] or '—'}  (type…)", edit_id),
            (f"Protocol: {f['protocol']}  (change)", protocol),
            ("Begin", begin),
            ("Back", self.main),
        ]

        def body(cv: Canvas, x: float, y: float, w: float) -> float:
            """Draw the study start body (error, protocol description); return its height (px)."""
            h = 0.0
            if f["error"]:
                h += wrap(cv, f["error"], x, y, w, css("#ffc04d"), 14) + 8
            h += wrap(cv, PROTOCOLS[f["protocol"]]["description"], x, y + h, w, css("#cfe9ff", 0.9), 13) + 10
            h += (
                wrap(
                    cv,
                    "Each participant flies the protocol's trials in a counterbalanced order (balanced Latin "
                    "square keyed to the participant number), then rates workload on the NASA-TLX. Scenarios "
                    "use fixed seeds, so every participant faces the same engagements. The session, with a "
                    "full deterministic replay of each trial, is saved after every trial in "
                    + str(a.study_dir())
                    + " and exported as one JSON file "
                    "to " + str(a.downloads()) + " at the end.",
                    x,
                    y + h,
                    w,
                    css("#cfe9ff", 0.6),
                    12,
                )
                + 8
            )
            h += wrap(cv, "Recommended: complete Flight School first.", x, y + h, w, css("#cfe9ff", 0.6), 12)
            return h

        self.show(Screen("study", "RESEARCH STUDY", "Human–swarm interaction protocol", items, body), focus)

    def study_brief(self) -> None:
        """Show the briefing before each study trial.

        It explains what the wing's autonomy level means, or offers the screen-policy choice.
        """
        a = self.app
        st = a.game.study
        if st is None:
            self.main()
            return
        if st.done:
            self.study_done()
            return
        c = st.current
        auto = {
            "adaptive": (
                "Your wing is ADAPTIVE: it chooses its own orders. Any order you give takes priority for 20 "
                "seconds."
            ),
            "veto": (
                "Your wing is in VETO mode: it announces orders and carries them out after 5 seconds unless "
                "you give any order."
            ),
            "consent": (
                "Your wing is in CONSENT mode: it requests orders; press the matching wing-order direction "
                "to approve. Requests expire after 10 seconds."
            ),
            "manual": "Your wing is MANUAL: it does only what you order (wing-order buttons / keys 1–4).",
        }.get(c["autonomy"], "")
        title = f"TRIAL {st.index + 1} OF {len(st.order)}"
        sub = f"Participant {st.participant}"
        abort = ("Abort study (keeps data)", a.abort_study)
        if st.protocol.get("choosePolicy"):
            self._policy_brief(st, auto, title, sub, abort)
            return
        protocol = st.protocol

        def body(cv: Canvas, x: float, y: float, w: float) -> float:
            """Draw the trial briefing; return its height (px)."""
            h = wrap(cv, auto, x, y, w, css("#cfe9ff", 0.9), 14) + 10
            return h + wrap(
                cv,
                f"Survive and destroy as many enemies as you can in {protocol['trialSeconds']} seconds. "
                'Radio conditions may vary between trials.',
                x,
                y + h,
                w,
                css("#cfe9ff", 0.9),
                14,
            )

        self.show(Screen("studyBrief", title, sub, [("Start trial", a.start_study_trial), abort], body))

    def _policy_brief(
        self, st: Any, auto: str, title: str, sub: str, abort: tuple[str, Callable[[], None]]
    ) -> None:
        """Show the revealed value-of-drones briefing: intel on the attack, then the policy choice.

        The operator's choice of screen policy starts the trial.
        """
        a = self.app
        c = st.current
        protocol = st.protocol
        show = bool(protocol.get("showExpected") and c.get("expected"))
        pol = {p["id"]: p for p in SCREEN_POLICIES}

        def choose(pid: str) -> Callable[[], None]:
            """Return an action that records policy choice pid and starts the trial."""

            def go() -> None:
                """Record the choice and start the trial."""
                st.choose_policy(pid)
                a.start_study_trial()

            return go

        items: list[tuple[str, Callable[[], None]]] = [
            (pol[i]["label"], choose(i)) for i in st.policy_order
        ] + [abort]
        key = a.input.label("cyclePolicy", long=True) if protocol.get("policySwitch") else None
        how = (
            f"{key} (or the C key)"
            if key
            else (
                'the C key (on a controller, bind "Cycle split policy" in Settings & controls → Controller '
                "bindings)"
            )
        )

        def body(cv: Canvas, x: float, y: float, w: float) -> float:
            """Draw the intel and policy briefing; return its height (px)."""
            dim = css("#cfe9ff", 0.6)
            h = wrap(cv, f"Intel: {c['intel']}", x, y, w, css("#ffc04d"), 14) + 8
            h += wrap(cv, auto, x, y + h, w, css("#cfe9ff", 0.9), 13) + 8
            h += (
                wrap(
                    cv,
                    "Choose how the wing screens you against the swarm."
                    + (
                        " Expected results for this attack (averages from many simulated engagements):"
                        if show
                        else ""
                    ),
                    x,
                    y + h,
                    w,
                    css("#cfe9ff", 0.9),
                    13,
                )
                + 10
            )
            if show:
                cv.text("screen", x, y + h + 6, css("#79c9ff"), 12)
                cv.text("damage to you (of 200)", x + w * 0.55, y + h + 6, css("#79c9ff"), 12)
                cv.text("drones lost", x + w * 0.85, y + h + 6, css("#79c9ff"), 12)
                h += 22
            for i in st.policy_order:
                p = pol[i]
                cv.text(p["label"], x, y + h + 7, css("#e8fff5"), 13)
                if show:
                    d, lost = c["expected"][i]
                    cv.text(f"{d:g}", x + w * 0.55, y + h + 7, css("#e8fff5"), 13)
                    cv.text(f"{lost:g}", x + w * 0.85, y + h + 7, css("#e8fff5"), 13)
                h += 18
                h += wrap(cv, p["hint"], x + 12, y + h, w * (0.52 if show else 1) - 12, dim, 11) + 6
            h += 6 + wrap(
                cv,
                f"The trial ends when the attack is cleared, after at most {protocol['trialSeconds']} "
                "seconds.",
                x,
                y + h + 6,
                w,
                css("#cfe9ff", 0.9),
                13,
            )
            if protocol.get("policySwitch"):
                h += 8 + wrap(
                    cv,
                    f"During the trial you can switch to the next screen policy with {how}.",
                    x,
                    y + h + 8,
                    w,
                    css("#cfe9ff", 0.9),
                    13,
                )
            return h + 8

        self.show(Screen("studyBrief", title, sub, items, body, wide=True))

    def tlx(self) -> None:
        """NASA-TLX workload ratings after a study trial, plus the optional stated value of a drone (λ)."""
        a = self.app
        st = a.game.study
        assert st is not None
        vals: dict[str, float] = {sc["id"]: 50 for sc in TLX_SCALES}
        answer: dict[str, Any] = {"drone": None, "comment": ""}
        items: list[tuple[str, Callable[[], None]]] = []
        sliders: dict[int, Slider] = {}

        def next_row() -> None:
            """Move the focus to the next row."""
            self.focus = min(self.focus + 1, len(items) - 1)

        def setter(k: str) -> Callable[[float], None]:
            """Return a setter that stores TLX subscale k's rating."""

            def put(v: float) -> None:
                """Store the rating."""
                vals[k] = int(v)

            return put

        def getter(k: str) -> Callable[[], float | None]:
            """Return a getter for TLX subscale k's rating (None until rated)."""
            return lambda: vals[k]

        for sc in TLX_SCALES:
            perf = (
                sc["id"] == "performance"
            )  # runs from "perfect" to "failure"; the others from "low" to "high"
            sliders[len(items)] = Slider(
                getter(sc["id"]),
                setter(sc["id"]),
                0,
                100,
                5,
                "perfect" if perf else "low",
                "failure" if perf else "high",
            )
            items.append((f"{sc['label']}\n{sc['hint']}", next_row))
        item = DRONE_VALUE_ITEM

        def put_drone(v: float) -> None:
            """Store the stated drone value."""
            answer["drone"] = int(v)

        # Recorded only if the participant moves it (no default answer).
        sliders[len(items)] = Slider(
            lambda: answer["drone"],
            put_drone,
            item["min"],
            item["max"],
            item["step"],
            str(item["min"]),
            str(item["max"]),
            " pts",
        )
        items.append((f"{item['label']}\n{item['hint']}", next_row))
        comment_row = len(items)

        def comment() -> None:
            """Ask for an optional comment (typed)."""

            def done(text: str) -> None:
                """Store the comment, show it in its row and move to the next row."""
                answer["comment"] = text
                rows = self.screen
                if rows is not None:
                    rows.items[comment_row] = (f"Comments: {text or '— (optional)'}  (type…)", comment)
                    self.focus = comment_row + 1

            self.edit(comment_row, "Comments", done, digits=False, max_len=300, initial=answer["comment"])

        items.append(("Comments: — (optional)  (type…)", comment))

        def submit() -> None:
            """Record the TLX ratings, comment and drone value, save the study and brief the next trial."""
            st.record_tlx(dict(vals), answer["comment"], answer["drone"])
            a.save_study()
            self.study_brief()

        items.append(("Submit ratings", submit))
        r = st.trials[-1]["result"]
        sub = (
            f"Trial {st.index + 1} complete — {'survived' if r['survived'] else 'destroyed'}, {r['kills']} "
            "kills. Rate the trial you just flew: up/down picks a scale, left/right (or a click on the bar) "
            "sets it."
        )
        self.show(
            Screen(
                "tlx",
                "WORKLOAD (NASA-TLX)",
                sub,
                items,
                None,
                row_h=60,
                width=1120,
                sliders=sliders,
                bar_x=0.58,
            )
        )

    def study_done(self) -> None:
        """End of the study: a summary of the trials; the study data are exported automatically."""
        a = self.app
        st = a.game.study
        assert st is not None
        a.download_study()

        def body(cv: Canvas, x: float, y: float, w: float) -> float:
            """Draw the table of trials; return its height (px)."""
            cols = [
                ("#", 0),
                ("condition", 0.06),
                ("survived", 0.34),
                ("kills", 0.5),
                ("cmds/min", 0.62),
                ("Raw TLX", 0.8),
            ]
            for name, fx in cols:
                cv.text(name, x + w * fx, y + 6, css("#79c9ff"), 12)
            h = 22.0
            for t in st.trials:
                r = t["result"]
                row = [
                    str(t["index"] + 1),
                    t["condition"]["id"],
                    "yes" if r["survived"] else "no",
                    str(r["kills"]),
                    f"{r['commandsPerMin']:g}",
                    f"{t['tlx']['raw']:.0f}" if t["tlx"] else "—",
                ]
                for (_, fx), v in zip(cols, row):
                    cv.text(v, x + w * fx, y + h + 6, css("#e8fff5"), 12)
                h += 18
            return h + 8

        self.show(
            Screen(
                "studyDone",
                "STUDY COMPLETE",
                f"Thank you, participant {st.participant}.",
                [("Export study data again (JSON)", a.download_study), ("Main menu", a.to_main_menu)],
                body,
            )
        )

    def replays(self) -> None:
        """Recent recordings (this front end's and the browser's downloads) to watch."""
        a = self.app
        files = sorted(a.replay_files(), key=lambda p: p.stat().st_mtime, reverse=True)[:10]

        def watch(p: Path) -> Callable[[], None]:
            """Return an action that plays the recording at p."""
            return lambda: a.watch_replay(p)

        items: list[tuple[str, Callable[[], None]]] = [
            (f"{p.name}  ({time.strftime('%Y-%m-%d %H:%M', time.localtime(p.stat().st_mtime))})", watch(p))
            for p in files
        ]
        items.append(("Back", self.main))

        def body(cv: Canvas, x: float, y: float, w: float) -> float:
            """Draw where recordings are found; return its height (px)."""
            return wrap(
                cv,
                "Newest first, from "
                + " and ".join(str(d) for d in a.replay_dirs())
                + ". Browser exports (starfighter-replay-*.json) play too;"
                " --replay FILE opens any other.",
                x,
                y,
                w,
                css("#cfe9ff", 0.6),
                12,
            )

        self.show(
            Screen("replays", "LOAD REPLAY", None if files else "No recordings found yet.", items, body)
        )

    def controls(self, back: str) -> None:
        """Show the settings (volume, voice, bloom, pitch inversion), live input and controls reference."""
        a = self.app
        s = a.settings

        def toggle(key: str) -> Callable[[], None]:
            """Return an action that toggles boolean setting `key`."""

            def go() -> None:
                """Toggle the setting, apply it and redraw."""
                s[key] = not s[key]
                a.apply_settings()
                self._refresh_controls(back)

            return go

        def volume() -> None:
            """Step the volume by 20%, wrapping from 100% to 0."""
            s["volume"] = round((round(s["volume"] / 0.2) + 1) % 6 * 0.2, 2)
            a.apply_settings()
            self._refresh_controls(back)

        items: list[tuple[str, Callable[[], None]]] = [
            (f"Volume: {round(s['volume'] * 100)}%  (change)", volume),
            (f"Voice warnings & wing radio: {'on' if s['voice'] else 'off'}", toggle("voice")),
            (f"Bloom: {'on' if s['bloom'] else 'off'}", toggle("bloom")),
            (f"Invert stick pitch: {'yes' if s['invertPitch'] else 'no'}", toggle("invertPitch")),
            ("Controller bindings…", lambda: self.bindings(back)),
            ("Back", self.pause if back == "pause" else self.main),
        ]

        def body(cv: Canvas, x: float, y: float, w: float) -> float:
            """Draw the live input readout and controls reference; return its height (px)."""
            inp = a.input
            dim, main = css("#cfe9ff", 0.6), css("#7dffc4")
            h = wrap(cv, inp.status, x, y, w, dim, 12)
            cv.text("LIVE INPUT", x, y + h + 14, css("#79c9ff"), 13)
            y2 = y + h + 30
            d = inp.device
            if d is not None:
                for i, ax in enumerate(d.axes):
                    cx = x + 60 + (i % 3) * (w - 60) / 3
                    yy = y2 + (i // 3) * 18
                    tw = (w - 60) / 3 - 70
                    cv.text(f"A{i}", cx - 30, yy + 6, dim, 11)
                    cv.rect(cx, yy, tw, 12, css("#7dffc4", 0.3))
                    v = max(-1.0, min(1.0, ax.value))
                    cv.fill_rect(cx + tw / 2 + min(0.0, v) * tw / 2, yy + 1, abs(v) * tw / 2, 10, main)
                y2 += ((len(d.axes) + 2) // 3) * 18 + 4
                held = [str(i + 1) for i, b in enumerate(d.buttons) if i < 12 and b.pressed]
                cv.text(f"buttons held: {' '.join(held) or '—'}", x, y2 + 6, dim, 12)
                y2 += 20
            ax = inp.axes
            cv.text(
                f"→ pitch {ax['pitch']:+.2f}  roll {ax['roll']:+.2f}  yaw {ax['yaw']:+.0f}  look "
                f"{ax['lookX']:+.2f},{ax['lookY']:+.2f}",
                x,
                y2 + 6,
                main,
                12,
            )
            y2 += 30
            cv.text("CONTROLS", x, y2 + 6, css("#79c9ff"), 13)
            y2 += 22
            for act, pad, keys in reference_rows(a):
                cv.text(act, x, y2 + 6, dim, 12)
                cv.text(pad, x + 220, y2 + 6, css("#e8fff5"), 12)
                cv.text(keys, x + 480, y2 + 6, css("#cfe9ff", 0.8), 12)
                y2 += 17
            return y2 - y

        self.show(
            Screen("controls", "SETTINGS & CONTROLS", None, items, body, wide=True),
            self.focus if self.screen and self.screen.name == "controls" else 0,
        )

    def _refresh_controls(self, back: str) -> None:
        """Redraw the controls screen keeping the focus."""
        f = self.focus
        self.controls(back)
        self.focus = f

    def bindings(self, back: str, focus: int = 0) -> None:
        """Show the controller bindings: pick a row, then press the button (or move the stick) to bind it."""
        a = self.app
        inp = a.input
        b = inp.bindings
        items: list[tuple[str, Callable[[], None]]] = []

        def capture(group: str, action: str, label: str, how: str) -> Callable[[], None]:
            """Return an action that waits for the control to bind to `action` (Esc cancels)."""

            def go() -> None:
                """Show the capture prompt and wait for a press."""
                f = self.focus
                self.capture_status = f"{label}: {how}…  (Esc to cancel)"

                def done(binding: Any) -> None:
                    """Show the new binding (or that no controller is connected) and redraw."""
                    self.capture_status = (
                        f"{label} → {inp.binding_label(binding)}" if binding else "No controller connected."
                    )
                    self.bindings(back, f)

                inp.start_capture(group, action, done)

            return go

        for action, label, how in AXIS_ACTIONS:
            items.append(
                (
                    f"{label:<24}{inp.binding_label(b['axes'].get(action))}",
                    capture("axes", action, label, how),
                )
            )
        for action, label in BUTTON_ACTIONS:
            items.append(
                (
                    f"{label:<24}{inp.binding_label(b['buttons'].get(action))}",
                    capture("buttons", action, label, "press the button"),
                )
            )
        dz = (b["axes"].get("pitch") or {}).get("deadzone", 0.08)

        def deadzone() -> None:
            """Step the stick deadzone (pitch and roll) by 4%, wrapping back to 4% after 20%."""
            nxt = round(dz + 0.04, 2) if dz < 0.19 else 0.04
            for k in ("pitch", "roll"):
                if b["axes"].get(k):
                    inp.set_binding("axes", k, {**b["axes"][k], "deadzone": nxt})
            self.capture_status = f"Stick deadzone {round(nxt * 100)}%"
            self.bindings(back, self.focus)

        def clear() -> None:
            """Clear the binding of the row that had focus."""
            i = self.focus_before_clear
            if i < len(AXIS_ACTIONS):
                inp.set_binding("axes", AXIS_ACTIONS[i][0], None)
            elif i < len(AXIS_ACTIONS) + len(BUTTON_ACTIONS):
                inp.set_binding("buttons", BUTTON_ACTIONS[i - len(AXIS_ACTIONS)][0], None)
            self.bindings(back, i)

        def reset() -> None:
            """Reset this controller's bindings to the defaults."""
            inp.reset_bindings()
            self.capture_status = "Bindings reset to the defaults for this controller."
            self.bindings(back, self.focus)

        items += [
            (f"Stick deadzone: {round(dz * 100)}%  (change)", deadzone),
            ("Reset to defaults", reset),
            ("Back", lambda: self._leave_bindings(back)),
        ]

        def body(cv: Canvas, x: float, y: float, w: float) -> float:
            """Draw the bindings body (device status, help); return its height (px)."""
            dim = css("#cfe9ff", 0.6)
            h = wrap(cv, inp.status, x, y, w, dim, 12)
            if inp.device is None:
                h += (
                    wrap(
                        cv,
                        "No controller connected: plug one in to bind it. The keyboard keys are fixed (see "
                        "the Settings & controls screen).",
                        x,
                        y + h + 8,
                        w,
                        css("#ffc04d"),
                        13,
                    )
                    + 8
                )
                return h
            h += (
                wrap(
                    cv,
                    "Pick an action, then press the button for it, or move the stick the way asked (that "
                    "sets its direction). Bindings are saved per controller. The keyboard keys are fixed.",
                    x,
                    y + h + 8,
                    w,
                    dim,
                    12,
                )
                + 8
            )
            if self.capture_status:
                h += (
                    wrap(
                        cv,
                        self.capture_status,
                        x,
                        y + h + 12,
                        w,
                        css("#ffc04d") if inp.capturing else css("#7dffc4"),
                        15,
                    )
                    + 12
                )
            d = inp.device
            ax = inp.axes
            y2 = y + h + 20
            cv.text("LIVE", x, y2, css("#79c9ff"), 12)
            for i, axis in enumerate(d.axes):
                cx = x + (i % 2) * w / 2
                yy = y2 + 16 + (i // 2) * 18
                tw = w / 2 - 70
                cv.text(f"axis {i}", cx, yy + 6, dim, 11)
                cv.rect(cx + 50, yy, tw, 12, css("#7dffc4", 0.3))
                v = max(-1.0, min(1.0, axis.value))
                cv.fill_rect(
                    cx + 50 + tw / 2 + min(0.0, v) * tw / 2, yy + 1, abs(v) * tw / 2, 10, css("#7dffc4")
                )
            y2 += 16 + ((len(d.axes) + 1) // 2) * 18 + 8
            held = [
                inp.binding_label({"button": i}, long=False) for i, bt in enumerate(d.buttons) if bt.pressed
            ]
            cv.text(f"held: {', '.join(held) or '—'}", x, y2, dim, 12)
            cv.text(
                f"→ pitch {ax['pitch']:+.2f}  roll {ax['roll']:+.2f}  look "
                f"{ax['lookX']:+.2f},{ax['lookY']:+.2f}",
                x,
                y2 + 20,
                css("#7dffc4"),
                12,
            )
            cv.text("Delete / Backspace on a row clears it.", x, y2 + 44, dim, 11)
            return y2 + 56 - y

        self.focus_before_clear = 0
        self._clear = clear
        self.show(Screen("bindings", "CONTROLLER BINDINGS", None, items, body, wide=True, row_h=27), focus)

    def _leave_bindings(self, back: str) -> None:
        """Back to Settings & controls."""
        self.app.input.cancel_capture()
        self.capture_status = ""
        self.controls(back)


def reference_rows(app: Any) -> list[tuple[str, str, str]]:
    """Return (action, controller, keyboard) rows for the controls reference."""
    inp = app.input

    def b(name: str) -> str:
        """Return the bound control's short name.

        The Dual Action's printed number when no controller is connected.
        """
        if inp.device is None:
            return str(DUAL_ACTION_BUTTONS[name] + 1) if name in DUAL_ACTION_BUTTONS else "—"
        return (inp.label(name, long=False) or "—").replace("button ", "")

    def k(name: str) -> str:
        """Return the keyboard keys bound to an action, upper-case and joined by ' / ' (arrow_up → UP)."""
        return " / ".join(
            x.replace("arrow_", "").upper() if len(x) > 1 else x.upper() for x in KEYBOARD.get(name, [])
        )

    return [
        ("Pitch / roll", "left stick", "arrows (↑ = nose down), Q / E roll"),
        ("Rudder (yaw)", f"{b('yawLeft')} / {b('yawRight')}", k("yawLeft") + " / " + k("yawRight")),
        (
            "Throttle",
            f"{b('throttleDown')} / {b('throttleUp')}",
            f"{k('throttleDown')} / {k('throttleUp')}, X cut",
        ),
        ("Guns / missile", f"{b('fire')} / {b('missile')}", f"SPACE / {k('missile')}"),
        (
            "Target nearest / cycle",
            f"{b('targetNearest')} / {b('targetNext')}",
            f"{k('targetNearest')} / {k('targetNext')}",
        ),
        ("Afterburner", b("boost"), "SHIFT / TAB"),
        ("Head look", "right stick", "—"),
        ("Flight assist on/off", b("toggleAssist"), k("toggleAssist")),
        (
            "Wing orders",
            " · ".join(b(x) for x in ("squadAttack", "squadDefend", "squadFormUp", "squadRecall")),
            "keys 1–4",
        ),
        ("Tactical map", b("toggleMap"), "M (F3: scopes)"),
        ("Pause / menu", b("pause"), "ESC / P"),
        ("Camera · diagnostics", "—", "F1 · F2"),
    ]
