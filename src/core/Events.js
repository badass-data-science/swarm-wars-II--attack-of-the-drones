// Minimal synchronous event bus. The simulation emits; audio, HUD, scoring and
// telemetry subscribe. Keeps systems decoupled.
export class Events {
  constructor() { this.handlers = new Map(); }
  on(type, fn) {
    if (!this.handlers.has(type)) this.handlers.set(type, new Set());
    this.handlers.get(type).add(fn);
    return () => this.handlers.get(type).delete(fn);
  }
  emit(type, payload) {
    const hs = this.handlers.get(type);
    if (hs) for (const fn of hs) fn(payload);
    const any = this.handlers.get('*');
    if (any) for (const fn of any) fn(type, payload);
  }
}
