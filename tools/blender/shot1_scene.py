"""
Shot 1 — "The idea", built in Blender for Cycles.

A white paper plane glides low over calm, misty water; the water reflects a black-gloss
fighter jet instead of the paper plane. The jet is invisible to the camera and visible only
to reflection (glossy) rays, so its reflection is physically right: bent by the ripples,
blurred by the lens. The paper plane is hidden from reflections.

Same models, same flight and same three-quarter camera as the real-time version
(src/film/shots/idea.js), converted from three.js (Y up) to Blender (Z up).

Usage (from the project root):
  Blender -b -Y --factory-startup --python tools/blender/shot1_scene.py -- \
      [--frame 46] [--res 1600x900] [--samples 256] [--out captures/blender/shot1.png] \
      [--save assets-src/blender/shot1.blend] [--framing title|center] [--norender]
      [--ambiance aube|couvert|doree] [--eau noir|bleuvert|acier] [--anim 1,270] [--border x0,x1,y0,y1]
"""
import bpy
import math
import os
import sys
import time
from mathutils import Matrix, Vector, Quaternion

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []


def arg(name, default=None):
    if f'--{name}' in argv:
        i = argv.index(f'--{name}')
        return argv[i + 1] if i + 1 < len(argv) and not argv[i + 1].startswith('--') else True
    return default


FPS = 30
DURATION = 9.0
FRAME = int(arg('frame', 46))                    # frame 1 = t 0 ; frame 46 = t 1.5 s
RES = [int(v) for v in str(arg('res', '1600x900')).split('x')]
SAMPLES = int(arg('samples', 256))
OUT = os.path.join(ROOT, arg('out', 'captures/blender/shot1.png'))
SAVE = arg('save')
FRAMING = arg('framing', 'title')

# ------------------------------------------------------------------ look (tuning knobs)
LOOK = {
    'paper_model': 'public/models/paper_plane_origami.glb',
    'plane_height': 0.09, 'plane_bob': 0.012, 'speed': 2.4, 'jet_scale': 1.25,
    # camera, relative to the plane (three.js axes): from a to b over the shot, aimed at plane + look
    'cam_a': (-0.55, 0.1, 0.62), 'cam_b': (-0.78, 0.11, -0.1), 'cam_look': (0, -0.09, 0.1), 'fov': 42.0, 'title_shift': 0.20, 'shift_y': 0.0, 'vignette': 0.0,
    # the plane's wake on the water (metres): V arms of ripples, a disturbed trail, rings under it
    'wake_angle_deg': 16.0, 'wake_arm_amp': 0.0011, 'wake_arm_k': 200.0, 'wake_trail_amp': 0.003,
    'wake_ring_amp': 0.0003, 'wake_length': 2.4, 'wake_pale': 0.45,
    'water_color': '#0f3a44', 'water_roughness': 0.025, 'water_specular': 1.0,
    # wind waves: direction relative to the camera at t 4.5 s (degrees to the right of where it looks),
    # steepness of the long (swell) and short (ripples) waves, gust patches (size m, speed m/s, calm level)
    'wave_dir_cam': -150.0, 'wave_steep_long': 0.003, 'wave_steep_short': 0.018,
    'gust_scale': 6.0, 'gust_speed': 0.6, 'gust_calm': 0.04, 'gust_below': 1.2, 'calm_radius': (0.35, 1.2), 'water_rough_far': 0.04,
    # a real water body under the surface (transparent surface, colour from the water itself)
    'water_volume': True, 'water_depth': 30.0, 'water_density': 1.0,
    # (in Blender the absorption colour is the colour that passes: water lets blue-green through, eats red)
    'water_scatter_color': '#2a9aa0', 'water_absorb_color': '#4aa6ae',
    'paper_color': '#f2f0ea', 'paper_translucency': 0.18,
    'fstop': 2.0, 'shutter': 0.5,
    'exposure': 0.85, 'look': 'AgX - Base Contrast',
    'streak_strength': 0.35,
    # the fine spray lifted behind the plane: a veil of mist (a volume) and droplets (points)
    'spray': 1.0, 'spray_density': 12.0, 'spray_color': '#f1f4f5', 'spray_aniso': 0.65,
    'spray_sun': 0.7, 'spray_glow_aniso': 0.6, 'spray_fresh': 2.5,
    'spray_length': 0.7, 'spray_rise': 0.035, 'spray_width': 0.09, 'spray_blob': 0.035, 'spray_step': 0.006,
    'spray_shadows': False,
    'drops': 60000, 'drop_size': 2.0, 'drop_up': 0.8, 'drop_rough': 0.25, 'drop_glow': 8.0,
}

# ------------------------------------------------------------------ ambiances: the light, the sky and the mist
# The sun is placed relative to the camera at t 4.5 s: sun_az_cam degrees to the right of where the
# camera looks, sun_el degrees above the horizon.
AMBIANCES = {
    # dawn in the mist: a low sun behind the haze, ahead of the plane, top right of the frame
    'aube': {
        'sun_az_cam': 13.0, 'sun_el': 4.5, 'sun_strength': 9.0, 'sun_angle_deg': 2.5, 'sun_color': '#ffd6a6',
        'glint': 1.0, 'glint_angle_deg': 0.8,
        'sky_strength': 0.45,
        'sky_stops': [(-1.0, '#22323c'), (0.0, '#a4b6c0'), (0.03, '#92a7b5'), (0.12, '#7290a6'), (0.35, '#4f6f8c'), (1.0, '#33506e')],
        'warm_color': '#f6cf9c', 'warm_amount': 0.8, 'warm_spread': 12.0, 'warm_height': 0.22,
        'glow_wide': 0.3, 'glow_tight': 3.0, 'disc': 600.0, 'disc_deg': 0.6,
        'clouds': 0.85, 'cloud_dark': '#566b7e', 'cloud_lit': '#f3d2a8', 'cloud_scale': 0.8, 'cloud_cover': (0.45, 0.62),
        'fog_layers': [(2.0, 0.01), (14.0, 0.0035)], 'fog_color': '#dfe8ec', 'fog_anisotropy': 0.88,
        'smoke': 0.0, 'smoke_falloff': 0.06, 'smoke_top': 0.35, 'smoke_scale': (1.6, 1.6, 7.0),
        'smoke_cover': (0.45, 0.75), 'smoke_wind': (0.12, -0.04), 'smoke_aniso': 0.55,
        'fill_power': 5.0, 'fill_color': '#dde7ee',
        'paper_translucency': 0.28, 'exposure': 0.7, 'mist_glow': 0.3,
        'fog_banks': (0.8, 90.0, 2.5), 'fog_step': 4.0, 'fog_shadows': False, 'shift_y': 0.04, 'title_shift': 0.27, 'vignette': 0.3,
    },
    # overcast, refined: the soft grey-green light of version 2, with a textured sky
    'couvert': {
        'sun_az_cam': -70.0, 'sun_el': 50.0, 'sun_strength': 4.0, 'sun_angle_deg': 20.0, 'sun_color': '#f4f1ea',
        'glint': 0.0, 'glint_angle_deg': 1.0,
        'sky_strength': 0.9,
        'sky_stops': [(-1.0, '#21505c'), (0.0, '#b3c6ca'), (0.05, '#98b4bb'), (0.2, '#6f95a3'), (0.5, '#4b7587'), (1.0, '#335a6c')],
        'warm_color': '#d9dcd6', 'warm_amount': 0.0, 'warm_spread': 4.0, 'warm_height': 0.2,
        'glow_wide': 0.15, 'glow_tight': 0.0, 'disc': 0.0, 'disc_deg': 0.6,
        'clouds': 0.9, 'cloud_dark': '#4f6d7c', 'cloud_lit': '#bccbce', 'cloud_scale': 0.8, 'cloud_cover': (0.35, 0.65),
        'fog_layers': [(3.0, 0.008), (30.0, 0.005)], 'fog_color': '#a9c6cc', 'fog_anisotropy': 0.5,
        'smoke': 0.0, 'smoke_falloff': 0.06, 'smoke_top': 0.35, 'smoke_scale': (1.6, 1.6, 7.0),
        'smoke_cover': (0.45, 0.75), 'smoke_wind': (0.12, -0.04), 'smoke_aniso': 0.3,
        'fill_power': 1.5, 'fill_color': '#e8eef0',
        'paper_translucency': 0.2, 'exposure': 0.8, 'mist_glow': 0.5,
        'fog_banks': (0.6, 90.0, 3.0), 'fog_step': 4.0, 'fog_shadows': False, 'shift_y': 0.04, 'title_shift': 0.27, 'vignette': 0.3,
    },
    # golden hour: a clear low sun from the front right, warm light everywhere, light haze
    'doree': {
        'sun_az_cam': 55.0, 'sun_el': 6.0, 'sun_strength': 12.0, 'sun_angle_deg': 1.5, 'sun_color': '#ffad5e',
        'glint': 0.6, 'glint_angle_deg': 1.0,
        'sky_strength': 0.8,
        'sky_stops': [(-1.0, '#3a3a44'), (0.0, '#f4c9a0'), (0.03, '#e9b891'), (0.12, '#a9a7b1'), (0.35, '#6f88a6'), (1.0, '#4a6790')],
        'warm_color': '#ffbf84', 'warm_amount': 1.0, 'warm_spread': 5.0, 'warm_height': 0.3,
        'glow_wide': 0.8, 'glow_tight': 4.0, 'disc': 600.0, 'disc_deg': 0.6,
        'clouds': 0.7, 'cloud_dark': '#7c6f80', 'cloud_lit': '#ffc58e', 'cloud_scale': 0.8, 'cloud_cover': (0.45, 0.65),
        'fog_layers': [(1.5, 0.005), (20.0, 0.002)], 'fog_color': '#fff1e4', 'fog_anisotropy': 0.8,
        'smoke': 0.0, 'smoke_falloff': 0.05, 'smoke_top': 0.3, 'smoke_scale': (1.6, 1.6, 7.0),
        'smoke_cover': (0.5, 0.78), 'smoke_wind': (0.12, -0.04), 'smoke_aniso': 0.6,
        'fill_power': 1.5, 'fill_color': '#efe2d2',
        'paper_translucency': 0.24, 'exposure': 0.7, 'mist_glow': 0.6,
        'fog_banks': (0.6, 90.0, 2.5), 'fog_step': 4.0, 'fog_shadows': False, 'shift_y': 0.04, 'title_shift': 0.27, 'vignette': 0.3,
    },
}
AMBIANCE = arg('ambiance', 'aube')
LOOK.update(AMBIANCES[AMBIANCE])
# the water's colour (step 2): the near-black mirror was chosen; the two others are kept
WATERS = {
    'noir': {'water_density': 3.0, 'water_scatter_color': '#0b1114', 'water_absorb_color': '#0b1114'},
    'bleuvert': {'water_density': 2.0, 'water_scatter_color': '#2a9aa0', 'water_absorb_color': '#4aa6ae'},
    'acier': {'water_density': 2.0, 'water_scatter_color': '#5a7f9c', 'water_absorb_color': '#7d98b0'},
}
EAU = arg('eau', 'noir')
LOOK.update(WATERS[EAU])
# quick tests: --set "smoke=0;fill_power=4"
if arg('set'):
    import ast
    for kv in str(arg('set')).split(';'):
        k, v = kv.split('=', 1)
        assert k.strip() in LOOK, k
        LOOK[k.strip()] = ast.literal_eval(v.strip())

