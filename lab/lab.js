import { createTrial, summarize, SWEEPABLE, pairedCompare } from '../src/research/Experiment.js';

const $ = (id) => document.getElementById(id);
const q = new URLSearchParams(location.search);
// Offer every SWEEPABLE parameter in the sweep menu (so new parameters can't be silently dropped).
for (const [k, v] of Object.entries(SWEEPABLE)) if (![...$('sweepParam').options].some((o) => o.value === k)) $('sweepParam').append(new Option(v.label, k));
if (q.has('sweepParam') && q.get('sweepParam') && !SWEEPABLE[q.get('sweepParam')]) throw new Error(`unknown sweepParam ${q.get('sweepParam')}`);
for (const k of ['drones', 'orders', 'comms', 'seeds', 'raiders', 'locusts', 'rskill', 'lskill', 'maxTime', 'sweepParam', 'sweepValues']) if (q.has(k)) $(k).value = q.get(k);
let trials = [];
// ?set=key:value,...: hold SWEEPABLE parameters fixed for every cell (applied before the sweep).
const FIXED = (q.get('set') || '').split(',').map((kv) => kv.split(':')).filter(([k, v]) => SWEEPABLE[k] && Number.isFinite(parseFloat(v))).map(([k, v]) => [k, parseFloat(v)]);

// ?seedBase=N: trial seeds are N+1 … N+seeds (default 1000; use another base for out-of-sample runs).
const SEED_BASE = q.has('seedBase') ? parseInt(q.get('seedBase'), 10) : 1000;
// ?seedStride=K: seeds base + K, base + 2K, … (spread-out seeds instead of consecutive ones).
// ?seedOrder=reverse: run the seeds in reverse order (results must not depend on run order).
const SEED_STRIDE = q.has('seedStride') ? parseInt(q.get('seedStride'), 10) : 1;
const seedOf = (s) => (SEED_BASE + s * SEED_STRIDE) >>> 0;
const seedIdx = (n) => { const a = Array.from({ length: n }, (_, i) => i + 1); return q.get('seedOrder') === 'reverse' ? a.reverse() : a; };

function design() {
  return {
    drones: $('drones').value.split(',').map((x) => parseInt(x, 10)).filter((x) => x >= 0),
    orders: $('orders').value.split(',').map((x) => x.trim()).filter(Boolean),
    comms: $('comms').value.split(',').map((x) => x.trim()).filter(Boolean),
    seeds: parseInt($('seeds').value, 10), raiders: parseInt($('raiders').value, 10), locusts: parseInt($('locusts').value, 10),
    raiderSkill: parseFloat($('rskill').value), leaderSkill: parseFloat($('lskill').value),
    maxTime: parseFloat($('maxTime').value), withAsteroids: $('asteroids').checked,
    sweepParam: $('sweepParam').value, sweepValues: $('sweepValues').value.split(',').map(parseFloat).filter(Number.isFinite),
  };
}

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
  const summary = (r) => ({ outcome: r.outcome, time: +r.time.toFixed(2), leaderDamage: +r.leaderDamage.toFixed(2), dronesLost: r.dronesLost, overrides: r.overrides });
  for (const s of seedIdx(d.seeds)) {
    const base = { ...d, drones: d.drones[0], order: d.orders[0], comms: d.comms[0], seed: seedOf(s) };
    for (const [k, v] of FIXED) SWEEPABLE[k].apply(base, v);
    const play = async (opts) => { const tr = createTrial(opts); while (!tr.step(1200)) await new Promise((r) => setTimeout(r, 0)); return tr.result(); };
    const f = await play(base);
    rows.push({ seed: base.seed, k: -1, arm: null, ...summary(f), log: f.overrideLog });
    for (const ev of f.overrideLog) {
      for (const arm of arms) {
        const r = await play({ ...base, overrideArms: { [ev.k]: arm } });
        rows.push({ seed: base.seed, k: ev.k, arm, ...summary(r), event: ev });
      }
    }
    $('progress').textContent = `seed ${s}/${d.seeds}, ${rows.length} runs (${((performance.now() - t0) / 1000).toFixed(1)} s)`;
  }
  $('progress').textContent += '  — done';
  const tr = document.createElement('pre');
  tr.id = 'labtrials'; tr.style.display = 'none'; tr.textContent = JSON.stringify(rows);
  document.body.append(tr);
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
  const summary = (r) => ({ outcome: r.outcome, time: +r.time.toFixed(2), leaderDamage: +r.leaderDamage.toFixed(2), dronesLost: r.dronesLost, overrides: r.overrides });
  const play = async (opts) => { const tr = createTrial(opts); while (!tr.step(1200)) await new Promise((r) => setTimeout(r, 0)); return tr.result(); };
  for (const s of seedIdx(d.seeds)) {
    const base = { ...d, drones: d.drones[0], order: d.orders[0], comms: d.comms[0], seed: seedOf(s) };
    for (const [k, v] of FIXED) SWEEPABLE[k].apply(base, v);
    const f = await play({ ...base, recordLeader: true });
    rows.push({ seed: base.seed, arm: 'factual', ...summary(f), ticks: f.leaderControls.length });
    const script = f.overrideLog.map((e) => ({ tick: e.tick, cmds: e.cmds }));
    for (const arm of arms) {
      const r = await play({ ...base, overrideOperator: 'none', leaderControls: f.leaderControls, scriptedCommands: arm === 'ignore' ? [] : script, scriptedHold: arm === 'ignore' ? null : arm });
      rows.push({ seed: base.seed, arm, ...summary(r) });
    }
    $('progress').textContent = `seed ${s}/${d.seeds}, ${rows.length} runs (${((performance.now() - t0) / 1000).toFixed(1)} s)`;
  }
  $('progress').textContent += '  — done';
  const tr = document.createElement('pre');
  tr.id = 'labtrials'; tr.style.display = 'none'; tr.textContent = JSON.stringify(rows);
  document.body.append(tr);
}

