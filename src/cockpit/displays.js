import { fmtDistance, fmtSpeed } from '../core/units.js';
// 2D canvas drawing for the cockpit's instrument screens (rendered as
// CanvasTextures on the dashboard). Pure drawing: all data comes in `s`.
const GREEN = '#6dffb0', CYAN = '#7fd8ff', AMBER = '#ffbf4d', RED = '#ff4b3a', DIM = 'rgba(120,200,255,0.25)';

function frame(ctx, w, h, title, color = CYAN) {
  ctx.fillStyle = '#04080c';
  ctx.fillRect(0, 0, w, h);
  // scanlines
  ctx.fillStyle = 'rgba(255,255,255,0.025)';
  for (let y = 0; y < h; y += 3) ctx.fillRect(0, y, w, 1);
  ctx.strokeStyle = color; ctx.lineWidth = 2;
  ctx.strokeRect(4, 4, w - 8, h - 8);
  ctx.fillStyle = color; ctx.font = 'bold 15px monospace';
  ctx.textBaseline = 'top';
  ctx.fillText(title, 12, 10);
}

function bar(ctx, x, y, w, h, frac, color, label, value) {
  ctx.strokeStyle = DIM; ctx.lineWidth = 1; ctx.strokeRect(x, y, w, h);
  ctx.fillStyle = color; ctx.fillRect(x + 2, y + 2, Math.max(0, (w - 4) * Math.min(1, frac)), h - 4);
  ctx.font = '13px monospace'; ctx.fillStyle = '#cfe9ff'; ctx.textBaseline = 'bottom';
  ctx.fillText(label, x, y - 2);
  if (value !== undefined) { ctx.textAlign = 'right'; ctx.fillText(value, x + w, y - 2); ctx.textAlign = 'left'; }
}

const pct = (v) => `${Math.round(v * 100)}%`;
const levelColor = (f) => (f > 0.5 ? GREEN : f > 0.25 ? AMBER : RED);

export function drawStatus(ctx, w, h, s) {
  frame(ctx, w, h, 'SYSTEMS', GREEN);
  bar(ctx, 14, 52, w - 28, 16, s.shield, s.shield > 0.01 ? CYAN : RED, 'SHIELD', pct(s.shield));
  bar(ctx, 14, 90, w - 28, 16, s.hull, levelColor(s.hull), 'HULL', pct(s.hull));
  bar(ctx, 14, 128, w - 28, 12, s.energy, '#9cf', 'LASER CAP', pct(s.energy));
  bar(ctx, 14, 160, w - 28, 12, s.boost, AMBER, 'BOOST', pct(s.boost));
  ctx.font = '13px monospace'; ctx.fillStyle = '#cfe9ff'; ctx.textBaseline = 'top';
  ctx.fillText('MSL', 14, 180);
  for (let i = 0; i < s.missilesMax; i++) {
    ctx.fillStyle = i < s.missiles ? AMBER : 'rgba(255,191,77,0.15)';
    ctx.fillRect(50 + i * 22, 182, 16, 10);
  }
  ctx.fillStyle = s.assist ? GREEN : AMBER;
  ctx.fillText(s.assist ? 'ASSIST ON' : 'ASSIST OFF - DRIFT', 14, 200);
  if (s.squad) { ctx.fillStyle = CYAN; ctx.textAlign = 'right'; ctx.fillText(`WING ${s.squad.alive}/${s.squad.total}`, w - 14, 180); ctx.textAlign = 'left'; }
  ctx.textAlign = 'right'; ctx.fillStyle = '#cfe9ff';
  ctx.fillText(fmtSpeed(s.speed), w - 14, 200);
  ctx.textAlign = 'left';
  if (s.hull < 0.3 && (s.time * 3) % 1 < 0.5) {
    ctx.fillStyle = RED; ctx.font = 'bold 16px monospace'; ctx.fillText('HULL CRITICAL', w - 150, 10);
  }
}

