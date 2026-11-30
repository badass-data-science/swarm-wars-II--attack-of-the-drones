// DOM overlay menus: main, pause, game over, and the controls/calibration screen.
import { AXIS_ACTIONS, BUTTON_ACTIONS, KEYBOARD, defaultBindings, mappingWarning } from '../input/bindings.js';
import { CONFIG } from '../config.js';
import { analyze, buildDebrief } from './Debrief.js';
import { COMMS_MODES } from '../swarm/Comms.js';
import { AUTONOMY, AUTONOMY_LABEL } from '../swarm/Squad.js';
import { DEFAULT_PROTOCOL, PROTOCOLS, TLX_SCALES, DRONE_VALUE_ITEM, SCREEN_POLICIES } from '../research/Study.js';
import { bindingLabel, rawButtonLabel, controlsRows, padStyle, actionLabel } from '../input/labels.js';
import { TITLE, SUBTITLE, TEASER, STORY, BOOKS } from './story.js';
import { SIM_VERSION } from '../research/version.js';
const DA_EXAMPLE = { id: 'Logitech Dual Action (Vendor: 046d Product: c216)', mapping: 'standard' };
const XBOX_EXAMPLE = { id: 'Xbox controller', mapping: 'standard' };

/** Create a DOM element: attrs may hold class, on<event> handlers, html (innerHTML) or plain attributes. */
const el = (tag, attrs = {}, ...children) => {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k === 'class') e.className = v;
    else if (k.startsWith('on')) e.addEventListener(k.slice(2), v);
    else if (k === 'html') e.innerHTML = v;
    else e.setAttribute(k, v);
  }
  for (const c of children) if (c !== null && c !== undefined) e.append(c);
  return e;
};

// Bindings are named as printed on the connected controller (src/input/labels.js).
const describeAxis = (gp, b) => (b ? `${bindingLabel(gp, b, { axis: true })}${b.invert ? ' (inverted)' : ''}` : '—');
const describeButton = (gp, b) => (b ? bindingLabel(gp, b, { long: true }) : '—');
// Keyboard + mouse column of the controls reference, by action name.
const KEY_HELP = {
  'Pitch / roll': 'Mouse, or arrows (↑ = nose down)', 'Rudder (yaw)': 'A / D, mouse X', Throttle: 'W / S, X = cut',
  'Guns / missile': 'Space or left mouse / F or right mouse', 'Target nearest / cycle': 'R / T',
  Afterburner: 'Hold W at 100%, or Shift', 'Head look': '—', 'Flight assist on/off': 'V',
  'Wing orders': 'keys 1–4 (attack, defend, form up, recall)', 'Tactical map': 'M (F3: control-loop scope)',
  'Pause / menu': 'Esc / P',
};

/**
 * All menu screens, drawn as DOM panels over the game canvas. Each show*() method replaces the panel;
 * `current` names the screen, `buttons` are the focusable menu buttons (stick, D-pad or arrows move the
 * focus; fire or Enter clicks), and `_live` is an optional per-frame refresher (device line, live input).
 */

export class Menus {
  constructor(root, game) {
    this.root = root;
    this.game = game;
    this.current = null;
    this.focus = 0;
    this.buttons = [];
    this._navCooldown = 0;
    this._live = null;
  }

  /** Close the menu overlay. */
  hide() { this.root.innerHTML = ''; this.root.classList.add('hidden'); this.current = null; this.buttons = []; this._live = null; }

  /**
   * Draw a panel: title, optional subtitle, a list of [label, onClick] buttons and an optional extra
   * element (before the buttons if buttonsAfter). Returns the panel element.
   */
  _panel(title, subtitle, items, extra, buttonsAfter = false) {
    this.root.innerHTML = '';
    this.root.classList.remove('hidden');
    const panel = el('div', { class: 'panel' });
    panel.append(el('h1', {}, title));
    if (subtitle) panel.append(el('p', { class: 'sub' }, subtitle));
    const list = el('div', { class: 'menu-buttons' });
    this.buttons = items.map(([label, fn], i) => {
      const b = el('button', { onclick: fn, onmouseenter: () => this._setFocus(i) }, label);
      list.append(b);
      return b;
    });
    if (buttonsAfter) { if (extra) panel.append(extra); panel.append(list); }
    else { panel.append(list); if (extra) panel.append(extra); }
    this.root.append(panel);
    this._setFocus(0);
    return panel;
  }

