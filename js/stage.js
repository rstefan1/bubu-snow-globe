/**
 * @file Places the pictures, Bubu and the canvas of the globe on the screen, for every shape of it.
 *
 * The pictures were rendered with one camera (tools/render/rig.py), so everything is measured in cm
 * from the point it looks at; `scale` says how many CSS pixels a cm has. Only this file knows both.
 */

import { AIM, DISTANCE, FOOT } from './globe.js';
import { clamp } from './math.js';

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

/** The glass is 10.4 cm wide and ends this high above the aim, when the globe stands. */
const TOP = FOOT + 8.4 - AIM;
/** The middle of the village above the aim, the place to look at from near. */
const VILLAGE = FOOT + 2.9 - AIM;

export const NEAREST = 2.4;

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
    /** How near the viewer is: 1 shows the table, more goes towards the village. */
    this.zoom = 1;
    /** Canvas pixels for a CSS pixel, and the most pixels the canvas may have (main.js). */
    this.density = 1;
    this.most = 1e6;
    this.onShape = () => {};
  }

  /** Measure the screen and put everything in its place. */
  arrange() {
    const width = window.innerWidth, height = window.innerHeight;
    if (!width || !height) return;
    const tall = height > width * 1.05;
    const { room, canvas, bubu, nav, panel, root } = this.parts;
    let scale, aimY, aimX = width / 2;
    // The part of the screen that is free for the globe.
    let left = 0, right = width, top = 0, bottom = nav.offsetTop;
    if (tall) {
      scale = Math.min(width / 11.3, height / 20.5);
      scale = Math.max(scale, width / 19.9, height / 37.5);
      aimY = Math.min(height * 0.42, 19.9 * scale);
      aimY = Math.max(aimY, height - 17.9 * scale);
      if (!panel.hidden) {
        // The panel lies over the lower part; the globe moves to the middle of what is left.
        bottom = height - panel.offsetHeight;
        top = 62;
        scale = Math.max(Math.min(scale, (bottom - top) / 11.6), width / 19.9);
        aimY = Math.min(19.9 * scale, top + TOP * scale + Math.max(0, bottom - top - 11.6 * scale) / 2);
      }
    } else {
      scale = Math.max(height / 15.2, width / 39.9);
      aimY = Math.min(Math.max((TOP + 0.5) * scale, height - 9.3 * scale), 11.9 * scale);
      if (!panel.hidden) {
        const free = panel.offsetLeft, docked = panel.offsetHeight >= height;
        right = free;
        if (free < aimX + 5.6 * scale) aimX = docked ? free / 2 : Math.max(free / 2, width - 19.95 * scale);
      }
    }
    if (this.zoom > 1) {
      const near = clamp((this.zoom - 1) / 0.6, 0, 1);
      scale *= this.zoom;
      aimX += ((left + right) / 2 - aimX) * near;
      aimY += ((top + bottom) / 2 + VILLAGE * scale - aimY) * near;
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
    const size = tall ? 0.26 : 0.45;
    let near = -15;
    while (tall && near < -6.5 && aimY - onTable(0, near).y * scale > nav.offsetTop - 6 && this.zoom === 1) near += 0.5;
    const spot = tall ? onTable(-3.6, near) : onTable(-clamp(half - 4.2, 8.4, 11.8), 1.5);
    const cm = scale * spot.near * size;
    bubu.style.width = BUBU.width * cm + 'px';
    bubu.style.height = BUBU.height * cm + 'px';
    bubu.style.left = aimX + spot.x * scale + BUBU.left * cm + 'px';
    bubu.style.top = aimY - spot.y * scale - (BUBU.bottom + BUBU.height) * cm + 'px';

    left = Math.max(0, Math.floor(aimX - ROOM.left * scale));
    right = Math.min(width, Math.ceil(aimX + ROOM.right * scale));
    top = Math.max(0, Math.floor(aimY - ROOM.top * scale));
    bottom = Math.min(height, Math.ceil(aimY + ROOM.bottom * scale));
    canvas.style.left = left + 'px';
    canvas.style.top = top + 'px';
    canvas.style.width = right - left + 'px';
    canvas.style.height = bottom - top + 'px';
    const density = Math.min(this.density, Math.sqrt(this.most / ((right - left) * (bottom - top))));
    this.globe.resize(right - left, bottom - top, density, scale, aimX - left, aimY - top);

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
    return a * a + b * b < 6 * 6 || (Math.abs(a) < 6.2 && b < 0 && b > -8.4);
  }
}
