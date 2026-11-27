// Pure functions for shaping raw controller values. Unit-tested in tests/.

export function applyDeadzone(v, dz) {
  const a = Math.abs(v);
  if (a <= dz) return 0;
  return Math.sign(v) * Math.min(1, (a - dz) / (1 - dz));
}

/** Blend of linear and cubic response; expo 0 = linear, 1 = fully cubic. */
export function applyExpo(v, expo) {
  return v * (1 - expo) + v * v * v * expo;
}

/** Centered axis (stick) -> -1..1 with invert, deadzone, expo and scale. */
export function shapeAxis(raw, opts = {}) {
  const { invert = false, deadzone = 0.06, expo = 0.25, scale = 1 } = opts;
  let v = Number.isFinite(raw) ? raw : 0;
  if (invert) v = -v;
  v = applyExpo(applyDeadzone(v, deadzone), expo) * scale;
  return Math.max(-1, Math.min(1, v));
}

/** Throttle/slider axis (-1..1 raw) -> 0..1, with small deadzones at both ends. */
export function shapeThrottle(raw, opts = {}) {
  const { invert = false, deadzone = 0.03 } = opts;
  let v = Number.isFinite(raw) ? raw : 0;
  if (invert) v = -v;
  v = (v + 1) / 2;
  if (v <= deadzone) return 0;
  if (v >= 1 - deadzone) return 1;
  return (v - deadzone) / (1 - 2 * deadzone);
}

/**
 * Read a "button" binding from a Gamepad. A button binding may be a real
 * button ({kind:'button', index}) or an axis direction ({kind:'axis', index,
 * dir:+1|-1}), which is how many Linux drivers expose hat switches.
 * Returns a 0..1 value.
 */
export function readButtonBinding(gp, b) {
  if (!gp || !b) return 0;
  if (b.kind === 'button') {
    const btn = gp.buttons[b.index];
    if (!btn) return 0;
    return btn.pressed ? Math.max(btn.value, 1) : btn.value;
  }
  if (b.kind === 'axis') {
    const v = gp.axes[b.index];
    if (!Number.isFinite(v)) return 0;
    const d = v * (b.dir || 1);
    return d > 0.5 ? 1 : 0;
  }
  return 0;
}
