"""Shared Blender rig: the camera of the game, the evening light and the render settings.

One Blender unit is one centimetre. The globe stands at the origin, on the table (z = 0), and the
camera looks along +Y. The page uses the same camera for the parts drawn live (js/view.js), so the
numbers below and the ones there must stay equal.
"""
import math
import os
import sys

import bpy
from mathutils import Matrix, Vector

CACHE = os.environ.get('RENDER_CACHE', os.path.expanduser('~/.cache/bubu-render'))
OUT = os.path.join(CACHE, 'out')
LIBRARY = os.path.join(CACHE, 'ph')

FRAME = 40.0        # width of the square picture at the globe, in cm
DISTANCE = 75.0     # camera to globe
PITCH = math.radians(9)
AIM = 7.0           # height the camera looks at
SIZE = 2048         # pixels of the full square picture
THREADS = 9


def arguments():
    """Words after `--` on the command line."""
    return sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'
    scene.render.threads_mode = 'FIXED'
    scene.render.threads = int(os.environ.get('RENDER_THREADS', THREADS))
    cycles = scene.cycles
    cycles.device = 'CPU'
    cycles.samples = 96
    cycles.use_adaptive_sampling = True
    cycles.adaptive_threshold = .02
    cycles.use_denoising = True
    cycles.denoiser = 'OPENIMAGEDENOISE'
    cycles.max_bounces = 8
    cycles.sample_clamp_indirect = 6
    cycles.caustics_reflective = False
    cycles.caustics_refractive = False
    scene.view_settings.view_transform = 'Khronos PBR Neutral'
    scene.view_settings.look = 'None'
    scene.render.film_transparent = True
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGBA'
    scene.render.use_persistent_data = True
    return scene


def camera(depth_of_field=0):
    """The camera of the game; `depth_of_field` is the radius of its lens in cm."""
    scene = bpy.context.scene
    data = bpy.data.cameras.new('camera')
    data.sensor_width = 36
    data.lens = 36 * DISTANCE / FRAME
    data.clip_end = 5000
    item = bpy.data.objects.new('camera', data)
    scene.collection.objects.link(item)
    item.location = (0, -DISTANCE * math.cos(PITCH), AIM + DISTANCE * math.sin(PITCH))
    item.rotation_euler = (math.pi / 2 - PITCH, 0, 0)
    if depth_of_field:
        data.dof.use_dof = True
        data.dof.focus_distance = DISTANCE
        data.dof.aperture_fstop = data.lens * 1e-3 / (2 * depth_of_field)
    scene.camera = item
    scene.render.resolution_x = scene.render.resolution_y = SIZE
    return item


def crop(left, right, bottom, top):
    """Render only a box around the globe's foot; the four values are cm in the picture plane."""
    render = bpy.context.scene.render
    foot = project((0, 0, 0))
    render.use_border = render.use_crop_to_border = True
    render.border_min_x = foot[0] + left / FRAME
    render.border_max_x = foot[0] + right / FRAME
    render.border_min_y = foot[1] + bottom / FRAME
    render.border_max_y = foot[1] + top / FRAME


def project(point):
    """Picture coordinates (0..1, from the bottom left) of a point in the room."""
    y, z = point[1], point[2] - AIM
    depth = DISTANCE + y * math.cos(PITCH) - z * math.sin(PITCH)
    up = y * math.sin(PITCH) + z * math.cos(PITCH)
    scale = DISTANCE / depth / FRAME
    return .5 + point[0] * scale, .5 + up * scale


def area(name, location, target, size, power, color):
    data = bpy.data.lights.new(name, 'AREA')
    data.shape = 'DISK'
    data.size = size
    data.energy = power
    data.color = color
    item = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(item)
    item.location = location
    item.rotation_euler = (Vector(target) - Vector(location)).to_track_quat('-Z', 'Y').to_euler()
    return item


def evening(strength=1.0):
    """A warm lamp from the upper left, a cool window on the right, the tree lights behind."""
    world = bpy.data.worlds.new('room')
    bpy.context.scene.world = world
    world.use_nodes = True
    nodes, links = world.node_tree.nodes, world.node_tree.links
    picture = nodes.new('ShaderNodeTexEnvironment')
    picture.image = bpy.data.images.load(os.path.join(LIBRARY, 'hdr', 'light.hdr'))
    turn = nodes.new('ShaderNodeMapping')
    turn.inputs['Rotation'].default_value[2] = math.radians(100)
    where = nodes.new('ShaderNodeTexCoord')
    links.new(where.outputs['Generated'], turn.inputs['Vector'])
    links.new(turn.outputs['Vector'], picture.inputs['Vector'])
    links.new(picture.outputs['Color'], nodes['Background'].inputs['Color'])
    nodes['Background'].inputs['Strength'].default_value = .55 * strength
    area('lamp', (-55, -45, 70), (0, 0, 4), 34, 52000 * strength, (1, .83, .62))
    area('window', (75, -20, 45), (0, 0, 5), 46, 17000 * strength, (.72, .84, 1))
    area('tree', (25, 80, 40), (0, 0, 6), 40, 30000 * strength, (1, .72, .42))


def shadow_catcher(size=400):
    bpy.ops.mesh.primitive_plane_add(size=size)
    plane = bpy.context.object
    plane.is_shadow_catcher = True
    return plane


def material(name, color=(1, 1, 1), roughness=.5, metallic=0, **more):
    """A Principled material; `more` sets any other input, e.g. coat_weight=1."""
    item = bpy.data.materials.new(name)
    item.use_nodes = True
    shader = item.node_tree.nodes['Principled BSDF']
    shader.inputs['Base Color'].default_value = (*color, 1)
    shader.inputs['Roughness'].default_value = roughness
    shader.inputs['Metallic'].default_value = metallic
    for key, value in more.items():
        shader.inputs[key.replace('_', ' ').title()].default_value = value
    return item


def hexa(text):
    """A CSS colour as linear RGB."""
    channels = [int(text[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return tuple(c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4 for c in channels)


def ball(name, location, radii, skin, parent=None, segments=48, rings=32, rotation=(0, 0, 0)):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=segments, ring_count=rings, radius=1)
    item = bpy.context.object
    item.name = name
    item.location, item.scale, item.rotation_euler = location, radii, rotation
    bpy.ops.object.shade_smooth()
    if skin:
        item.data.materials.append(skin)
    if parent:
        item.parent = parent
    return item


def tube(name, points, radius, skin, parent=None, resolution=6):
    data = bpy.data.curves.new(name, 'CURVE')
    data.dimensions = '3D'
    data.bevel_depth = radius
    data.bevel_resolution = resolution
    data.use_fill_caps = True
    line = data.splines.new('NURBS')
    line.points.add(len(points) - 1)
    for spot, point in zip(line.points, points):
        spot.co = (*point, 1)
    line.use_endpoint_u = True
    line.order_u = min(4, len(points))
    item = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(item)
    if skin:
        data.materials.append(skin)
    if parent:
        item.parent = parent
    return item


def render(name, samples=None):
    scene = bpy.context.scene
    if samples:
        scene.cycles.samples = samples
    scene.render.filepath = os.path.join(OUT, name + '.png')
    os.makedirs(os.path.dirname(scene.render.filepath), exist_ok=True)
    bpy.ops.render.render(write_still=True)
