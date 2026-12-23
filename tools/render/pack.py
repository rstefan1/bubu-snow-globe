"""Turn the renders of Blender into the small files used by the page.

  python pack.py [table] [bubu] [base] [village] [icons] [sleigh]

  assets/table-wide*.jpg, table-tall*.jpg   the room with the laid table, by day and in the evening
  assets/backdrop.jpg                       the same view, tiny: what is seen upside down through the water
  assets/reflections.jpg                    the panorama reflected by the polished parts (brass, baubles)
  assets/bubu*.webp / .png                  Bubu with her shadow
  assets/base.bin, base.jpg                 the wooden foot of the globe
  assets/icons/                             the pictures on the buttons
  assets/sleigh.png                         Santa in the evening sky: see santa.py
  assets/village/                           the scene: see village.py
"""
import os
import struct
import sys

import cv2
import numpy as np
from PIL import Image

CACHE = os.environ.get('RENDER_CACHE', os.path.expanduser('~/.cache/bubu-render'))
OUT = os.path.join(CACHE, 'out')
HERE = os.path.dirname(os.path.abspath(__file__))
TARGET = os.path.join(HERE, '..', '..', 'assets')

# The camera of rig.py.
FRAME, DISTANCE, PITCH, AIM = 40.0, 75.0, np.radians(9), 7.0
SIZE = 2048
CM = SIZE / FRAME
EVENING = np.array((.43, .37, .43))     # what is left of the light on the table when the lamp is off


def seen(x, y, z=0):
    """Picture position (cm from the middle, up) and size of something standing on the table."""
    depth = DISTANCE + y * np.cos(PITCH) - (z - AIM) * np.sin(PITCH)
    scale = DISTANCE / depth
    return x * scale, (y * np.sin(PITCH) + (z - AIM) * np.cos(PITCH)) * scale, scale


def linear(picture):
    return np.power(picture, 2.2)


def display(light):
    return np.power(np.clip(light, 0, 1), 1 / 2.2)


def load(path):
    return np.asarray(Image.open(path).convert('RGBA'), np.float32) / 255


def paste(ground, name, x, y, size=1.0, box=(-13, -5, 30, 26), blur=0, light=1.0):
    """Stand a rendered prop on the table. `box` is the crop used by its render script."""
    sprite = load(os.path.join(OUT, name + '.png'))
    # The soft shadow must not end with the straight edge of the crop box.
    high, wide = sprite.shape[:2]
    fade = lambda count, part: np.clip(np.minimum(np.arange(count), np.arange(count)[::-1]) / (count * part), 0, 1)
    edge = np.minimum(fade(high, .10)[:, None], fade(wide, .16)[None, :])
    # Shadows are black: only the dark, half transparent pixels are faded.
    solid = np.clip(sprite[..., :3].max(-1) * 6, 0, 1) * np.clip(sprite[..., 3] * 1.2, 0, 1)
    sprite[..., 3] *= np.maximum(edge * edge * (3 - 2 * edge), solid)
    px, py, scale = seen(x, y)
    _, foot, _ = seen(0, 0)
    scale *= size
    left = SIZE / 2 + (px + box[0] * scale) * CM
    top = SIZE / 2 - (py + (box[1] + box[3]) * scale) * CM
    wide, tall = box[2] * scale * CM, box[3] * scale * CM
    sprite[..., :3] *= sprite[..., 3:]
    move = np.float32([[wide / sprite.shape[1], 0, left], [0, tall / sprite.shape[0], top]])
    if wide < sprite.shape[1]:
        sprite = cv2.GaussianBlur(sprite, (0, 0), max(.01, .42 * sprite.shape[1] / wide - .2))
    layer = cv2.warpAffine(sprite, move, (SIZE, SIZE), flags=cv2.INTER_CUBIC)
    if blur:
        layer = cv2.GaussianBlur(layer, (0, 0), blur * CM)
    layer = np.clip(layer, 0, 1)
    ground[:] = ground * (1 - layer[..., 3:]) + layer[..., :3] * light


