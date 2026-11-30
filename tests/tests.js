// Minimal in-browser test runner. Run: scripts/test.sh (headless) or open
// tests/index.html via the local server. Writes "RESULT: n passed, m failed".
import * as THREE from 'three';
import { segmentSphere, clamp } from '../src/core/math.js';
import { Rng } from '../src/core/rng.js';
import { interceptTime, leadPoint } from '../src/combat/ballistics.js';
import { applyDeadzone, shapeAxis, shapeThrottle, readButtonBinding } from '../src/input/axisMath.js';
import { defaultBindings } from '../src/input/bindings.js';
import { bindingLabel, controlsRows } from '../src/input/labels.js';
import { FlightModel, makeFlightParams } from '../src/flight/FlightModel.js';
import { Pilot } from '../src/flight/Pilot.js';
import { fmtDistance } from '../src/core/units.js';
import { pnAccel } from '../src/combat/guidance.js';
import { orderParameters } from '../src/swarm/metrics.js';
import { mcnemarExact, wilson, pairedDiff } from '../src/research/Experiment.js';
import { williamsRow } from '../src/research/Study.js';
import { World } from '../src/core/World.js';
import { Ship } from '../src/entities/Ship.js';
import { Squad } from '../src/swarm/Squad.js';
import { DroneController } from '../src/swarm/DroneController.js';
import { CommsNet } from '../src/swarm/Comms.js';
import { controlActivity } from '../src/research/Replay.js';
import { CONFIG } from '../src/config.js';

const results = [];
const test = (name, fn) => { try { fn(); results.push([name, true]); } catch (e) { results.push([name, false, e.message]); } };
const ok = (c, msg = 'assertion failed') => { if (!c) throw new Error(msg); };
const near = (a, b, eps = 1e-6, msg = '') => ok(Math.abs(a - b) <= eps, `${msg} expected ${b}, got ${a}`);

const params = () => makeFlightParams({
  mass: 10000, inertia: [50000, 50000, 50000], maxSpeed: 100, boostMultiplier: 2,
  accel: 40, retro: 30, lateral: 60, pitchRate: 1.5, yawRate: 1, rollRate: 3, angAccel: [10, 10, 10], gLimit: 9,
});
const zero = { pitch: 0, yaw: 0, roll: 0, throttle: 0, boost: false };
function run(fm, obj, controls, seconds, hz = 60) { for (let i = 0; i < seconds * hz; i++) fm.step(obj, controls, 1 / hz); }

