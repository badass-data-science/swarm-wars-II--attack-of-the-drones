// Human-subjects study mode: counterbalanced within-subjects protocol with
// NASA-TLX workload ratings after each trial. Every trial stores its full
// deterministic replay, so it can be re-simulated and re-analysed later.
import { SIM_VERSION } from './version.js';

/** Balanced Latin square (Williams design) row for n conditions (n even). */
export function williamsRow(n, row) {
  const first = [0];
  for (let k = 1, a = 1, b = n - 1; k < n; k++) first.push(k % 2 === 1 ? a++ : b--);
  return first.map((c) => (c + row) % n);
}

export const DEFAULT_PROTOCOL = {
  name: 'autonomy-x-comms-2x2',
  description: 'Within-subjects 2×2: wing autonomy (manual, adaptive) × C2 comms (ideal, contested). 8 drones, Normal difficulty, 150 s trials.',
  trialSeconds: 150,
  wing: 8,
  difficulty: 'normal',
  conditions: [
    { id: 'M-I', autonomy: 'manual', comms: 'ideal' },
    { id: 'A-I', autonomy: 'adaptive', comms: 'ideal' },
    { id: 'M-C', autonomy: 'manual', comms: 'contested' },
    { id: 'A-C', autonomy: 'adaptive', comms: 'contested' },
  ],
  seedBase: 5000, // trial k uses seed seedBase + k (same scenarios for every participant)
};

export const LOA_PROTOCOL = {
  name: 'loa-4level',
  description: 'Within-subjects, 4 levels of automation (manual, consent, veto, adaptive), ideal comms. 8 drones, Normal difficulty, 150 s trials with locust swarms.',
  trialSeconds: 150,
  wing: 8,
  difficulty: 'normal',
  conditions: [
    { id: 'MAN', autonomy: 'manual', comms: 'ideal' },
    { id: 'CON', autonomy: 'consent', comms: 'ideal' },
    { id: 'VET', autonomy: 'veto', comms: 'ideal' },
    { id: 'ADA', autonomy: 'adaptive', comms: 'ideal' },
  ],
  seedBase: 6000,
  firstWave: 3, // start at the swarm wave so automation choices matter immediately
};

export const PROTOCOLS = { [DEFAULT_PROTOCOL.name]: DEFAULT_PROTOCOL, [LOA_PROTOCOL.name]: LOA_PROTOCOL };

export const TLX_SCALES = [
  { id: 'mental', label: 'Mental demand', hint: 'How mentally demanding was the task?' },
  { id: 'physical', label: 'Physical demand', hint: 'How physically demanding was the task?' },
  { id: 'temporal', label: 'Temporal demand', hint: 'How hurried or rushed was the pace?' },
  { id: 'performance', label: 'Performance', hint: 'How successful were you? (0 = perfect, 100 = failure)' },
  { id: 'effort', label: 'Effort', hint: 'How hard did you have to work to reach your level of performance?' },
  { id: 'frustration', label: 'Frustration', hint: 'How insecure, discouraged, irritated, stressed and annoyed were you?' },
];

/** Stated value-of-drones item, asked after each trial with the TLX (λ in docs/RESEARCH_NOTES.md). */
export const DRONE_VALUE_ITEM = {
  label: 'Value of a drone',
  hint: 'To keep one of your drones from being destroyed, how much damage to your own ship would you accept? Your ship has 200 points (shield 100 + hull 100).',
  min: 0, max: 100, step: 5,
};

export class Study {
  constructor(game, participant, protocol = DEFAULT_PROTOCOL) {
    this.game = game;
    this.protocol = protocol;
    this.participant = String(participant);
    const pnum = parseInt(this.participant.replace(/\D/g, ''), 10) || 0;
    this.order = williamsRow(protocol.conditions.length, pnum % protocol.conditions.length);
    this.trials = [];
    this.index = 0;
    this.startedAt = new Date().toISOString();
  }

  get done() { return this.index >= this.order.length; }
  get current() { return this.protocol.conditions[this.order[this.index]]; }

  runOverrides() {
    const c = this.current, P = this.protocol;
    return { seed: P.seedBase + this.index, wing: P.wing, difficulty: P.difficulty, autonomy: c.autonomy, comms: c.comms, timeLimit: P.trialSeconds, studyCondition: c.id, firstWave: P.firstWave || 1 };
  }

  /** Called by the Game when a trial ends; returns nothing (UI continues). */
  recordTrial(result, recording) {
    this.trials.push({ index: this.index, condition: this.current, seed: this.protocol.seedBase + this.index, result, replay: recording, tlx: null, comment: '' });
    this._save();
  }

  /** droneValue: stated value of one drone in pilot damage points (λ, 0–100; null = not answered). */
  recordTLX(tlx, comment, droneValue = null) {
    const t = this.trials[this.trials.length - 1];
    t.droneValue = droneValue;
    t.tlx = { ...tlx, raw: TLX_SCALES.reduce((a, s) => a + tlx[s.id], 0) / TLX_SCALES.length }; // Raw TLX (unweighted mean)
    t.comment = comment;
    this.index++;
    this._save();
  }

  bundle() {
    return { kind: 'starfighter-study', version: 1, simVersion: SIM_VERSION.id, protocol: this.protocol, participant: this.participant, order: this.order.map((i) => this.protocol.conditions[i].id), startedAt: this.startedAt, finishedAt: this.done ? new Date().toISOString() : null, trials: this.trials };
  }

  _save() { try { localStorage.setItem(`starfighter.study.${this.participant}`, JSON.stringify(this.bundle())); } catch { /* quota: export manually */ } }

  download() {
    const a = document.createElement('a');
    a.href = URL.createObjectURL(new Blob([JSON.stringify(this.bundle())], { type: 'application/json' }));
    a.download = `starfighter-study-${this.protocol.name}-P${this.participant}.json`;
    a.click();
  }
}
