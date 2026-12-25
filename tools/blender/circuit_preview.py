"""
A quick 3D preview of the whole circuit (tools/blender/circuit.py): the paper plane and its jet reflection
flying the loop, filmed by a chase drone, over plain mirror water, with the path drawn faintly on the water
and the figure's name in the corner. Cycles at a few samples: it is for judging the flight, not the look.

  Blender -b -Y --factory-startup --python tools/blender/circuit_preview.py -- [--res 960x540] [--samples 8]
          [--frames a,b] [--out captures/raw/circuit_preview_v1]
"""
import math
import os
import sys

import bpy
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
import circuit as CI  # noqa: E402

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []


def arg(name, default):
    return argv[argv.index(name) + 1] if name in argv else default


RES = tuple(int(v) for v in arg('--res', '960x540').split('x'))
SAMPLES = int(arg('--samples', '8'))
OUT = os.path.join(ROOT, arg('--out', 'captures/raw/circuit_preview_v1'))
FPS = CI.FPS
N = int(math.floor(CI.END * FPS))
F0, F1 = (int(v) for v in arg('--frames', f'1,{N}').split(','))
# --list a,b,c: only these frames (stills), instead of the range
FRAMES = [int(v) for v in arg('--list', '').split(',') if v] or list(range(F0, F1 + 1))

COLORS = ['#7fb8d8', '#5fa2c9', '#e3a95c', '#d9785a', '#c45f7a', '#9a7fd1', '#62b39a', '#e9d27a', '#e06a4e', '#8fb0c8']

scene = bpy.context.scene
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)
scene.render.engine = 'CYCLES'
try:
    prefs = bpy.context.preferences.addons['cycles'].preferences
    prefs.compute_device_type = 'METAL'
    prefs.get_devices()
    for d in prefs.devices:
        d.use = True
    scene.cycles.device = 'GPU'
except Exception as e:
    print('[preview] GPU not set:', e)
scene.cycles.samples = SAMPLES
scene.cycles.use_denoising = True
scene.cycles.max_bounces = 4
scene.render.resolution_x, scene.render.resolution_y = RES
scene.render.resolution_percentage = 100
scene.render.fps = FPS
scene.render.use_persistent_data = True
scene.render.image_settings.file_format = 'PNG'
scene.view_settings.view_transform = 'AgX'
scene.view_settings.exposure = -0.3


def hexcol(h, a=1.0):
    h = h.lstrip('#')
    srgb = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple((c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4) for c in srgb) + (a,)


def material(name, color=None, rough=0.5, emit=None, strength=1.0, ior=1.45, spec=0.5):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    if color:
        b.inputs['Base Color'].default_value = color
    b.inputs['Roughness'].default_value = rough
    b.inputs['IOR'].default_value = ior
    b.inputs['Specular IOR Level'].default_value = spec
    if emit:
        b.inputs['Emission Color'].default_value = emit
        b.inputs['Emission Strength'].default_value = strength
    return m


# ------------------------------------------------------------------ sky, sun, water
world = bpy.data.worlds.new('Sky')
scene.world = world
world.use_nodes = True
nt = world.node_tree
bg = next(n for n in nt.nodes if n.type == 'BACKGROUND')
sky = nt.nodes.new('ShaderNodeTexSky')
try:
    sky.sky_type = 'NISHITA'
    sky.sun_elevation = math.radians(4.0)
    sky.sun_rotation = math.radians(200.0)
    sky.altitude = 0.0
    sky.air_density = 1.0
    sky.dust_density = 0.6
except Exception as e:
    print('[preview] sky:', e)
nt.links.new(sky.outputs['Color'], bg.inputs['Color'])
bg.inputs['Strength'].default_value = 0.25

sun = bpy.data.objects.new('Sun', bpy.data.lights.new('Sun', 'SUN'))
scene.collection.objects.link(sun)
sun.data.energy = 2.5
sun.data.color = (1.0, 0.78, 0.58)
sun.data.angle = math.radians(1.5)
sun.rotation_euler = (math.radians(90 - 4.0), 0, math.radians(200.0 + 90))

bpy.ops.mesh.primitive_plane_add(size=4000, location=(0, 0, 0))
water = bpy.context.active_object
water.name = 'Water'
water.data.materials.append(material('Water', (0.004, 0.006, 0.009, 1), rough=0.03, ior=1.33, spec=1.0))


# ------------------------------------------------------------------ the planes
def import_glb(path, name):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    new = [o for o in bpy.data.objects if o not in before]
    rig = bpy.data.objects.new(name, None)
    scene.collection.objects.link(rig)
    rig.rotation_mode = 'QUATERNION'
    for o in new:
        if o.parent is None:
            o.parent = rig
    return rig, [o for o in new if o.type == 'MESH']


def world_bbox(meshes):
    pts = [o.matrix_world @ Vector(c) for o in meshes for c in o.bound_box]
    return (Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts))),
            Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts))))


paper, paper_meshes = import_glb(os.path.join(ROOT, 'public/models/paper_plane_origami.glb'), 'PaperPlane')
jet, jet_meshes = import_glb(os.path.join(ROOT, 'public/models/jet.glb'), 'JetReflection')
bpy.context.view_layer.update()
lo, hi = world_bbox(jet_meshes)
for o in jet.children:
    o.location -= (lo + hi) / 2
