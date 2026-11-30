// Synthesized sound effects with WebAudio (no asset files).
export class AudioEngine {
  constructor() {
    this.ctx = null;
    this.enabled = true;
    this.volume = 0.6;
  }

  /** Must be called from a user gesture. */
  start() {
    if (this.ctx) { if (this.ctx.state === 'suspended') this.ctx.resume(); return; }
    const AC = window.AudioContext || /** @type {any} */ (window).webkitAudioContext;
    if (!AC) { this.enabled = false; return; }
    const ctx = (this.ctx = new AC());
    this.master = ctx.createGain(); this.master.gain.value = this.volume; this.master.connect(ctx.destination);
    // Noise buffer
    const len = ctx.sampleRate * 2;
    this.noise = ctx.createBuffer(1, len, ctx.sampleRate);
    const d = this.noise.getChannelData(0);
    for (let i = 0; i < len; i++) d[i] = Math.random() * 2 - 1;
    // Engine: filtered noise + low oscillator
    this.engineGain = ctx.createGain(); this.engineGain.gain.value = 0; this.engineGain.connect(this.master);
    const n = ctx.createBufferSource(); n.buffer = this.noise; n.loop = true;
    this.engineFilter = ctx.createBiquadFilter(); this.engineFilter.type = 'lowpass'; this.engineFilter.frequency.value = 300;
    n.connect(this.engineFilter); this.engineFilter.connect(this.engineGain); n.start();
    this.engineOsc = ctx.createOscillator(); this.engineOsc.type = 'sawtooth'; this.engineOsc.frequency.value = 55;
    const og = ctx.createGain(); og.gain.value = 0.08;
    const of = ctx.createBiquadFilter(); of.type = 'lowpass'; of.frequency.value = 200;
    this.engineOsc.connect(of); of.connect(og); og.connect(this.engineGain); this.engineOsc.start();
    // Lock tone
    this.lockOsc = ctx.createOscillator(); this.lockOsc.type = 'square'; this.lockOsc.frequency.value = 880;
    this.lockGain = ctx.createGain(); this.lockGain.gain.value = 0;
    this.lockOsc.connect(this.lockGain); this.lockGain.connect(this.master); this.lockOsc.start();
  }

  get ready() { return this.enabled && this.ctx && this.ctx.state === 'running'; }

  setVolume(v) { this.volume = v; if (this.master) this.master.gain.value = v; }

  /** Exponential attack–decay envelope on a gain node: rise to `peak` in a s, decay to silence by dur s. */
  _env(node, t0, a, peak, dur) {
    node.gain.setValueAtTime(0.0001, t0);
    node.gain.exponentialRampToValueAtTime(peak, t0 + a);
    node.gain.exponentialRampToValueAtTime(0.0001, t0 + dur);
  }

  /** Output node for a sound: a stereo panner at `pan` (−1 left … 1 right) if supported, else the master gain. */
  _out(pan) {
    const ctx = this.ctx;
    if (ctx.createStereoPanner && pan) {
      const p = ctx.createStereoPanner(); p.pan.value = Math.max(-1, Math.min(1, pan)); p.connect(this.master); return p;
    }
    return this.master;
  }

  laser(pan = 0, gain = 0.18, pitch = 1) {
    if (!this.ready) return;
    const ctx = this.ctx, t = ctx.currentTime;
    const o = ctx.createOscillator(); o.type = 'square';
    o.frequency.setValueAtTime(1400 * pitch, t);
    o.frequency.exponentialRampToValueAtTime(180 * pitch, t + 0.12);
    const g = ctx.createGain(); this._env(g, t, 0.005, gain, 0.14);
    const f = ctx.createBiquadFilter(); f.type = 'lowpass'; f.frequency.value = 3500;
    o.connect(f); f.connect(g); g.connect(this._out(pan));
    o.start(t); o.stop(t + 0.16);
  }

