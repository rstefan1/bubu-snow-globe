/**
 * @file Bubu shows, one step at a time, what can be done with the globe. A step ends when the child
 * does it; nothing disappears before it was read or done. The "?" button starts again.
 */

const TABLET = Math.min(window.screen.width, window.screen.height) >= 600;
const DEVICE = TABLET ? 'tableta' : 'telefonul';

/**
 * @param {boolean} touch
 * @param {() => string} motion  'on' when the phone feels how it is moved, 'button' when it must be allowed first
 * @returns {{id: string, text: string | (() => string), arrow?: string}[]}
 */
function steps(touch, motion) {
  const list = touch ? [
    { id: 'spin', arrow: 'spin', text: 'Pune degetul pe glob și trage-l <b>la stânga</b> sau <b>la dreapta</b>. Globul se învârte!' },
    { id: 'tilt', arrow: 'tilt', text: 'Acum trage degetul <b>în jos</b>, până când globul stă cu susul în jos. Apoi ridică degetul!' }
  ] : [
    { id: 'spin', arrow: 'spin', text: 'Ține apăsat pe glob și trage mouse-ul <b>la stânga</b> sau <b>la dreapta</b>. Globul se învârte!' },
    { id: 'tilt', arrow: 'tilt', text: 'Acum trage mouse-ul <b>în jos</b>, până când globul stă cu susul în jos. Apoi dă-i drumul!' }
  ];
  list.push({ id: 'shake', text: () => {
    if (motion() === 'button') return `Apasă pe <b>„Fă ${DEVICE} glob!”</b> și dă-i voie, dacă te întreabă. Apoi scutură ${DEVICE}!`;
    if (motion() === 'on') return `Scutură ${DEVICE}, ca pe un glob adevărat, sau apasă pe <b>„Scutură”</b>. Privește cum ninge peste sat!`;
    return touch ? 'Apasă pe <b>„Scutură”</b> și privește cum ninge peste sat.' : 'Apasă pe <b>„Scutură”</b> sau pe tasta <b>Spațiu</b> și privește cum ninge peste sat.';
  } });
  list.push({ id: 'near', text: touch ? 'Apasă pe <b>„Mai aproape”</b> sau depărtează două degete pe glob, ca să vezi casele de aproape.' : 'Apasă pe <b>„Mai aproape”</b> sau folosește rotița mouse-ului, ca să vezi casele de aproape.' });
  list.push({ id: 'choose', text: 'Apasă pe <b>„Decorează”</b> și alege ce punem în glob.' });
  return list;
}

const GREETINGS = ['Ce frumos ninge!', 'Învârte globul: în spatele dealului sunt alte case!', 'Aprinde luminile: alege „Seară”!', 'Și eu sunt în glob! M-ai găsit?'];

export class Hints {
  /**
   * @param {{bubble: HTMLElement, text: HTMLElement, next: HTMLElement, arrows: HTMLElement}} parts
   * @param {{touch: boolean, motion: () => string}} device
   */
  constructor(parts, device) {
    this.parts = parts;
    this.steps = steps(device.touch, device.motion);
    this.at = -1;
    this.timer = 0;
    this.greeting = 0;
    parts.next.addEventListener('click', () => this.next());
  }

  start() {
    this.at = -1;
    this.next();
  }

  get step() {
    return this.steps[this.at];
  }

  show(html, arrow) {
    clearTimeout(this.timer);
    this.parts.text.innerHTML = html;
    this.parts.bubble.hidden = false;
    this.parts.arrows.dataset.show = arrow || '';
  }

  next() {
    this.at++;
    if (this.step) this.open();
    else this.say('Bravo! Acum globul este al tău. Joacă-te cum vrei!');
  }

  open() {
    const { text, arrow } = this.step;
    this.parts.next.hidden = false;
    this.show(typeof text === 'function' ? text() : text, arrow);
  }

  /** A message that closes by itself, after enough time to read it; then the steps go on. */
  say(text) {
    this.show(text);
    this.parts.next.hidden = true;
    this.timer = setTimeout(() => this.resume(), 2500 + 650 * text.split(' ').length);
  }

  resume() {
    const step = this.step;
    if (!step) this.close();
    else if (step.finished === this.at) {
      step.finished = undefined;
      this.next();
    } else this.open();
  }

  close() {
    clearTimeout(this.timer);
    this.parts.bubble.hidden = true;
    this.parts.arrows.dataset.show = '';
  }

  /** The child did something; if it is what the step asks, go on after a moment to look at it. */
  done(id) {
    const step = this.step;
    if (!step || step.id !== id || step.finished === this.at) return;
    step.finished = this.at;
    this.parts.arrows.dataset.show = '';
    clearTimeout(this.timer);
    this.timer = setTimeout(() => {
      step.finished = undefined;
      this.next();
    }, id === 'tilt' ? 3200 : 1500);
  }

  /** Bubu was touched. */
  greet() {
    if (this.step) return;
    this.say(GREETINGS[this.greeting++ % GREETINGS.length]);
  }
}

export { DEVICE };
