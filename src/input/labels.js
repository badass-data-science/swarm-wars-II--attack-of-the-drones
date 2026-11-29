// Human-readable names for controls, written the way they are printed on the
// connected controller. Used by Flight School, menus, the HUD and the
// calibration screen, so on-screen instructions match the physical device.
//
// Styles:
//   dualAction : Logitech Dual Action (046d:c216), buttons printed 1–12
//   xbox       : any other browser "standard" gamepad (Xbox letters)
//   stick      : generic flight stick / HOTAS (buttons numbered from 1)
//   keyboard   : no controller

export function padStyle(gp) {
  if (!gp) return 'keyboard';
  if (/046d/i.test(gp.id) && /c216/i.test(gp.id)) return 'dualAction';
  if (gp.mapping === 'standard') return 'xbox';
  return 'stick';
}

// Dual Action printed button number → where it is on the controller.
const DA_WHERE = {
  1: 'left of the four right-hand buttons', 2: 'bottom of the four right-hand buttons',
  3: 'right of the four right-hand buttons', 4: 'top of the four right-hand buttons',
  5: 'upper left shoulder', 6: 'upper right shoulder', 7: 'lower left shoulder', 8: 'lower right shoulder',
  9: 'small centre button, left', 10: 'small centre button, right',
  11: 'press the left stick down until it clicks', 12: 'press the right stick down until it clicks',
};
// Browser standard-mapping index → Dual Action printed number (0–11), then D-pad (12–15).
const STD_TO_DA = [2, 3, 1, 4, 5, 6, 7, 8, 9, 10, 11, 12];
const STD_XBOX = ['A', 'B', 'X', 'Y', 'LB', 'RB', 'LT', 'RT', 'Back', 'Start', 'L3', 'R3'];
const STD_XBOX_WHERE = { L3: 'click the left stick', R3: 'click the right stick' };
const DPAD = { 12: '↑', 13: '↓', 14: '←', 15: '→' };
const STICK_AXES = { 0: 'left stick ←/→', 1: 'left stick ↑/↓', 2: 'right stick ←/→', 3: 'right stick ↑/↓' };

function dpad(style, arrow, long) {
  if (style === 'dualAction') return long ? `D-pad ${arrow} (the cross-shaped pad, upper left)` : `D-pad ${arrow}`;
  return `D-pad ${arrow}`;
}

function daButton(n, long) { return long && DA_WHERE[n] ? `button ${n} (${DA_WHERE[n]})` : `button ${n}`; }

/**
 * Label for one binding ({kind:'button'|'axis', index, dir} for buttons, or
 * {index, invert} for axes) on controller `gp`. `long` adds where to find it.
 */
export function bindingLabel(gp, b, { long = false, axis = false } = {}) {
  if (!b) return null;
  const style = padStyle(gp);
  const std = gp && gp.mapping === 'standard';
  if (axis || b.kind === undefined) {
    if ((style === 'dualAction' || style === 'xbox') && STICK_AXES[b.index]) return STICK_AXES[b.index];
    if (style === 'dualAction' && !std && (b.index === 4 || b.index === 5)) return 'D-pad';
    return `axis ${b.index + 1}`;
  }
  if (b.kind === 'axis') {
    // Firefox's broken Dual Action mapping puts D-pad up/down on axis 3 (bindings.js isFirefoxDualAction).
    if (style === 'dualAction' && std && b.index === 3 && /^046d-c216-/i.test(gp.id)) return dpad(style, b.dir < 0 ? '↑' : '↓', long);
    if (style === 'dualAction' && !std && b.index === 5) return dpad(style, b.dir < 0 ? '↑' : '↓', long);
    if (style === 'dualAction' && !std && b.index === 4) return dpad(style, b.dir < 0 ? '←' : '→', long);
    return `axis ${b.index + 1} ${b.dir > 0 ? '+' : '−'}`;
  }
  const i = b.index;
  if (std && DPAD[i]) return dpad(style, DPAD[i], long);
  if (style === 'dualAction') return daButton(std ? STD_TO_DA[i] ?? i + 1 : i + 1, long);
  if (style === 'xbox') { const n = STD_XBOX[i] ?? `button ${i + 1}`; return long && STD_XBOX_WHERE[n] ? `${n} (${STD_XBOX_WHERE[n]})` : n; }
  return `button ${i + 1}`;
}

/** Label of the control currently bound to button action `id` (null if unbound or no controller). */
export function actionLabel(input, id, opts) {
  const gp = input && input.gamepad, bd = input && input.bindings;
  if (!gp || !bd) return null;
  return bindingLabel(gp, bd.buttons[id], opts);
}

/** Label of the control currently bound to axis action `id`. */
export function axisLabel(input, id, opts = {}) {
  const gp = input && input.gamepad, bd = input && input.bindings;
  if (!gp || !bd) return null;
  return bindingLabel(gp, bd.axes[id], { ...opts, axis: true });
}

/** Label for a raw button index as reported by the browser (calibration readout). */
export function rawButtonLabel(gp, i) { return bindingLabel(gp, { kind: 'button', index: i }); }

/**
 * Controls-reference rows ([action, how]) for controller `gp` with `bindings`,
 * named as printed on that controller. Used by the main-menu reference.
 */
export function controlsRows(gp, bindings) {
  const B = (id, long = false) => bindingLabel(gp, bindings.buttons[id], { long });
  const A = (id) => bindingLabel(gp, bindings.axes[id], { axis: true });
  const pair = (a, b, sep = ' / ') => (a && b ? `${a}${sep}${b}` : a || b || '—');
  const stickName = ['dualAction', 'xbox'].includes(padStyle(gp)) ? 'Left stick' : 'Stick';
  const dpadOrders = ['squadAttack', 'squadDefend', 'squadFormUp', 'squadRecall'].map((id) => B(id));
  const orders = dpadOrders.every((x) => x && x.startsWith('D-pad'))
    ? `D-pad${padStyle(gp) === 'dualAction' ? ' (cross pad, upper left)' : ''}: ↑ attack, ↓ defend (again: screen), ← form up, → recall`
    : dpadOrders.every(Boolean) ? `${dpadOrders.join(' / ')} = attack / defend / form up / recall` : '—';
  return [
    ['Pitch / roll', `${stickName} (pull back = nose up)`],
    ['Rudder (yaw)', B('yawLeft') ? pair(B('yawLeft'), B('yawRight'), ' left / ') + ' right' : A('yaw') ? `Twist (${A('yaw')})` : '—'],
    ['Throttle', B('throttleUp') ? `${B('throttleUp')} up / ${B('throttleDown')} down (hold)` : A('throttle') ? `Slider (${A('throttle')})` : '—'],
    ['Guns / missile', pair(B('fire'), B('missile'))],
    ['Target nearest / cycle', pair(B('targetNearest'), B('targetNext'))],
    ['Afterburner', `${B('throttleUp') ? `Hold ${B('throttleUp')} at 100%, or ` : ''}${B('boost', true) || '—'}`],
    ['Head look', A('lookX') ? (A('lookX').startsWith('right stick') ? 'Right stick (springs back)' : `Hat (${A('lookX')})`) : '—'],
    ['Flight assist on/off', B('toggleAssist', true) || '—'],
    ['Wing orders', orders],
    ['Tactical map', B('toggleMap', true) || '—'],
    ['Pause / menu', B('pause', true) || '—'],
  ];
}