// ---------- math
test('segmentSphere hit / miss / inside', () => {
  const c = { x: 0, y: 0, z: 0 };
  near(segmentSphere({ x: -10, y: 0, z: 0 }, { x: 10, y: 0, z: 0 }, c, 1), 0.45, 1e-9);
  ok(segmentSphere({ x: -10, y: 5, z: 0 }, { x: 10, y: 5, z: 0 }, c, 1) === -1);
  ok(segmentSphere({ x: 0, y: 0, z: 0 }, { x: 10, y: 0, z: 0 }, c, 1) === 0);
  ok(segmentSphere({ x: 5, y: 0, z: 0 }, { x: 10, y: 0, z: 0 }, c, 1) === -1, 'moving away');
});
test('Rng is deterministic per seed', () => {
  const a = new Rng(42), b = new Rng(42), c = new Rng(43);
  const sa = [a.next(), a.next(), a.next()], sb = [b.next(), b.next(), b.next()];
  ok(sa.every((v, i) => v === sb[i]));
  ok(c.next() !== sa[0]);
  const v = new Rng(1).unitVector(new THREE.Vector3()); near(v.length(), 1, 1e-9);
});
test('interceptTime stationary and moving', () => {
  near(interceptTime(new THREE.Vector3(100, 0, 0), new THREE.Vector3(), 50), 2, 1e-9);
  const t = interceptTime(new THREE.Vector3(100, 0, 0), new THREE.Vector3(0, 30, 0), 50);
  near(t, 2.5, 1e-9); // sqrt(100²+(30t)²)=50t -> t=2.5
  ok(interceptTime(new THREE.Vector3(100, 0, 0), new THREE.Vector3(100, 0, 0), 50) === null, 'unreachable');
});
test('leadPoint leads a crossing target', () => {
  const out = new THREE.Vector3();
  leadPoint(out, new THREE.Vector3(), new THREE.Vector3(), new THREE.Vector3(0, 0, -500), new THREE.Vector3(50, 0, 0), 500,
    new THREE.Vector3(), new THREE.Vector3());
  ok(out.x > 40 && out.x < 60, `lead x ${out.x}`);
});
test('PN: zero accel on collision course, lateral accel on crossing target', () => {
  const a = new THREE.Vector3();
  pnAccel(a, new THREE.Vector3(), new THREE.Vector3(100, 0, 0), new THREE.Vector3(1000, 0, 0), new THREE.Vector3(), 4);
  near(a.length(), 0, 1e-9, 'head-on');
  pnAccel(a, new THREE.Vector3(), new THREE.Vector3(200, 0, 0), new THREE.Vector3(1000, 0, 0), new THREE.Vector3(0, 50, 0), 4);
  ok(a.y > 0 && Math.abs(a.x) < 1e-9, `turns toward target motion ${a.toArray()}`);
  near(a.y, 4 * 200 * (50 / 1000), 1e-9, 'N·Vc·λ̇');
});
test('order parameters: aligned flock P=1; rotating ring M≈1', () => {
  const mk = (p, v) => ({ position: new THREE.Vector3(...p), velocity: new THREE.Vector3(...v) });
  const aligned = [mk([0, 0, 0], [1, 0, 0]), mk([10, 0, 0], [2, 0, 0]), mk([0, 10, 0], [5, 0, 0])];
  near(orderParameters(aligned).polarization, 1, 1e-9);
  const ring = [];   // 12 agents on a circle of radius 50 m, each flying tangentially
  for (let i = 0; i < 12; i++) {
    const a = (i / 12) * Math.PI * 2;
    ring.push(mk([Math.cos(a) * 50, 0, Math.sin(a) * 50], [-Math.sin(a), 0, Math.cos(a)]));
  }
  const o = orderParameters(ring);
  near(o.milling, 1, 1e-9, 'milling'); near(o.polarization, 0, 1e-9, 'polarization'); near(o.dispersion, 50, 1e-9);
});
test('stats: McNemar exact, Wilson, paired diff', () => {
  near(mcnemarExact(0, 6), 0.03125, 1e-9);   // 2 * 0.5^6
  near(mcnemarExact(3, 3), 1, 1e-9);
  const [lo, hi] = wilson(8, 16); ok(lo > 0.27 && lo < 0.29 && hi > 0.71 && hi < 0.73, `wilson ${lo} ${hi}`);
  const d = pairedDiff([1, 2, 3, 4], [2, 3, 4, 5]); near(d.mean, 1, 1e-12); near(d.lo, 1, 1e-12);
});
test('Williams balanced Latin square (n=4)', () => {
  const rows = [0, 1, 2, 3].map((r) => williamsRow(4, r));
  for (const r of rows) ok(new Set(r).size === 4, 'each row is a permutation');
  for (let col = 0; col < 4; col++) ok(new Set(rows.map((r) => r[col])).size === 4, 'each condition once per position');
  const pairs = new Set();
  for (const r of rows) for (let i = 0; i < 3; i++) pairs.add(`${r[i]}>${r[i + 1]}`);
  ok(pairs.size === 12, `each ordered pair once (carryover balance), got ${pairs.size}`);
});
// ---------- swarm control
function miniWorld(seed = 3) {
  const w = new World(new THREE.Scene(), seed);
  /** @type {(team: string, kind: string, x: number) => any} a ship of this team and kind at (x, 0, 0) */
  const mk = (team, kind, x) => {
    const sh = new Ship({ world: w, team, kind, name: kind, stats: CONFIG.drone });
    sh.object.position.set(x, 0, 0); w.addShip(sh);
    return sh;
  };
  return { w, mk };
}
test('C2: latency delays delivery; range limits; relay hops', () => {
  const { w, mk } = miniWorld();
  const L = mk('blue', 'leader', 0), a = mk('blue', 'drone', 500), b = mk('blue', 'drone', 1000);
  for (const n of [a, b]) n.belief = { version: 0 };
  const net = new CommsNet(w, 'ideal'); net.configure({ range: 600, latency: 1, loss: 0, relay: true });
  net.broadcast(L, [a, b], { version: 1 });
  ok(a.belief.version === 0, 'not yet delivered');
  w.time = 1.01; net._hb = 99; net.step(0.01, L, [a, b], { version: 1 });
  ok(a.belief.version === 1, 'a delivered after latency');
  ok(b.belief.version === 0, 'b out of leader range, relay pending');
  w.time = 2.02; net.step(0.01, L, [a, b], { version: 1 });
  ok(b.belief.version === 1, 'b reached by relay from a');
});
test('C2: loss draws from own stream (CRN) and is deterministic', () => {
  const run = () => {
    const { w, mk } = miniWorld(9);
    const L = mk('blue', 'leader', 0);
    const ds = [1, 2, 3, 4, 5].map((i) => { const d = mk('blue', 'drone', i * 10); d.belief = { version: 0 }; return d; });
    const net = new CommsNet(w, 'ideal'); net.configure({ loss: 0.5, latency: 0, range: Infinity, relay: false });
    const before = w.rng.state; for (let v = 1; v <= 20; v++) net.broadcast(L, ds, { version: v });
    return { lost: net.lost, worldRngUntouched: w.rng.state === before }; };
  const r1 = run(), r2 = run();
  ok(r1.lost === r2.lost && r1.lost > 20 && r1.lost < 80, `lost ${r1.lost}`);
  ok(r1.worldRngUntouched, 'world RNG not consumed by comms');
});
test('LOA: consent proposal approved by matching order; veto auto-executes', () => {
  for (const mode of ['consent', 'veto']) {
    const { w, mk } = miniWorld();
    const L = mk('blue', 'leader', 0); mk('blue', 'drone', 30);
    const sq = new Squad(w, L); sq.add(w.ships[1]); sq.autonomy = mode; sq.order = 'defend';
    // no hostiles → policy recommends formUp
    sq.step(0.5);
    ok(sq.proposal && sq.proposal.order === 'formUp', `${mode}: proposal raised`);
    if (mode === 'consent') {
      w.time += 2; sq.command('squadFormUp', null);
      ok(sq.order === 'formUp' && sq.proposalStats.accepted === 1 && Math.abs(sq.proposalStats.latencies[0] - 2) < 1e-9, 'approved with latency 2 s');
    } else {
      w.time += 5.1; sq._assignTimer = 0; sq.step(0.01);
      ok(sq.order === 'formUp' && sq.proposalStats.autoExecuted === 1, 'veto window elapsed → executed');
    }
  }
});
test('LOA: any other order vetoes a pending proposal', () => {
  const { w, mk } = miniWorld();
  const L = mk('blue', 'leader', 0); const d = mk('blue', 'drone', 30);
  const sq = new Squad(w, L); sq.add(d); sq.autonomy = 'veto'; sq.order = 'defend';
  sq.step(0.5);
  sq.command('squadRecall', null);
  ok(sq.order === 'recall' && sq.proposal === null && sq.proposalStats.vetoed === 1);
});
test('Screen: slots lie on a disk perpendicular to the threat axis at screenRange', () => {
  const { w, mk } = miniWorld();
  const L = mk('blue', 'leader', 0); const ds = [0, 1, 2, 3, 4, 5].map((i) => mk('blue', 'drone', 10 + i));
  mk('red', 'locust', 2000); // threat on +x
  const sq = new Squad(w, L); ds.forEach((d) => sq.add(d)); sq.setOrder('screen');
  for (let i = 0; i < 30; i++) sq._updateThreatAxis(w.hostilesOf('blue')); // axis is smoothed (50%/update)
  for (const d of ds) { const p = sq.slotFor(d, new THREE.Vector3()); near(p.x, sq.screenRange, 1, 'on the plane x = screenRange'); }
});
test('Two-stage screen: range ramps from screenRange to screenHold on schedule', () => {
  const { w, mk } = miniWorld();
  const L = mk('blue', 'leader', 0); const sq = new Squad(w, L); sq.add(mk('blue', 'drone', 10));
  sq.screenRange = 500; sq.screenHold = 200; sq.screenContractAfter = 8; sq.screenContractTime = 3;
  near(sq.screenRangeNow(), 500, 1e-9, 'not screening: deploy range');
  sq.setOrder('screen'); w.time = 1; sq.step(0);
  w.time = 1 + 8; near(sq.screenRangeNow(), 500, 1e-9, 'before contraction');
  w.time = 1 + 9.5; near(sq.screenRangeNow(), 350, 1e-9, 'half-way through ramp');
  w.time = 1 + 20; near(sq.screenRangeNow(), 200, 1e-9, 'held');
  sq.screenHold = null; near(sq.screenRangeNow(), 500, 1e-9, 'single stage');
});
test('Split screen: two opposite threat clusters get one disk each, drones split by cluster size', () => {
  const { w, mk } = miniWorld();
  const L = mk('blue', 'leader', 0); const ds = [0, 1, 2, 3, 4, 5].map((i) => mk('blue', 'drone', 10 + i));
  mk('red', 'locust', 2000); mk('red', 'locust', 2010); mk('red', 'locust', -2000); mk('red', 'locust', -2010);
  const sq = new Squad(w, L); ds.forEach((d) => sq.add(d)); sq.screenSplit = true; sq.setOrder('screen');
  sq._updateScreenSplit(w.hostilesOf('blue'));
  ok(sq.screenAxes.length === 2, `axes ${sq.screenAxes.length}`);
  const xs = ds.map((d) => sq.slotFor(d, new THREE.Vector3()).x);
  ok(xs.filter((x) => Math.abs(x - sq.screenRange) < 1).length === 3
    && xs.filter((x) => Math.abs(x + sq.screenRange) < 1).length === 3, `slots ${xs.map((x) => x.toFixed(0))}`);
  sq.screenSplitMin = 4; sq._updateScreenSplit(w.hostilesOf('blue'));
  ok(sq.screenAxes.length === 0 && !sq._screenGroup.size, 'gate: 3 per disk < 4 → single disk');
  sq.screenSplitMin = 3; sq._updateScreenSplit(w.hostilesOf('blue'));
  ok(sq.screenAxes.length === 2, 'gate: 3 per disk ≥ 3 → split');
  sq.screenSplit = false; sq._updateScreenSplit(w.hostilesOf('blue'));
  ok(sq.screenAxes.length === 0 && !sq._screenGroup.size, 'off → single disk');
});
test('control labels match what is printed on the controller', () => {
  const da = { id: 'Logitech Dual Action (Vendor: 046d Product: c216)', mapping: 'standard' };
  const daRaw = { id: '046d-c216-Logitech Dual Action', mapping: '' };
  const xb = { id: 'Xbox 360 Controller', mapping: 'standard' };
  const stick = { id: 'Thrustmaster T.16000M', mapping: '' };
  const L = (gp, id) => bindingLabel(gp, defaultBindings(gp).buttons[id]);
  for (const gp of [da, daRaw]) {
    ok(L(gp, 'fire') === 'button 2' && L(gp, 'missile') === 'button 3'
      && L(gp, 'targetNearest') === 'button 1' && L(gp, 'targetNext') === 'button 4', `${gp.mapping || 'raw'} face`);
    ok(L(gp, 'yawLeft') === 'button 5' && L(gp, 'throttleUp') === 'button 8'
      && L(gp, 'toggleMap') === 'button 9' && L(gp, 'toggleAssist') === 'button 12', `${gp.mapping || 'raw'} shoulders`);
    ok(L(gp, 'squadAttack') === 'D-pad ↑' && L(gp, 'squadFormUp') === 'D-pad ←' && L(gp, 'squadRecall') === 'D-pad →', `${gp.mapping || 'raw'} D-pad`);
  }
  ok(L(xb, 'fire') === 'A' && L(xb, 'yawLeft') === 'LB' && L(xb, 'throttleUp') === 'RT' && L(xb, 'squadDefend') === 'D-pad ↓', 'xbox');
  ok(L(stick, 'fire') === 'button 1', 'stick buttons numbered from 1');
  ok(bindingLabel(da, defaultBindings(da).buttons.fire, { long: true }).includes('bottom'), 'long form says where');
  ok(controlsRows(da, defaultBindings(da)).find((r) => r[0] === 'Wing orders')[1].includes('cross pad'), 'reference explains the D-pad');
});
test('ship–ship collision: inelastic, momentum conserved, speed-dependent damage', () => {
  const { w, mk } = miniWorld();
  const a = mk('blue', 'leader', 0), b = mk('blue', 'drone', 5); // overlapping (radii 3.5 + 3.5)
  a.velocity.set(50, 0, 0); b.velocity.set(-50, 0, 0);
  const p0 = a.velocity.x * a.flight.p.mass + b.velocity.x * b.flight.p.mass;
  /** @type {any} */
  let hit = null; w.events.on('shipsCollided', (e) => { hit = e; });
  const h0 = a.hull + a.shield;
  w._collideShips();
  near(a.velocity.x * a.flight.p.mass + b.velocity.x * b.flight.p.mass, p0, 1e-6, 'momentum');
  ok(b.velocity.x - a.velocity.x >= -1e-9, 'no longer closing');
  ok(hit && Math.abs(hit.speed - 100) < 1e-9, 'event with closing speed');
  ok(h0 - Math.max(0, a.hull) - a.shield >= Math.min(h0, 51) - 1e-6, 'damage = (100 − 15)·0.6 = 51 (capped by what the ship has)');
  ok(a.position.distanceTo(b.position) >= 7 - 1e-9, 'overlap removed');
});
test('drone safety layer: dodges a collision course, ignores a safe pass, holds fire across the leader', () => {
  const { w, mk } = miniWorld();
  const L = mk('blue', 'leader', 0); L.object.position.set(0, 0, 0);
  const d = mk('blue', 'drone', 0); d.object.position.set(0, 0, 200); d.velocity.set(0, 0, -100); // straight at the leader
  const dc = new DroneController({ world: w }); d.controller = dc;
  const sq = new Squad(w, L); sq.add(d);
  const neutral = () => ({ pitch: 0, yaw: 0, roll: 0, throttle: 0.5, boost: false, firePrimary: true, fireSecondary: false });
  let c = dc._safety(d, neutral());
  ok(dc.safetyActive && (Math.abs(c.pitch) + Math.abs(c.yaw)) > 0.1, 'head-on: dodge');
  ok(!c.firePrimary && dc.holdFires === 1, 'leader dead ahead: hold fire');
  d.object.position.set(300, 0, 200); // parallel track, 300 m abeam: no threat
  c = dc._safety(d, neutral());
  ok(!dc.safetyActive && c.firePrimary, 'safe pass: untouched');
  d.object.position.set(0, 0, 60); d.velocity.set(0, 0, 100); // close but opening
  dc._safety(d, neutral()); ok(!dc.safetyActive, 'receding outside the bubble: no barrier violation');
  sq.safety.enabled = false; d.object.position.set(0, 0, 200); d.velocity.set(0, 0, -100);
  dc._safety(d, neutral()); ok(!dc.safetyActive, 'disabled');
});
test('Threat-aware split: ignores decoys and later waves, splits for big simultaneous groups', () => {
  const setup = (groups) => {
    const { w, mk } = miniWorld();
    const L = mk('blue', 'leader', 0);
    const ds = Array.from({ length: 12 }, (_, i) => mk('blue', 'drone', 10 + i));
    // n locusts in a line from x outward, all flying toward the leader at 120 m/s
    for (const [x, n] of groups) for (let i = 0; i < n; i++) {
      const h = mk('red', 'locust', x + Math.sign(x) * i * 5); h.velocity.set(-Math.sign(x) * 120, 0, 0);
    }
    const sq = new Squad(w, L); ds.forEach((d) => sq.add(d)); sq.screenSplit = true; sq.screenSplitRule = 'threat'; sq.setOrder('screen');
    sq._updateScreenSplit(w.hostilesOf('blue'));
    return sq;
  };
  ok(setup([[1200, 16], [-1200, 3]]).screenAxes.length === 0, 'decoy (3 of 19) ignored → single screen');
  const both = setup([[1200, 10], [-1300, 10]]);
  ok(both.screenAxes.length === 2 && both._screenGroup.size === 12, 'two big groups arriving together → split');
  ok(setup([[800, 10], [-2400, 10]]).screenAxes.length === 0, 'second group ~13 s later → single screen (serve in turn)');
  {
    const sq = setup([[1200, 10], [-1300, 10]]); sq.screenSplitRule = 'proportional';
    sq._updateScreenSplit(sq.world.hostilesOf('blue'));
    ok(sq.screenAxes.length === 2, 'proportional rule unchanged');
  }
});
test('Value-of-drones selector: λ picks urgency split, threat-aware or single screen at the measured breakpoints', () => {
  const { w, mk } = miniWorld();
  const L = mk('blue', 'leader', 0);
  const ds = Array.from({ length: 12 }, (_, i) => mk('blue', 'drone', 10 + i));
  for (const [x, n] of [[1200, 16], [-1300, 3]]) for (let i = 0; i < n; i++) {
    const h = mk('red', 'locust', x + Math.sign(x) * i * 5); h.velocity.set(-Math.sign(x) * 120, 0, 0);
  }
  const sq = new Squad(w, L); ds.forEach((d) => sq.add(d)); sq.screenSplit = true; sq.screenSplitRule = 'value'; sq.setOrder('screen');
  sq.droneValueModel = { ...sq.droneValueModel, breaks: [6.5, 21] };
  const at = (lam) => {   // [policy chosen, disks used] at drone value λ
    sq.droneValue = lam; sq.screenAxes = []; sq._updateScreenSplit(w.hostilesOf('blue'));
    return [sq.valuePolicy(), sq.screenAxes.length];
  };
  const [p0, n0] = at(0); ok(p0 === 'urgency' && n0 === 2, 'λ = 0: urgency split covers the 3-locust decoy too');
  const [p1, n1] = at(10); ok(p1 === 'threat' && n1 === 0, 'λ = 10: threat-aware ignores the decoy → single disk');
  const [p2, n2] = at(30); ok(p2 === 'single' && n2 === 0, 'λ = 30: single screen');
});
test('New-contact split: a group that appears mid-fight gets a disk at once; the same groups present from the start do not', () => {
  const run = (staggered) => {
    const { w, mk } = miniWorld();
    const L = mk('blue', 'leader', 0);
    const ds = Array.from({ length: 12 }, (_, i) => mk('blue', 'drone', 10 + i));
    const group = (x, n) => {
      for (let i = 0; i < n; i++) { const h = mk('red', 'locust', x + Math.sign(x) * i * 5); h.velocity.set(-Math.sign(x) * 120, 0, 0); }
    };
    const sq = new Squad(w, L); ds.forEach((d) => sq.add(d)); sq.screenSplit = true; sq.screenSplitRule = 'threat'; sq.setOrder('screen');
    sq.splitThreat = { ...sq.splitThreat, minShare: 0, minN: 1, horizon: 15, overlap: 6, newContact: 2 };
    group(800, 10);                                  // τ ≈ 6.7 s
    if (!staggered) group(-2400, 10);                // τ ≈ 20 s: outside the 6 s overlap and the 15 s horizon
    sq._updateScreenSplit(w.hostilesOf('blue'));
    if (staggered) { w.time = 5; group(-2400, 10); sq._updateScreenSplit(w.hostilesOf('blue')); }
    return sq.screenAxes.length;
  };
  ok(run(false) === 0, 'both groups visible from the start: the far one waits (single screen)');
  ok(run(true) === 2, 'the far group appears 5 s into the fight: new contact → its own disk');
  {
    const { w, mk } = miniWorld(); const sq = new Squad(w, mk('blue', 'leader', 0));
    ok(sq.splitThreat.newContact === 4, 'on by default with a 4 s grace period (FINDINGS §24)');
  }
});
test('New-axis split: a small group that turns up mid-fight off every known axis gets a disk; on by default for the threat-aware rule', () => {
  const run = (newAxis, dist = 1500) => {
    const { w, mk } = miniWorld();
    const L = mk('blue', 'leader', 0);
    const ds = Array.from({ length: 12 }, (_, i) => mk('blue', 'drone', 10 + i));
    const sq = new Squad(w, L); ds.forEach((d) => sq.add(d)); sq.screenSplit = true; sq.screenSplitRule = 'threat'; sq.setOrder('screen');
    sq.maxAxes = 4; sq.splitThreat = { ...sq.splitThreat, newAxis };
    for (const x of [1200, -1200]) for (let i = 0; i < 10; i++) {
      const h = mk('red', 'locust', x + Math.sign(x) * i * 5); h.velocity.set(-Math.sign(x) * 120, 0, 0);
    }
    sq._updateScreenSplit(w.hostilesOf('blue'));     // first split: the ±x axes are known
    for (let i = 0; i < 4; i++) {                     // 4 locusts at 90° (below the size filter)
      const h = mk('red', 'locust', 0); h.position.set(i * 5, 0, -dist); h.velocity.set(0, 0, 120);
    }
    w.time = 1; sq._updateScreenSplit(w.hostilesOf('blue'));
    return sq.screenAxes.length;
  };
  ok(run(0) === 2, 'off: the small group is filtered out (two disks)');
  ok(run(45) === 3, 'new axis 45°: the group 90° off both known axes gets its own disk');
  ok(run(45, 800) === 2, 'not once its nearest locust is inside 1000 m');
  const { w, mk } = miniWorld(); const sq = new Squad(w, mk('blue', 'leader', 0));
  ok(sq.splitThreat.newAxis === 45, 'on by default at 45° (FINDINGS §37)');
  ok(sq.axesCap === 3, 'proportional split: at most 3 clusters');
  sq.screenSplitRule = 'threat'; ok(sq.axesCap === 4, 'threat-aware split: 4 clusters by default');
  sq.maxAxes = 3; ok(sq.axesCap === 3, 'an explicit maxAxes overrides the default');
  ok(sq.swarmExit === 300, 'swarm-trigger hysteresis on by default at 300 m (FINDINGS §38)');
});
test('Map gate: with minGroups 3 the threat-aware rule splits against three directions but not two; minDrones keeps small wings on one screen', () => {
  const setup = (angles, drones = 12, T = {}) => {
    const { w, mk } = miniWorld();
    const L = mk('blue', 'leader', 0);
    const ds = Array.from({ length: drones }, (_, i) => mk('blue', 'drone', 10 + i));
    // 10 locusts per direction, 1250 m out, flying toward the leader at 120 m/s
    for (const a of angles) for (let i = 0; i < 10; i++) {
      const h = mk('red', 'locust', 0), r = 1250 + i * 5;
      h.object.position.set(Math.cos(a) * r, 0, Math.sin(a) * r);
      h.velocity.set(-Math.cos(a) * 120, 0, -Math.sin(a) * 120);
    }
    const sq = new Squad(w, L); ds.forEach((d) => sq.add(d)); sq.screenSplit = true; sq.screenSplitRule = 'threat'; sq.setOrder('screen');
    Object.assign(sq.splitThreat, T);
    sq._updateScreenSplit(w.hostilesOf('blue'));
    return sq.screenAxes.length;
  };
  const two = [0, Math.PI], three = [0, (2 * Math.PI) / 3, (4 * Math.PI) / 3], map = { minGroups: 3, minDrones: 8 };
  ok(setup(two) === 2 && setup(three) === 3, 'default threat-aware rule: splits for two and for three directions');
  ok(setup(two, 12, map) === 0, 'map gate: two directions → one screen');
  ok(setup(three, 12, map) === 3, 'map gate: three directions → three disks');
  ok(setup(three, 6, map) === 0, 'map gate: fewer than 8 drones → one screen');
  {
    // Latch: once three directions have been seen, a depleted group no longer collapses the split.
    const { w, mk } = miniWorld();
    const L = mk('blue', 'leader', 0);
    const ds = Array.from({ length: 12 }, (_, i) => mk('blue', 'drone', 10 + i));
    const groups = three.map((a) => Array.from({ length: 10 }, (_, i) => {
      const h = mk('red', 'locust', 0), r = 1250 + i * 5;
      h.object.position.set(Math.cos(a) * r, 0, Math.sin(a) * r); h.velocity.set(-Math.cos(a) * 120, 0, -Math.sin(a) * 120);
      return h;
    }));
    const run = (latch) => {
      const sq = new Squad(w, L); ds.forEach((d) => sq.add(d)); sq.screenSplit = true; sq.screenSplitRule = 'threat'; sq.setOrder('screen');
      Object.assign(sq.splitThreat, { minGroups: 3, minDrones: 8, latch });
      sq._updateScreenSplit(w.hostilesOf('blue'));
      const first = sq.screenAxes.length;
      groups[2].forEach((h) => { h.alive = false; });
      sq._updateScreenSplit(w.hostilesOf('blue'));
      groups[2].forEach((h) => { h.alive = true; });
      return [first, sq.screenAxes.length];
    };
    const [a0, a1] = run(false), [b0, b1] = run(true);
    ok(a0 === 3 && a1 === 0, `unlatched: a depleted group collapses the split to one screen (${a0} → ${a1})`);
    ok(b0 === 3 && b1 === 2, `latched: the split continues on the two remaining groups (${b0} → ${b1})`);
  }
});

