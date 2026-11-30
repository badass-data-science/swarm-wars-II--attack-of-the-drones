// Flight School: a guided, no-threat tutorial that teaches the control system
// one concept at a time. Each lesson has a measurable completion criterion
// computed from simulation state (rates, positions, pilot strain...).
import * as THREE from 'three';
import { CONFIG } from '../config.js';
import { Ship, emptyControls } from '../entities/Ship.js';
import { steerToward } from '../ai/steering.js';
import { createTargetModel } from '../world/models.js';
import { actionLabel, axisLabel, padStyle } from '../input/labels.js';

// Clear airspace far from the asteroid field.
const START = new THREE.Vector3(0, 2600, 3200);
const _v = new THREE.Vector3(), _v2 = new THREE.Vector3();

/** Controller that flies a circle (for the moving-target lesson). */
class OrbitController {
  constructor(center, radius, speed) { this.center = center; this.radius = radius; this.speed = speed; this.angle = 0; this.c = emptyControls(); }
  update(ship, dt) {
    const rel = _v.copy(ship.position).sub(this.center);
    this.angle = Math.atan2(rel.z, rel.x) + 0.35;
    const aim = _v2.set(Math.cos(this.angle) * this.radius, 0, Math.sin(this.angle) * this.radius).add(this.center);
    steerToward(ship, aim, this.c, 2);
    this.c.throttle = this.speed;
    return this.c;
  }
}

/** Mesh for a ring gate of the given radius (m). */
function gateMesh(radius) {
  const g = new THREE.Group();
  const ring = new THREE.Mesh(new THREE.TorusGeometry(radius, 1.6, 8, 48), new THREE.MeshBasicMaterial({
    color: 0x33ddff, toneMapped: false, transparent: true, opacity: 0.9
  }));
  g.add(ring);
  for (let i = 0; i < 8; i++) {
    const a = (i / 8) * Math.PI * 2;
    const tick = new THREE.Mesh(new THREE.BoxGeometry(1.2, 6, 1.2), ring.material);
    tick.position.set(Math.cos(a) * (radius + 4), Math.sin(a) * (radius + 4), 0);
    tick.rotation.z = a + Math.PI / 2;
    g.add(tick);
  }
  g.userData.ring = ring;
  return g;
}

/** The Flight School scenario: lessons with measurable completion checks, inside its own training area. */
export class FlightSchool {
  constructor(game) {
    this.game = game;
    this.kind = 'school';
    this.lessonIndex = -1;
    this.objects = [];
    this.lessons = this._lessons();
  }

  /** Begin the first lesson. */
  start() {
    const p = this.game.player;
    p.object.position.copy(START);
    p.object.quaternion.identity();
    p.velocity.set(0, 0, -40);
    this.game.playerController.throttle = 0.3;
    this.next();
  }

  get lesson() { return this.lessons[this.lessonIndex]; }
  /** Training area: warn beyond warnRadius of START (the student is returned beyond returnRadius). */
  get area() { return { center: START, radius: CONFIG.school.warnRadius, label: 'training area' }; }

  /** Clean up the current lesson and start the next one (or finish the school). */
  next() {
    this._cleanup();
    this.lessonIndex++;
    const L = this.lesson;
    if (!L) return;
    this.progress = 0;
    this.data = {};
    this.doneTimer = -1;
    if (L.setup) L.setup.call(this);
    this.game.hud.message(`LESSON ${this.lessonIndex + 1}: ${L.title.toUpperCase()}`, '#79c9ff', 3, true);
    this.game.audio.blip(660, 0.15, 0.12, 'triangle');
  }

  skip() { if (this.lesson) this.next(); }

