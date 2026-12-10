"""Menu screens (the browser's ui/Menus.js): splash, main, mission briefing, pause, debrief, game over, replay,
settings and controls, recent replays. Panels are drawn on the 2D canvas; the focus moves with the stick, D-pad,
arrow keys or mouse, and fire, Enter or a click picks. Settings persist in a JSON file (the browser keeps them in
localStorage)."""

from __future__ import annotations

import copy
import json
import os
import textwrap
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

from ..config import CONFIG
from ..swarm.comms import COMMS_MODES
from ..swarm.squad import AUTONOMY, AUTONOMY_LABEL
from . import debrief
from .controls import AXIS_ACTIONS, BUTTON_ACTIONS, DUAL_ACTION_BUTTONS, KEYBOARD
from .story import BOOKS, STORY, SUBTITLE, TEASER, TITLE
from .systems import Canvas, css

Body = Callable[[Canvas, float, float, float], float]  # draws at (x, y) in width w; returns the height used

DEFAULT_SETTINGS: dict[str, Any] = {'difficulty': 'normal', 'wing': 8, 'autonomy': 'adaptive', 'comms': 'ideal',
                                    'volume': 0.6, 'voice': True, 'bloom': True, 'invertPitch': False,
                                    'bindings': {}}  # controller profile key → bindings (controls.py)


def settings_path() -> Path:
    """Return the settings file ($XDG_CONFIG_HOME/swarm-wars-ii/settings.json)."""
    base = Path(os.environ.get('XDG_CONFIG_HOME') or Path.home() / '.config')
    return base / 'swarm-wars-ii' / 'settings.json'


def load_settings() -> dict[str, Any]:
    """Return the saved settings over the defaults (defaults if the file is missing or unreadable)."""
    try:
        saved = json.loads(settings_path().read_text())
    except (OSError, ValueError):
        saved = {}
    return copy.deepcopy({**DEFAULT_SETTINGS, **{k: v for k, v in saved.items() if k in DEFAULT_SETTINGS or k == 'nextSeed'}})


def save_settings(s: dict[str, Any]) -> None:
    """Write the settings file (silently skipped if it cannot be written)."""
    try:
        p = settings_path()
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(s, indent=1))
    except OSError:
        pass


def wrap(cv: Canvas, text: str, x: float, y: float, w: float, c: Any, size: float = 13, gap: float = 1.45) -> float:
    """Draw word-wrapped text (monospace: about 0.62 em per character); return the height used."""
    lines = textwrap.wrap(text, max(10, int(w / (size * 0.62))))
    for i, ln in enumerate(lines):
        cv.text(ln, x, y + size * 0.7 + i * size * gap, c, size)
    return len(lines) * size * gap


@dataclass
class Screen:
    """One panel: title, optional subtitle, buttons (label, action), optional body; wide panels put the body
    beside the buttons."""

    name: str
    title: str
    subtitle: str | None
    items: list[tuple[str, Callable[[], None]]]
    body: Body | None = None
    wide: bool = False
    row_h: float = 36  # button pitch in pixels
    rects: list[tuple[float, float, float, float]] = field(default_factory=list)