# three.js (x, y, z) -> Blender (x, -z, y)
C = Matrix(((1, 0, 0, 0), (0, 0, -1, 0), (0, 1, 0, 0), (0, 0, 0, 1)))
C_INV = C.inverted()


def lin(hexstr):
    h = hexstr.lstrip('#')
    out = []
    for i in (0, 2, 4):
        c = int(h[i:i + 2], 16) / 255
        out.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return (*out, 1.0)


def smooth(a, b, x):
    t = min(1, max(0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


# ------------------------------------------------------------------ the flight (three.js space)
def plane_pose(t):
    p = Vector((0.06 * math.sin(0.55 * t), LOOK['plane_height'] + LOOK['plane_bob'] * math.sin(1.6 * t), LOOK['speed'] * t))
    ex = -0.035 + 0.035 * math.sin(1.6 * t + 1.2)
    ey = 0.05 * math.sin(0.45 * t)
    ez = 0.03 + 0.09 * math.sin(0.8 * t)
    r = Matrix.Rotation(ey, 4, 'Y') @ Matrix.Rotation(ex, 4, 'X') @ Matrix.Rotation(ez, 4, 'Z')  # three 'YXZ'
    return p, r


A_OFF, B_OFF, LOOK_OFF, FOV = Vector(LOOK['cam_a']), Vector(LOOK['cam_b']), Vector(LOOK['cam_look']), LOOK['fov']


def camera_matrix(t, p):
    u = smooth(0, DURATION, t)
    off = A_OFF.lerp(B_OFF, u)
    off.x += 0.03 * math.sin(t * 0.9)
    off.y += 0.012 * math.sin(t * 1.3 + 0.5)
    eye = p + off
    eye.y = max(0.03, eye.y)
    target = p + LOOK_OFF
    z = (eye - target).normalized()
    x = Vector((0, 1, 0)).cross(z).normalized()
    y = z.cross(x)
    m = Matrix.Identity(4)
    for i in range(3):
        m[i][0], m[i][1], m[i][2], m[i][3] = x[i], y[i], z[i], eye[i]
    return C @ m   # camera axes keep the same convention in both programs


# ------------------------------------------------------------------ scene
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.fps = FPS
scene.frame_start, scene.frame_end = 1, int(DURATION * FPS)
scene.frame_set(FRAME)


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
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return lo, hi


# the origami plane (SH3D | KUB, CC BY 4.0), prepared by tools/blender/prepare_origami_plane.py
paper_rig, paper_meshes = import_glb(os.path.join(ROOT, LOOK['paper_model']), 'PaperPlane')
for o in paper_meshes:
    # shading normals from the geometry itself (imported custom normals can fight the faces in Cycles)
    with bpy.context.temp_override(object=o, active_object=o, selected_objects=[o], selected_editable_objects=[o]):
        bpy.ops.mesh.customdata_custom_splitnormals_clear()
    o.data.shade_smooth()
    o.data.set_sharp_from_angle(angle=math.radians(30))
jet_rig, jet_meshes = import_glb(os.path.join(ROOT, 'public/models/jet.glb'), 'JetReflection')
bpy.context.view_layer.update()
# centre the jet on its own bounding box, so the reflection sits right under the paper plane
lo_j, hi_j = world_bbox(jet_meshes)
for o in jet_rig.children:
    o.location -= (lo_j + hi_j) / 2
bpy.context.view_layer.update()
lo, hi = world_bbox(paper_meshes)
PAPER_LEN = hi.y - lo.y          # along the flight axis (Blender Y)
PAPER_SPAN = hi.x - lo.x         # wingspan (Blender X)
PAPER_MID = (lo + hi) / 2        # the middle of the plane, relative to its rig
lo_j, hi_j = world_bbox(jet_meshes)
JET_LEN = hi_j.y - lo_j.y
K = PAPER_LEN * LOOK['jet_scale'] / JET_LEN
print(f'[shot1] paper length {PAPER_LEN:.3f} m, jet length {JET_LEN:.2f} m, reflection scale {K:.4f}, '
      f'jet half height {(hi_j.z - lo_j.z) / 2 * K * 100:.1f} cm, flight height {LOOK["plane_height"] * 100:.0f} cm')

# ------------------------------------------------------------------ materials
def principled(name, **inputs):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    for k, v in inputs.items():
        b.inputs[k].default_value = v
    return m, b


# paper: off-white, matte, a little light passes through, faint fibres
paper_mat, paper_bsdf = principled('Paper', **{'Base Color': lin(LOOK['paper_color']), 'Roughness': 0.72})
nt = paper_mat.node_tree
out = next(n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL')
transl = nt.nodes.new('ShaderNodeBsdfTranslucent')
transl.inputs['Color'].default_value = lin('#efe6d6')
mix = nt.nodes.new('ShaderNodeMixShader')
mix.inputs['Fac'].default_value = LOOK['paper_translucency']
nt.links.new(paper_bsdf.outputs['BSDF'], mix.inputs[1])
nt.links.new(transl.outputs['BSDF'], mix.inputs[2])
nt.links.new(mix.outputs['Shader'], out.inputs['Surface'])
fib = nt.nodes.new('ShaderNodeTexNoise')
fib.inputs['Scale'].default_value = 900.0
fib.inputs['Detail'].default_value = 6.0
bump = nt.nodes.new('ShaderNodeBump')
bump.inputs['Strength'].default_value = 0.05
bump.inputs['Distance'].default_value = 0.0002
nt.links.new(fib.outputs['Fac'], bump.inputs['Height'])
nt.links.new(bump.outputs['Normal'], paper_bsdf.inputs['Normal'])
for o in paper_meshes:
    o.data.materials.clear()
    o.data.materials.append(paper_mat)
    o.visible_glossy = False          # the water must not reflect the paper plane

# jet: black gloss, like the chosen livery
jet_skin, _ = principled('JetBlackGloss', **{'Base Color': lin('#060607'), 'Roughness': 0.14, 'Coat Weight': 1.0, 'Coat Roughness': 0.04})
jet_glass, _ = principled('JetCanopy', **{'Base Color': lin('#1b1712'), 'Roughness': 0.05, 'Coat Weight': 1.0, 'Coat Roughness': 0.02})
jet_dark, _ = principled('JetCockpit', **{'Base Color': lin('#101112'), 'Roughness': 0.5})
for o in jet_meshes:
    n = o.name.lower()
    m = jet_glass if 'canopy' in n else jet_dark if 'cockpit' in n else jet_skin
    o.data.materials.clear()
    o.data.materials.append(m)
    o.visible_camera = False          # only the water shows it
    o.visible_diffuse = False
    o.visible_shadow = False
    o.visible_transmission = False
    o.visible_volume_scatter = False

# speed streaks behind the engines, also only in the reflection
body = max(jet_meshes, key=lambda o: len(o.data.vertices))
mw = jet_rig.matrix_world.inverted() @ body.matrix_world
verts = [mw @ v.co for v in body.data.vertices]
core = [v for v in verts if abs(v.x) < 1.5]      # the engines, not the tail fins
rear = max(v.y for v in core)
near = [v for v in core if v.y > rear - 0.3]
nozzles = []
for side in (-1, 1):
    pts = [v for v in near if v.x * side > 0]
    if pts:
        nozzles.append(sum(pts, Vector()) / len(pts))
print('[shot1] nozzles', [tuple(round(c, 2) for c in n) for n in nozzles])

streak_mat = bpy.data.materials.new('Streak')
streak_mat.use_nodes = True
snt = streak_mat.node_tree
snt.nodes.clear()
so = snt.nodes.new('ShaderNodeOutputMaterial')
uv = snt.nodes.new('ShaderNodeTexCoord')
sep = snt.nodes.new('ShaderNodeSeparateXYZ')
snt.links.new(uv.outputs['UV'], sep.inputs['Vector'])
# along: 1 at the nozzle, 0 at the tail end ; across: 1 in the middle, 0 at the edges
along = snt.nodes.new('ShaderNodeMath'); along.operation = 'POWER'; along.inputs[1].default_value = 2.2
inv = snt.nodes.new('ShaderNodeMath'); inv.operation = 'SUBTRACT'; inv.inputs[0].default_value = 1.0
snt.links.new(sep.outputs['Y'], inv.inputs[1]); snt.links.new(inv.outputs[0], along.inputs[0])
c1 = snt.nodes.new('ShaderNodeMath'); c1.operation = 'MULTIPLY_ADD'; c1.inputs[1].default_value = 2.0; c1.inputs[2].default_value = -1.0
snt.links.new(sep.outputs['X'], c1.inputs[0])
c2 = snt.nodes.new('ShaderNodeMath'); c2.operation = 'ABSOLUTE'; snt.links.new(c1.outputs[0], c2.inputs[0])
c3 = snt.nodes.new('ShaderNodeMath'); c3.operation = 'SUBTRACT'; c3.inputs[0].default_value = 1.0; snt.links.new(c2.outputs[0], c3.inputs[1])
c4 = snt.nodes.new('ShaderNodeMath'); c4.operation = 'POWER'; c4.inputs[1].default_value = 1.5; snt.links.new(c3.outputs[0], c4.inputs[0])
mask = snt.nodes.new('ShaderNodeMath'); mask.operation = 'MULTIPLY'
snt.links.new(along.outputs[0], mask.inputs[0]); snt.links.new(c4.outputs[0], mask.inputs[1])
strength = snt.nodes.new('ShaderNodeMath'); strength.operation = 'MULTIPLY'; strength.inputs[1].default_value = LOOK['streak_strength']
snt.links.new(mask.outputs[0], strength.inputs[0])
em = snt.nodes.new('ShaderNodeEmission'); em.inputs['Color'].default_value = lin('#e4f6fa')
snt.links.new(strength.outputs[0], em.inputs['Strength'])
tr = snt.nodes.new('ShaderNodeBsdfTransparent')
add = snt.nodes.new('ShaderNodeAddShader')
snt.links.new(tr.outputs[0], add.inputs[0]); snt.links.new(em.outputs[0], add.inputs[1])
snt.links.new(add.outputs[0], so.inputs['Surface'])


def streak_mesh(origin, length=16.0, width=0.55):
    import bmesh
    me = bpy.data.meshes.new('Streak')
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new()
    for axis in ('x', 'z'):          # two crossed quads, along +Y (behind the jet)
        d = Vector((width / 2, 0, 0)) if axis == 'x' else Vector((0, 0, width / 2))
        vs = [bm.verts.new(origin - d), bm.verts.new(origin + d),
              bm.verts.new(origin + d + Vector((0, length, 0))), bm.verts.new(origin - d + Vector((0, length, 0)))]
        f = bm.faces.new(vs)
        for loop, (u, v) in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
            loop[uvl].uv = (u, v)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new('Streak', me)
    scene.collection.objects.link(ob)
    ob.parent = jet_rig
    me.materials.append(streak_mat)
    ob.visible_camera = ob.visible_diffuse = ob.visible_shadow = ob.visible_transmission = ob.visible_volume_scatter = False
    return ob


for n in nozzles:
    streak_mesh(n)

# ------------------------------------------------------------------ small helper to write node maths
class Expr:
    """Builds Math nodes from Python expressions: each call returns an output socket."""

    def __init__(self, nt):
        self.nt = nt

    def put(self, sock, v):
        if isinstance(v, (int, float)):
            sock.default_value = v
        else:
            self.nt.links.new(v, sock)

    def m(self, op, a, b=None, c=None):
        n = self.nt.nodes.new('ShaderNodeMath')
        n.operation = op
        for i, v in enumerate((a, b, c)):
            if v is not None:
                self.put(n.inputs[i], v)
        return n.outputs[0]

    def add(self, *xs):
        acc = xs[0]
        for x in xs[1:]:
            acc = self.m('ADD', acc, x)
        return acc

    def mul(self, *xs):
        acc = xs[0]
        for x in xs[1:]:
            acc = self.m('MULTIPLY', acc, x)
        return acc

    def gauss(self, x, w):                    # exp(-(x / w)^2)
        q = self.m('DIVIDE', x, w)
        return self.m('EXPONENT', self.mul(q, q, -1.0))

    def smoothstep(self, e0, e1, x):
        n = self.nt.nodes.new('ShaderNodeMapRange')
        n.interpolation_type = 'SMOOTHSTEP'
        n.clamp = True
        self.put(n.inputs['Value'], x)
        n.inputs['From Min'].default_value, n.inputs['From Max'].default_value = e0, e1
        return n.outputs['Result']

    def time(self):
        """Seconds since the start of the shot (a driver: a simple expression, no script needed)."""
        n = self.nt.nodes.new('ShaderNodeValue')
        fc = n.outputs[0].driver_add('default_value')
        fc.driver.type = 'SCRIPTED'
        fc.driver.expression = f'(frame - 1) / {FPS}'
        return n.outputs[0]


# an invisible marker that follows the plane on the water, heading along its path:
# the wake is drawn in its frame (x across the path, y behind the plane)
wake_origin = bpy.data.objects.new('WakeOrigin', None)
scene.collection.objects.link(wake_origin)
wake_origin.rotation_mode = 'QUATERNION'

# ------------------------------------------------------------------ water
# The surface is a sum of wind-wave trains. Each travels at its own speed, as on real water (long waves
# faster than short ones), spread around the wind direction; the short ones have sharper crests than
# troughs (Stokes). Short ripples only where gusts touch the water (cat's paws), glassy slicks elsewhere.
# The short waves fade out with distance, where they would be smaller than a pixel (no shimmering in
# motion); the far water gets a little rougher instead.
def cam_forward_h(t=4.5):
    p, _ = plane_pose(t)
    m = camera_matrix(t, p)
    f = -Vector((m[0][2], m[1][2], 0.0))
    return f.normalized()


if LOOK['water_volume']:
    # a deep box: its top is the surface, its inside is the water itself
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, -LOOK['water_depth'] / 2))
    water = bpy.context.active_object
    water.scale = (4000, 4000, LOOK['water_depth'])
else:
    bpy.ops.mesh.primitive_plane_add(size=4000, location=(0, 0, 0))
    water = bpy.context.active_object
water.name = 'Water'
wmat, wbsdf = principled('Water', **{'Base Color': lin(LOOK['water_color']), 'Roughness': LOOK['water_roughness'], 'IOR': 1.333,
                                         'Specular IOR Level': LOOK['water_specular']})   # a touch more mirror than nature
wnt = wmat.node_tree
wout = next(n for n in wnt.nodes if n.type == 'OUTPUT_MATERIAL')
geo = wnt.nodes.new('ShaderNodeNewGeometry')
X = Expr(wnt)
T = X.time()
psep = wnt.nodes.new('ShaderNodeSeparateXYZ')
wnt.links.new(geo.outputs['Position'], psep.inputs['Vector'])
px, py = psep.outputs['X'], psep.outputs['Y']
camd = wnt.nodes.new('ShaderNodeCameraData')
vdist = camd.outputs['View Distance']

fh = cam_forward_h()
rh = Vector((fh.y, -fh.x, 0.0))
wa = math.radians(LOOK['wave_dir_cam'])
wind = (fh * math.cos(wa) + rh * math.sin(wa)).normalized()       # where the waves travel
# gusts: patches of ripples drifting with the wind, glassy water between them
gmap = wnt.nodes.new('ShaderNodeMapping')
gmap.inputs['Scale'].default_value = (1 / LOOK['gust_scale'], 1 / LOOK['gust_scale'], 1.0)
for i, c in enumerate((wind.x, wind.y)):
    fc = gmap.inputs['Location'].driver_add('default_value', i)
    fc.driver.type = 'SCRIPTED'
    fc.driver.expression = f"{-c * LOOK['gust_speed'] / LOOK['gust_scale']:.5f} * (frame - 1) / {FPS}"
wnt.links.new(geo.outputs['Position'], gmap.inputs['Vector'])
gnz = wnt.nodes.new('ShaderNodeTexNoise')
gnz.noise_dimensions = '4D'
gnz.inputs['Scale'].default_value = 1.0; gnz.inputs['Detail'].default_value = 3.0; gnz.inputs['Roughness'].default_value = 0.6
wnt.links.new(gmap.outputs['Vector'], gnz.inputs['Vector'])
X.put(gnz.inputs['W'], X.mul(T, 0.05))
gust = X.add(LOOK['gust_calm'], X.mul(X.smoothstep(0.42, 0.62, gnz.outputs['Fac']), 1.0 - LOOK['gust_calm']))

rng = __import__('random').Random(7)
long_sum, short_sum = None, None
n_trains = 18
for i in range(n_trains):
    lam = 4.0 * (0.025 / 4.0) ** (i / (n_trains - 1))               # 4 m down to 2.5 cm
    lam *= rng.uniform(0.9, 1.1)
    k = 2 * math.pi / lam
    w = math.sqrt(9.81 * k + 7.28e-5 * k ** 3)                       # gravity and capillary waves
    short = lam < LOOK['gust_below']           # these only where the gusts are
    steep = LOOK['wave_steep_short'] if short else LOOK['wave_steep_long']
    amp = steep / k
    spread = math.radians(15 if lam > 1.0 else 35 if lam > 0.2 else 60)
    a_i = rng.uniform(-spread, spread)
    d = Vector((wind.x * math.cos(a_i) - wind.y * math.sin(a_i), wind.x * math.sin(a_i) + wind.y * math.cos(a_i)))
    phase = X.m('MULTIPLY_ADD', T, -w, rng.uniform(0, 2 * math.pi))
    th = X.m('MULTIPLY_ADD', px, d.x * k, X.m('MULTIPLY_ADD', py, d.y * k, phase))
    wave = X.m('COSINE', th)
    if short:     # Stokes: sharper crests, flatter troughs
        wave = X.m('MULTIPLY_ADD', X.m('COSINE', X.mul(th, 2.0)), 0.5 * steep, wave)
    wave = X.mul(wave, amp)
    d0 = 6.0 * math.sqrt(lam)                                        # beyond this, the wave is too small for a pixel
    wave = X.mul(wave, X.smoothstep(2 * d0, d0, vdist))
    if short:
        short_sum = wave if short_sum is None else X.add(short_sum, wave)
    else:
        long_sum = wave if long_sum is None else X.add(long_sum, wave)
wb = wnt.nodes.new('ShaderNodeBump')
wb.inputs['Strength'].default_value = 1.0
wb.inputs['Distance'].default_value = 1.0
# ---- the wake of the plane
wtc = wnt.nodes.new('ShaderNodeTexCoord')
wtc.object = wake_origin
wsep = wnt.nodes.new('ShaderNodeSeparateXYZ')
wnt.links.new(wtc.outputs['Object'], wsep.inputs['Vector'])
u, v = wsep.outputs['X'], wsep.outputs['Y']
au = X.m('ABSOLUTE', u)
vp = X.m('MAXIMUM', v, 0.0)                                   # distance behind the plane
start = X.smoothstep(0.0, 0.2, v)                             # begins under the tail: the reflection stays readable
fade = X.m('EXPONENT', X.mul(vp, -1.0 / LOOK['wake_length']))
alpha = math.radians(LOOK['wake_angle_deg'])
# two arms of ripples in a V, their crests parallel to the arms, widening as they age
w_arm = X.add(0.012, X.mul(vp, 0.035))
q = X.m('SUBTRACT', X.mul(au, math.cos(alpha)), X.mul(vp, math.sin(alpha)))   # 0 on the arm, < 0 inside the V
env = X.gauss(X.add(q, X.mul(w_arm, 1.2)), X.mul(w_arm, 1.6))  # several crests inside the arm
# the crests spread apart as they age, and break up here and there
spacing = X.add(1.0, X.mul(vp, 0.45))
bk = wnt.nodes.new('ShaderNodeMapping'); bk.inputs['Scale'].default_value = (9.0, 3.0, 1.0)
wnt.links.new(wtc.outputs['Object'], bk.inputs['Vector'])
bn = wnt.nodes.new('ShaderNodeTexNoise'); bn.inputs['Scale'].default_value = 1.0; bn.inputs['Detail'].default_value = 2.0
wnt.links.new(bk.outputs['Vector'], bn.inputs['Vector'])
broken = X.smoothstep(0.32, 0.62, bn.outputs['Fac'])
arm = X.mul(X.m('SINE', X.m('DIVIDE', X.mul(q, LOOK['wake_arm_k']), spacing)), env, start, fade, broken, LOOK['wake_arm_amp'])
# the trail of disturbed water pushed by the air under the plane: streaky chop along the path
w_trail = X.add(0.03, X.mul(vp, 0.16))
trail_mask = X.mul(X.gauss(u, w_trail), start, X.m('EXPONENT', X.mul(vp, -1.0 / 1.6)))


def trail_noise(scale, amp, rate):
    mp = wnt.nodes.new('ShaderNodeMapping')
    mp.inputs['Scale'].default_value = scale
    wnt.links.new(wtc.outputs['Object'], mp.inputs['Vector'])
    nz = wnt.nodes.new('ShaderNodeTexNoise')
    nz.noise_dimensions = '4D'
    nz.inputs['Scale'].default_value = 1.0
    nz.inputs['Detail'].default_value = 3.0
    wnt.links.new(mp.outputs['Vector'], nz.inputs['Vector'])
    X.put(nz.inputs['W'], X.mul(T, rate))
    return X.mul(X.add(nz.outputs['Fac'], -0.5), amp)


chop = X.add(trail_noise((40.0, 7.0, 1.0), 1.0, 1.2), trail_noise((140.0, 25.0, 1.0), 0.35, 2.5))
trail = X.mul(chop, trail_mask, LOOK['wake_trail_amp'])
# rings spreading under the plane where the air hits the water
vr = X.mul(X.add(v, -0.16), 0.6)                               # stretched along the path: the source moves
r = X.m('SQRT', X.add(X.mul(u, u), X.mul(vr, vr)))
rings = X.mul(X.m('SINE', X.add(X.mul(r, 230.0), X.mul(T, -45.0))), X.m('EXPONENT', X.mul(r, -1 / 0.1)), LOOK['wake_ring_amp'])
wake = X.add(arm, trail, rings)
# around the plane the small ripples calm down (the air it pushes flattens them), so the mirror under it
# stays clean: the jet's reflection must read
calm_zone = X.smoothstep(LOOK['calm_radius'][0], LOOK['calm_radius'][1], X.m('SQRT', X.add(X.mul(u, u), X.mul(v, v))))
height_out = X.add(long_sum, X.mul(short_sum, gust, calm_zone))
wnt.links.new(X.add(height_out, wake), wb.inputs['Height'])
wnt.links.new(wb.outputs['Normal'], wbsdf.inputs['Normal'])
# rougher: far away (the ripples too small to draw) and in the churned trail
X.put(wbsdf.inputs['Roughness'], X.add(LOOK['water_roughness'], X.mul(X.smoothstep(1.5, 12.0, vdist), LOOK['water_rough_far']),
                                       X.mul(trail_mask, 0.12)))
if LOOK['water_volume']:
    # the surface lets light through; the colour comes from the water body under it
    wbsdf.inputs['Base Color'].default_value = (1, 1, 1, 1)
    wbsdf.inputs['Transmission Weight'].default_value = 1.0
    froth = wnt.nodes.new('ShaderNodeBsdfDiffuse')
    froth.inputs['Color'].default_value = lin('#9fc4c8')
    mfr = wnt.nodes.new('ShaderNodeMixShader')
    X.put(mfr.inputs['Fac'], X.mul(trail_mask, LOOK['wake_pale'] * 0.25))
    wnt.links.new(wbsdf.outputs['BSDF'], mfr.inputs[1]); wnt.links.new(froth.outputs['BSDF'], mfr.inputs[2])
    # the sun reaches into the water (no caustics: shadow rays pass the surface)
    lp = wnt.nodes.new('ShaderNodeLightPath')
    tr = wnt.nodes.new('ShaderNodeBsdfTransparent')
    msh = wnt.nodes.new('ShaderNodeMixShader')
    wnt.links.new(lp.outputs['Is Shadow Ray'], msh.inputs['Fac'])
    wnt.links.new(mfr.outputs['Shader'], msh.inputs[1]); wnt.links.new(tr.outputs['BSDF'], msh.inputs[2])
    wnt.links.new(msh.outputs['Shader'], wout.inputs['Surface'])
    wvol = wnt.nodes.new('ShaderNodeVolumePrincipled')
    wvol.inputs['Color'].default_value = lin(LOOK['water_scatter_color'])
    wvol.inputs['Density'].default_value = LOOK['water_density']
    wvol.inputs['Anisotropy'].default_value = 0.5
    wvol.inputs['Absorption Color'].default_value = lin(LOOK['water_absorb_color'])
    wnt.links.new(wvol.outputs['Volume'], wout.inputs['Volume'])
else:
    # the churned water is a little paler (tiny bubbles)
    pale = wnt.nodes.new('ShaderNodeMix')
    pale.data_type = 'RGBA'
    pale.inputs['A'].default_value = lin(LOOK['water_color'])
    pale.inputs['B'].default_value = lin('#2f6c78')
    X.put(pale.inputs['Factor'], X.mul(trail_mask, LOOK['wake_pale']))
    wnt.links.new(pale.outputs['Result'], wbsdf.inputs['Base Color'])
water.data.materials.append(wmat)

# ------------------------------------------------------------------ the sun's direction
def sun_direction():
    """The sun, placed relative to where the camera looks at t 4.5 s (frame 136)."""
    p, _ = plane_pose(4.5)
    m = camera_matrix(4.5, p)
    fwd = -Vector((m[0][2], m[1][2], m[2][2]))
    fh = Vector((fwd.x, fwd.y, 0)).normalized()
    right = Vector((fh.y, -fh.x, 0))
    az, el = math.radians(LOOK['sun_az_cam']), math.radians(LOOK['sun_el'])
    h = fh * math.cos(az) + right * math.sin(az)
    return Vector((h.x * math.cos(el), h.y * math.cos(el), math.sin(el))).normalized()


sun_b = sun_direction()
SHIFT_X = -LOOK['title_shift'] * RES[0] / RES[1] if FRAMING == 'title' else 0.0


def in_frame(dirv, t):
    """Where a direction appears in the frame at time t (0..1 from the left and from the top)."""
    p, _ = plane_pose(t)
    rot = camera_matrix(t, p).to_3x3()
    loc = rot.transposed() @ dirv
    if loc.z >= 0:
        return None
    th = math.tan(math.radians(FOV) / 2)
    tx, ty = loc.x / -loc.z, loc.y / -loc.z
    return (tx - SHIFT_X * 2 * th) / (2 * th * RES[0] / RES[1]) + 0.5, 0.5 - (ty - LOOK['shift_y'] * 2 * th) / (2 * th)


for f in (1, 46, 136, 226, 271):
    pos = in_frame(sun_b, (f - 1) / FPS)
    print(f'[shot1] sun at frame {f}:', 'behind the camera' if pos is None else f'x {pos[0]:.2f}, y {pos[1]:.2f}')

# ------------------------------------------------------------------ mist: nested layers of homogeneous fog over the sea
def volume_material(name, color, density, anisotropy):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.remove(next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'))
    vol = nt.nodes.new('ShaderNodeVolumePrincipled')
    vol.inputs['Color'].default_value = lin(color)
    vol.inputs['Density'].default_value = density
    vol.inputs['Anisotropy'].default_value = anisotropy
    vol.inputs['Absorption Color'].default_value = (1, 1, 1, 1)   # mist scatters, it hardly absorbs
    nt.links.new(vol.outputs['Volume'], next(n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL').inputs['Volume'])
    return mat, vol


# each layer starts under the water and stops at its own height: denser near the water.
# Banks: the density varies in wide patches (tens of metres) drifting slowly, thicker here, thinner there,
# so the horizon is layered instead of a flat grey.
mist_objects = []
for i, (top, density) in enumerate(LOOK['fog_layers']):
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, (top - 0.5) / 2))
    fog = bpy.context.active_object
    fog.name = f'Mist{i}'
    size = 3000 - 10 * i
    fog.scale = (size, size, top + 0.5)
    fmat, fvol = volume_material(f'Mist{i}', LOOK['fog_color'], density, LOOK['fog_anisotropy'])
    amt, sxy, sz = LOOK['fog_banks']
    if amt > 0:
        fnt = fmat.node_tree
        F = Expr(fnt)
        fgeo = fnt.nodes.new('ShaderNodeNewGeometry')
        fmap = fnt.nodes.new('ShaderNodeMapping')
        fmap.inputs['Scale'].default_value = (1 / sxy, 1 / (sxy * 0.6), 1 / sz)
        fmap.inputs['Location'].default_value = (17.3 * i, -5.1 * i, 0.0)
        fnt.links.new(fgeo.outputs['Position'], fmap.inputs['Vector'])
        fnz = fnt.nodes.new('ShaderNodeTexNoise')
        fnz.noise_dimensions = '4D'
        fnz.inputs['Scale'].default_value = 1.0; fnz.inputs['Detail'].default_value = 3.0; fnz.inputs['Roughness'].default_value = 0.55
        fnt.links.new(fmap.outputs['Vector'], fnz.inputs['Vector'])
        F.put(fnz.inputs['W'], F.mul(F.time(), 0.02))
        banks = F.smoothstep(0.3, 0.7, fnz.outputs['Fac'])
        F.put(fvol.inputs['Density'], F.mul(F.add(1.0 - amt, F.mul(banks, 2 * amt)), density))
        fmat.cycles.volume_step_rate = LOOK['fog_step'] / (0.1 * (2 * size + top + 0.5) / 3)
    fog.data.materials.append(fmat)
    # the mist does not dim the sun: each light is dosed by hand, and the render is much faster
    fog.visible_shadow = LOOK['fog_shadows']
    mist_objects.append(fog)

# ------------------------------------------------------------------ sky: gradient, warm horizon toward the sun, clouds, the sun itself
world = bpy.data.worlds.new('Sky')
scene.world = world
world.use_nodes = True
gnt = world.node_tree
G = Expr(gnt)
bg = next(n for n in gnt.nodes if n.type == 'BACKGROUND')
bg.inputs['Strength'].default_value = LOOK['sky_strength']
tc = gnt.nodes.new('ShaderNodeTexCoord')
nrm = gnt.nodes.new('ShaderNodeVectorMath'); nrm.operation = 'NORMALIZE'
gnt.links.new(tc.outputs['Generated'], nrm.inputs[0])
d = nrm.outputs['Vector']
sx = gnt.nodes.new('ShaderNodeSeparateXYZ'); gnt.links.new(d, sx.inputs['Vector'])
dz = sx.outputs['Z']


def mix_rgb(a, b, fac):
    n = gnt.nodes.new('ShaderNodeMix'); n.data_type = 'RGBA'; n.clamp_factor = True
    for sock, v in ((n.inputs['A'], a), (n.inputs['B'], b)):
        if isinstance(v, str):
            sock.default_value = lin(v)
        else:
            gnt.links.new(v, sock)
    G.put(n.inputs['Factor'], fac)
    return n.outputs['Result']


# 1. the gradient from the horizon to the zenith
ramp = gnt.nodes.new('ShaderNodeValToRGB')
els = ramp.color_ramp.elements
while len(els) < len(LOOK['sky_stops']):
    els.new(0.5)
for e, (pos, col) in zip(els, LOOK['sky_stops']):
    e.position = (pos + 1) / 2
    e.color = lin(col)
gnt.links.new(G.m('MULTIPLY_ADD', G.m('ARCSINE', dz), 1 / math.pi, 0.5), ramp.inputs['Fac'])
# 2. warm light low on the horizon, on the sun's side
sd = gnt.nodes.new('ShaderNodeVectorMath'); sd.operation = 'DOT_PRODUCT'
gnt.links.new(d, sd.inputs[0]); sd.inputs[1].default_value = sun_b
sdot = sd.outputs['Value']
toward = G.m('POWER', G.m('MULTIPLY_ADD', sdot, 0.5, 0.5), LOOK['warm_spread'])
low = G.m('SUBTRACT', 1.0, G.smoothstep(0.0, LOOK['warm_height'], dz))
sky = mix_rgb(ramp.outputs['Color'], LOOK['warm_color'], G.mul(toward, low, LOOK['warm_amount']))
# 3. clouds above the mist, on a ceiling (so they flatten into bands toward the horizon), lit on the sun's side
zc = G.m('MAXIMUM', dz, 0.02)
cxyz = gnt.nodes.new('ShaderNodeCombineXYZ')
G.put(cxyz.inputs['X'], G.m('DIVIDE', sx.outputs['X'], zc))
G.put(cxyz.inputs['Y'], G.m('DIVIDE', sx.outputs['Y'], zc))
cmap = gnt.nodes.new('ShaderNodeMapping')
cmap.inputs['Scale'].default_value = (LOOK['cloud_scale'], LOOK['cloud_scale'], 1.0)
cmap.inputs['Location'].default_value = (3.7, -1.3, 0.0)
gnt.links.new(cxyz.outputs['Vector'], cmap.inputs['Vector'])
cn = gnt.nodes.new('ShaderNodeTexNoise')
cn.inputs['Scale'].default_value = 1.0; cn.inputs['Detail'].default_value = 8.0; cn.inputs['Roughness'].default_value = 0.62
gnt.links.new(cmap.outputs['Vector'], cn.inputs['Vector'])
cover = G.smoothstep(LOOK['cloud_cover'][0], LOOK['cloud_cover'][1], cn.outputs['Fac'])
lit = G.m('MINIMUM', G.mul(G.m('POWER', G.m('MAXIMUM', sdot, 0.0), 3.0), 1.5), 1.0)
cloud_col = mix_rgb(LOOK['cloud_dark'], LOOK['cloud_lit'], lit)
sky = mix_rgb(sky, cloud_col, G.mul(cover, G.smoothstep(0.0, 0.05, dz), LOOK['clouds']))
# 4. the sun: a wide glow, a tight halo and the disc
sp = G.m('MAXIMUM', sdot, 0.0)
rd = math.radians(LOOK['disc_deg'])
sunlight = G.add(G.mul(G.m('POWER', sp, 8.0), LOOK['glow_wide']), G.mul(G.m('POWER', sp, 90.0), LOOK['glow_tight']),
                 G.mul(G.smoothstep(math.cos(rd * 1.6), math.cos(rd), sdot), LOOK['disc']))
sc = gnt.nodes.new('ShaderNodeVectorMath'); sc.operation = 'SCALE'
sc.inputs[0].default_value = lin(LOOK['sun_color'])[:3]
G.put(sc.inputs['Scale'], sunlight)
tot = gnt.nodes.new('ShaderNodeVectorMath'); tot.operation = 'ADD'
gnt.links.new(sky, tot.inputs[0]); gnt.links.new(sc.outputs['Vector'], tot.inputs[1])
gnt.links.new(tot.outputs['Vector'], bg.inputs['Color'])

# ------------------------------------------------------------------ the sun lamps


def sun_lamp(name, strength, angle_deg):
    data = bpy.data.lights.new(name, 'SUN')
    data.energy = strength
    data.angle = math.radians(angle_deg)
    data.color = lin(LOOK['sun_color'])[:3]
    ob = bpy.data.objects.new(name, data)
    scene.collection.objects.link(ob)
    ob.rotation_mode = 'QUATERNION'
    ob.rotation_quaternion = (-sun_b).to_track_quat('-Z', 'Y')
    return ob


def link_set(name, objects, state):
    coll = bpy.data.collections.new(name)
    for o in objects:
        coll.objects.link(o)
    for co in coll.collection_objects:
        co.light_linking.link_state = state
    return coll


# Three suns from the same direction, so each part can be dosed on its own, as on a set:
# the key lights the paper (and the jet's gloss), not the water: the paper's shadow on the water would
# read as a second reflection (on real water, a shadow hardly shows), and not the mist
sun = sun_lamp('Sun', LOOK['sun_strength'], LOOK['sun_angle_deg'])
sun.light_linking.receiver_collection = link_set('SunReceivers', [water] + mist_objects, 'EXCLUDE')
# the glow of the sun in the mist
mist_sun = sun_lamp('SunInMist', LOOK['sun_strength'] * LOOK['mist_glow'], LOOK['sun_angle_deg'])
mist_sun.light_linking.receiver_collection = link_set('MistReceivers', mist_objects, 'INCLUDE')
# a second sun, the same, lights only the water, for the glints on the ripples; the paper casts no shadow from it
if LOOK['glint'] > 0:
    glint = sun_lamp('SunGlints', LOOK['sun_strength'] * LOOK['glint'], LOOK['glint_angle_deg'])
    glint.light_linking.receiver_collection = link_set('GlintReceivers', [water], 'INCLUDE')
    glint.light_linking.blocker_collection = link_set('GlintBlockers', paper_meshes, 'EXCLUDE')

# ------------------------------------------------------------------ camera
cam_data = bpy.data.cameras.new('Camera')
cam_data.sensor_fit = 'VERTICAL'
cam_data.sensor_height = 24.0
cam_data.lens = 12.0 / math.tan(math.radians(FOV) / 2)
cam_data.clip_start, cam_data.clip_end = 0.02, 6000
# leaves the left of the frame to the title (with a vertical sensor fit, Blender's shift is in frame heights)
cam_data.shift_x = SHIFT_X
cam_data.shift_y = LOOK['shift_y']      # > 0 shows more sky (in frame heights)
cam_data.dof.use_dof = True
cam_data.dof.focus_object = paper_rig
cam_data.dof.aperture_fstop = LOOK['fstop']
cam = bpy.data.objects.new('Camera', cam_data)
scene.collection.objects.link(cam)
scene.camera = cam
cam.rotation_mode = 'QUATERNION'

# ------------------------------------------------------------------ sea smoke: thin wisps of mist hugging the water, around the camera
if LOOK['smoke'] > 0:
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, LOOK['smoke_top'] / 2 - 0.02))
    smoke = bpy.context.active_object
    smoke.name = 'SeaSmoke'
    smoke.scale = (12.0, 12.0, LOOK['smoke_top'] + 0.04)
    follow = smoke.constraints.new('COPY_LOCATION')
    follow.target = cam
    follow.use_z = False
    smat, svol = volume_material('SeaSmoke', '#ffffff', 0.0, LOOK['smoke_aniso'])
    snt2 = smat.node_tree
    S = Expr(snt2)
    sgeo = snt2.nodes.new('ShaderNodeNewGeometry')
    smap = snt2.nodes.new('ShaderNodeMapping')
    smap.inputs['Scale'].default_value = LOOK['smoke_scale']
    snt2.links.new(sgeo.outputs['Position'], smap.inputs['Vector'])
    for i in (0, 1):   # the wisps drift with the breeze
        fc = smap.inputs['Location'].driver_add('default_value', i)
        fc.driver.type = 'SCRIPTED'
        fc.driver.expression = f"{-LOOK['smoke_wind'][i] * LOOK['smoke_scale'][i]:.4f} * (frame - 1) / {FPS}"
    snz = snt2.nodes.new('ShaderNodeTexNoise')
    snz.noise_dimensions = '4D'
    snz.inputs['Scale'].default_value = 1.0; snz.inputs['Detail'].default_value = 3.0; snz.inputs['Roughness'].default_value = 0.55
    snt2.links.new(smap.outputs['Vector'], snz.inputs['Vector'])
    S.put(snz.inputs['W'], S.mul(S.time(), 0.15))   # and slowly change shape
    wisps = S.smoothstep(LOOK['smoke_cover'][0], LOOK['smoke_cover'][1], snz.outputs['Fac'])
    ssep = snt2.nodes.new('ShaderNodeSeparateXYZ'); snt2.links.new(sgeo.outputs['Position'], ssep.inputs['Vector'])
    hfall = S.m('EXPONENT', S.mul(S.m('MAXIMUM', ssep.outputs['Z'], 0.0), -1.0 / LOOK['smoke_falloff']))
    otc = snt2.nodes.new('ShaderNodeTexCoord')
    osep = snt2.nodes.new('ShaderNodeSeparateXYZ'); snt2.links.new(otc.outputs['Generated'], osep.inputs['Vector'])
    # fade out toward the sides of the box (generated coordinates run 0..1)
    edge = S.mul(S.smoothstep(0.0, 0.2, osep.outputs['X']), S.smoothstep(1.0, 0.8, osep.outputs['X']),
                 S.smoothstep(0.0, 0.2, osep.outputs['Y']), S.smoothstep(1.0, 0.8, osep.outputs['Y']))
    S.put(svol.inputs['Density'], S.mul(wisps, hfall, edge, LOOK['smoke']))
    smat.cycles.volume_step_rate = 0.025 / (0.1 * (12.0 + 12.0 + LOOK['smoke_top']) / 3)   # steps of about 2.5 cm
    smoke.data.materials.append(smat)
    smoke.visible_shadow = False      # cheaper, and wisps this thin barely shade anything

