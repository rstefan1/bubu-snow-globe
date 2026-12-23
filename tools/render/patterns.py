"""Draw the motifs printed or stitched on the tablecloths, as white on black pictures."""
import os

import cv2
import numpy as np

OUT = os.path.join(os.environ.get('RENDER_CACHE', os.path.expanduser('~/.cache/bubu-render')), 'patterns')


def stitched(rows, cell=16):
    """Cross stitches from rows of text; every other character than a space is one stitch."""
    tile = np.zeros((cell, cell), np.uint8)
    cv2.line(tile, (2, 2), (cell - 3, cell - 3), 255, 6, cv2.LINE_AA)
    cv2.line(tile, (2, cell - 3), (cell - 3, 2), 235, 6, cv2.LINE_AA)
    height, width = len(rows), max(map(len, rows))
    red, black = (np.zeros((height * cell, width * cell), np.uint8) for _ in range(2))
    for y, row in enumerate(rows):
        for x, mark in enumerate(row):
            if mark in 'x#':
                target = red if mark == 'x' else black
                target[y * cell:(y + 1) * cell, x * cell:(x + 1) * cell] = tile
    return red, black


def folk():
    """A border of rhombi with hooks, as on the shirts and towels of Bucovina."""
    size = 24
    rows = []
    for y in range(-13, 14):
        row = ''
        for x in range(-size // 2, size // 2):
            ring = abs(x + .5) + abs(y) * .92
            edge = abs(y)
            mark = ' '
            if edge == 13:
                mark = 'x' if x % 2 else '#'
            elif edge == 11:
                mark = 'x'
            elif 10 <= ring < 11 or 7.6 <= ring < 8.6:
                mark = 'x'
            elif 5 <= ring < 6:
                mark = '#'
            elif ring < 3.4 and (int(abs(x + .5)) + abs(y)) % 2 == 0:
                mark = 'x'
            elif 14 <= ring < 15 and edge < 10:
                mark = '#'
            elif 16 <= ring < 18.4 and edge < 10 and (x + y) % 2 == 0:
                mark = 'x'
            row += mark
        rows.append(row)
    red, black = stitched(rows)
    cv2.imwrite(f'{OUT}/folk-red.png', np.hstack([red] * 4))
    cv2.imwrite(f'{OUT}/folk-black.png', np.hstack([black] * 4))


def scatter(name, draw, seed, count):
    """A tile that repeats without a visible edge, with motifs that do not touch."""
    size, scale = 1024, 4
    rng = np.random.default_rng(seed)
    big = np.zeros((size * scale, size * scale), np.uint8)
    placed = []
    for radius in count:
        for _ in range(400):
            x, y = rng.uniform(0, size, 2)
            far = [np.hypot(min(abs(x - a), size - abs(x - a)), min(abs(y - b), size - abs(y - b))) - r for a, b, r in placed]
            if not far or min(far) > radius * 1.25:
                placed.append((x, y, radius))
                turn = rng.uniform(0, np.pi)
                for dx in (-size, 0, size):
                    for dy in (-size, 0, size):
                        draw(big, (x + dx) * scale, (y + dy) * scale, radius * scale, turn)
                break
    cv2.imwrite(f'{OUT}/{name}.png', cv2.resize(big, (size, size), interpolation=cv2.INTER_AREA))


def snowflake(picture, x, y, radius, turn):
    width = max(3, int(radius * .085))

    def line(a, b):
        cv2.line(picture, tuple(int(v) for v in a), tuple(int(v) for v in b), 255, width, cv2.LINE_AA)
    for arm in range(6):
        angle = turn + arm * np.pi / 3
        way = np.array([np.cos(angle), np.sin(angle)])
        line((x, y), (x, y) + way * radius)
        for part, length in ((.42, .3), (.68, .24)):
            for side in (-1, 1):
                twig = np.array([np.cos(angle + side * .95), np.sin(angle + side * .95)])
                root = (x, y) + way * radius * part
                line(root, root + twig * radius * length)


def star(picture, x, y, radius, turn):
    points = [(x + np.cos(turn + i * np.pi / 5) * radius * (1 if i % 2 == 0 else .42),
               y + np.sin(turn + i * np.pi / 5) * radius * (1 if i % 2 == 0 else .42)) for i in range(10)]
    cv2.fillPoly(picture, [np.array(points, np.int32)], 255, cv2.LINE_AA)


if __name__ == '__main__':
    os.makedirs(OUT, exist_ok=True)
    folk()
    scatter('snowflakes', snowflake, 3, [105] * 7 + [58] * 12 + [26] * 26)
    scatter('stars', star, 8, [54] * 9 + [30] * 16 + [15] * 30)
