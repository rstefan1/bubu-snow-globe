"""The top of the table, laid with one of the cloths.

  blender -b -P table.py -- <cloth> [samples]
"""
import glob
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bpy

import rig

BACK = 30   # where the table ends behind the globe, in cm


def find(folder, *names):
    for name in names:
        found = glob.glob(os.path.join(rig.LIBRARY, 'textures', folder, f'*_{name}_*'))
        if found:
            return found[0]
    return None


class Cloth:
    """Builds the material of the table top from scanned textures and stitched motifs."""

    def __init__(self, folder, size, turn=0):
        self.item = rig.material(folder, roughness=.8)
        self.nodes, self.links = self.item.node_tree.nodes, self.item.node_tree.links
        self.shader = self.nodes['Principled BSDF']
        self.folder = folder
        self.spot = self.nodes.new('ShaderNodeTexCoord').outputs['Object']
        self.map = self.place(size, turn)
        self.color = self.read('col_1', 'diff', color=True)
        rough = self.read('rough')
        if rough:
            self.links.new(rough, self.shader.inputs['Roughness'])
        normal = self.read('nor_gl')
        self.normal = self.nodes.new('ShaderNodeNormalMap')
        if normal:
            self.links.new(normal, self.normal.inputs['Color'])
        self.fold()

    def node(self, kind, **values):
        node = self.nodes.new(kind)
        for key, value in values.items():
            setattr(node, key, value)
        return node

    def place(self, size, turn=0, shift=(0, 0)):
        mapping = self.node('ShaderNodeMapping')
        wide, tall = size if isinstance(size, tuple) else (size, size)
        mapping.inputs['Scale'].default_value = (1 / wide, 1 / tall, 1)
        mapping.inputs['Rotation'].default_value[2] = math.radians(turn)
        mapping.inputs['Location'].default_value = (*shift, 0)
        self.links.new(self.spot, mapping.inputs['Vector'])
        return mapping.outputs['Vector']

    def picture(self, path, where, color=False, extension='REPEAT'):
        node = self.node('ShaderNodeTexImage', extension=extension)
        node.image = bpy.data.images.load(path)
        node.image.colorspace_settings.name = 'sRGB' if color else 'Non-Color'
        self.links.new(where, node.inputs['Vector'])
        return node.outputs['Color']

    def read(self, *names, color=False):
        path = find(self.folder, *names)
        return self.picture(path, self.map, color) if path else None

    def fold(self):
        """Soft waves and the creases of a cloth that was kept folded."""
        noise = self.node('ShaderNodeTexNoise')
        noise.inputs['Scale'].default_value = .045
        noise.inputs['Detail'].default_value = 2
        self.links.new(self.spot, noise.inputs['Vector'])
        self.wave = self.node('ShaderNodeBump')
        self.wave.inputs['Strength'].default_value = .5
        self.wave.inputs['Distance'].default_value = 1.6
        self.links.new(noise.outputs['Fac'], self.wave.inputs['Height'])
        self.links.new(self.normal.outputs['Normal'], self.wave.inputs['Normal'])
        self.links.new(self.wave.outputs['Normal'], self.shader.inputs['Normal'])

    def tint(self, color, amount=1.0, kind='MULTIPLY'):
        mix = self.node('ShaderNodeMix', data_type='RGBA', blend_type=kind)
        mix.inputs['Factor'].default_value = amount
        self.links.new(self.color, mix.inputs[6])
        mix.inputs[7].default_value = (*color, 1)
        self.color = mix.outputs[2]

    def gray(self, gain):
        node = self.node('ShaderNodeHueSaturation')
        node.inputs['Saturation'].default_value = 0
        node.inputs['Value'].default_value = gain
        self.links.new(self.color, node.inputs['Color'])
        self.color = node.outputs['Color']

    def motif(self, name, where, color, metallic=0, extension='REPEAT', raised=.05):
        mask = self.picture(os.path.join(rig.CACHE, 'patterns', name + '.png'), where, extension=extension)
        mix = self.node('ShaderNodeMix', data_type='RGBA')
        self.links.new(mask, mix.inputs['Factor'])
        self.links.new(self.color, mix.inputs[6])
        mix.inputs[7].default_value = (*color, 1)
        self.color = mix.outputs[2]
        bump = self.node('ShaderNodeBump')
        bump.inputs['Distance'].default_value = raised
        self.links.new(mask, bump.inputs['Height'])
        self.links.new(self.shader.inputs['Normal'].links[0].from_socket, bump.inputs['Normal'])
        self.links.new(bump.outputs['Normal'], self.shader.inputs['Normal'])
        if metallic:
            scale = self.node('ShaderNodeMath', operation='MULTIPLY')
            self.links.new(mask, scale.inputs[0])
            scale.inputs[1].default_value = metallic
            self.links.new(scale.outputs['Value'], self.shader.inputs['Metallic'])
            rough = self.node('ShaderNodeMath', operation='SUBTRACT')
            rough.inputs[0].default_value = .8
            self.links.new(mask, rough.inputs[1])
            shine = self.node('ShaderNodeMath', operation='MAXIMUM')
            self.links.new(rough.outputs['Value'], shine.inputs[0])
            shine.inputs[1].default_value = .3
            self.links.new(shine.outputs['Value'], self.shader.inputs['Roughness'])

    def done(self):
        self.links.new(self.color, self.shader.inputs['Base Color'])
        return self.item