# ------------------------------------------------------------------ the spray: a fine mist lifted behind the plane
# The air pushed down by the wings hits the water just behind the plane and lifts a fine spray, mostly
# from under the wingtips (where the tip vortices touch the water). Two parts:
# - a veil of mist (a volume) drawn in the wake's frame: it starts behind the tail, widens, rises a few
#   centimetres and thins out within a metre or two; its billows are fixed in the world (the mist stays
#   where it was lifted while the plane flies on) and drift slowly with the breeze;
# - droplets (a point cloud from geometry nodes), each lifted at its own moment under the plane, slowed by
#   the air, falling back: computed from the time alone, so any frame renders on its own, motion blur included.
print(f'[shot1] paper span {PAPER_SPAN:.3f} m, middle {tuple(round(c, 3) for c in PAPER_MID)}')
spray_objects = []
semi = PAPER_SPAN / 2
if LOOK['spray'] > 0:
    # a hull that hugs the mist (in the wake's frame), so the rays march through little empty space
    import bmesh

    def plume_half_width(v):
        return semi * 0.8 + 0.06 * v + 2.6 * (0.018 + LOOK['spray_width'] * v)

    def plume_height(v):
        return 0.012 + 3.5 * (0.007 + LOOK['spray_rise'] * math.sqrt(max(v, 0.0)))

    V0, V1 = 0.04, min(3.0, 0.1 + 2.6 * LOOK['spray_length'])
    hm = bpy.data.meshes.new('Spray')
    bm = bmesh.new()
    rings = []
    for i in range(25):
        v = V0 + (V1 - V0) * (i / 24) ** 1.6                 # closer rings near the plane, where it changes fast
        w, h = plume_half_width(v), plume_height(v)
        rings.append([bm.verts.new((x, v, z)) for x, z in ((-w, 0.0015), (w, 0.0015), (w, h), (-w, h))])
    for a, b in zip(rings, rings[1:]):
        for k in range(4):
            bm.faces.new((a[k], a[(k + 1) % 4], b[(k + 1) % 4], b[k]))
    bm.faces.new(rings[0][::-1])
    bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(hm)
    bm.free()
    plume = bpy.data.objects.new('Spray', hm)
    scene.collection.objects.link(plume)
    plume.parent = wake_origin
    dims = (2 * plume_half_width(V1), V1 - V0, plume_height(V1))
    print(f'[shot1] spray hull {dims[0]:.2f} x {dims[1]:.2f} x {dims[2]:.2f} m')
    pmat, pvol = volume_material('Spray', LOOK['spray_color'], 0.0, LOOK['spray_aniso'])
    pnt = pmat.node_tree
    P = Expr(pnt)
    ptc = pnt.nodes.new('ShaderNodeTexCoord')
    ptc.object = wake_origin
    psp = pnt.nodes.new('ShaderNodeSeparateXYZ')
    pnt.links.new(ptc.outputs['Object'], psp.inputs['Vector'])
    su, sv, sz = psp.outputs['X'], psp.outputs['Y'], psp.outputs['Z']
    svp = P.m('MAXIMUM', sv, 0.0)
    # across: two lobes under the wingtips, drifting apart and merging as they widen
    centre = P.add(semi * 0.8, P.mul(svp, 0.06))
    wid = P.add(0.018, P.mul(svp, LOOK['spray_width']))
    lobes = P.gauss(P.m('SUBTRACT', P.m('ABSOLUTE', su), centre), wid)
    # up: it rises with age (sqrt: fast at first, then it hangs)
    hz = P.add(0.007, P.mul(P.m('SQRT', svp), LOOK['spray_rise']))
    up = P.m('EXPONENT', P.mul(P.m('DIVIDE', P.m('MAXIMUM', sz, 0.0), hz), -1.0))
    # along: lifted behind the tail, thinning out
    # (the fresh spray just behind the tail is the densest, then it spreads into a thin veil)
    along = P.mul(P.smoothstep(0.06, 0.22, sv), P.add(P.m('EXPONENT', P.mul(svp, -1.0 / LOOK['spray_length'])),
                                                      P.mul(P.m('EXPONENT', P.mul(svp, -1.0 / 0.25)), LOOK['spray_fresh'])))
    # billows fixed in the world, drifting with the breeze and rising a little, slowly changing shape
    pgeo = pnt.nodes.new('ShaderNodeNewGeometry')

    def billows(size, detail, rate, lo, hi, seed):
        mp = pnt.nodes.new('ShaderNodeMapping')
        mp.inputs['Scale'].default_value = (1 / size, 1 / size, 1 / (size * 0.7))
        drift = (wind.x * 0.12, wind.y * 0.12, 0.02)
        for i, c in enumerate(drift):
            fc = mp.inputs['Location'].driver_add('default_value', i)
            fc.driver.type = 'SCRIPTED'
            fc.driver.expression = f"{seed * (i + 1) * 3.1:.3f} + {-c / (size * (0.7 if i == 2 else 1.0)):.5f} * (frame - 1) / {FPS}"
        pnt.links.new(pgeo.outputs['Position'], mp.inputs['Vector'])
        nz = pnt.nodes.new('ShaderNodeTexNoise')
        nz.noise_dimensions = '4D'
        nz.inputs['Scale'].default_value = 1.0
        nz.inputs['Detail'].default_value = detail
        nz.inputs['Roughness'].default_value = 0.6
        pnt.links.new(mp.outputs['Vector'], nz.inputs['Vector'])
        P.put(nz.inputs['W'], P.mul(P.time(), rate))
        return P.smoothstep(lo, hi, nz.outputs['Fac'])

    fine = billows(LOOK['spray_blob'], 6.0, 0.8, 0.36, 0.72, 1.0)
    puffs = billows(LOOK['spray_blob'] * 6, 2.0, 0.3, 0.3, 0.7, 2.0)
    dens = P.mul(lobes, up, along, fine, P.add(0.35, P.mul(puffs, 0.65)), LOOK['spray_density'] * LOOK['spray'])
    P.put(pvol.inputs['Density'], dens)
    # the low sun on the spray. Inside the mist, Cycles lights every volume as the mist (its light linking
    # follows the mist), so the key sun never reaches the spray: its single scattering is added here as an
    # emission, density x phase (Henyey-Greenstein, droplets throw light forward) x the sun's strength.
    # Seen against the sun it glows; seen with the sun behind, it hardly shows, as real spray.
    cdot = pnt.nodes.new('ShaderNodeVectorMath')
    cdot.operation = 'DOT_PRODUCT'
    pnt.links.new(pgeo.outputs['Incoming'], cdot.inputs[0])
    cdot.inputs[1].default_value = -sun_b
    g = LOOK['spray_glow_aniso']
    hg = P.m('DIVIDE', (1 - g * g) / (4 * math.pi), P.m('POWER', P.m('MULTIPLY_ADD', cdot.outputs['Value'], -2 * g, 1 + g * g), 1.5))
    P.put(pvol.inputs['Emission Strength'], P.mul(dens, hg, LOOK['sun_strength'] * LOOK['spray_sun']))
    pvol.inputs['Emission Color'].default_value = lin(LOOK['sun_color'])
    pmat.cycles.volume_step_rate = LOOK['spray_step'] / (0.1 * sum(dims) / 3)
    plume.data.materials.append(pmat)
    plume.visible_shadow = LOOK['spray_shadows']
    spray_objects.append(plume)