  /** Move the keyboard/gamepad focus to button i (wrapping around). */
  _setFocus(i) {
    this.focus = (i + this.buttons.length) % this.buttons.length;
    this.buttons.forEach((b, j) => b.classList.toggle('focus', j === this.focus));
  }

  /** Gamepad/keyboard navigation for simple menus. Called every frame. */
  update(dt) {
    const inp = this.game.input;
    if (this._live) this._live();
    // No gamepad/Enter confirm on screens with form input (avoid accidental submits).
    if (!this.buttons.length || ['controls', 'tlx', 'study'].includes(this.current)) return;
    this._navCooldown -= dt;
    const y = inp.axes.pitch; // stick: pitch axis (pull back = +1 = down the list)
    const down = y > 0.6 || inp.keys.has('ArrowDown') || (inp.gamepad && inp.gamepad.buttons[13] && inp.gamepad.buttons[13].pressed);
    const up = y < -0.6 || inp.keys.has('ArrowUp') || (inp.gamepad && inp.gamepad.buttons[12] && inp.gamepad.buttons[12].pressed);
    if (this._navCooldown <= 0 && (up || down)) {
      this._setFocus(this.focus + (down ? 1 : -1));
      this._navCooldown = 0.22;
    }
    if (!up && !down) this._navCooldown = Math.min(this._navCooldown, 0);
    if (inp.justPressed('fire') || inp.keys.has('Enter')) {
      inp.keys.delete('Enter');
      this.buttons[this.focus].click();
    }
  }

  /** Controls reference for the detected controller (or Dual Action + Xbox examples when none is connected). */
  _controlsReference() {
    const gp = this.game.input.gamepad;
    // One column per controller: [heading, [[action, binding label], …]].
    /** @type {[string, string[][]][]} one column per controller: heading, [action, binding label] rows */
    const cols = gp
      ? [[`Your controller (${padStyle(gp) === 'dualAction' ? 'Logitech Dual Action' : this.game.input.profile})`,
        controlsRows(gp, this.game.input.bindings || defaultBindings(gp))]]
      : [['Logitech Dual Action', controlsRows(DA_EXAMPLE, defaultBindings(DA_EXAMPLE))],
        ['Xbox-style gamepad', controlsRows(XBOX_EXAMPLE, defaultBindings(XBOX_EXAMPLE))]];
    const esc = (t) => String(t).replace(/&/g, '&amp;').replace(/</g, '&lt;');
    const rows = cols[0][1]
      .map(([action], r) => `<tr><td>${esc(action)}</td>${cols.map((c) => `<td>${esc(c[1][r][1])}</td>`).join('')}<td>${esc(KEY_HELP[action] || '—')}</td></tr>`)
      .join('');
    return el('details', { class: 'help', html: `<summary>Controls reference</summary>
      ${gp ? '' : '<p>No controller detected yet: press a button on it and reopen this menu to see its own labels.</p>'}
      <table><tr><th></th>${cols.map((c) => `<th>${esc(c[0])}</th>`).join('')}<th>Keyboard + mouse</th></tr>${rows}</table>` });
  }

  /** A line naming the connected controller (with a warning for known broken browser mappings), kept up to date. */
  _deviceLine() {
    const p = el('p', { class: 'device' });
    this._live = () => {
      const gp = this.game.input.gamepad;
      const warn = mappingWarning(gp);
      p.textContent = gp
        ? `Controller: ${gp.id}  —  profile: ${this.game.input.profile}${warn ? `  ⚠ ${warn}` : ''}`
        : 'No controller detected. Plug in a joystick and PRESS A BUTTON on it (browsers hide gamepads until then). Keyboard + mouse work too.';
    };
    this._live();
    return p;
  }

  /** First screen: a real user gesture is required to unlock audio/speech
   *  (browsers do not count gamepad presses as user activation). */
  showSplash() {
    this.current = 'splash';
    const g = this.game;
    const go = () => {
      window.removeEventListener('keydown', go, true);
      window.removeEventListener('pointerdown', go, true);
      g.audio.start();
      if (g.voice.synth) { try { g.voice.synth.speak(new SpeechSynthesisUtterance('')); } catch { /* ignore */ } }
      this.showMain();
    };
    window.addEventListener('keydown', go, true);
    window.addEventListener('pointerdown', go, true);
    this._panel(TITLE.toUpperCase(), SUBTITLE, [], el('div', { class: 'help', html: `
      <p><em>${TEASER}</em></p>
      <p style="font-size:18px;color:#7dffc4">Click or press any key to begin</p>
      <p>(Browsers only enable sound after a mouse click or key press — a gamepad button doesn't count.)</p>
      <p>Then press a button on your joystick so the browser exposes it.</p>` }));
  }

