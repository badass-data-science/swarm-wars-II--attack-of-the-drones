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

/** Screen policies an operator can choose before a trial (revealed value-of-drones protocol). */
export const SCREEN_POLICIES = [
  { id: 'urgency', label: 'Cover every group', hint: 'A separate drone screen for every attacking group.' },
  { id: 'threat', label: 'Cover the big groups arriving together', hint: 'Separate screens only for large groups that arrive at about the same time; the rest are left to the nearest screen.' },
  { id: 'single', label: 'One screen', hint: 'The whole wing forms one screen that swings toward the nearest threat.' },
];

/**
 * Revealed value of drones. Before each trial the operator picks a screen
 * policy, shown with the expected pilot damage and drones lost for that
 * attack (Swarm Lab means, docs/FINDINGS.md section 14). The choices across
 * attack types reveal the λ the operator acts on (analysis/revealed_lambda.py).
 * Conditions are attack types chosen so that their break-even λ values cover
 * the range; each trial is one swarm engagement and ends when it is cleared.
 */
export const REVEALED_PROTOCOL = {
  name: 'revealed-drone-value',
  description: 'Within-subjects, 6 swarm attacks of different shapes, each flown twice (12 trials). Before each one you choose how the adaptive wing screens you, seeing what each choice is expected to cost. 2 raiders + a locust swarm, ideal comms, up to 150 s per trial.',
  blocks: 2, // 12 choices: the parameter-recovery experiment (docs/FINDINGS.md section 14) found 6 too few for noisy choosers
  trialSeconds: 150,
  wing: 12,
  difficulty: 'normal',
  choosePolicy: true,
  showExpected: true,
  endAfterWave: true,
  firstWave: 3,
  // Attack types (Swarm Lab scenarios D, C, E8, A24, E, A12); expected = [pilot damage, drones lost], 80 seeds.
  // Source of truth: analysis/revealed_design.json.
  conditions: [
    {"id": "D", "autonomy": "adaptive", "comms": "ideal", "wing": 12, "swarm": {"axes": 2, "locusts": 48}, "intel": "48 locusts in two groups of 24, from opposite directions, arriving together.", "expected": {"urgency": [12, 4.7], "threat": [23, 3.7], "single": [18, 2.8]}},
    {"id": "C", "autonomy": "adaptive", "comms": "ideal", "wing": 12, "swarm": {"axes": 3, "locusts": 48, "mainShare": 0.7}, "intel": "48 locusts: a main group of 34 and two groups of 7, from three directions, arriving together.", "expected": {"urgency": [19, 4.9], "threat": [41, 2.6], "single": [33, 2.4]}},
    {"id": "E8", "autonomy": "adaptive", "comms": "ideal", "wing": 8, "swarm": {"axes": 3, "locusts": 48, "mainShare": 0.5}, "intel": "48 locusts: groups of 24, 12 and 12 from three directions, arriving together. Your wing has only 8 drones.", "expected": {"urgency": [63, 5.8], "threat": [75, 4.7], "single": [90, 3.5]}},
    {"id": "A24", "autonomy": "adaptive", "comms": "ideal", "wing": 12, "swarm": {"axes": 3, "locusts": 24}, "intel": "24 locusts in three groups of 8, from three directions, arriving together.", "expected": {"urgency": [19, 1.6], "threat": [18, 1.8], "single": [40, 1.1]}},
    {"id": "E", "autonomy": "adaptive", "comms": "ideal", "wing": 12, "swarm": {"axes": 3, "locusts": 48, "mainShare": 0.5}, "intel": "48 locusts: groups of 24, 12 and 12 from three directions, arriving together.", "expected": {"urgency": [32, 4.9], "threat": [30, 4.0], "single": [61, 2.5]}},
    {"id": "A12", "autonomy": "adaptive", "comms": "ideal", "wing": 12, "swarm": {"axes": 3, "locusts": 48}, "intel": "48 locusts in three groups of 16, from three directions, arriving together.", "expected": {"urgency": [57, 5.1], "threat": [56, 3.5], "single": [98, 2.2]}},
  ],
  seedBase: 7000,
};

