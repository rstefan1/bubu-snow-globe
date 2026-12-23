"""The figurines inside the globe, the snow they stand on and the turned base.

  blender -b -P figurines.py -- <figurine> [samples]

Real globes hold small painted resin figurines. Each one is modelled here with few triangles; all
the light it receives (with the shadows and the light returned by the snow) is painted once into
its texture. The page only has to show the picture, which every phone can do.

Written files: <name>.bin (see `export`) and <name>.png, packed later by pack.py.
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

import rig
from bubu import along
from props import bumpy, lathe, slab, speckled
from rig import ball, hexa, material, tube

SNOW = .84, .87, .92


def paint(name, color, shine=.12, glow=0, bump=0, scale=6, other=None):
    """A figurine paint. `shine` and `glow` are used by the page, not by the baked light."""
    key = f'{name}|{shine}|{glow}'
    if key in bpy.data.materials:
        return bpy.data.materials[key]
    rgb = hexa(color) if isinstance(color, str) else color
    if glow:
        skin = material(key, (0, 0, 0), 1, emission_color=(*rgb, 1), emission_strength=1)
    else:
        skin = material(key, rgb, .6)
        if other:
            speckled(skin, rgb, hexa(other), scale * .5)
        if bump:
            bumpy(skin, scale, bump, .08, 5)
    skin['shine'], skin['glow'] = shine, glow
    return skin


def snow():
    return paint('snow', SNOW, .25, bump=.45, scale=3)


def box(center, size, skin, turn=(0, 0, 0), edge=.03, segments=1):
    bpy.ops.mesh.primitive_cube_add(size=1, location=center, rotation=[math.radians(a) for a in turn])
    item = bpy.context.object
    item.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if edge:
        soft = item.modifiers.new('edge', 'BEVEL')
        soft.width, soft.segments = edge, segments
    bpy.ops.object.shade_smooth()
    item.data.materials.append(skin)
    return item


def rod(a, b, radius, skin, sides=8, tip=None):
    a, b = Vector(a), Vector(b)
    bpy.ops.mesh.primitive_cone_add(vertices=sides, radius1=radius, radius2=radius if tip is None else tip, depth=(b - a).length,
                                    location=(a + b) / 2, rotation=(b - a).to_track_quat('Z', 'Y').to_euler())
    item = bpy.context.object
    bpy.ops.object.shade_smooth()
    item.data.materials.append(skin)
    return item


def pebble(center, radii, skin, segments=14, rings=9, rotation=(0, 0, 0)):
    return ball('ball', center, radii if isinstance(radii, tuple) else (radii,) * 3, skin, segments=segments, rings=rings, rotation=rotation)


def ring(center, major, minor, skin, tilt=(0, 0, 0), columns=28, rows=8):
    bpy.ops.mesh.primitive_torus_add(major_radius=major, minor_radius=minor, major_segments=columns, minor_segments=rows,
                                     location=center, rotation=[math.radians(a) for a in tilt])
    item = bpy.context.object
    bpy.ops.object.shade_smooth()
    item.data.materials.append(skin)
    return item


def sweep(path, radii, skin, steps=14, fine=14):
    """A soft tube with a changing radius, closed at its end."""
    path = [Vector(p) for p in path]
    corners, faces = [], []
    for i in range(fine):
        t = i / (fine - 1) * (len(path) - 1)
        way = (along(path, min(t + .05, len(path) - 1)) - along(path, max(t - .05, 0))).normalized()
        frame = way.to_track_quat('Z', 'Y').to_matrix()
        for j in range(steps):
            a = j / steps * 2 * math.pi
            corners.append(along(path, t) + frame @ Vector((math.cos(a), math.sin(a), 0)) * max(.01, along(radii, t)))
    for i in range(fine - 1):
        for j in range(steps):
            k = (j + 1) % steps
            faces.append((i * steps + j, i * steps + k, (i + 1) * steps + k, (i + 1) * steps + j))
    faces.append(tuple(range((fine - 1) * steps, fine * steps)))
    mesh = bpy.data.meshes.new('sweep')
    mesh.from_pydata(corners, [], faces)
    mesh.polygons.foreach_set('use_smooth', [True] * len(faces))
    item = bpy.data.objects.new('sweep', mesh)
    bpy.context.scene.collection.objects.link(item)
    mesh.materials.append(skin)
    return item


def solid(corners, faces, skin, edge=0, smooth=False):
    mesh = bpy.data.meshes.new('solid')
    mesh.from_pydata(corners, [], faces)
    item = bpy.data.objects.new('solid', mesh)
    bpy.context.scene.collection.objects.link(item)
    mesh.materials.append(skin)
    if edge:
        soft = item.modifiers.new('edge', 'BEVEL')
        soft.width, soft.segments = edge, 2
    if smooth or edge:
        mesh.polygons.foreach_set('use_smooth', [True] * len(faces))
    return item


def prism(wide, deep, low, high, skin, edge=0, y=0):
    """A roof shape: a triangle seen from the front, pulled back."""
    a, b = wide / 2, deep / 2
    return solid([(-a, y - b, low), (a, y - b, low), (0, y - b, high), (-a, y + b, low), (a, y + b, low), (0, y + b, high)],
                 [(0, 1, 2), (5, 4, 3), (0, 3, 4, 1), (1, 4, 5, 2), (2, 5, 3, 0)], skin, edge)


def heap(points, seed=1):
    """Snow gathered at the foot of a figurine."""
    random.seed(seed)
    for x, y, r in points:
        pebble((x, y, -.05), (r * random.uniform(.9, 1.2), r * random.uniform(.8, 1.1), r * random.uniform(.32, .46)), snow(), 16, 8)


def lights(points, seed=2):
    colors = ['#ffb347', '#ff3b30', '#4cd964', '#4aa8ff', '#ffd84a']
    for i, spot in enumerate(points):
        pebble(spot, .052, paint(f'lamp{i % 5}', colors[i % 5], .5, .85), 6, 5)


def slopes(half, deep, low, high, thick, skin, y=0, edge=.07):
    """The two sides of a roof, as thick boards."""
    length, angle = math.hypot(half, high - low), math.degrees(math.atan2(high - low, half))
    for side in (-1, 1):
        box((side * half / 2, y, (low + high) / 2), (length + thick * .6, deep, thick), skin, (0, side * angle, 0), edge, 2)


def house():
    wood = paint('logs', '#7a4722', .12, bump=.6, scale=5, other='#a5683a')
    dark = paint('beam', '#4a2914', .12, bump=.4)
    for i in range(7):
        z = .14 + i * .215
        for y in (-.98, .98):
            rod((-1.42, y, z), (1.42, y, z), .118, wood, 7)
        for x in (-1.24, 1.24):
            rod((x, -1.16, z + .1), (x, 1.16, z + .1), .118, wood, 7)
    prism(2.55, 1.9, 1.55, 2.75, wood)
    slopes(1.72, 2.7, 1.32, 2.9, .1, dark)
    white = snow()
    slopes(1.7, 2.74, 1.44, 3.02, .2, white, edge=.09)
    sweep([(0, -1.4, 3.05), (0, 0, 3.09), (0, 1.4, 3.05)], [.13, .15, .13], white, 10, 6)
    brick = paint('brick', '#8c3b2a', .08, bump=.7, scale=9, other='#b25a44')
    box((.85, .35, 2.75), (.5, .5, 1.25), brick)
    box((.85, .35, 3.42), (.66, .66, .16), snow(), edge=.06, segments=2)
    warm = paint('window', '#ffb14a', .6, 1)
    for x in (-.72, .72):
        box((x, -1.09, .88), (.52, .06, .58), warm, edge=0)
        for dx in (-.29, 0, .29):
            box((x + dx, -1.13, .88), (.055, .06, .68), dark, edge=0)
        for dz in (-.32, 0, .32):
            box((x, -1.13, .88 + dz), (.62, .06, .055), dark, edge=0)
        box((x, -1.17, .54), (.7, .16, .09), snow(), edge=.03)
    pebble((0, -.99, 2.06), (.24, .06, .24), warm, 16, 8)
    ring((0, -1.02, 2.06), .25, .045, dark, (90, 0, 0), 18, 6)
    for x in (-1.36, 1.36):
        box((x, .1, .9), (.05, .5, .5), warm, edge=0)
    box((0, -1.08, .62), (.52, .1, 1.12), paint('door', '#7d1420', .3, bump=.3), edge=.02)
    pebble((.16, -1.16, .6), .04, paint('knob', '#e2b04a', .9), 6, 5)
    ring((0, -1.16, .86), .15, .05, paint('wreath', '#1e5a30', .15, bump=.8, scale=14), (90, 0, 0), 16, 6)
    box((0, -1.42, .07), (.8, .55, .14), snow(), edge=.05, segments=2)
    spots = []
    for side in (-1, 1):
        for i in range(8):
            t = i / 7.5
            spots.append((side * (1.72 - 1.72 * t), -1.43, 1.36 + 1.62 * t))
    lights(spots)
    heap([(-1.5, -.8, .5), (1.5, -.6, .55), (-1.4, .9, .5), (1.4, .9, .5), (.95, -1.35, .36), (-1, -1.4, .34)])


def church():
    wood = paint('oak', '#6b4122', .1, bump=.7, scale=4, other='#8f5c33')
    shingle = paint('shingle', '#4b3324', .1, bump=1, scale=9, other='#6d4c35')
    white, warm = snow(), paint('window', '#ffb14a', .6, 1)
    box((0, .5, .62), (1.7, 2.6, 1.24), wood)
    for i in range(6):
        for x in (-.86, .86):
            rod((x, -.86, .1 + i * .21), (x, 1.86, .1 + i * .21), .11, wood, 6)
    slopes(1.28, 3.0, 1.02, 2.75, .13, shingle, .5)
    slopes(1.02, 3.02, 1.5, 2.86, .12, white, .5, .05)
    prism(1.72, 2.5, 1.2, 2.7, wood, y=.5)
    box((0, -.95, 1.5), (.86, .86, 3.0), wood)
    for x in (-.36, .36):
        for y in (-1.31, -.59):
            rod((x, y, 3), (x, y, 3.5), .05, wood, 6)
    box((0, -.95, 3.03), (1.12, 1.12, .1), shingle)
    pebble((0, -.95, 3.24), (.17, .17, .19), paint('bell', '#d6a23e', .9), 12, 8)
    lathe('spire', [(.86, 3.46), (.7, 3.56), (.4, 3.95), (.2, 4.5), (.03, 5.35)], shingle, 8, False).location = (0, -.95, 0)
    lathe('spire snow', [(.8, 3.56), (.62, 3.68), (.36, 4.06), (.24, 4.2)], white, 8, True).location = (0, -.95, 0)
    gold = paint('gold', '#e0b04c', .9)
    rod((0, -.95, 5.3), (0, -.95, 5.85), .035, gold, 6)
    rod((-.17, -.95, 5.63), (.17, -.95, 5.63), .035, gold, 6)
    box((0, -1.4, .55), (.5, .06, 1.02), paint('door', '#4a2413', .3, bump=.4), edge=.02)
    pebble((0, -1.4, 1.62), (.17, .05, .3), warm, 12, 8)
    for y in (-.2, .55, 1.3):
        for x in (-.96, .96):
            pebble((x, y, .72), (.06, .16, .32), warm, 12, 8)
    box((0, -1.68, .06), (.8, .6, .13), white, edge=.05, segments=2)
    heap([(-1.1, -.7, .45), (1.1, -.7, .5), (-1.15, 1.1, .5), (1.15, 1.2, .5), (0, 1.95, .6), (.7, -1.5, .35), (-.7, -1.5, .35)], 4)


def needles():
    """Green with snow on everything that looks up."""
    key = 'needles|0.1|0'
    if key in bpy.data.materials:
        return bpy.data.materials[key]
    skin = bumpy(material(key, roughness=.8), 13, 1, .12, 6)
    skin['shine'], skin['glow'] = .1, 0
    nodes, links = skin.node_tree.nodes, skin.node_tree.links
    where = nodes.new('ShaderNodeTexCoord')
    noise = nodes.new('ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value, noise.inputs['Detail'].default_value = 7, 6
    links.new(where.outputs['Object'], noise.inputs['Vector'])
    green = nodes.new('ShaderNodeValToRGB')
    green.color_ramp.elements[0].position, green.color_ramp.elements[1].position = .35, .7
    green.color_ramp.elements[0].color, green.color_ramp.elements[1].color = (*hexa('#0f3a22'), 1), (*hexa('#35703f'), 1)
    links.new(noise.outputs['Fac'], green.inputs['Fac'])
    drift = nodes.new('ShaderNodeAttribute')
    drift.attribute_name = 'snow'
    total = nodes.new('ShaderNodeMath')
    total.operation = 'ADD'
    links.new(drift.outputs['Fac'], total.inputs[0])
    links.new(noise.outputs['Fac'], total.inputs[1])
    edge = nodes.new('ShaderNodeMapRange')
    edge.inputs['From Min'].default_value, edge.inputs['From Max'].default_value = 1.02, 1.16
    links.new(total.outputs['Value'], edge.inputs['Value'])
    mix = nodes.new('ShaderNodeMix')
    mix.data_type = 'RGBA'
    links.new(edge.outputs['Result'], mix.inputs['Factor'])
    links.new(green.outputs['Color'], mix.inputs[6])
    mix.inputs[7].default_value = (*SNOW, 1)
    links.new(mix.outputs[2], nodes['Principled BSDF'].inputs['Base Color'])
    return skin


def tree(x, y, height, wide, tiers=7, snowy=.45, seed=1, points=22):
    """Tiers of drooping branches; returns places for ornaments on the tips."""
    rng = random.Random(seed)
    rod((x, y, 0), (x, y, height * .2), wide * .1, paint('trunk', '#4b2f1c', .08, bump=.6))
    tips = []
    for tier in range(tiers):
        t = tier / tiers
        top = height * (.3 + .7 * (t + 1.35 / tiers)) if tier < tiers - 1 else height
        low = height * (.12 + .86 * t)
        radius = wide * (1 - t) ** .82 + wide * .05
        corners, faces, drift = [(x, y, min(top, height))], [], [snowy * .4]
        rows = (.42, .78, 1)
        spin = rng.random() * 6.28
        for row, part in enumerate(rows):
            for i in range(points):
                a = spin + i / points * 2 * math.pi
                out = 1 if i % 2 else .74
                reach = radius * part * (1 - (1 - out) * part ** 1.5) * rng.uniform(.93, 1.06)
                fall = (min(top, height) - low) * part ** .8 + (.06 * height / tiers if i % 2 else -.05 * height / tiers) * part
                corners.append((x + math.cos(a) * reach, y + math.sin(a) * reach, min(top, height) - fall))
                drift.append(snowy * (.5 + part * (.75 if i % 2 else .35)))
                if row == 2 and i % 2:
                    tips.append(Vector((x + math.cos(a) * reach * .97, y + math.sin(a) * reach * .97, min(top, height) - fall)))
        for i in range(points):
            j = (i + 1) % points
            faces.append((0, 1 + i, 1 + j))
            for row in range(2):
                a, b = 1 + row * points, 1 + (row + 1) * points
                faces += [(a + i, b + i, b + j, a + j)]
        base = len(corners)
        corners.append((x, y, low + (top - low) * .3))
        drift.append(0)
        faces += [(base, 1 + 2 * points + (i + 1) % points, 1 + 2 * points + i) for i in range(points)]
        item = solid(corners, faces, needles(), smooth=True)
        layer = item.data.attributes.new('snow', 'FLOAT', 'POINT')
        layer.data.foreach_set('value', drift)
    return tips


def fir():
    tips = tree(0, 0, 4.5, 1.65, 8, .5, 3, 26)
    rng = random.Random(6)
    rng.shuffle(tips)
    colors = ['#c3101f', '#e2ad3c', '#c3101f', '#cfd6e2', '#2f6fc4']
    for i, tip in enumerate(tips[:34]):
        size = .135 if tip.z < 2.6 else .1
        pebble(tip + Vector((0, 0, -size * .5)), size, paint(f'bauble{i % 5}', colors[i % 5], 1), 10, 7)
    lights([tip * .96 + Vector((0, 0, .1)) for tip in tips[34:80]])
    star([0, 0, 4.72], .36)
    heap([(.9, -.7, .45), (-.9, -.5, .5), (.2, 1, .5)], 5)


def star(center, size):
    gold = paint('star', '#ffcf5a', .9, .8)
    corners = [(center[0], center[1] - size * .3, center[2]), (center[0], center[1] + size * .3, center[2])]
    for i in range(10):
        r = size * (1 if i % 2 == 0 else .42)
        corners.append((center[0] + math.sin(i * math.pi / 5) * r, center[1], center[2] + math.cos(i * math.pi / 5) * r))
    faces = [f for i in range(10) for f in ((0, 2 + (i + 1) % 10, 2 + i), (1, 2 + i, 2 + (i + 1) % 10))]
    solid(corners, faces, gold)


def forest():
    tree(-.5, .5, 4.3, 1.25, 7, .78, 1, 22)
    tree(1.05, .1, 3.1, 1.0, 6, .82, 2, 20)
    tree(-1.35, -.6, 2.4, .85, 5, .8, 3, 18)
    tree(.35, -1.05, 1.7, .62, 5, .86, 4, 16)
    heap([(-.5, -.4, .7), (1.1, -.8, .5), (.2, .9, .8), (-1.5, .2, .5)], 6)


def snowman():
    white = snow()
    pebble((0, 0, .98), (1.18, 1.14, 1.06), white, 28, 18)
    pebble((0, 0, 2.42), (.86, .84, .8), white, 26, 16)
    pebble((0, 0, 3.5), (.62, .61, .58), white, 24, 15)
    coal = paint('coal', '#15110f', .6)
    for x in (-.2, .2):
        pebble((x, -.56, 3.62), .07, coal, 10, 7)
    for i in range(-3, 4):
        pebble((i * .085, -.565 + abs(i) * .012, 3.27 + i * i * .012), .035, coal, 7, 5)
    for z, y in ((2.75, -.8), (2.42, -.86), (2.1, -.8)):
        pebble((0, y, z), .075, coal, 10, 7)
    rod((0, -.5, 3.48), (.05, -1.12, 3.43), .1, paint('carrot', '#e26a12', .2, bump=.3), 10, .012)
    wool = paint('wool', '#b8141f', .05, bump=.9, scale=16)
    ring((0, 0, 3.0), .6, .15, wool, (6, 0, 0), 30, 9)
    sweep([(.35, -.6, 2.98), (.45, -.85, 2.6), (.42, -.92, 2.2)], [.15, .16, .17], wool, 8, 7)
    hat = paint('hat', '#1d1a1e', .3, bump=.2)
    top = lathe('hat', [(0, 4.02), (.84, 4.0), (.86, 4.05), (.55, 4.1), (.52, 4.2), (.55, 4.85), (.5, 4.92), (0, 4.93)], hat, 26)
    top.rotation_euler[1] = .06
    band = lathe('band', [(.54, 4.1), (.555, 4.12), (.56, 4.3), (.545, 4.31)], paint('band', '#b8141f', .2), 26)
    band.rotation_euler[1] = .06
    pebble((-.2, -.05, 4.97), (.32, .3, .08), white, 12, 6)
    stick = paint('stick', '#4d301c', .1, bump=.6)
    for side in (-1, 1):
        rod((side * .75, 0, 2.55), (side * 1.62, -.1, 3.15), .055, stick, 6, .035)
        for dx, dz in ((.18, .28), (.3, .06)):
            rod((side * 1.5, -.09, 3.06), (side * (1.5 + dx), -.12, 3.06 + dz), .032, stick, 5, .018)
    heap([(-.9, -.4, .5), (.9, -.3, .5), (.2, .9, .6)], 7)


def small_bubu():
    import bubu
    keep = bubu.fabric

    def painted(name, color, dark, picture=None, bright=1.0):
        skin = keep(name, color, 1.0, picture, bright)
        bumpy(skin, 1.6, .9, .35, 5)
        skin['shine'], skin['glow'] = .06, 0
        return skin
    bubu.fabric = painted
    root = bubu.build(fur=False)['root']
    bubu.hat(root, '#b3121d', '#f4efe4', '#f4efe4')
    for skin in bpy.data.materials:
        if 'shine' not in skin:
            skin['shine'], skin['glow'] = (.9 if skin.name == 'bead' else .08), 0
    for item in list(bpy.context.scene.objects):
        for slot in list(item.modifiers):
            if slot.type == 'PARTICLE_SYSTEM':
                item.modifiers.remove(slot)
        if item.type == 'MESH' and len(item.data.polygons) > 200:
            less = item.modifiers.new('less', 'DECIMATE')
            small = item.name.startswith(('leg', 'knob', 'nose', 'eye', 'pompon'))
            less.ratio = (130 if small else 380) / len(item.data.polygons)
        if item.type == 'CURVE':
            item.data.bevel_resolution, item.data.resolution_u = 1, 2
    root.scale = (.235,) * 3
    root.location = (0, .35, 0)
    root.rotation_euler[2] = math.radians(14)
    heap([(-1.3, -1.0, .4), (1.4, .4, .5), (0, 2.2, .6)], 8)


def santa():
    red, white = paint('coat', '#b1101c', .08, bump=.5, scale=9), paint('fluff', '#f1ece2', .05, bump=1, scale=12)
    black, gold = paint('belt', '#17120f', .5), paint('gold', '#e0b04c', .9)
    skin = paint('skin', '#e8ab8c', .2)
    lathe('coat', [(0, .5), (1.12, .5), (1.16, .62), (1.12, 1.2), (1.08, 1.7), (.98, 2.2), (.78, 2.62), (.45, 2.85), (0, 2.9)], red, 28)
    ring((0, 0, .58), 1.08, .17, white, columns=30)
    lathe('belt', [(1.09, 1.36), (1.13, 1.38), (1.12, 1.66), (1.08, 1.68)], black, 28)
    box((0, -1.12, 1.52), (.42, .1, .38), gold, edge=.03)
    box((0, -1.16, 1.52), (.24, .06, .2), black, edge=0)
    sweep([(0, -1.0, 2.45), (0, -1.16, 1.9), (0, -1.15, 1.7)], [.12, .13, .12], white, 7, 6)
    for x in (-.45, .45):
        pebble((x, -.2, .28), (.36, .52, .3), black, 14, 9)
    pebble((0, -.1, 3.25), (.6, .58, .6), skin, 20, 13)
    pebble((0, -.42, 2.86), (.58, .42, .62), white, 20, 13)
    for side in (-1, 1):
        pebble((side * .2, -.76, 3.12), (.24, .13, .11), white, 12, 7, (0, side * .35, 0))
        pebble((side * .2, -.64, 3.42), .06, black, 8, 6)
        pebble((side * .32, -.6, 3.22), (.11, .06, .09), paint('blush', '#d9705e', .2), 8, 6)
        sweep([(side * .72, 0, 2.5), (side * 1.18, -.3, 2.05), (side * 1.12, -.78, 1.9)], [.3, .28, .24], red, 12, 8)
        ring((side * 1.12, -.8, 1.9), .23, .1, white, (80, 0, 0), 14, 6)
        pebble((side * 1.1, -1.0, 1.9), .2, black, 10, 7)
    pebble((0, -.72, 3.28), .105, paint('nose', '#d98570', .3), 10, 7)
    sweep([(0, 0, 3.55), (0, .05, 3.95), (.1, .1, 4.3), (.5, .1, 4.5), (.85, .02, 4.2)], [.6, .5, .36, .24, .13], red, 16, 12)
    ring((0, -.03, 3.62), .56, .16, white, (6, 0, 0), 24, 8)
    pebble((.9, 0, 4.08), .2, white, 10, 7)
    bag = paint('bag', '#8a6238', .06, bump=.7, scale=7)
    pebble((1.15, .75, .95), (.85, .8, .95), bag, 18, 12)
    sweep([(1.1, .7, 1.7), (1.05, .65, 1.95), (1.05, .6, 2.25)], [.3, .22, .42], bag, 12, 6)
    gift((.95, .5, 2.05), .42, 25, '#1f6b45', '#e6c26a')
    heap([(-.9, .5, .5), (.3, 1.1, .5), (1.6, .2, .4)], 9)


def gift(center, size, turn, paper, band):
    a, b = paint(paper, paper, .4), paint(band, band, .7)
    x, y, z = center
    box((x, y, z + size / 2), (size, size, size), a, (0, 0, turn))
    box((x, y, z + size / 2), (size * .2, size * 1.04, size * 1.04), b, (0, 0, turn), 0)
    box((x, y, z + size / 2), (size * 1.04, size * .2, size * 1.04), b, (0, 0, turn), 0)
    for side in (-1, 1):
        a = math.radians(turn + 45)
        pebble((x + side * math.cos(a) * size * .2, y + side * math.sin(a) * size * .2, z + size * 1.13), (size * .22, size * .1, size * .13), b, 8, 6, (0, -side * .5, a))


def reindeer():
    fur = paint('fur', '#7b4a26', .06, bump=.6, scale=10, other='#9b6538')
    pale, dark = paint('pale', '#dcc4a0', .06, bump=.5, scale=10), paint('hoof', '#23160f', .4)
    pebble((.15, .1, 1.95), (1.05, .56, .6), fur, 22, 14)
    pebble((-.62, .1, 2.05), (.5, .5, .58), fur, 18, 12)
    pebble((1.18, .1, 2.12), (.16, .14, .24), pale, 10, 7, (0, .5, 0))
    for x, y in ((-.62, -.2), (-.5, .42), (.75, -.2), (.88, .42)):
        sweep([(x, y, 1.8), (x - .04, y, 1.05), (x + .02, y, .6), (x, y, .14)], [.23, .13, .1, .11], fur, 9, 8)
        rod((x, y, 0), (x, y, .2), .13, dark, 9, .11)
    sweep([(-.75, .1, 2.2), (-1.05, .06, 2.75), (-1.15, .02, 3.25)], [.42, .31, .27], fur, 14, 9)
    pebble((-1.28, -.08, 3.4), (.4, .3, .32), fur, 18, 12, (0, 0, .25))
    pebble((-1.62, -.18, 3.27), (.27, .2, .2), pale, 14, 9, (0, 0, .25))
    pebble((-1.86, -.25, 3.33), .1, paint('red nose', '#ff2a1a', .9, .75), 10, 7)
    for side in (-1, 1):
        y = .02 + side * .27
        pebble((-1.42, y - .06 - .02 * side, 3.52), .052, dark, 8, 6)
        pebble((-1.05, y + side * .16, 3.56), (.08, .22, .1), fur, 9, 6, (side * .5, 0, 0))
        horn = paint('horn', '#b08d5e', .15, bump=.4)
        sweep([(-1.12, y * .6, 3.65), (-.98, y + side * .28, 4.05), (-1.15, y + side * .5, 4.5), (-1.3, y + side * .5, 4.85)], [.07, .062, .05, .02], horn, 7, 9)
        for a, b in (((-1.0, y + side * .26, 4.0), (-1.38, y + side * .3, 4.25)), ((-1.1, y + side * .44, 4.35), (-.8, y + side * .62, 4.7))):
            rod(a, b, .045, horn, 6, .015)
    ring((-1.0, .06, 2.72), .36, .11, paint('wool', '#b8141f', .05, bump=.9, scale=16), (0, -24, 0), 22, 8)
    pebble((-1.24, -.24, 2.55), .12, paint('gold', '#e0b04c', .9), 10, 7)
    heap([(-.6, -.7, .4), (.8, .8, .5), (.9, -.6, .4), (-.9, .7, .45)], 10)


def sleigh():
    red, gold = paint('lacquer', '#a50f1b', .7), paint('gold', '#e0b04c', .9)
    side = [(-1.75, .9), (-1.95, 1.9), (-1.6, 2.35), (-1.25, 2.1), (-1.1, 1.45), (-.2, 1.25), (.7, 1.35), (1.2, 1.9), (1.75, 2.1), (1.85, 1.75), (1.55, 1.1), (1.2, .72), (-1.4, .66)]
    for _ in range(2):
        side = [p for i in range(len(side)) for p in (tuple(.75 * a + .25 * b for a, b in zip(side[i], side[(i + 1) % len(side)])),
                                                       tuple(.25 * a + .75 * b for a, b in zip(side[i], side[(i + 1) % len(side)])))]
    for y in (-.85, .85):
        item = slab('side', side, .12, red, .03, (0, y, 0), (math.pi / 2, 0, 0))
        item.data.bevel_resolution = 1
        tube('trim', [(a, y * 1.06, b) for a, b in side[3:32]], .04, gold, resolution=1).data.resolution_u = 2
        runner = tube('runner', [(2.15, y, .95), (2.35, y, .55), (1.9, y, .2), (.8, y, .13), (-1, y, .13), (-2.0, y, .16)], .07, gold, resolution=2)
        runner.data.resolution_u = 6
        for x in (-1.2, .2, 1.2):
            rod((x, y, .15), (x, y * .95, .8), .055, gold, 7)
    box((0, 0, .78), (2.9, 1.7, .14), red)
    box((-1.62, 0, 1.6), (.14, 1.7, 1.4), red, (0, -8, 0))
    box((1.5, 0, 1.4), (.14, 1.7, .9), red, (0, 28, 0))
    gift((-.75, -.25, .85), 1.0, 12, '#1f6b45', '#e6c26a')
    gift((.5, -.3, .85), .85, -14, '#efe6d2', '#b1101c')
    gift((-.2, .4, .85), 1.1, 30, '#27518f', '#dfe4ec')
    gift((-.45, .05, 1.9), .66, 40, '#b1101c', '#e6c26a')
    bear = paint('bear', '#9a6a3c', .05, bump=.9, scale=14)
    pebble((.6, .15, 2.05), (.36, .33, .4), bear, 16, 10)
    pebble((.6, .1, 2.62), .3, bear, 16, 10)
    pebble((.6, -.17, 2.56), (.13, .1, .1), paint('muzzle', '#d9ba8c', .05), 10, 7)
    pebble((.6, -.26, 2.6), .04, paint('coal', '#15110f', .6), 6, 5)
    for x in (.38, .82):
        pebble((x, .12, 2.86), (.11, .07, .11), bear, 10, 7)
    for x in (.5, .7):
        pebble((x, -.17, 2.68), .032, paint('coal', '#15110f', .6), 6, 5)
    heap([(-1.5, -1.1, .45), (1.3, 1.1, .5), (.2, -1.1, .35)], 11)


def lamp():
    iron = paint('iron', '#1f2b28', .45, bump=.25)
    lathe('post', [(0, 0), (.42, 0), (.42, .16), (.3, .26), (.24, .6), (.15, .74), (.1, .9), (.085, 2.5), (.14, 2.58), (.08, 2.7), (.08, 3.05), (.2, 3.16), (.3, 3.24)], iron, 14)
    lathe('glass', [(.24, 3.26), (.38, 3.9), (0, 3.92)], paint('lamp glass', '#ffc873', .7, 1), 6, False)
    for i in range(6):
        a = i * math.pi / 3
        rod((math.cos(a) * .25, math.sin(a) * .25, 3.24), (math.cos(a) * .4, math.sin(a) * .4, 3.92), .03, iron, 5)
    lathe('roof', [(.52, 3.88), (.5, 3.96), (.2, 4.22), (.07, 4.28), (.07, 4.4), (0, 4.44)], iron, 12)
    lathe('roof snow', [(.47, 3.99), (.4, 4.12), (.2, 4.28), (0, 4.34)], snow(), 12)
    ring((0, -.12, 2.3), .42, .12, paint('wreath', '#1e5a30', .15, bump=1, scale=14), (90, 0, 0), 22, 8)
    red = paint('satin', '#b8141f', .5)
    for side in (-1, 1):
        pebble((side * .15, -.27, 1.92), (.15, .06, .1), red, 9, 6, (0, side * .5, 0))
        sweep([(side * .03, -.27, 1.9), (side * .12, -.28, 1.7), (side * .16, -.27, 1.5)], [.05, .05, .06], red, 6, 5)
    lights([(math.cos(a) * .42, -.25, 2.3 + math.sin(a) * .42) for a in [i * math.pi / 4 for i in range(8)]])
    bench = paint('bench', '#7a4722', .15, bump=.6, scale=5, other='#a5683a')
    for y, z in ((.15, .72), (-.08, .72), (-.31, .72)):
        box((1.35, y, z), (1.7, .19, .08), bench)
    for z in (1.05, 1.3):
        box((1.35, .32, z), (1.7, .08, .2), bench, (-10, 0, 0))
    for x in (.7, 2.0):
        box((x, 0, .35), (.08, .6, .7), iron)
        box((x, .33, .95), (.08, .08, .95), iron, (-10, 0, 0))
    box((1.35, -.08, .8), (1.6, .56, .1), snow(), edge=.05, segments=2)
    box((1.35, .33, 1.45), (1.66, .16, .1), snow(), edge=.04, segments=2)
    heap([(-.5, .3, .5), (.3, -.4, .4), (2.1, -.5, .4), (1.2, .7, .5)], 12)


def train():
    green, red, black = paint('green lacquer', '#17573a', .65), paint('lacquer', '#a50f1b', .65), paint('iron', '#1b1a1c', .5)
    gold, white, warm = paint('gold', '#e0b04c', .9), snow(), paint('window', '#ffb14a', .6, 1)
    box((.1, 0, .72), (3.5, 1.05, .26), red)
    rod((-1.6, 0, 1.42), (.55, 0, 1.42), .56, green, 22)
    for x in (-1.45, -.7, .1):
        ring((x, 0, 1.42), .565, .035, gold, (0, 90, 0), 24, 5)
    rod((-1.75, 0, 1.42), (-1.58, 0, 1.42), .5, black, 22)
    pebble((-1.78, 0, 1.42), (.06, .2, .2), gold, 14, 8)
    pebble((-1.72, 0, 1.98), (.12, .17, .17), warm, 12, 8)
    lathe('chimney', [(.2, 1.9), (.19, 2.45), (.34, 2.72), (.36, 2.84), (.22, 2.86)], black, 16).location = (-1.18, 0, 0)
    lathe('chimney snow', [(.35, 2.85), (.28, 2.93), (0, 2.96)], white, 16).location = (-1.18, 0, 0)
    pebble((-.35, 0, 1.98), (.26, .26, .3), gold, 14, 9)
    box((1.15, 0, 1.75), (1.25, 1.15, 1.85), green)
    for y in (-.6, .6):
        box((1.15, y, 2.1), (.72, .04, .6), warm, edge=0)
        for x in (.77, 1.15, 1.53):
            box((x, y * 1.03, 2.1), (.06, .05, .68), gold, edge=0)
        box((1.15, y * 1.03, 1.78), (.82, .05, .06), gold, edge=0)
        box((1.15, y * 1.03, 2.42), (.82, .05, .06), gold, edge=0)
    box((.51, 0, 2.2), (.04, .7, .4), warm, edge=0)
    box((1.15, 0, 2.74), (1.6, 1.42, .12), red)
    box((1.15, 0, 2.86), (1.55, 1.36, .18), white, edge=.08, segments=2)
    pebble((-.8, 0, 1.92), (.6, .3, .1), white, 14, 7)
    for y in (-.6, .6):
        for x, r in ((-1.2, .4), (-.3, .4), (.75, .52), (1.6, .34)):
            rod((x, y - .07, r + .08), (x, y + .07, r + .08), r, red, 18)
            ring((x, y, r + .08), r, .06, black, (90, 0, 0), 20, 5)
            pebble((x, y * 1.13, r + .08), (.1, .05, .1), gold, 8, 6)
        box((-.2, y * 1.2, .5), (2.1, .06, .1), gold, edge=0)
    solid([(-1.7, -.6, .62), (-1.7, .6, .62), (-2.2, 0, .12), (-1.7, -.6, .12), (-1.7, .6, .12)], [(0, 2, 1), (0, 3, 2), (1, 2, 4), (0, 1, 4, 3), (3, 4, 2)], red)
    ring((-1.86, 0, 1.42), .3, .09, paint('wreath', '#1e5a30', .15, bump=1, scale=14), (0, 90, 0), 18, 7)
    steel, sleeper = paint('steel', '#8d9299', .8), paint('sleeper', '#4b2f1c', .08, bump=.5)
    for y in (-.6, .6):
        box((0, y, .05), (4.5, .09, .1), steel, edge=0)
    for i in range(9):
        box((-2 + i * .5, 0, .0), (.2, 1.7, .08), sleeper, edge=0)


def penguin():
    black, white = paint('feathers', '#1d2229', .25, bump=.35, scale=9), paint('belly', '#efece4', .12, bump=.35, scale=9)
    orange = paint('orange', '#e58a1c', .35)
    pebble((0, 0, 1.55), (1.1, .98, 1.42), black, 26, 18)
    pebble((0, -.22, 1.45), (.84, .84, 1.2), white, 24, 16)
    pebble((0, 0, 3.15), (.82, .76, .74), black, 24, 16)
    for side in (-1, 1):
        pebble((side * .27, -.3, 3.14), (.38, .5, .46), white, 16, 11)
        pebble((side * .26, -.745, 3.28), (.085, .06, .1), paint('coal', '#15110f', .9), 10, 7)
        pebble((side * 1.08, -.05, 1.75), (.17, .42, .85), black, 14, 10, (0, side * -.38, 0))
        pebble((side * .45, -.55, .1), (.36, .55, .13), orange, 14, 8, (0, 0, side * -.25))
        pebble((side * .47, -.72, 3.0), (.12, .05, .08), paint('blush', '#e8988c', .2), 8, 6)
    rod((0, -.68, 3.08), (0, -1.12, 3.0), .16, orange, 10, .02)
    wool = paint('wool', '#b8141f', .05, bump=.9, scale=16)
    ring((0, -.03, 2.56), .72, .17, wool, (4, 0, 0), 30, 9)
    sweep([(-.4, -.72, 2.5), (-.5, -1.02, 2.1), (-.48, -1.08, 1.6)], [.16, .18, .2], wool, 8, 7)
    sweep([(0, 0, 3.6), (0, .02, 3.95), (.05, .02, 4.2)], [.78, .6, .16], wool, 18, 9)
    ring((0, 0, 3.62), .74, .15, paint('fluff', '#f1ece2', .05, bump=1, scale=12), columns=26)
    pebble((.05, .02, 4.36), .22, paint('fluff', '#f1ece2', .05, bump=1, scale=12), 12, 8)
    heap([(-.9, .4, .5), (.9, .5, .5)], 13)


def ground():
    """The snow in the globe: a soft mound that reaches the glass."""
    rng = np.random.default_rng(3)
    waves = [(rng.uniform(.5, 1.6), rng.uniform(0, 6.28), rng.uniform(0, 6.28)) for _ in range(7)]
    corners, faces, rows, steps = [(0, 0, 0)], [], 14, 48
    for row in range(1, rows + 1):
        r = row / rows * 4.12
        for i in range(steps):
            a = i / steps * 2 * math.pi
            x, y = math.cos(a) * r, math.sin(a) * r
            z = -.52 * (r / 4.12) ** 2.2 + .05 * sum(math.sin(x * f * math.cos(d) + y * f * math.sin(d) + p) for f, d, p in waves) * min(1, r / 2) * (1 - (r / 4.12) ** 6)
            corners.append((x, y, z))
    faces += [(0, 1 + i, 1 + (i + 1) % steps) for i in range(steps)]
    for row in range(rows - 1):
        for i in range(steps):
            a, b, j = 1 + row * steps, 1 + (row + 1) * steps, (i + 1) % steps
            faces.append((a + i, b + i, b + j, a + j))
    solid(corners, faces, paint('ground', SNOW, .3, bump=.7, scale=2.6), smooth=True)


# The turned base, from the collar that holds the glass to the foot: (radius, height above the table).
# It is low, to leave the screen to the glass.
LOW = .72
BASE = [(radius, height * LOW) for radius, height in [(3.62, 3.95), (3.86, 4.0), (4.02, 3.9), (4.06, 3.72), (3.98, 3.58), (4.02, 3.46), (4.2, 3.34), (4.42, 3.05), (4.58, 2.6),
        (4.68, 2.05), (4.74, 1.5), (4.72, 1.2), (4.86, 1.12), (5.12, 1.02), (5.26, .82), (5.28, .55), (5.2, .32), (5.24, .2), (5.2, 0), (4.7, 0), (0, .02)]]


def base(kind):
    steps = 72
    shine = {'walnut': .4, 'red': .75, 'gold': 1, 'silver': 1, 'white': .55, 'blue': .75}[kind]
    if kind == 'walnut':
        skin = paint('walnut', '#4a2612', shine)
        nodes, links = skin.node_tree.nodes, skin.node_tree.links
        where = nodes.new('ShaderNodeTexCoord')
        stretch = nodes.new('ShaderNodeMapping')
        stretch.inputs['Scale'].default_value = (.35, .35, 2.4)
        links.new(where.outputs['Object'], stretch.inputs['Vector'])
        grain = nodes.new('ShaderNodeTexNoise')
        grain.inputs['Scale'].default_value, grain.inputs['Detail'].default_value, grain.inputs['Distortion'].default_value = 1.6, 9, 1.4
        links.new(stretch.outputs['Vector'], grain.inputs['Vector'])
        ramp = nodes.new('ShaderNodeValToRGB')
        ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[1].position = .34, .66
        ramp.color_ramp.elements[0].color, ramp.color_ramp.elements[1].color = (*hexa('#3a1c0c'), 1), (*hexa('#8a5229'), 1)
        links.new(grain.outputs['Fac'], ramp.inputs['Fac'])
        links.new(ramp.outputs['Color'], nodes['Principled BSDF'].inputs['Base Color'])
    else:
        color = {'red': '#a30d1a', 'gold': '#c98f2e', 'silver': '#a9b0ba', 'white': '#e9e6df', 'blue': '#1c4688'}[kind]
        skin = paint(kind, color, shine, bump=.12, scale=2)
    gold = paint('brass', '#c79032' if kind != 'silver' else '#8f98a5', 1)
    item = lathe('base', BASE, skin, steps)
    item.data.materials.append(gold)
    for face in item.data.polygons:
        row = face.index // steps
        if row in (0, 1, 2, 3, 11):
            face.material_index = 1
    # Painted or carved flowers of ice around the wide part.
    mark = paint('mark', '#f4f1ea' if kind in ('red', 'blue', 'walnut') else ('#7e5312' if kind == 'gold' else '#3d5f94'), .4)
    for index in range(8):
        turn = index * math.pi / 4 - math.pi / 2
        for arm in range(6):
            a = arm * math.pi / 3
            tips = [(0, 0), (math.cos(a) * .62, math.sin(a) * .62)]
            twigs = [((math.cos(a) * .35, math.sin(a) * .35), (math.cos(a) * .35 + math.cos(a + s * .95) * .23, math.sin(a) * .35 + math.sin(a + s * .95) * .23)) for s in (-1, 1)]
            for start, end in [tips] + twigs:
                rod(on_base(turn, *start), on_base(turn, *end), .038, mark, 4)


def on_base(turn, x, z, lift=0):
    """A point on the wide part of the base."""
    height = 2.2 + z / LOW
    radius = float(np.interp(height, [1.2, 1.5, 2.05, 2.6, 3.05, 3.34], [4.72, 4.74, 4.68, 4.58, 4.42, 4.2])) + lift
    a = turn + x / 4.65
    return math.cos(a) * radius, math.sin(a) * radius, height * LOW


def daylight():
    """Even light from everywhere, stronger from above, with snow all around."""
    world = bpy.data.worlds.new('sky')
    bpy.context.scene.world = world
    world.use_nodes = True
    nodes, links = world.node_tree.nodes, world.node_tree.links
    where = nodes.new('ShaderNodeTexCoord')
    split = nodes.new('ShaderNodeSeparateXYZ')
    links.new(where.outputs['Generated'], split.inputs['Vector'])
    ramp = nodes.new('ShaderNodeMapRange')
    ramp.inputs['From Min'].default_value, ramp.inputs['To Min'].default_value, ramp.inputs['To Max'].default_value = -.4, .35, 1.35
    links.new(split.outputs['Z'], ramp.inputs['Value'])
    links.new(ramp.outputs['Result'], nodes['Background'].inputs['Strength'])
    nodes['Background'].inputs['Color'].default_value = (1, .97, .93, 1)


def join(name):
    """One mesh with everything applied; remembers shine and glow for every corner."""
    context = bpy.context
    parts = [item for item in context.scene.objects if item.type in {'MESH', 'CURVE'}]
    bpy.ops.object.select_all(action='DESELECT')
    for item in parts:
        item.select_set(True)
    context.view_layer.objects.active = parts[0]
    bpy.ops.object.convert(target='MESH')
    parts = list(context.selected_objects)
    context.view_layer.objects.active = parts[0]
    bpy.ops.object.parent_clear(type='CLEAR_KEEP_TRANSFORM')
    bpy.ops.object.join()
    item = context.object
    item.name = name
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    return item


def unwrap(item, margin=.004):
    while item.data.uv_layers:
        item.data.uv_layers.remove(item.data.uv_layers[0])
    item.data.uv_layers.new(name='bake')
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=margin, area_weight=.2, correct_aspect=False)
    bpy.ops.object.mode_set(mode='OBJECT')


def bake(item, name, size, samples):
    picture = bpy.data.images.new(name, size, size)
    for skin in item.data.materials:
        nodes = skin.node_tree.nodes
        target = nodes.new('ShaderNodeTexImage')
        target.image = picture
        nodes.active = target
    scene = bpy.context.scene
    scene.cycles.samples = samples
    scene.cycles.use_denoising = False
    scene.view_settings.view_transform = 'Standard'
    settings = scene.render.bake
    settings.margin = 6
    settings.margin_type = 'EXTEND'
    settings.use_pass_glossy = settings.use_pass_transmission = False
    bpy.ops.object.bake(type='COMBINED')
    picture.filepath_raw = os.path.join(rig.OUT, 'figurines', name + '.png')
    os.makedirs(os.path.dirname(picture.filepath_raw), exist_ok=True)
    picture.file_format = 'PNG'
    picture.save()


def export(item, name):
    """Little endian: uint16 vertices, uint16 indices, float32 size, then 16 bytes for each vertex
    (int16 x 3 position / size, uint8 shine, uint8 glow, int8 x 3 normal, uint8 twinkle, uint16 x 2 uv)
    and uint16 indices. Y is up, as in the page."""
    mesh = item.data
    mesh.calc_loop_triangles()
    uv = mesh.uv_layers['bake'].data
    size = max(max(abs(c) for c in corner.co) for corner in mesh.vertices)
    known, vertices, indices = {}, [], []
    for triangle in mesh.loop_triangles:
        skin = mesh.materials[triangle.material_index]
        for loop in triangle.loops:
            x, y, z = mesh.vertices[mesh.loops[loop].vertex_index].co
            a, b, c = mesh.corner_normals[loop].vector
            u, v = uv[loop].uv
            glow = skin.get('glow', 0)
            # Each small lamp twinkles in its own time.
            phase = int(abs(math.sin(round(x, 1) * 12.9 + round(y, 1) * 78.2 + round(z, 1) * 37.7)) * 255) if glow and glow < 1 else 0
            row = (round(x / size * 32767), round(z / size * 32767), round(-y / size * 32767), round(skin.get('shine', .1) * 255), round(glow * 255),
                   round(a * 127), round(c * 127), round(-b * 127), phase, round(min(max(u, 0), 1) * 65535), round(min(max(1 - v, 0), 1) * 65535))
            if row not in known:
                known[row] = len(vertices)
                vertices.append(row)
            indices.append(known[row])
    assert len(vertices) < 65536, len(vertices)
    if len(indices) % 2:
        indices.append(0)
    with open(os.path.join(rig.OUT, 'figurines', name + '.bin'), 'wb') as file:
        file.write(struct.pack('<IIf', len(vertices), len(indices), size))
        for row in vertices:
            file.write(struct.pack('<hhhBBbbbBHH', *row))
        file.write(struct.pack(f'<{len(indices)}H', *indices))
    print(f'## {name}: {len(vertices)} vertices, {len(indices) // 3} triangles, size {size:.2f}')


FIGURINES = {'house': house, 'church': church, 'fir': fir, 'forest': forest, 'snowman': snowman, 'bubu': small_bubu, 'santa': santa,
             'reindeer': reindeer, 'sleigh': sleigh, 'lamp': lamp, 'train': train, 'penguin': penguin, 'ground': ground}
FIGURINES.update({'base-' + kind: (lambda kind=kind: base(kind)) for kind in ('walnut', 'red', 'gold', 'silver', 'white', 'blue')})


def main():
    words = rig.arguments()
    name, samples = words[0], int(words[1]) if len(words) > 1 else 160
    rig.reset()
    daylight()
    FIGURINES[name]()
    item = join(name)
    unwrap(item)
    if name != 'ground' and not name.startswith('base'):
        # The snow under the figurine gives light back and keeps the foot dark.
        bpy.ops.mesh.primitive_plane_add(size=30, location=(0, 0, -.02))
        bpy.context.object.data.materials.append(material('floor', SNOW, .9))
        bpy.ops.object.select_all(action='DESELECT')
        item.select_set(True)
        bpy.context.view_layer.objects.active = item
    if name.startswith('base'):
        bpy.ops.mesh.primitive_plane_add(size=60, location=(0, 0, -.02))
        bpy.context.object.data.materials.append(material('floor', (.35, .25, .18), .9))
        bpy.ops.object.select_all(action='DESELECT')
        item.select_set(True)
        bpy.context.view_layer.objects.active = item
    bake(item, name, int(os.environ.get('BAKE_SIZE', 1024)), samples)
    export(item, name)


if __name__ == '__main__':
    main()