if LOOK['drops'] > 0:
    N = int(LOOK['drops'])
    T0, SPAN = -1.5, DURATION + 2.0                 # droplets lifted from before the shot to after it
    dme = bpy.data.meshes.new('Drops')
    drops = bpy.data.objects.new('Drops', dme)
    scene.collection.objects.link(drops)
    ng = bpy.data.node_groups.new('Drops', 'GeometryNodeTree')
    ng.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
    ng.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    ng.nodes.new('NodeGroupInput')
    gout = ng.nodes.new('NodeGroupOutput')
    D = Expr(ng)
    idx = ng.nodes.new('GeometryNodeInputIndex').outputs[0]

    def rnd(seed):
        n = ng.nodes.new('FunctionNodeRandomValue')
        n.data_type = 'FLOAT'
        ng.links.new(idx, n.inputs['ID'])
        n.inputs['Seed'].default_value = seed
        return next(o for o in n.outputs if o.type == 'VALUE')

    def vec(x, y, z):
        n = ng.nodes.new('ShaderNodeCombineXYZ')
        for sock, v in zip(n.inputs, (x, y, z)):
            D.put(sock, v)
        return n.outputs[0]

    r = [rnd(s) for s in range(8)]
    stime = ng.nodes.new('GeometryNodeInputSceneTime')
    t_now = D.mul(D.add(stime.outputs['Frame'], -1.0), 1.0 / FPS)   # follows subframes: motion blur is right
    tb = D.add(T0, D.mul(D.add(idx, r[0]), SPAN / N))                # when this droplet is lifted
    a_raw = D.m('SUBTRACT', t_now, tb)
    age = D.m('MINIMUM', D.m('MAXIMUM', a_raw, 0.0), 1.5)
    side = D.m('SIGN', D.add(r[1], -0.5))
    # where: on the water under a wingtip, a little behind the wing, at the moment it is lifted
    # (the flight path in Blender axes: x = 0.06 sin(0.55 t), y = -speed t)
    bx = D.add(D.mul(D.m('SINE', D.mul(tb, 0.55)), 0.06), PAPER_MID.x,
               D.mul(side, semi, D.add(0.45, D.mul(r[2], 0.6))))
    by = D.add(D.mul(tb, -LOOK['speed']), PAPER_MID.y, D.mul(PAPER_LEN, D.add(0.2, D.mul(r[3], 0.7))))
    # how: up, outward and dragged forward by the air; small droplets are slowed fast (tau) and stay small
    vz0 = D.mul(D.add(0.15, D.mul(r[4], r[4], 0.85)), LOOK['drop_up'])
    vx0 = D.mul(side, D.add(0.05, D.mul(r[5], r[5], 0.45)))
    vy0 = D.mul(D.add(0.15, D.mul(r[6], 0.7)), -1.0)
    tau = D.add(0.03, D.mul(r[7], r[7], 0.25))
    vt = (wind.x * 0.12, wind.y * 0.12, D.mul(tau, -9.81))        # where the air and gravity take it
    ease = D.mul(tau, D.m('SUBTRACT', 1.0, D.m('EXPONENT', D.m('DIVIDE', D.mul(age, -1.0), tau))))
    px_ = D.add(bx, D.mul(age, vt[0]), D.mul(ease, D.add(vx0, -vt[0])))
    py_ = D.add(by, D.mul(age, vt[1]), D.mul(ease, D.add(vy0, -vt[1])))
    pz_ = D.add(D.mul(age, vt[2]), D.mul(ease, D.m('SUBTRACT', vz0, vt[2])))
    # size: shown only once lifted and while above the water, fading as it ages
    alive = D.mul(D.smoothstep(0.0, 0.012, a_raw), D.smoothstep(0.0, 0.003, pz_), D.m('EXPONENT', D.mul(age, -1.2)))
    radius = D.mul(D.add(0.00006, D.mul(r[7], 0.00028)), alive, LOOK['drop_size'])
    pts = ng.nodes.new('GeometryNodePoints')
    pts.inputs['Count'].default_value = N
    ng.links.new(vec(px_, py_, pz_), pts.inputs['Position'])
    D.put(pts.inputs['Radius'], radius)
    dmat, dbsdf = principled('Droplet', **{'Base Color': (1, 1, 1, 1), 'Transmission Weight': 1.0, 'IOR': 1.333,
                                           'Roughness': LOOK['drop_rough']})
    # a droplet throws the sunlight forward: it sparkles when seen against the sun (smaller than a pixel,
    # its refraction alone would average out to nothing)
    dnt = dmat.node_tree
    DX = Expr(dnt)
    dgeo = dnt.nodes.new('ShaderNodeNewGeometry')
    ddot = dnt.nodes.new('ShaderNodeVectorMath')
    ddot.operation = 'DOT_PRODUCT'
    dnt.links.new(dgeo.outputs['Incoming'], ddot.inputs[0])
    ddot.inputs[1].default_value = -sun_b
    gd = 0.75
    dhg = DX.m('DIVIDE', (1 - gd * gd) / (4 * math.pi), DX.m('POWER', DX.m('MULTIPLY_ADD', ddot.outputs['Value'], -2 * gd, 1 + gd * gd), 1.5))
    dbsdf.inputs['Emission Color'].default_value = lin(LOOK['sun_color'])
    DX.put(dbsdf.inputs['Emission Strength'], DX.mul(dhg, LOOK['sun_strength'] * LOOK['drop_glow']))
    smat_node = ng.nodes.new('GeometryNodeSetMaterial')
    smat_node.inputs['Material'].default_value = dmat
    ng.links.new(pts.outputs['Points'], smat_node.inputs['Geometry'])
    ng.links.new(smat_node.outputs['Geometry'], gout.inputs[0])
    mod = drops.modifiers.new('Drops', 'NODES')
    mod.node_group = ng
    drops.visible_shadow = False
    spray_objects.append(drops)