test('Mid-fight policy switching: setScreenPolicy logs valid changes and ignores unknown or unchanged ones', () => {
  const { w, mk } = miniWorld();
  const sq = new Squad(w, mk('blue', 'leader', 0));
  sq.screenPolicy = 'single';
  w.time = 3;
  ok(sq.setScreenPolicy('urgency') && sq.screenPolicy === 'urgency', 'switch applied');
  ok(!sq.setScreenPolicy('urgency') && !sq.setScreenPolicy('bogus'), 'same or unknown policy ignored');
  ok(sq.policyLog.length === 1 && sq.policyLog[0].from === 'single' && sq.policyLog[0].to === 'urgency' && sq.policyLog[0].t === 3, 'logged');
});

test('Track picture (OODA sensor model): scanned every trackPeriod s, extrapolated at constant velocity, new contacts invisible until the next scan', () => {
  const { w, mk } = miniWorld();
  const L = mk('blue', 'leader', 0);
  const sq = new Squad(w, L);
  sq.trackPeriod = 1;
  const a = mk('red', 'locust', 1000); a.velocity.set(-100, 0, 0);
  let pic = sq._picture(w.hostilesOf('blue'));
  ok(pic.length === 1 && pic[0].position.x === 1000 && pic[0].ref === a, 'first scan at t = 0');
  w.tick++; w.time = 0.5; a.object.position.x = 950;
  const b = mk('red', 'locust', 1200);
  pic = sq._picture(w.hostilesOf('blue'));
  ok(pic.length === 1 && Math.abs(pic[0].position.x - 950) < 1e-9, 'between scans: track extrapolated (1000 − 100·0.5 = 950); new locust not yet seen');
  w.tick++; w.time = 1.0;
  pic = sq._picture(w.hostilesOf('blue'));
  ok(pic.length === 2 && pic.some((t) => t.ref === b), 'next scan picks up the new locust');
  a.destroy(null); w.tick++;
  ok(sq._picture(w.hostilesOf('blue')).every((t) => t.ref !== a), 'tracks of destroyed ships are dropped');
  const sq0 = new Squad(w, L);
  ok(sq0._picture(w.hostilesOf('blue')).every((h) => h.kind), 'trackPeriod 0: the true ships themselves');
});

