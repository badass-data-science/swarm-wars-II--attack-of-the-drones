// Systems-science overlays: control-loop "scope" (strip charts) and a
// tactical map showing the swarm's engagement/assignment network.
import { fmtDistance } from '../core/units.js';

const C = { main: '#7dffc4', dim: 'rgba(125,255,196,0.35)', red: '#ff5040', amber: '#ffc04d', blue: '#79c9ff', grid: 'rgba(125,255,196,0.12)' };

/** Ring buffer of per-tick samples for the scope. */
export class ScopeBuffer {
  constructor(size = 600) { this.size = size; this.data = []; }
  push(s) { this.data.push(s); if (this.data.length > this.size) this.data.shift(); }
  clear() { this.data.length = 0; }
}

/**
 * Plot data[i][key] as a line in the box (x, y, w, h), scaled from [lo, hi]; newest sample on the right.
 * @param {boolean|string} [dashed] truthy for a dashed line
 */
function trace(ctx, data, key, x, y, w, h, lo, hi, color, dashed = false) {
  if (data.length < 2) return;
  ctx.strokeStyle = color; ctx.setLineDash(dashed ? [4, 3] : []);
  ctx.beginPath();
  const n = data.length;
  for (let i = 0; i < n; i++) {
    const v = Math.max(lo, Math.min(hi, data[i][key]));
    const px = x + (i / (n - 1)) * w, py = y + h - ((v - lo) / (hi - lo)) * h;
    i ? ctx.lineTo(px, py) : ctx.moveTo(px, py);
  }
  ctx.stroke(); ctx.setLineDash([]);
}

/** Shade the time spans where data[i][key] is true (e.g. actuator saturation) in the box (x, y, w, h). */
function shade(ctx, data, key, x, y, w, h, color) {
  const n = data.length; if (n < 2) return;
  ctx.fillStyle = color;
  for (let i = 0; i < n; i++) if (data[i][key]) ctx.fillRect(x + (i / (n - 1)) * w, y, Math.max(1, w / n), h);
}

/**
 * @param {any} ctx canvas 2D context
 * @param {number} x
 * @param {number} y
 * @param {number} w
 * @param {ScopeBuffer} buf samples {pc, pa, rc, ra, vc, va, g, strain, tsat, lsat}
 * @param {{pitchRate: number, rollRate: number, vMax: number, tol: number}} lim
 */
export function drawScope(ctx, x, y, w, buf, lim) {
  const rowH = 62, pad = 18, data = buf.data;
  /** @type {{title: string, lo: number, hi: number, keys: [string, string, boolean?][], sat?: string, tol?: number}[]} */
  const rows = [
    { title: 'PITCH RATE  cmd ┄  actual ─  (rad/s)', lo: -lim.pitchRate, hi: lim.pitchRate, keys: [['pc', C.amber, true], ['pa', C.main]], sat: 'tsat' },
    { title: 'ROLL RATE  cmd ┄  actual ─  (rad/s)', lo: -lim.rollRate, hi: lim.rollRate, keys: [['rc', C.amber, true], ['ra', C.main]], sat: 'tsat' },
    { title: 'SPEED  cmd ┄  actual ─  (m/s)', lo: 0, hi: lim.vMax, keys: [['vc', C.amber, true], ['va', C.main]], sat: 'lsat' },
    { title: 'LOAD (g) ─  strain ━ (0–1)  tolerance ┄', lo: 0, hi: 10, keys: [['g', C.main], ['strainScaled', C.red]], tol: lim.tol },
  ];
  const H = rows.length * (rowH + pad) + 14;
  ctx.fillStyle = 'rgba(2,10,16,0.78)'; ctx.fillRect(x, y, w, H);
  ctx.strokeStyle = 'rgba(121,201,255,0.5)'; ctx.strokeRect(x, y, w, H);
  ctx.font = '11px monospace'; ctx.textAlign = 'left'; ctx.textBaseline = 'middle';
  for (const d of data) d.strainScaled = d.strain * 10;
  rows.forEach((r, i) => {
    const ry = y + 10 + i * (rowH + pad) + pad - 4, rx = x + 10, rw = w - 20;
    ctx.fillStyle = C.blue; ctx.fillText(r.title, rx, ry - 8);
    ctx.strokeStyle = C.grid; ctx.strokeRect(rx, ry, rw, rowH);
    if (r.lo < 0) { const zy = ry + rowH / 2; ctx.beginPath(); ctx.moveTo(rx, zy); ctx.lineTo(rx + rw, zy); ctx.stroke(); }
    if (r.sat) shade(ctx, data, r.sat, rx, ry, rw, rowH, 'rgba(255,80,64,0.18)');
    if (r.tol) {
      const ty = ry + rowH - (r.tol / r.hi) * rowH;
      ctx.strokeStyle = C.amber; ctx.setLineDash([3, 3]); ctx.beginPath(); ctx.moveTo(rx, ty); ctx.lineTo(rx + rw, ty); ctx.stroke(); ctx.setLineDash([]);
    }
    for (const [k, col, dashed] of r.keys) trace(ctx, data, k, rx, ry, rw, rowH, r.lo, r.hi, col, dashed);
    const last = data[data.length - 1];
    if (last) {
      ctx.fillStyle = C.main; ctx.textAlign = 'right';
      const v = last[r.keys[1] ? r.keys[1][0] === 'strainScaled' ? 'g' : r.keys[1][0] : r.keys[0][0]];
      ctx.fillText(Number(v).toFixed(2), rx + rw, ry - 8); ctx.textAlign = 'left';
    }
  });
  ctx.fillStyle = C.dim; ctx.fillText('10 s · red = actuator/G-limit saturation · F3 next', x + 10, y + H - 8);
  return H;
}

