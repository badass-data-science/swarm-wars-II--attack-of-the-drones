// Scripted gameplay tests run inside the real game (?devtest=name).
// The "autopilot student" flies Flight School through the actual input layer
// (InputManager axes/buttons + Game._act), steering with the AI steering law.
import * as THREE from 'three';
import { steerToward } from '../src/ai/steering.js';
import { FighterAI } from '../src/ai/FighterAI.js';
import { leadPoint } from '../src/combat/ballistics.js';
import { emptyControls } from '../src/entities/Ship.js';
import { PROTOCOLS, SCREEN_POLICIES } from '../src/research/Study.js';
import { stateHash } from '../src/research/Replay.js';

const _a = new THREE.Vector3(), _b = new THREE.Vector3(), _c = new THREE.Vector3();

export function school(game, { maxPerLesson = 120, log = null } = {}) {
  game.startGame({ scenario: 'school' });
  const sc = game.scenario, inp = game.input, ax = inp.axes, dn = inp.down;
  const res = [];
  const c = emptyControls();
  const steer = (pt, gain = 2.2) => { steerToward(game.player, pt, c, gain); ax.pitch = c.pitch; ax.yaw = c.yaw; ax.roll = c.roll; };
  const clear = () => { ax.pitch = ax.yaw = ax.roll = 0; for (const k of Object.keys(dn)) dn[k] = false; };
  while (sc.lesson) {
    const idx = sc.lessonIndex, title = sc.lesson.title;
    let t = 0, phase = 0, done = false;
    const data = {};
    while (t < maxPerLesson && sc.lessonIndex === idx) {
      clear();
      const p = game.player;
      // prev-state for justPressed semantics isn't used by sim; actions go through _act.
      switch (title) {
        case 'Throttle': if (p.controls.throttle < 0.85 && !data.hi) dn.throttleUp = true; else { data.hi = true; dn.throttleDown = true; } break;
        case 'Pitch': ax.pitch = sc.data.up < Math.PI / 2 ? 1 : -1; break;
        case 'Roll': ax.roll = 1; break;
        case 'Rudder (yaw)': ax.yaw = (sc.data.l || 0) < 0.6 ? -1 : 1; break;
        case 'Gates':   // fly through each gate at about half throttle
          if (sc.data.waypoint) steer(sc.data.waypoint, 2.5);
          dn.throttleDown = p.controls.throttle > 0.5; dn.throttleUp = p.controls.throttle < 0.45;
          break;
        case 'Flight assist':
          if (phase === 0) { game._act('toggleAssist'); phase = 1; dn.throttleUp = true; }
          else if (phase === 1) { ax.pitch = 1; dn.throttleUp = true; if ((sc.data.maxSlip || 0) >= 0.55) { game._act('toggleAssist'); phase = 2; } }
          break;
        case 'Guns': {
          if (!game.targeting.target) game._act('targetNearest');
          const tg = game.targeting.target;
          if (tg) {
            const lp = leadPoint(_a, p.position, p.velocity, tg.position, tg.velocity, 750, _b, _c) || _a.copy(tg.position);
            steer(lp, 3);
            dn.fire = p.forward(_b).angleTo(_c.copy(lp).sub(p.position).normalize()) < 0.05;
            const d = p.position.distanceTo(tg.position);
            dn.throttleDown = d < 350 && p.controls.throttle > 0.2; dn.throttleUp = d > 600 && p.controls.throttle < 0.6;
          }
          break;
        }
        case 'Missiles': {
          const tg = sc.data.target;
          if (tg && tg.alive) {
            steer(tg.position, 3);
            if (game.targeting.target !== tg) {
              game.targeting.setTarget(tg);
              if (log) log.targets.push([game.world.tick, tg.id - game.player.id]);
            }
            dn.missile = game.targeting.locked;
          }
          dn.throttleDown = p.controls.throttle > 0.4;
          break;
        }
        case 'Commanding your drone wing': {
          const st = sc.data.step;
          if (st === 0 && !data.m) { game._act('toggleMap'); data.m = 1; }
          if (st === 1 && !data.f1) { game._act('squadFormUp'); data.f1 = 1; }
          if (st === 2 && !data.f2) { game._act('squadFormUp'); data.f2 = 1; }
          if (st === 3) {
            if (game.targeting.target !== sc.data.target) game._act('targetNearest');
            if (!data.at && game.targeting.target === sc.data.target) { game._act('squadAttack'); data.at = 1; }
          }
          if (st === 4 && !data.rc) { game._act('squadRecall'); data.rc = 1; }
          break;
        }
        case 'G-force':
          if (!data.peak) { dn.throttleUp = true; if (p.controls.throttle > 0.95) ax.pitch = 1; if (p.pilot.strain > 0.5) data.peak = 1; }
          break;
      }
      if (log) {
        logInput(game, log);
        // the lesson panel (title, instructions, progress, waypoint) every 0.5 s, for the Python port's text
        if (game.world.tick % 30 === 0) (log.hud ??= []).push([game.world.tick, sc.hudInfo()]);
      }
      game.simStep(1 / 60);
      t += 1 / 60;
      if (sc.doneTimer >= 0 && !done) { done = true; res.push({ lesson: title, ok: true, t: +t.toFixed(1) }); }
    }
    if (!done) { res.push({ lesson: title, ok: false, t: +t.toFixed(1), progress: +sc.progress.toFixed(2), strainMax: game.player.pilot.strain }); sc.skip(); }
  }
  clear();
  return res;
}

