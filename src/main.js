// Entry point. Exposes window.__game for debugging and automated smoke tests.
import { Game } from './game/Game.js';

const params = new URLSearchParams(location.search);
const errors = [];
window.addEventListener('error', (e) => errors.push(String(e.message || e)));
window.addEventListener('unhandledrejection', (e) => errors.push(String(e.reason)));
window.__errors = errors;

try {
  const game = new Game({
    canvas: document.getElementById('game'),
    hudCanvas: document.getElementById('hud'),
    overlay: document.getElementById('overlay'),
    params,
  });
  window.__game = game;
  game.start();
  if (params.has('difficulty')) game.setDifficulty(params.get('difficulty'));
  if (params.has('autonomy')) game.settings.autonomy = params.get('autonomy');
  if (params.has('comms')) game.settings.comms = params.get('comms');
  if (params.has('autostart')) game.startGame({ scenario: params.has('school') ? 'school' : 'combat', ...(params.has('wing') ? { wing: parseInt(params.get('wing'), 10) } : {}) });
  if (params.has('views')) for (const v of params.get('views').split(',')) { if (v === 'swarm') game.views.scope = 'swarm'; else if (v === 'scope') game.views.scope = 'control'; else game.views[v] = true; }
  // ?presim=N: fast-forward N simulated seconds (debug / screenshots).
  if (params.has('presim') && game.player) {
    const n = Math.round(parseFloat(params.get('presim')) * 60);
    const wiggle = params.has('wiggle') || params.has('replaycheck');
    const ax = game.input.axes, dn = game.input.down;
    for (let i = 0; i < n; i++) {
      if (params.has('screen') && i === 60) game._act('squadDefend'); // wing starts in DEFEND → one press = SCREEN
      if (wiggle) { // scripted, varied pilot input
        ax.pitch = Math.sin(i / 47) * 0.8; ax.roll = Math.sin(i / 83) * 0.6; ax.yaw = Math.cos(i / 61) * 0.3;
        dn.fire = (i % 120) < 50; dn.throttleUp = (i % 400) < 100; dn.missile = i % 600 === 300;
        if (i % 240 === 10) game._act('targetNearest');
        if (i === 400) game._act('squadAttack');
        if (i === 900) game._act('squadFormUp');
        if (i === 1300) game._act('squadDefend');
        if (params.has('screen') && i === 1400) game._act('squadDefend'); // second press → SCREEN
      }
      game.simStep(1 / 60);
    }
    for (const k of Object.keys(dn)) dn[k] = false;
    ax.pitch = ax.roll = ax.yaw = 0;
  }
  // ?untilproposal: keep simulating (max 120 s) until the wing raises a proposal.
  if (params.has('untilproposal') && game.squad) { let k = 0; while (!game.squad.proposal && k++ < 7200) game.simStep(1 / 60); }
  // ?replaycheck: replay what was just simulated and verify the state hash.
  if (params.has('replaycheck') && game.player) {
    game.watchReplay();
    let guard = 0;
    const stopAt = params.has('replayto') ? parseInt(params.get('replayto'), 10) : Infinity;
    if (params.has('cam')) game.camMode = params.get('cam');
    while (game.mode === 'replay' && game.world.tick < stopAt && guard++ < 100000) game._replayFrame(stopAt === Infinity ? 1 : 1 / 60);
    window.__replayVerified = game.replayVerified;
  }
  document.body.dataset.ready = '1';
} catch (err) {
  errors.push(String(err && err.stack || err));
  document.body.dataset.ready = 'error';
  const pre = document.createElement('pre');
  pre.className = 'fatal';
  pre.textContent = `Failed to start: ${err && err.stack || err}`;
  document.body.append(pre);
}

// ?ui=tlx|studybrief|studystart: preview study screens (for screenshots).
if (params.has('ui') && window.__game) {
  const g = window.__game, ui = params.get('ui');
  if (ui === 'studystart') g.menus.showStudyStart();
  else if (ui === 'main') { g.settings.wing = 8; g.menus.showMain(); }
  else {
    g.startStudy('3');
    if (ui === 'tlx') { g.study.recordTrial({ survived: true, kills: 5 }, null); g.menus.showTLX(); }
  }
}

// ?devtest=name: run a scripted gameplay test from tests/devtests.js.
if (params.has('devtest') && window.__game) {
  import('../tests/devtests.js').then((m) => {
    let out;
    try { out = m[params.get('devtest')](window.__game); } catch (e) { out = { error: String(e && e.stack || e) }; }
    const pre = document.createElement('pre'); pre.id = 'devtest'; pre.textContent = JSON.stringify(out); document.body.append(pre);
  });
}

// ?selftest: after a few seconds, write a JSON status report into the DOM
// (read by scripts/smoke.sh via headless Chromium --dump-dom).
if (params.has('selftest')) {
  setTimeout(() => {
    const g = window.__game;
    if (params.has('debrief') && g.player) { g.mode = 'paused'; g.menus.showDebrief(); }
    const report = { errors, replayVerified: window.__replayVerified, mode: g && g.mode, tick: g && g.world.tick, ships: g && g.world.ships.length,
      player: g && g.player ? { pos: g.player.position.toArray().map((v) => +v.toFixed(1)), speed: +g.player.flight.speed.toFixed(1) } : null };
    const pre = document.createElement('pre');
    pre.id = 'selftest';
    pre.textContent = JSON.stringify(report);
    document.body.append(pre);
  }, parseInt(params.get('selftest') || '4000', 10));
}
