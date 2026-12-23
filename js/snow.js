/**
 * @file The snowflakes and the water in the globe.
 *
 * Everything is computed in the space of the globe (cm, y up from the foot of the village), where
 * the glass and the hills do not move; gravity is the one that turns. The water is simple: when the
 * glass turns, the water stays behind and carries the flakes in a whirl, then it calms down. A flake
 * that touches the snow, a roof or the glass sleeps there until something wakes it, so a globe at
 * rest costs nothing.
 */

import { turnBack } from './math.js';

export const GLASS = 5.2;
export const MIDDLE = 3.2;

const GRID = 128;            // heights.bin: points on a side
const HALF = 4.4;            // cm from the middle to the side
const INNER = GLASS - 0.07;

/** Sines from a table: the whirls need thousands of them for every picture. */
const TABLE = 2048, TURN = TABLE / (2 * Math.PI), QUARTER = TABLE / 4;
const SINES = new Float32Array(TABLE);
for (let i = 0; i < TABLE; i++) SINES[i] = Math.sin(i / TURN);
const sin = a => SINES[(a * TURN) & (TABLE - 1)];
const cos = a => SINES[(a * TURN + QUARTER) & (TABLE - 1)];

export class Snow {
  /**
   * @param {number} capacity  the largest number of flakes
   * @param {Uint8Array} heights  the surface of the scene seen from above
   */
  constructor(capacity, heights) {
    this.capacity = capacity;
    this.count = capacity;
    this.heights = heights;
    this.spots = new Float32Array(capacity * 3);
    this.speeds = new Float32Array(capacity * 3);
    this.fall = new Float32Array(capacity);
    this.phase = new Float32Array(capacity);
    this.asleep = new Uint8Array(capacity);
    this.awake = capacity;
    /** Turning speed of the water against the glass, in the space of the globe. */
    this.whirl = new Float32Array(3);
    /** How troubled the water is: 0 calm, 1 well shaken. */
    this.stir = 0;
    /** Seconds in a step; slow devices make fewer, longer ones (main.js). */
    this.pace = 1 / 60;
    this.time = 0;
    this.left = 0;
    this.down = new Float32Array([0, -1, 0]);
    this.slept = new Float32Array([0, -1, 0]);
    this.push = new Float32Array(3);
    for (let i = 0; i < capacity; i++) this.scatter(i);
  }

  /** Put a flake anywhere in the water, above the village. */
  scatter(i) {
    const k = i * 3;
    let x, y, z;
    do {
      x = (Math.random() * 2 - 1) * INNER;
      y = (Math.random() * 2 - 1) * INNER;
      z = (Math.random() * 2 - 1) * INNER;
    } while (x * x + y * y + z * z > INNER * INNER * 0.94 || y + MIDDLE < this.height(x, z) + 0.1);
    this.spots[k] = x;
    this.spots[k + 1] = y + MIDDLE;
    this.spots[k + 2] = z;
    this.speeds[k] = this.speeds[k + 1] = this.speeds[k + 2] = 0;
    this.fall[i] = 0.75 + Math.random() * 0.95;
    this.phase[i] = Math.random() * 6.28;
    this.asleep[i] = 0;
  }

  /** Height of the scene at a place, between the points of the grid. */
  height(x, z) {
    const u = (x + HALF) / (2 * HALF) * GRID - 0.5;
    const v = (z + HALF) / (2 * HALF) * GRID - 0.5;
    if (u < 0 || v < 0 || u >= GRID - 1 || v >= GRID - 1) return 0;
    const a = u | 0, b = v | 0, i = b * GRID + a, p = u - a, q = v - b, h = this.heights;
    return ((h[i] * (1 - p) + h[i + 1] * p) * (1 - q) + (h[i + GRID] * (1 - p) + h[i + GRID + 1] * p) * q) / 36;
  }

  setCount(count) {
    const before = this.count;
    this.count = Math.min(this.capacity, Math.round(count));
    for (let i = before; i < this.count; i++) this.scatter(i);
    this.wake();
  }

  wake() {
    this.asleep.fill(0);
    this.awake = this.count;
  }

  /** The glass was turned by this much (radians, space of the globe): the water stays behind. */
  turned(x, y, z, seconds) {
    const w = this.whirl, part = 0.85;
    const size = Math.sqrt(x * x + y * y + z * z);
    if (size < 1e-5) return;
    // The water already moves with the glass by a part that grows with time.
    w[0] += (-x / seconds - w[0]) * Math.min(1, seconds * 5) * part;
    w[1] += (-y / seconds - w[1]) * Math.min(1, seconds * 5) * part;
    w[2] += (-z / seconds - w[2]) * Math.min(1, seconds * 5) * part;
    this.stir = Math.min(1, this.stir + size * 0.14);
  }

