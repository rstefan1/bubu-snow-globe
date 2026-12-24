# Globul de zăpadă al lui Bubu

A static page with a snow globe on a table laid for Christmas, next to Bubu, the plush ladybug. Children turn
the globe, turn it over and shake it, watch the flakes fall and decorate the inside. No build step, no
libraries, no external requests. Runs on phones, tablets and laptops, also old ones (WebGL 1).

## Run locally

```sh
python3 serve.py        # http://localhost:8000/
```

`?slab` in the address shows what weak devices get (smaller pictures, fewer flakes), `?debug` exposes
`window.globeDebug`.

## Play

| | mouse and keys | finger | phone |
|---|---|---|---|
| turn | drag sideways, ← → | drag sideways | turn around with it |
| lean, turn over | drag down or up, ↑ ↓, „Răstoarnă” | drag down or up, „Răstoarnă” | lean it |
| shake | Space, „Scutură” | „Scutură” | shake it |
| look nearer | wheel, + −, „Mai aproape” | pinch, „Mai aproape” | – |

The movement of the phone starts by itself. Browsers allow it only on HTTPS, and Safari on iPhone and iPad only after a
tap: there the button „Fă telefonul glob!” appears, until it is pressed. The full screen button is hidden on iPhones,
which have no full screen for pages.

## How it works

- The room, the table and Bubu are pictures rendered with Blender. The globe is real 3D, drawn over them on a
  canvas only as large as the globe needs.
- The light in the globe was computed by Blender and saved in two pictures: the day and the lamps. The page only
  mixes them, so there are no lights or shadows to compute while playing.
- The drawing stops when nothing moves. When a device is too slow for a few seconds in a row it draws fewer
  pixels, then changes to the `-small` files and fewer flakes while the game goes on. The full picture comes back
  when the device is fast again (`js/pace.js`). Only one that stays at the last step is remembered, for a day.
  The first seconds after coming back from another tab do not count. `python3 tests/pace.py` checks this.
- Weak devices (2 GB of memory, 2 processors, an old graphics card or none) load the `-small` files, with a quarter of the
  pixels and under half of the triangles, and fewer flakes from the start.
- In the evening the sleigh of Santa crosses the sky after two seconds, then about every 50 seconds. Its bells and
  the crystals heard when the globe is shaken or turned over are the only sounds; the page computes them, there are no recordings.
- The things in the globe are few and big, so that they are clear on a small phone.
- The choices are kept in the browser (`bubu-snow-globe:v1`).

```
index.html, css/globe.css
js/scenes.js     the scenes and the choices (content only)
js/main.js       files, buttons, the loop
js/globe.js      WebGL: models, glass, flakes
js/snow.js       the water and the flakes
js/hold.js       how the globe is held; the finger, the keys and the buttons move it
js/sleigh.js     the surprise of the evening
js/sound.js      the crystals and the bells, and the button that turns them off
js/motion.js     the sensors of phones and tablets
js/stage.js      places everything on every shape of screen
js/hints.js      the steps shown by Bubu
js/options.js    the panel „Decorează”
assets/          made by tools/render
```

## A new scene

1. Copy `tools/render/village.py`, model the new place, and run it in Blender for the scene and for its figurines, then
   once more for each with `light`, which makes the `-small` models.
2. Add it to `tools/render/pack.py`, which writes the small files in `assets/`.
3. Add it to `js/scenes.js`. The choice of the scene appears in the panel when there are at least two.

The renders use the free (CC0) models, textures and panoramas of Poly Haven, kept outside this repository in
`~/.cache/bubu-render`.

## Add it to the village

In `lumea-lui-bubu`:

```sh
git submodule add https://github.com/rstefan1/bubu-snow-globe.git snow-globe
git config -f .gitmodules submodule.snow-globe.branch master
```

then add a building with `url: "snow-globe/"` in `data/places.js`.
