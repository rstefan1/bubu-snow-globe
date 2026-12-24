# Globul de zăpadă al lui Bubu

**A snow globe for children, to turn, shake and decorate in the browser.**

The globe stands on a table laid for Christmas, next to Bubu, the plush ladybug, with a village from Bucovina inside.
Children turn it, turn it over, shake it and watch the snow fall. The page is in Romanian.

![Bubu next to the snow globe, by day](docs/day.jpg)

| | |
|---|---|
| ![The globe in the evening, with lit windows and Santa's sleigh in the sky](docs/evening.jpg) | ![The panel where the child decorates the globe](docs/decorate.jpg) |

## Highlights

- **A globe that feels real.** It leans, turns over and fills with snow; on a phone, it follows the movement of the hand.
- **Decorated by the child**: figurines, day or evening, the colour and the number of the flakes.
- **A surprise in the evening**, for those who watch the sky.
- **Works on phones, tablets and laptops, old ones too.** It needs only WebGL 1 and gets lighter by itself on slow devices.
- **No dependencies and no build step.** Plain HTML, CSS, JavaScript and WebGL.
- **Private.** No accounts, no tracking and no outside requests; the choices stay in the browser.

## Getting started

You need Python 3, only to serve the files. There is nothing to install or build.

```sh
git clone https://github.com/rstefan1/bubu-snow-globe.git
cd bubu-snow-globe
python3 serve.py
```

Open <http://localhost:8000>. To play on a phone or tablet in the same network, run `python3 serve.py 8000 0.0.0.0`
and open `http://<your computer's address>:8000` on it.

### Controls

| Action | Mouse and keyboard | Finger | Moving the phone |
|---|---|---|---|
| Turn | drag sideways, <kbd>←</kbd> <kbd>→</kbd> | drag sideways | turn around with it |
| Lean, turn over | drag up or down, <kbd>↑</kbd> <kbd>↓</kbd>, "Răstoarnă" | drag up or down, "Răstoarnă" | lean it |
| Shake | <kbd>Space</kbd>, "Scutură" | "Scutură" | shake it |
| Look nearer | wheel, <kbd>+</kbd> <kbd>−</kbd>, "Mai aproape" | pinch, "Mai aproape" | – |

Browsers allow the movement of the phone only over HTTPS, so it does not work from a local server opened on a phone.
Safari on iPhone and iPad also asks for a tap on "Fă telefonul glob!".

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

## Project structure

```text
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

## Development

There is nothing to compile: edit a file and reload the page. `?slab` in the address shows what weak devices get, and
`?debug` exposes the page as `window.globeDebug`.

`python3 tests/pace.py` checks that the picture gets lighter on a slow device and sharp again on a fast one. It needs
[Playwright](https://playwright.dev/python/):

```sh
pip install playwright
playwright install chromium
```

### Adding a scene

1. Copy `tools/render/village.py`, model the new place, and run it in Blender for the scene and for its figurines, then
   once more for each with `light`, which makes the `-small` models.
2. Add it to `tools/render/pack.py`, which writes the small files in `assets/`.
3. Add it to `js/scenes.js`. The choice of the scene appears in the panel when there are at least two.

The renders use the free (CC0) models, textures and panoramas of Poly Haven, kept outside this repository in
`~/.cache/bubu-render`.

## License

- **Code**, including the sound effects it makes: [MIT](LICENSE).
- **Pictures, 3D models and texts:** [CC BY-NC-ND 4.0](LICENSE-CONTENT.txt). They may be shared with attribution, but not
  sold or published in a modified form.
- **Not covered:** the likeness of Bubu, which is based on a commercially sold plush toy; and the
  CC0 materials of Poly Haven used in the renders.

Created by Robert Ștefan.
