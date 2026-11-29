// Head-up display drawn on a 2D canvas over the 3D view: reticle, lead pip,
// target brackets, off-screen arrows, lock indicator, flight data, messages.
import * as THREE from 'three';
import { fmtDistance, fmtSpeed, fmtAccel, fmtG } from '../core/units.js';
import { drawScope, drawTacMap, drawSwarmScope } from './SystemsViews.js';

const C = { main: '#7dffc4', dim: 'rgba(125,255,196,0.35)', red: '#ff5040', amber: '#ffc04d', blue: '#79c9ff', white: '#e8fff5' };
const _p = new THREE.Vector3();

/** The 2D head-up display. draw(dt, state) redraws everything each frame from a plain state object. */
export class Hud {
  constructor(canvas) {
    this.canvas = canvas;
    this.ctx = canvas.getContext('2d');
    this.messages = [];
    this.damageFlash = 0;
    this.shieldFlash = 0;
    this.hitMarker = 0;
    this.killMarker = 0;
    this.resize();
  }

  /** Match the canvas to the window (backing store scaled by the device pixel ratio, max 2). */
  resize() {
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    this.dpr = dpr;
    this.w = window.innerWidth; this.h = window.innerHeight;
    this.canvas.width = this.w * dpr; this.canvas.height = this.h * dpr;
    this.ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  }

  /** Queue a centre-screen message for `duration` s (at most 4 shown). */
  message(text, color = C.main, duration = 2.5, big = false) {
    this.messages.push({ text, color, t: duration, d: duration, big });
    if (this.messages.length > 4) this.messages.shift();
  }

  /** Project world point -> screen {x,y,behind}. */
  project(camera, worldPos) {
    _p.copy(worldPos).project(camera);
    const behind = _p.z > 1;
    return { x: (_p.x * 0.5 + 0.5) * this.w, y: (-_p.y * 0.5 + 0.5) * this.h, behind, ndcX: _p.x, ndcY: _p.y };
  }

  /**
   * Draw the HUD for one frame. s: HUD state from Game (mode, player, target, contacts, wing, lesson, replay…).
   * Element sizes scale with the window (k = min(w, h) / 900 in the helpers below).
   */
  draw(dt, s) {
    const ctx = this.ctx, w = this.w, h = this.h;
    this._hints = s.hints;
    ctx.clearRect(0, 0, w, h);
    const cx = w / 2, cy = h / 2;
    const scale = Math.min(w, h) / 900;
    ctx.lineWidth = 1.5;
    ctx.font = `${Math.round(13 * Math.max(1, scale))}px monospace`;
    ctx.textBaseline = 'middle';

    if (s.mode === 'playing' || s.mode === 'paused') {
      this._drawContacts(ctx, s, scale);
      this._drawReticle(ctx, cx, cy, s, scale);
      this._drawTarget(ctx, s, scale);
      this._drawFlightData(ctx, cx, cy, s, scale);
      this._drawMouseStick(ctx, cx, cy, s, scale);
      this._drawTopBar(ctx, s, scale);
      if (s.waypoint) this._drawWaypoint(ctx, s.waypoint, scale);
      if (s.lesson) this._drawLesson(ctx, s.lesson, scale);
      if (s.pilot) this._drawPilot(ctx, s, scale);
      if (s.squad) this._drawSquad(ctx, s.squad, scale);
      if (s.scope) drawScope(ctx, w - 376, 54, 360, s.scope, s.scopeLim);
      if (s.swarmScope) drawSwarmScope(ctx, w - 376, 54, 360, s.swarmScope);
      if (s.tacMap) { const R = Math.min(w, h) * 0.3; drawTacMap(ctx, w / 2, h * 0.42, R, s.tacMap); }
      ctx.font = `${Math.round(13 * Math.max(1, scale))}px monospace`; ctx.lineWidth = 1.5;
    }
    if (s.mode === 'external' && s.tacMap) { const R = Math.min(w, h) * 0.3; drawTacMap(ctx, w / 2, h * 0.45, R, s.tacMap); }
    if (s.replayInfo) this._drawReplayBar(ctx, s.replayInfo, scale);
    this._drawMessages(ctx, dt, scale);

    // Damage / shield vignettes
    this.damageFlash = Math.max(0, this.damageFlash - dt * 2.2);
    this.shieldFlash = Math.max(0, this.shieldFlash - dt * 3);
    if (this.damageFlash > 0) this._vignette(ctx, `rgba(255,40,20,${this.damageFlash * 0.55})`);
    if (this.shieldFlash > 0) this._vignette(ctx, `rgba(80,160,255,${this.shieldFlash * 0.35})`);
    if (s.hullFrac !== undefined && s.hullFrac < 0.3 && s.mode === 'playing') {
      this._vignette(ctx, `rgba(255,0,0,${(Math.sin(s.time * 6) * 0.5 + 0.5) * 0.18})`);
    }
  }