test('Sensor picture: trackRange limits split clustering; sensorDelay hides a locust until its own delay has passed', () => {
  const setup = () => {
    const { w, mk } = miniWorld();
    const L = mk('blue', 'leader', 0);
    const ds = Array.from({ length: 12 }, (_, i) => mk('blue', 'drone', 10 + i));
    const sq = new Squad(w, L); ds.forEach((d) => sq.add(d)); sq.screenSplit = true; sq.setOrder('screen');
    // two groups of 10 in opposite directions, 1000 m and 3000 m out (proportional split rule)
    for (const x of [1000, -3000]) for (let i = 0; i < 10; i++) mk('red', 'locust', x + Math.sign(x) * i * 5);
    return { w, sq };
  };
  { const { sq } = setup(); ok(sq.trackRange === 2500 && sq.sensorDelay === 0, 'defaults: 2500 m, instant detection'); }
  { const { w, sq } = setup(); sq._updateScreenSplit(w.hostilesOf('blue')); ok(sq.screenAxes.length === 0, 'the 3 km group is beyond 2500 m: one screen'); }
  {
    const { w, sq } = setup(); sq.trackRange = 4000; sq.contactRange = 4000;
    sq._updateScreenSplit(w.hostilesOf('blue')); ok(sq.screenAxes.length === 2, 'trackRange 4000 m: both groups clustered');
  }
  {
    const { w, sq } = setup(); sq.trackRange = 4000; sq.contactRange = 4000; sq.sensorDelay = 5;
    sq._updateScreenSplit(w.hostilesOf('blue')); ok(sq.screenAxes.length === 0, 'sensorDelay 5 s: nothing detected at first sight');
    w.time = 200; sq._updateScreenSplit(w.hostilesOf('blue')); ok(sq.screenAxes.length === 2, 'long after: every locust detected');
  }
});