# ------------------------------------------------------------------ fill: a soft light on the paper only, from the camera side (a bounce board)
if LOOK['fill_power'] > 0:
    fdata = bpy.data.lights.new('Fill', 'AREA')
    fdata.energy = LOOK['fill_power']
    fdata.size = 1.2
    fdata.color = lin(LOOK['fill_color'])[:3]
    fill = bpy.data.objects.new('Fill', fdata)
    scene.collection.objects.link(fill)
    fill.parent = cam
    fill.location = (-0.4, 0.5, 0.3)      # camera space: left, above, a little behind
    aim = fill.constraints.new('TRACK_TO')
    aim.target = paper_rig
    aim.track_axis = 'TRACK_NEGATIVE_Z'
    aim.up_axis = 'UP_Y'
    fill.visible_camera = fill.visible_glossy = False
    fill.light_linking.receiver_collection = link_set('FillReceivers', paper_meshes, 'INCLUDE')

# ------------------------------------------------------------------ keyframes: the whole 9 s flight
for f in range(scene.frame_start, scene.frame_end + 2):
    t = (f - 1) / FPS
    p, r = plane_pose(t)
    m_plane = C @ (Matrix.Translation(p) @ r) @ C_INV
    m_jet = C @ (Matrix.Translation(p) @ r @ Matrix.Scale(K, 4)) @ C_INV
    # the wake marker: on the water under the plane, heading along the path
    p2, _ = plane_pose(t + 1e-3)
    vel = (C @ Vector((*(p2 - p), 0))).to_3d()
    pb = (C @ Vector((*p, 1))).to_3d()
    m_wake = Matrix.Translation((pb.x, pb.y, 0.0)) @ Matrix.Rotation(math.atan2(vel.x, -vel.y), 4, 'Z')
    for ob, m in ((paper_rig, m_plane), (jet_rig, m_jet), (cam, camera_matrix(t, p)), (wake_origin, m_wake)):
        loc, rot, sca = m.decompose()
        ob.location, ob.rotation_quaternion, ob.scale = loc, rot, sca
        ob.keyframe_insert('location', frame=f)
        ob.keyframe_insert('rotation_quaternion', frame=f)
        ob.keyframe_insert('scale', frame=f)


