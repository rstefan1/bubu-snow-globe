/**
 * @file How the globe is held: turned with the finger, the mouse or the keys, turned over, shaken,
 * and put back on the table by itself. Works out its pose; the water is told about every movement.
 */

import { CENTER } from './globe.js';
import { between, clamp, ease, rotation, turnBack } from './math.js';

const FULL = Math.PI * 2;
/** Seconds until the globe turned over by the button starts to come back. */
const BACK = 3;
const RADIUS = 5.28;             // the widest part of the foot, cm

export class Hold {
  /** @param {import('./snow.js').Snow} snow */
  constructor(snow) {
    this.snow = snow;
    this.yaw = -0.12;
    this.tilt = 0;
    this.roll = 0;
    this.spin = 0;               // radians in a second, left after the finger is lifted
    this.speedTilt = 0;
    this.speedRoll = 0;
    this.pose = rotation(new Float32Array(9), this.yaw, 0, 0);
    this.before = new Float32Array(this.pose);
    this.change = new Float32Array(9);
    this.local = new Float32Array(3);
    /** Direction of the fall in the room; the phone changes it (motion.js). */
    this.gravity = new Float32Array([0, -1, 0]);
    this.x = 0;
    this.lift = 0;
    this.raised = 0;
    this.leaning = 0;
    this.held = false;
    this.keys = { yaw: 0, tilt: 0 };
    this.shaking = 0;            // seconds left
    this.turning = null;         // {time} while the button turns it over
    this.waits = 0;
  }

  /** The finger moved by this much, in cm on the picture. */
  drag(dx, dy, seconds) {
    this.turning = null;
    this.yaw += dx * 0.24;
    this.tilt += dy * 0.24;
    const part = Math.min(1, seconds * 18);
    this.spin += (dx * 0.24 / Math.max(seconds, 0.004) - this.spin) * part;
    this.spin = clamp(this.spin, -9, 9);
  }

  grab() {
    this.held = true;
    this.spin = 0;
  }

  release() {
    this.held = false;
    this.waits = 0.12;
  }

  shake() {
    if (this.turning) return;
    this.shaking = 1.1;
  }

  turnOver() {
    if (this.turning || this.held) return;
    this.shaking = 0;
    this.turning = { time: 0, from: this.roll };
  }

  /** Turned over by the button and now on its way back. */
  get returning() {
    return Boolean(this.turning) && this.turning.time >= BACK;
  }

  /** Nothing moves any more. */
  get still() {
    return !this.held && !this.turning && this.shaking <= 0 && !this.keys.yaw && !this.keys.tilt &&
      Math.abs(this.spin) < 0.004 && Math.abs(this.tilt) < 0.001 && Math.abs(this.roll) < 0.001 && this.raised < 0.002;
  }

  update(seconds) {
    if (this.keys.yaw) this.spin += (this.keys.yaw * 2.4 - this.spin) * Math.min(1, seconds * 6);
    if (this.keys.tilt) {
      this.tilt += this.keys.tilt * 2.1 * seconds;
      this.waits = 0.12;
    }
    if (!this.held) {
      this.yaw += this.spin * seconds;
      if (!this.keys.yaw) this.spin *= Math.exp(-seconds / 0.9);
    } else if (seconds > 0) {
      this.spin *= Math.exp(-seconds / 0.08);
    }

    if (this.turning) this.follow(seconds);
    else if (!this.held && !this.keys.tilt) {
      this.waits -= seconds;
      if (this.waits < 0) this.standUp(seconds);
    }

    let wobble = 0;
    this.x = 0;
    if (this.shaking > 0) {
      this.shaking -= seconds;
      const t = 1.1 - this.shaking, strong = ease(0, 0.12, t) * ease(0, 0.3, this.shaking);
      this.x = Math.sin(t * 26) * 0.75 * strong;
      wobble = Math.sin(t * 26 + 0.9) * 0.16 * strong;
      const k = Math.cos(t * 26) * strong;
      turnBack(this.local, this.pose, k * 1.1, Math.abs(k) * 0.9, k * 0.35);
      this.snow.jolt(this.local[0], this.local[1], this.local[2], seconds * 2.6 * strong);
    }

    this.before.set(this.pose);
    rotation(this.pose, this.yaw, this.tilt, this.roll + wobble);
    this.tellWater(seconds);
    this.raise(seconds);
  }

  /** The button: over, a short wait for the snow to gather at the top, and back. */
  follow(seconds) {
    const step = this.turning;
    step.time += seconds;
    const over = ease(0, 1.0, step.time), back = ease(BACK, BACK + 1.2, step.time);
    this.roll = step.from + (Math.PI - step.from) * over + Math.PI * back;
    this.tilt *= Math.exp(-seconds * 6);
    if (step.time >= BACK + 1.2) {
      this.roll = 0;
      this.turning = null;
    }
  }

  /** A soft spring towards the nearest upright position. */
  standUp(seconds) {
    this.tilt -= Math.round(this.tilt / FULL) * FULL;
    this.roll -= Math.round(this.roll / FULL) * FULL;
    const pull = 16, brake = 7.4;
    this.speedTilt += (-this.tilt * pull - this.speedTilt * brake) * seconds;
    this.speedRoll += (-this.roll * pull - this.speedRoll * brake) * seconds;
    this.speedTilt = clamp(this.speedTilt, -4.2, 4.2);
    this.tilt += this.speedTilt * seconds;
    this.roll += this.speedRoll * seconds;
    if (Math.abs(this.tilt) + Math.abs(this.speedTilt) < 0.002) this.tilt = this.speedTilt = 0;
    if (Math.abs(this.roll) + Math.abs(this.speedRoll) < 0.002) this.roll = this.speedRoll = 0;
  }

  /** The turn made in this frame, seen from the globe. */
  tellWater(seconds) {
    const c = between(this.change, this.before, this.pose);
    this.snow.turned((c[5] - c[7]) / 2, (c[6] - c[2]) / 2, (c[1] - c[3]) / 2, Math.max(seconds, 1 / 120));
  }

  /** Keep the globe above the table: its foot needs room when it leans. */
  raise(seconds) {
    const lean = Math.acos(clamp(this.pose[4], -1, 1));
    const need = Math.max(5.2, CENTER * Math.cos(lean) + RADIUS * Math.sin(lean)) - CENTER;
    const wish = (this.shaking > 0 || (this.held && lean > 0.05) ? 0.5 : 0) + (lean > 0.02 ? 0.35 * ease(0.02, 0.6, lean) : 0);
    this.raised += (wish - this.raised) * Math.min(1, seconds * 7);
    if (this.raised < 0.002 && !wish) this.raised = 0;
    this.lift = need + this.raised;
    this.leaning = ease(0, 0.6, lean);
  }

  /** How far it is pushed back, to stay in the picture while it leans. */
  get away() {
    return this.leaning * 11;
  }
}
