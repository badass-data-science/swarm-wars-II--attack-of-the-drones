// Entry point. Exposes window.__game for debugging and automated smoke tests.
import { Game } from './game/Game.js';
import { SWEEPABLE } from './research/Experiment.js';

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
  // ?spectate&drones=12&order=screen&raiders=2&locusts=32&seed=1001: watch a Swarm Lab trial in 3D.
  if (params.has('spectate')) {
    const num = (k, d) => (params.has(k) ? parseFloat(params.get(k)) : d);
    const sp = { seed: num('seed', 1001), drones: num('drones', 8), order: params.get('order') || 'defend', comms: params.get('comms') || 'ideal',
      raiders: num('raiders', 2), locusts: num('locusts', 16), raiderSkill: num('rskill', 0.6), leaderSkill: num('lskill', 0.6), maxTime: num('maxTime', 180) };
    if (params.has('flak')) sp.flak = params.get('flak') !== '0';
    if (params.has('opLatency')) sp.opLatency = num('opLatency', 2.5);
    if (params.has('screenRange')) sp.screenRange = num('screenRange', 500);
    if (params.has('screenSpacing')) sp.screenSpacing = num('screenSpacing', 34);
    if (params.has('screenHold')) sp.screenHold = num('screenHold', 220);
    if (params.has('screenContractAfter')) sp.screenContractAfter = num('screenContractAfter', 8);
    if (params.has('opAccept')) sp.opAccept = num('opAccept', 0.8);
    // Any Swarm Lab parameter in the URL (e.g. from a ▶ watch link) applies too, as in the lab.
    for (const [k, def] of Object.entries(SWEEPABLE)) if (params.has(k) && Number.isFinite(parseFloat(params.get(k)))) def.apply(sp, parseFloat(params.get(k)));
    game.startSpectate(sp);
  }
  if (params.has('difficulty')) game.setDifficulty(params.get('difficulty'));
  if (params.has('autonomy')) game.settings.autonomy = params.get('autonomy');
  if (params.has('comms')) game.settings.comms = params.get('comms');
  if (params.has('autostart') && !params.has('spectate'))
    game.startGame({ scenario: params.has('school') ? 'school' : 'combat', ...(params.has('wing') ? { wing: parseInt(params.get('wing'), 10) } : {}) });
  // ?views=map,scope|swarm: open the systems views (scope / swarm select the scope's mode). Unknown names are ignored.
  if (params.has('views')) for (const v of params.get('views').split(',')) {
    if (v === 'swarm') game.views.scope = 'swarm';
    else if (v === 'scope') game.views.scope = 'control';
    else if (v === 'map') game.views.map = true;
  }
  // ?presim=N: fast-forward N simulated seconds (debug / screenshots).
  // ?presim=s while spectating: fast-forward s seconds of the trial before the first frame.
  if (params.has('presim') && game.spectate) {
    const n = Math.round(parseFloat(params.get('presim')) * 60);
    for (let i = 0; i < n && !game.spectate.done; i++) {
      game.spectate.step(1);
      if (i % 10 === 0) game._sampleSwarm();
    }
  }
  else if (params.has('presim') && game.player) {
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
    // Only the module's own exported test functions can be run.
    const name = params.get('devtest');
    /** @type {Map<string, (game: any) => any>} */
    const tests = new Map(Object.entries(m).filter(([, v]) => typeof v === 'function'));
    Promise.resolve()
      .then(() => {
        const fn = tests.get(name);
        if (typeof fn !== 'function') throw new Error(`unknown devtest "${name}"`);
        return fn(window.__game);
      })
      .catch((e) => ({ error: String(e && e.stack || e) }))
      .then((out) => {
        const pre = document.createElement('pre'); pre.id = 'devtest'; pre.textContent = JSON.stringify(out); document.body.append(pre);
      });
  });
}

// ?counterfactuals=bundle.json: re-simulate every trial of a study bundle in .smoke/cf/ open-loop
// (unchanged, wing orders removed, every order held 5 s) and write the results into the DOM
// (scripts/counterfactuals.sh copies the bundles there; analysis/human_trust.py reads the output).
// Only a plain file name in .smoke/cf/ is accepted (a leading ".smoke/cf/" is allowed).
if (params.has('counterfactuals') && window.__game) {
  const file = params.get('counterfactuals').replace(/^\.smoke\/cf\//, '');
  (/^[\w.-]+\.json$/.test(file) && !file.startsWith('.') ? fetch(`.smoke/cf/${file}`) : Promise.reject(new Error('bundle must be a .json file name in .smoke/cf/')))
    .then((r) => r.json()).then((b) => {
    const g = window.__game;
    const rows = b.trials.filter((t) => t.replay).map((t) => {
      const run = (o) => {
        const r = g.counterfactualReplay(t.replay, o);
        return { damage: r.damageTaken, dronesLost: r.dronesLost, survived: r.survived, verified: r.verified };
      };
      return { participant: b.participant, protocol: b.protocol.name, index: t.index, condition: t.condition.id, autonomy: t.condition.autonomy,
        commands: t.replay.actions.filter((a) => a.type.startsWith('squad')).length,
        factual: { damage: t.result.damageTaken, dronesLost: t.result.dronesLost, survived: t.result.survived },
        same: run({}), drop: run({ dropSquad: true }), hold5: run({ hold: 5 }) };
    });
    const pre = document.createElement('pre'); pre.id = 'counterfactuals'; pre.textContent = JSON.stringify(rows); document.body.append(pre);
  }).catch((e) => {
    const pre = document.createElement('pre');
    pre.id = 'counterfactuals'; pre.textContent = JSON.stringify({ error: String(e) });
    document.body.append(pre);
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