async function run() {
  const d = design();
  if (q.has('branchOverrides')) { await runBranches(d); return; }
  if (q.has('openLoop')) { await runOpenLoop(d); return; }
  trials = [];
  const cells = [];
  const sweep = d.sweepParam && d.sweepValues.length ? d.sweepValues : [null];
  for (const sv of sweep) for (const drones of d.drones) for (const order of (drones ? d.orders : [d.orders[0]])) for (const comms of (drones ? d.comms : [d.comms[0]])) cells.push({ drones, order, comms, sweep: sv });
  const total = cells.length * d.seeds;
  const t0 = performance.now();
  let i = 0;
  for (const cell of cells) {
    for (const s of seedIdx(d.seeds)) {
      const opts = { ...d, ...cell, seed: seedOf(s) };
      for (const [k, v] of FIXED) SWEEPABLE[k].apply(opts, v);
      if (cell.sweep !== null) SWEEPABLE[d.sweepParam].apply(opts, cell.sweep);
      const trial = createTrial(opts);
      while (!trial.step(1200)) await new Promise((r) => setTimeout(r, 0));
      trials.push({ ...trial.result(), sweep: cell.sweep, cellDrones: cell.drones });
      i++;
      $('progress').textContent = `trial ${i}/${total}  (${((performance.now() - t0) / 1000).toFixed(1)} s)`;
    }
    render(cells, d);
  }
  $('progress').textContent += '  — done';
  renderPaired(cells);
  $('csv').disabled = $('json').disabled = false;
  const out = document.createElement('pre');
  out.id = 'labresult'; out.style.display = 'none';
  out.textContent = JSON.stringify(cells.map((c) => ({ ...c, ...summarize(trials.filter((t) => t.cellDrones === c.drones && t.order === c.order && t.comms === c.comms && t.sweep === c.sweep)) })));
  document.body.append(out);
  // Compact per-trial rows (for analyses that need paired per-seed data, e.g. scripts/lab.sh with LAB_TRIALS=file).
  const tr = document.createElement('pre');
  tr.id = 'labtrials'; tr.style.display = 'none';
  tr.textContent = JSON.stringify(trials.map((t) => ({ drones: t.cellDrones, order: t.order, comms: t.comms, sweep: t.sweep, seed: t.seed, outcome: t.outcome, time: +t.time.toFixed(2), leaderDamage: +t.leaderDamage.toFixed(2), dronesLost: t.dronesLost, raidersKilled: t.raidersKilled, killsByDrones: t.killsByDrones, overrides: t.overrides, orderChanges: t.orderChanges, retasks: t.retasks, autoDecisions: t.autoDecisions, orderTime: t.orderTime, holdEnd: t.holdEnd, holdInsist: t.holdInsist, holdNoise: t.holdNoise, killsByLeader: t.killsByLeader, wing: t.wing.samples ? { polarization: +(t.wing.polarization / t.wing.samples).toFixed(3), milling: +(t.wing.milling / t.wing.samples).toFixed(3), dispersion: +(t.wing.dispersion / t.wing.samples).toFixed(1), nnd: +(t.wing.nnd / t.wing.samples).toFixed(1), alive: +(t.wing.alive / t.wing.samples).toFixed(2) } : null, diag: t.diag && t.diag.groups.length ? { dmgRaider: +t.diag.dmgRaider.toFixed(1), dmgOther: +t.diag.dmgOther.toFixed(1), groups: t.diag.groups.map((g) => ({ ...g, dmg: +g.dmg.toFixed(1), cover: g.coverN ? +(g.coverSum / g.coverN).toFixed(2) : null, coverSum: undefined, coverN: undefined })) } : undefined })));
  document.body.append(tr);
}