/**
 * Tactical map, heading-up, top-down in the player's frame.
 * data: { range, items: [{x,z,y, team, kind, heading, name, selected, targetIdx}], links: [{from:{x,z}, to:{x,z}, team}],
 *         slots: [{x,z}], obstacles: [{x,z,r}], order, formation }
 */
export function drawTacMap(ctx, cx, cy, R, d) {
  ctx.save();
  ctx.fillStyle = 'rgba(2,10,16,0.82)'; ctx.beginPath(); ctx.arc(cx, cy, R + 8, 0, Math.PI * 2); ctx.fill();
  ctx.beginPath(); ctx.arc(cx, cy, R + 8, 0, Math.PI * 2); ctx.clip();
  const s = R / d.range;
  const P = (o) => [cx + o.x * s, cy + o.z * s]; // local +z is behind → down on map
  ctx.strokeStyle = C.grid; ctx.fillStyle = C.dim; ctx.font = '11px monospace'; ctx.textAlign = 'left'; ctx.textBaseline = 'middle';
  for (const f of [0.25, 0.5, 0.75, 1]) {
    ctx.beginPath(); ctx.arc(cx, cy, R * f, 0, Math.PI * 2); ctx.stroke();
    ctx.fillText(fmtDistance(d.range * f), cx + 4, cy - R * f + 8);
  }
  ctx.beginPath(); ctx.moveTo(cx - R, cy); ctx.lineTo(cx + R, cy); ctx.moveTo(cx, cy - R); ctx.lineTo(cx, cy + R); ctx.stroke();
  for (const o of d.obstacles) {
    const [px, py] = P(o);
    ctx.strokeStyle = 'rgba(160,140,120,0.22)'; ctx.beginPath(); ctx.arc(px, py, Math.max(1.5, o.r * s), 0, Math.PI * 2); ctx.stroke();
  }
  // C2 radio links (only when comms are range-limited)
  for (const l of d.radio || []) {
    const [ax, ay] = P(l.from), [bx, by] = P(l.to);
    ctx.strokeStyle = 'rgba(121,201,255,0.18)'; ctx.beginPath(); ctx.moveTo(ax, ay); ctx.lineTo(bx, by); ctx.stroke();
  }
  // Engagement network
  for (const l of d.links) {
    const [ax, ay] = P(l.from), [bx, by] = P(l.to);
    ctx.strokeStyle = l.team === 'blue' ? 'rgba(125,255,196,0.55)' : 'rgba(255,80,64,0.35)';
    ctx.setLineDash(l.team === 'blue' ? [5, 4] : [2, 4]);
    ctx.beginPath(); ctx.moveTo(ax, ay); ctx.lineTo(bx, by); ctx.stroke();
  }
  ctx.setLineDash([]);
  for (const sl of d.slots) {
    const [px, py] = P(sl);
    ctx.strokeStyle = 'rgba(125,255,196,0.4)'; ctx.beginPath(); ctx.arc(px, py, 3, 0, Math.PI * 2); ctx.stroke();
  }
  for (const it of d.items) {
    const [px, py] = P(it);
    const col = it.kind === 'missile' ? C.amber : it.stale ? C.amber : it.team === 'blue' ? C.main : C.red;
    ctx.save(); ctx.translate(px, py); ctx.rotate(it.heading);
    ctx.fillStyle = col; ctx.strokeStyle = col;
    const z = it.kind === 'player' ? 9 : it.kind === 'drone' ? 5 : it.kind === 'missile' ? 3 : 7;
    ctx.beginPath(); ctx.moveTo(0, -z); ctx.lineTo(z * 0.7, z * 0.8); ctx.lineTo(0, z * 0.4); ctx.lineTo(-z * 0.7, z * 0.8); ctx.closePath();
    it.kind === 'drone' ? ctx.stroke() : ctx.fill();
    ctx.restore();
    // Elevation stalk
    const e = Math.max(-1, Math.min(1, it.y / 800)) * 14;
    if (Math.abs(e) > 1.5) {   // altitude stalk: a line from the ship's map position up or down by its height
      ctx.strokeStyle = col; ctx.globalAlpha = 0.5;
      ctx.beginPath(); ctx.moveTo(px, py); ctx.lineTo(px, py - e); ctx.stroke();
      ctx.globalAlpha = 1;
    }
    if (it.selected) { ctx.strokeStyle = C.amber; ctx.strokeRect(px - 10, py - 10, 20, 20); }
  }
  ctx.restore();
  ctx.fillStyle = C.blue; ctx.font = '12px monospace'; ctx.textAlign = 'center';
  ctx.fillText(`TACTICAL — heading up${d.order ? ` — WING: ${d.order}${d.formation ? ` (${d.formation})` : ''}` : ''}${d.comms && d.comms !== 'ideal' ? ` — C2: ${d.comms}` : ''}`, cx, cy - R - 18);
  ctx.fillStyle = C.dim; ctx.font = '11px monospace';
  ctx.fillText('green dashes: drone → target · red dots: raider → target · blue: radio links · amber drone: stale orders', cx, cy + R + 22);
}

