// Turns InputManager state into Ship controls for the player's fighter.
import { emptyControls } from './Ship.js';
import { clamp } from '../core/math.js';

/**
 * The player's fighter: stick axes pass straight through; throttle is absolute (throttle axis) or integrated
 * at 0.7 per second (buttons or a rate axis); the afterburner burns fuel and forces full throttle.
 */
export class PlayerController {
  constructor(input) {
    this.input = input;
    this.controls = emptyControls();
    this.throttle = 0.35;
    this.boostFuel = 100;
    this.boostMax = 100;
    this.boostCfg = null;
    this.enabled = true;
    this.fullHold = 0; // seconds throttle-up held at 100% (→ afterburner, Ace Combat-style)
  }

  /** Build this tick's controls from the input state (all neutral while disabled, e.g. in menus). */
  update(ship, dt) {
    const i = this.input, c = this.controls;
    if (!this.enabled) { c.pitch = c.yaw = c.roll = 0; c.firePrimary = c.fireSecondary = false; c.boost = false; c.throttle = this.throttle; return c; }
    if (i.axes.throttle !== null && i.throttleMoved) this.throttle = i.axes.throttle;
    let rate = (i.isDown('throttleUp') ? 1 : 0) - (i.isDown('throttleDown') ? 1 : 0) + (i.axes.throttleRate || 0);
    this.throttle = clamp(this.throttle + rate * 0.7 * dt, 0, 1);
    if (i.isDown('throttleCut')) this.throttle = 0;

    c.pitch = i.axes.pitch; c.yaw = i.axes.yaw; c.roll = i.axes.roll;
    c.throttle = this.throttle;

    // Holding throttle-up at 100% engages the afterburner (as in console fighter games).
    this.fullHold = i.isDown('throttleUp') && this.throttle >= 0.999 ? this.fullHold + dt : 0;
    // Boost consumes fuel; it forces full throttle while active.
    const bc = this.boostCfg;
    const wantBoost = (i.isDown('boost') || this.fullHold > 0.25) && this.boostFuel > 1;
    if (wantBoost) { this.boostFuel = Math.max(0, this.boostFuel - bc.drain * dt); c.throttle = 1; }
    else this.boostFuel = Math.min(this.boostMax, this.boostFuel + bc.regen * dt);
    c.boost = wantBoost;

    c.firePrimary = i.isDown('fire');
    c.fireSecondary = i.isDown('missile');
    return c;
  }
}
