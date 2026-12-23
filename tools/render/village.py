"""The first scene of the globe: a village in Bucovina, with its painted church on top of a hill.

  blender -b -P village.py -- <village|extras> [samples]      bake and export
  blender -b -P village.py -- preview [samples] [turn]        an ordinary picture, for a quick look
  blender -b -P village.py -- <village|extras> light          after a bake: the same with fewer triangles
  blender -b -P village.py -- icons [samples]                 the pictures on the buttons of the figurines

One unit is one centimetre inside the globe; z = 0 is the edge of the base and the glass is a
sphere of radius GLASS around (0, 0, MIDDLE). The viewer stands at -Y.

Two lights are baked for every surface, so that the page can mix them: the light of the day and the
light of the lamps and windows. Written files: <name>.bin (see `export`), <name>-day.png,
<name>-lamps.png and heights.bin, the shape on which the snowflakes settle.
"""
import math
import os
import random
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bpy
import numpy as np
from mathutils import Matrix, Vector

import figurines as kit
import rig
from figurines import paint, snow, solid
from rig import hexa, material

GLASS, MIDDLE = 5.2, 3.2
RIM = 4.1
OUT = os.path.join(rig.OUT, 'village')
PATTERNS = os.path.join(rig.CACHE, 'patterns')

# Few and big things: on a phone the whole globe is only as wide as the screen.
CHURCH = (.1, .55, 20, 1.32)            # x, y, turn, size
# x, y, turn in degrees (0 = front towards the viewer), size, wall painting
HOUSES = [
    (-2.2, -1.6, 20, 1.6, 'blue'),
    (2.2, -1.55, -24, 1.6, 'brown'),
    (-2.65, .75, 52, 1.35, 'green'),
    (-1.35, 2.85, 200, 1.5, 'brown'),
    (1.75, 2.65, 152, 1.5, 'blue'),
]
WELL = (.2, 3.3)
GATE = (.0, -1.5)
STACKS = [(-3.45, -.35, .36), (3.4, 1.1, .42)]
ROAD = [(-.1, -3.95), (-.1, -3.0), (.02, -2.2), (.0, -1.5), (.25, -1.15), (.85, -1.0), (1.35, -.55), (1.1, -.3), (.3, -.62), (-.5, -.55), (-1.2, -.1), (-1.25, .35), (-.95, .5)]
LANES = [[(-.05, -2.6), (-.9, -2.65), (-1.7, -2.45)], [(-.05, -2.5), (.9, -2.6), (1.7, -2.4)]]
LANTERNS = [(-.95, -2.35), (.85, -1.95), (1.5, -.1), (-2.05, -.45), (.35, 2.75)]


# --- quick shapes: the operators of Blender are slow with thousands of parts -----------------------

def shape(name, corners, faces, skin, smooth=True):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(corners, [], faces)
    if smooth:
        mesh.polygons.foreach_set('use_smooth', [True] * len(faces))
    item = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(item)
    mesh.materials.append(skin)
    return item


def box(center, size, skin, turn=(0, 0, 0), edge=.03, segments=1):
    a, b, c = (v / 2 for v in size)
    item = shape('box', [(x, y, z) for x in (-a, a) for y in (-b, b) for z in (-c, c)],
                 [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)], skin, bool(edge))
    if edge:
        soft = item.modifiers.new('edge', 'BEVEL')
        soft.width, soft.segments = edge, segments
    item.location, item.rotation_euler = center, [math.radians(v) for v in turn]
    return item


def rod(a, b, radius, skin, sides=8, tip=None):
    a, b = Vector(a), Vector(b)
    frame = (b - a).to_track_quat('Z', 'Y').to_matrix()
    ring = [frame @ Vector((math.cos(i / sides * 2 * math.pi), math.sin(i / sides * 2 * math.pi), 0)) for i in range(sides)]
    corners = [a + p * radius for p in ring] + [b + p * (radius if tip is None else tip) for p in ring]
    faces = [(i, (i + 1) % sides, sides + (i + 1) % sides, sides + i) for i in range(sides)]
    faces += [tuple(reversed(range(sides))), tuple(range(sides, 2 * sides))]
    item = shape('rod', corners, faces, skin, sides > 5)
    if sides > 5:
        item.data.polygons[-1].use_smooth = item.data.polygons[-2].use_smooth = False
    return item


def pebble(center, radii, skin, segments=14, rings=9, rotation=(0, 0, 0)):
    a, b, c = radii if isinstance(radii, tuple) else (radii,) * 3
    corners = [(0, 0, c)]
    for j in range(1, rings):
        t = j / rings * math.pi
        corners += [(math.cos(i / segments * 2 * math.pi) * math.sin(t) * a, math.sin(i / segments * 2 * math.pi) * math.sin(t) * b, math.cos(t) * c)
                    for i in range(segments)]
    corners.append((0, 0, -c))
    last, faces = len(corners) - 1, []
    for i in range(segments):
        j = (i + 1) % segments
        faces.append((0, 1 + i, 1 + j))
        faces += [(1 + r * segments + i, 1 + (r + 1) * segments + i, 1 + (r + 1) * segments + j, 1 + r * segments + j) for r in range(rings - 2)]
        faces.append((last, 1 + (rings - 2) * segments + j, 1 + (rings - 2) * segments + i))
    item = shape('pebble', corners, faces, skin)
    item.location, item.rotation_euler = center, rotation
    return item


kit.box, kit.rod, kit.pebble = box, rod, pebble


# --- the land ---------------------------------------------------------------------------------