/** Swarm order-parameter strip charts (blue wing vs red locust swarm). */
export function drawSwarmScope(ctx, x, y, w, buf) {
  const rowH = 62, pad = 18, data = buf.data;
  const rows = [
    { title: 'POLARIZATION |Σv̂|/N   wing ─  locusts ─', keys: ['bP', 'rP'], lo: 0, hi: 1 },
    { title: 'MILLING |Σ r̂×v̂|/N   wing ─  locusts ─', keys: ['bM', 'rM'], lo: 0, hi: 1 },
    { title: 'DISPERSION (RMS radius, m)', keys: ['bR', 'rR'], lo: 0, hi: 800 },
    { title: 'MEAN NEAREST-NEIGHBOUR DIST (m)', keys: ['bN', 'rN'], lo: 0, hi: 200 },
  ];
  const H = rows.length * (rowH + pad) + 14;
  ctx.fillStyle = 'rgba(2,10,16,0.78)'; ctx.fillRect(x, y, w, H);
  ctx.strokeStyle = 'rgba(121,201,255,0.5)'; ctx.strokeRect(x, y, w, H);
  ctx.font = '11px monospace'; ctx.textAlign = 'left'; ctx.textBaseline = 'middle';
  const last = data[data.length - 1] || {};
  rows.forEach((r, i) => {
    const ry = y + 10 + i * (rowH + pad) + pad - 4, rx = x + 10, rw = w - 20;
    ctx.fillStyle = C.blue; ctx.fillText(r.title, rx, ry - 8);
    ctx.strokeStyle = C.grid; ctx.strokeRect(rx, ry, rw, rowH);
    const segs = (key, color) => { // NaN-aware polyline
      ctx.strokeStyle = color; ctx.beginPath(); let pen = false;
      data.forEach((d, j) => {
        const v = d[key];
        if (!Number.isFinite(v)) { pen = false; return; }
        const px = rx + (j / Math.max(1, data.length - 1)) * rw, py = ry + rowH - ((Math.min(r.hi, v) - r.lo) / (r.hi - r.lo)) * rowH;
        pen ? ctx.lineTo(px, py) : ctx.moveTo(px, py); pen = true;
      });
      ctx.stroke();
    };
    segs(r.keys[0], C.main); segs(r.keys[1], C.red);
    ctx.textAlign = 'right';
    const f = (v) => (Number.isFinite(v) ? (r.hi > 1 ? v.toFixed(0) : v.toFixed(2)) : '—');
    ctx.fillStyle = C.main; ctx.fillText(f(last[r.keys[0]]), rx + rw - 46, ry - 8);
    ctx.fillStyle = C.red; ctx.fillText(f(last[r.keys[1]]), rx + rw, ry - 8);
    ctx.textAlign = 'left';
  });
  ctx.fillStyle = C.dim;
  ctx.fillText(`50 s · wing n=${last.nb ?? 0} · locusts n=${last.nr ?? 0} · F3 next`, x + 10, y + H - 8);
}
