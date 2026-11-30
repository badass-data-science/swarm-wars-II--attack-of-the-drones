// Swarm Lab page: runs headless experiments (a grid of cells × seeds), shows a results table and chart,
// and leaves machine-readable results in hidden <pre> elements for scripts/lab.sh:
//   #labresult  per-cell summaries      #labpaired  every cell vs the first (paired by seed)
//   #labtrials  one compact row per trial (LAB_TRIALS=file in scripts/lab.sh saves it)
// The design comes from the form, prefilled from the URL query (see README "Swarm Lab").
import { createTrial, summarize, SWEEPABLE, pairedCompare } from '../src/research/Experiment.js';

/** @type {(id: string) => any} the page element with this id (form fields, buttons, canvas, tables) */
const $ = (id) => document.getElementById(id);
const q = new URLSearchParams(location.search);

// Offer every SWEEPABLE parameter in the sweep menu (so new parameters can't be silently dropped).
for (const [k, v] of Object.entries(SWEEPABLE)) {
  if (![...$('sweepParam').options].some((o) => o.value === k)) $('sweepParam').append(new Option(v.label, k));
}
if (q.has('sweepParam') && q.get('sweepParam') && !SWEEPABLE[q.get('sweepParam')]) {
  throw new Error(`unknown sweepParam ${q.get('sweepParam')}`);
}
// Prefill the form from the query string.
const FORM_KEYS = ['drones', 'orders', 'comms', 'seeds', 'raiders', 'locusts', 'rskill', 'lskill', 'maxTime', 'sweepParam', 'sweepValues'];
for (const k of FORM_KEYS) if (q.has(k)) $(k).value = q.get(k);

let trials = [];   // results of the current run, one per (cell, seed)

// ?set=key:value,...: hold SWEEPABLE parameters fixed for every cell (applied before the sweep).
/** @type {[string, any][]} ?set=key:value pairs held fixed in every cell */
const FIXED = (q.get('set') || '')
  .split(',')
  .map((kv) => kv.split(':'))
  .filter(([k, v]) => SWEEPABLE[k] && Number.isFinite(parseFloat(v)))
  .map(([k, v]) => [k, parseFloat(v)]);

// ?seedBase=N: trial seeds are N+1 … N+seeds (default 1000; use another base for out-of-sample runs).
const SEED_BASE = q.has('seedBase') ? parseInt(q.get('seedBase'), 10) : 1000;
// ?seedStride=K: seeds base + K, base + 2K, … (spread-out seeds instead of consecutive ones).
// ?seedOrder=reverse: run the seeds in reverse order (results must not depend on run order).
const SEED_STRIDE = q.has('seedStride') ? parseInt(q.get('seedStride'), 10) : 1;
const seedOf = (s) => (SEED_BASE + s * SEED_STRIDE) >>> 0;
const seedIdx = (n) => {
  const a = Array.from({ length: n }, (_, i) => i + 1);
  return q.get('seedOrder') === 'reverse' ? a.reverse() : a;
};

/** Experiment design read from the form: lists of drone counts, orders and comms, sweep values, etc. */

function design() {
  return {
    drones: $('drones').value.split(',').map((x) => parseInt(x, 10)).filter((x) => x >= 0),
    orders: $('orders').value.split(',').map((x) => x.trim()).filter(Boolean),
    comms: $('comms').value.split(',').map((x) => x.trim()).filter(Boolean),
    seeds: parseInt($('seeds').value, 10),
    raiders: parseInt($('raiders').value, 10),
    locusts: parseInt($('locusts').value, 10),
    raiderSkill: parseFloat($('rskill').value),
    leaderSkill: parseFloat($('lskill').value),
    maxTime: parseFloat($('maxTime').value),
    withAsteroids: $('asteroids').checked,
    sweepParam: $('sweepParam').value,
    sweepValues: $('sweepValues').value.split(',').map(parseFloat).filter(Number.isFinite),
  };
}

/** Run one trial to the end, yielding to the browser between 1200-tick chunks; returns its result. */
async function play(opts) {
  const tr = createTrial(opts);
  while (!tr.step(1200)) await new Promise((r) => setTimeout(r, 0));
  return tr.result();
}

/** The few result fields the branch and open-loop modes keep per run. */
const briefRow = (r) => ({
  outcome: r.outcome, time: +r.time.toFixed(2), leaderDamage: +r.leaderDamage.toFixed(2),
  dronesLost: r.dronesLost, overrides: r.overrides,
});

