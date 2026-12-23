/**
 * @file The panel where the child decorates the globe. The choices are kept in the browser.
 */

import { AMOUNTS, FLAKES, LIGHTS, SCENES } from './scenes.js';

const KEY = 'bubu-snow-globe:v1';

/** @returns {{scene: string, extras: Object<string, boolean>, light: string, flakes: string, amount: string}} */
export function readChoices() {
  let saved = {};
  try {
    saved = JSON.parse(window.localStorage.getItem(KEY)) || {};
  } catch (error) { /* private window or damaged data: start again */ }
  const known = (list, id, first) => (list.some(item => item.id === id) ? id : first);
  const scene = SCENES.find(item => item.id === saved.scene) || SCENES[0];
  const extras = {};
  scene.extras.forEach(extra => {
    const kept = saved.extras && saved.extras[extra.id];
    extras[extra.id] = typeof kept === 'boolean' ? kept : extra.on;
  });
  return {
    scene: scene.id,
    extras,
    light: known(LIGHTS, saved.light, 'day'),
    flakes: known(FLAKES, saved.flakes, 'white'),
    amount: known(AMOUNTS, saved.amount, 'many')
  };
}

function save(choices) {
  try {
    window.localStorage.setItem(KEY, JSON.stringify(choices));
  } catch (error) { /* the game works without it */ }
}

function element(tag, className, text) {
  const item = document.createElement(tag);
  if (className) item.className = className;
  if (text) item.textContent = text;
  return item;
}

/**
 * Fill the panel.
 * @param {HTMLElement} panel
 * @param {ReturnType<typeof readChoices>} choices  changed in place
 * @param {(what: string) => void} changed
 */
export function buildOptions(panel, choices, changed) {
  const scene = SCENES.find(item => item.id === choices.scene);

  const choose = (title, key, list) => {
    const row = element('fieldset', 'choice choice--' + key);
    row.append(element('legend', '', title));
    const strip = element('div', 'choice__strip');
    list.forEach(item => {
      const label = element('label', 'choice__item');
      const input = element('input');
      input.type = 'radio';
      input.name = key;
      input.checked = choices[key] === item.id;
      input.addEventListener('change', () => {
        choices[key] = item.id;
        save(choices);
        changed(key);
      });
      const text = element('span', '', item.title);
      text.dataset.value = item.id;
      label.append(input, text);
      strip.append(label);
    });
    row.append(strip);
    panel.append(row);
  };

  if (SCENES.length > 1) choose('Decorul', 'scene', SCENES);

  const things = element('fieldset', 'choice choice--extras');
  things.append(element('legend', '', 'Ce punem în sat?'));
  const grid = element('div', 'things');
  scene.extras.forEach(extra => {
    const label = element('label', 'thing');
    const input = element('input');
    input.type = 'checkbox';
    input.checked = choices.extras[extra.id];
    input.addEventListener('change', () => {
      choices.extras[extra.id] = input.checked;
      save(choices);
      changed('extras');
    });
    const image = element('img');
    image.src = extra.image;
    image.alt = '';
    image.width = image.height = 144;
    label.append(input, image, element('span', '', extra.title));
    grid.append(label);
  });
  things.append(grid);
  panel.append(things);

  choose('Lumina', 'light', LIGHTS);
  choose('Fulgii', 'flakes', FLAKES);
  choose('Câți fulgi?', 'amount', AMOUNTS);
}