/** Full study session: 4 trials to time limit, TLX each, then verify a stored replay. */
export function study(game, protocolName) {
  game.startStudy('7', protocolName ? PROTOCOLS[protocolName] : undefined);
  const st = game.study;
  st.download = () => {}; // no file dialogs in tests
  const out = { order: st.order.map((i) => st.protocol.conditions[i].id), trials: [] };
  let guard = 0;
  while (!st.done && guard++ < 10) {
    game.startStudyTrial();
    let n = 0;
    while (game.mode === 'playing' && n++ < 200 * 60) game.simStep(1 / 60);
    if (game.mode === 'dead') { game._deadTimer = 0; game.frame(performance.now()); }
    const t = st.trials[st.trials.length - 1];
    out.trials.push({
      cond: t.condition.id, seed: t.seed, reason: t.result.reason, time: t.result.time,
      kills: t.result.kills, auto: t.result.autoDecisions, ticks: t.replay.controls.length,
    });
    st.recordTLX({ mental: 60, physical: 20, temporal: 50, performance: 30, effort: 55, frustration: 25 }, 'test', 15);
  }
  const b = st.bundle();
  out.bundleTrials = b.trials.length;
  out.allTLX = b.trials.every((t) => t.tlx && Math.abs(t.tlx.raw - 40) < 1e-9);
  out.allDroneValue = b.trials.every((t) => t.droneValue === 15);
  out.bundleBytes = JSON.stringify(b).length;
  // Re-simulate trial 2 from the bundle and check determinism.
  const rec = JSON.parse(JSON.stringify(b.trials[1].replay));
  game.study = null;
  game.startGame({ replay: rec });
  let g2 = 0;
  while (game.mode === 'replay' && g2++ < 100000) game._replayFrame(1);
  out.replayVerified = game.replayVerified;
  return out;
}

/** Record → replay to tick 900 → branch with different input → replay the branch → verify. */
export function branch(game) {
  game.settings.wing = 4;
  game.startGame({ scenario: 'combat' });
  const ax = game.input.axes, dn = game.input.down;
  for (let i = 0; i < 1500; i++) {   // 25 s of scripted stick input and fire, with one wing order
    ax.pitch = Math.sin(i / 40) * 0.7; ax.roll = Math.cos(i / 70) * 0.5; dn.fire = i % 90 < 40;
    if (i === 300) game._act('squadAttack');
    game.simStep(1 / 60);
  }
  game.watchReplay();
  while (game.world.tick < 900) game._replayFrame(1 / 60);
  const before = game.player.position.clone();
  const ok = game.branchFromReplay();
  for (let i = 0; i < 800; i++) { ax.pitch = -0.6; ax.roll = 0.3; dn.fire = false; if (i === 100) game._act('squadRecall'); game.simStep(1 / 60); }
  ax.pitch = ax.roll = 0;
  const branchEnd = game.player.position.clone();
  const rec = game.recording;
  game.watchReplay(rec);
  let g = 0;
  while (game.mode === 'replay' && g++ < 100000) game._replayFrame(1);
  return { branched: ok, branchTick: rec.header.branchTick, ticks: rec.controls.length, actions: rec.actions.map((a) => `${a.tick}:${a.type}`),
    divergedFromOriginal: before.distanceTo(branchEnd) > 1, replayVerified: game.replayVerified };
}

/**
 * Seeds and "fly again": the same seed + settings must give the same fight.
 * Fly a run with scripted inputs, then fly it again with the same inputs via
 * flyAgain(); the state hashes must match. Also checks the telemetry metadata
 * carries the seed and that everything is stamped with the simulation version.
 */
export function seedRepeat(game) {
  game.settings.wing = 4;
  game.setNextSeed(424242);
  const fly = () => {
    const ax = game.input.axes, dn = game.input.down;
    for (let i = 0; i < 1200; i++) {   // 20 s of scripted stick input and fire, with one wing order
      ax.pitch = Math.sin(i / 50) * 0.6; ax.roll = Math.cos(i / 80) * 0.4; dn.fire = i % 70 < 30;
      if (i === 200) game._act('squadAttack');
      game.simStep(1 / 60);
    }
    ax.pitch = ax.roll = 0; dn.fire = false;
    return stateHash(game.world);
  };
  game.startGame({ scenario: 'combat' });
  const first = { ...game.run }, meta = { ...game.telemetry.meta };
  const h1 = fly();
  game.flyAgain();
  const second = { ...game.run };
  const h2 = fly();
  game.startGame({ scenario: 'combat' }); // a fresh mission continues from the chosen seed
  const third = game.run.seed;
  return {
    firstSeed: first.seed, secondSeed: second.seed, nextSeed: third,
    sameHash: h1 === h2, sameSettings: ['difficulty', 'wing', 'autonomy', 'comms'].every((k) => first[k] === second[k]),
    telemetryHasSeed: meta.seed === first.seed, simVersion: first.simVersion,
    versioned: !!first.simVersion && !first.simVersion.includes('unknown') && meta.simVersion === first.simVersion,
    ok: first.seed === 424242 && second.seed === 424242 && third === 424243 && h1 === h2
      && meta.seed === first.seed && !!first.simVersion && !first.simVersion.includes('unknown'),
  };
}

/**
 * Flight School ring course vs the training area. From awkward start poses
 * (various headings, far from the centre, heading outward) the ring lesson must
 * lay every ring inside the training area and be flyable without a boundary
 * warning. Also reports how the old placement (straight ahead, checked against
 * the combat area around the origin) would have fared from the same poses.
 */
