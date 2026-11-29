// Action definitions and default controller bindings, persisted per device id.

export const AXIS_ACTIONS = [
  { id: 'pitch', label: 'Pitch (nose up / down)' },
  { id: 'roll', label: 'Roll' },
  { id: 'yaw', label: 'Yaw (rudder / stick twist)' },
  { id: 'throttle', label: 'Throttle (absolute axis / slider)', throttle: true },
  { id: 'throttleRate', label: 'Throttle up/down (centered stick)' },
  { id: 'lookX', label: 'Head look left/right' },
  { id: 'lookY', label: 'Head look up/down' },
];

// `future: true` actions are reserved for the drone swarm and are not wired yet.
export const BUTTON_ACTIONS = [
  { id: 'fire', label: 'Fire lasers' },
  { id: 'missile', label: 'Fire missile' },
  { id: 'targetNearest', label: 'Target nearest to crosshair' },
  { id: 'targetNext', label: 'Cycle targets' },
  { id: 'boost', label: 'Boost / afterburner' },
  { id: 'yawLeft', label: 'Rudder left' },
  { id: 'yawRight', label: 'Rudder right' },
  { id: 'toggleAssist', label: 'Toggle flight assist' },
  { id: 'throttleUp', label: 'Throttle up' },
  { id: 'throttleDown', label: 'Throttle down' },
  { id: 'throttleCut', label: 'Cut throttle' },
  { id: 'pause', label: 'Pause / menu' },
  { id: 'toggleMap', label: 'Tactical map' },
  { id: 'toggleScope', label: 'Control-loop scope' },
  { id: 'cyclePolicy', label: 'Next screen policy (study with policy switching)' },
  { id: 'squadAttack', label: 'Squad: attack my target', future: true },
  { id: 'squadDefend', label: 'Squad: defend me', future: true },
  { id: 'squadFormUp', label: 'Squad: form up', future: true },
  { id: 'squadRecall', label: 'Squad: recall', future: true },
];

// Keyboard bindings (KeyboardEvent.code). Not remappable in the UI yet.
export const KEYBOARD = {
  fire: ['Space'],
  missile: ['KeyF'],
  targetNearest: ['KeyR'],
  targetNext: ['KeyT'],
  boost: ['ShiftLeft', 'ShiftRight', 'Tab'],
  toggleAssist: ['KeyV'],
  throttleUp: ['KeyW'],
  throttleDown: ['KeyS'],
  throttleCut: ['KeyX'],
  pause: ['Escape', 'KeyP'],
  toggleMap: ['KeyM'], toggleScope: ['F3'], cyclePolicy: ['KeyC'],
  yawLeft: ['KeyA'], yawRight: ['KeyD'],
  squadAttack: ['Digit1'], squadDefend: ['Digit2'], squadFormUp: ['Digit3'], squadRecall: ['Digit4'],
  // Digital axes, flight-sim convention: arrows = stick (up = nose down).
  pitchUp: ['ArrowDown'], pitchDown: ['ArrowUp'],
  rollLeft: ['ArrowLeft', 'KeyQ'], rollRight: ['ArrowRight', 'KeyE'],
};

const ax = (index, extra = {}) => ({ index, invert: false, deadzone: 0.08, expo: 0.25, ...extra });
const btn = (index) => ({ kind: 'button', index });
const dir = (index, d) => ({ kind: 'axis', index, dir: d });

/**
 * Generic USB flight stick / HOTAS (mapping === ''). Sim convention: stick
 * X/Y = roll/pitch (pull back = nose up), twist = rudder, slider = throttle,
 * trigger = guns, thumb = missile, hat = head look (Linux exposes it as axes).
 */
function joystickDefaults() {
  return {
    axes: {
      pitch: ax(1, { deadzone: 0.05 }), roll: ax(0, { deadzone: 0.05 }), yaw: ax(2, { deadzone: 0.1 }),
      throttle: { index: 3, invert: true, deadzone: 0.03 }, throttleRate: null,
      lookX: ax(4, { deadzone: 0.3, expo: 0 }), lookY: ax(5, { deadzone: 0.3, expo: 0 }),
    },
    buttons: {
      fire: btn(0), missile: btn(1), targetNearest: btn(2), targetNext: btn(3),
      boost: btn(4), toggleAssist: btn(5), yawLeft: null, yawRight: null,
      throttleUp: null, throttleDown: null, throttleCut: null, pause: btn(9),
      toggleMap: btn(11), toggleScope: null, cyclePolicy: btn(12),
      squadAttack: btn(6), squadDefend: btn(7), squadFormUp: btn(8), squadRecall: btn(10),
    },
  };
}

/**
 * Twin-stick fighter layout (Ace Combat-style, the convention console flight
 * players expect). Left stick pitch/roll, bumpers rudder, triggers throttle,
 * right stick head look, face buttons weapons/targeting, L3 afterburner,
 * R3 flight assist, Back tactical map, D-pad wing (squad) commands.
 * Standard indices: 0 A, 1 B, 2 X, 3 Y, 4 LB, 5 RB, 6 LT, 7 RT, 8 Back,
 * 9 Start, 10 L3, 11 R3, 12-15 D-pad up/down/left/right.
 */