  /** Full-screen edge tint in `color` (damage and shield-hit flashes, the pulsing red warning). */
  _vignette(ctx, color) {
    const g = ctx.createRadialGradient(this.w / 2, this.h / 2, Math.min(this.w, this.h) * 0.3, this.w / 2, this.h / 2, Math.max(this.w, this.h) * 0.7);
    g.addColorStop(0, 'rgba(0,0,0,0)'); g.addColorStop(1, color);
    ctx.fillStyle = g; ctx.fillRect(0, 0, this.w, this.h);
  }

  /** Gun reticle (the convergence boresight, offset by head look), shield and hull arcs, hit/kill markers. */
  _drawReticle(ctx, cx, cy, s, k) {
    // The reticle marks the gun convergence boresight, offset by head look.
    const r = s.boresight || { x: cx, y: cy, behind: false };
    if (r.behind) return;
    const R = 22 * k;
    ctx.strokeStyle = C.main;
    ctx.beginPath();
    for (let i = 0; i < 4; i++) {
      const a0 = i * Math.PI / 2 + 0.3, a1 = a0 + Math.PI / 2 - 0.6;
      ctx.moveTo(r.x + Math.cos(a0) * R, r.y + Math.sin(a0) * R);
      ctx.arc(r.x, r.y, R, a0, a1);
    }
    ctx.stroke();
    ctx.beginPath();
    ctx.moveTo(r.x - 6 * k, r.y); ctx.lineTo(r.x - 2 * k, r.y);
    ctx.moveTo(r.x + 2 * k, r.y); ctx.lineTo(r.x + 6 * k, r.y);
    ctx.moveTo(r.x, r.y + 2 * k); ctx.lineTo(r.x, r.y + 6 * k);
    ctx.stroke();
    // Shield (left) and hull (right) arcs around the reticle
    const arc = (frac, left, color) => {
      const R2 = 34 * k, span = 1.2;
      const base = left ? Math.PI : 0;
      ctx.strokeStyle = 'rgba(255,255,255,0.12)'; ctx.lineWidth = 3 * k;
      ctx.beginPath(); ctx.arc(r.x, r.y, R2, base - span / 2, base + span / 2); ctx.stroke();
      ctx.strokeStyle = color;
      ctx.beginPath();
      if (left) ctx.arc(r.x, r.y, R2, base + span / 2 - span * frac, base + span / 2);
      else ctx.arc(r.x, r.y, R2, base + span / 2 - span * frac, base + span / 2);
      ctx.stroke();
      ctx.lineWidth = 1.5;
    };
    arc(s.shieldFrac, true, C.blue);
    arc(s.hullFrac, false, s.hullFrac > 0.3 ? C.main : C.red);
    // Hit / kill markers
    this.hitMarker = Math.max(0, this.hitMarker - 1 / 60 * 3);
    this.killMarker = Math.max(0, this.killMarker - 1 / 60 * 1.5);
    if (this.hitMarker > 0 || this.killMarker > 0) {
      ctx.strokeStyle = this.killMarker > 0 ? C.red : C.white;
      ctx.globalAlpha = Math.max(this.hitMarker, this.killMarker);
      const a = 10 * k, b = 18 * k;
      ctx.beginPath();
      for (const [sx, sy] of [[1, 1], [1, -1], [-1, 1], [-1, -1]]) { ctx.moveTo(r.x + sx * a, r.y + sy * a); ctx.lineTo(r.x + sx * b, r.y + sy * b); }
      ctx.stroke();
      ctx.globalAlpha = 1;
    }
    // Velocity vector (flight path marker) — where you're actually going.
    if (s.velocityMarker && !s.velocityMarker.behind && s.speed > 5) {
      const v = s.velocityMarker;
      ctx.strokeStyle = s.assist ? C.dim : C.amber;
      ctx.beginPath(); ctx.arc(v.x, v.y, 6 * k, 0, Math.PI * 2);
      ctx.moveTo(v.x - 13 * k, v.y); ctx.lineTo(v.x - 6 * k, v.y);
      ctx.moveTo(v.x + 6 * k, v.y); ctx.lineTo(v.x + 13 * k, v.y);
      ctx.moveTo(v.x, v.y - 6 * k); ctx.lineTo(v.x, v.y - 11 * k);
      ctx.stroke();
    }
  }

