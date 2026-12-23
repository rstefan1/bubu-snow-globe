"""Cut the blurred rooms behind the table out of real 360 degree photographs.

  python rooms.py [--preview] [room ...]

The photographs are the CC0 "Christmas Photo Studio" HDRIs of Poly Haven. The blur is made on the
linear light values with a round lens, therefore the fairy lights turn into bright discs, as in a
photograph. Every room gives: <room>.webp, <room>-night.webp (lamps off) and <room>-env.webp,
the small panorama reflected by the glass.
"""
import os
import sys

import cv2
import numpy as np

CACHE = os.environ.get('RENDER_CACHE', os.path.expanduser('~/.cache/bubu-render'))
TARGET = os.path.join(CACHE, 'rooms')      # pack.py lays the table in front of them
SIZE = 1280

# photograph, yaw and pitch of the view, field of view (degrees), exposure, blur (part of the width),
# warmth (red, green, blue), light kept at night
ROOMS = {
    'library': (1, 27, -25, 62, 1.0, .0105, (1, 1, 1), .10),
    'cabin': (2, -146, -19, 66, 1.2, .0105, (1, 1, 1), .12),
    'ice': (3, 38, -13, 64, 1.0, .0105, (1, 1, 1), .10),
    'gold': (3, 98, -17, 54, 1.0, .0105, (1, 1, 1), .10),
    'evening': (4, -152, -17, 56, 1.15, .0105, (1, 1, 1), .12),
    'salon': (5, 88, -19, 60, 1.0, .0105, (1, 1, 1), .10),
}


def view(panorama, yaw, pitch, fov, size):
    """An ordinary photograph taken inside the panorama."""
    half = np.tan(np.radians(fov / 2))
    y, x = np.mgrid[0:size, 0:size].astype(np.float32)
    x, y = (x + .5) / size * 2 - 1, 1 - (y + .5) / size * 2
    ray = np.stack([x * half, y * half, np.ones_like(x)], -1)
    ray /= np.linalg.norm(ray, axis=-1, keepdims=True)
    a, b = np.radians(pitch), np.radians(yaw)
    up = ray[..., 1] * np.cos(a) + ray[..., 2] * np.sin(a)
    deep = ray[..., 2] * np.cos(a) - ray[..., 1] * np.sin(a)
    turn = np.arctan2(ray[..., 0], deep) + b
    rows, columns = panorama.shape[:2]
    u = ((turn / (2 * np.pi) + .5) % 1) * columns - .5
    v = (.5 - np.arcsin(np.clip(up, -1, 1)) / np.pi) * rows - .5
    return cv2.remap(panorama, u.astype(np.float32), v.astype(np.float32), cv2.INTER_CUBIC, borderMode=cv2.BORDER_WRAP)


def lens(picture, radius):
    """Blur with a soft edged disc."""
    span = int(np.ceil(radius)) + 1
    y, x = np.mgrid[-span:span + 1, -span:span + 1]
    far = np.hypot(x, y)
    disc = np.clip(radius + .5 - far, 0, 1) * (.82 + .18 * (far / radius) ** 2)
    return cv2.filter2D(picture, -1, (disc / disc.sum()).astype(np.float32), borderType=cv2.BORDER_REFLECT)


def develop(light):
    """Linear light to a display picture, with a soft shoulder for the highlights."""
    top = light.max(-1, keepdims=True)
    knee = .72
    rolled = np.where(top > knee, knee + (1 - knee) * (1 - np.exp(-(top - knee) / (1.6 * (1 - knee)))), top)
    color = light * rolled / np.maximum(top, 1e-6)
    color += np.clip((top - 2.2) / 9, 0, .75) * (rolled - color)
    return np.clip(np.where(color <= .0031308, color * 12.92, 1.055 * np.maximum(color, 1e-8) ** (1 / 2.4) - .055), 0, 1)


def save(name, picture, quality):
    os.makedirs(TARGET, exist_ok=True)
    path = os.path.join(TARGET, name + '.webp')
    cv2.imwrite(path, (picture * 255 + .5).astype(np.uint8), [cv2.IMWRITE_WEBP_QUALITY, quality])
    print(name, os.path.getsize(path) // 1024, 'KB')


def make(room):
    photo, yaw, pitch, fov, exposure, blur, warmth, kept = ROOMS[room]
    source = cv2.imread(f'{CACHE}/ph/hdr/s{photo}.hdr', cv2.IMREAD_UNCHANGED)
    source = np.minimum(source, 60)
    # The cubic filter gives negative values next to a bright bulb.
    sharp = np.maximum(view(source, yaw, pitch, fov, SIZE), 0) * np.array(warmth[::-1], np.float32)
    # The same brightness for every room: the middle tone of the view is set to a known value.
    middle = np.exp(np.log(sharp.max(-1) + 1e-3).mean())
    scale = exposure * .17 / middle
    light = lens(sharp * scale, blur * SIZE)
    save(room, develop(light), 74)
    # At night only the small lights stay; the walls keep a little blue light from the window.
    bright = sharp * scale
    lamps = bright * np.clip((bright.max(-1, keepdims=True) - .75) / 1.2, 0, 1)
    glow = lens(lamps, blur * SIZE)
    halo = cv2.GaussianBlur(glow, (0, 0), SIZE * .035)
    dark = light * kept * np.array((1.5, .95, .7), np.float32)
    save(room + '-night', develop(dark + glow * .8 + halo * .35), 74)
    small = cv2.resize(source, (512, 256), interpolation=cv2.INTER_AREA)
    # Look along the camera: the middle of the small panorama is the room behind the globe.
    small = np.roll(small, int(round(-yaw / 360 * 512)), 1) * scale
    save(room + '-env', develop(small * .8), 82)


def preview(rooms):
    shots = []
    for room in rooms:
        photo, yaw, pitch, fov = ROOMS[room][:4]
        picture = cv2.imread(f'{CACHE}/ph/jpg/christmas_photo_studio_0{photo}.jpg')
        shot = view(picture, yaw, pitch, fov, 420)
        cv2.putText(shot, room, (8, 26), 0, .8, (255, 255, 255), 2)
        shots.append(shot)
    while len(shots) % 3:
        shots.append(np.zeros_like(shots[0]))
    grid = np.vstack([np.hstack(shots[i:i + 3]) for i in range(0, len(shots), 3)])
    cv2.imwrite(os.path.join(CACHE, 'out', 'rooms.jpg'), grid)


if __name__ == '__main__':
    cv2.setNumThreads(4)
    names = [word for word in sys.argv[1:] if not word.startswith('--')] or list(ROOMS)
    if '--preview' in sys.argv:
        preview(names)
    else:
        for name in names:
            make(name)
