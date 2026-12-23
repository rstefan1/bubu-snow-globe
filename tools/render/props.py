"""The things a child can put on the table around the globe.

  blender -b -P props.py -- <prop> [samples]

Every prop stands at the place of the globe and is saved with its shadow; the page moves the
picture to its place on the table.
"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bpy
from mathutils import Matrix, Vector

import rig
from rig import hexa, material


def library(name, *objects, scale=1.0, location=(0, 0, 0), turn=0, tilt=(0, 0)):
    """Bring objects of a downloaded model, kept together, with their own origin at `location`."""
    path = os.path.join(rig.LIBRARY, 'models', name, name + '.blend')
    with bpy.data.libraries.load(path) as (source, target):
        target.objects = [o for o in source.objects if o in objects]
    base = target.objects[0].matrix_world.translation.copy()
    base = Vector((base.x, base.y, 0))
    place = Matrix.Translation(location) @ Matrix.Rotation(math.radians(turn), 4, 'Z') @ \
        Matrix.Rotation(math.radians(tilt[0]), 4, 'X') @ Matrix.Rotation(math.radians(tilt[1]), 4, 'Y') @ \
        Matrix.Scale(100 * scale, 4) @ Matrix.Translation(-base)
    worlds = [item.matrix_world.copy() for item in target.objects]
    for item, world in zip(target.objects, worlds):
        bpy.context.scene.collection.objects.link(item)
        item.parent = None
        item.matrix_world = place @ world
    return target.objects


def lathe(name, profile, skin, steps=96, smooth=True):
    """Turn a list of (radius, height) around the Z axis."""
    corners, faces = [], []
    for radius, height in profile:
        for i in range(steps):
            angle = i / steps * 2 * math.pi
            corners.append((radius * math.cos(angle), radius * math.sin(angle), height))
    for row in range(len(profile) - 1):
        for i in range(steps):
            j = (i + 1) % steps
            faces.append((row * steps + i, row * steps + j, (row + 1) * steps + j, (row + 1) * steps + i))
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(corners, [], faces)
    item = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(item)
    mesh.materials.append(skin)
    if smooth:
        mesh.polygons.foreach_set('use_smooth', [True] * len(faces))
    return item


def slab(name, outline, thickness, skin, bevel=.12, location=(0, 0, 0), rotation=(0, 0, 0)):
    """A biscuit: a flat outline with rounded edges."""
    data = bpy.data.curves.new(name, 'CURVE')
    data.dimensions = '2D'
    data.fill_mode = 'BOTH'
    data.extrude = thickness / 2 - bevel
    data.bevel_depth = bevel
    data.bevel_resolution = 5
    line = data.splines.new('POLY')
    line.points.add(len(outline) - 1)
    for spot, (x, y) in zip(line.points, outline):
        spot.co = (x, y, 0, 1)
    line.use_cyclic_u = True
    item = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(item)
    data.materials.append(skin)
    item.location, item.rotation_euler = location, rotation
    return item


def bumpy(skin, scale, strength, distance=.05, detail=4):
    nodes, links = skin.node_tree.nodes, skin.node_tree.links
    where = nodes.new('ShaderNodeTexCoord')
    noise = nodes.new('ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value = scale
    noise.inputs['Detail'].default_value = detail
    links.new(where.outputs['Object'], noise.inputs['Vector'])
    bump = nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = strength
    bump.inputs['Distance'].default_value = distance
    links.new(noise.outputs['Fac'], bump.inputs['Height'])
    links.new(bump.outputs['Normal'], nodes['Principled BSDF'].inputs['Normal'])
    return skin


def speckled(skin, dark, light, scale):
    """Break an even colour with a soft noise."""
    nodes, links = skin.node_tree.nodes, skin.node_tree.links
    where = nodes.new('ShaderNodeTexCoord')
    noise = nodes.new('ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value = scale
    noise.inputs['Detail'].default_value = 6
    links.new(where.outputs['Object'], noise.inputs['Vector'])
    ramp = nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[1].position = .32, .68
    ramp.color_ramp.elements[0].color, ramp.color_ramp.elements[1].color = (*dark, 1), (*light, 1)
    links.new(noise.outputs['Fac'], ramp.inputs['Fac'])
    links.new(ramp.outputs['Color'], nodes['Principled BSDF'].inputs['Base Color'])
    return skin


def bauble(location, radius, color, gloss=.08):
    glass = material('bauble', color, gloss, .85, coat_weight=1, coat_roughness=.04)
    ball = rig.ball('bauble', (location[0], location[1], location[2]), (radius,) * 3, glass, segments=64, rings=48)
    gold = material('gold cap', hexa('#d9a441'), .25, 1)
    away = Vector((random.uniform(-.6, .6), random.uniform(-.2, .8), .75)).normalized()
    spin = away.to_track_quat('Z', 'Y').to_euler()
    bpy.ops.mesh.primitive_cylinder_add(radius=radius * .22, depth=radius * .3, vertices=32,
                                        location=Vector(location) + away * radius * 1.08, rotation=spin)
    bpy.context.object.data.materials.append(gold)
    bpy.ops.mesh.primitive_torus_add(major_radius=radius * .13, minor_radius=radius * .025,
                                     location=Vector(location) + away * radius * 1.34, rotation=(math.pi / 2, 0, spin.z))
    bpy.context.object.data.materials.append(gold)
    return ball


def cinnamon(location, length, turn, lift=0):
    bark = speckled(bumpy(material('cinnamon', roughness=.8), 3, .6), hexa('#6b3416'), hexa('#a55c2c'), 1.6)
    points = []
    for i in range(60):
        angle = i / 59 * 4.4 * math.pi
        side = 1 if angle < 2.2 * math.pi else -1
        t = angle if side > 0 else 4.4 * math.pi - angle
        radius = .16 + .05 * t / math.pi * 1.0
        points.append((side * (.42 - 0) + math.cos(t) * radius * side, math.sin(t) * radius))
    data = bpy.data.curves.new('cinnamon', 'CURVE')
    data.dimensions = '3D'
    data.extrude, data.bevel_depth = length / 2, .035
    line = data.splines.new('POLY')
    line.points.add(len(points) - 1)
    for spot, (x, y) in zip(line.points, points):
        spot.co = (x, y, 0, 1)
    item = bpy.data.objects.new('cinnamon', data)
    bpy.context.scene.collection.objects.link(item)
    data.materials.append(bark)
    item.location = location
    item.rotation_euler = (math.pi / 2, lift, math.radians(turn))
    return item


def candles():
    library('brass_candleholders', 'brass_candleholder_02', scale=.46, turn=12)


def lantern():
    library('wooden_lantern_01', 'wooden_lantern_01', 'wooden_lantern_01_door', 'wooden_lantern_01_handle', scale=.42, turn=-24)
    wax = material('wax', hexa('#f3e3c2'), .5, subsurface_weight=.6, emission_color=(1, .5, .16, 1), emission_strength=.25)
    lathe('candle', [(0, 1.3), (1.5, 1.3), (1.5, 8.7), (1.35, 8.95), (.6, 8.75), (0, 8.7)], wax)
    rig.tube('wick', [(0, 0, 8.6), (0, 0, 9.0), (.05, 0, 9.35)], .06, material('wick', (.01, .008, .006), .9))
    flame((0, 0, 10.0), .3)


def flame(location, size):
    fire = material('flame', (0, 0, 0), 1, emission_color=(1, .56, .16, 1), emission_strength=26)
    item = rig.ball('flame', location, (size, size, size * 2.6), fire)
    data = bpy.data.lights.new('flame', 'POINT')
    data.energy, data.color, data.shadow_soft_size = 2600, (1, .56, .2), size
    light = bpy.data.objects.new('flame', data)
    bpy.context.scene.collection.objects.link(light)
    light.location = (location[0], location[1], location[2] + size)
    return item


def cocoa():
    enamel = material('enamel', hexa('#b0121c'), .16, coat_weight=1, coat_roughness=.05)
    inside = material('inside', hexa('#f4ece0'), .2, coat_weight=1)
    lathe('mug', [(0, 0), (3.3, 0), (3.75, .15), (4.0, .6), (4.1, 1.5), (4.15, 8.3), (4.28, 8.75), (4.2, 8.95), (4.02, 8.85)], enamel)
    lathe('mug inside', [(4.02, 8.85), (3.9, 8.5), (3.85, 6), (3.8, 1)], inside)
    for height in (1.35, 7.7):
        bpy.ops.mesh.primitive_torus_add(major_radius=4.13, minor_radius=.07, major_segments=96, location=(0, 0, height))
        bpy.context.object.data.materials.append(inside)
    rig.tube('handle', [(3.9, 0, 7.4), (6.0, 0, 7.9), (7.3, 0, 6.2), (7.0, 0, 3.6), (5.5, 0, 2.2), (3.9, 0, 2.5)], .52, enamel, resolution=10)
    # A white snowflake painted on the side that faces the camera.
    for arm in range(6):
        angle = arm * math.pi / 3 + .25

        def on_mug(x, z):
            return (4.17 * math.sin(x / 4.17) - .0, -4.17 * math.cos(x / 4.17), 4.6 + z)
        ray = [on_mug(math.cos(angle) * r - .6, math.sin(angle) * r) for r in (0, .7, 1.4, 2.1)]
        rig.tube('flake', ray, .1, inside)
        for side in (-1, 1):
            twig = [on_mug(math.cos(angle) * 1.15 - .6 + math.cos(angle + side * .9) * r,
                           math.sin(angle) * 1.15 + math.sin(angle + side * .9) * r) for r in (0, .3, .65)]
            rig.tube('flake', twig, .08, inside)
    drink = bumpy(material('cocoa', hexa('#5a2a14'), .25, coat_weight=.4), 1.2, .3)
    lathe('cocoa', [(0, 8.15), (3.0, 8.15), (3.95, 8.25)], drink)
    sweet = bumpy(material('marshmallow', (.93, .87, .84), .7, subsurface_weight=.5), 2.2, .25)
    random.seed(5)
    for x, y, z in [(-1.7, -1.6, 8.5), (.4, -2.1, 8.55), (2.1, -1.0, 8.5), (-2.3, .7, 8.5), (-.3, .1, 8.75), (1.5, 1.2, 8.5), (-.7, 2.2, 8.5), (.6, -.9, 9.6), (-1.1, -.6, 9.6)]:
        bpy.ops.mesh.primitive_cylinder_add(radius=.95, depth=1.45, vertices=48, location=(x, y, z),
                                            rotation=[random.uniform(-.7, .7), random.uniform(-.7, .7), random.uniform(0, 3)])
        item = bpy.context.object
        round_edge = item.modifiers.new('edge', 'BEVEL')
        round_edge.width, round_edge.segments = .38, 6
        bpy.ops.object.shade_smooth()
        item.data.materials.append(sweet)
    candy_cane([(1.9, 1.7, 5), (2.3, 2.0, 12.6), (2.6, 2.1, 14.6), (3.9, 1.9, 15.4), (5.1, 1.7, 14.4), (5.1, 1.6, 13.3)], .42)
    cinnamon((-5.6, -3.6, .55), 6.5, 62)
    cinnamon((-5.0, -4.9, .55), 6.0, 78)


def candy_cane(points, radius):
    skin = material('candy', (.9, .88, .85), .18, coat_weight=1, coat_roughness=.05)
    nodes, links = skin.node_tree.nodes, skin.node_tree.links
    where = nodes.new('ShaderNodeTexCoord')
    split = nodes.new('ShaderNodeSeparateXYZ')
    links.new(where.outputs['UV'], split.inputs['Vector'])
    along = nodes.new('ShaderNodeMath')
    along.operation = 'MULTIPLY'
    along.inputs[1].default_value = 11
    links.new(split.outputs['X'], along.inputs[0])
    twist = nodes.new('ShaderNodeMath')
    twist.operation = 'ADD'
    links.new(along.outputs['Value'], twist.inputs[0])
    links.new(split.outputs['Y'], twist.inputs[1])
    part = nodes.new('ShaderNodeMath')
    part.operation = 'FRACT'
    links.new(twist.outputs['Value'], part.inputs[0])
    stripe = nodes.new('ShaderNodeMath')
    stripe.operation = 'LESS_THAN'
    stripe.inputs[1].default_value = .5
    links.new(part.outputs['Value'], stripe.inputs[0])
    mix = nodes.new('ShaderNodeMix')
    mix.data_type = 'RGBA'
    links.new(stripe.outputs['Value'], mix.inputs['Factor'])
    mix.inputs[6].default_value, mix.inputs[7].default_value = (.9, .88, .85, 1), (*hexa('#c01020'), 1)
    links.new(mix.outputs[2], nodes['Principled BSDF'].inputs['Base Color'])
    item = rig.tube('cane', points, radius, skin, resolution=10)
    item.data.resolution_u = 40
    return item


def dough():
    return speckled(bumpy(material('dough', roughness=.72), 2.6, .55, .05, 8), hexa('#9a5424'), hexa('#c47d3e'), .8)


def icing(points, radius=.09, height=0):
    sugar = material('icing', (.93, .9, .86), .45, subsurface_weight=.15)
    return rig.tube('icing', points, radius, sugar)


def shape(kind, size):
    if kind == 'star':
        points = []
        for i in range(10):
            radius = size * (1 if i % 2 == 0 else .55)
            points.append((math.sin(i * math.pi / 5) * radius, math.cos(i * math.pi / 5) * radius))
    elif kind == 'heart':
        points = [(size * .062 * 16 * math.sin(t) ** 3, size * .062 * (13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)))
                  for t in [i / 48 * 2 * math.pi for i in range(48)]]
    else:   # gingerbread man, right half mirrored
        half = [(0, 1.0), (.24, .95), (.36, .74), (.33, .52), (.24, .4), (.5, .38), (.84, .42), (.95, .28), (.9, .1), (.72, .06),
                (.4, .08), (.36, -.12), (.42, -.4), (.6, -.8), (.56, -.98), (.36, -1.04), (.2, -.94), (.08, -.6), (0, -.5)]
        points = half + [(-x, y) for x, y in reversed(half[1:-1])]
        points = [(x * size, y * size) for x, y in points]
    # Chaikin: round the corners.
    for _ in range(3 if kind != 'heart' else 1):
        points = [p for i in range(len(points)) for p in (
            tuple(.75 * a + .25 * b for a, b in zip(points[i], points[(i + 1) % len(points)])),
            tuple(.25 * a + .75 * b for a, b in zip(points[i], points[(i + 1) % len(points)])))]
    return points


def biscuit(kind, size, matrix):
    """One iced gingerbread biscuit, 0.75 cm thick, lying in the plane of `matrix`."""
    parts = [slab(kind, shape(kind, size), .75, dough(), .22)]
    top = .42
    inner = [(x * .82, y * .82, top) for x, y in shape(kind, size)]
    if kind == 'man':
        face = [(math.cos(a) * size * .15, size * .66 + math.sin(a) * size * .13, top + .02) for a in [math.pi * (1.15 + .7 * i / 8) for i in range(9)]]
        parts.append(icing(face, .06))
        for x, y, color in [(-.12, .76, '#2b1510'), (.12, .76, '#2b1510'), (0, .22, '#c41525'), (0, -.02, '#1f7a3c'), (0, -.26, '#c41525')]:
            sweet = material('sweet', hexa(color), .2, coat_weight=1)
            parts.append(rig.ball('sweet', (x * size, y * size, top), (.075 * size,) * 2 + (.05 * size,), sweet, segments=24, rings=16))
        for side in (-1, 1):
            parts.append(icing([(side * size * x, size * y, top) for x, y in [(.7, .4), (.78, .3), (.7, .22), (.76, .1)]], .07))
            parts.append(icing([(side * size * x, size * y, top) for x, y in [(.28, -.76), (.36, -.68), (.42, -.78), (.52, -.7)]], .07))
    else:
        parts.append(icing(inner + inner[:1], .085))
        if kind == 'star':
            for i in range(5):
                a = i * 2 * math.pi / 5
                parts.append(icing([(0, 0, top), (math.sin(a) * size * .28, math.cos(a) * size * .28, top), (math.sin(a) * size * .5, math.cos(a) * size * .5, top)], .07))
    for part in parts:
        part.matrix_world = matrix @ part.matrix_world
    return parts


def gingerbread():
    library('carved_wooden_plate', 'carved_wooden_plate', scale=.74)
    spots = [('star', 2.7, (-4.2, -2.6, 2.1), (4, 5, 10)), ('heart', 2.7, (3.9, -3.4, 2.15), (6, -5, -14)), ('star', 2.6, (4.9, 2.6, 2.2), (-4, -6, 40)),
             ('heart', 2.6, (-4.6, 3.2, 2.2), (-5, 6, 30)), ('star', 2.6, (0, .2, 2.75), (3, 4, 66)), ('heart', 2.5, (.4, -4.6, 2.7), (10, 2, 4))]
    for kind, size, location, turn in spots:
        biscuit(kind, size, Matrix.Translation(location) @ Matrix.Rotation(math.radians(turn[2]), 4, 'Z') @
                Matrix.Rotation(math.radians(turn[0]), 4, 'X') @ Matrix.Rotation(math.radians(turn[1]), 4, 'Y'))
    # Two gingerbread children lean on the pile and look at the player.
    for x, y, z, side in [(-2.5, .3, 6.7, 9), (2.6, .7, 6.8, -8)]:
        biscuit('man', 3.9, Matrix.Translation((x, y, z)) @ Matrix.Rotation(math.radians(side), 4, 'Y') @ Matrix.Rotation(math.radians(74), 4, 'X'))


def gift(center, size, turn, paper, band, pattern=None, bow=1.0):
    wide, deep, tall = size
    skin = material('paper', paper, .42, coat_weight=.25)
    if pattern:
        nodes, links = skin.node_tree.nodes, skin.node_tree.links
        where = nodes.new('ShaderNodeTexCoord')
        picture = nodes.new('ShaderNodeTexImage')
        picture.image = bpy.data.images.load(os.path.join(rig.CACHE, 'patterns', pattern + '.png'))
        picture.projection, picture.projection_blend = 'BOX', .02
        scale = nodes.new('ShaderNodeMapping')
        scale.inputs['Scale'].default_value = (.115,) * 3
        links.new(where.outputs['Object'], scale.inputs['Vector'])
        links.new(scale.outputs['Vector'], picture.inputs['Vector'])
        mix = nodes.new('ShaderNodeMix')
        mix.data_type = 'RGBA'
        links.new(picture.outputs['Color'], mix.inputs['Factor'])
        mix.inputs[6].default_value, mix.inputs[7].default_value = (*paper, 1), (*band, 1)
        links.new(mix.outputs[2], nodes['Principled BSDF'].inputs['Base Color'])
    satin = material('satin', band, .28, .1, sheen_weight=.4, coat_weight=.3)
    place = Matrix.Translation(center) @ Matrix.Rotation(math.radians(turn), 4, 'Z')

    def box(scale, skin, edge):
        bpy.ops.mesh.primitive_cube_add(size=1)
        item = bpy.context.object
        item.matrix_world = place @ Matrix.Translation((0, 0, tall / 2)) @ Matrix.Diagonal((*scale, 1))
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        soft = item.modifiers.new('edge', 'BEVEL')
        soft.width, soft.segments = edge, 4
        bpy.ops.object.shade_smooth()
        item.data.materials.append(skin)
    box((wide, deep, tall), skin, .1)
    box((wide * .17, deep + .1, tall + .1), satin, .04)
    box((wide + .1, deep * .17, tall + .1), satin, .04)
    # The bow: loops of flat ribbon.
    knot = place @ Matrix.Translation((0, 0, tall + .1))
    for index, angle in enumerate([20, 95, 160, 235, 300, 350]):
        ribbon(knot @ Matrix.Rotation(math.radians(angle), 4, 'Z'), satin, 2.5 * bow * (1 if index % 2 else .85), .95 * bow, 1.5 * bow + .15 * index)
    for angle in (65, 205):
        tail = [(0, 0, .3), (1.2 * bow, .2, .6 * bow), (2.4 * bow, -.1, .25), (3.4 * bow, .2, .16)]
        strip(knot @ Matrix.Rotation(math.radians(angle), 4, 'Z'), satin, tail, .85 * bow)


def ribbon(matrix, skin, reach, width, height):
    loop = [(0, 0, .1), (reach * .45, 0, height * .95), (reach * .95, 0, height * 1.05), (reach * 1.08, 0, height * .5), (reach * .6, 0, .3), (0, 0, .25)]
    strip(matrix, skin, loop, width)


def strip(matrix, skin, points, width):
    data = bpy.data.curves.new('ribbon', 'CURVE')
    data.dimensions = '3D'
    data.extrude, data.bevel_depth, data.twist_mode = width / 2, .02, 'Z_UP'
    data.resolution_u = 16
    line = data.splines.new('NURBS')
    line.points.add(len(points) - 1)
    for spot, point in zip(line.points, points):
        spot.co = (*point, 1)
        spot.tilt = math.pi / 2
    line.use_endpoint_u, line.order_u = True, 4
    item = bpy.data.objects.new('ribbon', data)
    bpy.context.scene.collection.objects.link(item)
    data.materials.append(skin)
    item.matrix_world = matrix


def gifts():
    gift((-2.6, 1.5, 0), (9.4, 8.6, 7.4), 18, hexa('#a80f1b'), hexa('#e8c777'), 'stars', 1.15)
    gift((5.8, -1.6, 0), (6.2, 6.2, 4.6), -22, hexa('#17573a'), hexa('#f0ebe0'), 'snowflakes', .85)
    gift((-3.2, -6.8, 0), (5.0, 3.9, 2.7), -8, hexa('#e9dfca'), hexa('#a80f1b'), None, .65)


def apples():
    library('food_apple_01', 'food_apple_01', scale=.72, location=(-3.4, .8, 0), turn=20)
    library('food_apple_01', 'food_apple_01', scale=.76, location=(3.7, 1.4, 0), turn=140)
    library('food_apple_01', 'food_apple_01', scale=.68, location=(.3, -4.3, 0), turn=250, tilt=(0, 0))
    peel = bumpy(speckled(material('peel', roughness=.42, coat_weight=.3), hexa('#d8620a'), hexa('#ef8418'), .7), 5.5, .6, .06, 2)
    rig.ball('orange', (.2, 4.6, 3.3), (3.5, 3.5, 3.3), peel, segments=96, rings=64)
    clove = material('clove', hexa('#2c150c'), .8)
    for i in range(9):
        for turn in (0, 1):
            a = i / 9 * math.pi * 2
            spot = Vector((math.cos(a) * (.96 if turn else .25), math.sin(a) * (.25 if turn else .3) - (.2 if turn else 0), math.sin(a) if turn else .9))
            spot = Vector((math.sin(a), -abs(math.cos(a)) * .5, math.cos(a))) if turn else Vector((math.cos(a), math.sin(a), .28))
            spot.normalize()
            rig.ball('clove', Vector((.2, 4.6, 3.3)) + spot * 3.5, (.2, .2, .2), clove, segments=12, rings=8)
    cinnamon((-6.2, -4.4, .5), 6.8, 50)
    cinnamon((-6.6, -5.9, .5), 6.2, 38)
    cinnamon((-6.1, -5.0, 1.35), 6.4, 66)
    star_anise((5.6, -5.0, .25), 1.25)
    star_anise((7.6, -3.6, .25), 1.0)


def star_anise(location, size):
    skin = speckled(material('anise', roughness=.6), hexa('#4b2411'), hexa('#7c421e'), 2)
    for i in range(8):
        a = i * math.pi / 4 + .2
        rig.ball('anise', (location[0] + math.cos(a) * size * .55, location[1] + math.sin(a) * size * .55, location[2]),
                 (size * .52, size * .19, size * .2), skin, segments=16, rings=10, rotation=(0, -.15, a))


def cone(location, length, turn, snow=False):
    """A fir cone: scales on a spiral."""
    skin = speckled(material('cone', roughness=.75), hexa('#5b3219'), hexa('#94602f'), 1.4)
    place = Matrix.Translation(location) @ Matrix.Rotation(math.radians(turn), 4, 'Z') @ Matrix.Rotation(math.radians(84), 4, 'Y')
    wide = length * .24
    rig.ball('cone', (0, 0, 0), (wide * .7, wide * .7, length * .48), skin).matrix_world = place @ Matrix.Diagonal((wide * .7, wide * .7, length * .48, 1))
    bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=8, radius=1)
    seed = bpy.context.object
    seed.data.materials.append(skin)
    bpy.ops.object.shade_smooth()
    mesh = seed.data
    bpy.data.objects.remove(seed)
    count = 110
    for i in range(count):
        t = i / count
        around = i * 2.39996
        radius = wide * math.sin(math.pi * min(1, t * .93 + .07)) ** .6
        item = bpy.data.objects.new('scale', mesh)
        bpy.context.scene.collection.objects.link(item)
        size = length * .085 * (.65 + .5 * math.sin(math.pi * t))
        item.matrix_world = place @ Matrix.Translation((math.cos(around) * radius, math.sin(around) * radius, (t - .5) * length)) @ \
            Matrix.Rotation(around, 4, 'Z') @ Matrix.Rotation(math.radians(38), 4, 'Y') @ Matrix.Diagonal((size * .35, size, size * 1.15, 1))


def fir():
    random.seed(9)
    library('fir_sapling', 'fir_sapling_c', scale=.25, location=(8.6, 1.6, 2.3), turn=8, tilt=(0, -88))
    library('fir_sapling', 'fir_sapling_b', scale=.17, location=(-8.4, -.6, 1.9), turn=172, tilt=(0, -86))
    bauble((-3.2, -4.1, 2.3), 2.3, hexa('#a90d18'))
    bauble((2.2, -5.0, 1.75), 1.75, hexa('#d8a13a'), .16)
    bauble((5.9, -3.4, 1.35), 1.35, hexa('#c9cdd4'), .1)
    cone((-.4, .6, 2.6), 5.2, -24)
    cone((-7.3, -4.4, 1.3), 4.4, 32)


def tea():
    library('tea_set_01', 'tea_set_01_teapot_01', 'tea_set_01_teapot_01_lid', scale=.74, location=(-2.6, 2.2, 0), turn=62)
    library('tea_set_01', 'tea_set_01_saucer_circular_04', scale=.62, location=(5.4, -4.2, 0))
    library('tea_set_01', 'tea_set_01_cup_small_01', scale=.62, location=(5.4, -4.2, .5), turn=70)
    drink = material('tea', hexa('#8a3a0c'), .05, coat_weight=1)
    lathe('tea', [(0, 3.5), (2.3, 3.5), (2.45, 3.5)], drink).location = (5.4, -4.2, 0)


PROPS = {'candles': candles, 'lantern': lantern, 'cocoa': cocoa, 'gingerbread': gingerbread, 'gifts': gifts,
         'apples': apples, 'fir': fir, 'tea': tea}


def main():
    words = rig.arguments()
    name, samples = words[0], int(words[1]) if len(words) > 1 else 96
    scene = rig.reset()
    PROPS[name]()
    rig.camera()
    rig.evening()
    rig.shadow_catcher()
    rig.crop(-13, 17, -5, 21)
    scene.render.resolution_percentage = int(os.environ.get('RENDER_SCALE', 100))
    rig.render('props/' + name, samples)


if __name__ == '__main__':
    main()