export function schoolBounds(game) {
  game.startGame({ scenario: 'school' });
  const sc = game.scenario, ax = game.input.axes, dn = game.input.down;
  const gatesIdx = sc.lessons.findIndex((l) => l.title === 'Gates');
  const S0 = game.player.position.clone(); // START
  const R = 5000, margin = 400;
  const yawQ = (deg, pitchDeg = 0) => new THREE.Quaternion().setFromEuler(new THREE.Euler(pitchDeg * Math.PI / 180, deg * Math.PI / 180, 0, 'YXZ'));
  const out = (dir, dist) => S0.clone().addScaledVector(dir.clone().normalize(), dist);
  const poses = [
    { name: 'start, heading -Z', pos: S0.clone(), q: yawQ(0) },
    { name: 'start, heading +X', pos: S0.clone(), q: yawQ(-90) },
    { name: 'start, heading +Z', pos: S0.clone(), q: yawQ(180) },
    { name: 'start, heading -X', pos: S0.clone(), q: yawQ(90) },
    { name: 'start, nose up 60°', pos: S0.clone(), q: yawQ(0, 60) },
    { name: '3.5 km out (+Z), heading outward', pos: out(new THREE.Vector3(0, 0, 1), 3500), q: yawQ(180) },
    { name: '4.5 km out (+X), heading outward', pos: out(new THREE.Vector3(1, 0, 0), 4500), q: yawQ(-90) },
    { name: '5.5 km out (+Y), climbing', pos: out(new THREE.Vector3(0, 1, 0), 5500), q: yawQ(0, 80) },
  ];
  const c = emptyControls();
  const res = [];
  for (const pose of poses) {
    const p = game.player;
    sc.lessonIndex = gatesIdx - 1;
    p.object.position.copy(pose.pos); p.object.quaternion.copy(pose.q);
    p.velocity.set(0, 0, -60).applyQuaternion(pose.q); p.flight.angularVelocity.set(0, 0, 0);
    // Old behaviour, for comparison: rings straight ahead, combat-area check around the origin.
    const oldOut = [450, 900, 1350, 1800, 2250, 2700].filter((d) => p.position.clone().add(new THREE.Vector3(0, 0, -d).applyQuaternion(pose.q)).length() > 5000).length;
    sc.next(); // lays out the ring course from this pose
    const startDist = p.position.distanceTo(S0);
    const limit = Math.max(R - margin, startDist);
    const ringDists = sc.data.gates.map((g) => g.pos.distanceTo(S0));
    const ringsInside = ringDists.every((d) => d <= limit + 1e-6);
    let outFrames = 0, t = 0;
    const startedOut = startDist > R;
    while (sc.lessonIndex === gatesIdx && t < 240) {
      ax.pitch = ax.yaw = ax.roll = 0; for (const k of Object.keys(dn)) dn[k] = false;
      if (sc.data.waypoint) { steerToward(p, sc.data.waypoint, c, 2.5); ax.pitch = c.pitch; ax.yaw = c.yaw; ax.roll = c.roll; }
      dn.throttleDown = p.controls.throttle > 0.5; dn.throttleUp = p.controls.throttle < 0.45;
      game.simStep(1 / 60); t += 1 / 60;
      if (game.boundsStatus().out) outFrames++;
      if (sc.doneTimer >= 0) break;
    }
    const completed = sc.doneTimer >= 0;
    res.push({ pose: pose.name, startDist: Math.round(startDist), courseTurned: sc.data.courseTurned, maxRingDist: Math.round(Math.max(...ringDists)),
      ringsInside, completed, t: +t.toFixed(1), outSeconds: +(outFrames / 60).toFixed(1), oldRingsOutsideCombatArea: oldOut,
      ok: ringsInside && completed && (startedOut || outFrames === 0) });
    ax.pitch = ax.yaw = ax.roll = 0; for (const k of Object.keys(dn)) dn[k] = false;
  }
  return { poses: res, ok: res.every((r) => r.ok) };
}

export function studyLOA(game) { return study(game, 'loa-4level'); }

/**
 * Revealed value-of-drones protocol, end to end. A scripted operator with a known
 * λ = 10 picks, before each trial, the policy with the lowest shown
 * J = damage + λ·drones lost; the trials are flown (hands off) to the end of the
 * swarm engagement. Checks the bundle, the design file, that the chosen split
 * actually forms, and replay determinism of a stored trial.
 */
export async function studyRevealed(game) {
  const LAMBDA = 10;
  const design = await (await fetch('analysis/revealed_design.json')).json();
  const P = PROTOCOLS['revealed-drone-value'];
  const strip = (c) => JSON.stringify({ id: c.id, wing: c.wing, swarm: c.swarm, intel: c.intel, expected: c.expected, autonomy: c.autonomy, comms: c.comms });
  const out = {
    // the analysis design file and the protocol's conditions must describe the same attacks
    designMatches: design.conditions.length === P.conditions.length && design.conditions.every((c, i) => strip(c) === strip(P.conditions[i])),
    trials: [],
  };
  game.startStudy('3', P);
  const st = game.study;
  st.download = () => {};
  let guard = 0;
  while (!st.done && guard++ < 14) {
    const e = st.current.expected;
    const pick = Object.keys(e).reduce((a, b) => (e[b][0] + LAMBDA * e[b][1] < e[a][0] + LAMBDA * e[a][1] ? b : a));
    st.choosePolicy(pick);
    game.startStudyTrial();
    let n = 0, maxAxes = 0, maxLocusts = 0;
    while (game.mode === 'playing' && n++ < 200 * 60) {
      game.simStep(1 / 60);
      if (game.squad) maxAxes = Math.max(maxAxes, game.squad.screenAxes.length);
      maxLocusts = Math.max(maxLocusts, game.world.ships.filter((s) => s.kind === 'locust').length);
    }
    if (game.mode === 'dead') { game._deadTimer = 0; game.frame(performance.now()); }
    const t = st.trials[st.trials.length - 1];
    out.trials.push({
      cond: t.condition.id, policy: t.policy, squadPolicy: t.result.screenPolicy, reason: t.result.reason, time: t.result.time,
      damage: t.result.damageTaken, dronesLost: t.result.dronesLost, maxAxes, maxLocusts,
    });
    st.recordTLX({ mental: 50, physical: 20, temporal: 50, performance: 40, effort: 50, frustration: 30 }, '', LAMBDA);
  }
  const b = st.bundle();
  out.policyOrder = b.trials[0].policyOrder;
  out.allRecorded = b.trials.length === 2 * P.conditions.length
    && b.trials.every((t) => t.policy && t.shown && t.result.screenPolicy === t.policy && t.droneValue === LAMBDA);
  // Splits form when chosen: a split policy against 3 groups must give ≥ 2 disks at some point.
  // Split policies must actually form two or more disks, and the single screen none.
  out.splitsForm = out.trials.filter((t) => t.policy !== 'single' && t.cond !== 'D').every((t) => t.maxAxes >= 2)
    && out.trials.filter((t) => t.policy === 'single').every((t) => t.maxAxes === 0);
  out.swarmSizes = out.trials.every((t) => t.maxLocusts === P.conditions.find((c) => c.id === t.cond).swarm.locusts);
  out.bundle = b; // for analysis/revealed_lambda.py
  // Every stored trial must replay bit-identically, whether it ended with the pilot destroyed or the attack cleared.
  game.study = null;
  out.replays = b.trials.map((t) => {
    game.startGame({ replay: JSON.parse(JSON.stringify(t.replay)) });
    let g2 = 0;
    while (game.mode === 'replay' && g2++ < 100000) game._replayFrame(1);
    return { reason: t.result.reason, verified: game.replayVerified };
  });
  out.replayVerified = out.replays.every((r) => r.verified === true);
  out.ok = out.designMatches && out.allRecorded && out.splitsForm && out.swarmSizes && out.replayVerified;
  return out;
}

