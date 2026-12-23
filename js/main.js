/**
 * @file Starts the game: loads the files, connects the globe, the water, the hands and the panel,
 * and runs the loop. The loop stops by itself when nothing moves, so the page rests with the globe.
 */

import { Globe } from './globe.js';
import { Hints, DEVICE } from './hints.js';
import { Hold } from './hold.js';
import { clamp } from './math.js';
import { Motion } from './motion.js';
import { buildOptions, readChoices } from './options.js';
import { AMOUNTS, FLAKES, SCENES } from './scenes.js';
import { Snow } from './snow.js';
import { Stage } from './stage.js';

const $ = id => document.getElementById(id);
const TOUCH = window.matchMedia('(pointer: coarse)').matches;
const params = new URLSearchParams(window.location.search);

/** Old or small devices get smaller pictures and fewer flakes from the start. */
const WEAK = params.has('slab') || navigator.deviceMemory <= 2 || navigator.hardwareConcurrency <= 2;
const FLAKES_MOST = WEAK ? 900 : TOUCH ? 2000 : 2800;
const PIXELS_MOST = WEAK ? 0.7e6 : 2.4e6;

const choices = readChoices();
const scene = SCENES.find(item => item.id === choices.scene);
const evening = () => choices.light === 'evening';

let globe, snow, hold, stage, motion, hints;
let running = false, last = 0, idle = 0, lightTarget = evening() ? 1 : 0;

// --- files ----------------------------------------------------------------------------------------

function picture(url) {
  return new Promise((done, fail) => {
    const image = new Image();
    image.onload = () => done(image);
    image.onerror = () => fail(new Error(url));
    image.src = url;
  });
}

function bytes(url) {
  return fetch(url).then(answer => {
    if (!answer.ok) throw new Error(url);
    return answer.arrayBuffer();
  });
}

/** Black, for models without lamps. */
function blackPicture() {
  const canvas = document.createElement('canvas');
  canvas.width = canvas.height = 2;
  const pen = canvas.getContext('2d');
  pen.fillRect(0, 0, 2, 2);
  return canvas;
}

async function load() {
  const most = globe.gl.getParameter(globe.gl.MAX_TEXTURE_SIZE);
  const small = WEAK || most < 4096 ? '-small' : '';
  const folder = scene.folder;
  const files = [
    bytes(folder + 'heights.bin').then(data => { snow = new Snow(FLAKES_MOST, new Uint8Array(data)); }),
    bytes(folder + 'village.bin').then(data => globe.addModel('scene', data)),
    bytes(folder + 'extras.bin').then(data => globe.addModel('extras', data)),
    bytes('assets/base.bin').then(data => globe.addModel('base', data)),
    picture(`${folder}village-day${small}.jpg`).then(image => globe.addTexture('sceneDay', image)),
    picture(`${folder}village-lamps${small}.jpg`).then(image => globe.addTexture('sceneLamps', image)),
    picture(`${folder}extras-day${small}.jpg`).then(image => globe.addTexture('extrasDay', image)),
    picture(`${folder}extras-lamps${small}.jpg`).then(image => globe.addTexture('extrasLamps', image)),
    picture('assets/base.jpg').then(image => globe.addTexture('base', image)),
    picture('assets/reflections.jpg').then(image => globe.addTexture('mirror', image, true)),
    picture('assets/backdrop.jpg').then(image => globe.addTexture('room', image))
  ];
  globe.addTexture('black', blackPicture());
  let ready = 0;
  const bar = $('loading-bar');
  files.forEach(file => file.then(() => { bar.style.transform = `scaleX(${++ready / files.length})`; }, () => {}));
  await Promise.all(files);
}

// --- the room -------------------------------------------------------------------------------------