test('Value-of-drones selector, four bands: between threat-aware and single screen, split only for groups arriving within 2 s', () => {
  const setup = (groups, lam) => {
    const { w, mk } = miniWorld();
    const L = mk('blue', 'leader', 0);
    const ds = Array.from({ length: 12 }, (_, i) => mk('blue', 'drone', 10 + i));
    // n locusts in a line from x outward, all flying toward the leader at 120 m/s
    for (const [x, n] of groups) for (let i = 0; i < n; i++) {
      const h = mk('red', 'locust', x + Math.sign(x) * i * 5); h.velocity.set(-Math.sign(x) * 120, 0, 0);
    }
    const sq = new Squad(w, L); ds.forEach((d) => sq.add(d)); sq.screenSplit = true; sq.screenSplitRule = 'value'; sq.setOrder('screen');
    sq.droneValueModel = { ...sq.droneValueModel, breaks: [6.5, 18, 47], narrowOverlap: 2 }; sq.droneValue = lam;
    sq._updateScreenSplit(w.hostilesOf('blue'));
    return sq;
  };
  const together = [[1200, 10], [-1300, 10]], staggered = [[1200, 10], [-1700, 10]]; // τ ≈ 10 / 10.8 s and 10 / 14.2 s
  ok(setup(together, 30).valuePolicy() === 'narrow', 'λ = 30 is in the narrow band');
  ok(setup(together, 30).screenAxes.length === 2, 'narrow: groups arriving < 2 s apart → split');
  ok(setup(staggered, 30).screenAxes.length === 0, 'narrow: second group ~4 s later → single screen');
  ok(setup(staggered, 10).screenAxes.length === 2, 'threat-aware (λ = 10): ~4 s apart is within its 6 s window → split');
  ok(setup(together, 50).valuePolicy() === 'single' && setup(together, 50).screenAxes.length === 0, 'λ = 50: single screen');
  { const sq = setup(together, 30); sq.droneValueModel.breaks = [6.5, 21]; ok(sq.valuePolicy() === 'single', 'two breaks → the earlier three-way selector'); }
});
test('Value-of-drones threshold rule (ablation): threshold n* = (λ·c0 − a0)/(a − λ·c1); λ = 0 covers every group, large λ keeps one screen', () => {
  const setup = (groups, lam) => {
    const { w, mk } = miniWorld();
    const L = mk('blue', 'leader', 0);
    const ds = Array.from({ length: 12 }, (_, i) => mk('blue', 'drone', 10 + i));
    // n locusts in a line from x outward, all flying toward the leader at 120 m/s
    for (const [x, n] of groups) for (let i = 0; i < n; i++) {
      const h = mk('red', 'locust', x + Math.sign(x) * i * 5); h.velocity.set(-Math.sign(x) * 120, 0, 0);
    }
    const sq = new Squad(w, L); ds.forEach((d) => sq.add(d)); sq.screenSplit = true; sq.screenSplitRule = 'valueThreshold';
    sq.droneValueModel = { a0: 0, a: 1, c0: 1, c1: 0.1 }; sq.droneValue = lam; sq.setOrder('screen');
    sq._updateScreenSplit(w.hostilesOf('blue'));
    return sq;
  };
  { const sq = setup([], 5); near(sq._valueThreshold(), 10, 1e-9); sq.droneValue = 10; ok(sq._valueThreshold() === Infinity, 'a ≤ λ·c1 → never cover'); sq.droneValue = 0; ok(sq._valueThreshold() === 1, 'λ = 0 → cover all'); sq.droneValueModel = { a0: -4, a: 1, c0: 1, c1: 0 }; sq.droneValue = 2; near(sq._valueThreshold(), 6, 1e-9); }
  ok(setup([[1200, 16], [-1300, 3]], 0).screenAxes.length === 2, 'λ = 0: even a 3-locust group gets a disk');
  ok(setup([[1200, 16], [-1300, 3]], 5).screenAxes.length === 0, 'λ = 5 (n* = 10): 3-locust group not worth a disk → single screen');
  ok(setup([[1200, 12], [-1300, 12]], 5).screenAxes.length === 2, 'λ = 5: two 12-locust groups → split');
  ok(setup([[800, 12], [-2400, 12]], 5).screenAxes.length === 2, 'no timing filter: a later wave still gets a disk');
  ok(setup([[1200, 12], [-1300, 12]], 50).screenAxes.length === 0, 'large λ → single screen');
});
test('Re-tasking delay: a drone keeps its old task for τ s (no fire); same-order changes and switching back cost nothing', () => {
  const { w, mk } = miniWorld();
  const L = mk('blue', 'leader', 0), d = mk('blue', 'drone', 50);
  const sq = new Squad(w, L); sq.add(d); sq.retaskDelay = 3;
  const brief = (order) => { sq.order = order; sq.version++; d.belief = sq.message; };
  const tick = (t) => { w.time = t; sq._updateTasks(); };
  brief('defend'); tick(0); ok(sq.orderOf(d) === 'defend' && !sq.isRetasking(d), 'initial task');
  brief('attack'); tick(1); ok(sq.orderOf(d) === 'defend' && sq.isRetasking(d), 'still on old task while re-tasking');
  sq.focus = L; sq.version++; d.belief = sq.message; tick(2); ok(sq.orderOf(d) === 'defend' && sq.retasks === 1, 'new details of the pending order: clock not restarted');
  tick(4.01); ok(sq.orderOf(d) === 'attack' && !sq.isRetasking(d), 'new task after τ');
  brief('screen'); tick(5); brief('attack'); tick(5.5); ok(sq.orderOf(d) === 'attack' && !sq.isRetasking(d) && sq.retasks === 2, 'switching back before it took effect: no cost');
  sq.retaskDelay = 0; brief('defend'); ok(sq.orderOf(d) === 'defend', 'τ = 0: belief used directly');
});
test('Adaptive override hold: re-issuing a reverted order doubles the hold, letting it go halves it; bounded; off = fixed', () => {
  const { w, mk } = miniWorld();
  const L = mk('blue', 'leader', 0); mk('blue', 'drone', 50);
  const sq = new Squad(w, L); sq.add(w.ships[1]); sq.autonomy = 'adaptive'; sq.holdAdapt.enabled = true; sq.holdNow = 10;
  const revert = (t, to) => { w.time = t; sq._opOrder = sq.order; sq.overrideTimer = 0; sq._recommend = () => ({ order: to, focus: null }); sq._automate(); };
  sq.setOrder('attack'); sq.command('squadDefend'); ok(sq.order === 'defend' && sq.overrideTimer === 10, 'operator order holds for holdNow');
  revert(10, 'screen'); ok(sq.order === 'screen' && sq._reverted && sq._reverted.order === 'defend', 'automation reverted the operator order');
  w.time = 14; sq.command('squadDefend'); ok(sq.holdNow === 20 && sq.overrideTimer === 20 && sq.holdStats.insist === 1, 'insist → hold × 2, applied to this command');
  revert(40, 'screen'); w.time = 51; sq.step(0); ok(sq.holdNow === 10 && sq.holdStats.noise === 1, 'not re-issued within 10 s → hold ÷ 2');
  for (let k = 0; k < 4; k++) { sq.command('squadAttack'); revert(100 + 20 * k, 'screen'); w.time = 111 + 20 * k; sq.step(0); }
  ok(sq.holdNow === 2.5, `bounded below at 2.5 (got ${sq.holdNow})`);
  sq.command('squadAttack'); revert(300, 'screen'); w.time = 302; sq.command('squadDefend'); sq.command('squadDefend'); w.time = 305; sq.command('squadAttack');
  ok(sq.holdNow === 5, 'a two-press order in between is not evidence; the re-issue counts');
  const sq2 = new Squad(w, L); sq2.overrideHold = 20; sq2.command('squadAttack'); ok(sq2.overrideTimer === 20 && !sq2._reverted, 'disabled: fixed hold');
});
test('control activity: reversal rate and RMS of a known stick signal', () => {
  // 1 Hz square-ish wave on pitch for 60 s → 2 reversals per second → 120 /min
  const c = []; for (let i = 0; i < 3600; i++) c.push([Math.sin(2 * Math.PI * i / 60) > 0 ? 0.8 : -0.8, 0, 0, 0.5, 0, 0, 0]);
  const a = controlActivity(c);
  near(a.pitchRms, 0.8, 1e-9); ok(Math.abs(a.pitchRevPerMin - 120) <= 2, `rev ${a.pitchRevPerMin}`);
  ok(a.rollRevPerMin === 0 && a.activity === 1);
});
test('fmtDistance metric', () => { ok(fmtDistance(850) === '850 m'); ok(fmtDistance(1240) === '1.24 km'); ok(fmtDistance(12500) === '12.5 km'); });

