// Seeded PRNG (mulberry32). All *simulation* randomness must come from here so
// that runs are reproducible from a seed (important for swarm research).
// Purely cosmetic effects (particles, sparks) may use Math.random.
export class Rng {
  constructor(seed = 1) { this.seed(seed); }
  seed(s) { this.initialSeed = s >>> 0; this.state = s >>> 0; }
  next() {
    let t = (this.state = (this.state + 0x6d2b79f5) >>> 0);
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  }
  range(lo, hi) { return lo + (hi - lo) * this.next(); }
  int(lo, hi) { return Math.floor(this.range(lo, hi + 1)); }
  sign() { return this.next() < 0.5 ? -1 : 1; }
  /** Uniform random unit vector written into `out` (any object with set()). */
  unitVector(out) {
    const z = this.range(-1, 1), a = this.range(0, Math.PI * 2), r = Math.sqrt(1 - z * z);
    return out.set(r * Math.cos(a), r * Math.sin(a), z);
  }
}