  /** Markers for the contacts on screen, including the wing's drones (chevrons, filled when engaged). */
  _drawContacts(ctx, s, k) {
    for (const c of s.contacts) {
      if (c.selected) continue;
      const p = c.screen;
      if (p.behind || p.x < 0 || p.y < 0 || p.x > this.w || p.y > this.h) continue;
      if (c.kind === 'drone') {
        // Wing drones: small chevrons (filled when engaged in combat).
        const r = 5 * k;
        ctx.strokeStyle = C.main; ctx.fillStyle = C.main;
        ctx.beginPath(); ctx.moveTo(p.x - r, p.y - r * 0.4); ctx.lineTo(p.x, p.y + r * 0.6); ctx.lineTo(p.x + r, p.y - r * 0.4);
        c.engaged ? ctx.fill() : ctx.stroke();
        continue;
      }
      const col = c.team === 'blue' ? C.main : C.red;
      ctx.strokeStyle = col;
      const r = Math.max(5, Math.min(18, 3000 / c.distance)) * k;
      ctx.beginPath();
      ctx.moveTo(p.x, p.y - r); ctx.lineTo(p.x + r, p.y); ctx.lineTo(p.x, p.y + r); ctx.lineTo(p.x - r, p.y); ctx.closePath();
      ctx.stroke();
    }
    for (const m of s.incomingMissiles || []) {
      const p = m.screen;
      if (p.behind) continue;
      ctx.strokeStyle = C.amber; ctx.beginPath(); ctx.arc(p.x, p.y, 6 * k, 0, Math.PI * 2); ctx.stroke();
    }
  }

  /** Target brackets with the target's hull bar, the missile-lock diamond and the lead indicator (where to shoot). */
  _drawTarget(ctx, s, k) {
    const t = s.target;
    if (!t) return;
    const p = t.screen;
    const onScreen = !p.behind && p.x > 0 && p.y > 0 && p.x < this.w && p.y < this.h;
    if (onScreen) {
      const r = Math.max(16, Math.min(70, 9000 / t.distance)) * k;
      ctx.strokeStyle = C.amber; ctx.lineWidth = 2;
      const L = r * 0.45;
      ctx.beginPath();
      for (const [sx, sy] of [[-1, -1], [1, -1], [1, 1], [-1, 1]]) {
        ctx.moveTo(p.x + sx * r, p.y + sy * (r - L)); ctx.lineTo(p.x + sx * r, p.y + sy * r); ctx.lineTo(p.x + sx * (r - L), p.y + sy * r);
      }
      ctx.stroke(); ctx.lineWidth = 1.5;
      ctx.fillStyle = C.amber; ctx.textAlign = 'left';
      ctx.fillText(fmtDistance(t.distance), p.x + r + 6, p.y - r + 6);
      ctx.fillText(t.name, p.x + r + 6, p.y - r + 22 * k);
      // Hull bar under the bracket
      ctx.fillStyle = 'rgba(255,192,77,0.25)'; ctx.fillRect(p.x - r, p.y + r + 5, r * 2, 3);
      ctx.fillStyle = C.amber; ctx.fillRect(p.x - r, p.y + r + 5, r * 2 * t.hullFrac, 3);
      ctx.fillStyle = C.blue; ctx.fillRect(p.x - r, p.y + r + 10, r * 2 * t.shieldFrac, 2);
      // Missile lock: a diamond that closes in, turns red and solid when locked.
      if (s.lock > 0) {
        const lr = r * (2.2 - 1.2 * s.lock);
        ctx.strokeStyle = s.locked ? C.red : C.amber;
        ctx.lineWidth = s.locked ? 3 : 1.5;
        ctx.save(); ctx.translate(p.x, p.y); ctx.rotate(Math.PI / 4 + (s.locked ? 0 : s.time * 3));
        ctx.strokeRect(-lr / 1.4, -lr / 1.4, lr * 1.41, lr * 1.41);
        ctx.restore(); ctx.lineWidth = 1.5;
        if (s.locked) { ctx.fillStyle = C.red; ctx.textAlign = 'center'; ctx.fillText('LOCK', p.x, p.y - r - 14 * k); }
      }
    } else {
      this._edgeArrow(ctx, p, C.amber, fmtDistance(t.distance), k);
    }
    // Lead indicator (where to shoot)
    const L = s.lead;
    if (L && !L.behind) {
      const near = s.boresight && Math.hypot(L.x - s.boresight.x, L.y - s.boresight.y) < 20 * k;
      ctx.strokeStyle = near ? C.red : C.amber;
      ctx.lineWidth = near ? 2.5 : 1.5;
      ctx.beginPath(); ctx.arc(L.x, L.y, 7 * k, 0, Math.PI * 2); ctx.stroke();
      ctx.beginPath(); ctx.arc(L.x, L.y, 1.5, 0, Math.PI * 2); ctx.stroke();
      ctx.lineWidth = 1.5;
      if (onScreen) { ctx.strokeStyle = 'rgba(255,192,77,0.25)'; ctx.beginPath(); ctx.moveTo(p.x, p.y); ctx.lineTo(L.x, L.y); ctx.stroke(); }
    }
  }

