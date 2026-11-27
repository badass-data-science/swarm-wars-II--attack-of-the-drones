// Scripted gameplay tests run inside the real game (?devtest=name).
// The "autopilot student" flies Flight School through the actual input layer
// (InputManager axes/buttons + Game._act), steering with the AI steering law.
import * as THREE from 'three';
import { steerToward } from '../src/ai/steering.js';
import { leadPoint } from '../src/combat/ballistics.js';
import { emptyControls } from '../src/entities/Ship.js';

const _a = new THREE.Vector3(), _b = new THREE.Vector3(), _c = new THREE.Vector3();

export function school(game, { maxPerLesson = 120 } = {}) {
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
        case 'Gates': if (sc.data.waypoint) steer(sc.data.waypoint, 2.5); dn.throttleDown = p.controls.throttle > 0.5; dn.throttleUp = p.controls.throttle < 0.45; break;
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
          if (tg && tg.alive) { steer(tg.position, 3); if (game.targeting.target !== tg) game.targeting.setTarget(tg); dn.missile = game.targeting.locked; }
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
      game.simStep(1 / 60);
      t += 1 / 60;
      if (sc.doneTimer >= 0 && !done) { done = true; res.push({ lesson: title, ok: true, t: +t.toFixed(1) }); }
    }
    if (!done) { res.push({ lesson: title, ok: false, t: +t.toFixed(1), progress: +sc.progress.toFixed(2), strainMax: game.player.pilot.strain }); sc.skip(); }
  }
  clear();
  return res;
}