  /** Run the current lesson's check; after it passes, wait briefly, then move on. */
  step(dt) {
    const L = this.lesson;
    if (!L) return;
    const p = this.game.player;
    if (this.doneTimer >= 0) {
      this.doneTimer -= dt;
      if (this.doneTimer < 0) this.next();
      return;
    }
    this.progress = Math.min(1, L.check.call(this, p, dt));
    if (this.progress >= 1) {
      this.doneTimer = 2.2;
      this.game.hud.message('WELL DONE', '#7dffc4', 2, true);
      this.game.audio.blip(990, 0.2, 0.12, 'triangle');
    }
    // Keep student near the school area if they wander off.
    if (p.position.distanceTo(START) > CONFIG.school.returnRadius) {
      this.game.hud.message('Returning you to the training area', '#ffc04d', 2);
      p.object.position.copy(START); p.velocity.set(0, 0, -40); p.object.quaternion.identity();
    }
  }

  /** Info for the lesson panel and HUD waypoint. */
  hudInfo() {
    const L = this.lesson;
    if (!L) return {
      title: 'Flight School complete',
      lines: ['You are qualified. Try Combat on Trainee difficulty next.', 'Press Pause (Start / Esc) for the menu.'],
      progress: 1, index: this.lessons.length, total: this.lessons.length
    };
    const lines = typeof L.text === 'function' ? L.text.call(this, this.game.input.gamepad) : L.text;
    return {
      title: L.title, lines, progress: this.progress, index: this.lessonIndex + 1, total: this.lessons.length,
      waypoint: this.data.waypoint || null, done: this.doneTimer >= 0
    };
  }

  _cleanup() {
    for (const o of this.objects) {
      if (o.isShip) { if (o.alive) o.alive = false; this.game.world.removeShip(o); }
      else this.game.scene.remove(o);
    }
    this.objects = [];
  }

  dispose() { this._cleanup(); this.lessonIndex = this.lessons.length; }

  /** Add a target drone for a gunnery lesson (stationary unless a controller is given). */
  _spawnTarget(pos, controller = null, name = 'Target drone') {
    const w = this.game.world;
    const ship = new Ship({
      world: w, team: 'red', kind: 'target', name, stats: { ...CONFIG.enemy, shield: 0, hull: 30 },
      mesh: createTargetModel(), controller
    });
    ship.object.position.copy(pos);
    /** @type {any} */ (ship).isShip = true;
    w.addShip(ship);
    this.objects.push(ship);
    return ship;
  }

  /** Point `dist` ahead of the player (or along frame `q`), offset right/up in that frame. */
  _ahead(dist, right = 0, up = 0, q = this.game.player.quaternion) {
    const p = this.game.player;
    return new THREE.Vector3(0, 0, -1).applyQuaternion(q).multiplyScalar(dist)
      .add(new THREE.Vector3(1, 0, 0).applyQuaternion(q).multiplyScalar(right))
      .add(new THREE.Vector3(0, 1, 0).applyQuaternion(q).multiplyScalar(up))
      .add(p.position);
  }

  /**
   * Orientation for laying out a course of points [dist, right, up]: the
   * player's own heading if every point fits inside the training area (with a
   * margin), otherwise a frame aimed at the area's centre (START), so the course
   * runs back into the area. A point also counts as fitting if it is no farther
   * from START than the player already is.
   */
  _courseFrame(points) {
    const p = this.game.player, S = CONFIG.school;
    const limit = Math.max(S.warnRadius - S.courseMargin, p.position.distanceTo(START));
    const fits = (q) => points.every(([d, r, u]) => this._ahead(d, r, u, q).distanceTo(START) <= limit);
    if (fits(p.quaternion)) return p.quaternion;
    const up = new THREE.Vector3(0, 1, 0);
    const toC = START.clone().sub(p.position);
    if (toC.lengthSq() < 1) return p.quaternion;
    if (Math.abs(toC.clone().normalize().dot(up)) > 0.98) up.set(0, 0, 1).applyQuaternion(p.quaternion);
    const m = new THREE.Matrix4().lookAt(p.position, START, up); // −Z toward START
    return new THREE.Quaternion().setFromRotationMatrix(m);
  }