// ---------- input
test('deadzone and axis shaping', () => {
  ok(applyDeadzone(0.05, 0.1) === 0);
  near(applyDeadzone(1, 0.1), 1);
  near(applyDeadzone(-0.55, 0.1), -0.5);
  near(shapeAxis(1, { invert: true, deadzone: 0, expo: 0 }), -1);
  ok(Math.abs(shapeAxis(0.5, { deadzone: 0, expo: 1 })) < 0.2, 'expo softens center');
  ok(shapeAxis(NaN) === 0);
});
test('throttle shaping maps -1..1 to 0..1', () => {
  ok(shapeThrottle(-1) === 0); ok(shapeThrottle(1) === 1);
  near(shapeThrottle(0, { deadzone: 0 }), 0.5);
  ok(shapeThrottle(-1, { invert: true }) === 1);
});
test('button bindings: button and axis-direction (hat)', () => {
  const gp = { buttons: [{ pressed: false, value: 0 }, { pressed: true, value: 1 }], axes: [0, -1] };
  ok(readButtonBinding(gp, { kind: 'button', index: 1 }) === 1);
  ok(readButtonBinding(gp, { kind: 'button', index: 0 }) === 0);
  ok(readButtonBinding(gp, { kind: 'axis', index: 1, dir: -1 }) === 1);
  ok(readButtonBinding(gp, { kind: 'axis', index: 1, dir: 1 }) === 0);
});
test("Firefox's partial Dual Action mapping: squad attack/defend on D-pad up/down (axis 3), head look up/down off, labelled D-pad", () => {
  const ff = { id: '046d-c216-Logitech Logitech Dual Action', mapping: 'standard' };
  const b = defaultBindings(ff);
  ok(b.buttons.squadAttack.kind === 'axis' && b.buttons.squadAttack.index === 3 && b.buttons.squadAttack.dir === -1, 'attack = D-pad up');
  ok(b.buttons.squadDefend.index === 3 && b.buttons.squadDefend.dir === 1, 'defend = D-pad down');
  ok(b.buttons.squadFormUp === null && b.buttons.squadRecall === null && b.axes.lookY === null, 'form up / recall unbound, head look up/down off');
  ok(b.buttons.fire.index === 0 && b.axes.lookX.index === 2, 'rest of the standard layout kept');
  ok(/D-pad/.test(bindingLabel(ff, b.buttons.squadAttack)), `label: ${bindingLabel(ff, b.buttons.squadAttack)}`);
  const chrome = defaultBindings({ id: 'Logitech Dual Action (STANDARD GAMEPAD Vendor: 046d Product: c216)', mapping: 'standard' });
  ok(chrome.buttons.squadAttack.kind === 'button' && chrome.buttons.squadAttack.index === 12, "Chrome's correct mapping unchanged (D-pad = buttons 12–15)");
});

