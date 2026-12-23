/**
 * @file Bubu shows, one step at a time, what can be done with the globe. A step ends when the child
 * does it; nothing disappears before it was read or done. The "?" button starts again.
 */

const TABLET = Math.min(window.screen.width, window.screen.height) >= 600;
const DEVICE = TABLET ? 'tableta' : 'telefonul';

/** @returns {{id: string, text: string, arrow?: string}[]} */
function steps(touch, motion) {
  const list = touch ? [
    { id: 'spin', arrow: 'spin', text: 'Pune degetul pe glob și trage-l <b>la stânga</b> sau <b>la dreapta</b>. Globul se învârte!' },
    { id: 'tilt', arrow: 'tilt', text: 'Acum trage degetul <b>în jos</b>, până când globul stă cu susul în jos. Apoi ridică degetul!' }
  ] : [
    { id: 'spin', arrow: 'spin', text: 'Ține apăsat pe glob și trage mouse-ul <b>la stânga</b> sau <b>la dreapta</b>. Globul se învârte!' },
    { id: 'tilt', arrow: 'tilt', text: 'Acum trage mouse-ul <b>în jos</b>, până când globul stă cu susul în jos. Apoi dă-i drumul!' }
  ];
  if (motion) {
    list.push({ id: 'motion', text: `Apasă pe <b>„Mișcă ${DEVICE}”</b>. Apoi scutură sau înclină ${DEVICE}, ca pe un glob adevărat!` });
  } else {
    list.push({ id: 'shake', text: touch ? 'Apasă pe <b>„Scutură”</b> și privește cum ninge peste sat.' : 'Apasă pe <b>„Scutură”</b> sau pe tasta <b>Spațiu</b> și privește cum ninge peste sat.' });
  }
  list.push({ id: 'near', text: touch ? 'Apasă pe <b>„Mai aproape”</b> sau depărtează două degete pe glob, ca să vezi casele de aproape.' : 'Apasă pe <b>„Mai aproape”</b> sau folosește rotița mouse-ului, ca să vezi casele de aproape.' });
  list.push({ id: 'choose', text: 'Apasă pe <b>„Decorează”</b> și alege ce punem în glob.' });
  return list;
}

const GREETINGS = ['Ce frumos ninge!', 'Învârte globul: în spatele dealului sunt alte case!', 'Aprinde luminile: alege „Seară”!', 'Și eu sunt în glob! M-ai găsit?'];

export class Hints {
  /**
   * @param {{bubble: HTMLElement, text: HTMLElement, next: HTMLElement, arrows: HTMLElement}} parts
   * @param {{touch: boolean, motion: boolean}} device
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
    if (this.step) {
      this.parts.next.hidden = false;
      this.show(this.step.text, this.step.arrow);
    } else this.say('Bravo! Acum globul este al tău. Joacă-te cum vrei!');
  }

  /** A message that closes by itself, after enough time to read it. */
  say(text) {
    this.show(text);
    this.parts.next.hidden = true;
    this.timer = setTimeout(() => this.close(), 2500 + 650 * text.split(' ').length);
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