def ease(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def wild(x, y):
    """The hills before the houses were built."""
    r = np.hypot(x, y)
    d = np.hypot(x - CHURCH[0], y - CHURCH[1])
    high = 2.7 * np.exp(-(d / 2.2) ** 2.3)
    high = high + 1.0 * np.exp(-(((x + 2.6) / 1.0) ** 2 + ((y - 1.0) / 1.1) ** 2))
    high = high + .8 * np.exp(-(((x - 2.7) / 1.0) ** 2 + ((y - .7) / 1.0) ** 2))
    high = high + .07 * np.sin(2.6 * x + 1.2) * np.sin(2.3 * y + .5) + .055 * np.sin(1.9 * x + .7) * np.cos(1.6 * y - .4) + .03 * np.sin(4.1 * x + 2.2 * y)
    return .12 + high * (1 - .92 * ease(3.1, RIM + .15, r))


PADS = [(CHURCH[0], CHURCH[1], 1.3, 2.0)] + [(x, y, .5 * s, .85 * s) for x, y, _, s, _ in HOUSES] + [(*WELL, .25, .6), (-1.3, -.5, .45, .8)]


def land(x, y):
    x, y = np.asarray(x, float), np.asarray(y, float)
    high = wild(x, y)
    total, weight = 0, 0
    for px, py, near, far in PADS:
        w = 1 - ease(near, far, np.hypot(x - px, y - py))
        total, weight = total + w * wild(np.float64(px), np.float64(py)), weight + w
    return np.where(weight > 1, total / np.maximum(weight, 1e-6), high * (1 - weight) + total)


def at(x, y, up=0):
    return Vector((x, y, float(land(x, y)) + up))


def smooth_line(points, steps=14):
    path = [Vector((*p, 0)) for p in points]
    return [kit.along(path, i / steps) for i in range((len(path) - 1) * steps + 1)]


def far_from(line, x, y):
    best = np.full(np.shape(x), 9.0)
    for p in line:
        best = np.minimum(best, np.hypot(x - p.x, y - p.y))
    return best


def terrain():
    rows, steps = 42, 96
    corners, faces = [(0, 0, float(land(0, 0)))], []
    for row in range(1, rows + 1):
        for i in range(steps):
            a, r = i / steps * 2 * math.pi, row / rows * RIM
            x, y = math.cos(a) * r, math.sin(a) * r
            z = float(land(x, y))
            if row == rows:  # the snow touches the glass
                r = math.sqrt(GLASS ** 2 - (MIDDLE - z) ** 2) * .995
                x, y = math.cos(a) * r, math.sin(a) * r
            corners.append((x, y, z))
    faces += [(0, 1 + i, 1 + (i + 1) % steps) for i in range(steps)]
    for row in range(rows - 1):
        for i in range(steps):
            a, b, j = 1 + row * steps, 1 + (row + 1) * steps, (i + 1) % steps
            faces.append((a + i, b + i, b + j, a + j))
    item = solid(corners, faces, ground_paint(), smooth=True)
    item.name = 'land'
    spots = np.array(corners)
    worn = np.exp(-(far_from(smooth_line(ROAD), spots[:, 0], spots[:, 1]) / .17) ** 4)
    for lane in LANES:
        worn = np.maximum(worn, .75 * np.exp(-(far_from(smooth_line(lane), spots[:, 0], spots[:, 1]) / .1) ** 4))
    layer = item.data.attributes.new('road', 'FLOAT', 'POINT')
    layer.data.foreach_set('value', worn.astype(np.float32))
    unfold(item, [(x, y) for x, y, _ in corners], 1.15)
    return item


def ground_paint():
    skin = material('ground', kit.SNOW, .7)
    skin['shine'], skin['glow'] = .3, 0
    nodes, links = skin.node_tree.nodes, skin.node_tree.links
    shader = nodes['Principled BSDF']
    where = nodes.new('ShaderNodeTexCoord').outputs['Object']
    fine = nodes.new('ShaderNodeTexNoise')
    fine.inputs['Scale'].default_value, fine.inputs['Detail'].default_value = 9, 8
    links.new(where, fine.inputs['Vector'])
    worn = nodes.new('ShaderNodeAttribute')
    worn.attribute_name = 'road'
    # The road: trodden snow with a little earth, broken by the noise.
    edge = nodes.new('ShaderNodeMath')
    edge.operation = 'MULTIPLY_ADD'
    links.new(fine.outputs['Fac'], edge.inputs[0])
    edge.inputs[1].default_value = -.9
    edge.inputs[2].default_value = .42
    total = nodes.new('ShaderNodeMath')
    total.operation, total.use_clamp = 'ADD', True
    links.new(edge.outputs[0], total.inputs[0])
    links.new(worn.outputs['Fac'], total.inputs[1])
    hold = nodes.new('ShaderNodeMath')
    hold.operation = 'MULTIPLY'
    links.new(total.outputs[0], hold.inputs[0])
    links.new(worn.outputs['Fac'], hold.inputs[1])
    mix = nodes.new('ShaderNodeMix')
    mix.data_type = 'RGBA'
    links.new(hold.outputs[0], mix.inputs['Factor'])
    mix.inputs[6].default_value, mix.inputs[7].default_value = (*kit.SNOW, 1), (*hexa('#a08c78'), 1)
    links.new(mix.outputs[2], shader.inputs['Base Color'])
    bump = nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value, bump.inputs['Distance'].default_value = .55, .05
    links.new(fine.outputs['Fac'], bump.inputs['Height'])
    links.new(bump.outputs['Normal'], shader.inputs['Normal'])
    return skin


# --- texture coordinates ----------------------------------------------------------------------

def unfold(item, spots, weight=1.0):
    """Baking coordinates given for every corner (cm), as one piece. `weight` asks for more pixels."""
    layer = item.data.uv_layers.get('bake') or item.data.uv_layers.new(name='bake')
    for loop in item.data.loops:
        layer.data[loop.index].uv = spots[loop.vertex_index]
    item['weight'] = weight
    item['unfolded'] = True


def pictured(name, path, tile, shine=.1, bright=0.0):
    """Paint from a picture placed by the 'paint' coordinates (cm); `tile` is its size in cm. `bright` lifts dark colours."""
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    skin = material(name, roughness=.8)
    skin['shine'], skin['glow'] = shine, 0
    nodes, links = skin.node_tree.nodes, skin.node_tree.links
    where = nodes.new('ShaderNodeUVMap')
    where.uv_map = 'paint'
    size = nodes.new('ShaderNodeMapping')
    size.inputs['Scale'].default_value = (1 / tile[0], 1 / tile[1], 1)
    links.new(where.outputs['UV'], size.inputs['Vector'])
    picture = nodes.new('ShaderNodeTexImage')
    picture.image = bpy.data.images.load(path)
    links.new(size.outputs['Vector'], picture.inputs['Vector'])
    vivid = nodes.new('ShaderNodeHueSaturation')
    vivid.inputs['Saturation'].default_value, vivid.inputs['Value'].default_value = 1 - bright * .3, 1 + bright
    links.new(picture.outputs['Color'], vivid.inputs['Color'])
    links.new(vivid.outputs['Color'], nodes['Principled BSDF'].inputs['Base Color'])
    return skin


def shingles(name='shingles', light='#8a6a50', dark='#4a3528', row=.055, wide=.045):
    """Rows of small split boards (draniță)."""
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    skin = material(name, roughness=.85)
    skin['shine'], skin['glow'] = .08, 0
    nodes, links = skin.node_tree.nodes, skin.node_tree.links
    where = nodes.new('ShaderNodeUVMap')
    where.uv_map = 'paint'
    brick = nodes.new('ShaderNodeTexBrick')
    brick.offset = .5
    for key, value in {'Scale': 1, 'Brick Width': wide, 'Row Height': row, 'Mortar Size': .005, 'Mortar Smooth': .3, 'Bias': 0}.items():
        brick.inputs[key].default_value = value
    brick.inputs['Color1'].default_value, brick.inputs['Color2'].default_value = (*hexa(light), 1), (*hexa(dark), 1)
    brick.inputs['Mortar'].default_value = (.012, .008, .006, 1)
    links.new(where.outputs['UV'], brick.inputs['Vector'])
    links.new(brick.outputs['Color'], nodes['Principled BSDF'].inputs['Base Color'])
    bump = nodes.new('ShaderNodeBump')
    bump.invert = True
    bump.inputs['Strength'].default_value, bump.inputs['Distance'].default_value = .8, .02
    links.new(brick.outputs['Fac'], bump.inputs['Height'])
    links.new(bump.outputs['Normal'], nodes['Principled BSDF'].inputs['Normal'])
    return skin


def loft(rows, skin, closed=True, smooth=True, weight=1.0):
    """A surface through rows of points. Its paint coordinates follow the real lengths in cm."""
    count = len(rows[0])
    corners = [p for row in rows for p in row]
    faces, spots = [], []
    around = [0]
    for i in range(count):
        around.append(around[-1] + (Vector(rows[0][(i + 1) % count]) - Vector(rows[0][i])).length)
    up = [0]
    for a, b in zip(rows, rows[1:]):
        up.append(up[-1] + max(.004, sum((Vector(q) - Vector(p)).length for p, q in zip(a, b)) / count))
    for r in range(len(rows) - 1):
        for i in range(count if closed else count - 1):
            j = (i + 1) % count
            faces.append((r * count + i, r * count + j, (r + 1) * count + j, (r + 1) * count + i))
            spots += [(around[i], up[r]), (around[i + 1], up[r]), (around[i + 1], up[r + 1]), (around[i], up[r + 1])]
    item = solid(corners, faces, skin, smooth=smooth)
    for name in ('paint', 'bake'):
        layer = item.data.uv_layers.new(name=name)
        for loop, spot in zip(layer.data, spots):
            loop.uv = spot
    item['weight'], item['unfolded'] = weight, True
    return item


# --- buildings --------------------------------------------------------------------------------

def outward(outline, distance):
    """Move a closed outline (counter-clockwise) outwards."""
    result, count = [], len(outline)
    for i in range(count):
        a, p, b = Vector(outline[i - 1]), Vector(outline[i]), Vector(outline[(i + 1) % count])
        n1, n2 = ((p - a).normalized(), (b - p).normalized())
        n = Vector((n1.y + n2.y, -n1.x - n2.x)).normalized()
        stretch = 1 / max(.6, n.dot(Vector((n1.y, -n1.x))))
        result.append(tuple(p + n * distance * stretch))
    return result


def split(outline, step):
    """Add points on the long sides."""
    result = []
    for i, p in enumerate(outline):
        p, q = Vector(p), Vector(outline[(i + 1) % len(outline)])
        parts = max(1, round((q - p).length / step))
        result += [tuple(p.lerp(q, k / parts)) for k in range(parts)]
    return result


def flared_roof(outline, reach, eave, top, ridge, bend=1.5, rows=7, seed=1, snowy=(.1, .93), skin=None):
    """The high roof with wide eaves; `ridge` is the (from, to) part of the X axis at its top."""
    rng = random.Random(seed)
    edge = outward(outline, reach)
    peak = [(min(max(x, ridge[0]), ridge[1]), 0) for x, _ in outline]

    def spot(i, t, lift=0):
        (x, y), (a, b) = edge[i], peak[i]
        out = Vector((x - a, y - b, .35)).normalized() * lift
        return (x + (a - x) * t + out.x, y + (b - y) * t + out.y, eave + (top - eave) * t ** bend + lift * .8)
    count = len(edge)
    levels = [r / (rows - 1) for r in range(rows)]
    under = [(x * .9 + a * .1, y * .9 + b * .1, eave - .004) for (x, y), (a, b) in zip(edge, peak)]
    loft([under, [(x, y, eave - .03) for x, y in edge], [spot(i, 0) for i in range(count)]], paint('beam', '#4a2f1d', .08), smooth=False, weight=.6)
    loft([[spot(i, t) for i in range(count)] for t in levels], skin or shingles(), weight=1.35)
    # The snow slid down in places, so its lower edge is uneven.
    low = [snowy[0] + rng.uniform(-.05, .16) for _ in range(count)]
    low = [(low[i - 1] + 2 * low[i] + low[(i + 1) % count]) / 4 for i in range(count)]
    high = [snowy[1] + rng.uniform(-.025, .025) for _ in range(count)]
    cover = [[spot(i, low[i] + (high[i] - low[i]) * t, thick) for i in range(count)]
             for t, thick in ((0, -.004), (.03, .022), (.25, .034), (.5, .034), (.78, .03), (.97, .018), (1, -.004))]
    loft(cover, snow(), weight=.8)


def turned(items, matrix):
    for item in items:
        item.matrix_world = matrix @ item.matrix_world


def build(maker, matrix):
    """Everything made by `maker` is moved by `matrix`."""
    before = set(bpy.context.scene.objects)
    maker()
    bpy.context.view_layer.update()
    turned([item for item in bpy.context.scene.objects if item not in before and not item.parent], matrix)


def window(center, size, frame, face='y'):
    """A lit window with its frame and a cross."""
    x, y, z = center
    w, h = size
    glass = paint('window', '#ffb95e', .7, 1)
    flat = (lambda a, b: (a, .02, b)) if face == 'y' else (lambda a, b: (.02, a, b))
    away = (0, -.008) if face == 'y' else ((.008 if x > 0 else -.008), 0)
    item = box((x, y, z), flat(w, h), glass, edge=0)
    item['weight'] = 1.4
    f = .017
    for a, b, sw, sh in ((-w / 2, 0, f, h + f), (w / 2, 0, f, h + f), (0, -h / 2, w + f, f), (0, h / 2, w + f, f), (0, 0, f * .7, h), (0, h * .14, w, f * .7)):
        spot = (x + a, y + away[1], z + b) if face == 'y' else (x + away[0], y + a, z + b)
        box(spot, flat(sw, sh), frame, edge=0)


def church_outline():
    arc = lambda cx, cy, r, a, b, n: [(cx + r * math.cos(math.radians(a + (b - a) * i / n)), cy + r * math.sin(math.radians(a + (b - a) * i / n))) for i in range(n + 1)]
    line = [(-1.02, -.35)] + arc(.26, -.35, .25, 180, 360, 9) + arc(.66, 0, .33, -90, 90, 11) + arc(.26, .35, .25, 0, 180, 9) + [(-1.02, .35)]
    return split(line, .17)


def church():
    outline = church_outline()
    ring = lambda points, z: [(x, y, z) for x, y in points]
    stone = paint('stone', '#a49a8c', .08, bump=.8, scale=12, other='#cfc6b8')
    loft([ring(outward(outline, .05), -.12), ring(outward(outline, .05), .1), ring(outward(outline, .0), .13)], stone, smooth=False)
    loft([ring(outline, .12), ring(outline, .3)], paint('plaster', '#f1e2c0', .08, bump=.5, scale=9, other='#dcc597'), smooth=False, weight=1.2)
    fresco = pictured('fresco', os.path.join(PATTERNS, 'frescoes.png'), (3.6, .6), bright=.3)
    loft([ring(outline, .3), ring(outline, .88)], fresco, smooth=False, weight=2.1)
    for x, y, a in ((-.98, -.37, -90), (-.45, -.37, -90), (-.98, .37, 90), (-.45, .37, 90)):
        box((x, y + (-.05 if y < 0 else .05), .3), (.11, .14, .62), stone, edge=.012)
        box((x, y + (-.05 if y < 0 else .05), .63), (.13, .16, .045), snow(), edge=.015)
    flared_roof(outline, .2, .86, 1.78, (-.62, .5), 1.55, 9, 3)
    dark = paint('frame', '#4b2d1b', .15)
    glass = paint('window', '#ffb95e', .7, 1)
    for x in (-.72, -.2):
        for y in (-.352, .352):
            pebble((x, y, .6), (.045, .02, .14), glass, 8, 6)['weight'] = 1.5
    for x, y in ((.26, -.602), (.26, .602), (.992, 0)):
        pebble((x, y, .58), (.04, .02, .12) if y else (.02, .04, .12), glass, 8, 6)['weight'] = 1.5
    # The door on the west side, under a small pointed arch.
    box((-1.03, 0, .32), (.03, .24, .42), paint('door', '#5b3018', .2, bump=.4), edge=.01)
    pebble((-1.03, 0, .53), (.02, .12, .12), paint('door', '#5b3018', .2, bump=.4), 12, 8)
    # The tower stands on two star shaped stones and carries its own flared hat.
    eight = [(math.cos((i + .5) * math.pi / 4), math.sin((i + .5) * math.pi / 4)) for i in range(8)]
    place = lambda r, z: [(.26 + x * r, y * r, z) for x, y in eight]
    white = paint('plaster', '#f1e2c0', .08, bump=.5, scale=9, other='#dcc597')
    box((.26, 0, 1.5), (.5, .5, .24), white, edge=.012)
    box((.26, 0, 1.68), (.44, .44, .18), white, (0, 0, 45), edge=.012)
    box((.26, 0, 1.635), (.56, .56, .03), snow(), edge=.012)
    loft([place(.23, 1.74), place(.23, 2.32)], fresco, smooth=False, weight=2.1)
    for i in range(0, 8, 2):
        a = i * math.pi / 4
        r = .23 * math.cos(math.pi / 8)
        item = pebble((.26 + math.cos(a) * r, math.sin(a) * r, 2.06), (.018, .038, .15), glass, 8, 6, (0, 0, a))
        item['weight'] = 1.5
    many = 16
    circle = [(math.cos(i / many * 2 * math.pi), math.sin(i / many * 2 * math.pi)) for i in range(many)]
    hat = lambda profile, skin, weight: loft([[(.26 + x * r, y * r, z) for x, y in circle] for r, z in profile], skin, weight=weight)
    hat([(.2, 2.30), (.36, 2.27), (.37, 2.30)], paint('beam', '#4a2f1d', .08), .6)
    hat([(.37, 2.30), (.27, 2.40), (.19, 2.54), (.115, 2.74), (.05, 2.93), (.012, 3.02)], shingles(), 1.35)
    hat([(.345, 2.318), (.338, 2.345), (.262, 2.425), (.185, 2.57), (.15, 2.65), (.13, 2.7)], snow(), .8)
    gold = paint('gold', '#e8bb55', 1)
    pebble((.26, 0, 3.03), .032, gold, 10, 7)
    cross((.26, 0, 3.03), .26, gold)
    cross((-.62, 0, 1.76), .2, gold)
    pebble((-.62, 0, 1.79), .025, gold, 8, 6)


def cross(foot, high, skin):
    x, y, z = foot
    rod((x, y, z), (x, y, z + high), .011, skin, 6)
    rod((x, y - high * .24, z + high * .68), (x, y + high * .24, z + high * .68), .011, skin, 6)
    rod((x, y - high * .13, z + high * .86), (x, y + high * .13, z + high * .86), .009, skin, 6)


def house(kind, seed):
    trim = {'blue': '#24507e', 'brown': '#5c301c', 'green': '#2f5a3b'}[kind]
    frame = paint('trim-' + kind, trim, .2)
    wood = paint('timber', '#6b4329', .1, bump=.6, scale=10, other='#8d6040')
    w, d, h = .46, .3, .4
    plan = split([(-w, -d), (w, -d), (w, d), (-w, d)], .16)
    ring = lambda points, z: [(x, y, z) for x, y in points]
    stone = paint('stone', '#a49a8c', .08, bump=.8, scale=12, other='#cfc6b8')
    loft([ring(outward(plan, .02), -.16), ring(outward(plan, .02), .07), ring(plan, .075)], stone, smooth=False, weight=.8)
    loft([ring(plan, .07), ring(plan, h)], pictured('wall-' + kind, os.path.join(PATTERNS, f'house-{kind}.png'), (.66, .33), bright=.15), smooth=False, weight=1.7)
    # The porch (prispă): floor, posts and a carved rail.
    box((0, -d - .09, .04), (2 * w, .17, .08), wood, edge=.006)
    for i in range(6):
        x = -w + .025 + i * (2 * w - .05) / 5
        box((x, -d - .155, .22), (.024, .024, .32), wood, edge=0)
        if i in (0, 1, 3, 4):
            step = (2 * w - .05) / 5
            box((x + step / 2, -d - .155, .165), (step, .014, .018), wood, edge=0)
            for k in range(4):
                box((x + step * (k + .5) / 4, -d - .155, .12), (.013, .01, .09), wood, edge=0)
    for x in (-.29, .29):
        window((x, -d - .004, .235), (.13, .15), frame)
    box((0, -d - .006, .2), (.13, .02, .26), paint('door-' + kind, trim, .25, bump=.3), edge=.004)
    for x in (-w - .004, w + .004):
        window((x, .02, .235), (.13, .15), frame, 'x')
    window((0, d + .004, .235), (.13, .15), frame)
    roof = split([(-w, -d - .1), (w, -d - .1), (w, d), (-w, d)], .16)
    flared_roof([(x, y + .05) for x, y in roof], .075, .385, .86, (-.2, .2), 1.18, 6, seed, (.06, .97),
                shingles('shingles-' + kind, *{'blue': ('#77685c', '#40362f'), 'brown': ('#8a6a50', '#4a3528'), 'green': ('#8b7460', '#4d3b2e')}[kind]))
    brick = paint('brick', '#9a5540', .06, bump=.7, scale=14, other='#b5705a')
    box((.2, .07, .8), (.1, .1, .3), brick, edge=.006)
    box((.2, .07, .965), (.125, .125, .035), snow(), edge=.012, segments=2)
    box((0, -d - .29, .0), (.18, .22, .05), snow(), edge=.02, segments=2)


def stack(r):
    """A haystack (căpiță) around its pole."""
    hay = paint('hay', '#a98c4f', .05, bump=1, scale=16, other='#c9ae6e')
    lathe = lambda profile, skin, weight: loft([[(math.cos(i / 16 * 2 * math.pi) * q * (1 + .05 * math.sin(i * 2.1)), math.sin(i / 16 * 2 * math.pi) * q, z) for i in range(16)] for q, z in profile], skin, weight=weight)
    lathe([(r * .72, -.05), (r * .95, r * .35), (r * .98, r * .8), (r * .72, r * 1.5), (r * .3, r * 2.1), (.01, r * 2.35)], hay, .9)
    lathe([(r * .86, r * 1.22), (r * .83, r * 1.42), (r * .4, r * 2.05), (r * .1, r * 2.42), (.004, r * 2.45)], snow(), .7)
    rod((0, 0, r * 2.2), (.01, 0, r * 2.9), .014, paint('pole', '#5d3e29', .08), 5)


def well():
    """A well with a sweep (fântână cu cumpănă)."""
    wood = paint('timber', '#6b4329', .1, bump=.6, scale=10, other='#8d6040')
    for i in range(4):
        z = .025 + i * .045
        for s in (-1, 1):
            rod((-.13, s * .1, z), (.13, s * .1, z), .024, wood, 6)
            rod((s * .1, -.13, z + .02), (s * .1, .13, z + .02), .024, wood, 6)
    box((0, 0, .11), (.17, .17, .02), paint('water', '#1b2a38', .9), edge=0)
    for s in (-1, 1):
        box((0, s * .115, .205), (.27, .05, .025), snow(), edge=.01)
    rod((.52, 0, -.1), (.52, 0, .72), .026, wood, 6)
    rod((.95, 0, .45), (-.0, 0, 1.06), .018, wood, 6)
    pebble((.95, 0, .44), (.07, .05, .05), wood, 8, 6)
    rod((0, 0, 1.06), (0, 0, .33), .007, wood, 4)
    rod((0, 0, .34), (0, 0, .24), .04, wood, 8)


def gate():
    """The carved gate at the entrance of the village."""
    wood = paint('carved', '#6f4325', .12, bump=.9, scale=15, other='#95643c')
    for x in (-.42, .42):
        box((x, 0, .3), (.075, .075, .9), wood, edge=.008)
        for z in (.2, .38, .56):
            ring_ = kit.ring((x, -.04, z), .02, .006, paint('trim-brown', '#5c301c', .2), (90, 0, 0), 10, 4)
    box((0, 0, .73), (1.0, .06, .07), wood, edge=.006)
    for s in (-1, 1):
        rod((s * .4, 0, .52), (s * .24, 0, .71), .017, wood, 5)

    def roof():
        kit.slopes(.13, 1.14, .75, .87, .022, paint('timber', '#6b4329', .1, bump=.6, scale=10, other='#8d6040'), 0, .004)
        kit.slopes(.125, 1.12, .785, .905, .035, snow(), 0, .012)
    build(roof, Matrix.Rotation(math.pi / 2, 4, 'Z'))


def lantern():
    iron = paint('iron', '#22201f', .5)
    rod((0, 0, -.05), (0, 0, .42), .015, iron, 6)
    pebble((0, 0, .47), (.045, .045, .055), paint('window', '#ffb95e', .7, 1), 8, 6)['weight'] = 1.5
    rod((0, 0, .51), (0, 0, .56), .062, iron, 8, .01)
    pebble((0, 0, .545), (.045, .045, .022), snow(), 8, 5)


def fir(x, y, high, seed):
    """A snowy fir: the same drooping tiers as the big one, with fewer corners."""
    before = set(bpy.context.scene.objects)
    tiers = 6 if high > 1.6 else 5
    kit.tree(x, y, high, high * .3, tiers, .62, seed, 14)
    for item in [item for item in bpy.context.scene.objects if item not in before]:
        item.location.z += float(land(x, y)) - .03
        if item.name.startswith('solid'):
            corners = item.data.vertices
            layer = item.data.uv_layers.new(name='bake')
            last = len(corners) - 1
            for face in item.data.polygons:
                under = last in face.vertices
                for loop in face.loop_indices:
                    p = corners[item.data.loops[loop].vertex_index].co
                    layer.data[loop].uv = (p.x * .35 + 40, p.y * .35) if under else (p.x, p.y)
            item['weight'], item['unfolded'] = 1.25, True


def forest():
    """Firs in groups: on the hill to the left, on the slope behind the church and at the edges."""
    rng = random.Random(12)
    groups = [(-1.9, 1.75, .6, .4, 3), (-3.2, 1.9, .5, .6, 3), (2.5, .55, .7, .6, 4), (3.2, 1.9, .3, .4, 1), (-3.35, -1.0, .3, .3, 1), (3.4, -.45, .3, .3, 2),
              (.2, 2.45, .5, .2, 1), (-.15, 3.75, .9, .2, 2)]
    blocked = [(x, y, .62 * s) for x, y, _, s, _ in HOUSES] + [(*WELL, .5), (*CHURCH[:2], 1.62)] + [(x, y, r + .12) for x, y, r in STACKS]
    road = smooth_line(ROAD, 5)
    placed = []
    for cx, cy, rx, ry, count in groups:
        tries = 0
        while count and tries < 900:
            tries += 1
            a, r = rng.random() * 6.28, math.sqrt(rng.random())
            x, y = cx + math.cos(a) * r * rx, cy + math.sin(a) * r * ry
            high = rng.uniform(1.25, 2.1)
            if math.hypot(x, y) + high * .27 > 3.95 or any(math.hypot(x - p, y - q) < size + high * .2 for p, q, size in blocked):
                continue
            if min(math.hypot(x - p.x, y - p.y) for p in road) < .42 or any(math.hypot(x - p, y - q) < (high + other) * .17 for p, q, other in placed):
                continue
            placed.append((x, y, high))
            count -= 1
    for i, (x, y, high) in enumerate(placed):
        fir(x, y, high, i + 20)


def village():
    terrain()
    place = lambda x, y, turn, size=1.0, up=0: Matrix.Translation(at(x, y, up)) @ Matrix.Rotation(math.radians(turn), 4, 'Z') @ Matrix.Scale(size, 4)
    build(church, place(*CHURCH))
    for i, (x, y, turn, size, kind) in enumerate(HOUSES):
        build(lambda: house(kind, i + 5), place(x, y, turn, size))
    build(well, place(*WELL, 192, 1.35))
    build(gate, place(*GATE, 0, 1.35))
    for x, y, r in STACKS:
        build(lambda: stack(r), place(x, y, 0))
    for x, y in LANTERNS:
        build(lantern, place(x, y, 0, 1.55))
    forest()


# --- figurines that the child can add -----------------------------------------------------------

def deer():
    """The reindeer without its red nose, scarf and bell."""
    before = set(bpy.context.scene.objects)
    kit.reindeer()
    for item in [item for item in bpy.context.scene.objects if item not in before]:
        if item.data.materials[0].name.split('|')[0] in ('red nose', 'wool', 'gold', 'snow'):
            bpy.data.objects.remove(item)


def small_bubu():
    """Bubu with finer fur: the bumps of the big figurine are too coarse at this size."""
    kit.small_bubu()
    for skin in bpy.data.materials:
        for node in skin.node_tree.nodes if skin.node_tree else ():
            if node.type == 'BUMP':
                node.inputs['Strength'].default_value *= .25


def pair():
    """Two deer on the flat top of the hill, one at each side of the church."""
    build(deer, Matrix())
    build(deer, Matrix.Translation((-8.6, -.5, 0)) @ Matrix.Rotation(math.radians(165), 4, 'Z') @ Matrix.Scale(.85, 4))


# name: maker, x, y, turn, size. Bubu comes first: her maker works on everything that is in the scene.
EXTRAS = {
    'bubu': (small_bubu, .3, -3.0, 8, .31),
    'tree': (kit.fir, -.95, -2.95, 0, .4),
    'snowman': (kit.snowman, 1.35, -2.75, 6, .27),
    'deer': (pair, .95, -.66, 0, .18),
}


# --- light, baking and files ----------------------------------------------------------------------

def day():
    kit.daylight()
    nodes = bpy.context.scene.world.node_tree.nodes
    nodes['Background'].inputs['Color'].default_value = (.80, .90, 1, 1)
    for node in nodes:
        if node.type == 'MAP_RANGE':
            node.inputs['To Min'].default_value, node.inputs['To Max'].default_value = .12, .5
    data = bpy.data.lights.new('sun', 'SUN')
    data.energy, data.angle, data.color = 2.05, math.radians(9), (1, .90, .76)
    item = bpy.data.objects.new('sun', data)
    bpy.context.scene.collection.objects.link(item)
    item.rotation_euler = Vector((.72, .5, -.62)).to_track_quat('-Z', 'Y').to_euler()


def lamps():
    """Only the windows, the lanterns and two warm floodlights at the foot of the church."""
    for item in list(bpy.context.scene.objects):
        if item.type == 'LIGHT':
            bpy.data.objects.remove(item)
    world = bpy.context.scene.world.node_tree.nodes['Background']
    for link in list(world.inputs['Strength'].links):
        bpy.context.scene.world.node_tree.links.remove(link)
    world.inputs['Strength'].default_value = 0
    for skin in bpy.data.materials:
        if skin.get('glow') == 1:
            skin.node_tree.nodes['Principled BSDF'].inputs['Emission Strength'].default_value = 16
    # Floodlights in the snow around the church, turned to its walls.
    foot = Matrix.Translation(at(*CHURCH[:2])) @ Matrix.Rotation(math.radians(CHURCH[2]), 4, 'Z') @ Matrix.Scale(CHURCH[3], 4)
    for x, y in ((-.75, -.85), (.1, -1.0), (.8, -.8), (-.75, .85), (.1, 1.0), (.8, .8), (-1.7, 0)):
        spot = foot @ Vector((x, y, .1))
        data = bpy.data.lights.new('flood', 'SPOT')
        data.energy, data.color, data.spot_size, data.spot_blend = 5.6, (1, .74, .44), math.radians(120), .9
        data.shadow_soft_size = .04
        item = bpy.data.objects.new('flood', data)
        bpy.context.scene.collection.objects.link(item)
        item.location = spot
        item.rotation_euler = (foot @ Vector((x * .8, 0, 1.0)) - spot).to_track_quat('-Z', 'Y').to_euler()


def flatten(items):
    """Apply modifiers and curves; give every part its own baking coordinates in cm."""
    view = bpy.context.view_layer
    bpy.ops.object.select_all(action='DESELECT')
    for item in items:
        item.select_set(True)
    view.objects.active = items[0]
    bpy.ops.object.parent_clear(type='CLEAR_KEEP_TRANSFORM')
    bpy.ops.object.convert(target='MESH')
    bpy.ops.object.make_single_user(object=True, obdata=True)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    items = list(bpy.context.selected_objects)
    for item in items:
        layers = item.data.uv_layers
        for name in [layer.name for layer in layers if layer.name not in ('paint', 'bake')]:
            layers.remove(layers[name])
        for name in ('paint', 'bake'):
            if name not in layers:
                layers.new(name=name)
    plain = [item for item in items if not item.get('unfolded')]
    if plain:
        bpy.ops.object.select_all(action='DESELECT')
        for item in plain:
            item.select_set(True)
            item.data.uv_layers.active = item.data.uv_layers['bake']
        view.objects.active = plain[0]
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_all(action='SELECT')
        bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0, area_weight=.2, correct_aspect=False)
        bpy.ops.object.mode_set(mode='OBJECT')
    for index, item in enumerate(items):
        mesh = item.data
        mesh.calc_loop_triangles()
        layer = mesh.uv_layers['bake']
        spots = np.empty(len(layer.data) * 2, np.float32)
        layer.data.foreach_get('uv', spots)
        spots = spots.reshape(-1, 2)
        corners = np.empty(len(mesh.vertices) * 3, np.float32)
        mesh.vertices.foreach_get('co', corners)
        corners = corners.reshape(-1, 3)
        loops = np.array([t.loops[:] for t in mesh.loop_triangles])
        ends = np.array([t.vertices[:] for t in mesh.loop_triangles])
        real = np.linalg.norm(np.cross(corners[ends[:, 1]] - corners[ends[:, 0]], corners[ends[:, 2]] - corners[ends[:, 0]]), axis=1).sum()
        a, b = spots[loops[:, 1]] - spots[loops[:, 0]], spots[loops[:, 2]] - spots[loops[:, 0]]
        flat = np.abs(a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]).sum()
        spots *= math.sqrt(real / max(flat, 1e-9)) * item.get('weight', 1.0) if not item.get('unfolded') else item.get('weight', 1.0)
        spots += (index * 97.0, 0)      # two parts must not look like one island
        layer.data.foreach_set('uv', spots.ravel())
    return items