  /** Arrow at the screen edge pointing at an off-screen projected point. */
  _edgeArrow(ctx, p, color, label, k) {
    let dx = p.ndcX, dy = -p.ndcY;
    if (p.behind) { dx = -dx; dy = -dy; if (Math.abs(dx) < 1e-3 && Math.abs(dy) < 1e-3) dy = 1; }
    const a = Math.atan2(dy, dx);
    const R = Math.min(this.w, this.h) * 0.36;
    const x = this.w / 2 + Math.cos(a) * R, y = this.h / 2 + Math.sin(a) * R;
    ctx.fillStyle = color;
    ctx.save(); ctx.translate(x, y); ctx.rotate(a);
    ctx.beginPath(); ctx.moveTo(16 * k, 0); ctx.lineTo(-6 * k, -10 * k); ctx.lineTo(-6 * k, 10 * k); ctx.closePath(); ctx.fill();
    ctx.restore();
    ctx.textAlign = 'center'; ctx.fillText(label, x - Math.cos(a) * 28 * k, y - Math.sin(a) * 28 * k);
  }

  /** Flight School waypoint marker. */
  _drawWaypoint(ctx, wp, k) {
    const p = wp.screen;
    const on = !p.behind && p.x > 0 && p.y > 0 && p.x < this.w && p.y < this.h;
    if (!on) { this._edgeArrow(ctx, p, '#33ddff', fmtDistance(wp.distance), k); return; }
    const r = 12 * k;
    ctx.strokeStyle = '#33ddff'; ctx.lineWidth = 2;
    ctx.beginPath(); ctx.moveTo(p.x, p.y - r); ctx.lineTo(p.x + r, p.y); ctx.lineTo(p.x, p.y + r); ctx.lineTo(p.x - r, p.y); ctx.closePath(); ctx.stroke();
    ctx.lineWidth = 1.5; ctx.fillStyle = '#33ddff'; ctx.textAlign = 'center';
    ctx.fillText(fmtDistance(wp.distance), p.x, p.y + r + 12 * k);
  }

  /** Split text into lines that fit `width` px in the current font. */
  _wrap(ctx, text, width) {
    const words = text.split(' '), out = [];
    let line = '';
    for (const w of words) {
      const t = line ? `${line} ${w}` : w;
      if (ctx.measureText(t).width > width && line) { out.push(line); line = w; } else line = t;
    }
    if (line) out.push(line);
    return out;
  }