def paper_in_frame(f):
    """The paper plane's extent in the frame at frame f (0..1 from the left and from the top)."""
    scene.frame_set(f)
    inv = cam.matrix_world.inverted()
    th = math.tan(math.radians(FOV) / 2)
    xs, ys = [], []
    for o in paper_meshes:
        for c in o.bound_box:
            l = inv @ (o.matrix_world @ Vector(c))
            tx, ty = l.x / -l.z, l.y / -l.z
            xs.append((tx - SHIFT_X * 2 * th) / (2 * th * RES[0] / RES[1]) + 0.5)
            ys.append(0.5 - (ty - LOOK['shift_y'] * 2 * th) / (2 * th))
    return min(xs), max(xs), min(ys), max(ys)


def point_in_frame(pt):
    inv = cam.matrix_world.inverted()
    th = math.tan(math.radians(FOV) / 2)
    l = inv @ pt
    tx, ty = l.x / -l.z, l.y / -l.z
    return (tx - SHIFT_X * 2 * th) / (2 * th * RES[0] / RES[1]) + 0.5, 0.5 - (ty - LOOK['shift_y'] * 2 * th) / (2 * th)


for f in (46, 136, 226):
    scene.frame_set(f)
    wm = wake_origin.matrix_world
    print(f'[shot1] trail at frame {f}:', ', '.join(
        f'{v:g} m x {point_in_frame(wm @ Vector((0, v, 0.02)))[0]:.2f} y {point_in_frame(wm @ Vector((0, v, 0.02)))[1]:.2f}'
        for v in (0.15, 0.3, 0.6, 1.0, 2.0)))