def join(items, name):
    bpy.ops.object.select_all(action='DESELECT')
    for item in items:
        item.select_set(True)
    bpy.context.view_layer.objects.active = items[0]
    bpy.ops.object.join()
    item = bpy.context.object
    item.name = name
    item.data.uv_layers.active = item.data.uv_layers['bake']
    item.data.uv_layers['bake'].active_render = True
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.context.scene.tool_settings.use_uv_select_sync = True
    bpy.ops.uv.select_all(action='SELECT')
    bpy.ops.uv.pack_islands(rotate=True, scale=True, margin_method='FRACTION', margin=.0012, shape_method='CONVEX')
    bpy.ops.object.mode_set(mode='OBJECT')
    return item


def bake(item, name, size, samples):
    picture = bpy.data.images.new(name, size, size, float_buffer=True)
    picture.colorspace_settings.name = 'Linear Rec.709'
    for skin in item.data.materials:
        nodes = skin.node_tree.nodes
        target = nodes.get('target') or nodes.new('ShaderNodeTexImage')
        target.name, target.image = 'target', picture
        nodes.active = target
    scene = bpy.context.scene
    scene.cycles.samples, scene.cycles.use_denoising, scene.cycles.use_adaptive_sampling = samples, False, False
    settings = scene.render.bake
    settings.margin, settings.margin_type = 5, 'EXTEND'
    settings.use_pass_glossy = settings.use_pass_transmission = False
    bpy.ops.object.select_all(action='DESELECT')
    item.select_set(True)
    bpy.context.view_layer.objects.active = item
    bpy.ops.object.bake(type='COMBINED')
    pixels = np.empty(size * size * 4, np.float32)
    picture.pixels.foreach_get(pixels)
    os.makedirs(OUT, exist_ok=True)
    np.save(os.path.join(OUT, name + '.npy'), pixels.reshape(size, size, 4)[::-1, :, :3].astype(np.float16))
    print('## baked', name)