test('default profiles: Dual Action raw, standard, flight stick', () => {
  const da = defaultBindings({ id: 'Logitech Dual Action (Vendor: 046d Product: c216)', mapping: '' });
  ok(da.buttons.fire.index === 1 && da.buttons.throttleUp.index === 7 && da.buttons.yawLeft.index === 4, 'dual action raw');
  const st = defaultBindings({ id: 'x', mapping: 'standard' });
  ok(st.buttons.fire.index === 0 && st.axes.pitch.index === 1 && st.axes.lookX.index === 2
    && st.buttons.toggleMap.index === 8 && st.buttons.toggleAssist.index === 11, 'standard');
  const js = defaultBindings({ id: 'Some HOTAS', mapping: '' });
  ok(js.buttons.fire.index === 0 && js.axes.throttle.index === 3 && js.axes.yaw.index === 2, 'stick');
});

// ---------- physics / control
test("Newton's 1st law: assist off + zero throttle coasts", () => {
  const fm = new FlightModel(params()); fm.assist = false;
  const o = new THREE.Object3D();
  fm.velocity.set(10, -5, 20);
  run(fm, o, zero, 2);
  near(fm.velocity.x, 10, 1e-9); near(fm.velocity.z, 20, 1e-9);
  near(o.position.x, 20, 1e-6); near(o.position.y, -10, 1e-6);
});
test('assist tracks commanded speed along nose', () => {
  const fm = new FlightModel(params()); const o = new THREE.Object3D();
  run(fm, o, { ...zero, throttle: 0.5 }, 6);
  near(fm.velocity.z, -50, 0.5, 'vz'); near(fm.velocity.x, 0, 1e-6);
});
test('acceleration respects main engine limit (a = F/m)', () => {
  const fm = new FlightModel(params()); const o = new THREE.Object3D();
  fm.step(o, { ...zero, throttle: 1 }, 1 / 60);
  near(fm.acceleration.length(), 40, 1e-6);
});
test('rate controller converges to commanded pitch rate', () => {
  const fm = new FlightModel(params()); const o = new THREE.Object3D();
  run(fm, o, { ...zero, pitch: 1 }, 2);
  near(fm.angularVelocity.x, 1.5, 1e-3);
});
test('torque saturation limits angular acceleration', () => {
  const fm = new FlightModel(params()); const o = new THREE.Object3D();
  fm.step(o, { ...zero, roll: 1 }, 0.01);
  near(Math.abs(fm.angularVelocity.z), 0.1, 1e-9); // 10 rad/s² * 0.01 s
});
test('first-order attitude integration: 90° pitch', () => {
  const fm = new FlightModel(params()); const o = new THREE.Object3D();
  fm.angularVelocity.set(Math.PI / 2, 0, 0);
  const p = { ...params(), rateGain: 0 }; fm.p = p; // hold rate
  run(fm, o, zero, 1, 240);
  const f = new THREE.Vector3(0, 0, -1).applyQuaternion(o.quaternion);
  near(f.y, 1, 1e-3, 'nose points up');
});
test('controls convention: +yaw turns nose right, +roll rolls right', () => {
  const fm = new FlightModel(params()); const o = new THREE.Object3D();
  run(fm, o, { ...zero, yaw: 1 }, 0.5);
  ok(new THREE.Vector3(0, 0, -1).applyQuaternion(o.quaternion).x > 0.1, 'nose right');
  const fm2 = new FlightModel(params()); const o2 = new THREE.Object3D();
  run(fm2, o2, { ...zero, roll: 1 }, 0.5);
  ok(new THREE.Vector3(1, 0, 0).applyQuaternion(o2.quaternion).y < -0.1, 'right wing down');
});
test('G-limiter caps total acceleration', () => {
  const p = makeFlightParams({
    mass: 1000, inertia: [1, 1, 1], maxSpeed: 1000, boostMultiplier: 1, accel: 200, retro: 200, lateral: 200,
    pitchRate: 1, yawRate: 1, rollRate: 1, angAccel: [1, 1, 1], gLimit: 5,
  });
  const fm = new FlightModel(p); const o = new THREE.Object3D();
  fm.velocity.set(300, 0, 0);
  fm.step(o, { ...zero, throttle: 1 }, 1 / 60);
  ok(fm.gLoad <= 5.0001, `g ${fm.gLoad}`);
});
test('pilot: strain builds above tolerance, G-LOC, recovery', () => {
  const pl = new Pilot({ tolerance: 6, onsetTau: 6, glocDuration: 4 });
  const f = new THREE.Vector3(0, 8 * 9.81 * 1000, 0); // 8 g positive
  let gloc = false, t = 0;
  while (!gloc && t < 10) { gloc = pl.step(f, 1000, 1 / 60) === 'gloc'; t += 1 / 60; }
  ok(gloc, 'reached G-LOC'); near(t, 3, 0.05, 'time to G-LOC'); // excess 2 g, tau 6 -> 3 s
  ok(!pl.conscious);
  const none = new THREE.Vector3();
  for (let i = 0; i < 4.1 * 60; i++) pl.step(none, 1000, 1 / 60);
  ok(pl.conscious, 'wakes up');
  const eyeballsIn = new THREE.Vector3(0, 0, -9 * 9.81 * 1000); // 9 g forward
  pl.reset(); for (let i = 0; i < 600; i++) pl.step(eyeballsIn, 1000, 1 / 60);
  ok(pl.strain === 0, 'forward G well tolerated');
});
test('config sanity', () => {
  ok(CONFIG.player.flight.gLimit === 9);
  ok(CONFIG.difficulty.trainee.enemyDamage < 1);
  ok(clamp(5, 0, 1) === 1);
});

const out = document.getElementById('out');
let pass = 0, fail = 0;
for (const [name, good, err] of results) {
  const d = document.createElement('div');
  d.className = good ? 'pass' : 'fail';
  d.textContent = `${good ? 'PASS' : 'FAIL'} ${name}${err ? ' — ' + err : ''}`;
  out.append(d);
  good ? pass++ : fail++;
}
const r = document.createElement('pre'); r.id = 'result'; r.textContent = `RESULT: ${pass} passed, ${fail} failed`;
document.body.append(r);
