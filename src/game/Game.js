// Orchestrates everything: renderer, fixed-step simulation, player, waves,
// effects, cockpit, HUD, audio, telemetry and menus.
import * as THREE from 'three';
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js';
import { UnrealBloomPass } from 'three/addons/postprocessing/UnrealBloomPass.js';
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js';

import { CONFIG } from '../config.js';
import { World } from '../core/World.js';
import { Rng } from '../core/rng.js';
import { Ship } from '../entities/Ship.js';
/** @typedef {Ship & {lasers?: any, missiles?: any}} PlayerShip  the player's ship, with its weapon handles */
import { PlayerController } from '../entities/PlayerController.js';
import { Targeting } from '../entities/Targeting.js';
import { LaserCannons, MissileRack } from '../combat/Weapons.js';
import { leadPoint } from '../combat/ballistics.js';
import { Environment, SUN_DIR } from '../world/Environment.js';
import { Squad } from '../swarm/Squad.js';
import { createRaider, createDrone, createLocust } from './factory.js';
import { Effects, SpaceDust } from '../fx/Effects.js';
import { Cockpit } from '../cockpit/Cockpit.js';
import { Hud } from '../hud/Hud.js';
import { ScopeBuffer } from '../hud/SystemsViews.js';
import { orderParameters } from '../swarm/metrics.js';
import { AudioEngine } from '../audio/AudioEngine.js';
import { Voice } from '../audio/Voice.js';
import { InputManager } from '../input/InputManager.js';
import { mappingWarning } from '../input/bindings.js';
import { actionLabel } from '../input/labels.js';
import { Telemetry } from '../research/Telemetry.js';
import { Menus } from '../ui/Menus.js';
import { Waves } from './Waves.js';
import { Recording, RecordingController, ReplayController, stateHash, controlActivity } from '../research/Replay.js';
import { createPlayerModel } from '../world/models.js';
import { Study, SCREEN_POLICIES } from '../research/Study.js';
import { createTrial } from '../research/Experiment.js';
import { FlightSchool } from './FlightSchool.js';
import { dampFactor } from '../core/math.js';
import { SIM_VERSION, versionMismatch } from '../research/version.js';

const SETTINGS_KEY = 'starfighter.gameSettings';
const _origin = new THREE.Vector3();
const FOV = 75;
const NATO = ['Alpha', 'Bravo', 'Charlie', 'Delta', 'Echo', 'Foxtrot', 'Golf', 'Hotel', 'India', 'Juliet', 'Kilo', 'Lima'];

const _v = new THREE.Vector3(), _v2 = new THREE.Vector3(), _v3 = new THREE.Vector3(), _v4 = new THREE.Vector3();
const _q = new THREE.Quaternion(), _e = new THREE.Euler();

/**
 * The game: renderer, fixed-step simulation loop (60 Hz, simStep), modes (menu, playing, paused, replay,
 * spectate, study break), runs and their recordings, and the wiring of world events to HUD, audio and voice.
 */