/** Link that opens the game spectating this condition's first seed. */
function watchURL(c, d) {
  const q = new URLSearchParams({ spectate: '', seed: '1001', drones: c.drones, order: c.order, comms: c.comms, raiders: d.raiders, locusts: d.locusts, rskill: d.raiderSkill, lskill: d.leaderSkill, maxTime: d.maxTime });
  for (const [k, v] of FIXED) q.set(k, v);
  if (c.sweep !== null && d.sweepParam) q.set(d.sweepParam, c.sweep);
  return `../index.html?${q.toString()}`;
}

const pct = (x) => `${Math.round(x * 100)}%`;
const f1 = (x) => (Number.isFinite(x) ? x.toFixed(1) : '—');

function render(cells, d) {
  const rows = cells.map((c) => ({ c, s: summarize(trials.filter((t) => t.cellDrones === c.drones && t.order === c.order && t.comms === c.comms && t.sweep === c.sweep)) })).filter((r) => r.s.n);
  $('table').innerHTML = `<table><tr><th>drones</th><th>order</th><th>comms</th>${d.sweepParam && d.sweepValues.length ? `<th>${d.sweepParam}</th>` : ''}<th>n</th><th>win</th><th>95% CI</th><th>loss</th><th>t-win (s)</th><th>drones lost</th><th>leader dmg</th><th>drone kill share</th><th>G-LOCs</th></tr>${
    rows.map(({ c, s }) => `<tr><td><a style="color:#79c9ff" target="_blank" title="watch seed 1001 of this condition in 3D" href="${watchURL(c, d)}">▶</a> ${c.drones}</td><td>${c.drones ? c.order : '—'}</td><td>${c.drones ? c.comms : '—'}</td>${c.sweep !== null ? `<td>${c.sweep}</td>` : ''}<td>${s.n}</td><td>${pct(s.winRate)}</td><td>${pct(s.winCI[0])}–${pct(s.winCI[1])}</td><td>${pct(s.lossRate)}</td><td>${f1(s.timeToWin)} ± ${f1(s.timeToWinSd)}</td><td>${f1(s.dronesLost)} ± ${f1(s.dronesLostSd)}</td><td>${f1(s.leaderDamage)} ± ${f1(s.leaderDamageSd)}</td><td>${pct(s.droneKillShare)}</td><td>${f1(s.glocs)}</td></tr>`).join('')}</table>`;
  const cv = $('chart'), ctx = cv.getContext('2d');
  ctx.clearRect(0, 0, cv.width, cv.height);
  if (d.sweepParam && d.sweepValues.length) { sweepChart(ctx, cv, rows, d); return; }
  // Chart: win rate with CI per cell, grouped by order.
  const colors = { defend: '#7dffc4', attack: '#ff7a5a', formUp: '#79c9ff', recall: '#ffc04d' };
  const W = cv.width - 60, H = cv.height - 50, x0 = 45, y0 = 15;
  ctx.strokeStyle = '#2a4a5a'; ctx.fillStyle = '#6a8a9a'; ctx.font = '11px monospace';
  for (let k = 0; k <= 4; k++) { const y = y0 + H - (H * k) / 4; ctx.beginPath(); ctx.moveTo(x0, y); ctx.lineTo(x0 + W, y); ctx.stroke(); ctx.fillText(`${k * 25}%`, 8, y + 4); }
  const bw = W / Math.max(1, rows.length);
  rows.forEach(({ c, s }, i) => {
    const x = x0 + i * bw + bw * 0.2, w = bw * 0.6;
    ctx.fillStyle = c.drones ? colors[c.order] || '#ccc' : '#888';
    ctx.globalAlpha = 0.75; ctx.fillRect(x, y0 + H - H * s.winRate, w, H * s.winRate); ctx.globalAlpha = 1;
    ctx.strokeStyle = '#fff';
    const cx = x + w / 2; ctx.beginPath(); ctx.moveTo(cx, y0 + H - H * s.winCI[0]); ctx.lineTo(cx, y0 + H - H * s.winCI[1]); ctx.stroke();
    ctx.fillStyle = '#cfe9ff'; ctx.fillText(`${c.drones}${c.drones ? ' ' + c.order.slice(0, 3) + (d.comms.length > 1 ? '/' + c.comms.slice(0, 3) : '') : ''}`, x, y0 + H + 16);
  });
  ctx.fillStyle = '#ffc04d'; ctx.fillText('win rate by condition (bars) with Wilson 95% CI', x0, y0 + H + 34);
}