function standardDefaults() {
  return {
    axes: {
      pitch: ax(1), roll: ax(0), yaw: null, throttle: null, throttleRate: null,
      lookX: ax(2, { deadzone: 0.15, expo: 0 }), lookY: ax(3, { deadzone: 0.15, expo: 0 }),
    },
    buttons: {
      fire: btn(0), missile: btn(1), targetNearest: btn(2), targetNext: btn(3),
      yawLeft: btn(4), yawRight: btn(5), throttleDown: btn(6), throttleUp: btn(7),
      toggleMap: btn(8), pause: btn(9), boost: btn(10), toggleAssist: btn(11), throttleCut: null, toggleScope: null,
      cyclePolicy: null,   // every standard button is taken; bind it in Controls & calibration
      squadAttack: btn(12), squadDefend: btn(13), squadFormUp: btn(14), squadRecall: btn(15),
    },
  };
}

/**
 * Logitech Dual Action (046d:c216) when the browser does NOT apply the
 * standard mapping (e.g. Firefox on Linux). Same layout as above by physical
 * position. Raw: axes 0/1 left stick, 2/3 right stick, 4/5 D-pad; buttons
 * 0 "1"(left) 1 "2"(bottom) 2 "3"(right) 3 "4"(top) 4 LB 5 RB 6 LT 7 RT
 * 8 "9"(back) 9 "10"(start) 10 L3 11 R3.
 */
function dualActionRawDefaults() {
  return {
    axes: {
      pitch: ax(1), roll: ax(0), yaw: null, throttle: null, throttleRate: null,
      lookX: ax(2, { deadzone: 0.15, expo: 0 }), lookY: ax(3, { deadzone: 0.15, expo: 0 }),
    },
    buttons: {
      fire: btn(1), missile: btn(2), targetNearest: btn(0), targetNext: btn(3),
      yawLeft: btn(4), yawRight: btn(5), throttleDown: btn(6), throttleUp: btn(7),
      toggleMap: btn(8), pause: btn(9), boost: btn(10), toggleAssist: btn(11), throttleCut: null, toggleScope: null,
      cyclePolicy: null,   // every button is taken; bind it in Controls & calibration
      squadAttack: dir(5, -1), squadDefend: dir(5, 1), squadFormUp: dir(4, -1), squadRecall: dir(4, 1),
    },
  };
}

/**
 * Firefox reports the Logitech Dual Action (id "046d-c216-…") with the standard mapping but a broken
 * remap: D-pad up/down arrives on axis 3 (where the right stick's up/down belongs), and D-pad left/right
 * and the right stick's up/down are not passed on at all. Chrome maps this controller correctly.
 */
export function isFirefoxDualAction(gamepad) {
  return !!gamepad && gamepad.mapping === 'standard' && /^046d-c216-/i.test(gamepad.id);
}

/** Warning to show for a controller whose browser mapping is known to be broken (null if none). */
export function mappingWarning(gamepad) {
  return isFirefoxDualAction(gamepad)
    ? 'Firefox maps this controller incompletely: D-pad left/right and right-stick up/down are missing. D-pad up/down give attack and defend; use keys 3 and 4 (or bind buttons) for form up and recall, or use Chrome/Chromium for full support.'
    : null;
}

/**
 * Logitech Dual Action under Firefox's broken standard mapping (see isFirefoxDualAction): the standard
 * layout, but squad attack / defend on D-pad up / down (axis 3), no default for form up / recall, and head
 * look up/down off (axis 3 is the D-pad, not the right stick).
 */
function firefoxDualActionDefaults() {
  const d = standardDefaults();
  d.axes.lookY = null;
  Object.assign(d.buttons, { squadAttack: dir(3, -1), squadDefend: dir(3, 1), squadFormUp: null, squadRecall: null });
  return d;
}

export function profileName(gamepad) {
  if (!gamepad) return 'keyboard/mouse';
  if (isFirefoxDualAction(gamepad)) return 'Logitech Dual Action (Firefox, partial mapping)';
  if (gamepad.mapping === 'standard') return 'standard gamepad (twin-stick)';
  if (/046d/i.test(gamepad.id) && /c216/i.test(gamepad.id)) return 'Logitech Dual Action (raw)';
  return 'generic flight stick';
}

export function defaultBindings(gamepad) {
  if (isFirefoxDualAction(gamepad)) return firefoxDualActionDefaults();
  if (gamepad && gamepad.mapping === 'standard') return standardDefaults();
  if (gamepad && /046d/i.test(gamepad.id) && /c216/i.test(gamepad.id)) return dualActionRawDefaults();
  return joystickDefaults();
}

const key = (id) => `starfighter.bindings.${id}`;

export function loadBindings(gamepad) {
  const defaults = defaultBindings(gamepad);
  try {
    const raw = localStorage.getItem(key(gamepad.id));
    if (!raw) return defaults;
    const saved = JSON.parse(raw);
    // Merge so newly added actions get defaults.
    const merged = {
      axes: { ...defaults.axes, ...(saved.axes || {}) },
      buttons: { ...defaults.buttons, ...(saved.buttons || {}) },
    };
    // Firefox's Dual Action never sends standard D-pad buttons 12–15: bindings saved on them are dead, so
    // they fall back to this profile's defaults (D-pad up/down on axis 3).
    if (isFirefoxDualAction(gamepad)) {
      for (const [id, b] of Object.entries(merged.buttons)) {
        if (b && b.kind === 'button' && b.index >= 12 && b.index <= 15) merged.buttons[id] = defaults.buttons[id] ?? null;
      }
    }
    return merged;
  } catch {
    return defaults;
  }
}

export function saveBindings(gamepadId, bindings) {
  try { localStorage.setItem(key(gamepadId), JSON.stringify(bindings)); } catch { /* storage unavailable */ }
}

export function clearBindings(gamepadId) {
  try { localStorage.removeItem(key(gamepadId)); } catch { /* storage unavailable */ }
}