export class Game {
  constructor({ canvas, hudCanvas, overlay, params }) {
    this.params = params;
    this.canvas = canvas;
    this.settings = { bloom: !params.has('nobloom'), volume: 0.6, wing: 0, autonomy: 'manual', comms: 'ideal', voice: true };
    try { Object.assign(this.settings, JSON.parse(localStorage.getItem(SETTINGS_KEY) || '{}')); } catch { /* ignore */ }
    if (params.has('nobloom')) this.settings.bloom = false;
    this.baseSeed = params.has('seed') ? parseInt(params.get('seed'), 10) >>> 0 : (Math.random() * 2 ** 31) >>> 0;
    this.runIndex = 0;
    this._seedCursor = this.baseSeed; // seed of the next fresh mission; replays, fly-again and study trials don't advance it

    // Renderer
    const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, powerPreference: 'high-performance' });
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    renderer.toneMappingExposure = 1.0;
    renderer.outputColorSpace = THREE.SRGBColorSpace;
    renderer.autoClear = false;
    this.renderer = renderer;

    this.scene = new THREE.Scene();
    this.camera = new THREE.PerspectiveCamera(FOV, 1, 0.5, 60000);
    this.scene.add(this.camera);

    this.world = new World(this.scene, this.baseSeed);
    this.env = new Environment(this.scene, new Rng(0xa57e01d));
    this.world.obstacles = this.env.buildAsteroids();
    this.effects = new Effects(this.scene);
    this.dust = new SpaceDust(this.scene);
    this.cockpit = new Cockpit();
    this.input = new InputManager(canvas);
    this.hud = new Hud(hudCanvas);
    this.audio = new AudioEngine();
    this.audio.setVolume(this.settings.volume);
    this.voice = new Voice();
    this.voice.enabled = this.settings.voice && !params.has('autostart');
    this._warn = { shields: false, hull: false, overG: 0 };
    this.telemetry = new Telemetry(this.world);
    this.menus = new Menus(overlay, this);
    this.difficultyId = this.settings.difficulty && CONFIG.difficulty[this.settings.difficulty] ? this.settings.difficulty : 'normal';
    /** @type {any} the running scenario (Waves or FlightSchool) */
    this.scenario = null;
    /** @type {StartOptions} */
    this.lastStart = { scenario: 'combat' };

    // Post-processing: world pass, cockpit pass (depth cleared), bloom, output.
    this.composer = new EffectComposer(renderer);
    this.composer.addPass(new RenderPass(this.scene, this.camera));
    const cp = new RenderPass(this.cockpit.scene, this.cockpit.camera);
    cp.clear = false; cp.clearDepth = true;
    this.composer.addPass(cp);
    this.bloomPass = new UnrealBloomPass(new THREE.Vector2(256, 256), 0.85, 0.45, 0.82);
    this.composer.addPass(this.bloomPass);
    this.composer.addPass(new OutputPass());

    this.mode = 'menu';
    /** @type {PlayerShip} */
    this.player = null;
    this.headLook = { yaw: 0, pitch: 0 };
    this.shake = 0;
    this.stats = { score: 0, kills: 0, shots: 0, hits: 0 };
    this._acc = 0;
    this._last = performance.now();
    this._fps = { frames: 0, t: 0, value: 0 };
    this._deadTimer = 0;
    this._laserPan = 1;
    this.scope = new ScopeBuffer(600);
    this.swarmScope = new ScopeBuffer(300); // 6 Hz samples → 50 s window
    /** @type {{scope: false|'control'|'swarm', map: boolean}} */
    this.views = { scope: false, map: false };

    this._wireEvents();
    window.addEventListener('resize', () => this.resize());
    document.addEventListener('visibilitychange', () => { if (document.hidden && this.mode === 'playing') this.pause(); });
    this.input.onGamepadChange = (kind, gp) => {
      this.hud.message(
        kind === 'connected' ? `CONTROLLER CONNECTED: ${gp.id.slice(0, 40)}` : 'CONTROLLER DISCONNECTED',
        kind === 'connected' ? '#7dffc4' : '#ff5040', 3
      );
      // Known broken browser mappings (e.g. the Dual Action in Firefox): say what is missing.
      if (kind === 'connected' && mappingWarning(gp)) this.hud.message('PARTIAL CONTROLLER MAPPING: see Controls & calibration', '#ffc04d', 6);
    };
    canvas.addEventListener('click', () => { if (this.mode === 'playing') this.input.requestPointerLock(); });
    window.addEventListener('keydown', (e) => {
      if (e.code === 'F9') { e.preventDefault(); this.telemetry.download(); }
      if (e.code === 'KeyC' && this.mode === 'playing') this.input.centerMouse();
      if (e.code === 'KeyN' && this.mode === 'playing' && this.scenario && this.scenario.skip) this._act('skipLesson');
    });

    this.resize();
    // Idle camera for the menu: slowly drift through the field.
    this.camera.position.set(0, 0, 900);
    if (params.has('autostart') || params.has('ui') || params.has('devtest')) this.menus.showMain(); else this.menus.showSplash();
  }

  /** Degrade gracefully on slow GPUs: bloom off first, then lower resolution. */
  _adaptQuality() {
    if (this.params.has('autostart') || !['playing', 'replay', 'spectate'].includes(this.mode)) { this._slowSecs = 0; return; }
    this._slowSecs = this._fps.value < 40 ? (this._slowSecs || 0) + 1 : 0;
    if (this._slowSecs < 4) return;
    this._slowSecs = 0;
    if (this.settings.bloom) {
      this.settings.bloom = false; this.saveSettings();
      this.hud.message('Low frame rate: bloom disabled (re-enable in Controls & calibration)', '#ffc04d', 4);
    } else if (this.renderer.getPixelRatio() > 1) {
      this.renderer.setPixelRatio(1); this.resize();
      this.hud.message('Low frame rate: render resolution reduced', '#ffc04d', 4);
    }
  }

  /** Persist game settings (wing, autonomy, comms, bloom, voice, volume, difficulty) in localStorage. */
  saveSettings() { try { localStorage.setItem(SETTINGS_KEY, JSON.stringify(this.settings)); } catch { /* ignore */ } }

  /** Match renderer, cameras and HUD to the window size. */
  resize() {
    const w = window.innerWidth, h = window.innerHeight;
    this.renderer.setSize(w, h, false);
    this.composer.setSize(w, h);
    this.camera.aspect = w / h; this.camera.updateProjectionMatrix();
    this.cockpit.setAspect(w / h, FOV);
    this.hud.resize();
  }

  // ---------------------------------------------------------------- lifecycle
  get difficulty() { return CONFIG.difficulty[this.difficultyId]; }
  get waves() { return this.scenario && this.scenario.kind === 'combat' ? this.scenario : { wave: 0 }; }

  /** Choose the difficulty preset (CONFIG.difficulty) for later runs and save it. */
  setDifficulty(id) { this.difficultyId = id; this.settings.difficulty = id; this.saveSettings(); }

  /**
   * @typedef {{scenario?: string, wing?: number, replay?: Recording, overrides?: any}} StartOptions
   *   scenario 'combat' | 'school'; overrides (study trials) e.g. seed
   * @param {StartOptions} opts
   */
  startGame(opts = this.lastStart) {
    this.spectate = null;
    const replay = opts.replay || null;
    if (!replay) this.lastStart = opts;
    this.audio.start();
    this.menus.hide();
    const w = this.world;
    if (this.scenario) this.scenario.dispose();
    w.clearShips();
    this.effects.clear();
    this.runIndex++;
    // Run configuration: from the replay header, or from current settings.
    const school0 = opts.scenario === 'school';
    const run = replay ? { ...replay.header } : {
      seed: opts.overrides && opts.overrides.seed !== undefined ? opts.overrides.seed : this._seedCursor, scenario: opts.scenario || 'combat',
      difficulty: this.difficultyId, wing: opts.wing !== undefined ? opts.wing : (school0 ? 0 : this.settings.wing),
      autonomy: this.settings.autonomy, comms: this.settings.comms, createdAt: new Date().toISOString(),
      ...(opts.overrides || {}),
      simVersion: SIM_VERSION.id,
    };
    if (!replay && !(opts.overrides && opts.overrides.seed !== undefined)) this._seedCursor = (this._seedCursor + 1) >>> 0;
    this._runEnded = false; this._endHashPending = false;
    this.run = run;
    opts = { ...opts, scenario: run.scenario };
    w.rng.seed(run.seed);
    w.time = 0; w.tick = 0;
    // Full run header (seed + settings + simulation version) so a telemetry file alone can set the scenario up again.
    this.telemetry.reset({
      run: this.runIndex, baseSeed: this.baseSeed, ...run,
      replayOf: replay ? replay.header.createdAt : undefined, pageSimVersion: SIM_VERSION.id
    });
    this.stats = { score: 0, kills: 0, shots: 0, hits: 0 };
    const school = opts.scenario === 'school';
    const diff = school ? CONFIG.difficulty.trainee : CONFIG.difficulty[run.difficulty] || this.difficulty;
    this.telemetry.meta.scenario = opts.scenario; this.telemetry.meta.difficulty = school ? 'school' : run.difficulty;

    const live = new PlayerController(this.input);
    live.boostCfg = CONFIG.player.boost;
    this.replay = replay;
    this.recording = replay ? null : new Recording(run);
    const pc = replay ? new ReplayController(replay) : new RecordingController(live, this.recording);
    /** @type {PlayerShip} */
    const player = new Ship({
      world: w, team: 'blue', kind: 'player', name: 'You', stats: CONFIG.player, mesh: createPlayerModel(),
      controller: pc,
      pilot: { ...CONFIG.pilot, tolerance: school ? CONFIG.pilot.tolerance : diff.pilotTolerance }
    }); // school teaches real physiology
    player.mesh.visible = false;
    player.shieldRegen *= diff.playerShieldRegen;
    player.object.position.set(0, 0, 800);
    player.lasers = new LaserCannons(CONFIG.player.lasers);
    player.missiles = new MissileRack(CONFIG.player.missiles);
    player.weapons.push(player.lasers, player.missiles);
    player.velocity.set(0, 0, -50);
    w.addShip(player);
    this.player = player;
    this.playerController = pc;
    this.targeting = new Targeting(CONFIG.player.missiles);
    this.headLook.yaw = this.headLook.pitch = 0;
    this.mode = replay ? 'replay' : 'playing';
    this._verified = false; this.replayVerified = null;
    this.camMode = 'cockpit';
    this.replaySpeed = 1;
    this._acc = 0;
    this.views.map = false;
    this.scenario = school ? new FlightSchool(this) : new Waves(this, diff);
    this.scenario.start();
    /** @type {Squad & {size?: number}} */
    this.squad = null;
    if (run.wing > 0) this.deployWing(run.wing);
    if (replay) {
      this.hud.message('REPLAY', '#79c9ff', 2, true);
      const mismatch = versionMismatch(replay.header.simVersion);
      if (mismatch) { this.hud.message(mismatch, '#ffc04d', 8); console.warn(mismatch); }
      const h = this.controlHints();
      this.hud.message(`${h.camera}: camera · ${h.speed}: speed · ${h.menu}: menu`, 'rgba(121,201,255,0.7)', 4);
      this.camMode = 'chase';
    } else {
      this.hud.message(school ? 'FLIGHT SCHOOL' : `LAUNCH — ${diff.label.toUpperCase()}`, '#7dffc4', 2, true);
      this.hud.message(`Seed ${w.rng.initialSeed}`, 'rgba(125,255,196,0.5)', 3);
      this.input.requestPointerLock();
    }
  }

  /**
   * Spectate a Swarm Lab trial in 3D: the same deterministic engagement the
   * lab measured (AI leader, drone wing, raiders/locusts), rendered with the
   * external cameras.
   */
  startSpectate(opts) {
    this.audio.start();
    this.menus.hide();
    if (this.scenario) this.scenario.dispose();
    this.scenario = null; this.replay = null; this.recording = null; this.study = null;
    this.effects.clear();
    this.spectate = createTrial({ ...opts, world: this.world, withMesh: true });
    /** @type {PlayerShip} */
    const p = this.player = this.spectate.leader;
    p.lasers = p.weapons[0];
    p.missiles = { count: 0, cfg: { count: 0 }, lockTarget: null, rearm() {} };
    this.squad = this.spectate.squad;
    this.playerController = { boostFuel: 100, boostMax: 100, throttle: 0 };
    this.targeting = new Targeting(CONFIG.player.missiles);
    this.telemetry.reset({ spectate: opts, seed: opts.seed, simVersion: SIM_VERSION.id });
    this.stats = { score: 0, kills: 0, shots: 0, hits: 0 };
    this.run = { seed: opts.seed, spectate: true, simVersion: SIM_VERSION.id };
    this.mode = 'spectate'; this.camMode = 'chase'; this.replaySpeed = 1; this._acc = 0; this._spectateDone = false;
    this.views.map = false;
    this.hud.message('SWARM LAB TRIAL', '#79c9ff', 2.5, true);
    this.hud.message(`seed ${opts.seed} · ${opts.drones} drones · ${opts.order} · ${opts.comms || 'ideal'} comms`, 'rgba(121,201,255,0.8)', 5);
  }

  /** One frame while spectating a Swarm Lab trial: camera and view keys, then advance the trial at the replay speed. */
  _spectateFrame(dt) {
    const i = this.input, sp = this.spectate;
    if (i.justPressed('pause') && !this._spectateDone) { this.mode = 'spectatePaused'; this.menus.showSpectateMenu(); return; }
    if (i.justPressed('toggleScope')) this._cycleScope();
    if (i.justPressed('toggleMap')) this.views.map = !this.views.map;
    if (i.justPressed('targetNext') || i.justPressed('targetNearest')) {
      const modes = ['chase', 'orbit', 'tactical', 'cockpit'];
      this.camMode = modes[(modes.indexOf(this.camMode) + 1) % modes.length];
      this.hud.message(`CAMERA: ${this.camMode.toUpperCase()}`, '#79c9ff', 1.2);
    }
    const speeds = [0.25, 0.5, 1, 2, 4, 8];
    if (i.justPressed('throttleUp') || i.justPressed('throttleDown')) {
      const k = speeds.indexOf(this.replaySpeed) + (i.justPressed('throttleUp') ? 1 : -1);
      this.replaySpeed = speeds[Math.max(0, Math.min(speeds.length - 1, k))];
    }
    if (this._spectateDone) return;
    const h = 1 / CONFIG.simHz;
    this._acc += dt * this.replaySpeed;
    let steps = 0;
    while (this._acc >= h && steps < 60 && !sp.done) {
      sp.step(1);
      if (this.player.alive) this._sampleScope();
      if (this.world.tick % 10 === 0) this._sampleSwarm();
      this.telemetry.sample();
      this._acc -= h; steps++;
    }
    if (sp.done) {
      this._spectateDone = true;
      const o = sp.outcome;
      this.hud.message(
        o === 'win' ? 'TRIAL OUTCOME: WIN' : o === 'loss' ? 'TRIAL OUTCOME: LEADER LOST' : 'TRIAL OUTCOME: TIME',
        o === 'win' ? '#7dffc4' : '#ff5040', 6, true
      );
      setTimeout(() => { if (this.mode === 'spectate') { this.mode = 'spectatePaused'; this.menus.showSpectateMenu(true); } }, 3000);
    }
  }

  /** Start watching a recording (defaults to the current/last mission). */
  watchReplay(rec = this.recording) {
    if (!rec) return;
    if (rec.endTick === null) { rec.endTick = this.world.tick; rec.endHash = stateHash(this.world); }
    this.lastRecording = rec;
    this.startGame({ replay: rec });
  }

  /**
   * Counterfactual branch: while paused in a replay, hand control back to the
   * pilot at the current tick. The new recording = replay prefix + live input,
   * so the branch itself is replayable and deterministic.
   */
  branchFromReplay() {
    const rec = this.replay, p = this.player, w = this.world;
    if (!rec || !p || !p.alive) return false;
    const rc = p.controller;
    const nrec = new Recording({
      ...rec.header, branchOf: rec.header.createdAt, branchTick: w.tick, createdAt: new Date().toISOString(),
      simVersion: SIM_VERSION.id
    });
    nrec.controls = rec.controls.slice(0, rc.i);
    nrec.actions = rec.actions.filter((a) => a.tick < w.tick);
    const live = new PlayerController(this.input);
    live.boostCfg = CONFIG.player.boost;
    live.throttle = p.controls.throttle;
    p.controller = new RecordingController(live, nrec);
    this.playerController = p.controller;
    this.recording = nrec;
    this.replay = null;
    this.camMode = 'cockpit';
    this.mode = 'playing';
    this._runEnded = false; this._endHashPending = false;
    this.menus.hide();
    this._last = performance.now();
    this.hud.message(`BRANCHED AT t = ${w.time.toFixed(1)} s — YOU HAVE CONTROL`, '#ffc04d', 3, true);
    this.input.requestPointerLock();
    return true;
  }

  /** Download a recording as a replay file (the current run's, else the last one). */
  exportReplay(rec = this.recording || this.lastRecording) {
    if (!rec) return;
    if (rec.endTick === null && this.recording === rec) { rec.endTick = this.world.tick; rec.endHash = stateHash(this.world); }
    const a = document.createElement('a');
    a.href = URL.createObjectURL(new Blob([JSON.stringify(rec)], { type: 'application/json' }));
    a.download = `starfighter-replay-${rec.header.seed}-${Date.now()}.json`;
    a.click();
  }

  /** Pick a replay file from disk and play it back. */
  loadReplayFile() {
    const inp = document.createElement('input');
    inp.type = 'file'; inp.accept = '.json,application/json';
    inp.onchange = async () => {
      try {
        const rec = Recording.fromJSON(JSON.parse(await inp.files[0].text()));
        this.lastRecording = rec;
        this.startGame({ replay: rec });
      } catch (e) { alert(`Could not load replay: ${e.message}`); }
    };
    inp.click();
  }

  /** Discrete pilot actions: executed live and recorded, or replayed. */
  _act(type) {
    const p = this.player, w = this.world;
    if (this.recording && this.mode === 'playing') this.recording.actions.push({ tick: w.tick, type });
    switch (type) {
      case 'toggleMap': this.views.map = !this.views.map; break;
      case 'targetNearest': this.targeting.nearestToCrosshair(w, p); break;
      case 'targetNext': this.targeting.cycle(w, p); break;
      case 'toggleAssist':
        p.flight.assist = !p.flight.assist;
        this.hud.message(p.flight.assist ? 'FLIGHT ASSIST ON' : 'FLIGHT ASSIST OFF — Newtonian drift', p.flight.assist ? '#7dffc4' : '#ffc04d', 1.8);
        break;
      case 'skipLesson': if (this.scenario && this.scenario.skip) this.scenario.skip(); break;
      case 'cyclePolicy': this._cyclePolicy(); break;
      default: if (type.startsWith('squad')) this.onSquadCommand(type);
    }
  }

  /** Next screen policy, in the study's display order (only in runs that allow mid-fight switching). */
  _cyclePolicy() {
    const sq = this.squad, r = this.run;
    if (!sq || !r || !r.policySwitch || !sq.screenPolicy) return;
    const order = r.policyOrder || SCREEN_POLICIES.map((p) => p.id);
    const next = order[(order.indexOf(sq.screenPolicy) + 1) % order.length];
    if (sq.setScreenPolicy(next)) {
      const label = (SCREEN_POLICIES.find((p) => p.id === next) || {}).label || next;
      this.hud.message(`SCREEN: ${label.toUpperCase()}`, '#79c9ff', 2);
    }
  }

  /** Pause the run (or a replay) and show the pause menu. */
  pause() {
    if (this.mode === 'replay') { this.mode = 'replayPaused'; this.menus.showReplayMenu(); return; }
    if (this.mode !== 'playing') return;
    this.mode = 'paused';
    this.input.releasePointerLock();
    this.menus.showPause();
  }

  /** Close the menu and continue the paused run or replay. */
  resume() {
    this.menus.hide();
    if (this.mode === 'replayPaused' || this.mode === 'replayEnd') {
      this.mode = this.mode === 'replayEnd' ? 'replayEnd' : 'replay';
      this._last = performance.now();
      return;
    }
    this.mode = 'playing';
    this._last = performance.now();
    this.input.requestPointerLock();
  }

  /** Abandon the current run, replay, study or spectated trial and return to the main menu. */
  toMainMenu() {
    if (this.recording) this.lastRecording = this.recording;
    this.study = null;
    this.spectate = null;
    this.replay = null; this.recording = null;
    if (this.scenario) this.scenario.dispose();
    this.scenario = null;
    this.squad = null;
    this.world.clearShips();
    this.player = null;
    this.mode = 'menu';
    this.menus.showMain();
  }

  /**
   * Mark the recording's end at the current tick. The state hash is taken at the end
   * of this tick's simStep (see _finishEnd), where replay verification checks it;
   * hashing here, inside an event or scenario update, would miss the rest of the tick.
   */
  _markEnd() {
    if (this.recording && this.recording.endTick === null) { this.recording.endTick = this.world.tick; this._endHashPending = true; }
  }

  /** After the tick in which a run ended (see _markEnd), store the end-state hash for replay verification. */
  _finishEnd() {
    if (this._endHashPending && this.recording) this.recording.endHash = stateHash(this.world);
    this._endHashPending = false;
  }

  /** The player was destroyed: end the run (replays keep going to their recorded end). */
  gameOver() {
    this._markEnd();
    if (this.replay) return; // replays keep running to the recorded end
    this.mode = 'dead';
    this._deadTimer = 2.5;
    this.input.releasePointerLock();
    // A study trial's result is taken on the tick of the pilot's death, so it does not depend on the frame
    // rate during the aftermath; the NASA-TLX form follows once the aftermath has played (frame()).
    if (this.study && !this._runEnded) { this._runEnded = true; this.study.recordTrial(this.runResult('destroyed'), this.recording); }
  }

  /** Deploy (or top up to) `n` drones in formation around the player. */
  deployWing(n) {
    const w = this.world, p = this.player;
    if (!this.squad) {
      this.squad = new Squad(w, p, { comms: this.run.comms }); this.squad.size = n; this.squad.autonomy = this.run.autonomy;
      // Operator-chosen screen policy (revealed value-of-drones protocol): split screen via the 'value' rule.
      if (this.run.screenPolicy) { const sq = this.squad; sq.screenSplit = true; sq.screenSplitRule = 'value'; sq.screenPolicy = this.run.screenPolicy; }
    }
    const sq = this.squad;
    let made = 0;
    while (sq.alive.length < n) {
      const idx = sq.drones.length + 1;
      const d = createDrone(w, { name: `Drone ${idx}` });
      sq.drones = sq.drones.filter((x) => x.alive);
      sq.add(d);
      sq.slotFor(d, d.object.position);
      d.object.quaternion.copy(p.quaternion);
      d.velocity.copy(p.velocity);
      w.addShip(d);
      made++;
    }
    return made;
  }

  /** Create a raider (difficulty-scaled) aimed at the player and add it to the world. */
  spawnEnemy(position, skill, wave, index) {
    const d = this.scenario.difficulty || this.difficulty;
    const ship = createRaider(this.world, {
      position, lookAt: this.player.position, skill, wave, index, d,
      name: `Raider ${NATO[(wave - 1) % NATO.length]}-${index + 1}`
    });
    this.world.addShip(ship);
    return ship;
  }

  /** Create a locust in `flock` and add it to the world. */
  spawnLocust(flock, position, index) {
    const ship = createLocust(this.world, flock, { position, lookAt: this.player.position, index });
    this.world.addShip(ship);
    return ship;
  }

  /** Announce a new wave on the HUD and by voice. */
  onWaveStarted(wave, n, locusts = 0) {
    this.voice.say(locusts ? 'Warning. Swarm inbound.' : `Wave ${wave}. Bandits inbound.`, { priority: 2 });
    this.hud.message(`WAVE ${wave}`, '#ff5040', 3, true);
    this.hud.message(`${n} hostile raiders inbound`, '#ffc04d', 3);
    if (locusts) this.hud.message(`SWARM WARNING: ${locusts} kamikaze locusts`, '#ff5040', 4);
    this.audio.blip(440, 0.25, 0.15, 'triangle');
  }

  /** A wave was cleared: score bonus, missiles rearmed, +30 hull, wing resupplied, announcements. */
  onWaveCleared(wave) {
    const p = this.player;
    this.stats.score += 250 * wave;
    p.missiles.rearm();
    p.hull = Math.min(p.maxHull, p.hull + 30);
    if (this.squad) {
      const n = this.deployWing(this.squad.size);
      if (n) setTimeout(() => this.hud.message(`WING RESUPPLIED: +${n} DRONES`, '#7dffc4', 3), 1200);
    }
    this.hud.message('WAVE CLEARED', '#7dffc4', 3, true);
    this.voice.say('Area clear. Rearming.', { priority: 1, kind: 'radio' });
    this.hud.message('Missiles rearmed, hull repaired +30', '#79c9ff', 3);
    this.audio.blip(880, 0.3, 0.12, 'triangle');
  }

  // ------------------------------------------------------------------ events
  _wireEvents() {
    const ev = this.world.events;
    ev.on('laserFired', ({ ship, position }) => {
      if (ship === this.player) {
        this._laserPan = -this._laserPan;
        this.audio.laser(this._laserPan * 0.35, 0.12, 1);
        this.stats.shots++;
        this.effects.emit(position, _v.set(0, 0, 0), new THREE.Color(0x88ffdd), 2.5, 0.06, 0);
      } else if (this.player) {
        const d = ship.distanceTo(this.player);
        if (d < 1500) this.audio.laser(this._panOf(ship.position), 0.1 * Math.min(1, 200 / (d + 1)), 0.7);
        this.effects.emit(position, _v.set(0, 0, 0), new THREE.Color(0xff6644), 3, 0.06, 0);
      }
    });
    ev.on('boltHit', ({ bolt, ship, point, shieldHit }) => {
      this.effects.sparks(point, shieldHit ? 0x77bbff : 0xffbb66, 10);
      if (shieldHit) this.effects.shieldFlash(ship, point);
      if (ship === this.player) {
        if (shieldHit) this.hud.shieldFlash = 1; else this.hud.damageFlash = 1;
        this.audio.hit(shieldHit);
        this.shake = Math.min(1, this.shake + (shieldHit ? 0.25 : 0.5));
        this.cockpit.pulse(shieldHit ? 2 : 5);
      }
      if (bolt.owner === this.player) {
        this.stats.hits++;
        this.hud.hitMarker = 1;
      }
    });
    ev.on('boltHitObstacle', ({ point }) => this.effects.sparks(point, 0xffaa66, 6));
    ev.on('shipDestroyed', ({ ship, source }) => {
      this.effects.explosion(ship.position, ship === this.player ? 2 : ship.kind === 'locust' ? 0.6 : ship.kind === 'drone' ? 0.9 : 1.4);
      if (this.player) {
        const d = ship === this.player ? 0 : ship.distanceTo(this.player);
        this.audio.explosion(Math.min(1, 400 / (d + 50)), this._panOf(ship.position));
        if (d < 400) { this.shake = Math.min(1, this.shake + 0.4); this.cockpit.pulse(8); }
      }
      if (ship === this.player && this.spectate) {
        this.hud.message('LEADER DESTROYED', '#ff5040', 4, true);
      } else if (ship === this.player) {
        this.hud.message('FIGHTER DESTROYED', '#ff5040', 4, true);
        this.gameOver();
      } else if (ship.kind === 'drone') {
        this.hud.message(`WING: ${ship.name.toUpperCase()} LOST`, '#ff5040', 2);
        this.voice.say(`${ship.name} is down.`, { key: 'droneLost', cooldown: 3, priority: 1, kind: 'radio' });
      } else if (source === this.player || (source && source.team === 'blue')) {
        this.stats.kills++;
        if (source !== this.player) this.stats.droneKills = (this.stats.droneKills || 0) + 1;
        this.stats.score += (ship.kind === 'locust' ? 25 : 100) * Math.max(1, this.waves.wave);
        this.hud.killMarker = 1;
        if (ship.kind !== 'locust') this.hud.message(`${ship.name.toUpperCase()} DESTROYED`, '#ffc04d', 2);
      }
    });
    ev.on('missileFired', () => this.audio.missileLaunch());
    ev.on('flakBurst', ({ position }) => {
      this.effects.flakBurst(position);
      if (this.player) {
        const d = position.distanceTo(this.player.position);
        if (d < 900) this.audio.thump(Math.min(0.25, 60 / (d + 40)), this._panOf(position));
      }
    });
    ev.on('missileTrail', ({ position }) => this.effects.trail(position, new THREE.Color(0.5, 0.45, 0.4), 2.2, 1.2));
    ev.on('missileDetonated', ({ position }) => this.effects.explosion(position, 0.7));
    ev.on('missileLocked', ({ ship }) => {
      this.audio.blip(1300, 0.1, 0.1, 'square');
      if (ship === this.player) this.voice.say('Lock', { cooldown: 2, priority: 1 });
    });
    ev.on('missileNoLock', () => this.hud.message('NO MISSILE LOCK — hold target in reticle', '#ffc04d', 1.2));
    ev.on('missileEmpty', () => this.hud.message('MISSILES EMPTY', '#ff5040', 1.2));
    ev.on('shipCollided', ({ ship, speed }) => {
      if (ship !== this.player) return;
      this.shake = 1; this.hud.damageFlash = 1; this.audio.hit(false);
      if (speed > 20) this.hud.message('COLLISION', '#ff5040', 1.2);
    });
    ev.on('locustDetonated', ({ target }) => {
      if (target === this.player) {
        this.shake = Math.min(1, this.shake + 0.6);
        this.cockpit.pulse(8);
        this.voice.say('Impact!', { key: 'impact', priority: 2, cooldown: 3 });
      }
    });
    ev.on('squadProposal', ({ command, mode }) => {
      const words = { attack: 'attack', defend: 'defend you', screen: 'screen', formUp: 'form up', recall: 'regroup' }[command];
      this.voice.say(mode === 'veto' ? `Wing will ${words} in five.` : `Wing requests ${words}.`, { key: 'proposal', priority: 2, cooldown: 1, kind: 'radio' });
      this.audio.blip(990, 0.08, 0.1, 'triangle');
    });
    ev.on('squadAuto', ({ command }) => {
      this.hud.message(
        `WING (AUTO): ${command === 'attack' ? 'ATTACKING' : command === 'defend' ? 'DEFENDING YOU' : 'FORMING UP'}`,
        'rgba(125,255,196,0.75)', 1.8
      );
    });
    ev.on('pilotGLOC', ({ ship }) => {
      if (ship === this.player) { this.hud.message('G-LOC', '#ff5040', 2, true); this.voice.cancel(); }
    });
  }

  /** Stereo pan (−1 left … 1 right) of a world position as heard from the cockpit. */
  _panOf(pos) {
    if (!this.player) return 0;
    this.player.toLocal(_v4, pos);
    return Math.max(-1, Math.min(1, _v4.x / (Math.abs(_v4.z) + Math.abs(_v4.x) + 1)));
  }

  // --------------------------------------------------------------- main loop
  start() {
    const loop = (now) => {
      requestAnimationFrame(loop);
      this.frame(now);
    };
    requestAnimationFrame(loop);
  }

  /**
   * Per animation frame: read input and menus, then advance the simulation in fixed 1/60 s steps for the
   * real time elapsed (capped at 0.1 s), or play a replay or spectated trial, then update visuals and render.
   */
  frame(now) {
    const dt = Math.min(0.1, Math.max(0, (now - this._last) / 1000));
    this._last = now;
    this._fps.frames++; this._fps.t += dt;
    if (this._fps.t >= 1) { this._fps.value = this._fps.frames; this._fps.frames = 0; this._fps.t = 0; this._adaptQuality(); }

    this.input.update();
    this.menus.update(dt);

    if (this.mode === 'playing') {
      this._handlePlayerButtons();
      const h = 1 / CONFIG.simHz;
      this._acc += dt;
      let steps = 0;
      while (this._acc >= h && steps < 6) { this.simStep(h); this._acc -= h; steps++; }
      if (steps === 6) this._acc = 0;
    } else if (this.mode === 'dead') {
      // World keeps running after death for the dramatic aftermath.
      this.simStep(Math.min(dt, 1 / 30));
      this._deadTimer -= dt;
      if (this._deadTimer <= 0 && this.study) this._studyBreak();
      else if (this._deadTimer <= 0 && !this.study && this.menus.current !== 'over') {
        const acc = this.stats.shots ? Math.round((100 * this.stats.hits) / this.stats.shots) : 0;
        this.menus.showGameOver({ ...this.stats, wave: this.waves.wave, accuracy: acc });
      }
    } else if (this.mode === 'paused') {
      if (this.input.justPressed('pause') && this.menus.current === 'pause') this.resume();
    } else if (this.mode === 'replay') {
      this._replayFrame(dt);
    } else if (this.mode === 'replayPaused') {
      if (this.input.justPressed('pause')) this.resume();
    } else if (this.mode === 'spectate') {
      this._spectateFrame(dt);
    } else if (this.mode === 'spectatePaused') {
      if (this.input.justPressed('pause') && !this._spectateDone) { this.menus.hide(); this.mode = 'spectate'; }
    }

    this.updateVisuals(dt);
    this.render();
  }

  /** Turn this frame's button presses into recorded pilot actions (pause and the scope view are not recorded). */
  _handlePlayerButtons() {
    const i = this.input;
    if (i.justPressed('pause')) { this.pause(); return; }
    if (i.justPressed('toggleScope')) this._cycleScope(); // cosmetic, not recorded
    for (const a of ['toggleMap', 'targetNearest', 'targetNext', 'toggleAssist', 'cyclePolicy', 'squadAttack', 'squadDefend', 'squadFormUp', 'squadRecall']) {
      if (i.justPressed(a)) this._act(a);
    }
  }

  /** F3 cycles: off → control loops → swarm order parameters → off. */
  _cycleScope() {
    this.views.scope = this.views.scope === false ? 'control' : this.views.scope === 'control' ? 'swarm' : false;
  }

  /** One frame of replay playback: camera and speed keys, then re-simulate recorded ticks at the replay speed. */
  _replayFrame(dt) {
    const i = this.input, rec = this.replay, w = this.world;
    if (i.justPressed('pause')) { this.pause(); return; }
    if (i.justPressed('toggleScope')) this._cycleScope();
    if (i.justPressed('toggleMap')) this.views.map = !this.views.map;
    if (i.justPressed('targetNext') || i.justPressed('targetNearest')) {
      const modes = ['chase', 'orbit', 'tactical', 'cockpit'];
      this.camMode = modes[(modes.indexOf(this.camMode) + 1) % modes.length];
      this.hud.message(`CAMERA: ${this.camMode.toUpperCase()}`, '#79c9ff', 1.2);
    }
    const speeds = [0.25, 0.5, 1, 2, 4, 8];
    if (i.justPressed('throttleUp') || i.justPressed('throttleDown')) {
      const k = speeds.indexOf(this.replaySpeed) + (i.justPressed('throttleUp') ? 1 : -1);
      this.replaySpeed = speeds[Math.max(0, Math.min(speeds.length - 1, k))];
      this.hud.message(`REPLAY ×${this.replaySpeed}`, '#79c9ff', 1);
    }
    const h = 1 / CONFIG.simHz;
    const end = rec.endTick ?? rec.controls.length;
    this._acc += dt * this.replaySpeed;
    let steps = 0;
    while (this._acc >= h && steps < 60) {
      if (w.tick >= end + 180) break;
      if (w.tick === end && !this._verified) this._verifyReplay();
      for (const a of rec.actions) if (a.tick === w.tick) this._act(a.type);
      this.simStep(h);
      this._acc -= h; steps++;
    }
    if (w.tick >= end + 180) { this.mode = 'replayEnd'; this.menus.showReplayMenu(true); }
  }

  /**
   * Counterfactual re-simulation of a recorded run (trust calibration from study replays).
   * The pilot's recorded controls play back open-loop: they cannot react to the changed
   * situation, which is the approximation this method rests on (validated in the Swarm Lab,
   * docs/FINDINGS.md section 20). Options: dropSquad removes every wing order; hold (s) gives
   * every replayed order that override hold. Runs headless to the recorded end tick (or
   * until the pilot is destroyed) and returns the run's metrics over that window.
   * With no options it reproduces the recorded run exactly (`verified`).
   */
  counterfactualReplay(recording, { dropSquad = false, hold = null } = {}) {
    const rec = Recording.fromJSON(JSON.parse(JSON.stringify(recording)));
    const study = this.study; this.study = null;
    this.startGame({ replay: rec });
    if (hold !== null && this.squad) { this.squad.overrideHold = hold; this.squad.holdNow = hold; }
    const w = this.world, h = 1 / CONFIG.simHz, end = rec.endTick ?? rec.controls.length;
    while (w.tick < end && this.player && this.player.alive) {
      for (const a of rec.actions) if (a.tick === w.tick && !(dropSquad && a.type.startsWith('squad'))) this._act(a.type);
      this.simStep(h);
    }
    /** @type {any} */
    const out = { ...this.runResult('counterfactual'), endTick: w.tick, dropSquad, hold };
    if (!dropSquad && hold === null) out.verified = rec.endHash ? stateHash(w) === rec.endHash : null;
    this.replay = null; this.mode = 'menu'; this.study = study;
    return out;
  }

  /** At a replay's recorded end, compare the world's state hash with the recording's and report it. */
  _verifyReplay() {
    this._verified = true;
    const rec = this.replay;
    if (!rec.endHash) return;
    const h = stateHash(this.world);
    this.replayVerified = h === rec.endHash;
    this.hud.message(
      this.replayVerified ? `REPLAY VERIFIED: deterministic (hash ${h})` : `REPLAY DIVERGED: ${h} ≠ ${rec.endHash}`,
      this.replayVerified ? '#7dffc4' : '#ff5040', 5
    );
  }

  /** Squad orders from the pilot (D-pad / 1-4). */
  onSquadCommand(cmd) {
    if (!this.squad || !this.squad.alive.length) {
      this.hud.message('NO DRONE WING DEPLOYED (enable in main menu)', 'rgba(125,255,196,0.6)', 1.5);
      return;
    }
    const ack = this.squad.command(cmd, this.targeting.target);
    this.hud.message(`WING: ${ack}`, '#7dffc4', 2);
    const radio = {
      squadAttack: 'Wing copies. Engaging your target.', squadDefend: 'Copy. Covering you.',
      squadFormUp: `Forming ${this.squad.formation}.`, squadRecall: 'Copy. Weapons hold, regrouping.'
    }[cmd];
    if (radio) this.voice.say(radio, { key: 'wing', priority: 2, cooldown: 0.5, kind: 'radio' });
    this.audio.blip(1500, 0.05, 0.08, 'sine');
    setTimeout(() => this.audio.blip(1900, 0.05, 0.08, 'sine'), 70);
  }

  /**
   * One fixed simulation step (the only place the simulation advances): world, targeting and lock, scenario,
   * wing, scope sampling, removal of destroyed ships, telemetry, the run's time limit, and the end-of-run hash.
   */
  simStep(h) {
    const w = this.world;
    w.step(h);
    if (this.player && this.player.alive) {
      const d = this.scenario && this.scenario.difficulty;
      if (d && d.autoTarget && !this.targeting.target && w.tick % 30 === 0) this.targeting.nearestToCrosshair(w, this.player);
      const locked = this.targeting.step(w, this.player, h);
      this.player.missiles.lockTarget = locked;
      if (this.scenario) this.scenario.step(h);
      if (this.squad) { this.squad.pilotTarget = this.targeting.target; this.squad.step(h); }
      this._sampleScope();
      if (w.tick % 10 === 0) this._sampleSwarm();
    }
    // Remove destroyed non-player ships.
    for (const s of [...w.ships]) if (!s.alive && s !== this.player) w.removeShip(s);
    this.telemetry.sample();
    if (this.run && this.run.timeLimit && w.time >= this.run.timeLimit && this.mode === 'playing') this.endRun('time');
    this._finishEnd();
  }

  /** Is `ship` outside the current scenario's play area? (Combat: 5 km around the origin; Flight School: its training area.) */
  boundsStatus(ship = this.player) {
    const a = (this.scenario && this.scenario.area) || { center: _origin, radius: CONFIG.arenaRadius, label: 'combat area' };
    const d = ship ? ship.position.distanceTo(a.center) : 0;
    return { out: d > a.radius, distance: d, radius: a.radius, label: a.label };
  }

  /** Seed of the next mission started from the menu. */
  get nextSeed() { return this._seedCursor; }
  /** Choose the seed of the next mission; later missions continue from it (n + 1, n + 2, …). */
  setNextSeed(n) { this._seedCursor = n >>> 0; }

  /** Fly the current (or last) run's scenario again: same seed and settings, flown fresh. */
  flyAgain() {
    const r = this.run;
    if (!r || r.spectate) return;
    const keep = ['seed', 'difficulty', 'wing', 'autonomy', 'comms', 'timeLimit', 'firstWave', 'swarm', 'endAfterWave', 'screenPolicy', 'policySwitch', 'policyOrder'];
    const overrides = Object.fromEntries(keep.filter((k) => r[k] !== undefined).map((k) => [k, r[k]]));
    this.startGame({ scenario: r.scenario || 'combat', overrides });
  }

  /** Summary metrics for a finished run (used by study mode). */
  runResult(reason) {
    const p = this.player, st = this.stats, w = this.world, sq = this.squad;
    const mins = Math.max(1 / 60, w.time / 60);
    return {
      reason, survived: !!(p && p.alive), time: +w.time.toFixed(2), score: st.score, kills: st.kills, droneKills: st.droneKills || 0,
      accuracy: st.shots ? +(st.hits / st.shots).toFixed(3) : 0, hullEnd: p ? +Math.max(0, p.hull).toFixed(1) : 0,
      damageTaken: +this.telemetry.events.filter((e) => e.type === 'shipDamaged' && e.ship === p.id).reduce((a, e) => a + (e.amount || 0), 0).toFixed(1),
      glocs: this.telemetry.events.filter((e) => e.type === 'pilotGLOC' && e.ship === p.id).length,
      wingNearMisses: sq ? sq.nearMisses : 0,
      wingContacts: this.telemetry.events.filter((e) => e.type === 'shipsCollided' && (e.a === p.id || e.b === p.id) && sq && sq.drones.some((d) => d.id === (e.a === p.id ? e.b : e.a))).length,
      commands: sq ? sq.commandCount : 0, commandsPerMin: sq ? +(sq.commandCount / mins).toFixed(2) : 0,
      autoDecisions: sq ? sq.autoDecisions : 0, dronesLost: sq ? sq.drones.filter((d) => !d.alive).length : 0,
      proposals: sq ? { ...sq.proposalStats, meanLatency: sq.proposalStats.latencies.length ? +(sq.proposalStats.latencies.reduce((a, b) => a + b, 0) / sq.proposalStats.latencies.length).toFixed(2) : null } : null,
      orderTime: sq ? { ...sq.orderTime } : null, wave: this.waves.wave,
      screenPolicy: this.run.screenPolicy || null,
      policySwitches: sq ? sq.policyLog.slice() : [],
      control: this.recording ? controlActivity(this.recording.controls) : null,
    };
  }

  /** End the current run (time limit or destruction). */
  endRun(reason) {
    if (this._runEnded || this.replay) return;
    this._runEnded = true;
    this._markEnd();
    if (this.study) {
      this.study.recordTrial(this.runResult(reason), this.recording);
      this._studyBreak();
    } else if (reason === 'time') {
      this.mode = 'dead'; this._deadTimer = 0.5;
      this.hud.message('TIME', '#79c9ff', 2, true);
    }
  }

  /** Between study trials: stop the world and show the NASA-TLX form for the trial just recorded. */
  _studyBreak() {
    this.mode = 'studyBreak';
    this.input.releasePointerLock();
    this.voice.cancel();
    this.menus.showTLX();
  }

  /** Begin a study session for a participant (see research/Study.js), then show the first briefing. */
  startStudy(participant, protocol) { this.study = new Study(this, participant, protocol); this.menus.showStudyBrief(); }
  startStudyTrial() { this.startGame({ scenario: 'combat', overrides: this.study.runOverrides() }); }

  /** Record commanded vs actual pitch rate, roll rate and speed, G, strain and saturation for the control-loop scope. */
  _sampleScope() {
    const p = this.player, f = p.flight, c = p.controls, fp = f.p;
    this.scope.push({
      pc: c.pitch * fp.pitchRate, pa: f.angularVelocity.x,
      rc: c.roll * fp.rollRate, ra: -f.angularVelocity.z,
      vc: f.assist ? c.throttle * fp.maxSpeed * (f.boosting ? fp.boostMultiplier : 1) : NaN, va: f.speed,
      g: f.gLoad, strain: p.pilot ? p.pilot.strain : 0,
      tsat: f.saturated.torque, lsat: f.saturated.lateral || f.gLimited,
    });
  }

  /** Record the wing's and the locusts' order parameters for the swarm scope. */
  _sampleSwarm() {
    const blue = this.world.ships.filter((s) => s.alive && s.kind === 'drone');
    const red = this.world.ships.filter((s) => s.alive && s.kind === 'locust');
    const b = orderParameters(blue), r = orderParameters(red);
    const nan = NaN;
    this.swarmScope.push({
      bP: b ? b.polarization : nan, bM: b ? b.milling : nan, bR: b ? b.dispersion : nan, bN: b ? b.nnd : nan,
      rP: r ? r.polarization : nan, rM: r ? r.milling : nan, rR: r ? r.dispersion : nan, rN: r ? r.nnd : nan,
      nb: blue.length, nr: red.length,
    });
    this.swarmNow = { blue: b, red: r };
  }

  /** Tactical map data: every ship and missile relative to the player, heading up, auto-ranged to a round scale. */
  _tacMapData() {
    const p = this.player, w = this.world;
    // Auto-range to the farthest ship/missile, snapped to a nice scale.
    let far = 300;
    for (const s of w.ships) if (s.alive && s !== p) far = Math.max(far, s.position.distanceTo(p.position));
    const range = [500, 750, 1000, 1500, 2000, 3000, 4000, 6000].find((r) => r >= far * 1.15) || 6000;
    const _a = new THREE.Vector3(), _b = new THREE.Vector3();
    const loc = (pos) => { p.toLocal(_a, pos); return { x: _a.x, y: _a.y, z: _a.z }; };
    const heading = (s) => {
      p.toLocal(_a, _b.copy(s.position).addScaledVector(s.forward(_v4), 10));
      const o = p.toLocal(_v3, s.position);
      return Math.atan2(_a.x - o.x, -(_a.z - o.z));
    };
    const items = [{ x: 0, y: 0, z: 0, kind: 'player', team: 'blue', heading: 0 }];
    const links = [];
    const radio = [];
    if (this.squad && this.squad.net.p.range !== Infinity) {
      const nodes = [p, ...this.squad.alive];
      for (let i = 0; i < nodes.length; i++) for (let j = i + 1; j < nodes.length; j++) {
        if (this.squad.net.inRange(nodes[i], nodes[j])) radio.push({ from: loc(nodes[i].position), to: loc(nodes[j].position) });
      }
    }
    for (const s of w.ships) {
      if (s === p || !s.alive) continue;
      const l = loc(s.position);
      items.push({
        ...l, kind: s.kind, team: s.team, heading: heading(s), selected: s === this.targeting.target,
        stale: !!(s.belief && this.squad && s.belief.version !== this.squad.version)
      });
      const t = s.controller && s.controller.target;
      if (t && t.alive && (s.kind === 'drone' ? s.controller.mode === 'combat' : true)) links.push({ from: l, to: loc(t.position), team: s.team });
    }
    for (const m of w.projectiles.missiles) items.push({ ...loc(m.pos), kind: 'missile', team: m.team, heading: 0 });
    const slots = [];
    if (this.squad && !this.squad.assignments.size) for (const d of this.squad.alive) slots.push(loc(this.squad.slotFor(d, _b)));
    const obstacles = [];
    for (const o of w.obstacles) { const l = loc(o.position); if (Math.hypot(l.x, l.z) < range + o.radius) obstacles.push({ x: l.x, z: l.z, r: o.radius }); }
    const sq = this.squad && this.squad.status();
    return {
      range, items, links, radio, slots, obstacles, order: sq && sq.label,
      formation: sq && sq.order === 'formUp' ? sq.formation : null, comms: sq && sq.comms
    };
  }

  // ----------------------------------------------------------------- visuals
  updateVisuals(dt) {
    const p = this.player;
    const cam = this.camera;
    const inRun = p && ['playing', 'paused', 'dead', 'replay', 'replayPaused', 'replayEnd', 'spectate', 'spectatePaused'].includes(this.mode);
    const external = inRun && (this.replay || this.spectate) && this.camMode !== 'cockpit';
    if (p && p.mesh) p.mesh.visible = !!external && p.alive;
    if (external) {
      this._externalCamera(dt, p);
      this.cockpit.rig.visible = false;
    } else if (inRun) {
      // Head look (spring-back), G-lag and shake applied to both cameras.
      const lookK = dampFactor(8, dt);
      this.headLook.yaw += (-this.input.axes.lookX * 1.7 - this.headLook.yaw) * lookK;
      this.headLook.pitch += (-this.input.axes.lookY * 0.9 - this.headLook.pitch) * lookK;
      const av = p.flight.angularVelocity;
      this.shake = Math.max(0, this.shake - dt * 2);
      const sh = this.shake * this.shake * 0.03;
      _e.set(
        this.headLook.pitch - av.x * 0.025 + (Math.random() - 0.5) * sh,
        this.headLook.yaw - av.y * 0.025 + (Math.random() - 0.5) * sh,
        -av.z * 0.012 + (Math.random() - 0.5) * sh * 0.5,
        'YXZ',
      );
      _q.setFromEuler(_e);
      cam.position.copy(p.position);
      cam.quaternion.copy(p.quaternion).multiply(_q);
      this.cockpit.camera.quaternion.copy(_q);
      this.cockpit.rig.visible = p.alive;
    } else {
      // Menu: slow cinematic drift.
      const t = performance.now() / 1000;
      cam.position.set(Math.sin(t * 0.05) * 900, 120 + Math.sin(t * 0.07) * 80, Math.cos(t * 0.05) * 900);
      cam.lookAt(0, 0, -400);
      this.cockpit.rig.visible = false;
    }

    cam.up.set(0, 1, 0);
    this.env.update(dt, cam.position);
    this.dust.update(cam.position, p && p.alive ? p.velocity : _v.set(0, 0, 0));
    this.dust.mesh.visible = !!(p && p.alive);
    // Engine trails for AI ships
    for (const s of this.world.ships) {
      if (!s.alive || !s.mesh || !s.mesh.visible || !s.mesh.userData.engines) continue;
      s.object.updateMatrixWorld();
      const boost = s.flight.boosting ? 1.6 : 1;
      for (const e of s.mesh.userData.engines) {
        this.effects.trail(_v.copy(e).applyMatrix4(s.object.matrixWorld), s.mesh.userData.engineColor, 1.6 * boost, 0.35 * boost);
      }
    }
    this.effects.step(dt);
    this.bloomPass.enabled = this.settings.bloom;

    const hudState = this._hudState(dt);
    if (p) {
      this.cockpit.update(dt, hudState.cockpit, SUN_DIR, p.quaternion);
      this.audio.update({
        active: this.mode === 'playing' && p.alive, throttle: p.controls.throttle, boost: p.flight.boosting,
        lock: this.targeting.lock, locked: this.targeting.locked, incoming: hudState.incoming,
      });
    } else this.audio.update({ active: false });
    this.hud.draw(dt, hudState);
    if (p && p.alive && this.mode === 'playing') this._voiceWarnings(p, hudState);
    this._applyPilotVision((this.replay || this.spectate) && this.camMode !== 'cockpit' ? null : p);
  }

  /** Betty-style warnings (edge-triggered, cosmetic). */
  _voiceWarnings(p, s) {
    const W = this._warn, v = this.voice;
    const shieldsDown = p.shield < 1;
    if (shieldsDown && !W.shields) v.say('Shields down', { priority: 2 });
    W.shields = shieldsDown;
    const hullCrit = p.hull / p.maxHull < 0.3;
    if (hullCrit && !W.hull) v.say('Warning. Hull critical.', { priority: 3 });
    W.hull = hullCrit;
    if (p.pilot && p.pilot.strain > 0.6) v.say('Over G. Over G.', { key: 'overg', priority: 3, cooldown: 5 });
    if (s.incoming > 0) v.say('Missile. Missile.', { key: 'missile', priority: 3, cooldown: 4 });
    if (s.outOfBounds) v.say(`Leaving ${s.boundsLabel}.`, { key: 'bounds', priority: 1, cooldown: 12 });
  }

  /** Replay cameras: chase, orbit, tactical (overhead). */
  _externalCamera(dt, p) {
    const cam = this.camera;
    const ext = this._ext || (this._ext = { t: 0, init: false, look: new THREE.Vector3() });
    ext.t += dt;
    const desired = _v3, look = _v4;
    if (this.camMode === 'chase') {
      desired.set(0, 9, 36).applyQuaternion(p.quaternion).add(p.position);
      look.set(0, 0, -60).applyQuaternion(p.quaternion).add(p.position);
    } else if (this.camMode === 'orbit') {
      const a = ext.t * 0.25;
      desired.set(Math.cos(a) * 150, 45, Math.sin(a) * 150).add(p.position);
      look.copy(p.position);
    } else { // tactical: overhead the centroid of the nearby fight
      look.copy(p.position); let n = 1;
      for (const s of this.world.ships) if (s.alive && s !== p && s.position.distanceTo(p.position) < 2500) { look.add(s.position); n++; }
      look.divideScalar(n);
      desired.set(0, 1300, 700).add(look);
    }
    const k = ext.init ? dampFactor(this.camMode === 'chase' ? 6 : 2.5, dt) : 1;
    ext.init = true;
    cam.position.lerp(desired, k);
    ext.look.lerp(look, k);
    if (this.camMode === 'chase') cam.up.set(0, 1, 0).applyQuaternion(p.quaternion); else cam.up.set(0, 1, 0);
    cam.lookAt(ext.look);
    cam.up.set(0, 1, 0);
  }

  /** Greyout / blackout / redout via CSS filter + HUD overlay. */
  _applyPilotVision(p) {
    const pilot = p && p.alive && p.pilot;
    const grey = pilot ? Math.min(1, Math.max(0, (pilot.strain - 0.35) / 0.65)) : 0;
    const red = pilot ? Math.min(1, Math.max(0, (pilot.redout - 0.35) / 0.65)) : 0;
    const black = pilot && !pilot.conscious ? 1 : 0;
    const key = `${grey.toFixed(2)}|${red.toFixed(2)}|${black}`;
    if (key !== this._visionKey) {
      this._visionKey = key;
      const bright = black ? 0.03 : 1 - grey * 0.55;
      this.canvas.style.filter = grey > 0 || red > 0 || black ? `grayscale(${grey}) brightness(${bright}) ${red > 0 ? `sepia(${red}) hue-rotate(-50deg) saturate(${1 + red * 4})` : ''}` : '';
      const tunnel = document.getElementById('tunnel');
      if (tunnel) {
        const r = black ? 0 : 75 - grey * 50;
        tunnel.style.background = `radial-gradient(circle at 50% 50%, rgba(0,0,0,0) ${r}%, rgba(${red > grey ? '90,0,0' : '0,0,0'},${Math.max(
          grey, red, black
        ) * 0.97}) ${r + 18}%)`;
        tunnel.style.opacity = grey > 0 || red > 0 || black ? '1' : '0';
      }
    }
  }

  /** Short on-screen hints naming the controls as printed on the connected controller. */
  controlHints() {
    const L = (id) => actionLabel(this.input, id);
    const both = (a, b, kb) => { const x = L(a), y = L(b); return x && y ? `${kb} or ${x}/${y}` : kb; };
    const sq = ['squadAttack', 'squadDefend', 'squadFormUp', 'squadRecall'].map(L);
    const dpad = sq.every((x) => x && x.startsWith('D-pad'));
    return {
      camera: both('targetNearest', 'targetNext', 'R/T'), speed: both('throttleUp', 'throttleDown', 'W/S'),
      menu: L('pause') ? `Esc/${L('pause')}` : 'Esc', map: L('toggleMap') ? `M/${L('toggleMap')}` : 'M',
      squad: dpad ? 'D-pad ↑atk ↓def(×2 screen) ←form →recall · keys 1-4'
        : sq.every(Boolean) ? `${sq.join(' / ')}: atk / def(×2 screen) / form / recall` : 'keys 1 atk · 2 def (×2 screen) · 3 form · 4 recall',
    };
  }

  /** Assemble the plain state object the HUD and cockpit displays draw from this frame. */
  _hudState(dt) {
    const p = this.player, w = this.world, cam = this.camera;
    const s = { mode: this.mode, time: w.time, contacts: [], fps: this._fps.value };
    if (this.spectate && this.mode.startsWith('spectate')) {
      s.mode = this.camMode === 'cockpit' ? 'playing' : 'external';
      s.replayInfo = {
        label: 'SWARM LAB TRIAL', speed: this.replaySpeed, cam: this.camMode, t: w.time,
        T: this.spectate.maxTime, seed: w.rng.initialSeed, verified: null
      };
    } else if (this.replay) {
      const rec = this.replay, end = rec.endTick ?? rec.controls.length;
      s.mode = this.camMode === 'cockpit' && this.mode === 'replay' ? 'playing' : 'external';
      s.replayInfo = { speed: this.replaySpeed, cam: this.camMode, t: w.time, T: end / CONFIG.simHz, seed: rec.header.seed, verified: this.replayVerified };
    }
    s.inputLabel = this.input.gamepad ? `${this.input.profile}` : 'keyboard / mouse';
    s.hints = this.controlHints();
    if (!p) return { ...s, cockpit: null };
    cam.updateMatrixWorld();
    const f = p.flight;
    const fwd = p.forward(_v2);
    s.boresight = this.hud.project(cam, _v.copy(p.position).addScaledVector(fwd, CONFIG.player.lasers.convergence));
    if (f.speed > 1) s.velocityMarker = this.hud.project(cam, _v.copy(p.position).addScaledVector(_v3.copy(p.velocity).normalize(), 1000));
    s.speed = f.speed;
    s.maxBoostSpeed = f.p.maxSpeed * f.p.boostMultiplier;
    s.throttle = p.controls.throttle;
    s.boosting = f.boosting;
    s.gLoad = f.gLoad;
    s.assist = f.assist;
    s.slip = f.saturated.lateral;
    s.energy = p.lasers.energy / p.lasers.cfg.energyMax;
    s.boostFuel = this.playerController.boostFuel / this.playerController.boostMax;
    s.missiles = p.missiles.count;
    s.shieldFrac = p.shield / p.maxShield;
    s.hullFrac = Math.max(0, p.hull / p.maxHull);
    s.score = this.stats.score; s.wave = this.waves.wave; s.kills = this.stats.kills;
    s.mouse = this.input.mouse;
    s.lock = this.targeting.lock; s.locked = this.targeting.locked;
    const b = this.boundsStatus(p);
    s.outOfBounds = b.out; s.boundsLabel = b.label;
    s.pilot = p.pilot;
    s.squad = this.squad ? this.squad.status() : null;
    if (this.views.scope === 'swarm') s.swarmScope = this.swarmScope;
    else if (this.views.scope) {
      s.scope = this.scope;
      s.scopeLim = { pitchRate: f.p.pitchRate, rollRate: f.p.rollRate, vMax: f.p.maxSpeed * f.p.boostMultiplier, tol: p.pilot ? p.pilot.p.tolerance : 9 };
    }
    if (this.views.map) s.tacMap = this._tacMapData();
    s.lesson = this.scenario && this.scenario.hudInfo ? this.scenario.hudInfo() : null;
    if (s.lesson && s.lesson.waypoint) {
      s.waypoint = { screen: this.hud.project(cam, s.lesson.waypoint), distance: p.position.distanceTo(s.lesson.waypoint) };
    }

    const hostiles = w.hostilesOf(p.team);
    s.hostiles = hostiles.length;
    const tgt = this.targeting.target;
    for (const o of w.ships) {
      if (o === p || !o.alive) continue;
      s.contacts.push({
        team: o.team, kind: o.kind, distance: o.distanceTo(p), screen: this.hud.project(cam, o.position),
        selected: o === tgt, engaged: !!(o.controller && o.controller.mode === 'combat')
      });
    }
    const incoming = w.projectiles.incomingFor(p);
    s.incoming = incoming.length;
    s.incomingMissiles = incoming.map((m) => ({ screen: this.hud.project(cam, m.pos) }));

    let tgtInfo = null;
    if (tgt && tgt.alive) {
      const dist = tgt.distanceTo(p);
      s.target = {
        name: tgt.name, distance: dist, screen: this.hud.project(cam, tgt.position),
        hullFrac: Math.max(0, tgt.hull / tgt.maxHull), shieldFrac: tgt.shield / tgt.maxShield,
      };
      const lp = leadPoint(_v, p.position, p.velocity, tgt.position, tgt.velocity, CONFIG.player.lasers.speed, _v3, _v4);
      if (lp && dist < 2500) s.lead = this.hud.project(cam, lp);
      // closing speed & relative heading for the target screen
      _v3.copy(tgt.position).sub(p.position).normalize();
      const closing = -_v4.copy(tgt.velocity).sub(p.velocity).dot(_v3);
      p.toLocal(_v4, _v.copy(tgt.position).addScaledVector(tgt.forward(_v3), 10));
      const tl = p.toLocal(_v3, tgt.position);
      const heading = Math.atan2(_v4.x - tl.x, -(_v4.z - tl.z));
      tgtInfo = { name: tgt.name, distance: dist, closing, heading, hull: Math.max(0, tgt.hull / tgt.maxHull), shield: tgt.shield / tgt.maxShield };
    }

    // Radar blips in the player's local frame
    const range = 4000;
    const blips = [];
    for (const o of w.ships) {
      if (o === p || !o.alive) continue;
      const l = p.toLocal(_v, o.position);
      if (l.length() < range) blips.push({ x: l.x, y: l.y, z: l.z, team: o.team, kind: 'ship', selected: o === tgt });
    }
    for (const m of w.projectiles.missiles) {
      const l = p.toLocal(_v, m.pos);
      if (l.length() < range) blips.push({ x: l.x, y: l.y, z: l.z, team: m.team, kind: 'missile' });
    }
    for (const ob of w.obstacles) {
      if (ob.radius < 60) continue;
      const l = p.toLocal(_v, ob.position);
      if (l.length() < range) blips.push({ x: l.x, y: l.y, z: l.z, kind: 'obstacle' });
    }

    s.cockpit = {
      time: w.time, throttle: s.throttle, incoming: s.incoming,
      input: { pitch: p.controls.pitch, roll: p.controls.roll, yaw: p.controls.yaw },
      screens: {
        time: w.time, shield: s.shieldFrac, hull: s.hullFrac, energy: s.energy, boost: s.boostFuel,
        missiles: s.missiles, missilesMax: p.missiles.cfg.count, assist: s.assist, speed: s.speed,
        gLoad: s.gLoad, strain: p.pilot ? p.pilot.strain : 0, squad: s.squad,
        target: tgtInfo, hostiles: s.hostiles, lock: s.lock, locked: s.locked, blips, range,
      },
    };
    return s;
  }

  /** Draw the frame (world, then cockpit over it, then bloom) through the post-processing composer. */
  render() {
    this.composer.render();
  }
}
