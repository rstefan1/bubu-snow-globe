/**
 * @file The surprise of the evening: bells are heard, then the sleigh of Santa crosses the sky of
 * the globe, behind the church and in front of the moon. It comes back from time to time.
 */

const LENGTH = 7.5;              // seconds for the whole sky
const BELLS = 1.6;               // seconds of bells before it is seen
const AGAIN = 40;                // seconds of rest

export class Sleigh {
  /**
   * @param {import('./globe.js').Globe} globe
   * @param {import('./sound.js').Sound} sound
   * @param {() => void} wake  starts the drawing again
   */
  constructor(globe, sound, wake) {
    this.globe = globe;
    this.sound = sound;
    this.wake = wake;
    this.time = -1;
    this.timer = 0;
    this.rung = 0;
  }

  /** @param {boolean} evening @param {number} seconds  until the first flight */
  expect(evening, seconds) {
    clearTimeout(this.timer);
    if (!evening) {
      this.time = -1;
      this.globe.sleigh = null;
    } else if (this.time < 0) {
      this.timer = setTimeout(() => {
        if (document.hidden) return this.expect(true, 5);
        this.time = 0;
        this.rung = 0;
        this.wake();
      }, seconds * 1000);
    }
  }

  get flying() {
    return this.time >= 0;
  }

  update(seconds) {
    if (this.time < 0) return;
    this.time += seconds;
    const part = (this.time - BELLS) / LENGTH;
    if (part >= 1) {
      this.time = -1;
      this.globe.sleigh = null;
      return this.expect(true, AGAIN);
    }
    const x = -1.45 + 2.9 * Math.max(0, part);
    // The gallop: two shakes of the bells, close together.
    while (this.rung <= this.time) {
      const loud = Math.min(1, 0.25 + this.time / BELLS * 0.4, (LENGTH + BELLS - this.time) / 2) * (1 - 0.35 * Math.abs(x));
      this.sound.play('jingle', { level: loud, pitch: 0.96 + Math.random() * 0.08, side: Math.max(-0.7, Math.min(0.7, x * 0.6)) });
      this.sound.play('jingle', { level: loud * 0.6, pitch: 1.05 + Math.random() * 0.08, side: Math.max(-0.7, Math.min(0.7, x * 0.6)), after: 0.17 });
      this.rung += 0.44;
    }
    if (part <= 0) return;
    // An arc whose top is over the moon, with the small waves of the gallop.
    const rise = 0.5 - 0.14 * (x - 0.5) * (x - 0.5) + 0.012 * Math.sin(this.time * 14.3);
    this.globe.sleigh = { x, y: rise, lean: -0.28 * (x - 0.5) + 0.03 * Math.cos(this.time * 14.3) };
  }
}