  explosion(gain = 0.8, pan = 0) {
    if (!this.ready) return;
    const ctx = this.ctx, t = ctx.currentTime;
    const s = ctx.createBufferSource(); s.buffer = this.noise;
    const f = ctx.createBiquadFilter(); f.type = 'lowpass';
    f.frequency.setValueAtTime(1800, t); f.frequency.exponentialRampToValueAtTime(80, t + 1.4);
    const g = ctx.createGain(); this._env(g, t, 0.01, gain, 1.6);
    s.connect(f); f.connect(g); g.connect(this._out(pan));
    s.start(t, Math.random()); s.stop(t + 1.7);
    const o = ctx.createOscillator(); o.type = 'sine';
    o.frequency.setValueAtTime(90, t); o.frequency.exponentialRampToValueAtTime(25, t + 0.8);
    const og = ctx.createGain(); this._env(og, t, 0.01, gain * 0.9, 0.9);
    o.connect(og); og.connect(this.master); o.start(t); o.stop(t + 1);
  }

  /** Distant flak thump. */
  thump(gain = 0.15, pan = 0) {
    if (!this.ready) return;
    const ctx = this.ctx, t = ctx.currentTime;
    const s = ctx.createBufferSource(); s.buffer = this.noise;
    const f = ctx.createBiquadFilter(); f.type = 'lowpass'; f.frequency.setValueAtTime(700, t); f.frequency.exponentialRampToValueAtTime(90, t + 0.35);
    const g = ctx.createGain(); this._env(g, t, 0.005, gain, 0.4);
    s.connect(f); f.connect(g); g.connect(this._out(pan)); s.start(t, Math.random()); s.stop(t + 0.45);
  }

  hit(shield) {
    if (!this.ready) return;
    const ctx = this.ctx, t = ctx.currentTime;
    const s = ctx.createBufferSource(); s.buffer = this.noise;
    const f = ctx.createBiquadFilter(); f.type = shield ? 'bandpass' : 'lowpass'; f.frequency.value = shield ? 2400 : 600; f.Q.value = shield ? 4 : 1;
    const g = ctx.createGain(); this._env(g, t, 0.003, shield ? 0.35 : 0.6, 0.25);
    s.connect(f); f.connect(g); g.connect(this.master);
    s.start(t, Math.random()); s.stop(t + 0.3);
  }

  blip(freq = 660, dur = 0.08, gain = 0.12, type = 'sine') {
    if (!this.ready) return;
    const ctx = this.ctx, t = ctx.currentTime;
    const o = ctx.createOscillator(); o.type = type; o.frequency.value = freq;
    const g = ctx.createGain(); this._env(g, t, 0.005, gain, dur);
    o.connect(g); g.connect(this.master); o.start(t); o.stop(t + dur + 0.02);
  }

  missileLaunch() {
    if (!this.ready) return;
    const ctx = this.ctx, t = ctx.currentTime;
    const s = ctx.createBufferSource(); s.buffer = this.noise;
    const f = ctx.createBiquadFilter(); f.type = 'bandpass'; f.Q.value = 1.5;
    f.frequency.setValueAtTime(400, t); f.frequency.exponentialRampToValueAtTime(2500, t + 0.6);
    const g = ctx.createGain(); this._env(g, t, 0.02, 0.5, 0.9);
    s.connect(f); f.connect(g); g.connect(this.master); s.start(t); s.stop(t + 1);
  }

  /** Continuous sounds, call every frame. */
  update(state) {
    if (!this.ready) return;
    const t = this.ctx.currentTime;
    const thr = state.active ? state.throttle : 0;
    this.engineGain.gain.setTargetAtTime(state.active ? 0.12 + thr * 0.25 + (state.boost ? 0.15 : 0) : 0, t, 0.1);
    this.engineFilter.frequency.setTargetAtTime(200 + thr * 500 + (state.boost ? 900 : 0), t, 0.1);
    this.engineOsc.frequency.setTargetAtTime(45 + thr * 35 + (state.boost ? 25 : 0), t, 0.1);
    // Lock tone: slow beeps while locking, solid when locked, fast for incoming missile.
    let lg = 0;
    if (state.active) {
      if (state.incoming > 0) { lg = (t * 10) % 1 < 0.5 ? 0.07 : 0; this.lockOsc.frequency.value = 1200; }
      else if (state.locked) { lg = 0.05; this.lockOsc.frequency.value = 1050; }
      else if (state.lock > 0) { lg = (t * 5) % 1 < 0.3 ? 0.04 : 0; this.lockOsc.frequency.value = 800; }
    }
    this.lockGain.gain.setTargetAtTime(lg, t, 0.01);
  }
}