def export(item, name, groups=None):
    """Little endian: uint32 vertices, uint32 indices, float32 size, uint32 groups, (uint32 first, uint32
    count) for each group, then 16 bytes for each vertex (int16 x 3 position / size, uint8 shine,
    uint8 glow, int8 x 3 normal, uint8 twinkle, uint16 x 2 uv) and uint16 indices. Y is up, as in the page."""
    mesh = item.data
    mesh.calc_loop_triangles()
    uv = mesh.uv_layers['bake'].data
    size = max(max(abs(c) for c in corner.co) for corner in mesh.vertices)
    mark = mesh.attributes.get('group')
    lists = [[] for _ in range(groups or 1)]
    known, vertices = {}, []
    for triangle in mesh.loop_triangles:
        skin = mesh.materials[triangle.material_index]
        glow, shine = skin.get('glow', 0), skin.get('shine', .1)
        target = lists[mark.data[triangle.polygon_index].value if mark else 0]
        for loop in triangle.loops:
            x, y, z = mesh.vertices[mesh.loops[loop].vertex_index].co
            a, b, c = mesh.corner_normals[loop].vector
            u, v = uv[loop].uv
            phase = int(abs(math.sin(round(x, 1) * 12.9 + round(y, 1) * 78.2 + round(z, 1) * 37.7)) * 255) if 0 < glow < 1 else 0
            row = (round(x / size * 32767), round(z / size * 32767), round(-y / size * 32767), round(shine * 255), round(glow * 255),
                   round(a * 127), round(c * 127), round(-b * 127), phase, round(min(max(u, 0), 1) * 65535), round(min(max(1 - v, 0), 1) * 65535))
            if row not in known:
                known[row] = len(vertices)
                vertices.append(row)
            target.append(known[row])
    assert len(vertices) < 65536, len(vertices)
    indices = [i for part in lists for i in part]
    first, table = 0, []
    for part in lists:
        table.append((first, len(part)))
        first += len(part)
    with open(os.path.join(OUT, name + '.bin'), 'wb') as file:
        file.write(struct.pack('<IIfI', len(vertices), len(indices), size, len(lists)))
        for pair_ in table:
            file.write(struct.pack('<II', *pair_))
        for row in vertices:
            file.write(struct.pack('<hhhBBbbbBHH', *row))
        file.write(struct.pack(f'<{len(indices)}H', *indices))
    print(f'## {name}: {len(vertices)} vertices, {len(indices) // 3} triangles')


