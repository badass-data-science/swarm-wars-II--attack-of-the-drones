// Post-mission debrief built from telemetry: summary stats, operator-workload
// metrics and timeline charts.
const COL = { hull: '#7dffc4', shield: '#79c9ff', g: '#ffc04d', strain: '#ff5040', red: '#ff5040', blue: '#7dffc4',
  attack: '#ff7a5a', defend: '#7dffc4', formUp: '#79c9ff', recall: '#ffc04d', screen: '#c38cff' };

import { controlActivity } from '../research/Replay.js';

/**
 * Turn a run's telemetry into debrief data: time series for the player (hull, shield, G, pilot strain),
 * order segments and proposals for the wing, control-activity metrics from the recording, and totals.
 */
export function analyze(tel, playerId, stats, recording = null) {
  const snaps = tel.snapshots, events = tel.events;
  const T = snaps.length ? snaps[snaps.length - 1].t : 0;
  const series = snaps.map((s) => {
    const p = s.ships.find((x) => x.id === playerId);
    return {
      t: s.t, hull: p ? p.hull : 0, shield: p ? p.shield : 0, g: p ? p.g : 0, strain: p && p.strain !== undefined ? p.strain : 0,
      red: s.ships.filter((x) => x.team === 'red').length, drones: s.ships.filter((x) => x.kind === 'drone').length,
    };
  });
  const cmds = events.filter((e) => e.type === 'squadCommand');
  const autos = events.filter((e) => e.type === 'squadAuto');
  const proposals = events.filter((e) => e.type === 'squadProposal');
  const resolved = events.filter((e) => e.type === 'squadProposalResolved');
  const orderEvents = [...cmds.map((e) => ({ ...e, by: 'operator' })), ...autos.map((e) => ({ ...e, by: 'auto' }))].sort((a, b) => a.t - b.t);
  const segments = [];
  let cur = { order: 'defend', t0: 0 };
  for (const e of orderEvents) { segments.push({ ...cur, t1: e.t }); cur = { order: e.command, t0: e.t }; }
  segments.push({ ...cur, t1: T });
  const orderTime = {};
  for (const sg of segments) orderTime[sg.order] = (orderTime[sg.order] || 0) + (sg.t1 - sg.t0);
  return {
    T, series, cmds, autos, segments, orderTime, proposals, resolved,
    glocs: events.filter((e) => e.type === 'pilotGLOC' && e.ship === playerId).length,
    nearMisses: events.filter((e) => e.type === 'wingNearMiss').length,
    safetyDodges: events.filter((e) => e.type === 'wingSafety').length,
    collisions: events.filter((e) => e.type === 'shipsCollided' && (e.a === playerId || e.b === playerId)).length,
    peakG: Math.max(0, ...series.map((x) => x.g)),
    dmgTaken: events.filter((e) => e.type === 'shipDamaged' && e.ship === playerId).reduce((a, e) => a + (e.amount || 0), 0),
    hasWing: series.some((x) => x.drones > 0),
    control: recording ? controlActivity(recording.controls) : null,
    stats,
  };
}

/**
 * A titled canvas chart w × h px with a time axis 0…T s. draws({ctx, X, Y, x0, y0, W, H}) does the plotting:
 * X(t) maps time to x, Y(v, lo, hi) maps a value (clamped to [lo, hi]) to y.
 */
function chart(title, w, h, T, draws) {
  const cv = document.createElement('canvas');
  const dpr = Math.min(2, window.devicePixelRatio || 1);
  cv.width = w * dpr; cv.height = h * dpr; cv.style.width = `${w}px`; cv.style.height = `${h}px`;
  const ctx = cv.getContext('2d'); ctx.scale(dpr, dpr);
  const x0 = 34, y0 = 16, W = w - x0 - 8, H = h - y0 - 18;
  ctx.fillStyle = '#081018'; ctx.fillRect(0, 0, w, h);
  ctx.strokeStyle = 'rgba(125,255,196,0.12)'; ctx.strokeRect(x0, y0, W, H);
  ctx.fillStyle = '#ffc04d'; ctx.font = '11px monospace'; ctx.fillText(title, x0, 11);
  ctx.fillStyle = 'rgba(207,233,255,0.5)';
  const step = T > 600 ? 120 : T > 240 ? 60 : T > 60 ? 30 : 10;
  for (let t = 0; t <= T; t += step) { const x = x0 + (t / Math.max(1, T)) * W; ctx.fillText(`${t}s`, x - 8, h - 4); }
  const X = (t) => x0 + (t / Math.max(1e-6, T)) * W;
  draws({ ctx, X, Y: (v, lo, hi) => y0 + H - ((Math.max(lo, Math.min(hi, v)) - lo) / (hi - lo)) * H, x0, y0, W, H });
  return cv;
}

/** Plot series[i][key] against series[i].t as one line on a chart (see chart()). */
function line(ctx, X, Y, series, key, lo, hi, color) {
  ctx.strokeStyle = color; ctx.lineWidth = 1.5; ctx.beginPath();
  series.forEach((s, i) => { const x = X(s.t), y = Y(s[key], lo, hi); i ? ctx.lineTo(x, y) : ctx.moveTo(x, y); });
  ctx.stroke();
}