  /** Main menu. The "(change)" items cycle a setting and redraw the menu with the focus kept in place. */
  showMain() {
    this.current = 'main';
    const help = this._controlsReference();
    const version = el('p', { class: 'sub', style: 'font-size:11px;margin-top:10px' }, `Simulation version ${SIM_VERSION.id}`);
    const extra = el('div', {}, this._deviceLine(), help, version);
    const g = this.game;
    const ids = Object.keys(CONFIG.difficulty);
    this._panel(TITLE.toUpperCase(), `${SUBTITLE} — a Secret Lab™ swarm research testbed`, [
      ['Mission briefing (the story so far)', () => this.showStory()],
      ['Flight School (start here)', () => g.startGame({ scenario: 'school' })],
      [`Combat — ${g.difficulty.label}`, () => g.startGame({ scenario: 'combat' })],
      [`Difficulty: ${g.difficulty.label}  (change)`, () => {
        g.setDifficulty(ids[(ids.indexOf(g.difficultyId) + 1) % ids.length]);
        const f = this.focus; this.showMain(); this._setFocus(f);
      }],
      [`Drone wing: ${g.settings.wing ? g.settings.wing + ' drones' : 'Off'}  (change)`, () => {
        const sizes = CONFIG.wingSizes; g.settings.wing = sizes[(sizes.indexOf(g.settings.wing) + 1) % sizes.length]; g.saveSettings();
        const f = this.focus; this.showMain(); this._setFocus(f);
      }],
      ...(g.settings.wing ? [[`Wing autonomy: ${AUTONOMY_LABEL[g.settings.autonomy] || g.settings.autonomy}  (change)`, () => {
        g.settings.autonomy = AUTONOMY[(AUTONOMY.indexOf(g.settings.autonomy) + 1) % AUTONOMY.length]; g.saveSettings();
        const f = this.focus; this.showMain(); this._setFocus(f);
      }], [`Wing comms (C2): ${COMMS_MODES[g.settings.comms].label}  (change)`, () => {
        const ks = Object.keys(COMMS_MODES); g.settings.comms = ks[(ks.indexOf(g.settings.comms) + 1) % ks.length]; g.saveSettings();
        const f = this.focus; this.showMain(); this._setFocus(f);
      }]] : []),
      [`Next mission seed: ${g.nextSeed}  (set…)`, () => {
        const v = window.prompt(
          'Seed for the next mission (a whole number). Later missions continue from it. Leave empty to keep the current one.',
          String(g.nextSeed),
        );
        if (v !== null && v.trim() !== '' && Number.isFinite(Number(v))) g.setNextSeed(Math.floor(Number(v)));
        const f = this.focus; this.showMain(); this._setFocus(f);
      }],
      ['Controls & calibration', () => this.showControls('main')],
      ...(g.lastRecording || g.recording ? [['Watch last replay', () => g.watchReplay(g.lastRecording || g.recording)]] : []),
      ['Load replay file…', () => g.loadReplayFile()],
      ['Research study mode…', () => this.showStudyStart()],
    ], extra);
  }

  /** Fictional backstory (src/ui/story.js). */
  showStory() {
    this.current = 'story';
    const books = el('p', {}, BOOKS.before, el('a', { href: BOOKS.url, target: '_blank', rel: 'noopener' }, el('em', {}, BOOKS.title)), BOOKS.after);
    const body = el('div', { class: 'help story' }, el('p', {}, el('em', {}, TEASER)), ...STORY.map((t) => el('p', {}, t)), books);
    this._panel('MISSION BRIEFING', `${TITLE}: ${SUBTITLE}`, [['Back', () => this.showMain()]], body, true);
  }

  /** "Fly again" needs a normal run to repeat (not a spectated trial or a study trial). */
  _canFlyAgain() { const g = this.game; return !!(g.run && !g.run.spectate && !g.study); }