export function drawTarget(ctx, w, h, s) {
  frame(ctx, w, h, 'TARGET', AMBER);
  const t = s.target;
  if (!t) {
    ctx.fillStyle = DIM; ctx.font = '16px monospace'; ctx.textBaseline = 'middle'; ctx.textAlign = 'center';
    ctx.fillText('NO TARGET', w / 2, h / 2);
    ctx.font = '12px monospace'; ctx.fillText(`${s.hostiles} HOSTILE${s.hostiles === 1 ? '' : 'S'} IN AREA`, w / 2, h / 2 + 22);
    ctx.textAlign = 'left';
    return;
  }
  // Silhouette rotated by relative heading (top-down in our local frame).
  const cx = 70, cy = 120;
  ctx.save();
  ctx.translate(cx, cy);
  ctx.strokeStyle = DIM; ctx.beginPath(); ctx.arc(0, 0, 48, 0, Math.PI * 2); ctx.stroke();
  ctx.rotate(t.heading);
  ctx.strokeStyle = RED; ctx.lineWidth = 2;
  ctx.beginPath();
  ctx.moveTo(0, -30); ctx.lineTo(8, 4); ctx.lineTo(30, 10); ctx.lineTo(26, 18); ctx.lineTo(6, 16); ctx.lineTo(0, 22);
  ctx.lineTo(-6, 16); ctx.lineTo(-26, 18); ctx.lineTo(-30, 10); ctx.lineTo(-8, 4); ctx.closePath();
  ctx.stroke();
  ctx.restore();
  ctx.font = 'bold 14px monospace'; ctx.fillStyle = AMBER; ctx.textBaseline = 'top';
  ctx.fillText(t.name.toUpperCase(), 136, 44);
  ctx.font = '13px monospace'; ctx.fillStyle = '#cfe9ff';
  ctx.fillText(`RNG ${fmtDistance(t.distance)}`, 136, 66);
  ctx.fillText(`CLS ${t.closing >= 0 ? '+' : ''}${Math.round(t.closing)} m/s`, 136, 84);
  bar(ctx, 136, 120, w - 152, 10, t.shield, CYAN, 'SHD');
  bar(ctx, 136, 152, w - 152, 10, t.hull, levelColor(t.hull), 'HUL');
  ctx.fillStyle = s.locked ? RED : s.lock > 0 ? AMBER : DIM;
  ctx.font = 'bold 14px monospace';
  ctx.fillText(s.locked ? 'MISSILE LOCK' : s.lock > 0 ? `LOCKING ${pct(s.lock)}` : 'NO LOCK', 136, 180);
}

/**
 * Radar: blips in the ship's local frame (x right, y up, z back). Top-down
 * view (forward = up on screen); stalk length shows elevation.
 */
export function drawRadar(ctx, w, h, s) {
  frame(ctx, w, h, 'RADAR', CYAN);
  const cx = w / 2, cy = h / 2 + 10, R = Math.min(w, h) / 2 - 24;
  ctx.strokeStyle = DIM; ctx.lineWidth = 1;
  for (const f of [1, 0.66, 0.33]) { ctx.beginPath(); ctx.ellipse(cx, cy, R * f, R * f * 0.8, 0, 0, Math.PI * 2); ctx.stroke(); }
  ctx.beginPath(); ctx.moveTo(cx - R, cy); ctx.lineTo(cx + R, cy); ctx.moveTo(cx, cy - R * 0.8); ctx.lineTo(cx, cy + R * 0.8); ctx.stroke();
  // sweep
  const a = (s.time * 1.8) % (Math.PI * 2);
  ctx.strokeStyle = 'rgba(127,216,255,0.35)';
  ctx.beginPath(); ctx.moveTo(cx, cy); ctx.lineTo(cx + Math.cos(a) * R, cy + Math.sin(a) * R * 0.8); ctx.stroke();
  ctx.font = '11px monospace'; ctx.fillStyle = DIM; ctx.textBaseline = 'top';
  ctx.fillText(fmtDistance(s.range), w - 60, 12);
  for (const b of s.blips) {
    const d = Math.hypot(b.x, b.z);
    let k = Math.min(1, d / s.range);
    // compress range logarithmically-ish so near contacts spread out
    k = Math.sqrt(k);
    const ang = Math.atan2(b.x, -b.z);
    const px = cx + Math.sin(ang) * k * R;
    const py = cy - Math.cos(ang) * k * R * 0.8;
    const elev = Math.max(-1, Math.min(1, b.y / 600)) * 18;
    const col = b.kind === 'obstacle' ? 'rgba(160,140,120,0.5)' : b.team === 'blue' ? GREEN : b.kind === 'missile' ? AMBER : RED;
    ctx.strokeStyle = col; ctx.fillStyle = col;
    ctx.beginPath(); ctx.moveTo(px, py); ctx.lineTo(px, py - elev); ctx.stroke();
    const sz = b.selected ? 5 : 3;
    if (b.y >= 0) ctx.fillRect(px - sz, py - elev - sz, sz * 2, sz * 2);
    else { ctx.beginPath(); ctx.arc(px, py - elev, sz, 0, Math.PI * 2); ctx.fill(); }
    if (b.selected) { ctx.strokeStyle = AMBER; ctx.strokeRect(px - 8, py - elev - 8, 16, 16); }
  }
  // own ship
  ctx.fillStyle = GREEN;
  ctx.beginPath(); ctx.moveTo(cx, cy - 7); ctx.lineTo(cx + 5, cy + 5); ctx.lineTo(cx - 5, cy + 5); ctx.closePath(); ctx.fill();
}
