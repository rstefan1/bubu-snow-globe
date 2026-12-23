/**
 * @file The scenes that can live in the globe (content only, no logic).
 *
 * A new scene needs a folder in assets/ (made by tools/render, see village.py and pack.py) and an
 * entry here. The choice of the scene appears on the page as soon as there are at least two.
 *
 * @typedef {Object} Extra  A figurine that the child can add.
 * @property {string} id     name used in the saved choices
 * @property {string} title  text on the button
 * @property {string} image  small picture for the button
 * @property {boolean} on    present at the first visit
 *
 * @typedef {Object} Scene
 * @property {string} id
 * @property {string} title
 * @property {string} folder   where its files are
 * @property {Extra[]} extras  in the order of the groups in extras.bin
 */

/** @type {Scene[]} */
export const SCENES = [
  {
    id: 'bucovina',
    title: 'Sat din Bucovina',
    folder: 'assets/village/',
    extras: [
      { id: 'bubu', title: 'Bubu', image: 'assets/icons/bubu.jpg', on: true },
      { id: 'tree', title: 'Brad împodobit', image: 'assets/icons/tree.jpg', on: true },
      { id: 'snowman', title: 'Om de zăpadă', image: 'assets/icons/snowman.jpg', on: false },
      { id: 'deer', title: 'Cerbi', image: 'assets/icons/deer.jpg', on: false }
    ]
  }
];

/** Colours of the snowflakes: a few shades, mixed. */
export const FLAKES = [
  { id: 'white', title: 'Albi', shades: [[1, 1, 1], [0.93, 0.97, 1]] },
  { id: 'gold', title: 'Aurii', shades: [[1, 0.84, 0.42], [1, 0.93, 0.7], [0.96, 0.7, 0.25]] },
  { id: 'colors', title: 'Colorați', shades: [[1, 0.42, 0.45], [0.45, 0.75, 1], [0.5, 0.9, 0.55], [1, 0.85, 0.4], [1, 1, 1]] }
];

/** How many flakes there are, as a part of what the device can draw. */
export const AMOUNTS = [
  { id: 'few', title: 'Puțini', part: 0.35 },
  { id: 'many', title: 'Mulți', part: 1 }
];

export const LIGHTS = [
  { id: 'day', title: 'Zi' },
  { id: 'evening', title: 'Seară' }
];