  /** Pause menu during a run. */
  showPause() {
    this.current = 'pause';
    const sc = this.game.scenario;
    this._panel('PAUSED', null, [
      ['Resume', () => this.game.resume()],
      ...(sc && sc.kind === 'school' ? [['Skip this lesson', () => { sc.skip(); this.game.resume(); }]] : []),
      ['Controls & calibration', () => this.showControls('pause')],
      ['Mission debrief', () => this.showDebrief()],
      ['Watch replay (so far)', () => this.game.watchReplay()],
      ['Export replay', () => this.game.exportReplay()],
      ['Export telemetry (JSON)', () => this.game.telemetry.download()],
      ['Restart (new scenario)', () => this.game.startGame()],
      ...(this._canFlyAgain() ? [['Fly this scenario again (same seed)', () => this.game.flyAgain()]] : []),
      ['Main menu', () => this.game.toMainMenu()],
    ], this._deviceLine());
  }

  /** Debrief of the current run: a line with its seed and setup, then the telemetry debrief (Debrief.js). */
  _debrief() {
    const g = this.game;
    if (!g.player) return null;
    const box = el('div', {});
    const r = g.run;
    if (r && !r.spectate) {
      const parts = [
        `Seed ${r.seed}`,
        r.scenario === 'school' ? 'Flight School' : `combat · ${r.difficulty}`,
        r.wing ? `wing ${r.wing} · ${r.autonomy} · ${r.comms} comms` : 'no wing',
      ];
      const title = 'Simulation version: a seed reproduces a fight only with the same version.';
      box.append(el('p', { class: 'sub', title }, `${parts.join(' · ')} · ${r.simVersion || 'unversioned'}`));
    }
    box.append(buildDebrief(analyze(g.telemetry, g.player.id, g.stats, g.recording || g.replay)));
    return box;
  }

  /** Mission debrief opened from the pause menu. */
  showDebrief() {
    this.current = 'debrief';
    const panel = this._panel('MISSION DEBRIEF', null, [['Back', () => this.showPause()]], this._debrief());
    panel.classList.add('wide');
  }

  // ---------------- Study mode ----------------
  /** Study start: participant ID and protocol choice. */
  showStudyStart() {
    this.current = 'study';
    const g = this.game;
    const id = el('input', { type: 'text', placeholder: 'e.g. 7', style: 'background:#0b141b;color:#cfe9ff;border:1px solid #2a4a5a;padding:6px;width:140px' });
    const sel = el('select', { style: 'background:#0b141b;color:#cfe9ff;border:1px solid #2a4a5a;padding:6px' });
    for (const p of Object.values(PROTOCOLS)) sel.append(el('option', { value: p.name }, p.name));
    const desc = el('p', {}, DEFAULT_PROTOCOL.description);
    sel.addEventListener('change', () => { desc.textContent = PROTOCOLS[sel.value].description; });
    const info = el('div', { class: 'help', html: `
      <p>Each participant flies the protocol's trials in a counterbalanced order (balanced Latin square keyed to the participant number),
      then rates workload on the NASA-TLX. Scenarios use fixed seeds, so every participant faces the same engagements.
      All data, including a full deterministic replay of each trial, is kept in this browser and exported as one JSON file at the end.</p>
      <p>Recommended: complete Flight School first.</p>` });
    const err = el('p', { class: 'capture' }, '');
    this._panel('RESEARCH STUDY', 'Human–swarm interaction protocol', [
      ['Begin', () => {
        const v = id.value.trim();
        if (!v) { err.textContent = 'Enter a participant ID.'; return; }
        g.startStudy(v, PROTOCOLS[sel.value]);
      }],
      ['Back', () => this.showMain()],
    ], el('div', {}, el('label', {}, 'Participant ID ', id), ' ', el('label', {}, 'Protocol ', sel), err, desc, info));
    setTimeout(() => id.focus(), 50);
  }

