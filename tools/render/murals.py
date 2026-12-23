"""Paint the pictures used on the walls of the village: the frescoes of the church, the motifs of
the houses and the carved wood of the gate.

  python murals.py
"""
import os
import random

from PIL import Image, ImageDraw, ImageFilter

OUT = os.path.join(os.environ.get('RENDER_CACHE', os.path.expanduser('~/.cache/bubu-render')), 'patterns')


def frescoes():
    """Rows of saints on the blue ground known from the painted churches of Bucovina."""
    rng = random.Random(4)
    wide, tall, rows = 4096, 768, 3
    picture = Image.new('RGB', (wide, tall), '#4f86b8')
    draw = ImageDraw.Draw(picture)
    for _ in range(5000):
        x, y, r = rng.randrange(wide), rng.randrange(tall), rng.randint(3, 16)
        draw.ellipse((x - r, y - r, x + r, y + r), fill=rng.choice(['#4a80b1', '#5a92c2', '#4377a6', '#6a9dc8']))
    high = tall // rows
    robes = ['#a8604f', '#c39a5c', '#7d9070', '#d9c9a4', '#94606a', '#b98158', '#d6d0c0', '#8a7f9c']
    for row in range(rows):
        top = row * high
        for x in range(0, wide, 96):
            left = x + rng.randint(8, 26)
            robe, cloak = rng.sample(robes, 2)
            k = high / 192
            spot = lambda *v: tuple(left + n * k if i % 2 == 0 else top + n * k for i, n in enumerate(v))
            draw.rounded_rectangle(spot(8, 74, 46, 180), 13, fill=robe)
            draw.polygon(spot(8, 86, 27, 70, 33, 174, 8, 178), fill=cloak)
            draw.ellipse(spot(1, 10, 53, 66), fill='#e2b24c', outline='#8c5a20', width=2)
            draw.ellipse(spot(15, 24, 39, 58), fill='#d3a078')
            draw.chord(spot(14, 20, 40, 50), 180, 360, fill='#5a3822')
        draw.rectangle((0, top, wide, top + 9), fill='#b4553c')
        draw.rectangle((0, top + 10, wide, top + 17), fill='#e8d6a4')
    picture = picture.filter(ImageFilter.GaussianBlur(2))
    picture.save(f'{OUT}/frescoes.png')


def house(name, main, second):
    """White wall with a painted belt of rhombi under the eaves and another one near the ground."""
    size, tall = 1024, 512
    picture = Image.new('RGB', (size, tall), '#efe9dc')
    draw = ImageDraw.Draw(picture)
    rng = random.Random(name)
    for _ in range(900):
        x, y, r = rng.randrange(size), rng.randrange(tall), rng.randint(8, 40)
        draw.ellipse((x - r, y - r, x + r, y + r), fill=rng.choice(['#efe9dc', '#ece5d6', '#f2ede2', '#eae2d2']))
    for center, half in ((74, 44), (452, 30)):
        draw.rectangle((0, center - half - 12, size, center - half - 6), fill=main)
        draw.rectangle((0, center + half + 6, size, center + half + 12), fill=main)
        step = 128 if half > 40 else 64
        for x in range(0, size, step):
            for scale, color in ((1, main), (.68, '#efe9dc'), (.46, second)):
                draw.polygon([(x + step / 2 - step / 2 * scale, center), (x + step / 2, center - half * scale),
                              (x + step / 2 + step / 2 * scale, center), (x + step / 2, center + half * scale)], fill=color)
            for y in (center - half * .72, center + half * .72):
                draw.ellipse((x - 7, y - 7, x + 7, y + 7), fill=second)
    picture.save(f'{OUT}/house-{name}.png')


if __name__ == '__main__':
    frescoes()
    house('brown', '#6d3a22', '#a8322a')
    house('blue', '#27517f', '#b0362c')
    house('green', '#33593c', '#c08a2e')