for f in (1, 46, 91, 136, 181, 226, 271):
    x0, x1, y0, y1 = paper_in_frame(f)
    print(f'[shot1] paper at frame {f}: x {x0:.2f}..{x1:.2f}, y {y0:.2f}..{y1:.2f}')
scene.frame_set(FRAME)

# ------------------------------------------------------------------ render settings
scene.render.engine = 'CYCLES'
prefs = bpy.context.preferences.addons['cycles'].preferences
try:
    prefs.compute_device_type = 'METAL'
    prefs.get_devices()
    for d in prefs.devices:
        d.use = True
    scene.cycles.device = 'GPU'
except Exception as e:  # noqa: BLE001
    print('[shot1] GPU unavailable, CPU render:', e)
cy = scene.cycles
cy.samples = SAMPLES
cy.use_adaptive_sampling = True
cy.adaptive_threshold = 0.01
cy.use_denoising = True
try:
    cy.denoiser = 'OPENIMAGEDENOISE'
    cy.denoising_use_gpu = True
except Exception:  # noqa: BLE001
    pass
cy.max_bounces = 8
cy.diffuse_bounces, cy.glossy_bounces, cy.transmission_bounces = 3, 4, 4
cy.volume_bounces = 2
cy.transparent_max_bounces = 8
cy.caustics_reflective = cy.caustics_refractive = False
cy.blur_glossy = 1.0
scene.render.use_motion_blur = True
scene.render.motion_blur_shutter = LOOK['shutter']
scene.render.resolution_x, scene.render.resolution_y = RES
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = 'PNG'
scene.render.image_settings.color_depth = '8'
vs = scene.view_settings
vs.view_transform = 'AgX'
try:
    vs.look = LOOK['look']