  /** Briefing before each study trial: what the wing's autonomy level means (or the policy choice). */
  showStudyBrief() {
    this.current = 'studyBrief';
    const g = this.game, st = g.study;
    if (st.done) { this.showStudyDone(); return; }
    const c = st.current;
    const autoText = {
      adaptive: 'Your wing is ADAPTIVE: it chooses its own orders. Any order you give takes priority for 20 seconds.',
      veto: 'Your wing is in VETO mode: it announces orders and carries them out after 5 seconds unless you give any order.',
      consent: 'Your wing is in CONSENT mode: it requests orders; press the matching D-pad direction to approve. Requests expire after 10 seconds.',
      manual: 'Your wing is MANUAL: it does only what you order (D-pad / keys 1–4).',
    }[c.autonomy];
    if (st.protocol.choosePolicy) { this._policyBrief(st, autoText); return; }
    this._panel(`TRIAL ${st.index + 1} OF ${st.order.length}`, `Participant ${st.participant}`, [
      ['Start trial', () => g.startStudyTrial()],
      ['Abort study (keeps data)', () => { st.download(); g.toMainMenu(); }],
    ], el('div', {
      class: 'help',
      html: `<p>${autoText}</p><p>Survive and destroy as many enemies as you can in ${st.protocol.trialSeconds} seconds. Radio conditions may vary between trials.</p>`,
    }));
  }

  /** Revealed value-of-drones protocol: intel on the attack, then the operator picks a screen policy (that starts the trial). */
  _policyBrief(st, autoText) {
    const g = this.game, c = st.current, show = st.protocol.showExpected && c.expected;
    // Policy-switching variant: name the control (the C key, or the bound controller button).
    const key = st.protocol.policySwitch ? actionLabel(g.input, 'cyclePolicy', { long: true }) : null;
    const bound = key && key !== '—';
    const how = bound ? `${key} (or the C key)` : 'the C key (on a controller, bind "Next screen policy" in Controls & calibration)';
    const switchHelp = st.protocol.policySwitch ? `<p>During the trial you can switch to the next screen policy with ${how}.</p>` : '';
    const pol = Object.fromEntries(SCREEN_POLICIES.map((p) => [p.id, p]));
    const rows = st.policyOrder
      .map((id) => `<tr><td><b>${pol[id].label}</b><div class="sub">${pol[id].hint}</div></td>${show ? `<td>${c.expected[id][0]}</td><td>${c.expected[id][1]}</td>` : ''}</tr>`)
      .join('');
    const html = `<p><b>Intel:</b> ${c.intel}</p><p>${autoText}</p>
      <p>Choose how the wing screens you against the swarm.${show ? ' Expected results for this attack (averages from many simulated engagements):' : ''}</p>
      <table><tr><th>Screen</th>${show ? '<th>damage to you (of 200)</th><th>drones lost</th>' : ''}</tr>${rows}</table>
      <p>The trial ends when the attack is cleared, after at most ${st.protocol.trialSeconds} seconds.</p>${switchHelp}`;
    this._panel(`TRIAL ${st.index + 1} OF ${st.order.length}`, `Participant ${st.participant}`, [
      ...st.policyOrder.map((id) => [pol[id].label, () => { st.choosePolicy(id); g.startStudyTrial(); }]),
      ['Abort study (keeps data)', () => { st.download(); g.toMainMenu(); }],
    ], el('div', { class: 'help', html }));
  }

  /** NASA-TLX workload ratings after a study trial, plus the optional stated value of a drone (λ). */
  showTLX() {
    this.current = 'tlx';
    const g = this.game, st = g.study;
    const vals = {};
    const box = el('div', { class: 'tlx' });
    for (const sc of TLX_SCALES) {
      vals[sc.id] = 50;
      const out = el('span', { class: 'lbl' }, '50');
      const r = el('input', { type: 'range', min: '0', max: '100', step: '5', value: '50' });
      r.addEventListener('input', () => { vals[sc.id] = parseInt(r.value, 10); out.textContent = r.value; });
      // The performance scale runs from "perfect" to "failure"; the others from "low" to "high".
      const lo = sc.id === 'performance' ? 'perfect' : 'low', hi = sc.id === 'performance' ? 'failure' : 'high';
      box.append(el('div', { class: 'tlx-row' },
        el('div', {}, el('b', {}, sc.label), el('div', { class: 'sub' }, sc.hint)),
        el('div', {}, el('span', { class: 'lbl' }, lo), r, el('span', { class: 'lbl' }, hi), out)));
    }
    // Stated value of a drone (λ). Recorded only if the participant moves the slider (no default answer).
    let droneValue = null;
    { const D = DRONE_VALUE_ITEM, out = el('span', { class: 'lbl' }, '—');
      const r = el('input', { type: 'range', min: String(D.min), max: String(D.max), step: String(D.step), value: String((D.min + D.max) / 2) });
      r.addEventListener('input', () => { droneValue = parseInt(r.value, 10); out.textContent = `${r.value} pts`; });
      box.append(el('div', { class: 'tlx-row' },
        el('div', {}, el('b', {}, D.label), el('div', { class: 'sub' }, D.hint)),
        el('div', {}, el('span', { class: 'lbl' }, `${D.min}`), r, el('span', { class: 'lbl' }, `${D.max}`), out))); }
    const comment = el('textarea', {
      rows: '2', placeholder: 'Optional comments', style: 'width:100%;background:#0b141b;color:#cfe9ff;border:1px solid #2a4a5a',
    });
    box.append(comment);
    const r = st.trials[st.trials.length - 1].result;
    const subtitle = `Trial ${st.index + 1} complete — ${r.survived ? 'survived' : 'destroyed'}, ${r.kills} kills. Rate the trial you just flew.`;
    this._panel('WORKLOAD (NASA-TLX)', subtitle, [
      ['Submit ratings', () => { st.recordTLX({ ...vals }, comment.value, droneValue); this.showStudyBrief(); }],
    ], box, true).classList.add('wide');
  }