def lighter(name):
    """For weak devices: the baked picture on a mesh with fewer than half of the triangles."""
    data = open(os.path.join(OUT, name + '.bin'), 'rb').read()
    vertices, indices, size, groups = struct.unpack_from('<IIfI', data)
    table = np.frombuffer(data, '<u4', groups * 2, 16).reshape(-1, 2)
    kind = np.dtype([('spot', '<i2', 3), ('look', 'u1', 2), ('normal', 'i1', 3), ('phase', 'u1'), ('uv', '<u2', 2)])
    rows = np.frombuffer(data, kind, vertices, 16 + 8 * groups)
    order = np.frombuffer(data, '<u2', indices, 16 + 8 * groups + 16 * vertices)
    spots, corner = np.unique(rows['spot'], axis=0, return_inverse=True)
    faces, corner = [], corner.ravel()
    for face in order.reshape(-1, 3):
        faces.append(tuple(int(corner[i]) for i in face))
    good = [i for i, face in enumerate(faces) if len(set(face)) == 3]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([(x / 32767 * size, -z / 32767 * size, y / 32767 * size) for x, y, z in spots.astype(float)], [], [faces[i] for i in good])
    item = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(item)
    looks = {}
    group = np.zeros(len(faces), int)
    for index, (first, count) in enumerate(table):
        group[first // 3:(first + count) // 3] = index
    mark = mesh.attributes.new('group', 'INT', 'FACE')
    layer = mesh.uv_layers.new(name='bake')
    for place, i in enumerate(good):
        look = tuple(int(v) for v in rows['look'][order[i * 3]])
        if look not in looks:
            skin = bpy.data.materials.new('look')
            skin['shine'], skin['glow'] = look[0] / 255, look[1] / 255
            looks[look] = len(mesh.materials)
            mesh.materials.append(skin)
        face = mesh.polygons[place]
        face.material_index, face.use_smooth = looks[look], True
        mark.data[place].value = int(group[i])
        for step, loop in enumerate(face.loop_indices):
            u, v = rows['uv'][order[i * 3 + step]]
            layer.data[loop].uv = (u / 65535, 1 - v / 65535)
    mesh.set_sharp_from_angle(angle=math.radians(50))
    bpy.context.view_layer.objects.active = item
    item.select_set(True)
    less = item.modifiers.new('less', 'DECIMATE')
    less.ratio, less.use_collapse_triangulate = .42, True
    bpy.ops.object.modifier_apply(modifier='less')
    export(item, name + '-small', groups)


def heights(item, count=128):
    """The surface seen from above, as uint8 in steps of 1/36 cm, on a square of 2 x 4.4 cm."""
    grid = bytearray()
    for row in range(count):
        for column in range(count):
            x, y = (column + .5) / count * 8.8 - 4.4, 4.4 - (row + .5) / count * 8.8
            hit, spot, _, _ = item.ray_cast(Vector((x, y, 9)), Vector((0, 0, -1)))
            grid.append(min(255, max(0, round((spot.z if hit else .1) * 36))))
    with open(os.path.join(OUT, 'heights.bin'), 'wb') as file:
        file.write(grid)


def add_extras():
    """One list of parts for each figurine."""
    made = []
    for maker, x, y, turn, size in EXTRAS.values():
        before = set(bpy.context.scene.objects)
        build(maker, Matrix.Translation(at(x, y)) @ Matrix.Rotation(math.radians(turn), 4, 'Z') @ Matrix.Scale(size, 4))
        parts = [item for item in everything() if item not in before]
        if maker is not small_bubu:
            for item in parts:
                if item.type == 'MESH' and len(item.data.polygons) > 30 and not item.data.materials[0].name.startswith('needles'):
                    item.modifiers.new('less', 'DECIMATE').ratio = .5
        made.append(parts)
    return made


def everything():
    return [item for item in bpy.context.scene.objects if item.type in {'MESH', 'CURVE'}]


def census():
    """Triangles of every paint, to see where they are spent."""
    count = {}
    view = bpy.context.evaluated_depsgraph_get()
    for item in everything():
        mesh = item.evaluated_get(view).to_mesh()
        name = item.data.materials[0].name.split('|')[0] if item.data.materials else '?'
        count[name] = count.get(name, 0) + sum(len(face.vertices) - 2 for face in mesh.polygons)
    print('##', sum(count.values()), sorted(count.items(), key=lambda entry: -entry[1])[:16])


def preview(samples, turn):
    add_extras()
    census()
    village()
    census()
    day()
    if turn >= 1000:
        turn -= 1000
        lamps()
    scene = bpy.context.scene
    data = bpy.data.cameras.new('camera')
    data.lens, data.clip_end = 36 * 60 / 10.5, 500
    item = bpy.data.objects.new('camera', data)
    scene.collection.objects.link(item)
    a, tilt = math.radians(turn), math.radians(9)
    item.location = (math.sin(a) * 60 * math.cos(tilt), -math.cos(a) * 60 * math.cos(tilt), 2.6 + 60 * math.sin(tilt))
    item.rotation_euler = (math.pi / 2 - tilt, 0, a)
    scene.camera = item
    scene.render.resolution_x, scene.render.resolution_y = 800, 640
    scene.render.film_transparent = False
    rig.render(f'village/preview-{sys.argv[-1]}', samples)


def icons(samples):
    add_extras()
    village()
    day()
    scene = bpy.context.scene
    scene.render.film_transparent = False
    scene.render.resolution_x = scene.render.resolution_y = 288
    data = bpy.data.cameras.new('camera')
    data.lens, data.clip_start = 36 * 14 / 1.0, 8
    item = bpy.data.objects.new('camera', data)
    scene.collection.objects.link(item)
    scene.camera = item
    # name: height of the middle, width of the view, turn of the camera
    for name, (middle, wide, turn) in {'bubu': (.46, 1.5, 14), 'tree': (1.0, 2.35, 0), 'snowman': (.63, 1.6, 6), 'deer': (.55, 1.7, 14)}.items():
        _, x, y, _, _ = EXTRAS[name]
        aim = at(x, y, middle)
        a, tilt = math.radians(turn), math.radians(12)
        data.lens = 36 * 14 / wide
        item.location = aim + Vector((math.sin(a) * math.cos(tilt), -math.cos(a) * math.cos(tilt), math.sin(tilt))) * 14
        item.rotation_euler = (math.pi / 2 - tilt, 0, a)
        rig.render('village/icon-' + name, samples)


def main():
    words = rig.arguments()
    light = words[1:] == ['light']
    what, samples = words[0], int(words[1]) if len(words) > 1 and not light else 128
    rig.reset()
    if what == 'preview':
        return preview(samples, float(words[2]) if len(words) > 2 else 0)
    if what == 'icons':
        return icons(samples)
    if light:
        return lighter(what)
    size = int(os.environ.get('BAKE_SIZE', 2048))
    count = None
    if what == 'village':
        village()
        item = join(flatten(everything()), what)
    else:
        parts, count = [], len(EXTRAS)
        for index, made in enumerate(add_extras()):
            for part in flatten(made):
                part.data.attributes.new('group', 'INT', 'FACE').data.foreach_set('value', [index] * len(part.data.polygons))
                parts.append(part)
        item = join(parts, what)
        village()
    export(item, what, count)
    if what == 'village':
        heights(item)
    day()
    bake(item, what + '-day', size, samples)
    lamps()
    bake(item, what + '-lamps', size // 2, samples * 2)


if __name__ == '__main__':
    main()