/** The first cell of the design (first drone count, order and comms) at one seed, with ?set applied. */
function baseCase(d, s) {
  const base = { ...d, drones: d.drones[0], order: d.orders[0], comms: d.comms[0], seed: seedOf(s) };
  for (const [k, v] of FIXED) SWEEPABLE[k].apply(base, v);
  return base;
}

/** Put a hidden <pre id=...> with JSON text on the page for scripts/lab.sh to extract. */
function emitHidden(id, value) {
  const pre = document.createElement('pre');
  pre.id = id; pre.style.display = 'none'; pre.textContent = JSON.stringify(value);
  document.body.append(pre);
}

const elapsed = (t0) => `${((performance.now() - t0) / 1000).toFixed(1)} s`;

/**
 * ?branchOverrides=1: counterfactual trust calibration. For every seed, run the factual
 * engagement, then re-run it once per override k and arm (?branchArms=suppress,5 by
 * default), changing only that override: 'suppress' = it is never issued; a number = it
 * holds that many seconds. Determinism makes each re-run an exact branch at the override.
 * Rows (k = −1 for the factual run) go to the hidden labtrials element.
 */
async function runBranches(d) {
  const arms = (q.get('branchArms') || 'suppress,5').split(',').map((a) => (a === 'suppress' ? a : parseFloat(a)));
  const rows = [];
  const t0 = performance.now();
  for (const s of seedIdx(d.seeds)) {
    const base = baseCase(d, s);
    const f = await play(base);
    rows.push({ seed: base.seed, k: -1, arm: null, ...briefRow(f), log: f.overrideLog });
    for (const ev of f.overrideLog) {
      for (const arm of arms) {
        const r = await play({ ...base, overrideArms: { [ev.k]: arm } });
        rows.push({ seed: base.seed, k: ev.k, arm, ...briefRow(r), event: ev });
      }
    }
    $('progress').textContent = `seed ${s}/${d.seeds}, ${rows.length} runs (${elapsed(t0)})`;
  }
  $('progress').textContent += '  — done';
  emitHidden('labtrials', rows);
}

/**
 * ?openLoop=1: open-loop counterfactuals, as available for a human study replay. For every
 * seed, run the factual engagement while recording the leader's controls, then replay it
 * with those controls open-loop (the pilot cannot react) and the operator's recorded orders
 * re-issued at the same ticks: arm 'ignore' = no orders; a number = every order held that
 * many seconds (?olArms=ignore,5,20; 20 reproduces the factual run exactly).
 */
async function runOpenLoop(d) {
  const arms = (q.get('olArms') || 'ignore,5,20').split(',').map((a) => (a === 'ignore' ? a : parseFloat(a)));
  const rows = [];
  const t0 = performance.now();
  for (const s of seedIdx(d.seeds)) {
    const base = baseCase(d, s);
    const f = await play({ ...base, recordLeader: true });
    rows.push({ seed: base.seed, arm: 'factual', ...briefRow(f), ticks: f.leaderControls.length });
    const script = f.overrideLog.map((e) => ({ tick: e.tick, cmds: e.cmds }));
    for (const arm of arms) {
      const r = await play({
        ...base,
        overrideOperator: 'none',          // the operator's orders are replayed from the script instead
        leaderControls: f.leaderControls,  // pilot inputs replayed open-loop
        scriptedCommands: arm === 'ignore' ? [] : script,
        scriptedHold: arm === 'ignore' ? null : arm,
      });
      rows.push({ seed: base.seed, arm, ...briefRow(r) });
    }
    $('progress').textContent = `seed ${s}/${d.seeds}, ${rows.length} runs (${elapsed(t0)})`;
  }
  $('progress').textContent += '  — done';
  emitHidden('labtrials', rows);
}

/**
 * ?tempoShift=-4,-2,0,2,4: value of tempo (FINDINGS §31). For every seed, run the factual engagement and
 * note when the automation first ordered the screen (t0), then re-run it with only that decision moved to
 * t0 + Δt for each Δt (negative = earlier). Δt = 0 must reproduce the factual run exactly.
 */