def oak():
    cloth = Cloth('wood_table', 62)
    cloth.wave.inputs['Strength'].default_value = 0
    return cloth.done()


def red_check():
    return Cloth('fabric_pattern_07', 21).done()


def green_check():
    return Cloth('gingham_check', 19).done()


def folk():
    cloth = Cloth('rough_linen', 24)
    cloth.gray(1.2)
    cloth.tint((.95, .92, .85))
    # Two borders: one in front of the globe and one behind it.
    for y in (-15.2, 17):
        where = cloth.place((32, 9), shift=(0, -y / 9 + .5))
        cut = cloth.node('ShaderNodeSeparateXYZ')
        cloth.links.new(where, cut.inputs['Vector'])
        inside = cloth.node('ShaderNodeMath', operation='COMPARE')
        cloth.links.new(cut.outputs['Y'], inside.inputs[0])
        inside.inputs[1].default_value = .5
        inside.inputs[2].default_value = .5
        for name, color in (('folk-red', rig.hexa('#a3121c')), ('folk-black', rig.hexa('#1d1416'))):
            cloth.motif(name, where, color)
            mask = cloth.color.node.inputs['Factor'].links[0].from_socket
            keep = cloth.node('ShaderNodeMath', operation='MULTIPLY')
            cloth.links.new(mask, keep.inputs[0])
            cloth.links.new(inside.outputs['Value'], keep.inputs[1])
            cloth.links.new(keep.outputs['Value'], cloth.color.node.inputs['Factor'])
            cloth.links.new(keep.outputs['Value'], cloth.shader.inputs['Normal'].links[0].from_node.inputs['Height'])
    return cloth.done()


def velvet():
    cloth = Cloth('velour_velvet', 26)
    cloth.gray(1.0)
    cloth.tint(rig.hexa('#7c0914'), kind='MIX', amount=.88)
    cloth.shader.inputs['Sheen Weight'].default_value = .5
    cloth.shader.inputs['Sheen Tint'].default_value = (*rig.hexa('#e0525c'), 1)
    cloth.motif('stars', cloth.place(27, 12), rig.hexa('#f0c56a'), metallic=.35)
    return cloth.done()


def frost():
    cloth = Cloth('rough_linen', 24)
    cloth.gray(1.55)
    cloth.tint(rig.hexa('#2a5f9e'))
    cloth.motif('snowflakes', cloth.place(29, 8), (.84, .88, .93), raised=.03)
    return cloth.done()


CLOTHS = {'oak': oak, 'red-check': red_check, 'green-check': green_check, 'folk': folk, 'velvet': velvet, 'frost': frost}


def main():
    name, samples = (rig.arguments() + ['oak', 48])[:2] if len(rig.arguments()) > 1 else ((rig.arguments() + ['oak'])[0], 48)
    scene = rig.reset()
    bpy.ops.mesh.primitive_cube_add(size=1)
    top = bpy.context.object
    top.scale = (260, 140, 4)
    top.location = (0, BACK - 70, -2)
    bpy.ops.object.transform_apply(location=True, scale=True)
    edge = top.modifiers.new('edge', 'BEVEL')
    edge.width, edge.segments = .8, 5
    bpy.ops.object.shade_smooth()
    top.data.materials.append(CLOTHS[name]())
    rig.camera(depth_of_field=.3)
    rig.evening()
    render = scene.render
    render.use_border = render.use_crop_to_border = True
    render.border_min_x, render.border_max_x, render.border_min_y, render.border_max_y = 0, 1, 0, .52
    scene.render.resolution_percentage = int(os.environ.get('RENDER_SCALE', 100))
    rig.render('table/' + name, int(samples))


if __name__ == '__main__':
    main()