/** The evening pictures are loaded only when they are needed, and before they are shown. */
function dressRoom() {
  const root = document.documentElement;
  const night = evening();
  const shape = stage.shape;
  const day = $('room-day'), dark = $('room-evening');
  const show = (image, url) => {
    if (image.getAttribute('src') !== url) image.src = url;
  };
  show(day, `assets/table-${shape}.jpg`);
  if (night) {
    show(dark, `assets/table-${shape}-evening.jpg`);
    show($('bubu-evening'), 'assets/bubu-evening' + (webp ? '.webp' : '.png'));
  }
  root.dataset.light = choices.light;
}

let webp = true;

function applyChoice(what) {
  if (what === 'extras') globe.shown = scene.extras.map(extra => choices.extras[extra.id]);
  if (what === 'flakes') globe.setFlakes(snow, FLAKES.find(item => item.id === choices.flakes).shades);
  if (what === 'amount') snow.setCount(FLAKES_MOST * AMOUNTS.find(item => item.id === choices.amount).part);
  if (what === 'light') {
    lightTarget = evening() ? 1 : 0;
    dressRoom();
  }
  if (what === 'scene') window.location.reload();
  start();
}

// --- the loop -------------------------------------------------------------------------------------

const speed = { sum: 0, frames: 0, skip: 30, lowest: WEAK ? 0.6 : 0.75 };

/** Too slow for a second: draw fewer pixels. It never goes up again, so the picture does not jump. */
function watchSpeed(seconds) {
  if (speed.skip > 0) { speed.skip--; return; }
  speed.sum += seconds;
  if (++speed.frames < 45) return;
  const mean = speed.sum / speed.frames;
  speed.sum = speed.frames = 0;
  if (mean > 0.026 && stage.density > speed.lowest) {
    stage.density = Math.max(speed.lowest, stage.density * 0.78);
    speed.skip = 20;
    stage.arrange();
  }
}

function draw(now) {
  globe.draw(hold.pose, hold.x, hold.lift, hold.raised, hold.away, snow, now / 1000);
}

function frame(now) {
  if (!running) return;
  const gone = (now - last) / 1000;
  last = now;
  // After a pause (another tab) the first step must be small.
  const seconds = clamp(gone, 0.001, 0.05);
  if (gone < 0.2) watchSpeed(gone);
  motion.update(seconds);
  hold.update(seconds);
  snow.update(seconds, hold.pose, hold.gravity);
  globe.evening += clamp(lightTarget - globe.evening, -seconds * 1.4, seconds * 1.4);
  draw(now);
  if (Math.abs(hold.tilt) > 2.1 && hold.held) hints.done('tilt');

  const still = hold.still && motion.still && !snow.moving && globe.evening === lightTarget;
  idle = still ? idle + 1 : 0;
  if (idle > 5) {
    running = false;
    twinkle();
  } else window.requestAnimationFrame(frame);
}

/** Only the little lamps of the tree move: ten pictures in a second are enough. */
let twinkling = 0;
function twinkle() {
  clearTimeout(twinkling);
  const lamps = scene.extras.some(extra => extra.id === 'tree' && choices.extras.tree);
  if (running || !lamps || document.hidden) return;
  twinkling = setTimeout(() => {
    if (running) return;
    draw(window.performance.now());
    twinkle();
  }, WEAK ? 250 : 100);
}

function start() {
  idle = 0;
  if (running || !snow || document.hidden) return;
  running = true;
  last = window.performance.now();
  speed.skip = Math.max(speed.skip, 8);
  window.requestAnimationFrame(frame);
}

// --- hands ----------------------------------------------------------------------------------------

/** iPhones and iPads before iOS 13 know only touches: tell them as the newer pointer events. */
function speakPointer(area) {
  const names = { touchstart: 'pointerdown', touchmove: 'pointermove', touchend: 'pointerup', touchcancel: 'pointercancel' };
  Object.keys(names).forEach(name => area.addEventListener(name, event => {
    event.preventDefault();
    for (let i = 0; i < event.changedTouches.length; i++) {
      const touch = event.changedTouches[i], told = new Event(names[name]);
      Object.assign(told, { pointerId: touch.identifier, pointerType: 'touch', button: 0, clientX: touch.clientX, clientY: touch.clientY });
      area.dispatchEvent(told);
    }
  }, { passive: false }));
}

