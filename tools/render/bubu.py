"""Bubu, the plush ladybug, modelled after her photographs and covered with real strands of plush.

  blender -b -P bubu.py -- <outfit> [samples]

`build()` is also used by figurines.py for the small painted Bubu inside the globe.
Bubu faces -Y; her body is about 13 cm tall, as the real toy.
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector

import rig

# Spots of the shell: (side, along the back from the tail to the head, height), as directions.
SPOTS = [(0, .62, .8, .125), (0, -.1, 1, .135), (0, -.72, .72, .13),
         (.62, .55, .6, .15), (.66, -.02, .72, .165), (.55, -.66, .52, .155),
         (.93, .3, .12, .15), (.92, -.42, .1, .15), (.35, -.95, .05, .14)]


def fabric(name, color, dark, picture=None, bright=1.0):
    """Plush skin: the same colour for the cloth and for its strands, darker at the root."""
    skin = rig.material(name, color, .95, sheen_weight=.35, sheen_roughness=.5)
    nodes, links = skin.node_tree.nodes, skin.node_tree.links
    shader = nodes['Principled BSDF']
    strand = nodes.new('ShaderNodeHairInfo')
    ramp = nodes.new('ShaderNodeMapRange')
    ramp.inputs['To Min'].default_value = .42
    ramp.inputs['To Max'].default_value = 1.12 * bright
    links.new(strand.outputs['Intercept'], ramp.inputs['Value'])
    wild = nodes.new('ShaderNodeMapRange')
    wild.inputs['To Min'].default_value = .78
    wild.inputs['To Max'].default_value = 1.15
    links.new(strand.outputs['Random'], wild.inputs['Value'])
    both = nodes.new('ShaderNodeMath')
    both.operation = 'MULTIPLY'
    links.new(ramp.outputs['Result'], both.inputs[0])
    links.new(wild.outputs['Result'], both.inputs[1])
    # The cloth under the strands has no intercept: keep it dark, like the bottom of the pile.
    cloth = nodes.new('ShaderNodeMix')
    links.new(strand.outputs['Is Strand'], cloth.inputs['Factor'])
    cloth.inputs['A'].default_value = dark
    links.new(both.outputs['Value'], cloth.inputs['B'])
    tint = nodes.new('ShaderNodeVectorMath')
    tint.operation = 'SCALE'
    links.new(cloth.outputs['Result'], tint.inputs['Scale'])
    if picture:
        source = nodes.new('ShaderNodeTexImage')
        source.image = picture
        links.new(source.outputs['Color'], tint.inputs['Vector'])
    else:
        tint.inputs['Vector'].default_value = color
    links.new(tint.outputs['Vector'], shader.inputs['Base Color'])
    return skin


def shell_picture():
    """Red plush with soft edged spots, drawn on the UV map of a sphere."""
    height, width = 1024, 2048
    v, u = np.mgrid[0:height, 0:width]
    turn, rise = (u + .5) / width * 2 * np.pi, ((v + .5) / height - .5) * np.pi
    x, y, z = np.cos(turn) * np.cos(rise), np.sin(turn) * np.cos(rise), np.sin(rise)
    spots = np.zeros((height, width))
    for side, along, up, radius in SPOTS:
        for mirror in {1, -1 if side else 1}:
            center = np.array([side * mirror, along, up])
            center /= np.linalg.norm(center)
            near = np.arccos(np.clip(x * center[0] + y * center[1] + z * center[2], -1, 1))
            spots = np.maximum(spots, np.clip((radius - near) / .03 + .5, 0, 1))
    rng = np.random.default_rng(4)
    patchy = rng.normal(0, 1, (height // 16, width // 16)).repeat(16, 0).repeat(16, 1) * .035
    red, spot = np.array(rig.hexa('#d62a22')), np.array(rig.hexa('#3c1220'))
    color = red * (1 - spots[..., None]) + spot * spots[..., None]
    color *= 1 + patchy[..., None]
    picture = bpy.data.images.new('shell', width, height, float_buffer=True)
    picture.colorspace_settings.name = 'Linear Rec.709'
    pixels = np.ones((height, width, 4), np.float32)
    pixels[..., :3] = color
    picture.pixels.foreach_set(pixels.ravel())
    picture.pack()
    return picture


def dome(name, radii, shape=None, columns=128, rows=72):
    """A sphere with UVs whose points can be moved by shape(unit x, y, z) -> (x, y, z)."""
    bpy.ops.mesh.primitive_uv_sphere_add(segments=columns, ring_count=rows, radius=1)
    item = bpy.context.object
    item.name = name
    for corner in item.data.vertices:
        x, y, z = corner.co
        corner.co = shape(x, y, z) if shape else (x * radii[0], y * radii[1], z * radii[2])
    # A UV that follows the direction, so that the spots can be drawn as directions.
    layer = item.data.uv_layers.active.data
    for face in item.data.polygons:
        for loop in face.loop_indices:
            u, v = layer[loop].uv
            layer[loop].uv = (u, v)
    bpy.ops.object.shade_smooth()
    return item


def plush(item, skin, length, count, root=.022, curl=0, clump=.25, rough=.06, lean=.25, seed=1):
    """Cover an object with strands."""
    item.data.materials.append(skin)
    slot = item.modifiers.new('plush', 'PARTICLE_SYSTEM')
    system = item.particle_systems[-1]
    system.seed = seed
    look = system.settings
    look.type = 'HAIR'
    look.count = count
    look.hair_length = length
    look.hair_step = 3
    look.emit_from = 'FACE'
    look.use_advanced_hair = True
    look.normal_factor = .01
    look.brownian_factor = lean * .01
    look.child_type = 'INTERPOLATED'
    look.rendered_child_count = 16
    look.child_length = 1
    look.child_length_threshold = 0
    look.clump_factor = clump
    look.clump_shape = -.2
    look.roughness_1 = rough
    look.roughness_1_size = .35
    look.roughness_2 = rough * .8
    look.roughness_2_size = .5
    if curl:
        look.kink = 'CURL'
        look.kink_amplitude = curl
        look.kink_frequency = 3
        look.kink_shape = 0
    look.root_radius = root
    look.tip_radius = root * .45
    look.radius_scale = 1
    look.render_step = 3
    look.material = len(item.data.materials)
    return slot


def build(fur=True, density=1.0):
    """The toy, as a dictionary of parts under one empty called `bubu`."""
    root = bpy.data.objects.new('bubu', None)
    bpy.context.scene.collection.objects.link(root)
    black = fabric('black plush', rig.hexa('#1d1618'), .5, bright=1.5)
    peach = fabric('peach plush', rig.hexa('#f3c3ae'), .62)
    cream = fabric('cream wool', rig.hexa('#f1ead9'), .7)
    red = fabric('red plush', (1, 1, 1), .6, shell_picture())
    bead = rig.material('bead', (.006, .004, .005), .06, coat_weight=1, coat_roughness=.03)
    thread = rig.material('thread', rig.hexa('#241318'), .8)
    parts = {'root': root}

    def dress(item, skin, length, count, **more):
        if fur:
            plush(item, skin, length, int(count * density), **more)
        else:
            item.data.materials.append(skin)

    def body(x, y, z):
        seam = math.exp(-abs(x) * 26) * max(0, z + .25)
        tail = 1 + .05 * max(0, y)
        return (x * 6.1 * tail, y * 8.4, z * 5.35 - .34 * seam + .12 * math.exp(-(abs(x) - .1) ** 2 * 60) * max(0, z))
    shell = dome('shell', None, body)
    shell.location = (0, 2.8, 5.6)
    dress(shell, red, .42, 9500, lean=.5, clump=.5, root=.026, seed=2)

    collar = dome('collar', (5.0, 1.75, 4.75))
    collar.location = (0, -3.4, 6.1)
    dress(collar, cream, .55, 4200, curl=.09, clump=.75, rough=.1, root=.03, seed=3)

    head = dome('head', (4.9, 3.6, 4.8))
    head.location = (0, -5.8, 6.7)
    dress(head, black, .32, 5600, lean=.5, clump=.4, seed=4)

    face = bpy.data.objects.new('face', None)
    bpy.context.scene.collection.objects.link(face)
    face.location, face.scale, face.rotation_euler = (0, -7.55, 6.2), (1, .78, 1), (math.radians(-16), 0, 0)

    def cheek(x, y, z):
        # One oval with a notch in the forehead and a soft crease down the middle.
        crease = math.exp(-abs(x) * 9)
        return (x * 4.45, y * 3.45 + .28 * crease * max(0, z + .1), z * 3.85 - 1.5 * crease * max(0, z) ** 2)
    cheeks = dome('cheeks', None, cheek)
    dress(cheeks, peach, .27, 6000, lean=.5, clump=.4, seed=5)
    nose = dome('nose', (1.4, 1.35, 1.35), columns=64, rows=40)
    nose.location = (0, -3.95, -.75)
    dress(nose, peach, .22, 1300, lean=.5, clump=.4, seed=6)

    def front(x, z):
        """A point on the cheeks, at the picture position (x, z)."""
        rest = max(0, 1 - (x / 4.45) ** 2 - (z / 3.85) ** 2)
        return Vector((x, -3.45 * math.sqrt(rest), z))
    for side in (-1, 1):
        spot = front(.92 * side, .98)
        rig.ball('eye', spot + Vector((0, -.12, 0)), (.56, .5, .56), bead, face)
    smile = [front(i / 20 * 3.15, -3.05 + 1.65 * (abs(i) / 20) ** 2.1) + Vector((0, -.17, 0)) for i in range(-20, 21)]
    rig.tube('smile', smile, .05, thread, face)
    for side in (-1, 1):
        end = smile[-1 if side > 0 else 0]
        rig.tube('corner', [end + Vector((-.42, 0, .1)), end, end + Vector((.4, .12, .2))], .085, thread, face)
    for item in (cheeks, nose):
        item.parent = face

    for side in (-1, 1):
        stem = [(side * 1.75, -6.2, 10.9), (side * 2.05, -6.7, 12.1), (side * 2.6, -7.0, 12.9)]
        rig.tube('stem', stem, .34, black)
        knob = dome('knob', (1.12, 1.12, 1.15), columns=48, rows=32)
        knob.location = (side * 2.75, -7.1, 13.3)
        dress(knob, black, .16, 700, seed=7)
        for index, (x, y, turn) in enumerate([(4.7, -4.4, 24), (6.0, 1.6, 0), (5.2, 7.6, -28)]):
            leg = dome('leg', (2.0, 2.45, 1.05), columns=64, rows=32)
            leg.location = (side * x, y, 1.12)
            leg.rotation_euler = (0, math.radians(side * -8), math.radians(side * turn))
            dress(leg, black, .2, 1300, seed=8 + index)
    for item in list(bpy.context.scene.objects):
        if item is not root and item.parent is None and item.type in {'MESH', 'CURVE', 'EMPTY'} and not item.get('stage'):
            item.parent = root
    parts.update(shell=shell, collar=collar, head=head, face=face)
    return parts


def felt(name, color):
    skin = rig.material(name, rig.hexa(color), .95, sheen_weight=.5, sheen_roughness=.4)
    nodes, links = skin.node_tree.nodes, skin.node_tree.links
    where = nodes.new('ShaderNodeTexCoord')
    noise = nodes.new('ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value = 9
    noise.inputs['Detail'].default_value = 6
    links.new(where.outputs['Object'], noise.inputs['Vector'])
    bump = nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value, bump.inputs['Distance'].default_value = .5, .06
    links.new(noise.outputs['Fac'], bump.inputs['Height'])
    links.new(bump.outputs['Normal'], nodes['Principled BSDF'].inputs['Normal'])
    return skin


def ring(name, major, minor, matrix, squash=1.0, columns=128, rows=32):
    bpy.ops.mesh.primitive_torus_add(major_radius=major, minor_radius=minor, major_segments=columns, minor_segments=rows)
    item = bpy.context.object
    item.name = name
    item.matrix_world = matrix @ Matrix.Diagonal((1, squash, 1, 1))
    bpy.ops.object.shade_smooth()
    return item


def along(values, t):
    """A smooth curve through the values (Catmull-Rom)."""
    k = min(int(t), len(values) - 2)
    f = t - k
    a, b, c, d = values[max(k - 1, 0)], values[k], values[k + 1], values[min(k + 2, len(values) - 1)]
    return .5 * (2 * b + (c - a) * f + (2 * a - 5 * b + 4 * c - d) * f * f + (3 * b - a - 3 * c + d) * f ** 3)


def hat(root, color, trim, tip, bell=None):
    """A soft pointed hat that falls to one side, with a furry edge."""
    place = Matrix.Translation((0, -5.7, 11.0)) @ Matrix.Rotation(math.radians(-14), 4, 'X')
    path = [Vector(p) for p in [(0, 0, -.6), (0, 0, .4), (.1, 0, 2.0), (.55, .1, 3.7), (1.6, .2, 5.0), (3.0, .2, 5.4), (4.2, .1, 4.7), (4.9, 0, 3.4)]]
    radii = [2.5, 2.45, 2.2, 1.75, 1.3, .95, .62, .34]
    corners, faces, steps = [], [], 64
    fine = 60
    for i in range(fine):
        t = i / (fine - 1) * (len(path) - 1)
        center, radius = along(path, t), along(radii, t)
        way = (along(path, min(t + .05, len(path) - 1)) - along(path, max(t - .05, 0))).normalized()
        frame = way.to_track_quat('Z', 'Y').to_matrix()
        # Soft folds where the cloth bends.
        fold = 1 + .035 * math.sin(i * .62) * min(1, max(0, (t - 1.5)))
        for j in range(steps):
            a = j / steps * 2 * math.pi
            corners.append(center + frame @ Vector((math.cos(a) * radius * fold, math.sin(a) * radius * fold, 0)))
    for i in range(fine - 1):
        for j in range(steps):
            k = (j + 1) % steps
            faces.append((i * steps + j, i * steps + k, (i + 1) * steps + k, (i + 1) * steps + j))
    mesh = bpy.data.meshes.new('hat')
    mesh.from_pydata(corners, [], faces)
    mesh.polygons.foreach_set('use_smooth', [True] * len(faces))
    item = bpy.data.objects.new('hat', mesh)
    bpy.context.scene.collection.objects.link(item)
    mesh.materials.append(felt('felt', color))
    item.matrix_world = place
    edge = ring('edge', 2.5, .55, place @ Matrix.Translation((0, 0, -.35)))
    plush(edge, fabric('trim', rig.hexa(trim), .7), .45, 2600, curl=.08, clump=.7, rough=.1, root=.03, seed=21)
    end = place @ Vector((5.0, 0, 2.9))
    if bell:
        gold = rig.material('bell', rig.hexa('#e0ab42'), .2, 1)
        knob = rig.ball('bell', end, (.72, .72, .72), gold)
        slot = rig.ball('slot', end + Vector((0, -.5, -.35)), (.36, .3, .07), rig.material('slot', (.01, .008, .004), .6))
        added = [item, edge, knob, slot]
    else:
        knob = dome('pompon', (.95, .95, .95), columns=48, rows=32)
        knob.location = end
        plush(knob, fabric('pompon', rig.hexa(tip), .7), .5, 900, curl=.08, clump=.6, rough=.12, root=.03, seed=22)
        added = [item, edge, knob]
    for part in added:
        world = part.matrix_world.copy() if part.matrix_world.translation.length else part.matrix_basis.copy()
        part.parent = root
        part.matrix_world = root.matrix_world @ world


def knitted(name, colors, stripes):
    """Wool stitches made of a wave texture, in stripes."""
    skin = rig.material(name, rig.hexa(colors[0]), .95, sheen_weight=.5)
    nodes, links = skin.node_tree.nodes, skin.node_tree.links
    where = nodes.new('ShaderNodeTexCoord')
    split = nodes.new('ShaderNodeSeparateXYZ')
    links.new(where.outputs['UV'], split.inputs['Vector'])

    def math_node(kind, a, b=None):
        node = nodes.new('ShaderNodeMath')
        node.operation = kind
        for index, value in enumerate((a, b)):
            if value is None:
                continue
            if isinstance(value, (int, float)):
                node.inputs[index].default_value = value
            else:
                links.new(value, node.inputs[index])
        return node.outputs['Value']
    u, v = split.outputs['X'], split.outputs['Y']
    band = math_node('LESS_THAN', math_node('FRACT', math_node('MULTIPLY', u, stripes)), .5)
    mix = nodes.new('ShaderNodeMix')
    mix.data_type = 'RGBA'
    links.new(band, mix.inputs['Factor'])
    mix.inputs[6].default_value, mix.inputs[7].default_value = (*rig.hexa(colors[0]), 1), (*rig.hexa(colors[1]), 1)
    # A "V" stitch: rows shifted by the distance from the middle of the column.
    column = math_node('FRACT', math_node('MULTIPLY', v, 14))
    away = math_node('ABSOLUTE', math_node('SUBTRACT', column, .5))
    row = math_node('ADD', math_node('MULTIPLY', u, stripes * 7), math_node('MULTIPLY', away, 1.1))
    lift = math_node('MULTIPLY', math_node('SINE', math_node('MULTIPLY', row, 6.283)), .5)
    height = math_node('ADD', lift, math_node('SINE', math_node('MULTIPLY', away, 6.283)))
    bump = nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value, bump.inputs['Distance'].default_value = .9, .12
    links.new(height, bump.inputs['Height'])
    links.new(bump.outputs['Normal'], nodes['Principled BSDF'].inputs['Normal'])
    shade = nodes.new('ShaderNodeVectorMath')
    shade.operation = 'SCALE'
    links.new(mix.outputs[2], shade.inputs['Vector'])
    links.new(math_node('ADD', math_node('MULTIPLY', height, .22), .72), shade.inputs['Scale'])
    links.new(shade.outputs['Vector'], nodes['Principled BSDF'].inputs['Base Color'])
    return skin


def scarf(root):
    around = Matrix.Translation((0, -3.75, 5.9)) @ Matrix.Rotation(math.radians(90), 4, 'X')
    wool = knitted('scarf', ('#1f6b45', '#f1ead9'), 14)
    neck = ring('scarf', 5.05, .95, around, .97, 192, 48)
    neck.data.materials.append(wool)
    end = knitted('scarf end', ('#1f6b45', '#f1ead9'), 3)
    for index, (x, turn, length) in enumerate([(-4.4, 14, 4.6), (-5.3, -6, 4.0)]):
        bpy.ops.mesh.primitive_grid_add(x_subdivisions=60, y_subdivisions=24, size=1)
        strip = bpy.context.object
        for corner in strip.data.vertices:
            u, v = corner.co.x + .5, corner.co.y
            corner.co = (v * 2.3, -.45 * math.cos(v * math.pi) - 1.3 * math.sin(u * 1.7) - index * .35 + .12 * math.sin(v * 9 + u * 4), -u * length)
        thick = strip.modifiers.new('thick', 'SOLIDIFY')
        thick.thickness = .38
        bpy.ops.object.shade_smooth()
        strip.data.materials.append(end)
        strip.matrix_world = Matrix.Translation((x, -4.7, 5.6 - index * .3)) @ Matrix.Rotation(math.radians(turn), 4, 'Y') @ Matrix.Rotation(math.radians(-38), 4, 'Z')
        strip.parent = root
    neck.parent = root


def wreath(root):
    """A crown of fir with small baubles and lights."""
    place = Matrix.Translation((0, -5.5, 10.6)) @ Matrix.Rotation(math.radians(-16), 4, 'X')
    crown = ring('crown', 3.1, .3, place)
    needles = rig.material('needles', rig.hexa('#1f5230'), .6)
    plush(crown, needles, 1.7, 1500, root=.055, clump=0, rough=.3, lean=60, seed=31)
    crown.particle_systems[0].settings.rendered_child_count = 8
    crown.parent = root
    colors = ['#c01020', '#e0ab42', '#c01020', '#d8dce4', '#e0ab42', '#c01020', '#d8dce4', '#c01020', '#e0ab42']
    glow = rig.material('bulb', (1, .8, .5), .3, emission_color=(1, .66, .26, 1), emission_strength=7)
    for i, color in enumerate(colors):
        a = i / len(colors) * 2 * math.pi - math.pi / 2
        spot = place @ Vector((math.cos(a) * 3.35, math.sin(a) * 3.35, .45))
        rig.ball('berry', spot, (.52,) * 3, rig.material('berry', rig.hexa(color), .12, .7, coat_weight=1), root)
        a += math.pi / len(colors)
        rig.ball('bulb', place @ Vector((math.cos(a) * 3.5, math.sin(a) * 3.5, .6)), (.17,) * 3, glow, root)


OUTFITS = {
    'plain': lambda root: None,
    'santa': lambda root: hat(root, '#b3121d', '#f4efe4', '#f4efe4'),
    'elf': lambda root: hat(root, '#1d7040', '#c21525', None, bell=True),
    'scarf': scarf,
    'wreath': wreath,
}


def main():
    words = rig.arguments() + ['plain', '80'][len(rig.arguments()):]
    outfit, samples = words[0], int(words[1])
    rig.reset()
    parts = build(density=float(os.environ.get('RENDER_FUR', 1)))
    OUTFITS[outfit](parts['root'])
    bpy.context.scene.render.resolution_percentage = int(os.environ.get('RENDER_SCALE', 100))
    parts['root'].rotation_euler[2] = math.radians(24)
    rig.camera()
    rig.evening()
    rig.shadow_catcher()
    rig.crop(-14, 18, -7, 21)
    rig.render('bubu/' + outfit, samples)


if __name__ == '__main__':
    main()