bpy.context.view_layer.update()
lo_p, hi_p = world_bbox(paper_meshes)
lo, hi = world_bbox(jet_meshes)
K = (hi_p.y - lo_p.y) * 1.25 / (hi.y - lo.y)
for o in jet_meshes:
    o.visible_camera = False          # the jet is only ever seen in the water
    o.visible_shadow = False
    o.visible_diffuse = False


def rotation(s, steady=False):
    bank = s['bank_steady'] if steady else s['bank']
    pitch = s['pitch_steady'] if steady else s['pitch']
    return (Matrix.Rotation(s['heading'] + math.pi / 2, 4, 'Z') @ Matrix.Rotation(-pitch, 4, 'X')
            @ Matrix.Rotation(-bank, 4, 'Y'))


# ------------------------------------------------------------------ the path, drawn faintly on the water
for i, f in enumerate(CI.FIGURES):
    cu = bpy.data.curves.new(f'Path{i}', 'CURVE')
    cu.dimensions = '3D'
    cu.bevel_depth = 0.0025
    sp = cu.splines.new('POLY')
    ts = [f['t0'] + (f['t1'] - f['t0']) * j / 200 for j in range(201)]
    sp.points.add(len(ts) - 1)
    for p, t in zip(sp.points, ts):
        x, y, _ = CI.state(t)['pos']
        p.co = (x, y, 0.002, 1)
    ob = bpy.data.objects.new(f'Path{i}', cu)
    scene.collection.objects.link(ob)
    cu.materials.append(material(f'Path{i}', hexcol(COLORS[i]), emit=hexcol(COLORS[i]), strength=0.25))
    ob.visible_glossy = False


# ------------------------------------------------------------------ the chase drone
cam = bpy.data.objects.new('Drone', bpy.data.cameras.new('Drone'))
scene.collection.objects.link(cam)
scene.camera = cam
cam.data.lens = 28
cam.data.clip_start = 0.02
cam.data.clip_end = 3000
LAG, BACK, UP = 0.45, 1.35, 0.45


def follow(t):
    """The plane as the drone sees it: position and heading averaged over the last LAG seconds."""
    ss = [CI.state(t - LAG * j / 9) for j in range(10)]
    pos = Vector([sum(s['pos'][k] for s in ss) / 10 for k in range(3)])
    hd = sum(s['heading'] for s in ss) / 10
    return pos, hd


# the figure's name, in the frame's corner (text objects carried by the camera, one shown at a time)
labels = []
for i, f in enumerate(CI.FIGURES):
    cu = bpy.data.curves.new(f'Label{i}', 'FONT')
    cu.body = f"{i + 1}. {f['label']}"
    cu.size = 0.0096
    ob = bpy.data.objects.new(f'Label{i}', cu)
    scene.collection.objects.link(ob)
    ob.parent = cam
    ob.location = (-0.18, -0.098, -0.3)
    mat = material(f'Label{i}', (1, 1, 1, 1), emit=(1, 1, 1, 1), strength=1.2)
    cu.materials.append(mat)
    for o in (ob,):
        o.visible_glossy = False
        o.visible_shadow = False
    labels.append(ob)


for fr in FRAMES:
    t = (fr - 1) / FPS
    s = CI.state(t)
    loc = Vector(s['pos'])
    for ob, m in ((paper, Matrix.Translation(loc) @ rotation(s)),
                  (jet, Matrix.Translation(loc) @ rotation(s, steady=True) @ Matrix.Scale(K, 4))):
        l, q, sc = m.decompose()
        ob.location, ob.rotation_quaternion, ob.scale = l, q, sc
        for p in ('location', 'rotation_quaternion', 'scale'):
            ob.keyframe_insert(p, frame=fr)
    pos, hd = follow(t)
    eye = pos + Vector((-math.cos(hd) * BACK, -math.sin(hd) * BACK, 0))
    eye.z = max(0.15, pos.z + UP)
    target = pos + Vector((math.cos(hd) * 1.2, math.sin(hd) * 1.2, 0))
    target.z = pos.z * 0.6
    q = (target - eye).to_track_quat('-Z', 'Y')
    cam.location = eye
    cam.rotation_mode = 'QUATERNION'
    cam.rotation_quaternion = q
    cam.keyframe_insert('location', frame=fr)
    cam.keyframe_insert('rotation_quaternion', frame=fr)
    fi = CI.FIGURES.index(CI.figure_at(t))
    for i, ob in enumerate(labels):
        ob.hide_render = (i != fi)
        ob.keyframe_insert('hide_render', frame=fr)

for ob in [paper, jet, cam] + labels:
    if ob.animation_data and ob.animation_data.action:
        for fc in getattr(ob.animation_data.action, 'fcurves', []):
            for kp in fc.keyframe_points:
                kp.interpolation = 'CONSTANT' if fc.data_path == 'hide_render' else 'LINEAR'

os.makedirs(OUT, exist_ok=True)
import time  # noqa: E402
t_start = time.time()
for fr in FRAMES:
    scene.frame_set(fr)
    scene.render.filepath = os.path.join(OUT, f'f{fr:04d}.png')
    bpy.ops.render.render(write_still=True)
print(f'[preview] rendered {len(FRAMES)} frames at {RES[0]}x{RES[1]} in {time.time() - t_start:.0f} s -> {OUT}')
