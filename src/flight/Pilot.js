// Human pilot G-tolerance model (linear, first-order).
//
// Felt specific force in the body frame (space: no gravity, so felt G equals
// the ship's acceleration): Gz = a_y/g0 (+ pushes pilot into the seat),
// Gx = −a_z/g0 (forward acceleration, "eyeballs in"), Gy = a_x/g0 (lateral).
//
// Effective load (weights reflect human tolerance by axis):
//   L = max(Gz,0) + kNeg·max(−Gz,0) + kX·|Gx| + kY·|Gy|
// Strain S (0..1+) integrates linearly:
//   dS/dt = (L − Ltol)/τ_onset   when L > Ltol
//   dS/dt = −1/τ_recover          otherwise
// Visual effects: greyout as S rises, G-LOC (unconscious, no control) at S ≥ 1
// for `glocDuration` seconds, then strain resets to `glocRecoverTo`.
// Negative-G uses a separate redout accumulator with the same structure.
export const G0 = 9.81;

export class Pilot {
  constructor(params = {}) {
    this.p = {
      tolerance: 6,        // sustainable effective g (with anti-G suit + straining)
      negTolerance: 2.5,   // sustainable negative g
      kNeg: 1, kX: 0.25, kY: 0.6,
      onsetTau: 6,         // g·s of excess load to reach G-LOC (e.g. 1 g over for 6 s)
      recoverTau: 4,       // seconds to fully recover from S=1
      glocDuration: 4,
      glocRecoverTo: 0.6,
      ...params,
    };
    this.reset();
  }

  reset() {
    this.strain = 0;      // positive-G strain 0..1
    this.redout = 0;      // negative-G strain 0..1
    this.gloc = 0;        // remaining seconds unconscious
    this.load = 0;
    this.gz = 0; this.gx = 0; this.gy = 0;
  }

  get conscious() { return this.gloc <= 0; }
  /** 0..1 how much the pilot can act (degrades near G-LOC). */
  get capacity() { return this.gloc > 0 ? 0 : 1 - Math.max(0, this.strain - 0.85) * 4; }

  step(bodyForce, mass, dt) {
    const p = this.p;
    const gz = bodyForce.y / mass / G0;
    const gx = -bodyForce.z / mass / G0;
    const gy = bodyForce.x / mass / G0;
    this.gz = gz; this.gx = gx; this.gy = gy;
    const pos = Math.max(gz, 0) + p.kX * Math.abs(gx) + p.kY * Math.abs(gy);
    const neg = Math.max(-gz, 0);
    this.load = pos + neg * p.kNeg;

    if (this.gloc > 0) {
      this.gloc -= dt;
      if (this.gloc <= 0) this.strain = p.glocRecoverTo;
      return;
    }
    this.strain += pos > p.tolerance ? ((pos - p.tolerance) / p.onsetTau) * dt : -dt / p.recoverTau;
    this.redout += neg > p.negTolerance ? ((neg - p.negTolerance) / p.onsetTau) * dt : -dt / p.recoverTau;
    this.strain = Math.max(0, this.strain);
    this.redout = Math.max(0, this.redout);
    if (this.strain >= 1 || this.redout >= 1) {
      this.gloc = p.glocDuration;
      this.strain = 1; this.redout = Math.min(this.redout, 1);
      return 'gloc';
    }
    return null;
  }
}
