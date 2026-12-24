// Chooses how much is drawn, from the time between two pictures. Level 0 is the full picture;
// every level after it is lighter. One slow second is a hiccup, only a few in a row count.
const PAUSE = 20, LONGEST = 600;

export class Pace {
  /** @param {number} worst  the last level @param {number} [level]  the first one */
  constructor(worst, level = 0) {
    this.worst = worst;
    this.level = level;
    this.wait = PAUSE;        // before the next try of a better level
    this.retry = this.trial = 0;
    this.skip = 0;
    this.clear();
  }

  clear() { this.time = this.pictures = this.fast = this.slow = 0; }

  /** Nothing is measured for some seconds: any device is slow while a page wakes up. */
  rest(seconds) {
    this.skip = Math.max(this.skip, seconds);
    this.clear();
  }

  /** @param {number} seconds  since the picture before @returns {boolean} the level has changed */
  measure(seconds) {
    if (!(seconds > 0) || seconds > 1) return false;        // the game was away
    this.retry = Math.max(0, this.retry - seconds);
    this.trial = Math.max(0, this.trial - seconds);
    if (this.skip > 0) { this.skip -= seconds; return false; }
    this.time += seconds;
    this.pictures++;
    if (this.time < 1 || this.pictures < 3) return false;
    const rate = this.pictures / this.time;
    this.time = this.pictures = 0;
    // Two seconds under 16 pictures or three under 27. Six above 49 or twelve above 37.
    this.slow = rate < 27 ? this.slow + (rate < 16 ? 2 : 1) : 0;
    this.fast = rate > 37 ? this.fast + (rate > 49 ? 2 : 1) : 0;
    if (this.slow >= 3 && this.level < this.worst) {
      // A better level that proved too heavy is tried again later and later.
      this.wait = this.trial ? Math.min(LONGEST, this.wait * 2) : PAUSE;
      this.retry = this.wait;
      this.trial = 0;
      this.level++;
    } else if (this.fast >= 12 && !this.retry && this.level > 0) {
      this.trial = 30;
      this.level--;
    } else return false;
    this.rest(1.5);
    return true;
  }
}