async function runTempo(d) {
  const shifts = (q.get('tempoShift') || '-4,-2,0,2,4').split(',').map(parseFloat).filter(Number.isFinite);
  const rows = [];
  const t0w = performance.now();
  for (const s of seedIdx(d.seeds)) {
    const base = baseCase(d, s);
    const f = await play(base);
    const t0 = f.ooda && f.ooda.order;
    rows.push({ seed: base.seed, dt: null, t0, ...briefRow(f), ooda: f.ooda, decisions: f.decisions });
    if (t0 === null || t0 === undefined) continue;
    for (const dt of shifts) {
      const r = await play({ ...base, screenAt: Math.max(0, t0 + dt) });
      rows.push({ seed: base.seed, dt, t0, ...briefRow(r), ooda: r.ooda });
    }
    $('progress').textContent = `seed ${s}/${d.seeds}, ${rows.length} runs (${elapsed(t0w)})`;
  }
  $('progress').textContent += '  — done';
  emitHidden('labtrials', rows);
}

/**
 * ?criticality=3: decision criticality (FINDINGS §32). For every seed, run the factual engagement and list
 * the automation's decisions; then re-run it once per decision k with only that decision held back by the
 * given number of seconds (the automation then decides afresh). A hold of 0 s reproduces the factual run.
 */
async function runCriticality(d) {
  const hold = parseFloat(q.get('criticality')) || 0;
  const rows = [];
  const t0w = performance.now();
  for (const s of seedIdx(d.seeds)) {
    const base = baseCase(d, s);
    const f = await play(base);
    rows.push({ seed: base.seed, k: 0, ...briefRow(f), decisions: f.decisions });
    for (let k = 1; k <= f.decisions.length; k++) {
      const dk = f.decisions[k - 1];
      const r = await play({ ...base, delayDecision: { k, until: dk.t + hold } });
      rows.push({ seed: base.seed, k, from: dk.from, to: dk.to, tk: dk.t, hold, ...briefRow(r) });
    }
    $('progress').textContent = `seed ${s}/${d.seeds}, ${rows.length} runs (${elapsed(t0w)})`;
  }
  $('progress').textContent += '  — done';
  emitHidden('labtrials', rows);
}

/** Mean wing order parameters over the 1 Hz samples of a trial (null if the wing was never sampled). */
function wingMeans(w) {
  if (!w.samples) return null;
  const m = (x, digits) => +(x / w.samples).toFixed(digits);
  return { polarization: m(w.polarization, 3), milling: m(w.milling, 3), dispersion: m(w.dispersion, 1), nnd: m(w.nnd, 1), alive: m(w.alive, 2) };
}

/** Per-locust-group diagnostic of a trial (analysis/staggered_diag.py), rounded; undefined if there were no groups. */
function diagRow(diag) {
  if (!diag || !diag.groups.length) return undefined;
  return {
    dmgRaider: +diag.dmgRaider.toFixed(1),
    dmgOther: +diag.dmgOther.toFixed(1),
    // cover = mean screening drones on the group's bearing while inbound; the running sums are dropped.
    groups: diag.groups.map((g) => ({ ...g, dmg: +g.dmg.toFixed(1), cover: g.coverN ? +(g.coverSum / g.coverN).toFixed(2) : null, coverSum: undefined, coverN: undefined })),
  };
}

/** One compact per-trial row for #labtrials. Field order is part of the output format; keep it. */
function trialRow(t) {
  return {
    drones: t.cellDrones, order: t.order, comms: t.comms, sweep: t.sweep, seed: t.seed,
    outcome: t.outcome, time: +t.time.toFixed(2), leaderDamage: +t.leaderDamage.toFixed(2),
    dronesLost: t.dronesLost, raidersKilled: t.raidersKilled, killsByDrones: t.killsByDrones,
    overrides: t.overrides, orderChanges: t.orderChanges, retasks: t.retasks, autoDecisions: t.autoDecisions,
    orderTime: t.orderTime, holdEnd: t.holdEnd, holdInsist: t.holdInsist, holdNoise: t.holdNoise,
    killsByLeader: t.killsByLeader, policySwitches: t.policySwitches,
    wing: wingMeans(t.wing),
    diag: diagRow(t.diag),
    ooda: q.has('ooda') ? t.ooda : undefined,   // OODA phase timestamps, on request (?ooda=1)
    feintAt: t.feintAt ?? undefined,
    raiderDeaths: q.has('mech') ? t.raiderDeaths : undefined,   // where raiders died, on request (?mech=1)
    forwardUpdates: q.has('mech') ? t.forwardUpdates : undefined,
    decisions: q.has('mech') ? t.decisions : undefined,
    newAxisUpdates: t.newAxisUpdates ?? undefined,   // split updates with a new-axis contact (FINDINGS §36)
  };
}