/** Does this browser leave spaces between the parts of a row? */
function checkGap() {
  const row = document.createElement('div');
  row.style.cssText = 'display:flex;flex-direction:column;row-gap:1px;position:absolute;visibility:hidden';
  row.appendChild(document.createElement('i'));
  row.appendChild(document.createElement('i'));
  document.body.appendChild(row);
  document.documentElement.classList.toggle('no-gap', row.scrollHeight !== 1);
  document.body.removeChild(row);
}

function listenToHands() {
  const area = $('hand');
  let finger = null, x = 0, y = 0, time = 0, turned = 0;

  if (!window.PointerEvent) speakPointer(area);
  area.addEventListener('pointerdown', event => {
    if (finger !== null || (event.pointerType === 'mouse' && event.button !== 0) || !stage.onGlobe(event.clientX, event.clientY)) return;
    finger = event.pointerId;
    try { area.setPointerCapture(finger); } catch (error) { /* already lifted */ }
    x = event.clientX; y = event.clientY; time = event.timeStamp; turned = 0;
    hold.grab();
    area.classList.add('is-holding');
    start();
    event.preventDefault();
  });
  area.addEventListener('pointermove', event => {
    if (event.pointerId !== finger) {
      if (finger === null && event.pointerType === 'mouse') {
        const over = stage.onGlobe(event.clientX, event.clientY);
        if (over !== area.classList.contains('is-over')) area.classList.toggle('is-over', over);
      }
      return;
    }
    const dx = (event.clientX - x) / stage.scale, dy = (event.clientY - y) / stage.scale;
    hold.drag(dx, dy, Math.max(0.001, (event.timeStamp - time) / 1000));
    x = event.clientX; y = event.clientY; time = event.timeStamp;
    turned += Math.abs(dx);
    if (turned > 5) hints.done('spin');
    start();
  });
  const up = event => {
    if (event.pointerId !== finger) return;
    finger = null;
    hold.release();
    area.classList.remove('is-holding');
    start();
  };
  ['pointerup', 'pointercancel', 'lostpointercapture'].forEach(name => area.addEventListener(name, up));
  // Older iPads scroll the page in spite of touch-action.
  area.addEventListener('touchmove', event => event.preventDefault(), { passive: false });

  const keys = { ArrowLeft: ['yaw', -1], ArrowRight: ['yaw', 1], ArrowUp: ['tilt', -1], ArrowDown: ['tilt', 1] };
  window.addEventListener('keydown', event => {
    if (event.ctrlKey || event.metaKey || event.altKey) return;
    const inPanel = event.target.closest && event.target.closest('#panel');
    if (event.key === 'Escape') return openPanel(false);
    if (inPanel) return;
    const key = keys[event.key];
    if (key) {
      hold.keys[key[0]] = key[1];
      event.preventDefault();
      start();
    } else if (event.key === ' ' && !event.repeat && !(event.target.closest && event.target.closest('button, a'))) {
      event.preventDefault();
      shake();
    }
  });
  window.addEventListener('keyup', event => {
    const key = keys[event.key];
    if (!key) return;
    if (hold.keys[key[0]] === key[1]) hold.keys[key[0]] = 0;
    if (key[0] === 'yaw') hints.done('spin');
    else if (Math.abs(hold.tilt) > 1.6) hints.done('tilt');
  });
  window.addEventListener('blur', () => { hold.keys.yaw = hold.keys.tilt = 0; });
}

function shake() {
  hold.shake();
  hints.done('shake');
  start();
}

function openPanel(open) {
  const panel = $('panel');
  if (open === !panel.hidden) return;
  panel.hidden = !open;
  $('decorate').setAttribute('aria-expanded', String(open));
  document.documentElement.classList.toggle('has-panel', open);
  stage.arrange();
  start();
  if (open) {
    hints.done('choose');
    $('panel-close').focus({ preventScroll: true });
  } else $('decorate').focus({ preventScroll: true });
}

