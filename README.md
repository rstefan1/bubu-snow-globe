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

The movement of the phone starts with the button „Mișcă telefonul”. Browsers allow it only on HTTPS.

## How it works

- The room, the table and Bubu are pictures rendered with Blender. The globe is real 3D, drawn over them on a
  canvas only as large as the globe needs.
- The light in the globe was computed by Blender and saved in two pictures: the day and the lamps. The page only
  mixes them, so there are no lights or shadows to compute while playing.
- The drawing stops when nothing moves, and lowers its resolution when a device is too slow.
- The choices are kept in the browser (`bubu-snow-globe:v1`).

```
index.html, css/globe.css
js/scenes.js     the scenes and the choices (content only)
js/main.js       files, buttons, the loop
js/globe.js      WebGL: models, glass, flakes
js/snow.js       the water and the flakes
js/hold.js       how the globe is held; the finger, the keys and the buttons move it
js/motion.js     the sensors of phones and tablets
js/stage.js      places everything on every shape of screen
js/hints.js      the steps shown by Bubu
js/options.js    the panel „Decorează”
assets/          made by tools/render
```

## A new scene

1. Copy `tools/render/village.py`, model the new place, and run it in Blender for the scene and for its figurines.
2. Add it to `tools/render/pack.py`, which writes the small files in `assets/`.
3. Add it to `js/scenes.js`. The choice of the scene appears in the panel when there are at least two.

The renders use the free (CC0) models, textures and panoramas of Poly Haven, kept outside this repository in
`~/.cache/bubu-render`.

## Add it to the village

In `lumea-lui-bubu`:

```sh
git submodule add https://github.com/rstefan1/bubu-snow-globe.git globe
git config -f .gitmodules submodule.globe.branch master
```

then add a building with `url: "globe/"` in `data/places.js`.