/**
 * Mid-fight policy switching (revealed-drone-value-switch protocol): the pilot's cyclePolicy presses are
 * applied, logged in the trial result, and replay bit-identically; in the plain protocol they do nothing.
 */
export function studyPolicySwitch(game) {
  const run = (protocolName, trials) => {
    game.startStudy('5', PROTOCOLS[protocolName]);
    const st = game.study;
    st.download = () => {};
    const rows = [];
    for (let k = 0; k < trials; k++) {
      st.choosePolicy('single');
      game.startStudyTrial();
      let n = 0;
      while (game.mode === 'playing' && n++ < 200 * 60) {
        if (n === 300 || n === 900) game._act('cyclePolicy');   // two presses, 5 s and 15 s in
        game.simStep(1 / 60);
      }
      if (game.mode === 'dead') { game._deadTimer = 0; game.frame(performance.now()); }
      const t = st.trials[st.trials.length - 1];
      rows.push({ cond: t.condition.id, switches: t.result.policySwitches, replay: t.replay });
      st.recordTLX({ mental: 50, physical: 20, temporal: 50, performance: 40, effort: 50, frustration: 30 }, '', 10);
    }
    game.study = null;
    return rows;
  };
  const sw = run('revealed-drone-value-switch', 3);
  const plain = run('revealed-drone-value', 1);
  const out = {
    switchesLogged: sw.every((r) => r.switches.length >= 1 && r.switches[0].from === 'single'),
    plainIgnores: plain.every((r) => r.switches.length === 0),
    trials: sw.map((r) => ({ cond: r.cond, switches: r.switches })),
  };
  out.replays = sw.map((r) => {
    game.startGame({ replay: JSON.parse(JSON.stringify(r.replay)) });
    let g2 = 0;
    while (game.mode === 'replay' && g2++ < 100000) game._replayFrame(1);
    return { verified: game.replayVerified, sameSwitches: JSON.stringify(game.squad ? game.squad.policyLog : null) === JSON.stringify(r.switches) };
  });
  out.ok = out.switchesLogged && out.plainIgnores && out.replays.every((r) => r.verified === true && r.sameSwitches);
  return out;
}

/**
 * D-pad squad commands through the real input layer, with a fake controller in each supported layout, in
 * combat and in Flight School with a wing: Chrome's standard mapping (D-pad = buttons 12–15), the Dual
 * Action raw layout (axes 4/5) and Firefox's partial Dual Action mapping (up/down on axis 3 only).
 */
export async function squadDpad(game) {
  const realGetGamepads = navigator.getGamepads;
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  const run = async (ms) => { const end = performance.now() + ms; while (performance.now() < end) { game.frame(performance.now()); await sleep(16); } };
  const layouts = [
    { name: 'standard', id: 'Logitech Dual Action (STANDARD GAMEPAD Vendor: 046d Product: c216)', mapping: 'standard', press: (i, on, p) => { p.buttons[12 + i].pressed = on; p.buttons[12 + i].value = on ? 1 : 0; }, expect: 4 },
    { name: 'dual action raw', id: 'Logitech Dual Action (Vendor: 046d Product: c216)', mapping: '', press: (i, on, p) => { const [ax, d] = [[5, -1], [5, 1], [4, -1], [4, 1]][i]; p.axes[ax] = on ? d : 0; }, expect: 4 },
    { name: 'firefox partial', id: '046d-c216-Logitech Logitech Dual Action', mapping: 'standard', press: (i, on, p) => { if (i < 2) p.axes[3] = on ? (i ? 1 : -1) : 0; }, expect: 2 },
  ];
  const out = { cases: [] };
  try {
    for (const L of layouts) {
      for (const scenario of ['combat', 'school']) {
        localStorage.removeItem(`starfighter.bindings.${L.id}`);
        const pad = { id: L.id, mapping: L.mapping, connected: true, index: 0, timestamp: 0, axes: [0, 0, 0, 0, 0, 0], buttons: Array.from({ length: 17 }, () => ({ pressed: false, value: 0 })) };
        navigator.getGamepads = () => /** @type {any} */ ([pad]);   // a test stub, not a full Gamepad
        game.startGame({ scenario, wing: 4 });
        await run(300);
        const sq = game.squad, c0 = sq ? sq.commandCount : null;
        let lookMoved = false;
        for (let i = 0; i < 4; i++) {
          L.press(i, true, pad); await run(200);
          if (Math.abs(game.input.axes.lookY) > 0.05) lookMoved = true;
          L.press(i, false, pad); await run(200);
        }
        const commands = sq ? sq.commandCount - c0 : null;
        out.cases.push({ layout: L.name, scenario, profile: game.input.profile, wing: sq ? sq.drones.length : 0, commands, expect: L.expect, lookMoved });
      }
    }
  } finally {
    navigator.getGamepads = realGetGamepads;
  }
  game.toMainMenu();
  out.ok = out.cases.every((c) => c.wing > 0 && c.commands === c.expect && !c.lookMoved);
  return out;
}

/** A spectated trial must reproduce the headless lab trial exactly. */
export async function spectateEquiv(game) {
  const { createTrial } = await import('../src/research/Experiment.js');
  const out = [];
  // Dirty the game first (a normal session) to prove isolation.
  game.settings.wing = 4; game.startGame({ scenario: 'combat' });
  for (let i = 0; i < 900; i++) { game.input.down.fire = i % 50 < 20; game.simStep(1 / 60); }
  game.input.down.fire = false;
  for (const opts of [
    { seed: 1003, drones: 12, order: 'screen', raiders: 2, locusts: 32, maxTime: 90 },
    { seed: 1007, drones: 8, order: 'autoScreen', comms: 'degraded', raiders: 3, locusts: 16, maxTime: 90 },
  ]) {
    const lab = createTrial(opts);
    while (!lab.step(600));
    const a = lab.result();
    game.startSpectate(opts);
    while (!game.spectate.done) game.spectate.step(600);
    const b = game.spectate.result();
    out.push({ seed: opts.seed, lab: [a.outcome, +a.time.toFixed(3), +a.leaderDamage.toFixed(3), a.raidersKilled, a.dronesLost], game: [b.outcome, +b.time.toFixed(3), +b.leaderDamage.toFixed(3), b.raidersKilled, b.dronesLost], equal: JSON.stringify([a.outcome, a.time, a.leaderDamage, a.raidersKilled, a.dronesLost]) === JSON.stringify([b.outcome, b.time, b.leaderDamage, b.raidersKilled, b.dronesLost]) });
  }
  return { cases: out, allEqual: out.every((x) => x.equal) };
}


