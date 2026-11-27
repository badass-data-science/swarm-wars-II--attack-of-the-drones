import { createTrial, summarize } from '../src/research/Experiment.js';

const $ = (id) => document.getElementById(id);
const q = new URLSearchParams(location.search);
for (const k of ['drones', 'orders', 'comms', 'seeds', 'raiders', 'locusts', 'rskill', 'lskill', 'maxTime']) if (q.has(k)) $(k).value = q.get(k);
let trials = [];

function design() {
  return {
    drones: $('drones').value.split(',').map((x) => parseInt(x, 10)).filter((x) => x >= 0),
    orders: $('orders').value.split(',').map((x) => x.trim()).filter(Boolean),
    comms: $('comms').value.split(',').map((x) => x.trim()).filter(Boolean),
    seeds: parseInt($('seeds').value, 10), raiders: parseInt($('raiders').value, 10), locusts: parseInt($('locusts').value, 10),
    raiderSkill: parseFloat($('rskill').value), leaderSkill: parseFloat($('lskill').value),
    maxTime: parseFloat($('maxTime').value), withAsteroids: $('asteroids').checked,
  };
}

async function run() {
  const d = design();
  trials = [];
  const cells = [];
  for (const drones of d.drones) for (const order of (drones ? d.orders : [d.orders[0]])) for (const comms of (drones ? d.comms : [d.comms[0]])) cells.push({ drones, order, comms });
  const total = cells.length * d.seeds;
  const t0 = performance.now();
  let i = 0;
  for (const cell of cells) {
    for (let s = 1; s <= d.seeds; s++) {
      const trial = createTrial({ ...d, ...cell, seed: 1000 + s });
      while (!trial.step(1200)) await new Promise((r) => setTimeout(r, 0));
      trials.push(trial.result());
      i++;
      $('progress').textContent = `trial ${i}/${total}  (${((performance.now() - t0) / 1000).toFixed(1)} s)`;
    }
    render(cells, d);
  }
  $('progress').textContent += '  — done';
  $('csv').disabled = $('json').disabled = false;
  const out = document.createElement('pre');
  out.id = 'labresult'; out.style.display = 'none';
  out.textContent = JSON.stringify(cells.map((c) => ({ ...c, ...summarize(trials.filter((t) => t.drones === c.drones && t.order === c.order && t.comms === c.comms)) })));
  document.body.append(out);
}

const pct = (x) => `${Math.round(x * 100)}%`;
const f1 = (x) => (Number.isFinite(x) ? x.toFixed(1) : '—');

function render(cells, d) {
  const rows = cells.map((c) => ({ c, s: summarize(trials.filter((t) => t.drones === c.drones && t.order === c.order && t.comms === c.comms)) })).filter((r) => r.s.n);
  $('table').innerHTML = `<table><tr><th>drones</th><th>order</th><th>comms</th><th>n</th><th>win</th><th>95% CI</th><th>loss</th><th>t-win (s)</th><th>drones lost</th><th>leader dmg</th><th>drone kill share</th><th>G-LOCs</th></tr>${
    rows.map(({ c, s }) => `<tr><td>${c.drones}</td><td>${c.drones ? c.order : '—'}</td><td>${c.drones ? c.comms : '—'}</td><td>${s.n}</td><td>${pct(s.winRate)}</td><td>${pct(s.winCI[0])}–${pct(s.winCI[1])}</td><td>${pct(s.lossRate)}</td><td>${f1(s.timeToWin)} ± ${f1(s.timeToWinSd)}</td><td>${f1(s.dronesLost)} ± ${f1(s.dronesLostSd)}</td><td>${f1(s.leaderDamage)} ± ${f1(s.leaderDamageSd)}</td><td>${pct(s.droneKillShare)}</td><td>${f1(s.glocs)}</td></tr>`).join('')}</table>`;
  // Chart: win rate with CI per cell, grouped by order.
  const cv = $('chart'), ctx = cv.getContext('2d');
  ctx.clearRect(0, 0, cv.width, cv.height);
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

function download(name, text, type) {
  const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([text], { type })); a.download = name; a.click();
}
$('run').onclick = () => { $('run').disabled = true; run().finally(() => { $('run').disabled = false; }); };
$('json').onclick = () => download(`swarmlab-${Date.now()}.json`, JSON.stringify({ design: design(), trials }, null, 1), 'application/json');
$('csv').onclick = () => {
  const cols = ['seed', 'drones', 'order', 'comms', 'raiders', 'locusts', 'raiderSkill', 'leaderSkill', 'outcome', 'time', 'raidersKilled', 'killsByLeader', 'killsByDrones', 'dronesLost', 'leaderDamage', 'droneDamage', 'leaderHullEnd', 'glocs', 'maxLeaderStrain', 'accuracyBlue', 'accuracyRed', 'firstKillTime', 'autoDecisions', 'msgsSent', 'msgsLost'];
  download(`swarmlab-${Date.now()}.csv`, [cols.join(','), ...trials.map((t) => cols.map((c) => t[c]).join(','))].join('\n'), 'text/csv');
};
if (q.has('auto')) $('run').click();