  /** The lesson list: each has a title, instructions, setup and a completion check. */
  _lessons() {
    const pad = (gp, padText, kbText) => (gp ? padText : kbText);
    // Name of the control bound to an action, as printed on the connected controller.
    const input = this.game.input;
    const K = (gp, id, kbText, long = true) => (gp && actionLabel(input, id, { long })) || kbText;
    const isPad = (gp) => ['dualAction', 'xbox'].includes(padStyle(gp));
    const throttleText = (gp) => {
      const up = actionLabel(input, 'throttleUp', { long: true }), dn = actionLabel(input, 'throttleDown', { long: true });
      if (up && dn) return `Hold ${up} to raise throttle and ${dn} to lower it.`;
      return 'Move the throttle slider (or lever) on your stick.';
    };
    const rudderText = (gp) => {
      const l = actionLabel(input, 'yawLeft', { long: true }), r = actionLabel(input, 'yawRight', { long: true });
      if (l && r) return `${l[0].toUpperCase() + l.slice(1)} = rudder left, ${r} = rudder right.`;
      const a = axisLabel(input, 'yaw');
      return `Twist the stick for rudder${a ? ` (${a})` : ''}.`;
    };
    const rate = (p) => p.flight.angularVelocity;
    return [
      {
        title: 'Throttle',
        text: (gp) => [
          'The throttle sets the speed the flight computer holds (not thrust directly).',
          pad(gp, throttleText(gp), 'Hold W to raise throttle, S to lower it. X cuts it to zero.'),
          'Goal: throttle above 80%, then back below 20%. Watch the SPD tape on the left.',
        ],
        check(p) {
          const t = p.controls.throttle;
          if (t > 0.8) this.data.high = true;
          if (this.data.high && t < 0.2) return 1;
          return this.data.high ? 0.5 + 0.5 * (1 - (t - 0.2) / 0.6) : t / 0.8 * 0.5;
        },
      },
      {
        title: 'Pitch',
        text: (gp) => [
          'Pitch moves the nose up and down. Like real aircraft: pull BACK for nose UP.',
          pad(gp, isPad(gp) ? 'Left stick back = nose up, forward = nose down.' : 'Stick back = nose up, forward = nose down.', 'Mouse up/down (click the view first), or ↓ = nose up, ↑ = nose down.'),
          'Goal: pitch up through a total of 90°, then down 45°.',
        ],
        check(p, dt) {
          const w = rate(p).x;
          this.data.up = (this.data.up || 0) + Math.max(0, w) * dt;
          this.data.down = (this.data.down || 0) + Math.max(0, -w) * dt;
          return Math.min(1, this.data.up / (Math.PI / 2)) * 0.6 + Math.min(1, this.data.down / (Math.PI / 4)) * 0.4;
        },
      },
      {
        title: 'Roll',
        text: (gp) => [
          'Roll rotates you around the nose. Fighters roll first, then pull, to turn.',
          pad(gp, isPad(gp) ? 'Left stick left/right.' : 'Stick left/right.', 'A/D are rudder; roll with ←/→ or Q/E.'),
          'Goal: one full roll (360°) in either direction.',
        ],
        check(p, dt) {
          this.data.roll = (this.data.roll || 0) + rate(p).z * dt;
          return Math.abs(this.data.roll) / (Math.PI * 2);
        },
      },
      {
        title: 'Rudder (yaw)',
        text: (gp) => [
          'Rudder swings the nose left/right without banking. Slow, but precise for aiming.',
          pad(gp, rudderText(gp), 'A = rudder left, D = rudder right (or mouse left/right).'),
          'Goal: yaw 30° left and 30° right.',
        ],
        check(p, dt) {
          const w = rate(p).y;
          this.data.l = (this.data.l || 0) + Math.max(0, w) * dt;
          this.data.r = (this.data.r || 0) + Math.max(0, -w) * dt;
          return Math.min(1, this.data.l / 0.52) * 0.5 + Math.min(1, this.data.r / 0.52) * 0.5;
        },
      },
      {
        title: 'Gates',
        text: () => [
          'Fly through the 6 rings. The cyan diamond on the HUD marks the next one;',
          'an arrow at the screen edge points to it when it is off-screen.',
          'Tip: roll so the gate is "above" your nose, then pull back. Use ~50% throttle.',
          ...(this.data && this.data.courseTurned ? ['The course is laid out back toward the training area, so turn around and follow the arrow.'] : []),
        ],
        setup() {
          const p = this.game.player;
          const offsets = [[0, 0], [120, 60], [260, -40], [140, -160], [-120, -60], [-60, 120]];
          const q = this._courseFrame(offsets.map(([r, u], i) => [450 * (i + 1), r, u]));
          this.data.gates = [];
          this.data.courseTurned = q !== p.quaternion;
          let prev = p.position.clone();
          offsets.forEach(([r, u], i) => {
            const pos = this._ahead(450 * (i + 1), r, u, q);
            const m = gateMesh(32);
            m.position.copy(pos);
            const n = pos.clone().sub(prev).normalize();
            m.quaternion.setFromUnitVectors(new THREE.Vector3(0, 0, 1), n);
            this.game.scene.add(m); this.objects.push(m);
            this.data.gates.push({ mesh: m, pos, normal: n, passed: false });
            prev = pos;
          });
          this.data.gi = 0;
          this.data.lastSide = null;
        },
        check(p) {
          const gates = this.data.gates, gi = this.data.gi;
          const g = gates[gi];
          if (!g) return 1;
          gates.forEach((x, i) => { x.mesh.userData.ring.material.opacity = i === gi ? 1 : i < gi ? 0.15 : 0.35; });
          this.data.waypoint = g.pos;
          const rel = _v.copy(p.position).sub(g.pos);
          const side = Math.sign(rel.dot(g.normal));
          if (this.data.lastSide === -1 && side === 1) {
            const lateral = rel.addScaledVector(g.normal, -rel.dot(g.normal)).length();
            if (lateral < 34) {
              this.data.gi++;
              this.game.audio.blip(880 + 80 * this.data.gi, 0.1, 0.12, 'sine');
              this.game.hud.message(`GATE ${this.data.gi}/${gates.length}`, '#33ddff', 1.2);
            } else this.game.hud.message('Missed — come around and try again', '#ffc04d', 1.5);
          }
          this.data.lastSide = side;
          if (this.data.gi >= gates.length) { this.data.waypoint = null; return 1; }
          return this.data.gi / gates.length;
        },
      },
      {
        title: 'Flight assist',
        text: (gp) => [
          'The flight computer normally makes you travel where the nose points.',
          `Turn it OFF with ${K(gp, 'toggleAssist', 'the V key')}, then turn hard: momentum carries you sideways (Newton's 1st law).`,
          'The circle-with-wings symbol shows where you are actually going (velocity vector).',
          'Goal: with assist OFF, get 30° between nose and velocity. Then turn assist back ON.',
        ],
        check(p) {
          if (!p.flight.assist && p.flight.speed > 10) {
            const ang = p.forward(_v).angleTo(_v2.copy(p.velocity).normalize());
            this.data.maxSlip = Math.max(this.data.maxSlip || 0, ang);
          }
          const slipOk = (this.data.maxSlip || 0) >= 0.52;
          if (slipOk && p.flight.assist) return 1;
          return Math.min(0.9, (this.data.maxSlip || 0) / 0.52 * 0.9);
        },
      },
      {
        title: 'Guns',
        text: (gp) => [
          `Fire lasers with ${K(gp, 'fire', 'Space or left mouse')}. Lasers converge 450 m ahead of the reticle.`,
          `Target the nearest drone with ${K(gp, 'targetNearest', 'R')}. Moving targets: aim at the small LEAD circle.`,
          'Goal: destroy the 3 orange target drones. They are harmless.',
        ],
        setup() {
          this.data.targets = [this._ahead(600, -80, 20), this._ahead(700, 90, -30), this._ahead(800, 0, 70)].map((pos, i) => this._spawnTarget(
            pos, null, `Target ${i + 1}`
          ));
        },
        check() { return this.data.targets.filter((t) => !t.alive).length / 3; },
      },
      {
        title: 'Missiles',
        text: (gp) => [
          'Missiles home on a LOCKED target. Select it, keep it inside the reticle area',
          'until the diamond closes and turns red ("LOCK" + steady tone),',
          `then fire with ${K(gp, 'missile', 'F or right mouse')}. Goal: destroy the circling drone.`,
        ],
        setup() {
          const center = this._ahead(900, 0, 0);
          const t = this._spawnTarget(center.clone().add(new THREE.Vector3(300, 0, 0)), new OrbitController(center, 300, 0.45), 'Moving target');
          t.velocity.set(0, 0, -50);
          this.data.target = t;
          this.game.targeting.setTarget(t);
        },
        check(p) {
          if (p.missiles.count < 2) p.missiles.rearm();
          return this.data.target.alive ? (this.game.targeting.locked ? 0.5 : this.game.targeting.lock * 0.5) : 1;
        },
      },
      {
        title: 'Commanding your drone wing',
        text(gp) {
          const steps = [
            `Open the tactical map: ${K(gp, 'toggleMap', 'M')}. Leave it open or closed as you like.`,
            `Order FORM UP: ${K(gp, 'squadFormUp', 'key 3')}. Drones take slots behind you.`,
            `Press FORM UP again to cycle the formation (wedge → line → column → ring).`,
            `Select the orange drone with ${K(gp, 'targetNearest', 'R', false)}, then order ATTACK: ${K(gp, 'squadAttack', 'key 1', false)}.`,
            `Order RECALL: ${K(gp, 'squadRecall', 'key 4', false)} (weapons hold, tight escort).`,
          ];
          const k = this.data.step || 0;
          return ['Your 4 uncrewed drones pull 20 g (you: 9 g). You give orders; they fly themselves.',
            ...steps.map((t, i) => `${i < k ? '✓' : i === k ? '▶' : '·'} ${t}`)];
        },
        setup() {
          this.game.deployWing(4);
          this.game.squad.setOrder('defend');
          this.data.step = 0;
        },
        check(p) {
          const g = this.game, sq = g.squad, d = this.data;
          if (!sq) return 0;
          switch (d.step) {
            case 0: if (g.views.map) d.step = 1; break;
            case 1: if (sq.order === 'formUp') { d.step = 2; d.form0 = sq.formation; } break;
            case 2: if (sq.order === 'formUp' && sq.formation !== d.form0) {
              d.step = 3;
              d.target = this._spawnTarget(this._ahead(700, 150, 40), null, 'Wing target');
            } break;
            case 3: if (!d.target.alive) d.step = 4;
              else if (sq.order === 'attack' && sq.focus !== d.target && g.targeting.target === d.target) sq.focus = d.target;
              break;
            case 4: if (sq.order === 'recall') d.step = 5; break;
          }
          return d.step / 5;
        },
      },
      {
        title: 'G-force',
        text: (gp) => [
          'You are human: hard turns at speed press you into your seat (positive G).',
          'Too much for too long and vision greys out, then G-LOC (blackout) for 4 s.',
          'Turn radius r = v²/a: SLOWER speed lets you turn tighter at the same G.',
          `Goal: throttle up and pull hard until the edges grey out, then release and recover.`,
        ],
        check(p) {
          const s = p.pilot.strain;
          if (s > 0.45) this.data.peak = true;
          if (this.data.peak && s < 0.1 && p.pilot.conscious) return 1;
          return this.data.peak ? 0.6 + 0.4 * (1 - s) : s / 0.45 * 0.6;
        },
      },
    ];
  }
}