def save(picture, name, quality=84):
    path = os.path.join(TARGET, name)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    image = Image.fromarray((np.clip(picture, 0, 1) * 255 + .5).astype(np.uint8))
    more = {'optimize': True, 'progressive': True, 'subsampling': 0 if quality > 88 else 2} if name.endswith('.jpg') else {'method': 6} if name.endswith('.webp') else {'optimize': True}
    image.save(path, quality=quality, **more)
    print(name, image.size, os.path.getsize(path) // 1024, 'KB')


LAYOUTS = {
    # name: (props from the back to the front, the crop in cm: left, right, bottom, top)
    'wide': ([('props/gifts', 14.5, 13, 1.0, .10), ('props/gingerbread', -15.5, 13, .9, .10), ('props/cocoa', 12.6, 2.5, .86, .02), ('props/fir', 9.4, -7.5, .8, .02)],
             (-20, 20, -13.5, 12)),
    'tall': ([('props/gifts', -8.5, 17, .9, .14), ('props/cocoa', 9.2, 13, .8, .10), ('props/fir', 4.3, -13.0, .62, .02)], (-10, 10, -18, 20)),
}


def table():
    room = os.path.join(CACHE, 'rooms')
    cloth = load(os.path.join(OUT, 'table', 'folk.png'))
    for name, (props, (left, right, bottom, top)) in LAYOUTS.items():
        for evening in (False, True):
            picture = load(os.path.join(room, 'evening-night.webp' if evening else 'evening.webp'))[..., :3]
            picture = cv2.resize(picture, (SIZE, SIZE), interpolation=cv2.INTER_CUBIC)
            row = SIZE - cloth.shape[0]
            alpha = cloth[..., 3:]
            things = np.concatenate([np.zeros((row, SIZE, 3), np.float32), cloth[..., :3]]) * 1.0
            mask = np.concatenate([np.zeros((row, SIZE, 1), np.float32), alpha])
            things = things * mask
            if evening:
                things = display(linear(things) * EVENING * .62)
            picture = picture * (1 - mask) + things
            empty = picture.copy()
            for prop, x, y, size, blur in props:
                paste(picture, prop, x, y, size, blur=blur, light=display(EVENING * .8).astype(np.float32) if evening else 1.0)
            if evening:
                # The fairy lights and the globe leave a warm glow on the cloth.
                rows, columns = np.mgrid[0:SIZE, 0:SIZE].astype(np.float32)
                fx, fy = columns / CM - FRAME / 2, FRAME / 2 - rows / CM
                pool = np.exp(-((fx / 9) ** 2 + ((fy + 7.4) / 3.4) ** 2))[..., None]
                picture = picture * (1 + pool * mask * np.array((.75, .5, .22), np.float32))
            cut = picture[int((FRAME / 2 - top) * CM):int((FRAME / 2 - bottom) * CM), int((left + FRAME / 2) * CM):int((right + FRAME / 2) * CM)]
            save(cut, f'table-{name}{"-evening" if evening else ""}.jpg', 82)
            # For devices with little memory: a quarter of the pixels.
            half = cv2.resize(cut, (cut.shape[1] // 2, cut.shape[0] // 2), interpolation=cv2.INTER_AREA)
            save(half, f'table-{name}{"-evening" if evening else ""}-small.jpg', 84)
            if name == 'wide' and not evening:
                middle = empty[int(SIZE * .16):int(SIZE * .84), int(SIZE * .16):int(SIZE * .84)]
                save(cv2.resize(cv2.GaussianBlur(middle, (0, 0), 10), (256, 256), interpolation=cv2.INTER_AREA), 'backdrop.jpg', 86)


def reflections():
    """The room around the globe, dark enough to leave only the lamps, the windows and soft walls."""
    light = cv2.imread(os.path.join(CACHE, 'ph', 'hdr', 's4.hdr'), cv2.IMREAD_UNCHANGED)[..., ::-1]
    small = cv2.resize(np.minimum(light, 40), (512, 256), interpolation=cv2.INTER_AREA)
    small = np.roll(small, int(round(152 / 360 * 512)), 1)
    tone = small / np.percentile(small.max(-1), 97.5)
    save(display(np.power(tone, 1.5) * .8), 'reflections.jpg', 88)


def bubu():
    for evening in (False, True):
        picture = load(os.path.join(OUT, 'bubu', 'santa.png'))
        # Only the part with something in it; its place in the crop box is written in js/stage.js.
        high, wide = picture.shape[:2]
        cut = picture[int(high * .06):int(high * .86), int(wide * .10):int(wide * 1.0)]
        cut = cv2.resize(cut, (760, int(760 * cut.shape[0] / cut.shape[1])), interpolation=cv2.INTER_AREA)
        # The shadow ends inside the picture.
        across = np.clip((1 - np.linspace(0, 1, cut.shape[1])) / .18, 0, 1)[None, :]
        cut[..., 3] *= across * across * (3 - 2 * across)
        edge = np.clip((1 - np.linspace(0, 1, cut.shape[0])) / .06, 0, 1)[:, None]
        cut[..., 3] *= edge
        left = np.clip(np.linspace(0, 1, cut.shape[1]) / .05, 0, 1)[None, :]
        solid = np.clip(cut[..., :3].max(-1) * 6, 0, 1) * np.clip(cut[..., 3] * 1.2, 0, 1)
        cut[..., 3] *= np.maximum(left, solid)
        if evening:
            cut[..., :3] = display(linear(cut[..., :3]) * EVENING * .95)
        name = 'bubu' + ('-evening' if evening else '')
        save(cut, name + '.webp', 86)
        # For browsers without webp.
        save(cv2.resize(cut, (480, int(480 * cut.shape[0] / cut.shape[1])), interpolation=cv2.INTER_AREA), name + '.png')
        if not evening:
            print('part of the render: left .10, top .06, right 1.0, bottom .86; ratio', cut.shape[1] / cut.shape[0])


def fill(picture, known):
    """Spread the colours over the empty places of an atlas, so that small copies have clean edges."""
    levels = [(picture * known[..., None], known.astype(np.float32))]
    while levels[-1][0].shape[0] > 4:
        color, weight = levels[-1]
        half = (color.shape[1] // 2, color.shape[0] // 2)
        levels.append((cv2.resize(color, half, interpolation=cv2.INTER_AREA), cv2.resize(weight, half, interpolation=cv2.INTER_AREA)))
    color, weight = levels[-1]
    result = color / np.maximum(weight, 1e-6)[..., None]
    for color, weight in reversed(levels[:-1]):
        wide = cv2.resize(result, (color.shape[1], color.shape[0]), interpolation=cv2.INTER_LINEAR)
        result = np.where(weight[..., None] > 1e-3, color / np.maximum(weight, 1e-6)[..., None], wide)
    return result


def village():
    folder = os.path.join(OUT, 'village')
    for name, sizes in (('village', (2048, 1024)), ('extras', (1024, 512))):
        for light, gain in (('day', 1.0), ('lamps', 1.0)):
            path = os.path.join(folder, f'{name}-{light}.npy')
            if not os.path.exists(path):
                print(name, light, 'is not baked yet')
                continue
            picture = np.load(path).astype(np.float32)
            if light == 'day':
                known = picture.max(-1) > 1e-4
            else:
                known = cv2.resize(known.astype(np.uint8), picture.shape[1::-1], interpolation=cv2.INTER_NEAREST) > 0
            # A light denoise that keeps the painted details.
            soft = cv2.bilateralFilter(np.power(np.clip(picture, 0, 4), .5), 5, .06 if light == 'day' else .12, 1.6)
            if light == 'lamps':
                soft = cv2.bilateralFilter(soft, 7, .1, 2.2)
                soft = soft / (1 + .25 * soft)      # bright windows keep their colour
            soft = fill(soft, known)
            for index, size in enumerate(sizes):
                size = size if light == 'day' else size // 2
                small = cv2.resize(soft, (size, size), interpolation=cv2.INTER_AREA)
                save(small, f'village/{name}-{light}{"-small" if index else ""}.jpg', 86 if light == 'day' else 80)
        for part in (name, name + '-small'):
            copy(os.path.join(folder, part + '.bin'), f'village/{part}.bin')
    copy(os.path.join(folder, 'heights.bin'), 'village/heights.bin')


def icons():
    for name in ('bubu', 'tree', 'snowman', 'deer'):
        picture = load(os.path.join(OUT, 'village', f'icon-{name}.png'))[..., :3]
        save(cv2.resize(display(linear(picture) * 1.12), (192, 192), interpolation=cv2.INTER_AREA), f'icons/{name}.jpg', 84)
    # Bubu's face, next to her words on phones.
    whole = load(os.path.join(OUT, 'bubu', 'santa.png'))
    high, wide = whole.shape[:2]
    face = whole[int(high * .10):int(high * .76), int(wide * .30):int(wide * .72)]
    side = max(face.shape[:2])
    square = np.zeros((side, side, 4), np.float32)
    top, left = (side - face.shape[0]) // 2, (side - face.shape[1]) // 2
    square[top:top + face.shape[0], left:left + face.shape[1]] = face
    save(cv2.resize(square, (128, 128), interpolation=cv2.INTER_AREA), 'icons/bubu-face.png')


def sleigh():
    """A picture with sides that are powers of two, as old graphics cards want; the page gives it back its shape."""
    picture = load(os.path.join(OUT, 'village', 'sleigh.png'))
    picture[..., :3] *= picture[..., 3:]
    small = cv2.resize(picture, (512, 256), interpolation=cv2.INTER_AREA)
    small[..., :3] /= np.maximum(small[..., 3:], 1e-3)
    save(small, 'sleigh.png')


def copy(source, name):
    data = open(source, 'rb').read()
    with open(os.path.join(TARGET, name), 'wb') as file:
        file.write(data)
    print(name, len(data) // 1024, 'KB')


def base():
    """The older header of figurines.py becomes the one of village.py."""
    data = open(os.path.join(OUT, 'figurines', 'base-walnut.bin'), 'rb').read()
    vertices, indices, size = struct.unpack_from('<IIf', data)
    with open(os.path.join(TARGET, 'base.bin'), 'wb') as file:
        file.write(struct.pack('<IIfIII', vertices, indices, size, 1, 0, indices) + data[12:])
    picture = load(os.path.join(OUT, 'figurines', 'base-walnut.png'))[..., :3]
    save(fill(picture, picture.max(-1) > .01), 'base.jpg', 88)


if __name__ == '__main__':
    os.makedirs(TARGET, exist_ok=True)
    work = {'table': table, 'reflections': reflections, 'bubu': bubu, 'base': base, 'village': village, 'icons': icons, 'sleigh': sleigh}
    for word in sys.argv[1:] or list(work):
        work[word]()