class Menus:
    """The menu overlay for a SwarmWarsApp."""

    def __init__(self, app: Any, canvas: Canvas) -> None:
        self.app = app
        self.cv = canvas
        self.screen: Screen | None = None
        self.focus = 0
        self._nav = 0.0
        self._fire_was = True  # ignore a fire button still held when a menu opens
        self.entry: str | None = None  # text being typed (seed), None when not editing
        self.capture_status = ''
        self.focus_before_clear = 0
        self._clear: Callable[[], None] = lambda: None
        app.accept('mouse1', self._click)
        app.accept('keystroke', self._key)

    @property
    def active(self) -> bool:
        """Is a menu open?"""
        return self.screen is not None

    def show(self, screen: Screen, focus: int = 0) -> None:
        """Open a panel."""
        self.screen = screen
        self.focus = max(0, min(focus, len(screen.items) - 1))
        self._fire_was = True
        self.entry = None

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
                self.capture_status = 'Cancelled.'
            self.draw()
            return
        if self.entry is None and sc.items:
            y = inp.axes['pitch']  # pull back / arrow down = +1 = down the list
            down = y > 0.6 or 'squadDefend' in pressed
            up = y < -0.6 or 'squadAttack' in pressed
            self._nav -= dt
            if (up or down) and (self._nav <= 0 or 'squadDefend' in pressed or 'squadAttack' in pressed):
                self.focus = (self.focus + (1 if down else -1)) % len(sc.items)
                self._nav = 0.22
            if not (up or down):
                self._nav = min(self._nav, 0.0)
            fire = inp.is_down('fire')
            if (fire and not self._fire_was) or 'restart' in pressed:
                self._pick(self.focus)
            self._fire_was = fire
            if 'pause' in pressed and self.screen is sc:
                self._back()
        self.draw()

    def _pick(self, i: int) -> None:
        """Run button i's action."""
        if self.screen is not None and 0 <= i < len(self.screen.items):
            self.screen.items[i][1]()

    def _back(self) -> None:
        """The pause key: the 'Resume' or 'Back' button if the panel has one."""
        sc = self.screen
        if sc is None:
            return
        for i, (label, _) in enumerate(sc.items):
            if label in ('Resume', 'Back'):
                self._pick(i)
                return

    def _mouse(self) -> tuple[float, float] | None:
        """Return the mouse position in window pixels (None outside the window)."""
        mw = self.app.mouseWatcherNode
        if mw is None or not mw.has_mouse():
            return None
        m = mw.get_mouse()
        return (m.x + 1) / 2 * self.app.win.get_x_size(), (1 - m.y) / 2 * self.app.win.get_y_size()

    def _click(self) -> None:
        """Mouse click: pick the button under the pointer."""
        pos = self._mouse()
        if self.screen is None or pos is None or self.entry is not None or self.app.input.capturing:
            return
        for i, (x, y, w, h) in enumerate(self.screen.rects):
            if x <= pos[0] <= x + w and y <= pos[1] <= y + h:
                self.focus = i
                self._pick(i)
                return

    def _key(self, ch: str) -> None:
        """Typed characters while editing the seed: digits, Backspace, Enter (apply), Escape (cancel); on the
        bindings screen Delete or Backspace clears the focused row."""
        if self.entry is None:
            if self.screen is not None and self.screen.name == 'bindings' and ch in ('\b', '\x7f') and not self.app.input.capturing:
                self.focus_before_clear = self.focus
                self._clear()
            return
        if ch.isdigit() and len(self.entry) < 10:
            self.entry += ch
        elif ch == '\b':
            self.entry = self.entry[:-1]
        elif ch in ('\r', '\n'):
            if self.entry:
                self.app.set_next_seed(int(self.entry))
            self.entry = None
            self.main(self.focus)
        elif ch == '\x1b':
            self.entry = None

    # ------------------------------------------------------------------ drawing
    def draw(self) -> None:
        """Draw the current panel centred in the window."""
        sc = self.screen
        cv = self.cv
        cv.begin()
        if sc is None:
            cv.end()
            return
        W, H = self.app.win.get_x_size(), self.app.win.get_y_size()
        cv.fill_rect(0, 0, W, H, (0, 0, 0, 0.55))
        pw = min(W - 40, 1180 if sc.wide else 640)
        px = (W - pw) / 2
        py = max(20.0, H * 0.06)
        n_tris, n_lines = len(cv.tris), len(cv.lines)
        cv.text(sc.title, px + pw / 2, py + 34, css('#7dffc4'), 26, 'center')
        y = py + 62
        if sc.subtitle:
            y += wrap(cv, sc.subtitle, px + 30, y, pw - 60, css('#79c9ff'), 13) + 8
        bw = 340 if sc.wide else pw - 60
        sc.rects = []
        mouse = self._mouse()
        by = y + 6
        bh = sc.row_h - 6
        for i, (label, _) in enumerate(sc.items):
            r = (px + 30, by, bw, bh)
            hover = mouse is not None and r[0] <= mouse[0] <= r[0] + r[2] and r[1] <= mouse[1] <= r[1] + r[3]
            if hover and not (self.app.input.axes['pitch'] and abs(self.app.input.axes['pitch']) > 0.6):
                self.focus = i
            on = i == self.focus
            cv.fill_rect(*r, css('#7dffc4', 0.22) if on else css('#7dffc4', 0.06))
            cv.rect(*r, css('#7dffc4', 0.9) if on else css('#7dffc4', 0.25))
            text = label
            if self.entry is not None and label.startswith('Next mission seed'):
                text = f'Next mission seed: {self.entry}▌  (Enter to set, Esc to cancel)'
            cv.text(text, px + 42, by + bh / 2, css('#e8fff5') if on else css('#cfe9ff', 0.85), 14 if bh >= 26 else 12)
            sc.rects.append(r)
            by += sc.row_h
        bottom = by
        if sc.body is not None:
            if sc.wide:
                bottom = max(bottom, y + 6 + sc.body(cv, px + 60 + bw, y + 6, pw - bw - 90))
            else:
                bottom = by + 14 + sc.body(cv, px + 30, by + 14, pw - 60)
        ph = min(H - 2 * py, bottom - py + 24)  # the panel fits its content; drawn underneath it
        body_tris, body_lines = cv.tris[n_tris:], cv.lines[n_lines:]
        del cv.tris[n_tris:], cv.lines[n_lines:]
        cv.fill_rect(px, py, pw, ph, (6 / 255, 16 / 255, 24 / 255, 0.92))
        cv.rect(px, py, pw, ph, css('#79c9ff', 0.45))
        cv.tris += body_tris
        cv.lines += body_lines
        cv.end()

    # ------------------------------------------------------------------ screens
    def splash(self) -> None:
        """First screen: title, teaser, any key."""
        def body(cv: Canvas, x: float, y: float, w: float) -> float:
            h = wrap(cv, TEASER, x, y, w, css('#cfe9ff', 0.85), 14)
            cv.text('Press fire, Enter or click to begin', x + w / 2, y + h + 40, css('#7dffc4'), 18, 'center')
            return h + 60
        self.show(Screen('splash', TITLE.upper(), SUBTITLE, [('Begin', self.main)], body))

    def main(self, focus: int = 0) -> None:
        """Main menu: scenarios, settings that cycle in place, replays, controls."""
        a = self.app
        s = a.settings
        ids = list(CONFIG['difficulty'])
        diff = CONFIG['difficulty'][s['difficulty']]['label']

        def cycle(key: str, values: list[Any]) -> Callable[[], None]:
            def go() -> None:
                s[key] = values[(values.index(s[key]) + 1) % len(values)] if s[key] in values else values[0]
                a.apply_settings()
                self.main(self.focus)
            return go

        def edit_seed() -> None:
            self.entry = ''

        items: list[tuple[str, Callable[[], None]]] = [
            ('Mission briefing (the story so far)', self.story),
            ('Flight School (start here)', lambda: a.start_run('school')),
            (f'Combat — {diff}', lambda: a.start_run('combat')),
            (f'Difficulty: {diff}  (change)', cycle('difficulty', ids)),
            (f"Drone wing: {str(s['wing']) + ' drones' if s['wing'] else 'Off'}  (change)", cycle('wing', CONFIG['wingSizes'])),
        ]
        if s['wing']:
            items += [(f"Wing autonomy: {AUTONOMY_LABEL.get(s['autonomy'], s['autonomy'])}  (change)", cycle('autonomy', AUTONOMY)),
                      (f"Wing comms (C2): {COMMS_MODES[s['comms']]['label']}  (change)", cycle('comms', list(COMMS_MODES)))]
        items += [(f'Next mission seed: {a.game.next_seed}  (set…)', edit_seed),
                  ('Settings & controls', lambda: self.controls('main'))]
        if a.last_recording() is not None:
            items.append(('Watch last replay', lambda: a.watch_replay(a.last_recording())))
        items += [('Load replay file…', self.replays), ('Quit', a.quit)]

        def body(cv: Canvas, x: float, y: float, w: float) -> float:
            h = wrap(cv, a.input.status, x, y, w, css('#cfe9ff', 0.6), 12)
            from ..research.version import sim_version
            cv.text(f"Simulation version {sim_version()['id']}", x, y + h + 12, css('#cfe9ff', 0.45), 11)
            return h + 24
        self.show(Screen('main', TITLE.upper(), f'{SUBTITLE} — a Secret Lab™ swarm research testbed', items, body), focus)

    def story(self) -> None:
        """The fictional backstory."""
        def body(cv: Canvas, x: float, y: float, w: float) -> float:
            h = wrap(cv, TEASER, x, y, w, css('#ffc04d', 0.9), 13) + 10
            for t in STORY:
                h += wrap(cv, t, x, y + h, w, css('#cfe9ff', 0.9), 13) + 10
            h += wrap(cv, f"{BOOKS['before']}{BOOKS['title']}{BOOKS['after']} ({BOOKS['url']})", x, y + h, w, css('#79c9ff'), 13)
            return h
        self.show(Screen('story', 'MISSION BRIEFING', f'{TITLE}: {SUBTITLE}', [('Back', self.main)], body))

    def pause(self) -> None:
        """Pause menu during a run."""
        a = self.app
        g = a.game
        items: list[tuple[str, Callable[[], None]]] = [('Resume', a.resume)]
        if g.scenario is not None and g.scenario.kind == 'school':
            def skip() -> None:
                g.act('skipLesson')
                a.resume()
            items.append(('Skip this lesson', skip))
        items += [('Settings & controls', lambda: self.controls('pause')), ('Mission debrief', self.show_debrief),
                  ('Export replay', a.export_replay), ('Export telemetry (JSON)', a.export_telemetry),
                  ('Restart (new scenario)', lambda: a.start_run(None)),
                  ('Fly this scenario again (same seed)', a.fly_again), ('Main menu', a.to_main_menu)]
        self.show(Screen('pause', 'PAUSED', None, items, lambda cv, x, y, w: wrap(cv, a.input.status, x, y, w, css('#cfe9ff', 0.6), 12)))

    def _debrief_body(self) -> Body:
        """Return a body drawing this run's setup line and debrief (analysed once)."""
        g = self.app.game
        rec = g.recording or g.replay_rec
        a = debrief.analyze(g.telemetry, g.player.id, g.stats, rec)
        r = g.run or {}
        parts = [f"Seed {r.get('seed')}", 'Flight School' if r.get('scenario') == 'school' else f"combat · {r.get('difficulty')}",
                 f"wing {r['wing']} · {r['autonomy']} · {r['comms']} comms" if r.get('wing') else 'no wing']
        head = f"{' · '.join(parts)} · {r.get('simVersion') or 'unversioned'}"

        def body(cv: Canvas, x: float, y: float, w: float) -> float:
            cv.text(head, x, y + 8, css('#79c9ff'), 12)
            avail = self.app.win.get_y_size() * 0.94 - 16 - (y + 22)
            return 22 + debrief.draw(cv, a, x, y + 22, w, avail)
        return body

    def show_debrief(self) -> None:
        """Debrief opened from the pause menu."""
        self.show(Screen('debrief', 'MISSION DEBRIEF', None, [('Back', self.pause)], self._debrief_body(), wide=True))

    def game_over(self, title: str) -> None:
        """End of a run: score line, debrief and what next."""
        a = self.app
        g = a.game
        st = g.stats
        acc = round(100 * st['hits'] / st['shots']) if st['shots'] else 0
        sub = f"Score {st['score']} — Wave {g.waves.wave} — Kills {st['kills']} — Accuracy {acc}%"
        items: list[tuple[str, Callable[[], None]]] = [
            ('Relaunch (new scenario)', lambda: a.start_run(None)), ('Fly this scenario again (same seed)', a.fly_again),
            ('Watch replay', lambda: a.watch_replay(g.recording)), ('Export replay', a.export_replay),
            ('Export telemetry (JSON)', a.export_telemetry), ('Main menu', a.to_main_menu)]
        self.show(Screen('over', title, sub, items, self._debrief_body(), wide=True))

    def replay_menu(self, ended: bool) -> None:
        """Replay paused or ended."""
        a = self.app
        g = a.game
        v = g.replay_verified
        sub = ('Determinism verified: state hash matches the original run.' if v is True
               else 'Warning: replay diverged from the original run.' if v is False else None)
        items: list[tuple[str, Callable[[], None]]] = [] if ended else [('Resume', a.resume)]
        if not ended and g.player is not None and g.player.alive:
            items.append(('Take control from here (counterfactual branch)', a.branch))
        items += [('Restart replay', lambda: a.watch_replay(a.replay)), ('Export replay', lambda: a.export_replay(a.replay)),
                  ('Main menu', a.to_main_menu)]
        self.show(Screen('replay', 'REPLAY ENDED' if ended else 'REPLAY PAUSED', sub, items))

    def spectate_menu(self, ended: bool) -> None:
        """Watching a Swarm Lab trial: paused, or ended with its outcome."""
        a = self.app
        tr = a.game.spectate
        sub = None
        if ended and tr is not None:
            r = tr.result()
            sub = (f"Outcome: {r['outcome']} · {r['time']:.1f} s · raiders killed {r.get('raidersKilled', '—')} · "
                   f"drones lost {r.get('dronesLost', '—')}")
        items: list[tuple[str, Callable[[], None]]] = [] if ended else [('Resume', a.resume)]
        items += [('Watch this trial again', lambda: a.start_spectate(a.spectate_opts or {})), ('Main menu', a.to_main_menu)]

        def body(cv: Canvas, x: float, y: float, w: float) -> float:
            o = a.spectate_opts or {}
            return wrap(cv, 'Trial options: ' + ' · '.join(f'{k}={v}' for k, v in o.items() if not isinstance(v, (dict, list))),
                        x, y, w, css('#cfe9ff', 0.6), 12) + wrap(
                cv, 'While watching: throttle up/down = speed · target buttons = camera (chase, orbit, tactical, cockpit) · '
                    'map and F3 scopes as in a mission.', x, y + 60, w, css('#cfe9ff', 0.45), 11) + 40
        self.show(Screen('spectate', 'TRIAL ENDED' if ended else 'TRIAL PAUSED', sub, items, body))

    def replays(self) -> None:
        """Recent recordings (this front end's and the browser's downloads) to watch."""
        a = self.app
        files = sorted(a.replay_files(), key=lambda p: p.stat().st_mtime, reverse=True)[:10]
        def watch(p: Path) -> Callable[[], None]:
            return lambda: a.watch_replay(p)
        items: list[tuple[str, Callable[[], None]]] = [
            (f"{p.name}  ({time.strftime('%Y-%m-%d %H:%M', time.localtime(p.stat().st_mtime))})", watch(p)) for p in files]
        items.append(('Back', self.main))

        def body(cv: Canvas, x: float, y: float, w: float) -> float:
            return wrap(cv, 'Newest first, from ' + ' and '.join(str(d) for d in a.replay_dirs())
                        + '. Browser exports (starfighter-replay-*.json) play too; play_py.sh --replay FILE opens any other.',
                        x, y, w, css('#cfe9ff', 0.6), 12)
        self.show(Screen('replays', 'LOAD REPLAY', None if files else 'No recordings found yet.', items, body))

    def controls(self, back: str) -> None:
        """Settings (volume, voice, bloom, pitch inversion), the live input and the controls reference."""
        a = self.app
        s = a.settings

        def toggle(key: str) -> Callable[[], None]:
            def go() -> None:
                s[key] = not s[key]
                a.apply_settings()
                self._refresh_controls(back)
            return go

        def volume() -> None:
            s['volume'] = round((round(s['volume'] / 0.2) + 1) % 6 * 0.2, 2)
            a.apply_settings()
            self._refresh_controls(back)

        items: list[tuple[str, Callable[[], None]]] = [
            (f"Volume: {round(s['volume'] * 100)}%  (change)", volume),
            (f"Voice warnings & wing radio: {'on' if s['voice'] else 'off'}", toggle('voice')),
            (f"Bloom: {'on' if s['bloom'] else 'off'}", toggle('bloom')),
            (f"Invert stick pitch: {'yes' if s['invertPitch'] else 'no'}", toggle('invertPitch')),
            ('Controller bindings…', lambda: self.bindings(back)),
            ('Back', self.pause if back == 'pause' else self.main)]

        def body(cv: Canvas, x: float, y: float, w: float) -> float:
            inp = a.input
            dim, main = css('#cfe9ff', 0.6), css('#7dffc4')
            h = wrap(cv, inp.status, x, y, w, dim, 12)
            cv.text('LIVE INPUT', x, y + h + 14, css('#79c9ff'), 13)
            y2 = y + h + 30
            d = inp.device
            if d is not None:
                for i, ax in enumerate(d.axes):
                    cx = x + 60 + (i % 3) * (w - 60) / 3
                    yy = y2 + (i // 3) * 18
                    tw = (w - 60) / 3 - 70
                    cv.text(f'A{i}', cx - 30, yy + 6, dim, 11)
                    cv.rect(cx, yy, tw, 12, css('#7dffc4', 0.3))
                    v = max(-1.0, min(1.0, ax.value))
                    cv.fill_rect(cx + tw / 2 + min(0.0, v) * tw / 2, yy + 1, abs(v) * tw / 2, 10, main)
                y2 += ((len(d.axes) + 2) // 3) * 18 + 4
                held = [str(i + 1) for i, b in enumerate(d.buttons) if i < 12 and b.pressed]
                cv.text(f"buttons held: {' '.join(held) or '—'}", x, y2 + 6, dim, 12)
                y2 += 20
            ax = inp.axes
            cv.text(f"→ pitch {ax['pitch']:+.2f}  roll {ax['roll']:+.2f}  yaw {ax['yaw']:+.0f}  look {ax['lookX']:+.2f},{ax['lookY']:+.2f}",
                    x, y2 + 6, main, 12)
            y2 += 30
            cv.text('CONTROLS', x, y2 + 6, css('#79c9ff'), 13)
            y2 += 22
            for act, pad, keys in reference_rows(a):
                cv.text(act, x, y2 + 6, dim, 12)
                cv.text(pad, x + 220, y2 + 6, css('#e8fff5'), 12)
                cv.text(keys, x + 480, y2 + 6, css('#cfe9ff', 0.8), 12)
                y2 += 17
            return y2 - y
        self.show(Screen('controls', 'SETTINGS & CONTROLS', None, items, body, wide=True), self.focus if self.screen and self.screen.name == 'controls' else 0)

    def _refresh_controls(self, back: str) -> None:
        """Redraw the controls screen keeping the focus."""
        f = self.focus
        self.controls(back)
        self.focus = f


    def bindings(self, back: str, focus: int = 0) -> None:
        """Controller bindings: pick a row, then press the button (or move the stick the way asked) to bind it."""
        a = self.app
        inp = a.input
        b = inp.bindings
        items: list[tuple[str, Callable[[], None]]] = []

        def capture(group: str, action: str, label: str, how: str) -> Callable[[], None]:
            def go() -> None:
                f = self.focus
                self.capture_status = f'{label}: {how}…  (Esc to cancel)'

                def done(binding: Any) -> None:
                    self.capture_status = f'{label} → {inp.binding_label(binding)}' if binding else 'No controller connected.'
                    self.bindings(back, f)
                inp.start_capture(group, action, done)
            return go

        for action, label, how in AXIS_ACTIONS:
            items.append((f"{label:<24}{inp.binding_label(b['axes'].get(action))}", capture('axes', action, label, how)))
        for action, label in BUTTON_ACTIONS:
            items.append((f"{label:<24}{inp.binding_label(b['buttons'].get(action))}",
                          capture('buttons', action, label, 'press the button')))
        dz = (b['axes'].get('pitch') or {}).get('deadzone', 0.08)

        def deadzone() -> None:
            nxt = round(dz + 0.04, 2) if dz < 0.19 else 0.04
            for k in ('pitch', 'roll'):
                if b['axes'].get(k):
                    inp.set_binding('axes', k, {**b['axes'][k], 'deadzone': nxt})
            self.capture_status = f'Stick deadzone {round(nxt * 100)}%'
            self.bindings(back, self.focus)

        def clear() -> None:
            i = self.focus_before_clear
            if i < len(AXIS_ACTIONS):
                inp.set_binding('axes', AXIS_ACTIONS[i][0], None)
            elif i < len(AXIS_ACTIONS) + len(BUTTON_ACTIONS):
                inp.set_binding('buttons', BUTTON_ACTIONS[i - len(AXIS_ACTIONS)][0], None)
            self.bindings(back, i)

        def reset() -> None:
            inp.reset_bindings()
            self.capture_status = 'Bindings reset to the defaults for this controller.'
            self.bindings(back, self.focus)

        items += [(f'Stick deadzone: {round(dz * 100)}%  (change)', deadzone), ('Reset to defaults', reset),
                  ('Back', lambda: self._leave_bindings(back))]

        def body(cv: Canvas, x: float, y: float, w: float) -> float:
            dim = css('#cfe9ff', 0.6)
            h = wrap(cv, inp.status, x, y, w, dim, 12)
            if inp.device is None:
                h += wrap(cv, 'No controller connected: plug one in to bind it. The keyboard keys are fixed (see the '
                              'Settings & controls screen).', x, y + h + 8, w, css('#ffc04d'), 13) + 8
                return h
            h += wrap(cv, 'Pick an action, then press the button for it, or move the stick the way asked (that sets '
                          'its direction). Bindings are saved per controller. The keyboard keys are fixed.',
                      x, y + h + 8, w, dim, 12) + 8
            if self.capture_status:
                h += wrap(cv, self.capture_status, x, y + h + 12, w, css('#ffc04d') if inp.capturing else css('#7dffc4'), 15) + 12
            d = inp.device
            ax = inp.axes
            y2 = y + h + 20
            cv.text('LIVE', x, y2, css('#79c9ff'), 12)
            for i, axis in enumerate(d.axes):
                cx = x + (i % 2) * w / 2
                yy = y2 + 16 + (i // 2) * 18
                tw = w / 2 - 70
                cv.text(f'axis {i}', cx, yy + 6, dim, 11)
                cv.rect(cx + 50, yy, tw, 12, css('#7dffc4', 0.3))
                v = max(-1.0, min(1.0, axis.value))
                cv.fill_rect(cx + 50 + tw / 2 + min(0.0, v) * tw / 2, yy + 1, abs(v) * tw / 2, 10, css('#7dffc4'))
            y2 += 16 + ((len(d.axes) + 1) // 2) * 18 + 8
            held = [inp.binding_label({'button': i}, long=False) for i, bt in enumerate(d.buttons) if bt.pressed]
            cv.text(f"held: {', '.join(held) or '—'}", x, y2, dim, 12)
            cv.text(f"→ pitch {ax['pitch']:+.2f}  roll {ax['roll']:+.2f}  look {ax['lookX']:+.2f},{ax['lookY']:+.2f}",
                    x, y2 + 20, css('#7dffc4'), 12)
            cv.text('Delete / Backspace on a row clears it.', x, y2 + 44, dim, 11)
            return y2 + 56 - y
        self.focus_before_clear = 0
        self._clear = clear
        self.show(Screen('bindings', 'CONTROLLER BINDINGS', None, items, body, wide=True, row_h=27), focus)

    def _leave_bindings(self, back: str) -> None:
        """Back to Settings & controls."""
        self.app.input.cancel_capture()
        self.capture_status = ''
        self.controls(back)

def reference_rows(app: Any) -> list[tuple[str, str, str]]:
    """Return (action, controller, keyboard) rows for the controls reference."""
    inp = app.input

    def b(name: str) -> str:
        """The bound control's short name (the Dual Action's printed number when no controller is connected)."""
        if inp.device is None:
            return str(DUAL_ACTION_BUTTONS[name] + 1) if name in DUAL_ACTION_BUTTONS else '—'
        return (inp.label(name, long=False) or '—').replace('button ', '')
    k = lambda name: ' / '.join(x.replace('arrow_', '').upper() if len(x) > 1 else x.upper() for x in KEYBOARD.get(name, []))  # noqa: E731
    return [
        ('Pitch / roll', 'left stick', 'arrows (↑ = nose down), Q / E roll'),
        ('Rudder (yaw)', f"{b('yawLeft')} / {b('yawRight')}", k('yawLeft') + ' / ' + k('yawRight')),
        ('Throttle', f"{b('throttleDown')} / {b('throttleUp')}", f"{k('throttleDown')} / {k('throttleUp')}, X cut"),
        ('Guns / missile', f"{b('fire')} / {b('missile')}", f"SPACE / {k('missile')}"),
        ('Target nearest / cycle', f"{b('targetNearest')} / {b('targetNext')}", f"{k('targetNearest')} / {k('targetNext')}"),
        ('Afterburner', b('boost'), 'SHIFT / TAB'),
        ('Head look', 'right stick', '—'),
        ('Flight assist on/off', b('toggleAssist'), k('toggleAssist')),
        ('Wing orders', ' · '.join(b(x) for x in ('squadAttack', 'squadDefend', 'squadFormUp', 'squadRecall')), 'keys 1–4'),
        ('Tactical map', b('toggleMap'), 'M (F3: scopes)'),
        ('Pause / menu', b('pause'), 'ESC / P'),
        ('Camera · diagnostics', '—', 'F1 · F2'),
    ]
