/**
 * @file The phone as a globe: where its bottom is, the flakes fall; shaking the phone shakes the
 * water; turning around with it turns the globe. Starts by itself. Works only on HTTPS (a rule of
 * the browsers); on iPhone and iPad only after a tap on a button and a question of Safari.
 */

const RAD = Math.PI / 180;
/** Phones are held leaning back; less than this and "down" on the screen is no longer clear. */
const FLAT = 0.3;

export class Motion {
  /**
   * @param {import('./hold.js').Hold} hold
   * @param {import('./snow.js').Snow} snow
   * @param {() => void} wake  starts the drawing again
   * @param {() => void} shaken  the phone was shaken
   * @param {() => void} found  the sensors answered for the first time
   */
  constructor(hold, snow, wake, shaken, found) {
    this.hold = hold;
    this.snow = snow;
    this.wake = wake;
    this.shaken = shaken;
    this.found = found;
    /** Whether the sensors really answer; many devices only pretend to have them. */
    this.heard = false;
    this.wish = new Float32Array([0, -1, 0]);
    this.turnRate = 0;
    this.lean = this.lean.bind(this);
    this.move = this.move.bind(this);
  }

  static get possible() {
    return 'DeviceOrientationEvent' in window && window.isSecureContext !== false &&
      window.matchMedia('(pointer: coarse)').matches;
  }

  /** Safari asks before it gives the sensors. Others may have the same question, but give them anyway. */
  static get questions() {
    return [window.DeviceOrientationEvent, window.DeviceMotionEvent].filter(kind => kind && typeof kind.requestPermission === 'function');
  }

  /** @returns {Promise<boolean>} whether a button is needed, because Safari waits for a tap */
  async start() {
    if (!Motion.possible) return false;
    this.listen();
    // Without a tap Safari refuses to ask, but it does tell when it was already allowed.
    if (!Motion.questions.length || await this.allowed()) return false;
    await this.answer();
    return !this.heard;
  }

  /** Must be called from a tap. @returns {Promise<boolean>} whether the phone really answers */
  async ask() {
    if (!await this.allowed()) return false;
    // Added again, for browsers that forget those added before the permission.
    window.removeEventListener('deviceorientation', this.lean);
    window.removeEventListener('devicemotion', this.move);
    this.listen();
    await this.answer();
    return this.heard;
  }

  /** Working sensors are heard many times in this time. */
  answer() {
    return new Promise(done => setTimeout(done, 900));
  }

  async allowed() {
    try {
      for (const kind of Motion.questions) if (await kind.requestPermission() !== 'granted') return false;
      return true;
    } catch (error) {
      return false;
    }
  }

  listen() {
    window.addEventListener('deviceorientation', this.lean);
    window.addEventListener('devicemotion', this.move);
  }

  static get angle() {
    const screen = window.screen && window.screen.orientation;
    return (screen && typeof screen.angle === 'number' ? screen.angle : window.orientation || 0) * RAD;
  }

  /** Where the ground is, seen on the screen. */
  lean(event) {
    if (event.beta === null || event.gamma === null) return;
    if (!this.heard) {
      this.heard = true;
      this.found();
    }
    const beta = event.beta * RAD, gamma = event.gamma * RAD, a = Motion.angle;
    const x = Math.cos(beta) * Math.sin(gamma), y = -Math.sin(beta), z = -Math.cos(beta) * Math.cos(gamma);
    const right = x * Math.cos(a) - y * Math.sin(a), up = x * Math.sin(a) + y * Math.cos(a);
    const flat = Math.hypot(right, up);
    if (flat < FLAT) return;
    // The normal way of holding a phone leans it back: only a part of that is kept.
    const deep = Math.max(-0.5, Math.min(0.5, (z + 0.6) * 0.5));
    const size = Math.hypot(right / flat, up / flat, deep);
    this.wish[0] = right / flat / size;
    this.wish[1] = up / flat / size;
    this.wish[2] = deep / size;
    if (!this.still) this.wake();
  }

  move(event) {
    const rate = event.rotationRate;
    if (rate && rate.alpha !== null) {
      // The part of the turn made around the vertical of the screen.
      const a = Motion.angle;
      const around = (rate.beta || 0) * Math.sin(a) + (rate.gamma || 0) * Math.cos(a);
      this.turnRate = Math.abs(around) > 4 ? around * RAD : 0;
    }
    const pull = event.acceleration;
    if (!pull || pull.x === null) return;
    const strong = Math.hypot(pull.x, pull.y, pull.z);
    if (strong > 9) {
      const part = Math.min(1, (strong - 9) / 18) * 1.6;
      this.snow.jolt((Math.random() - 0.5) * part * 2, part, (Math.random() - 0.5) * part * 2, 0.16 * part);
      if (part > 0.25) this.shaken();
      this.wake();
    }
  }

  /** Called for every frame: the water follows softly. */
  update(seconds) {
    const g = this.hold.gravity, w = this.wish, part = Math.min(1, seconds * 9);
    g[0] += (w[0] - g[0]) * part;
    g[1] += (w[1] - g[1]) * part;
    g[2] += (w[2] - g[2]) * part;
    const size = Math.hypot(g[0], g[1], g[2]);
    if (size > 0.05) { g[0] /= size; g[1] /= size; g[2] /= size; } else g[0] += 0.1;
    if (!this.hold.held) this.hold.yaw -= this.turnRate * 1.4 * seconds;
  }

  /** The room turned less than what can be seen. */
  get still() {
    const g = this.hold.gravity, w = this.wish;
    return Math.abs(g[0] - w[0]) + Math.abs(g[1] - w[1]) + Math.abs(g[2] - w[2]) < 0.01 && !this.turnRate;
  }
}