/**
 * Counterfactual study replays (policy-level trust for human operators). Fly a short
 * LOA study session with scripted wing orders, then re-simulate every stored trial
 * open-loop: unchanged (must reproduce the stored result exactly), with every wing
 * order removed, and with every order held 5 s.
 */
export function studyCounterfactual(game) {
  game.startStudy('5', PROTOCOLS['loa-4level']);
  const st = game.study; st.download = () => {};
  const orders = { 600: 'squadAttack', 1500: 'squadDefend', 2400: 'squadDefend', 4200: 'squadFormUp' };
  let guard = 0;
  while (!st.done && guard++ < 6) {
    game.startStudyTrial();
    let n = 0;
    while (game.mode === 'playing' && n++ < 200 * 60) {
      const o = orders[game.world.tick];
      if (o) game._act(o);
      game.input.axes.pitch = Math.sin(game.world.tick / 90) * 0.4; // keep the pilot moving
      game.simStep(1 / 60);
    }
    game.input.axes.pitch = 0;
    if (game.mode === 'dead') { game._deadTimer = 0; game.frame(performance.now()); }
    st.recordTLX({ mental: 50, physical: 20, temporal: 50, performance: 40, effort: 50, frustration: 30 }, '');
  }
  const b = st.bundle();
  const trials = b.trials.map((t) => {
    const same = game.counterfactualReplay(t.replay);
    const drop = game.counterfactualReplay(t.replay, { dropSquad: true });
    const h5 = game.counterfactualReplay(t.replay, { hold: 5 });
    return { cond: t.condition.id, commands: t.replay.actions.filter((a) => a.type.startsWith('squad')).length,
      stored: { damage: t.result.damageTaken, dronesLost: t.result.dronesLost }, same: { damage: same.damageTaken, dronesLost: same.dronesLost, verified: same.verified },
      drop: { damage: drop.damageTaken, dronesLost: drop.dronesLost }, hold5: { damage: h5.damageTaken, dronesLost: h5.dronesLost } };
  });
  const reproduces = trials.every((t) => t.same.verified === true && t.same.damage === t.stored.damage && t.same.dronesLost === t.stored.dronesLost);
  const dropChanges = trials.some((t) => t.drop.damage !== t.stored.damage || t.drop.dronesLost !== t.stored.dronesLost);
  return { trials, reproduces, dropChanges, ok: reproduces && dropChanges && trials.every((t) => t.commands > 0) };
}

/**
 * The opening hold in the game's own waves (FINDINGS §35): the combat scenario (Waves.js) with an adaptive
 * wing of 8 drones and the player's ship flown by the AI pilot (FighterAI, skill 0.6, as the Swarm Lab
 * leader), until wave `waves` is cleared, the pilot dies, or `cap` s. URL: seeds, seedBase, arms (h:mode,…),
 * waves, cap, difficulty (the game's preset). Returns one row per seed and arm.
 */
export function gameOpening(game) {
  const q = new URLSearchParams(location.search);
  const seeds = parseInt(q.get('seeds') || '2', 10), base = parseInt(q.get('seedBase') || '34000', 10);
  // arms h:mode[:lead]: opening hold h s in that mode, and optionally a dead-time compensation lead speed (m/s)
  const arms = (q.get('arms') || '0:0,6:1,6:2').split(',').map((a) => { const [h, m, v] = a.split(':').map(Number); return { h, m: m || 0, v: v || 0 }; });
  // comms (ideal | degraded | contested) and retask (re-tasking delay τ, s) apply to every arm (FINDINGS §37)
  const comms = q.get('comms') || 'ideal', retask = parseFloat(q.get('retask') || '0');
  const swarmExit = q.has('exit') ? parseFloat(q.get('exit') || '0') : null;   // swarm-trigger hysteresis override (m)
  const W = parseInt(q.get('waves') || '3', 10), cap = parseFloat(q.get('cap') || '300');
  // trace=1: per-second samples [pilot damage so far, nearest raider m, mean drone distance m, raiders alive, wave,
  // drone hold-fire ticks so far],
  // raider kills and hold episodes, for tracing what a hold changes (FINDINGS §36)
  const trace = q.get('trace') === '1';
  if (q.has('difficulty')) game.setDifficulty(q.get('difficulty'));
  game.settings.autonomy = 'adaptive'; game.settings.comms = comms;
  const out = [];
  for (let i = 1; i <= seeds; i++) {
    for (const arm of arms) {
      game.startGame({ scenario: 'combat', wing: 8, overrides: { seed: base + i } });
      const w = game.world, sq = game.squad, p = game.player, sc = game.scenario;
      sq.openingHold = arm.h; sq.openingHoldMode = arm.m;
      sq.retaskDelay = retask; sq.retaskLeadSpeed = arm.v;
      if (swarmExit !== null) sq.swarmExit = swarmExit;
      p.controller = new FighterAI({ world: w, skill: 0.6, rngKey: 'leader' });
      const dec = [];
      let last = sq.order, dmg = 0, holds = 0, wasHeld = false;
      const offA = w.events.on('squadAuto', ({ command }) => { dec.push({ t: +w.time.toFixed(2), from: last, to: command }); last = command; });
      const offD = w.events.on('shipDamaged', ({ ship, amount }) => { if (ship === p) dmg += amount; });
      /** @type {any[]} */ const samples = [];
      /** @type {any[]} */ const kills = [];
      /** @type {any[]} */ const holdLog = [];
      const raiders = () => w.hostilesOf(p.team).filter((h) => h.alive && h.kind !== 'locust');
      const near = () => { const r = raiders(); return r.length ? Math.round(Math.min(...r.map((h) => h.position.distanceTo(p.position)))) : null; };
      const offK = trace ? w.events.on('shipDestroyed', ({ ship, source }) => {
        if (ship.team === p.team || ship.kind === 'locust') return;
        const by = source === p ? 'pilot' : source && sq.drones.includes(source) ? 'drone' : 'other';
        kills.push({ t: +w.time.toFixed(2), by, r: Math.round(ship.position.distanceTo(p.position)) });
      }) : () => {};
      let nextSample = 0;
      while (p.alive && w.time < cap && !(sc.wave >= W && sc.state === 'break')) {
        game.simStep(1 / 60);
        const held = sq._openingT0 !== null;
        if (held && !wasHeld) { holds++; if (trace) holdLog.push({ t0: +w.time.toFixed(2), r0: near(), wave: sc.wave }); }
        if (!held && wasHeld && trace) { const h = holdLog[holdLog.length - 1]; h.t1 = +w.time.toFixed(2); h.r1 = near(); }
        wasHeld = held;
        if (trace && w.time >= nextSample) {
          nextSample += 1;
          const a = sq.drones.filter((d) => d.alive);
          const hf = sq.drones.reduce((s, d) => s + ((/** @type {any} */ (d.controller))?.holdFires || 0), 0);
          samples.push([+dmg.toFixed(1), near(), a.length ? Math.round(a.reduce((s, d) => s + d.position.distanceTo(p.position), 0) / a.length) : null, raiders().length, sc.wave, hf]);
        }
      }
      offA(); offD(); offK();
      out.push({
        seed: base + i, h: arm.h, mode: arm.m, lead: arm.v, exit: sq.swarmExit, outcome: !p.alive ? 'loss' : sc.wave >= W && sc.state === 'break' ? 'cleared' : 'timeout',
        time: +w.time.toFixed(2), leaderDamage: +dmg.toFixed(2), dronesLost: sq.drones.filter((d) => !d.alive).length,
        wave: sc.wave, holds, decisions: dec, retasks: sq.retasks, ...(trace ? { samples, kills, holdLog } : {}),
      });
    }
  }
  game.mode = 'menu';
  return out;
}

