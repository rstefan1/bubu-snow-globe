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
import { Sleigh } from './sleigh.js';
import { Snow } from './snow.js';
import { Sound } from './sound.js';
import { Pace } from './pace.js';
import { NEAREST, Stage } from './stage.js';

const $ = id => document.getElementById(id);

const SLOW_KEY = 'bubu-snow-globe:too-slow';
const DAY = 24 * 3600 * 1000;

/** Not every browser tells how strong the device is; one that stayed too slow is remembered for a day. */
function wasSlow() {
  try { return Date.now() - Number(window.localStorage.getItem(SLOW_KEY)) < DAY; } catch (error) { return false; }
}
const TOUCH = window.matchMedia('(pointer: coarse)').matches;
const params = new URLSearchParams(window.location.search);

/** Old or small devices get smaller pictures and fewer flakes from the start. */
let weak = params.has('slab') || navigator.deviceMemory <= 2 || navigator.hardwareConcurrency <= 2 || wasSlow();
/** Weak from the start, not only for a slow moment: the big files are never loaded. */
let small = weak;
const flakesMost = () => (weak ? 900 : TOUCH ? 2000 : 2800);

const choices = readChoices();
const scene = SCENES.find(item => item.id === choices.scene);
const evening = () => choices.light === 'evening';

const sound = new Sound();
let globe, snow, hold, stage, motion, hints, sleigh;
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
  const little = weak || most < 4096 ? '-small' : '';
  const light = weak ? '-small' : '';
  const folder = scene.folder;
  const files = [
    bytes(folder + 'heights.bin').then(data => { snow = new Snow(flakesMost(), new Uint8Array(data)); }),
    bytes(`${folder}village${light}.bin`).then(data => globe.addModel('scene', data)),
    bytes(`${folder}extras${light}.bin`).then(data => globe.addModel('extras', data)),
    bytes('assets/base.bin').then(data => globe.addModel('base', data)),
    picture(`${folder}village-day${little}.jpg`).then(image => globe.addTexture('sceneDay', image)),
    picture(`${folder}village-lamps${little}.jpg`).then(image => globe.addTexture('sceneLamps', image)),
    picture(`${folder}extras-day${little}.jpg`).then(image => globe.addTexture('extrasDay', image)),
    picture(`${folder}extras-lamps${little}.jpg`).then(image => globe.addTexture('extrasLamps', image)),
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
  const little = weak ? '-small' : '';
  show(day, `assets/table-${shape}${little}.jpg`);
  if (night) {
    show(dark, `assets/table-${shape}-evening${little}.jpg`);
    show($('bubu-evening'), 'assets/bubu-evening' + (webp ? '.webp' : '.png'));
  }
  root.dataset.light = choices.light;
}

/** Slow devices draw fewer flakes, but never so few that it no longer snows. */
function setAmount() {
  const part = AMOUNTS.find(item => item.id === choices.amount).part;
  const count = Math.min(snow.capacity, Math.round(Math.max(160, flakesMost() * part * [1, 1, 0.65, 0.42, 0.28][pace.level])));
  // The same number would only wake the snow that rests.
  if (count !== snow.count) snow.setCount(count);
  snow.pace = weak || pace.level > 1 ? 1 / 30 : 1 / 60;
}

let webp = true;

function applyChoice(what) {
  if (what === 'extras') globe.shown = scene.extras.map(extra => choices.extras[extra.id]);
  if (what === 'flakes') globe.setFlakes(snow, FLAKES.find(item => item.id === choices.flakes).shades);
  if (what === 'amount') setAmount();
  if (what === 'light') {
    lightTarget = evening() ? 1 : 0;
    dressRoom();
    if (evening() && !globe.textures.sleigh) picture('assets/sleigh.png').then(image => globe.addTexture('sleigh', image, false, true), () => {});
    sleigh.expect(evening(), 2);
  }
  if (what === 'scene') window.location.reload();
  start();
}

// --- the loop -------------------------------------------------------------------------------------

const SLOWEST = 4;
const pace = new Pace(SLOWEST);
pace.rest(0.5);
/** The sharpness of the full picture, and the least of it: a laptop shows large pixels, so it keeps more. */
let full, least;
/** Seconds not measured after coming back from another tab: any device is slow while the page wakes up. */
const RETURN_REST = 4;

/** Changes between the big and the small files without stopping the game. */
let change = 0;
function carry(light) {
  if (small || weak === light) return;
  weak = light;
  const folder = scene.folder, end = light ? '-small' : '', mine = ++change;
  const take = (file, use) => file.then(data => {
    // A newer change is on its way.
    if (mine !== change) return;
    use(data);
    start();
  }).catch(() => { /* the other one stays */ });
  take(bytes(`${folder}village${end}.bin`), data => globe.addModel('scene', data));
  take(bytes(`${folder}extras${end}.bin`), data => globe.addModel('extras', data));
  [['sceneDay', 'village-day'], ['sceneLamps', 'village-lamps'], ['extrasDay', 'extras-day'], ['extrasLamps', 'extras-lamps']].forEach(([name, file]) => {
    take(picture(`${folder}${file}${end}.jpg`), image => globe.addTexture(name, image));
  });
}

