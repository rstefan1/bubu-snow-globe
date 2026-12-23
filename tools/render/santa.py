"""The sleigh of Santa that crosses the evening sky of the globe, seen from the side.

  blender -b -P santa.py -- [samples]

The figurines come from figurines.py; the reindeer are bent into a gallop. pack.py writes
assets/sleigh.png.
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bpy
from mathutils import Matrix, Vector

import figurines as kit
import rig
from figurines import paint, rod

LEFT, RIGHT, BOTTOM, TOP = -3.0, 13.6, -.9, 5.6


def made(maker, unwanted=()):
    """The parts of a figurine as meshes, without its heaps of snow and other unwanted paints."""
    before = set(bpy.context.scene.objects)
    maker()
    items = [item for item in bpy.context.scene.objects if item not in before]
    kept = []
    for item in items:
        if item.data.materials[0].name.split('|')[0] in ('snow',) + tuple(unwanted):
            bpy.data.objects.remove(item)
        else:
            kept.append(item)
    bpy.ops.object.select_all(action='DESELECT')
    for item in kept:
        item.select_set(True)
    bpy.context.view_layer.objects.active = kept[0]
    bpy.ops.object.convert(target='MESH')
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    return list(bpy.context.selected_objects)


def move(items, matrix):
    for item in items:
        item.matrix_world = matrix @ item.matrix_world


def galloping(phase):
    """Front legs forward, back legs behind."""
    items = made(kit.reindeer)
    for item in items:
        if min(corner.co.z for corner in item.data.vertices) > 1:
            continue      # not a leg
        for corner in item.data.vertices:
            x, y, z = corner.co
            if z < 1.75 and abs(x) < 1.2:
                front = x < .1
                hip = -.56 if front else .82
                swing = math.radians((52 if front else -46) + phase * (1 if y > .1 else -1) * 11)
                # The upper part of the leg bends softly out of the body.
                swing *= min(1, (1.75 - z) / .35)
                dx, dz = x - hip, z - 1.75
                corner.co.x = hip + dx * math.cos(swing) + dz * math.sin(swing)
                corner.co.z = 1.75 + (-dx * math.sin(swing) + dz * math.cos(swing)) * .92
    return items


def scene():
    sleigh = made(kit.sleigh, ('bear', 'muzzle', 'coal'))
    for item in sleigh:      # the gift in the place of Santa
        middle = sum((item.matrix_world @ Vector(corner) for corner in item.bound_box), Vector()) / 8
        if (middle - Vector((.5, -.3, 1.3))).length < .75 and max(item.dimensions) < 1.4:
            item.hide_render = True
    santa = made(kit.santa, ('bag',))
    move(santa, Matrix.Translation((.72, 0, .72)) @ Matrix.Rotation(math.radians(48), 4, 'Z') @ Matrix.Scale(.7, 4))
    sack = paint('bag', '#8a6238', .06, bump=.7, scale=7)
    kit.pebble((-.85, 0, 1.85), (.85, .75, .95), sack, 24, 16)
    kit.sweep([(-.85, 0, 2.6), (-.9, 0, 2.85), (-.95, 0, 3.2)], [.32, .22, .42], sack, 14, 8)
    for x, phase in ((5.3, 1), (9.7, -1)):
        deer = galloping(phase)
        # They look to the left in the figurine and fly to the right here, a little nose up.
        move(deer, Matrix.Translation((x, .2, .45)) @ Matrix.Rotation(math.radians(-5), 4, 'Y') @ Matrix.Rotation(math.pi, 4, 'Z'))
    gold = paint('rein', '#e0b04c', .9)
    for y in (-.45, .45):
        points = [(1.9, y, 1.9), (3.2, y, 1.75), (4.6, y, 2.3), (6.4, y, 2.75), (7.8, y, 2.35), (9.0, y, 2.35), (10.7, y, 2.9)]
        rig.tube('rein', points, .05, gold, resolution=2)
    return sleigh


def main():
    words = rig.arguments()
    rig.reset()
    scene()
    world = bpy.data.worlds.new('night')
    bpy.context.scene.world = world
    world.use_nodes = True
    back = world.node_tree.nodes['Background'].inputs
    back['Color'].default_value, back['Strength'].default_value = (.5, .66, 1, 1), .75
    rig.area('moon', (20, 14, 26), (5, 0, 2), 6, 9000, (.75, .85, 1))
    rig.area('lamps', (2, -24, 7), (4, 0, 2), 8, 5200, (1, .78, .52))
    data = bpy.data.cameras.new('camera')
    data.type, data.ortho_scale = 'ORTHO', RIGHT - LEFT
    item = bpy.data.objects.new('camera', data)
    bpy.context.scene.collection.objects.link(item)
    item.location, item.rotation_euler = ((LEFT + RIGHT) / 2, -60, (BOTTOM + TOP) / 2), (math.pi / 2, 0, 0)
    bpy.context.scene.camera = item
    render = bpy.context.scene.render
    render.resolution_x, render.resolution_y = 1328, round(1328 * (TOP - BOTTOM) / (RIGHT - LEFT))
    rig.render('village/sleigh', int(words[0]) if words else 64)


if __name__ == '__main__':
    main()