/**
 * Reference runs for the Python port (scripts/golden_runs.sh writes them to python/tests/golden/runs.json.gz).
 * Combat runs flown through the real input layer (stick, throttle and fire from an AI pilot or a scripted wiggle,
 * plus scripted pilot actions), covering the difficulty presets, wing sizes, every automation level, degraded and
 * contested comms, multi-axis staggered swarms, end-after-wave, screen policies with mid-fight switching and the
 * time limit. Each run is re-simulated from its recording (Game.counterfactualReplay: unchanged, and for some
 * with wing orders removed or every order held 5 s), with the telemetry of the unchanged replay (snapshots at
 * 1 Hz). Python replays the recordings and must reproduce every number.
 */
/** Held actions logged by logInput, in bit order. */
const INPUT_KEYS = ['fire', 'missile', 'boost', 'throttleUp', 'throttleDown', 'throttleCut'];

/**
 * Append this tick's raw pilot input to log.inputs: [pitch, yaw, roll, throttle axis (or null), throttle rate,
 * throttle moved (0/1), held actions as a bit mask over INPUT_KEYS]. Python feeds the same input through its live
 * PlayerController (python/tests/test_game.py) and must record the same controls.
 */
function logInput(game, log) {
  const i = game.input, ax = i.axes;
  log.inputs.push([ax.pitch, ax.yaw, ax.roll, ax.throttle, ax.throttleRate, i.throttleMoved ? 1 : 0,
    INPUT_KEYS.reduce((m, k, j) => m | (i.down[k] ? 1 << j : 0), 0)]);
}