const cellTrials = (c) => trials.filter((t) => t.cellDrones === c.drones && t.order === c.order && t.comms === c.comms && t.sweep === c.sweep);
const cellName = (c) => `${c.drones} drones${c.drones ? ` ${c.order}/${c.comms}` : ''}${c.sweep !== null ? ` ${$('sweepParam').value}=${c.sweep}` : ''}`;

/** Paired comparisons of every cell against the first (baseline) cell. */
function renderPaired(cells) {
  if (cells.length < 2) return;
  const A = cellTrials(cells[0]);
  const f = (d) => (Number.isFinite(d.mean) ? `${d.mean >= 0 ? '+' : ''}${d.mean.toFixed(1)} [${d.lo.toFixed(1)}, ${d.hi.toFixed(1)}]` : '—');
  const rows = cells.slice(1).map((c) => {
    const r = pairedCompare(A, cellTrials(c));
    return `<tr><td>${cellName(c)}</td><td>${r.n}</td><td>${r.aOnlyWins} / ${r.bOnlyWins}</td><td>${r.pMcNemar < 0.001 ? '<0.001' : r.pMcNemar.toFixed(3)}${r.pMcNemar < 0.05 ? ' *' : ''}</td><td>${r.aOnlySurv} / ${r.bOnlySurv}</td><td>${r.pSurvival < 0.001 ? '<0.001' : r.pSurvival.toFixed(3)}${r.pSurvival < 0.05 ? ' *' : ''}</td><td>${f(r.dTime)}</td><td>${f(r.dLeaderDamage)}</td></tr>`;
  });
  const div = document.createElement('div');
  div.innerHTML = `<h3 style="color:#ffc04d;font-weight:normal;margin-top:18px">Paired comparisons vs baseline: ${cellName(cells[0])}</h3>
  <table><tr><th>condition</th><th>pairs</th><th>wins only base / only cond</th><th>McNemar p (wins)</th><th>survived only base / only cond</th><th>McNemar p (survival)</th><th>Δ time (s) [95% CI]</th><th>Δ leader damage [95% CI]</th></tr>${rows.join('')}</table>`;
  $('table').append(div);
  const out = document.createElement('pre'); out.id = 'labpaired'; out.style.display = 'none';
  out.textContent = JSON.stringify(cells.slice(1).map((c) => ({ cell: cellName(c), ...pairedCompare(A, cellTrials(c)) })));
  document.body.append(out);
}

/** Win rate vs swept parameter: one line (with Wilson band) per condition. */
function sweepChart(ctx, cv, rows, d) {
  const W = cv.width - 70, H = cv.height - 60, x0 = 50, y0 = 15;
  const xs = d.sweepValues, xmin = Math.min(...xs), xmax = Math.max(...xs);
  const X = (v) => x0 + (xmax === xmin ? 0.5 : (v - xmin) / (xmax - xmin)) * W, Y = (p) => y0 + H - p * H;
  ctx.strokeStyle = '#2a4a5a'; ctx.fillStyle = '#6a8a9a'; ctx.font = '11px monospace';
  for (let k = 0; k <= 4; k++) { const y = Y(k / 4); ctx.beginPath(); ctx.moveTo(x0, y); ctx.lineTo(x0 + W, y); ctx.stroke(); ctx.fillText(`${k * 25}%`, 10, y + 4); }
  for (const v of xs) ctx.fillText(String(v), X(v) - 8, y0 + H + 16);
  const groups = new Map();
  for (const r of rows) { const key = `${r.c.drones} ${r.c.drones ? r.c.order : ''} ${r.c.drones && d.comms.length > 1 ? r.c.comms : ''}`.trim(); if (!groups.has(key)) groups.set(key, []); groups.get(key).push(r); }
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

function download(name, text, type) {
  const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([text], { type })); a.download = name; a.click();
}
$('run').onclick = () => { $('run').disabled = true; run().finally(() => { $('run').disabled = false; }); };
$('json').onclick = () => download(`swarmlab-${Date.now()}.json`, JSON.stringify({ design: design(), trials }, null, 1), 'application/json');
$('csv').onclick = () => {
  const cols = ['seed', 'sweep', 'drones', 'order', 'comms', 'raiders', 'locusts', 'raiderSkill', 'leaderSkill', 'outcome', 'time', 'raidersKilled', 'killsByLeader', 'killsByDrones', 'dronesLost', 'leaderDamage', 'droneDamage', 'leaderHullEnd', 'glocs', 'maxLeaderStrain', 'accuracyBlue', 'accuracyRed', 'firstKillTime', 'autoDecisions', 'msgsSent', 'msgsLost'];
  download(`swarmlab-${Date.now()}.csv`, [cols.join(','), ...trials.map((t) => cols.map((c) => t[c]).join(','))].join('\n'), 'text/csv');
};
if (q.has('auto')) $('run').click();