  /** A jerk, in any direction (space of the globe). */
  jolt(x, y, z, stir) {
    this.push[0] += x;
    this.push[1] += y;
    this.push[2] += z;
    this.stir = Math.min(1.15, this.stir + stir);
  }

  get moving() {
    return this.awake > 0 || this.stir > 0.02;
  }

  /**
   * @param {number} seconds
   * @param {Float32Array} pose  rotation of the globe
   * @param {Float32Array} gravity  unit vector, in the space of the picture
   */
  update(seconds, pose, gravity) {
    turnBack(this.down, pose, gravity[0], gravity[1], gravity[2]);
    const d = this.down, s = this.slept;
    const w = this.whirl;
    const speed = Math.sqrt(w[0] * w[0] + w[1] * w[1] + w[2] * w[2]);
    if (d[0] * s[0] + d[1] * s[1] + d[2] * s[2] < 0.996 || this.stir > 0.3 || speed > 1.6) {
      s[0] = d[0]; s[1] = d[1]; s[2] = d[2];
      if (this.awake < this.count) this.wake();
    }
    this.left = Math.min(this.left + seconds, this.pace * 4);
    while (this.left >= this.pace) {
      this.left -= this.pace;
      if (this.moving) this.step();
    }
  }

  step() {
    const step = this.pace, p = this.spots, v = this.speeds, w = this.whirl, d = this.down, push = this.push;
    const calm = Math.exp(-step / 1.3);
    w[0] *= calm; w[1] *= calm; w[2] *= calm;
    this.stir *= Math.exp(-step / 1.5);
    this.time += step;
    const t = this.time, swirl = this.stir * 7.5, follow = Math.min(1, step * 5);
    const quiet = this.stir < 0.12 && w[0] * w[0] + w[1] * w[1] + w[2] * w[2] < 0.6;
    let awake = 0;
    for (let i = 0; i < this.count; i++) {
      if (this.asleep[i]) continue;
      awake++;
      const k = i * 3, f = this.phase[i];
      let x = p[k], y = p[k + 1] - MIDDLE, z = p[k + 2];
      const drop = this.fall[i];
      // Where the water carries it, its own fall and a small flutter.
      let a = w[1] * z - w[2] * y + d[0] * drop + sin(t * 1.7 + f) * 0.16;
      let b = w[2] * x - w[0] * z + d[1] * drop;
      let c = w[0] * y - w[1] * x + d[2] * drop + cos(t * 1.4 + f * 1.7) * 0.16;
      if (swirl > 0.05) {
        a += swirl * (sin(y * 0.9 + t * 1.9 + f * 0.5) + cos(z * 1.3 - t * 1.3));
        b += swirl * (sin(z * 1.1 + t * 1.6 + f * 0.6) + cos(x * 0.8 + t * 2.1 + f * 0.4));
        c += swirl * (sin(x * 1.2 - t * 1.7 + f * 0.5) + cos(y * 1.0 + t * 1.2));
      }
      v[k] += (a - v[k]) * follow + push[0];
      v[k + 1] += (b - v[k + 1]) * follow + push[1];
      v[k + 2] += (c - v[k + 2]) * follow + push[2];
      const ox = x, oz = z;
      x += v[k] * step;
      y += v[k + 1] * step;
      z += v[k + 2] * step;

      let rests = false;
      const far = Math.sqrt(x * x + y * y + z * z);
      if (far > INNER) {
        const nx = x / far, ny = y / far, nz = z / far;
        x = nx * INNER; y = ny * INNER; z = nz * INNER;
        const out = v[k] * nx + v[k + 1] * ny + v[k + 2] * nz;
        if (out > 0) { v[k] -= nx * out; v[k + 1] -= ny * out; v[k + 2] -= nz * out; }
        rests = nx * d[0] + ny * d[1] + nz * d[2] > 0.86;
      }
      let ground = this.height(x, z);
      if (y + MIDDLE < ground) {
        if (ground - y - MIDDLE > 0.28) {
          // It came from the side, against a wall.
          x = ox; z = oz;
          v[k] *= -0.2; v[k + 2] *= -0.2;
          ground = this.height(x, z);
        }
        if (y + MIDDLE < ground) {
          y = ground - MIDDLE;
          if (v[k + 1] < 0) v[k + 1] = 0;
          v[k] *= 0.86; v[k + 2] *= 0.86;
          rests = d[1] < -0.72;
        }
      }
      p[k] = x; p[k + 1] = y + MIDDLE; p[k + 2] = z;
      if (rests && quiet) { this.asleep[i] = 1; awake--; }
    }
    push[0] = push[1] = push[2] = 0;
    this.awake = awake;
  }
}