export function goldenRuns(game) {
  const RUNS = [
    { name: 'normal-adaptive-8', difficulty: 'normal', wing: 8, skill: 0.7, variants: true,
      overrides: { seed: 91001, autonomy: 'adaptive', comms: 'ideal', timeLimit: 150 },
      actions: [[600, 'targetNearest'], [1200, 'squadDefend'], [1800, 'toggleMap'], [2400, 'squadFormUp'], [3000, 'squadDefend'], [4800, 'targetNext']] },
    { name: 'ace-veto-degraded-swarm', difficulty: 'ace', wing: 6, skill: 0.6, variants: true,
      overrides: { seed: 91002, autonomy: 'veto', comms: 'degraded', timeLimit: 120, firstWave: 3,
        swarm: { axes: 3, stagger: 4, mainShare: 0.5, locusts: 30 }, endAfterWave: true },
      actions: [[900, 'squadAttack'], [1500, 'squadDefend'], [2100, 'squadDefend'], [2700, 'squadRecall'], [3300, 'squadDefend']] },
    { name: 'trainee-solo-wiggle', difficulty: 'trainee', wing: 0, wiggle: true,
      overrides: { seed: 91003, autonomy: 'manual', comms: 'ideal', timeLimit: 60 },
      actions: [[600, 'toggleAssist'], [1200, 'toggleAssist'], [1500, 'squadAttack'], [1800, 'targetNext']] },
    { name: 'revealed-switch-12', difficulty: 'normal', wing: 12, skill: 0.6,
      overrides: { seed: 91004, autonomy: 'adaptive', comms: 'ideal', timeLimit: 120, firstWave: 3, endAfterWave: true,
        swarm: { axes: 3, locusts: 48, mainShare: 0.7 }, screenPolicy: 'threat', policySwitch: true, policyOrder: ['single', 'threat', 'urgency'] },
      actions: [[600, 'cyclePolicy'], [1500, 'cyclePolicy']] },
    { name: 'consent-contested-8', difficulty: 'normal', wing: 8, skill: 0.5,
      overrides: { seed: 91005, autonomy: 'consent', comms: 'contested', timeLimit: 100, firstWave: 2 },
      actions: [[900, 'squadDefend'], [1300, 'squadDefend'], [2000, 'squadAttack'], [2600, 'squadDefend'], [3200, 'squadFormUp']] },
    // Every throttle input: a throttle lever (moved and resting), a throttle-rate axis, throttle cut, the boost
    // button and throttle-up held at 100% (the afterburner); fuel runs out and regenerates.
    { name: 'input-exercise', difficulty: 'normal', wing: 2, inputs: true,
      overrides: { seed: 91006, autonomy: 'manual', comms: 'ideal', timeLimit: 70 },
      actions: [[300, 'targetNearest'], [2400, 'targetNext']] },
  ];
  const ax = game.input.axes, dn = game.input.down;
  const clear = () => { ax.pitch = ax.yaw = ax.roll = 0; for (const k of Object.keys(dn)) dn[k] = false; };
  const resetThrottleAxes = () => { ax.throttle = null; ax.throttleRate = 0; game.input.throttleMoved = false; };
  const out = [];
  for (const R of RUNS) {
    const log = { inputs: [], targets: [] };
    game.setDifficulty(R.difficulty);
    game.startGame({ scenario: 'combat', wing: R.wing, overrides: { difficulty: R.difficulty, ...R.overrides } });
    const w = game.world, rec = game.recording;
    const ai = R.wiggle || R.inputs ? null : new FighterAI({ world: w, skill: R.skill, rngKey: 'goldenPilot' });
    let n = 0;
    while (rec.endTick === null && n++ < 200 * 60) {
      const i = w.tick;
      clear();
      if (ai) {
        const c = ai.update(game.player, 1 / 60);
        ax.pitch = c.pitch; ax.yaw = c.yaw; ax.roll = c.roll; dn.fire = c.firePrimary; dn.boost = c.boost;
        const th = game.playerController.throttle;
        dn.throttleUp = c.throttle > th + 0.02; dn.throttleDown = c.throttle < th - 0.02;
      } else if (R.inputs) {
        ax.pitch = Math.sin(i / 53) * 0.5; ax.roll = Math.cos(i / 71) * 0.4; ax.yaw = Math.sin(i / 97) * 0.2;
        dn.fire = (i % 150) < 40;
        if (i < 900) {                       // a throttle lever: swept, then left at rest (not moved)
          ax.throttle = 0.5 + 0.45 * Math.sin(i / 90); game.input.throttleMoved = (i % 60) < 45;
        } else if (i < 1500) {               // a throttle-rate axis, both ways
          resetThrottleAxes(); ax.throttleRate = Math.sin(i / 40);
        } else if (i < 2700) {               // buttons: cut, boost, then throttle-up held at 100% (afterburner)
          resetThrottleAxes();
          dn.throttleCut = (i % 400) < 3; dn.boost = i >= 1700 && i < 1900; dn.throttleUp = i >= 2000 && i < 2500;
        } else {
          dn.throttleDown = (i % 300) < 60;
        }
      } else {
        ax.pitch = Math.sin(i / 47) * 0.8; ax.roll = Math.sin(i / 83) * 0.6; ax.yaw = Math.cos(i / 61) * 0.3;
        dn.fire = (i % 120) < 50; dn.throttleUp = (i % 400) < 100;
      }
      dn.missile = i % 240 === 120;
      if (i % 300 === 0 && !game.targeting.target) game._act('targetNearest');
      for (const [tick, a] of R.actions) if (tick === i) game._act(a);
      logInput(game, log);
      game.simStep(1 / 60);
    }
    clear();
    resetThrottleAxes();
    out.push({ ...goldenRecord(game, R.name, R.variants), input: { difficulty: R.difficulty, ...log } });
  }
  // Flight School: the autopilot student's whole course, then a run that flies out of the training area at full
  // throttle and skips to the ring course, which is then laid out back toward the area (FlightSchool._courseFrame).
  const studentLog = { inputs: [], targets: [] };
  const lessons = school(game, { log: studentLog });
  out.push({ ...goldenRecord(game, 'school-student', false), lessonsPassed: lessons.map((l) => l.ok), input: studentLog });
  game.startGame({ scenario: 'school' });
  {
    const sc = game.scenario, c = emptyControls(), log = { inputs: [], targets: [] };
    let turned = null;
    for (let i = 0; i < 60 * 70; i++) {
      clear();
      if (i < 60 * 16) { dn.throttleUp = true; ax.pitch = i < 120 ? 0.3 : 0; }
      else if (sc.data.waypoint) {
        steerToward(game.player, sc.data.waypoint, c, 2.5); ax.pitch = c.pitch; ax.yaw = c.yaw; ax.roll = c.roll;
        dn.throttleDown = game.player.controls.throttle > 0.5; dn.throttleUp = game.player.controls.throttle < 0.45;
      }
      if (i >= 60 * 16 && i < 60 * 16 + 4) game._act('skipLesson');
      logInput(game, log);
      game.simStep(1 / 60);
      if (i === 60 * 16 + 4) turned = { lesson: sc.lesson.title, courseTurned: !!sc.data.courseTurned };
    }
    clear();
    out.push({ ...goldenRecord(game, 'school-turned-course', false), turned, gatesPassed: sc.lessonIndex > 4 ? 6 : sc.data.gi, input: log });
  }
  const studies = goldenStudies(game);
  const replays = goldenBranch(game);
  game.mode = 'menu';
  return { runs: out, studies, replays, simVersion: game.run && game.run.simVersion };
}

/**
 * Seeds, fly again and branching from a replay, for the Python port: a fresh mission from a chosen seed flown with
 * scripted input, the same mission flown again (flyAgain) with the same input, the next fresh mission's seed, then
 * a replay of the first flight branched at tick 900 and flown on live. Returns the pilot's input and every
 * recording (closed as watchReplay closes them), which Python reproduces (python/tests/test_game.py).
 */