  /** End of the study: a summary table of the trials; the study data are downloaded automatically. */
  showStudyDone() {
    this.current = 'studyDone';
    const g = this.game, st = g.study;
    const rows = st.trials
      .map((t) => `<tr><td>${t.index + 1}</td><td>${t.condition.id}</td><td>${t.result.survived ? 'yes' : 'no'}</td><td>${t.result.kills}</td><td>${t.result.commandsPerMin}</td><td>${t.tlx ? t.tlx.raw.toFixed(0) : '—'}</td></tr>`)
      .join('');
    this._panel('STUDY COMPLETE', `Thank you, participant ${st.participant}.`, [
      ['Download study data (JSON)', () => st.download()],
      ['Main menu', () => g.toMainMenu()],
    ], el('div', {
      class: 'help',
      html: `<table><tr><th>#</th><th>condition</th><th>survived</th><th>kills</th><th>cmds/min</th><th>Raw TLX</th></tr>${rows}</table>`,
    }));
    st.download();
  }

  /** Menu while spectating a Swarm Lab trial in 3D (paused or finished). */
  showSpectateMenu(ended = false) {
    this.current = 'spectate';
    const g = this.game, o = g.spectate;
    this._panel(ended ? 'TRIAL FINISHED' : 'TRIAL PAUSED', `Outcome: ${o ? o.outcome : '—'}`, [
      ...(ended ? [] : [['Resume', () => { this.hide(); g.mode = 'spectate'; }]]),
      ['Mission debrief', () => {
        const d = this._debrief();
        this._panel('TRIAL DEBRIEF', null, [['Back', () => this.showSpectateMenu(ended)]], d).classList.add('wide');
      }],
      ['Main menu', () => g.toMainMenu()],
    ]);
  }

  /** Menu while watching a replay; the subtitle reports the determinism check once the replay has ended. */
  showReplayMenu(ended = false) {
    this.current = 'replay';
    const g = this.game;
    const v = g.replayVerified === true ? 'Determinism verified: state hash matches the original run.'
      : g.replayVerified === false ? 'Warning: replay diverged from the original run.'
        : '';
    this._panel(ended ? 'REPLAY ENDED' : 'REPLAY PAUSED', v, [
      ...(ended ? [] : [['Resume', () => g.resume()]]),
      ...(!ended && g.player && g.player.alive ? [['Take control from here (counterfactual branch)', () => g.branchFromReplay()]] : []),
      ['Restart replay', () => g.startGame({ replay: g.replay })],
      ['Export replay', () => g.exportReplay(g.replay)],
      ['Main menu', () => g.toMainMenu()],
    ]);
  }

  /** Game over: score line and debrief. */
  showGameOver(stats) {
    this.current = 'over';
    const score = el('p', { class: 'sub' }, `Score ${stats.score} — Wave ${stats.wave} — Kills ${stats.kills} — Accuracy ${stats.accuracy}%`);
    const p = el('div', {}, score, this._debrief());
    const panel = this._panel('FIGHTER DESTROYED', null, [
      ['Relaunch (new scenario)', () => this.game.startGame()],
      ...(this._canFlyAgain() ? [['Fly this scenario again (same seed)', () => this.game.flyAgain()]] : []),
      ['Watch replay', () => this.game.watchReplay()],
      ['Export replay', () => this.game.exportReplay()],
      ['Export telemetry (JSON)', () => this.game.telemetry.download()],
      ['Main menu', () => this.game.toMainMenu()],
    ], p);
    panel.classList.add('wide');
  }