except TypeError:
    print('[shot1] looks available:', [i.identifier for i in vs.bl_rna.properties['look'].enum_items])
vs.exposure = LOOK['exposure']

# a gentle vignette, as a real lens gives (it also keeps the title side a little darker)
if LOOK['vignette'] > 0:
    scene.use_nodes = True
    ct = scene.node_tree
    ct.nodes.clear()
    rl = ct.nodes.new('CompositorNodeRLayers')
    comp = ct.nodes.new('CompositorNodeComposite')
    ell = ct.nodes.new('CompositorNodeEllipseMask')
    ell.inputs['Size'].default_value = (1.25, 1.4)          # relative to the frame: only the corners darken
    vblur = ct.nodes.new('CompositorNodeBlur')
    vblur.filter_type = 'FAST_GAUSS'
    vblur.inputs['Size'].default_value = (0.3 * RES[0], 0.3 * RES[1])   # in pixels
    ct.links.new(ell.outputs['Mask'], vblur.inputs['Image'])
    vmap = ct.nodes.new('CompositorNodeMapRange')
    vmap.inputs['To Min'].default_value = 1.0 - LOOK['vignette']
    vmap.inputs['To Max'].default_value = 1.0
    ct.links.new(vblur.outputs['Image'], vmap.inputs['Value'])
    vmul = ct.nodes.new('CompositorNodeMixRGB')
    vmul.blend_type = 'MULTIPLY'
    vmul.inputs['Fac'].default_value = 1.0
    ct.links.new(rl.outputs['Image'], vmul.inputs[1])
    ct.links.new(vmap.outputs['Value'], vmul.inputs[2])
    ct.links.new(vmul.outputs['Image'], comp.inputs['Image'])

# --border x0,x1,y0,y1 : renders only that part of the frame (0..1 from the left and from the top), to check details
if arg('border'):
    bx0, bx1, by0, by1 = (float(v) for v in str(arg('border')).split(','))
    scene.render.use_border, scene.render.use_crop_to_border = True, True
    scene.render.border_min_x, scene.render.border_max_x = bx0, bx1
    scene.render.border_min_y, scene.render.border_max_y = 1 - by1, 1 - by0

if SAVE:
    path = os.path.join(ROOT, SAVE)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=path)
    print('[shot1] saved', path)

ANIM = arg('anim')      # e.g. --anim 1,270 : renders those frames to OUT's folder, one PNG per frame
if ANIM and not arg('norender'):
    f0, f1 = (int(v) for v in str(ANIM).split(','))
    scene.frame_start, scene.frame_end = f0, f1
    scene.render.use_persistent_data = True     # keep the scene on the GPU from one frame to the next
    os.makedirs(OUT, exist_ok=True)
    scene.render.filepath = os.path.join(OUT, 'f####')
    t0 = time.time()
    bpy.ops.render.render(animation=True)
    n = f1 - f0 + 1
    print(f'[shot1] rendered {n} frames at {RES[0]}x{RES[1]}, {SAMPLES} samples in {time.time() - t0:.0f} s '
          f'({(time.time() - t0) / n:.1f} s per frame) -> {OUT}')
elif not arg('norender'):
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    scene.render.filepath = OUT
    t0 = time.time()
    bpy.ops.render.render(write_still=True)
    print(f'[shot1] rendered frame {FRAME} at {RES[0]}x{RES[1]}, {SAMPLES} samples in {time.time() - t0:.1f} s -> {OUT}')