function goldenBranch(game) {
  const ax = game.input.axes, dn = game.input.down;
  const clear = () => { ax.pitch = ax.yaw = ax.roll = 0; for (const k of Object.keys(dn)) dn[k] = false; };
  const close = (rec) => {
    if (rec.endTick === null) { rec.endTick = game.world.tick; rec.endHash = stateHash(game.world); }
    return JSON.parse(JSON.stringify(rec));
  };
  const fly = (ticks, script, actions) => {
    const log = { inputs: [], targets: [] };
    for (let i = 0; i < ticks; i++) {
      clear();
      script(i);
      if (actions[i]) game._act(actions[i]);
      logInput(game, log);
      game.simStep(1 / 60);
    }
    clear();
    return log.inputs;
  };
  const stick = (i) => { ax.pitch = Math.sin(i / 50) * 0.6; ax.roll = Math.cos(i / 80) * 0.4; dn.fire = i % 70 < 30; dn.throttleUp = i % 500 < 90; };
  game.setDifficulty('normal');
  game.settings.wing = 4;
  game.setNextSeed(424242);
  game.startGame({ scenario: 'combat' });
  const first = fly(1500, stick, { 200: 'squadAttack', 700: 'targetNearest' });
  const firstRec = close(game.recording);
  game.flyAgain();
  const again = fly(1500, stick, { 200: 'squadAttack', 700: 'targetNearest' });
  const againRec = close(game.recording);
  game.startGame({ scenario: 'combat' });
  const nextSeed = game.run.seed;
  game.watchReplay(JSON.parse(JSON.stringify(firstRec)));
  while (game.world.tick < 900) game._replayFrame(1 / 60);
  const branched = game.branchFromReplay();
  const branch = fly(800, (i) => { ax.pitch = -0.6; ax.roll = 0.3; dn.boost = i > 400 && i < 500; }, { 100: 'squadRecall', 300: 'toggleAssist' });
  const branchRec = close(game.recording);
  game.watchReplay(JSON.parse(JSON.stringify(branchRec)));
  let g = 0;
  while (game.mode === 'replay' && g++ < 100000) game._replayFrame(1);
  return { first, firstRec, again, againRec, nextSeed, branched, branch, branchRec, branchVerified: game.replayVerified };
}

/**
 * Study sessions for the Python port: each protocol, shortened to 40 s trials, run for a few trials by an AI pilot
 * through the input layer, with wing orders (and policy presses in the switch protocol), operator policy choices
 * and NASA-TLX ratings. Returns each session's bundle and the pilot's input per trial (logInput); Python runs the
 * same sessions live (python/tests/test_game.py) and must produce the same bundle. A trial in which the pilot dies
 * is recorded on that tick (Game.gameOver); the wall-clock aftermath that follows is not part of the result.
 */
function goldenStudies(game) {
  const SESSIONS = [
    { protocol: 'autonomy-x-comms-2x2', participant: '7', trials: 4, actions: [[300, 'squadDefend'], [900, 'squadAttack']] },
    { protocol: 'loa-4level', participant: 'P12', trials: 4, actions: [[600, 'squadDefend'], [1200, 'squadDefend'], [1800, 'squadFormUp']] },
    { protocol: 'revealed-drone-value', participant: '3', trials: 3, actions: [], set: { trialSeconds: 150 } },
    { protocol: 'revealed-drone-value-switch', participant: '6', trials: 3, actions: [[600, 'cyclePolicy'], [1500, 'cyclePolicy']] },
    // Hands off on Ace: the pilot is destroyed, which ends the trial.
    { protocol: 'autonomy-x-comms-2x2', participant: '8', trials: 2, actions: [], idle: true, set: { difficulty: 'ace', trialSeconds: 150, wing: 0, firstWave: 5 } },
  ];
  const ax = game.input.axes, dn = game.input.down;
  const clear = () => { ax.pitch = ax.yaw = ax.roll = 0; for (const k of Object.keys(dn)) dn[k] = false; };
  const out = [];
  for (const S of SESSIONS) {
    const protocol = { ...PROTOCOLS[S.protocol], trialSeconds: 40, ...S.set };
    game.startStudy(S.participant, protocol);
    const st = game.study;
    st.download = () => {};
    const inputs = [], choices = [];
    for (let k = 0; k < S.trials && !st.done; k++) {
      if (/** @type {{choosePolicy?: boolean}} */ (protocol).choosePolicy) {
        const pick = SCREEN_POLICIES[k % SCREEN_POLICIES.length].id;
        st.choosePolicy(pick);
        choices.push(pick);
      }
      game.startStudyTrial();
      const w = game.world, log = { inputs: [], targets: [] };
      const ai = S.idle ? null : new FighterAI({ world: w, skill: 0.6, rngKey: 'goldenPilot' });
      let n = 0;
      while (game.mode === 'playing' && n++ < 200 * 60) {
        const i = w.tick;
        clear();
        if (!S.idle) {
          const c = ai.update(game.player, 1 / 60);
          ax.pitch = c.pitch; ax.yaw = c.yaw; ax.roll = c.roll; dn.fire = c.firePrimary; dn.boost = c.boost;
          const th = game.playerController.throttle;
          dn.throttleUp = c.throttle > th + 0.02; dn.throttleDown = c.throttle < th - 0.02;
          dn.missile = i % 240 === 120;
          if (i % 300 === 0 && !game.targeting.target) game._act('targetNearest');
        }
        for (const [tick, a] of S.actions) if (tick === i) game._act(a);
        logInput(game, log);
        game.simStep(1 / 60);
      }
      clear();
      if (game.mode === 'dead' && !game._runEnded) game.endRun('destroyed');
      inputs.push(log.inputs);
      st.recordTLX({ mental: 40 + k, physical: 20, temporal: 55, performance: 30 + 5 * k, effort: 50, frustration: 25 }, `trial ${k}`, 10 + k);
    }
    out.push({ ...S, protocol: protocol, choices, inputs, bundle: JSON.parse(JSON.stringify(st.bundle())) });
    game.study = null;
  }
  return out;
}

/**
 * Close the current run's recording (at the current tick if it has not ended) and return the golden row: the
 * recording, the live run result, and its re-simulations (unchanged with telemetry, and optionally without wing
 * orders and with every order held 5 s).
 */
function goldenRecord(game, name, variants) {
  const rec = game.recording, w = game.world;
  if (rec.endTick === null) { rec.endTick = w.tick; rec.endHash = stateHash(w); }
  const live = game.runResult('golden');
  const recording = JSON.parse(JSON.stringify(rec));
  const same = game.counterfactualReplay(recording);
  const tel = game.telemetry.toJSON();
  const telemetry = { meta: { ...tel.meta, createdAt: undefined }, actions: tel.actions, snapshots: tel.snapshots.filter((_, k) => k % 10 === 0), events: tel.events };
  /** @type {any} */
  const row = { name, recording, live, replayPlayerId: game.player.id, same, telemetry };
  if (variants) {
    row.drop = game.counterfactualReplay(recording, { dropSquad: true });
    row.hold5 = game.counterfactualReplay(recording, { hold: 5 });
  }
  return JSON.parse(JSON.stringify(row));
}