  /**
   * Controls & calibration: live input display, the bindings table (bind / invert / deadzone / clear per
   * action), and general settings. back: 'pause' or 'main', the screen to return to.
   */
  showControls(back) {
    this.current = 'controls';
    this.buttons = [];
    this.root.innerHTML = '';
    this.root.classList.remove('hidden');
    const game = this.game, inp = game.input;
    const panel = el('div', { class: 'panel wide' });
    panel.append(el('h1', {}, 'CONTROLS & CALIBRATION'));
    panel.append(this._deviceLine());

    const liveAxes = el('div', { class: 'live-axes' });
    const liveButtons = el('div', { class: 'live-buttons' });
    const liveOut = el('div', { class: 'live-out' });
    panel.append(el('h2', {}, 'Live input'), liveAxes, liveButtons, liveOut);

    const table = el('table', { class: 'bindings' });
    const status = el('p', { class: 'capture' }, '');
    const rebuild = () => {
      table.innerHTML = '';
      const b = inp.bindings;
      table.append(el('tr', {}, el('th', {}, 'Action'), el('th', {}, 'Controller'), el('th', {}, ''), el('th', {}, 'Keyboard')));
      for (const a of AXIS_ACTIONS) {
        const bind = b ? b.axes[a.id] : null;
        const row = el('tr', {}, el('td', {}, a.label), el('td', {}, describeAxis(inp.gamepad, bind)));
        const tools = el('td', {});
        if (b) {
          tools.append(el('button', { class: 'small', onclick: () => capture('axes', a.id) }, 'Bind'));
          if (bind) {
            tools.append(el('button', { class: 'small', onclick: () => { bind.invert = !bind.invert; inp.persistBindings(); rebuild(); } }, 'Invert'));
            if (!a.throttle) {
              const dz = el('input', { type: 'range', min: '0', max: '0.4', step: '0.01', value: String(bind.deadzone ?? 0.06), title: 'Deadzone' });
              dz.addEventListener('input', () => { bind.deadzone = parseFloat(dz.value); inp.persistBindings(); });
              tools.append(el('span', { class: 'lbl' }, 'dz'), dz);
            }
            tools.append(el('button', { class: 'small', onclick: () => { inp.setBinding('axes', a.id, null); rebuild(); } }, 'Clear'));
          }
        }
        row.append(tools, el('td', {}, ''));
        table.append(row);
      }
      for (const a of BUTTON_ACTIONS) {
        const bind = b ? b.buttons[a.id] : null;
        const row = el('tr', { class: a.future ? 'future' : '' },
          el('td', {}, a.label + (a.future ? ' (reserved)' : '')), el('td', {}, describeButton(inp.gamepad, bind)));
        const tools = el('td', {});
        if (b) {
          tools.append(el('button', { class: 'small', onclick: () => capture('buttons', a.id) }, 'Bind'));
          if (bind) tools.append(el('button', { class: 'small', onclick: () => { inp.setBinding('buttons', a.id, null); rebuild(); } }, 'Clear'));
        }
        row.append(tools, el('td', {}, (KEYBOARD[a.id] || []).map((k) => k.replace('Key', '').replace('Digit', '')).join(', ')));
        table.append(row);
      }
    };
    // Wait for the next axis movement or button press and bind it to action `id`.
    const capture = (group, id) => {
      status.textContent = group === 'axes' ? `Move the axis for "${id}" fully… (Esc to cancel)` : `Press the button for "${id}"… (Esc to cancel)`;
      inp.startCapture(group === 'axes' ? 'axis' : 'button', (binding) => {
        status.textContent = binding ? 'Bound.' : 'No controller connected.';
        if (binding) inp.setBinding(group, id, binding);
        rebuild();
      });
    };
    const escHandler = (e) => { if (e.code === 'Escape' && inp._capture) { inp.cancelCapture(); status.textContent = 'Cancelled.'; e.stopPropagation(); } };
    window.addEventListener('keydown', escHandler, true);

    // General settings
    const s = inp.settings;
    const settings = el('div', { class: 'settings' });
    const sens = el('input', { type: 'range', min: '0.2', max: '3', step: '0.1', value: String(s.mouseSensitivity) });
    sens.addEventListener('input', () => { s.mouseSensitivity = parseFloat(sens.value); inp.saveSettings(); });
    const inv = el('input', { type: 'checkbox' }); inv.checked = s.invertMousePitch;
    inv.addEventListener('change', () => { s.invertMousePitch = inv.checked; inp.saveSettings(); });
    const mouseOn = el('input', { type: 'checkbox' }); mouseOn.checked = s.mouseEnabled;
    mouseOn.addEventListener('change', () => { s.mouseEnabled = mouseOn.checked; inp.saveSettings(); });
    const bloom = el('input', { type: 'checkbox' }); bloom.checked = game.settings.bloom;
    bloom.addEventListener('change', () => { game.settings.bloom = bloom.checked; game.saveSettings(); });
    const voice = el('input', { type: 'checkbox' }); voice.checked = game.settings.voice;
    voice.addEventListener('change', () => {
      game.settings.voice = voice.checked; game.voice.enabled = voice.checked; game.saveSettings();
      if (voice.checked) game.voice.say('Voice warnings on.', { cooldown: 0 });
    });
    const vol = el('input', { type: 'range', min: '0', max: '1', step: '0.05', value: String(game.settings.volume) });
    vol.addEventListener('input', () => { game.settings.volume = parseFloat(vol.value); game.audio.setVolume(game.settings.volume); game.saveSettings(); });
    settings.append(
      el('label', {}, 'Mouse flight ', mouseOn), el('label', {}, 'Mouse sensitivity ', sens),
      el('label', {}, 'Invert mouse pitch ', inv), el('label', {}, 'Bloom ', bloom), el('label', {}, 'Volume ', vol),
      el('label', {}, 'Voice warnings & wing radio ', voice),
    );

    panel.append(el('h2', {}, 'Bindings'), status, table, el('h2', {}, 'Settings'), settings);
    const footer = el('div', { class: 'menu-buttons row' });
    footer.append(
      el('button', { onclick: () => {
        inp.resetBindings(); rebuild();
        status.textContent = 'Bindings reset to defaults for this controller.';
      } }, 'Reset to defaults'),
      el('button', { onclick: () => {
        window.removeEventListener('keydown', escHandler, true);
        inp.cancelCapture();
        back === 'pause' ? this.showPause() : this.showMain();
      } }, 'Back'),
    );
    panel.append(footer);
    this.root.append(panel);

    // Per frame: refresh the device line, rebuild the table when the controller changes, draw live input.
    let lastFor = undefined;
    const deviceLive = this._live;
    this._live = () => {
      deviceLive();
      const gp = inp.gamepad;
      if (gp && gp.id !== lastFor || (!gp && lastFor !== null)) { lastFor = gp ? gp.id : null; rebuild(); }
      if (!gp) { liveAxes.textContent = '—'; liveButtons.textContent = ''; }
      else {
        // Each axis as a bar growing from the centre of its track.
        liveAxes.innerHTML = gp.axes
          .map((v, i) => `<div class="axis"><span>A${i}</span><div class="track"><div class="fill" style="left:${50 + Math.min(0, v) * 50}%;width:${Math.abs(v) * 50}%"></div></div><span>${v.toFixed(2)}</span></div>`)
          .join('');
        liveButtons.innerHTML = gp.buttons
          .map((b, i) => `<span class="btn ${b.pressed ? 'on' : ''}" title="browser index ${i}">${rawButtonLabel(gp, i).replace(/^button /, '')}</span>`)
          .join('');
      }
      const a = inp.axes;
      const active = BUTTON_ACTIONS.filter((x) => inp.down[x.id]).map((x) => x.id).join(' ') || 'none';
      const thr = a.throttle === null ? '—' : a.throttle.toFixed(2);
      liveOut.textContent = `→ pitch ${a.pitch.toFixed(2)}  roll ${a.roll.toFixed(2)}  yaw ${a.yaw.toFixed(2)}  throttle ${thr}  look ${a.lookX.toFixed(2)},${a.lookY.toFixed(2)}   active: ${active}`;
    };
    rebuild();
  }
}