function connectButtons() {
  $('shake').addEventListener('click', shake);
  $('over').addEventListener('click', () => { hold.turnOver(); start(); });
  $('decorate').addEventListener('click', () => openPanel($('panel').hidden));
  $('panel-close').addEventListener('click', () => openPanel(false));
  $('help').addEventListener('click', () => { openPanel(false); hints.start(); });
  $('bubu').addEventListener('click', () => {
    const body = $('bubu');
    body.classList.remove('is-hopping');
    void body.offsetWidth;
    body.classList.add('is-hopping');
    hints.greet();
  });

  const button = $('motion');
  button.hidden = !Motion.possible;
  button.querySelector('span').textContent = `Mișcă ${DEVICE}`;
  button.addEventListener('click', async () => {
    if (motion.on) {
      motion.stop();
      button.setAttribute('aria-pressed', 'false');
      return start();
    }
    button.disabled = true;
    const answers = await motion.start();
    button.disabled = false;
    button.setAttribute('aria-pressed', String(answers));
    if (answers) hints.done('motion');
    else {
      button.hidden = true;
      hints.steps = hints.steps.filter(step => step.id !== 'motion');
      hints.say('Aici nu merge mișcarea. Învârte globul cu degetul!');
    }
    start();
  });
}

// --- start ----------------------------------------------------------------------------------------

function apologize(error) {
  if (window.console) console.error(error);
  $('loading').hidden = true;
  $('sorry').hidden = false;
}

async function begin() {
  checkGap();
  const canvas = $('globe');
  try {
    globe = new Globe(canvas);
    stage = new Stage({ room: $('room'), canvas, bubu: $('bubu'), nav: document.querySelector('nav'), panel: $('panel'), root: document.documentElement }, globe);
    const density = () => {
      const wish = Math.min(window.devicePixelRatio || 1, WEAK ? 1.25 : 2);
      const area = window.innerWidth * window.innerHeight * 0.75;
      return Math.min(wish, Math.sqrt(PIXELS_MOST / area));
    };
    stage.density = density();
    stage.onShape = dressRoom;
    stage.arrange();
    await load();
  } catch (error) {
    return apologize(error);
  }

  hold = new Hold(snow);
  motion = new Motion(hold, snow, start);
  hints = new Hints({ bubble: $('bubble'), text: $('bubble-text'), next: $('bubble-next'), arrows: $('arrows') }, { touch: TOUCH, motion: Motion.possible });
  globe.evening = lightTarget;
  ['extras', 'flakes', 'amount', 'light'].forEach(applyChoice);
  buildOptions($('choices'), choices, applyChoice);
  listenToHands();
  connectButtons();

  let waiting = 0;
  const resize = () => {
    if (waiting) return;
    waiting = window.requestAnimationFrame(() => {
      waiting = 0;
      stage.arrange();
      draw(window.performance.now());
    });
  };
  window.addEventListener('resize', resize);
  window.addEventListener('orientationchange', () => setTimeout(resize, 250));
  document.addEventListener('visibilitychange', () => {
    if (document.hidden) running = false;
    else start();
  });
  canvas.addEventListener('webglcontextlost', event => { event.preventDefault(); running = false; });
  canvas.addEventListener('webglcontextrestored', () => window.location.reload());

  document.documentElement.classList.add('is-ready');
  $('loading').hidden = true;
  snow.jolt(0, 0, 0, 0.5);
  start();
  setTimeout(() => hints.start(), 900);
  if (params.has('debug')) window.globeDebug = { globe, snow, hold, stage, motion, hints, choices, speed };
}

$('bubu-day').addEventListener('error', () => {
  webp = false;
  $('bubu-day').src = 'assets/bubu.png';
}, { once: true });
$('bubu-day').src = 'assets/bubu.webp';
begin();
