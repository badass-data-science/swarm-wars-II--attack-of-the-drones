// Cockpit voice: warning system ("Betty") + wing radio, via Web Speech API.
// Priority queue with de-duplication and staleness limits so callouts never
// pile up. Silently does nothing if speech synthesis is unavailable.
export class Voice {
  constructor() {
    this.enabled = true;
    this.synth = typeof window !== 'undefined' && window.speechSynthesis ? window.speechSynthesis : null;
    this.queue = [];
    this.last = new Map(); // key -> time last spoken
    this.speaking = false;
    this.voices = { warn: null, radio: null };
    if (this.synth) {
      const pick = () => {
        const vs = this.synth.getVoices().filter((v) => /^en/i.test(v.lang));
        this.voices.warn = vs.find((v) => /female|zira|samantha|victoria|karen|serena/i.test(v.name)) || vs[0] || null;
        this.voices.radio = vs.find((v) => v !== this.voices.warn && /male|david|daniel|alex|fred/i.test(v.name)) || vs[1] || vs[0] || null;
      };
      pick();
      if (this.synth.onvoiceschanged !== undefined) this.synth.onvoiceschanged = pick;
    }
  }

  /**
   * @param {string} text
   * @param {{key?: string, priority?: number, cooldown?: number, kind?: 'warn'|'radio'}} o
   */
  say(text, { key = text, priority = 1, cooldown = 4, kind = 'warn' } = {}) {
    if (!this.enabled || !this.synth) return;
    const now = performance.now() / 1000;
    if (now - (this.last.get(key) || -1e9) < cooldown) return;
    this.last.set(key, now);
    this.queue = this.queue.filter((q) => q.key !== key);
    this.queue.push({ text, key, priority, kind, t: now });
    this.queue.sort((a, b) => b.priority - a.priority);
    if (priority >= 3 && this.speaking) { this.synth.cancel(); this.speaking = false; }
    this._pump();
  }

  _pump() {
    if (this.speaking || !this.queue.length) return;
    const now = performance.now() / 1000;
    this.queue = this.queue.filter((q) => now - q.t < 3); // drop stale callouts
    const q = this.queue.shift();
    if (!q) return;
    const u = new SpeechSynthesisUtterance(q.text);
    const v = this.voices[q.kind];
    if (v) u.voice = v;
    u.rate = q.kind === 'warn' ? 1.15 : 1.25;
    u.pitch = q.kind === 'warn' ? 1.1 : 0.85;
    u.volume = 0.9;
    u.onend = u.onerror = () => { this.speaking = false; this._pump(); };
    this.speaking = true;
    this.synth.speak(u);
  }

  cancel() { if (this.synth) this.synth.cancel(); this.queue = []; this.speaking = false; }
}