  /** Flight School lesson panel: title, instructions and progress. */
  _drawLesson(ctx, L, k) {
    const fs = Math.round(13 * Math.max(1, k));
    const lh = fs * 1.35;
    const width = Math.min(this.w * 0.3, 440 * Math.max(1, k));
    const x = 16, y = 56;
    ctx.font = `${fs}px monospace`;
    const lines = L.lines.flatMap((l) => [...this._wrap(ctx, l, width - 24), '']);
    lines.pop();
    const h = lh * (lines.length + 2.2) + 14;
    ctx.fillStyle = 'rgba(2,10,16,0.72)'; ctx.fillRect(x, y, width, h);
    ctx.strokeStyle = 'rgba(121,201,255,0.6)'; ctx.strokeRect(x, y, width, h);
    ctx.textAlign = 'left'; ctx.fillStyle = '#79c9ff';
    ctx.font = `bold ${fs}px monospace`;
    ctx.fillText(`LESSON ${L.index}/${L.total}: ${L.title.toUpperCase()}`, x + 12, y + lh * 0.9);
    ctx.font = `${fs}px monospace`; ctx.fillStyle = '#e8fff5';
    lines.forEach((line, i) => ctx.fillText(line, x + 12, y + lh * (i + 2.1)));
    const by = y + h - 12;
    ctx.fillStyle = 'rgba(121,201,255,0.2)'; ctx.fillRect(x + 12, by, width - 24, 5);
    ctx.fillStyle = L.done ? '#7dffc4' : '#79c9ff'; ctx.fillRect(x + 12, by, (width - 24) * L.progress, 5);
    ctx.font = `${Math.round(11 * Math.max(1, k))}px monospace`; ctx.fillStyle = 'rgba(232,255,245,0.5)'; ctx.textAlign = 'right';
    ctx.fillText('N: skip', x + width - 10, y + lh * 0.9);
    ctx.font = `${Math.round(13 * Math.max(1, k))}px monospace`;
  }

  /** Replay banner: label, playback speed and time, with the camera and speed key hints. */
  _drawReplayBar(ctx, r, k) {
    const y = this.h - 26, x = 16, w = this.w - 32;
    ctx.fillStyle = 'rgba(2,10,16,0.7)'; ctx.fillRect(0, y - 22, this.w, 48);
    ctx.fillStyle = 'rgba(121,201,255,0.25)'; ctx.fillRect(x, y + 8, w, 4);
    ctx.fillStyle = '#79c9ff'; ctx.fillRect(x, y + 8, w * Math.min(1, r.t / Math.max(1e-3, r.T)), 4);
    ctx.textAlign = 'left'; ctx.fillStyle = '#79c9ff';
    const ver = r.verified === true ? '  ✓ deterministic' : r.verified === false ? '  ✗ diverged' : '';
    ctx.fillText(`● ${r.label || 'REPLAY'}  ×${r.speed}   ${r.t.toFixed(1)} / ${r.T.toFixed(1)} s   camera: ${r.cam}   seed ${r.seed}${ver}`, x, y - 6);
    ctx.textAlign = 'right'; ctx.fillStyle = 'rgba(121,201,255,0.6)';
    const h = this._hints || {};
    ctx.fillText(`${h.camera || 'R/T'} camera · ${h.speed || 'W/S'} speed · ${h.map || 'M'} map · ${h.menu || 'Esc'} menu`, x + w, y - 6);
  }