function sharpen() {
  const less = Math.pow(0.8, pace.level);
  stage.density = Math.max(Math.min(least.density, full.density), full.density * less);
  stage.most = Math.max(Math.min(least.most, full.most), full.most * less * less);
}

/**
 * Too slow for a few seconds: draw fewer pixels and, further on, fewer flakes and the small files.
 * All of it comes back when the device is fast again.
 */
function changePace() {
  sharpen();
  if (pace.level > 1) carry(true);
  else if (pace.level === 0) carry(false);
  setAmount();
  try {
    if (pace.level >= SLOWEST) window.localStorage.setItem(SLOW_KEY, String(Date.now()));
    else if (pace.level < 2) window.localStorage.removeItem(SLOW_KEY);
  } catch (error) { /* asked again next time */ }
  stage.arrange();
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
  if (pace.measure(gone)) changePace();
  motion.update(seconds);
  const returned = hold.returning;
  hold.update(seconds);
  if (hold.returning && !returned) sound.play('back');
  snow.update(seconds, hold.pose, hold.gravity);
  sleigh.update(seconds);
  globe.evening += clamp(lightTarget - globe.evening, -seconds * 1.4, seconds * 1.4);
  draw(now);
  if (Math.abs(hold.tilt) > 2.1 && hold.held) hints.done('tilt');

  const still = hold.still && motion.still && !snow.moving && !sleigh.flying && globe.evening === lightTarget;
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
  // The slowest devices rest completely.
  if (running || !lamps || document.hidden || globe.slow || pace.level >= SLOWEST) return;
  twinkling = setTimeout(() => {
    if (running) return;
    draw(window.performance.now());
    twinkle();
  }, weak ? 250 : 100);
}

function start() {
  idle = 0;
  if (running || !snow || document.hidden) return;
  running = true;
  last = window.performance.now();
  pace.rest(0.05);
  window.requestAnimationFrame(frame);
}

// --- nearer -----------------------------------------------------------------------------------------

const NEAR = 1.75;
let approach = 0;

/** @param {number} zoom  1 = the whole table */
function setZoom(zoom) {
  stage.zoom = clamp(zoom, 1, NEAREST);
  if (stage.zoom < 1.04) stage.zoom = 1;
  const near = stage.zoom > 1;
  const button = $('near');
  if ((button.getAttribute('aria-pressed') === 'true') !== near) {
    button.setAttribute('aria-pressed', String(near));
    button.querySelector('span').textContent = near ? 'Tot globul' : 'Mai aproape';
    document.documentElement.classList.toggle('is-near', near);
  }
  if (near) hints.done('near');
  stage.arrange();
  start();
}