/** Build the debrief DOM from analyze()'s result: summary table and timeline charts. */
export function buildDebrief(a) {
  const root = document.createElement('div');
  root.className = 'debrief';
  const st = a.stats;
  const acc = st.shots ? Math.round((100 * st.hits) / st.shots) : 0;
  const mins = Math.max(1 / 60, a.T / 60);
  const rows = [
    ['Mission time', `${a.T.toFixed(0)} s`], ['Score', st.score], ['Kills (you + wing)', `${st.kills - (st.droneKills || 0)} + ${st.droneKills || 0}`],
    ['Gun accuracy', `${acc}%`], ['Damage taken', a.dmgTaken.toFixed(0)], ['Peak load', `${a.peakG.toFixed(1)} g`], ['G-LOC events', a.glocs],
  ];
  if (a.control) {
    const c = a.control;
    rows.push(['Stick activity', `${Math.round(c.activity * 100)}% of time · RMS pitch ${c.pitchRms} roll ${c.rollRms} yaw ${c.yawRms}`]);
    rows.push(['Stick reversals /min', `pitch ${c.pitchRevPerMin} · roll ${c.rollRevPerMin} · yaw ${c.yawRevPerMin}`]);
  }
  if (a.hasWing) {
    rows.push(['Operator commands', `${a.cmds.length} (${(a.cmds.length / mins).toFixed(1)}/min)`], ['Autonomous decisions', a.autos.length]);
    if (a.proposals.length) {
      const res = a.resolved, lat = res.filter((e) => e.latency !== undefined).map((e) => e.latency);
      const cnt = (h) => res.filter((e) => e.how === h).length;
      rows.push(['Wing proposals',
        `${a.proposals.length}: approved ${cnt('accepted')}, vetoed ${cnt('vetoed')}, auto-executed ${cnt('auto')}, expired ${cnt('expired')}`]);
      if (lat.length) rows.push(['Mean response time', `${(lat.reduce((x, y) => x + y, 0) / lat.length).toFixed(1)} s`]);
    }
    const tot = Object.values(a.orderTime).reduce((x, y) => x + y, 0) || 1;
    rows.push(['Wing near misses (< 25 m)', `${a.nearMisses} · safety dodges ${a.safetyDodges} · collisions with you (any ship) ${a.collisions}`]);
    rows.push(['Time per order', Object.entries(a.orderTime)
      .filter(([, v]) => v / tot > 0.005)   // hide orders held under 0.5% of the time
      .map(([k, v]) => `${k} ${Math.round((100 * v) / tot)}%`)
      .join(' · ')]);
  }
  const tbl = document.createElement('table');
  tbl.innerHTML = rows.map(([k, v]) => `<tr><td>${k}</td><td>${v}</td></tr>`).join('');
  root.append(tbl);
  if (a.series.length < 2) return root;
  const w = Math.min(720, window.innerWidth - 120), T = a.T;
  root.append(chart('HULL ─  SHIELD ─  (points)', w, 110, T, ({ ctx, X, Y }) => {
    line(ctx, X, Y, a.series, 'shield', 0, 100, COL.shield); line(ctx, X, Y, a.series, 'hull', 0, 100, COL.hull);
  }));
  root.append(chart('LOAD (g) ─  PILOT STRAIN ─ (×10)', w, 110, T, ({ ctx, X, Y }) => {
    const s2 = a.series.map((s) => ({ t: s.t, st: s.strain * 10 }));
    line(ctx, X, Y, a.series, 'g', 0, 10, COL.g); line(ctx, X, Y, s2, 'st', 0, 10, COL.strain);
  }));
  const maxN = Math.max(4, ...a.series.map((s) => Math.max(s.red, s.drones)));
  root.append(chart(`HOSTILES ─  ${a.hasWing ? 'DRONES ─' : ''}  (count)`, w, 110, T, ({ ctx, X, Y }) => {
    line(ctx, X, Y, a.series, 'red', 0, maxN, COL.red); if (a.hasWing) line(ctx, X, Y, a.series, 'drones', 0, maxN, COL.blue);
  }));
  if (a.hasWing) {
    root.append(chart('WING ORDER  (▼ operator command  ▽ autonomous decision)', w, 70, T, ({ ctx, X, y0, H }) => {
      for (const sg of a.segments) {   // one coloured band per stretch of time under the same order
        ctx.fillStyle = COL[sg.order] || '#888'; ctx.globalAlpha = 0.55;
        ctx.fillRect(X(sg.t0), y0 + 8, Math.max(1, X(sg.t1) - X(sg.t0)), H - 16);
      }
      ctx.globalAlpha = 1;
      // A small downward triangle at time e.t (filled or outlined).
      const mark = (e, filled) => {
        const x = X(e.t);
        ctx.fillStyle = ctx.strokeStyle = '#fff';
        ctx.beginPath(); ctx.moveTo(x - 4, y0); ctx.lineTo(x + 4, y0); ctx.lineTo(x, y0 + 7); ctx.closePath();
        filled ? ctx.fill() : ctx.stroke();
      };
      a.cmds.forEach((e) => mark(e, true)); a.autos.forEach((e) => mark(e, false));
      ctx.font = '10px monospace'; let lx = 40;
      for (const k of ['attack', 'defend', 'screen', 'formUp', 'recall']) {   // legend
        ctx.fillStyle = COL[k]; ctx.fillRect(lx, y0 + H + 4, 8, 8);
        ctx.fillStyle = '#cfe9ff'; ctx.fillText(k, lx + 11, y0 + H + 12);
        lx += 70;
      }
    }));
  }
  return root;
}