  /** Drone wing status (bottom-left of the forward view). */
  _drawSquad(ctx, q, k) {
    const x = 16, y = this.h * 0.52;
    ctx.textAlign = 'left';
    ctx.fillStyle = 'rgba(2,10,16,0.55)';
    ctx.fillRect(x - 8, y - 14, 330 * k, (q.comms !== 'ideal' ? 96 : 78) * k);
    ctx.fillStyle = C.main;
    ctx.fillText(`WING ${q.alive}/${q.total}`, x, y);
    for (let i = 0; i < q.total; i++) {
      ctx.fillStyle = i < q.alive ? C.main : 'rgba(255,80,64,0.5)';
      ctx.fillRect(x + 80 * k + i * 9 * k, y - 4, 6 * k, 8);
    }
    ctx.fillStyle = q.order === 'attack' ? C.red : q.order === 'recall' ? C.amber : q.order === 'screen' ? C.blue : C.main;
    ctx.fillText(q.label + (q.order === 'formUp' ? ` (${q.formation})` : ''), x, y + 18 * k);
    ctx.fillStyle = C.dim;
    // Autonomy level; while an operator order overrides the automation, the seconds until it resumes.
    const auto = q.autonomy === 'manual' ? '  MANUAL'
      : (q.override > 0 ? `  ${q.autonomy.toUpperCase()} in ${Math.ceil(q.override)}s` : `  ${q.autonomy.toUpperCase()}`);
    ctx.fillText(`engaged ${q.engaged}${auto}`, x, y + 36 * k);
    if (q.proposal) {
      const key = { attack: '↑', defend: '↓', screen: '↓', formUp: '←', recall: '→' }[q.proposal.order];
      const blink = (performance.now() / 400) % 2 < 1;
      const text = q.autonomy === 'veto'
        ? `WING WILL ${q.proposal.label} in ${q.proposal.remaining.toFixed(0)}s — any order vetoes`
        : `WING REQUESTS ${q.proposal.label} — press ${key} to approve (${q.proposal.remaining.toFixed(0)}s)`;
      ctx.font = `bold ${Math.round(14 * Math.max(1, k))}px monospace`;
      const tw = ctx.measureText(text).width;
      ctx.fillStyle = 'rgba(40,24,0,0.85)'; ctx.fillRect(x - 8, y - 46 * k, tw + 16, 24 * k);
      ctx.strokeStyle = blink ? C.amber : 'rgba(255,192,77,0.4)'; ctx.lineWidth = 2; ctx.strokeRect(x - 8, y - 46 * k, tw + 16, 24 * k); ctx.lineWidth = 1.5;
      ctx.fillStyle = C.amber; ctx.fillText(text, x, y - 34 * k);
      ctx.font = `${Math.round(13 * Math.max(1, k))}px monospace`;
    }
    if (q.comms !== 'ideal') {
      ctx.fillStyle = q.synced < q.alive ? C.amber : C.dim;
      ctx.fillText(`C2 ${q.comms.toUpperCase()}  sync ${q.synced}/${q.alive}${q.inflight ? `  ${q.inflight} in flight` : ''}`, x, y + 72 * k);
    }
    ctx.fillText((this._hints && this._hints.squad) || 'keys 1 atk · 2 def (×2 screen) · 3 form · 4 recall', x, y + 54 * k);
  }

  /** Pilot G-strain meter under the speed tape. */
  _drawPilot(ctx, s, k) {
    const pl = s.pilot;
    const x = this.w / 2 - 290 * k, y = this.h / 2 + 80 * k, w = 60 * k;
    ctx.textAlign = 'left';
    ctx.fillStyle = 'rgba(125,255,196,0.35)'; ctx.fillRect(x, y, w, 4);
    const f = Math.min(1, pl.strain);
    ctx.fillStyle = f < 0.35 ? C.main : f < 0.7 ? C.amber : C.red;
    ctx.fillRect(x, y, w * f, 4);
    ctx.fillText(pl.conscious ? 'G-STRAIN' : 'G-LOC', x, y + 14 * k);
    if (pl.redout > 0.05) { ctx.fillStyle = C.red; ctx.fillRect(x, y + 22 * k, w * Math.min(1, pl.redout), 3); }
  }

  /** Flight data: speed tape (commanded vs actual) and throttle on the left, laser energy and boost on the right, G load. */
  _drawFlightData(ctx, cx, cy, s, k) {
    // Left: speed tape + throttle; right: altitude-equivalent = laser cap & boost.
    const x0 = cx - 260 * k, x1 = cx + 260 * k, top = cy - 150 * k, H = 180 * k;
    ctx.strokeStyle = C.dim; ctx.fillStyle = C.main; ctx.textAlign = 'right';
    ctx.strokeRect(x0 - 8 * k, top, 8 * k, H);
    ctx.fillStyle = s.boosting ? C.amber : C.main;
    const th = s.throttle * H;
    ctx.fillRect(x0 - 8 * k, top + H - th, 8 * k, th);
    // commanded vs actual speed
    const sp = Math.min(1, s.speed / s.maxBoostSpeed);
    ctx.strokeStyle = C.white;
    ctx.beginPath(); ctx.moveTo(x0 - 14 * k, top + H - sp * H); ctx.lineTo(x0 + 2 * k, top + H - sp * H); ctx.stroke();
    ctx.fillStyle = C.main;
    ctx.fillText(`${Math.round(s.speed)}`, x0 - 18 * k, top + H - sp * H);
    ctx.fillText('SPD m/s', x0 - 18 * k, top - 12 * k);
    ctx.fillText(`THR ${Math.round(s.throttle * 100)}%`, x0, top + H + 16 * k);
    ctx.fillText(`${fmtG(s.gLoad)}  ${fmtAccel(s.gLoad * 9.81)}`, x0, top + H + 34 * k);

    ctx.textAlign = 'left';
    ctx.strokeStyle = C.dim;
    ctx.strokeRect(x1, top, 8 * k, H);
    ctx.fillStyle = s.energy > 0.2 ? C.blue : C.red;
    ctx.fillRect(x1, top + H - s.energy * H, 8 * k, s.energy * H);
    ctx.strokeRect(x1 + 14 * k, top, 8 * k, H);
    ctx.fillStyle = C.amber;
    ctx.fillRect(x1 + 14 * k, top + H - s.boostFuel * H, 8 * k, s.boostFuel * H);
    ctx.fillStyle = C.main;
    ctx.fillText('CAP BST', x1 - 4 * k, top - 12 * k);
    ctx.fillText(`MSL ${s.missiles}`, x1, top + H + 16 * k);
    if (!s.assist) { ctx.fillStyle = C.amber; ctx.fillText('FA OFF', x1, top + H + 34 * k); }
    if (s.slip) { ctx.fillStyle = C.amber; ctx.fillText('SLIP', x1, top + H + 52 * k); }
  }

