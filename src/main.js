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
  if (params.has('views')) for (const v of params.get('views').split(',')) game.views[v] = true;
  // ?presim=N: fast-forward N simulated seconds (debug / screenshots).
  if (params.has('presim') && game.player) {
    const n = Math.round(parseFloat(params.get('presim')) * 60);
    for (let i = 0; i < n; i++) game.simStep(1 / 60);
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

// ?selftest: after a few seconds, write a JSON status report into the DOM
// (read by scripts/smoke.sh via headless Chromium --dump-dom).
if (params.has('selftest')) {
  setTimeout(() => {
    const g = window.__game;
    if (params.has('debrief') && g.player) { g.mode = 'paused'; g.menus.showDebrief(); }
    const report = { errors, mode: g && g.mode, tick: g && g.world.tick, ships: g && g.world.ships.length,
      player: g && g.player ? { pos: g.player.position.toArray().map((v) => +v.toFixed(1)), speed: +g.player.flight.speed.toFixed(1) } : null };
    const pre = document.createElement('pre');
    pre.id = 'selftest';
    pre.textContent = JSON.stringify(report);
    document.body.append(pre);
  }, parseInt(params.get('selftest') || '4000', 10));
}