/** All cells of the design: sweep value × drone count × order × comms (one order/comms cell for 0 drones). */
function designCells(d) {
  const cells = [];
  const sweep = d.sweepParam && d.sweepValues.length ? d.sweepValues : [null];
  for (const sv of sweep) {
    for (const drones of d.drones) {
      for (const order of drones ? d.orders : [d.orders[0]]) {
        for (const comms of drones ? d.comms : [d.comms[0]]) cells.push({ drones, order, comms, sweep: sv });
      }
    }
  }
  return cells;
}

async function run() {
  const d = design();
  if (q.has('branchOverrides')) { await runBranches(d); return; }
  if (q.has('openLoop')) { await runOpenLoop(d); return; }
  if (q.has('tempoShift')) { await runTempo(d); return; }
  if (q.has('criticality')) { await runCriticality(d); return; }
  trials = [];
  const cells = designCells(d);
  const total = cells.length * d.seeds;
  const t0 = performance.now();
  let i = 0;
  for (const cell of cells) {
    for (const s of seedIdx(d.seeds)) {
      const opts = { ...d, ...cell, seed: seedOf(s) };
      for (const [k, v] of FIXED) SWEEPABLE[k].apply(opts, v);
      if (cell.sweep !== null) SWEEPABLE[d.sweepParam].apply(opts, cell.sweep);
      trials.push({ ...(await play(opts)), sweep: cell.sweep, cellDrones: cell.drones });
      i++;
      $('progress').textContent = `trial ${i}/${total}  (${elapsed(t0)})`;
    }
    render(cells, d);
  }
  $('progress').textContent += '  — done';
  renderPaired(cells);
  $('csv').disabled = $('json').disabled = false;
  emitHidden('labresult', cells.map((c) => ({ ...c, ...summarize(cellTrials(c)) })));
  // Compact per-trial rows (for analyses that need paired per-seed data, e.g. scripts/lab.sh with LAB_TRIALS=file).
  emitHidden('labtrials', trials.map(trialRow));
}

/** Link that opens the game spectating this condition's first seed. */
function watchURL(c, d) {
  const q = new URLSearchParams({
    spectate: '', seed: '1001', drones: c.drones, order: c.order, comms: c.comms,
    raiders: d.raiders, locusts: d.locusts, rskill: d.raiderSkill, lskill: d.leaderSkill, maxTime: d.maxTime,
  });
  for (const [k, v] of FIXED) q.set(k, v);
  if (c.sweep !== null && d.sweepParam) q.set(d.sweepParam, c.sweep);
  return `../index.html?${q.toString()}`;
}

const pct = (x) => `${Math.round(x * 100)}%`;
const f1 = (x) => (Number.isFinite(x) ? x.toFixed(1) : '—');