/**
 * Variant of the revealed value-of-drones protocol in which the pilot may also switch the screen policy
 * mid-fight (the cyclePolicy action, recorded and replayed like every pilot action). Each switch is logged
 * in the trial result (policySwitches: { t, from, to }). FINDINGS §30.
 */
export const REVEALED_SWITCH_PROTOCOL = {
  ...REVEALED_PROTOCOL,
  name: 'revealed-drone-value-switch',
  description: `${REVEALED_PROTOCOL.description} During each trial you may also switch the screen policy (next screen policy).`,
  policySwitch: true,
};

export const PROTOCOLS = {
  [DEFAULT_PROTOCOL.name]: DEFAULT_PROTOCOL, [LOA_PROTOCOL.name]: LOA_PROTOCOL, [REVEALED_PROTOCOL.name]: REVEALED_PROTOCOL,
  [REVEALED_SWITCH_PROTOCOL.name]: REVEALED_SWITCH_PROTOCOL,
};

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
    this.pnum = pnum;
    this.choice = null;
    // Williams row; with protocol.blocks = 2 the conditions run again in reverse order (balances carry-over).
    const row = williamsRow(protocol.conditions.length, pnum % protocol.conditions.length);
    this.order = (protocol.blocks || 1) > 1 ? [...row, ...[...row].reverse()] : row;
    this.trials = [];
    this.index = 0;
    this.startedAt = new Date().toISOString();
  }

  get done() { return this.index >= this.order.length; }
  get current() { return this.protocol.conditions[this.order[this.index]]; }

  runOverrides() {
    const c = this.current, P = this.protocol;
    return {
      seed: P.seedBase + this.index, wing: c.wing || P.wing, difficulty: P.difficulty,
      autonomy: c.autonomy, comms: c.comms, timeLimit: P.trialSeconds, studyCondition: c.id, firstWave: P.firstWave || 1,
      // Optional per-protocol options: swarm shape, end when the wave is cleared, the chosen screen policy.
      ...(c.swarm ? { swarm: c.swarm } : {}),
      ...(P.endAfterWave ? { endAfterWave: true } : {}),
      ...(P.choosePolicy && this.choice ? { screenPolicy: this.choice } : {}),
      // Mid-fight switching (protocol variant): the pilot may cycle the screen policy during the trial.
      ...(P.choosePolicy && P.policySwitch ? { policySwitch: true, policyOrder: this.policyOrder } : {}),
    };
  }

  /** Order the screen policies are listed in for this participant (reversed for odd participant numbers). */
  get policyOrder() { const ids = SCREEN_POLICIES.map((p) => p.id); return this.pnum % 2 ? ids.reverse() : ids; }

  /** Operator's screen-policy choice for the next trial (revealed value-of-drones protocol). */
  choosePolicy(id) {
    if (!SCREEN_POLICIES.some((p) => p.id === id)) throw new Error(`unknown screen policy ${id}`);
    this.choice = id;
  }

  /** Called by the Game when a trial ends; returns nothing (UI continues). */
  recordTrial(result, recording) {
    const P = this.protocol;
    this.trials.push({ index: this.index, condition: this.current, seed: P.seedBase + this.index, result, replay: recording, tlx: null, comment: '',
      ...(P.choosePolicy ? { policy: this.choice, policyOrder: this.policyOrder, shown: P.showExpected ? this.current.expected : null } : {}) });
    this.choice = null;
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
    return {
      kind: 'starfighter-study', version: 1, simVersion: SIM_VERSION.id,   // 'starfighter-study' kept for old files
      protocol: this.protocol, participant: this.participant,
      order: this.order.map((i) => this.protocol.conditions[i].id),
      startedAt: this.startedAt, finishedAt: this.done ? new Date().toISOString() : null,
      trials: this.trials,
    };
  }

  _save() { try { localStorage.setItem(`starfighter.study.${this.participant}`, JSON.stringify(this.bundle())); } catch { /* quota: export manually */ } }

  download() {
    const a = document.createElement('a');
    a.href = URL.createObjectURL(new Blob([JSON.stringify(this.bundle())], { type: 'application/json' }));
    a.download = `starfighter-study-${this.protocol.name}-P${this.participant}.json`;
    a.click();
  }
}
