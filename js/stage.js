/**
 * @file Places the pictures, Bubu and the canvas of the globe on the screen, for every shape of it.
 *
 * The pictures were rendered with one camera (tools/render/rig.py), so everything is measured in cm
 * from the point it looks at; `scale` says how many CSS pixels a cm has. Only this file knows both.
 */

import { AIM, DISTANCE } from './globe.js';

const PITCH = 9 * Math.PI / 180;

/** What each picture of the table shows, in cm (tools/render/pack.py, LAYOUTS). */
const PICTURES = {
  wide: { left: -20, right: 20, bottom: -13.5, top: 12 },
  tall: { left: -10, right: 10, bottom: -18, top: 20 }
};

/** The picture of Bubu around the point where she stands, in cm (pack.py, bubu). */
const BUBU = { left: -10.8, bottom: -3.08, width: 28.8, height: 22.4 };

/** Around the globe, in cm: room for leaning, lifting and for its shadow. */
const ROOM = { left: 9.8, right: 12.5, top: 11.5, bottom: 10.5 };

/** Picture position of a point on the table. */
function onTable(x, y) {
  const near = DISTANCE / (DISTANCE + y * Math.cos(PITCH) + AIM * Math.sin(PITCH));
  return { x: x * near, y: (y * Math.sin(PITCH) - AIM * Math.cos(PITCH)) * near, near };
}

export class Stage {
  /**
   * @param {{room: HTMLElement, canvas: HTMLCanvasElement, bubu: HTMLElement, nav: HTMLElement, panel: HTMLElement, root: HTMLElement}} parts
   * @param {import('./globe.js').Globe} globe
   */
  constructor(parts, globe) {
    this.parts = parts;
    this.globe = globe;
    this.shape = '';
    this.scale = 1;
    /** Canvas pixels for a CSS pixel; lowered by main.js on slow devices. */
    this.density = 1;
    this.onShape = () => {};
  }

  /** Measure the screen and put everything in its place. */
  arrange() {
    const width = window.innerWidth, height = window.innerHeight;
    if (!width || !height) return;
    const tall = height > width * 1.05;
    const { room, canvas, bubu, nav, panel, root } = this.parts;
    let scale, aimY, aimX = width / 2;
    if (tall) {
      scale = Math.min(width / 13.2, height / 21.5);
      scale = Math.max(scale, width / 19.9, height / 37.5);
      aimY = Math.min(height * 0.43, 19.9 * scale);
      aimY = Math.max(aimY, height - 17.9 * scale);
      if (!panel.hidden) {
        // The panel lies over the lower part; the globe moves to the middle of what is left.
        const free = height - panel.offsetHeight, top = 62;
        scale = Math.max(Math.min(scale, (free - top) / 12.7), width / 19.9);
        aimY = Math.min(19.9 * scale, top + (free - top) / 2 - 0.8 * scale);
      }
    } else {
      scale = Math.max(height / 17.6, width / 39.9);
      aimY = Math.min(6.7 * scale, height - 7.6 * scale);
      if (!panel.hidden) {
        const free = panel.offsetLeft, docked = panel.offsetHeight >= height;
        if (free < aimX + 5.6 * scale) aimX = docked ? free / 2 : Math.max(free / 2, width - 19.95 * scale);
      }
    }
    this.scale = scale;
    this.width = width;
    this.height = height;
    this.aimX = aimX;
    this.aimY = aimY;

    const shape = tall ? 'tall' : 'wide';
    const picture = PICTURES[shape];
    room.style.width = (picture.right - picture.left) * scale + 'px';
    room.style.height = (picture.top - picture.bottom) * scale + 'px';
    room.style.transform = `translate(${aimX + picture.left * scale}px, ${aimY - picture.top * scale}px)`;

    const half = aimX / scale;
    const size = tall ? 0.31 : 0.50;
    let near = -15;
    while (tall && near < -9 && aimY - onTable(0, near).y * scale > nav.offsetTop - 6) near += 0.5;
    const spot = tall ? onTable(-3.9, near) : onTable(-Math.max(8.6, Math.min(11.8, half - 4.4)), 1.5);
    const cm = scale * spot.near * size;
    bubu.style.width = BUBU.width * cm + 'px';
    bubu.style.height = BUBU.height * cm + 'px';
    bubu.style.left = aimX + spot.x * scale + BUBU.left * cm + 'px';
    bubu.style.top = aimY - spot.y * scale - (BUBU.bottom + BUBU.height) * cm + 'px';

    const left = Math.max(0, Math.floor(aimX - ROOM.left * scale)), right = Math.min(width, Math.ceil(aimX + ROOM.right * scale));
    const top = Math.max(0, Math.floor(aimY - ROOM.top * scale)), bottom = Math.min(height, Math.ceil(aimY + ROOM.bottom * scale));
    canvas.style.left = left + 'px';
    canvas.style.top = top + 'px';
    canvas.style.width = right - left + 'px';
    canvas.style.height = bottom - top + 'px';
    this.globe.resize(right - left, bottom - top, this.density, scale, aimX - left, aimY - top);

    root.style.setProperty('--cm', scale + 'px');
    root.style.setProperty('--globe-x', aimX + 'px');
    root.style.setProperty('--globe-y', aimY + 'px');
    if (shape !== this.shape) {
      this.shape = shape;
      root.dataset.shape = shape;
      this.onShape(shape);
    }
  }

  /** Is this point of the screen on the globe or on its foot? */
  onGlobe(x, y) {
    const a = (x - this.aimX) / this.scale, b = (this.aimY - y) / this.scale;
    return a * a + b * b < 6.4 * 6.4 || (Math.abs(a) < 6.4 && b < 0 && b > -8.4);
  }
}