/** Results table (one row per cell with data) and the win-rate chart, redrawn after each cell. */
function render(cells, d) {
  const rows = cells.map((c) => ({ c, s: summarize(cellTrials(c)) })).filter((r) => r.s.n);
  const sweepHead = d.sweepParam && d.sweepValues.length ? `<th>${d.sweepParam}</th>` : '';
  const head = `<tr><th>drones</th><th>order</th><th>comms</th>${sweepHead}<th>n</th><th>win</th><th>95% CI</th><th>loss</th>`
    + '<th>t-win (s)</th><th>drones lost</th><th>leader dmg</th><th>drone kill share</th><th>G-LOCs</th></tr>';
  const watch = (c) => `<a style="color:#79c9ff" target="_blank" title="watch seed 1001 of this condition in 3D" href="${watchURL(c, d)}">▶</a>`;
  const row = ({ c, s }) => `<tr><td>${watch(c)} ${c.drones}</td><td>${c.drones ? c.order : '—'}</td><td>${c.drones ? c.comms : '—'}</td>`
    + `${c.sweep !== null ? `<td>${c.sweep}</td>` : ''}<td>${s.n}</td><td>${pct(s.winRate)}</td><td>${pct(s.winCI[0])}–${pct(s.winCI[1])}</td>`
    + `<td>${pct(s.lossRate)}</td><td>${f1(s.timeToWin)} ± ${f1(s.timeToWinSd)}</td><td>${f1(s.dronesLost)} ± ${f1(s.dronesLostSd)}</td>`
    + `<td>${f1(s.leaderDamage)} ± ${f1(s.leaderDamageSd)}</td><td>${pct(s.droneKillShare)}</td><td>${f1(s.glocs)}</td></tr>`;
  $('table').innerHTML = `<table>${head}${rows.map(row).join('')}</table>`;
  const cv = $('chart'), ctx = cv.getContext('2d');
  ctx.clearRect(0, 0, cv.width, cv.height);
  if (d.sweepParam && d.sweepValues.length) { sweepChart(ctx, cv, rows, d); return; }
  // Chart: win rate with CI per cell, grouped by order.
  const colors = { defend: '#7dffc4', attack: '#ff7a5a', formUp: '#79c9ff', recall: '#ffc04d' };
  const W = cv.width - 60, H = cv.height - 50, x0 = 45, y0 = 15;
  ctx.strokeStyle = '#2a4a5a'; ctx.fillStyle = '#6a8a9a'; ctx.font = '11px monospace';
  for (let k = 0; k <= 4; k++) {   // gridlines at 0, 25, …, 100%
    const y = y0 + H - (H * k) / 4;
    ctx.beginPath(); ctx.moveTo(x0, y); ctx.lineTo(x0 + W, y); ctx.stroke();
    ctx.fillText(`${k * 25}%`, 8, y + 4);
  }
  const bw = W / Math.max(1, rows.length);
  rows.forEach(({ c, s }, i) => {
    const x = x0 + i * bw + bw * 0.2, w = bw * 0.6;
    ctx.fillStyle = c.drones ? colors[c.order] || '#ccc' : '#888';
    ctx.globalAlpha = 0.75; ctx.fillRect(x, y0 + H - H * s.winRate, w, H * s.winRate); ctx.globalAlpha = 1;
    ctx.strokeStyle = '#fff';
    const cx = x + w / 2; ctx.beginPath(); ctx.moveTo(cx, y0 + H - H * s.winCI[0]); ctx.lineTo(cx, y0 + H - H * s.winCI[1]); ctx.stroke();
    const label = c.drones ? ` ${c.order.slice(0, 3)}${d.comms.length > 1 ? `/${c.comms.slice(0, 3)}` : ''}` : '';
    ctx.fillStyle = '#cfe9ff'; ctx.fillText(`${c.drones}${label}`, x, y0 + H + 16);
  });
  ctx.fillStyle = '#ffc04d'; ctx.fillText('win rate by condition (bars) with Wilson 95% CI', x0, y0 + H + 34);
}

/** Escape text for insertion into HTML. */
const esc = (t) => String(t).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');

/** The trials of one cell (same drone count, order, comms and sweep value). */
const cellTrials = (c) => trials.filter((t) => t.cellDrones === c.drones && t.order === c.order && t.comms === c.comms && t.sweep === c.sweep);
const cellName = (c) => `${c.drones} drones${c.drones ? ` ${c.order}/${c.comms}` : ''}${c.sweep !== null ? ` ${$('sweepParam').value}=${c.sweep}` : ''}`;

/** Paired comparisons of every cell against the first (baseline) cell. */
function renderPaired(cells) {
  if (cells.length < 2) return;
  const A = cellTrials(cells[0]);
  const f = (d) => (Number.isFinite(d.mean) ? `${d.mean >= 0 ? '+' : ''}${d.mean.toFixed(1)} [${d.lo.toFixed(1)}, ${d.hi.toFixed(1)}]` : '—');
  const rows = cells.slice(1).map((c) => {
    const r = pairedCompare(A, cellTrials(c));
    const p = (x) => `${x < 0.001 ? '<0.001' : x.toFixed(3)}${x < 0.05 ? ' *' : ''}`;   // * marks p < 0.05
    return `<tr><td>${esc(cellName(c))}</td><td>${r.n}</td><td>${r.aOnlyWins} / ${r.bOnlyWins}</td><td>${p(r.pMcNemar)}</td>`
      + `<td>${r.aOnlySurv} / ${r.bOnlySurv}</td><td>${p(r.pSurvival)}</td><td>${f(r.dTime)}</td><td>${f(r.dLeaderDamage)}</td></tr>`;
  });
  const div = document.createElement('div');
  div.innerHTML = `<h3 style="color:#ffc04d;font-weight:normal;margin-top:18px">Paired comparisons vs baseline: ${esc(cellName(cells[0]))}</h3>
  <table><tr><th>condition</th><th>pairs</th><th>wins only base / only cond</th><th>McNemar p (wins)</th><th>survived only base / only cond</th><th>McNemar p (survival)</th><th>Δ time (s) [95% CI]</th><th>Δ leader damage [95% CI]</th></tr>${rows.join('')}</table>`;
  $('table').append(div);
  emitHidden('labpaired', cells.slice(1).map((c) => ({ cell: cellName(c), ...pairedCompare(A, cellTrials(c)) })));
}