  /** Virtual stick indicator when flying with the mouse. */
  _drawMouseStick(ctx, cx, cy, s, k) {
    if (!s.mouse || !s.mouse.active) return;
    const R = 140 * k;
    ctx.strokeStyle = 'rgba(125,255,196,0.15)';
    ctx.beginPath(); ctx.arc(cx, cy, R, 0, Math.PI * 2); ctx.stroke();
    const x = cx + s.mouse.x * R, y = cy + s.mouse.y * R;
    ctx.strokeStyle = C.dim;
    ctx.beginPath(); ctx.moveTo(cx, cy); ctx.lineTo(x, y); ctx.stroke();
    ctx.beginPath(); ctx.arc(x, y, 4, 0, Math.PI * 2); ctx.stroke();
  }

  /** Top bar: score, wave, kills and hostiles, frame rate, and the out-of-bounds and missile warnings. */
  _drawTopBar(ctx, s, k) {
    ctx.textAlign = 'left'; ctx.fillStyle = C.main;
    ctx.fillText(`SCORE ${s.score}`, 16, 20);
    ctx.fillText(`WAVE ${s.wave}   KILLS ${s.kills}   HOSTILES ${s.hostiles}`, 16, 38);
    ctx.textAlign = 'right';
    ctx.fillStyle = C.dim;
    ctx.fillText(s.inputLabel, this.w - 16, 20);
    if (s.fps) ctx.fillText(`${s.fps} fps`, this.w - 16, 38);
    if (s.outOfBounds) {
      ctx.textAlign = 'center'; ctx.fillStyle = (s.time * 2) % 1 < 0.5 ? C.red : C.amber;
      ctx.fillText(`LEAVING ${(s.boundsLabel || 'combat area').toUpperCase()} - TURN BACK`, this.w / 2, this.h * 0.25);
    }
    if (s.incoming > 0) {
      ctx.textAlign = 'center'; ctx.fillStyle = (s.time * 4) % 1 < 0.5 ? C.red : C.amber;
      ctx.fillText(`MISSILE WARNING x${s.incoming}`, this.w / 2, this.h * 0.25 + 20);
    }
  }

  /** Queued messages, fading out as their time runs down. */
  _drawMessages(ctx, dt, k) {
    let y = this.h * 0.16;
    ctx.textAlign = 'center';
    for (const m of this.messages) {
      m.t -= dt;
      const a = Math.min(1, m.t / 0.5, (m.d - m.t) / 0.15 + 0.2);
      ctx.globalAlpha = Math.max(0, a);
      ctx.fillStyle = m.color;
      ctx.font = m.big ? `bold ${Math.round(28 * Math.max(1, k))}px monospace` : `${Math.round(15 * Math.max(1, k))}px monospace`;
      ctx.fillText(m.text, this.w / 2, y);
      y += m.big ? 40 : 24;
    }
    ctx.globalAlpha = 1;
    ctx.font = `${Math.round(13 * Math.max(1, k))}px monospace`;
    this.messages = this.messages.filter((m) => m.t > 0);
  }
}
