/**
 * @file The sounds of the game, computed here: the crystals of snow when the globe is shaken or turned
 * over, and the bells of the sleigh. No recordings, nothing to download.
 *
 * A sound is worked out once, when it is first needed, into a small buffer; playing it again costs
 * almost nothing, so old phones can do it too. The sound is on from the start when the browser allows
 * it (the page was opened by a touch on a link of the site), otherwise from the first touch or key.
 */

const KEY = 'bubu-snow-globe:sound';
const RATE = 32000;

/** Loudness; the buffers have the same peak. */
const LEVELS = { shake: 0.34, over: 0.3, back: 0.3, jingle: 0.3 };

const TAU = Math.PI * 2;

/** A sine that slides from one frequency to another while it fades. */
function tone(out, at, from, to, level, length, attack) {
  const first = Math.floor(at * RATE), count = Math.min(out.length - first, Math.floor(length * RATE));
  let angle = 0;
  for (let i = 0; i < count; i++) {
    const t = i / RATE, part = t / length;
    angle += TAU * (from * Math.pow(to / from, part)) / RATE;
    out[first + i] += Math.sin(angle) * level * Math.min(1, t / attack) * Math.exp(-5.5 * part) * Math.min(1, (1 - part) * 12);
  }
}

const between = (a, b) => a + Math.random() * (b - a);

/** Clear notes that fit together, whatever their order. */
const NOTES = [1568, 1760, 2093, 2349, 2637, 3136, 3520, 4186];

/** A crystal of snow that touches the glass. */
function crystal(out, at, frequency, level) {
  tone(out, at, frequency, frequency, level, between(0.35, 0.7), 0.002);
  tone(out, at, frequency * 2.76, frequency * 2.76, level * 0.16, 0.12, 0.001);
}

/** The snow slides from one end of the globe to the other: a run of crystals, up or down. */
function run(out, seconds, up) {
  const count = 15;
  for (let i = 0; i < count; i++) {
    const part = i / (count - 1), high = Math.round((up ? part : 1 - part) * 7);
    crystal(out, part * seconds + between(0, 0.02), NOTES[high] * 0.75, 0.2 + 0.25 * Math.sin(Math.PI * (0.15 + part * 0.7)));
  }
}

/** name: [seconds, maker] */
const SOUNDS = {
  // Crystals of snow that touch the glass: many in the rhythm of the shaking (hold.js), then fewer and
  // lower while they fall. Only clear notes that fit together; noise and bubbles would sound like water.
  shake: [2.6, out => {
    const near = (at, high, level) => crystal(out, at, NOTES[Math.max(0, Math.min(7, Math.round(high * 7 + between(-1.5, 1.5))))], level);
    for (let i = 0; i < 9; i++) {
      for (let k = 0; k < 3; k++) near(i * 0.121 + between(0, 0.045), 0.75, between(0.2, 0.42) * (0.6 + 0.4 * Math.sin((i + 1) / 10 * Math.PI)));
    }
    for (let i = 0; i < 9; i++) near(1.12 + i * 0.09 + i * i * 0.006, 0.7 - i * 0.075, 0.3 - i * 0.026);
  }],
  over: [1.7, out => run(out, 0.95, true)],
  back: [1.9, out => run(out, 1.15, false)],
  // One shake of a strap with small brass bells.
  jingle: [0.5, out => {
    for (let i = 0; i < 9; i++) {
      const f = between(3300, 6100), at = between(0, 0.045);
      tone(out, at, f, f, between(0.12, 0.3), between(0.16, 0.42), 0.001);
      tone(out, at, f * 1.51, f * 1.51, 0.09, 0.14, 0.001);
    }
  }]
};

export class Sound {
  constructor() {
    this.buffers = {};
    this.context = null;
    this.muted = false;
    this.touched = false;
    try { this.muted = window.localStorage.getItem(KEY) === 'off'; } catch (error) { /* private window */ }
    const wake = () => {
      this.touched = true;
      this.wake();
    };
    ['pointerdown', 'touchend', 'click', 'keydown'].forEach(name => window.addEventListener(name, wake, true));
    document.addEventListener('visibilitychange', () => {
      if (!this.context) return;
      if (document.hidden) this.context.suspend();
      else if (!this.muted) this.context.resume();
    });
    this.wake();
  }

  /** Starts the sound; without a touch, a click or a key the browser may keep it waiting. */
  wake() {
    if (this.muted) return;
    if (!this.context) {
      const Kind = window.AudioContext || window.webkitAudioContext;
      if (!Kind) return;
      try {
        // iPhones: be heard even with the side switch on silent, as a game.
        if (window.navigator.audioSession) window.navigator.audioSession.type = 'playback';
        this.context = new Kind();
        this.out = this.context.createDynamicsCompressor();
        this.out.connect(this.context.destination);
      } catch (error) {
        this.context = null;
        return;
      }
    }
    if (this.context.state !== 'running' && !document.hidden) this.context.resume();
  }

  /** @returns {boolean} whether the sound is on now */
  toggle() {
    this.muted = !this.muted;
    try { window.localStorage.setItem(KEY, this.muted ? 'off' : 'on'); } catch (error) { /* works without it */ }
    if (this.muted) { if (this.context) this.context.suspend(); } else this.wake();
    return !this.muted;
  }

  buffer(name) {
    if (!this.buffers[name]) {
      const [seconds, make] = SOUNDS[name];
      const samples = new Float32Array(Math.ceil(seconds * RATE));
      make(samples);
      let most = 0.001;
      for (let i = 0; i < samples.length; i++) most = Math.max(most, Math.abs(samples[i]));
      const buffer = this.context.createBuffer(1, samples.length, RATE);
      const data = buffer.getChannelData(0), last = RATE * 0.01;
      for (let i = 0; i < samples.length; i++) data[i] = samples[i] / most * Math.min(1, (samples.length - i) / last);
      this.buffers[name] = buffer;
    }
    return this.buffers[name];
  }

  /**
   * @param {string} name  one of SOUNDS
   * @param {{level?: number, pitch?: number, side?: number, after?: number}} [how]  side: -1 left, 1 right
   */
  play(name, how) {
    if (this.muted || !this.context || document.hidden) return;
    // Still waiting for the first touch: the sounds would gather and be heard all at once after it.
    if (!this.touched && this.context.state !== 'running') return;
    const { level = 1, pitch = 1, side = 0, after = 0 } = how || {};
    try {
      const source = this.context.createBufferSource(), gain = this.context.createGain();
      source.buffer = this.buffer(name);
      source.playbackRate.value = pitch;
      gain.gain.value = LEVELS[name] * level;
      source.connect(gain);
      if (side && this.context.createStereoPanner) {
        const pan = this.context.createStereoPanner();
        pan.pan.value = side;
        gain.connect(pan);
        pan.connect(this.out);
      } else gain.connect(this.out);
      source.start(this.context.currentTime + after);
    } catch (error) { /* the game goes on without this sound */ }
  }
}