/** Go nearer or back in a third of a second; slow devices jump. */
function glide(to) {
  cancelAnimationFrame(approach);
  if (weak || pace.level || window.matchMedia('(prefers-reduced-motion: reduce)').matches) return setZoom(to);
  const from = stage.zoom, begun = window.performance.now();
  const go = now => {
    const part = clamp((now - begun) / 350, 0, 1);
    setZoom(part < 1 ? from + (to - from) * part * part * (3 - 2 * part) : to);
    if (part < 1) approach = window.requestAnimationFrame(go);
  };
  approach = window.requestAnimationFrame(go);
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
  // The second finger: pinching brings the village nearer.
  let second = null, sx = 0, sy = 0, apart = 0, zoom = 1;
  const span = () => Math.max(20, Math.hypot(sx - x, sy - y));

  if (!window.PointerEvent) speakPointer(area);
  area.addEventListener('pointerdown', event => {
    if (finger !== null && second === null && event.pointerType === 'touch') {
      second = event.pointerId;
      sx = event.clientX; sy = event.clientY;
      apart = span();
      zoom = stage.zoom;
      cancelAnimationFrame(approach);
      hold.release();
      return;
    }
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
    if (second !== null) {
      if (event.pointerId === second) { sx = event.clientX; sy = event.clientY; }
      else if (event.pointerId === finger) { x = event.clientX; y = event.clientY; }
      else return;
      return setZoom(zoom * span() / apart);
    }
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
    if (event.pointerId !== finger && event.pointerId !== second) return;
    // After a pinch both fingers must be lifted before the next turn.
    finger = second = null;
    hold.release();
    area.classList.remove('is-holding');
    start();
  };
  ['pointerup', 'pointercancel', 'lostpointercapture'].forEach(name => area.addEventListener(name, up));
  area.addEventListener('wheel', event => {
    event.preventDefault();
    cancelAnimationFrame(approach);
    // Firefox counts lines, the others pixels.
    setZoom(stage.zoom * Math.exp(clamp(-event.deltaY * (event.deltaMode ? 0.05 : 0.0016), -0.25, 0.25)));
  }, { passive: false });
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
    } else if (event.key === '+' || event.key === '=') glide(NEAR);
    else if (event.key === '-') glide(1);
    else if (event.key === ' ' && !event.repeat && !(event.target.closest && event.target.closest('button, a'))) {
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

/** A phone is shaken many times in a second: its sound starts again only after a moment. */
let shaken = -Infinity;
function soundOfShaking() {
  const now = window.performance.now();
  if (now - shaken < 1100) return;
  shaken = now;
  sound.play('shake', { pitch: 0.97 + Math.random() * 0.06 });
}

function shake() {
  if (!hold.turning) soundOfShaking();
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
  $('over').addEventListener('click', () => {
    if (hold.turning || hold.held) return;
    hold.turnOver();
    sound.play('over');
    start();
  });
  $('near').addEventListener('click', () => glide(stage.zoom > 1 ? 1 : NEAR));
  $('decorate').addEventListener('click', () => openPanel($('panel').hidden));
  $('panel-close').addEventListener('click', () => openPanel(false));
  $('help').addEventListener('click', () => { openPanel(false); glide(1); hints.start(); });
  $('bubu').addEventListener('click', () => {
    const body = $('bubu');
    body.classList.remove('is-hopping');
    void body.offsetWidth;
    body.classList.add('is-hopping');
    hints.greet();
  });

  const speaker = $('sound');
  speaker.setAttribute('aria-pressed', String(!sound.muted));
  speaker.addEventListener('click', () => speaker.setAttribute('aria-pressed', String(sound.toggle())));

  $('motion').querySelector('span').textContent = `Fă ${DEVICE} glob!`;
  $('motion').addEventListener('click', allowMotion);
  connectFullScreen();
}

/** Only on iPhone and iPad; the button has nothing more to do after it was pressed. */
async function allowMotion() {
  const button = $('motion');
  button.disabled = true;
  const answers = await motion.ask();
  showMotion(false);
  hints.say(answers ? `Gata! Acum ${DEVICE} este un glob adevărat. Scutură și înclină!` : 'Aici nu merge mișcarea. Învârte globul cu degetul!');
}

function showMotion(needed) {
  $('motion').hidden = !needed;
  stage.arrange();
  start();
}

/** iPhones have no full screen for pages, so there the button stays hidden. */
function connectFullScreen() {
  const button = $('full'), root = document.documentElement;
  const enter = root.requestFullscreen || root.webkitRequestFullscreen;
  const leave = document.exitFullscreen || document.webkitExitFullscreen;
  const full = () => Boolean(document.fullscreenElement || document.webkitFullscreenElement);
  button.hidden = !enter || !(document.fullscreenEnabled || document.webkitFullscreenEnabled);
  button.addEventListener('click', () => {
    // Older browsers do not answer with a promise.
    const answer = full() ? leave.call(document) : enter.call(root);
    if (answer) answer.catch(() => { /* refused: the page stays as it is */ });
  });
  const changed = () => {
    button.setAttribute('aria-pressed', String(full()));
    button.setAttribute('aria-label', full() ? 'Ieși din ecranul complet' : 'Ecran complet');
  };
  document.addEventListener('fullscreenchange', changed);
  document.addEventListener('webkitfullscreenchange', changed);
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
    globe = new Globe(canvas, wasSlow());
    small = weak = weak || globe.slow || globe.old;
    stage = new Stage({ room: $('room'), canvas, bubu: $('bubu'), nav: document.querySelector('nav'), panel: $('panel'), root: document.documentElement }, globe);
    full = { density: Math.min(window.devicePixelRatio || 1, globe.slow ? 1 : weak ? 1.25 : 2), most: globe.slow ? 0.3e6 : weak ? 0.7e6 : 2.4e6 };
    least = TOUCH || globe.slow ? { density: 0.75, most: 0.25e6 } : { density: 0.85, most: 0.64e6 };
    sharpen();
    stage.onShape = dressRoom;
    stage.arrange();
    await load();
  } catch (error) {
    return apologize(error);
  }

  hold = new Hold(snow);
  sleigh = new Sleigh(globe, sound, start);
  motion = new Motion(hold, snow, start, () => {
    soundOfShaking();
    hints.done('shake');
  }, () => showMotion(false));
  hints = new Hints({ bubble: $('bubble'), text: $('bubble-text'), next: $('bubble-next'), arrows: $('arrows') }, { touch: TOUCH, motion: () => (motion.heard ? 'on' : $('motion').hidden ? '' : 'button') });
  globe.evening = lightTarget;
  ['extras', 'flakes', 'amount', 'light'].forEach(applyChoice);
  buildOptions($('choices'), choices, applyChoice);
  listenToHands();
  connectButtons();
  motion.start().then(showMotion);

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
    pace.rest(RETURN_REST);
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
  if (params.has('debug')) window.globeDebug = { globe, snow, hold, stage, motion, hints, choices, pace, sound, sleigh };
}

$('bubu-day').addEventListener('error', () => {
  webp = false;
  $('bubu-day').src = 'assets/bubu.png';
}, { once: true });
$('bubu-day').src = 'assets/bubu.webp';
begin();