/** Win rate vs swept parameter: one line (with Wilson band) per condition. */
function sweepChart(ctx, cv, rows, d) {
  const W = cv.width - 70, H = cv.height - 60, x0 = 50, y0 = 15;
  const xs = d.sweepValues, xmin = Math.min(...xs), xmax = Math.max(...xs);
  const X = (v) => x0 + (xmax === xmin ? 0.5 : (v - xmin) / (xmax - xmin)) * W, Y = (p) => y0 + H - p * H;
  ctx.strokeStyle = '#2a4a5a'; ctx.fillStyle = '#6a8a9a'; ctx.font = '11px monospace';
  for (let k = 0; k <= 4; k++) {   // gridlines at 0, 25, …, 100%
    const y = Y(k / 4);
    ctx.beginPath(); ctx.moveTo(x0, y); ctx.lineTo(x0 + W, y); ctx.stroke();
    ctx.fillText(`${k * 25}%`, 10, y + 4);
  }
  for (const v of xs) ctx.fillText(String(v), X(v) - 8, y0 + H + 16);
  const groups = new Map();
  for (const r of rows) {   // one line per condition (drones, order, comms), over the sweep values
    const key = `${r.c.drones} ${r.c.drones ? r.c.order : ''} ${r.c.drones && d.comms.length > 1 ? r.c.comms : ''}`.trim();
    if (!groups.has(key)) groups.set(key, []);
    groups.get(key).push(r);
  }
  const palette = ['#7dffc4', '#ff7a5a', '#79c9ff', '#ffc04d', '#c38cff', '#ffffff'];
  let gi = 0;
  for (const [key, rs] of groups) {
    const col = palette[gi++ % palette.length];
    rs.sort((a, b) => a.c.sweep - b.c.sweep);
    ctx.fillStyle = col; ctx.globalAlpha = 0.12; ctx.beginPath();
    rs.forEach((r, i) => (i ? ctx.lineTo : ctx.moveTo).call(ctx, X(r.c.sweep), Y(r.s.winCI[1])));
    [...rs].reverse().forEach((r) => ctx.lineTo(X(r.c.sweep), Y(r.s.winCI[0])));
    ctx.closePath(); ctx.fill(); ctx.globalAlpha = 1;
    ctx.strokeStyle = col; ctx.lineWidth = 2; ctx.beginPath();
    rs.forEach((r, i) => (i ? ctx.lineTo : ctx.moveTo).call(ctx, X(r.c.sweep), Y(r.s.winRate)));
    ctx.stroke(); ctx.lineWidth = 1;
    rs.forEach((r) => { ctx.beginPath(); ctx.arc(X(r.c.sweep), Y(r.s.winRate), 3, 0, Math.PI * 2); ctx.fill(); });
    ctx.fillText(key || 'baseline', x0 + W - 150, y0 + 14 * gi);
  }
  ctx.fillStyle = '#ffc04d'; ctx.fillText(`win rate vs ${SWEEPABLE[d.sweepParam].label} (band: Wilson 95% CI)`, x0, y0 + H + 34);
}

/** Save text as a file in the browser. */
function download(name, text, type) {
  const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([text], { type })); a.download = name; a.click();
}
$('run').onclick = () => { $('run').disabled = true; run().finally(() => { $('run').disabled = false; }); };
$('json').onclick = () => download(`swarmlab-${Date.now()}.json`, JSON.stringify({ design: design(), trials }, null, 1), 'application/json');
$('csv').onclick = () => {
  const cols = [
    'seed', 'sweep', 'drones', 'order', 'comms', 'raiders', 'locusts', 'raiderSkill', 'leaderSkill',
    'outcome', 'time', 'raidersKilled', 'killsByLeader', 'killsByDrones', 'dronesLost', 'leaderDamage', 'droneDamage',
    'leaderHullEnd', 'glocs', 'maxLeaderStrain', 'accuracyBlue', 'accuracyRed', 'firstKillTime', 'autoDecisions',
    'msgsSent', 'msgsLost',
  ];
  download(`swarmlab-${Date.now()}.csv`, [cols.join(','), ...trials.map((t) => cols.map((c) => t[c]).join(','))].join('\n'), 'text/csv');
};
if (q.has('auto')) $('run').click();
