"""
The film — a paper plane flying fast over the open sea at dawn, its reflection a black-gloss fighter jet,
cut as a film scene from many cameras. Built in Blender for Cycles from the flight and the shots of
tools/blender/film_data.py. Same models, light, sky, mist and water as shot 1 (tools/blender/shot1_scene.py,
kept as it was validated), in Blender axes (Z up).

Each shot has its own camera, switched by timeline markers: one render of the timeline is the edited film.
The jet is invisible to the camera and seen only in reflections; it copies the paper plane's position and
attitude, so its reflection banks and climbs with it. It is shrunk a little, smoothly, when needed so it
never dips into the water (a banked turn close to the water).

Usage (from the project root):
  Blender -b -Y --factory-startup --python tools/blender/film_scene.py -- \
      [--quality previs|final] [--res 640x360] [--samples 16] [--shot 5 | --frames 1,660 | --stills]
      [--out captures/raw/film_previs] [--save assets-src/blender/film.blend] [--norender] [--set "k=v;k2=v2"]
"""
import bpy
import json
import math
import os
import sys
import time
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import film_data as FD  # noqa: E402

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []


def arg(name, default=None):
    if f'--{name}' in argv:
        i = argv.index(f'--{name}')
        return argv[i + 1] if i + 1 < len(argv) and not argv[i + 1].startswith('--') else True
    return default


QUALITY = arg('quality', 'previs')
FPS = FD.FPS
N_FRAMES = FD.frame_of(FD.END) - 1

# ------------------------------------------------------------------ look: dawn in the mist, near-black mirror water
LOOK = {
    'paper_model': 'public/models/paper_plane_origami.glb',
    'jet_scale': 1.25, 'jet_clearance': 0.008,
    'paper_color': '#f2f0ea', 'paper_translucency': 0.28, 'paper_through': '#efe6d6',
    # the sheet's own texture: fibres and soft creases in relief, faint mottling of its colour (0: smooth)
    'paper_relief': 0.0, 'paper_mottle': 0.0,
    # light on the jet alone (its reflection): a rim from the low sun behind it, a cool edge from the sky, and the
    # sunlit water's bounce on its belly (sun lamps, W/m2; 0: none)
    'jet_rim': 0.0, 'jet_rim_az': 111.0, 'jet_rim_el': 25.0, 'jet_edge': 0.0, 'jet_edge_az': 40.0, 'jet_edge_el': 35.0,
    'jet_bounce': 0.0, 'jet_bounce_az': 137.0, 'jet_bounce_el': -19.0, 'fstop': 0.0,
    'jet_color': '#060607', 'jet_rough': 0.14,
    'water_roughness': 0.025, 'water_specular': 1.0,
    'wind_az': 160.0, 'wave_steep_long': 0.003, 'wave_steep_short': 0.018,
    'gust_scale': 6.0, 'gust_speed': 0.6, 'gust_calm': 0.04, 'gust_below': 1.2, 'calm_radius': (0.35, 1.2), 'water_rough_far': 0.04,
    'water_depth': 30.0, 'water_density': 3.0, 'water_scatter_color': '#0b1114', 'water_absorb_color': '#0b1114',
    'sun_az': 6.0, 'sun_el': 4.5, 'sun_strength': 9.0, 'sun_angle_deg': 2.5, 'sun_color': '#ffd6a6',
    'glint': 1.0, 'glint_angle_deg': 0.8,
    'sky_strength': 0.45,
    'sky_stops': [(-1.0, '#22323c'), (0.0, '#a4b6c0'), (0.03, '#92a7b5'), (0.12, '#7290a6'), (0.35, '#4f6f8c'), (1.0, '#33506e')],
    'warm_color': '#f6cf9c', 'warm_amount': 0.8, 'warm_spread': 12.0, 'warm_height': 0.22,
    'glow_wide': 0.3, 'glow_tight': 3.0, 'disc': 600.0, 'disc_deg': 0.6,
    'clouds': 0.85, 'cloud_dark': '#566b7e', 'cloud_lit': '#f3d2a8', 'cloud_scale': 0.8, 'cloud_cover': (0.45, 0.62),
    'fog_layers': [(2.0, 0.01), (14.0, 0.0035)], 'fog_color': '#dfe8ec', 'fog_anisotropy': 0.88,
    'fog_banks': (0.8, 90.0, 2.5), 'fog_step': 4.0, 'mist_glow': 0.3,
    'fill_power': 5.0, 'fill_color': '#dde7ee',
    'exposure': 0.7, 'look': 'AgX - Base Contrast', 'vignette': 0.3,
    # a cinema lens (the hero's loop): a soft bloom around the brightest light, a hint of colour fringing at the
    # frame's edges (0: none)
    'bloom': 0.0, 'bloom_threshold': 1.0, 'bloom_size': 0.6, 'dispersion': 0.0,
    'shutter': 0.5, 'streak_strength': 0.35,
    # the jet's own effects, in its reflection only (the hero's loop): the afterburner's flame and its shock
    # diamonds, the hot air shimmering behind the nozzles, the vapour trailing from the wingtips (0: none)
    'jet_fx': 0.0, 'jet_fx_parts': 'aht', 'ab_glow': 0.06, 'ab_strength': 600.0, 'ab_length': 7.0, 'haze_ior': 1.04, 'haze_bump': 0.6,
    'trail_density': 80.0, 'trail_step': 0.3, 'trail_mode': 'volume', 'trail_tau': 1.2, 'trail_ambient': 0.15, 'trail_length': 40.0, 'trail_glow': 0.6,
    'wake_gain': 1.0, 'wake_rough': 0.0,
    'jet_flutter': 0.0,      # share of the paper's flutter the jet keeps (0: rock steady, as a fighter)
    # the simulated waves are real relief: the water is diced finely where the camera sees it (pixels per facet)
    'wake_disp': True, 'dicing': 1.0, 'max_subdiv': 0, 'volume_bounces': None,
    # the spray torn off by the blown air (from the simulation): a veil of mist and droplets
    'spray': 1.0, 'spray_density': 22.0, 'spray_color': '#f1f4f5', 'spray_aniso': 0.65, 'spray_sun': 0.5,
    'spray_glow_aniso': 0.6, 'spray_air_min': 0.2, 'spray_base': 0.006, 'spray_rise': 0.035, 'spray_blob': 0.035,
    'spray_step': 0.006, 'spray_len': 3.0, 'spray_curve': 0.0,
    'drops': True, 'drop_size': 2.0, 'drop_rough': 0.25, 'drop_glow': 8.0,
    'res': '1920x1080', 'samples': 256,
}
PRESETS = {
    # fast, to judge the edit: homogeneous mist (no banks to march through), few samples, small frames
    'previs': {'res': '640x360', 'samples': 16, 'fog_banks': (0.0, 90.0, 2.5), 'dicing': 1.5, 'spray_step': 0.012},
    'final': {},
}
LOOK.update(PRESETS[QUALITY])
# a shot worked on its own carries its own settings (film_data: look=...); --set still has the last word
_named = arg('shot')
if _named is not None and not str(_named).isdigit():
    _first = str(_named).split(',')[0]          # several shots (one camera's windows): the first one's look
    LOOK.update(next(sh for sh in FD.SHOTS + getattr(FD, 'EXTRA_SHOTS', []) if sh['name'] == _first).get('look', {}))
if arg('set'):
    import ast
    for kv in str(arg('set')).split(';'):
        k, v = kv.split('=', 1)
        assert k.strip() in LOOK, k
        LOOK[k.strip()] = ast.literal_eval(v.strip())
RES = [int(v) for v in str(arg('res', LOOK['res'])).split('x')]
SAMPLES = int(arg('samples', LOOK['samples']))
SAVE = arg('save')
SHOT_ARG = arg('shot')
NAMED = SHOT_ARG is not None and not str(SHOT_ARG).isdigit()
ALL_SHOTS = FD.SHOTS + getattr(FD, 'EXTRA_SHOTS', [])
if NAMED:
    # one shot rendered on its own, or several cut by markers (a coverage camera's windows: --shot a,b,c)
    BUILD = [next(sh for sh in ALL_SHOTS if sh['name'] == n) for n in str(SHOT_ARG).split(',')]
else:
    BUILD = FD.SHOTS                                                       # the animatic's edit, cut by markers
OUT = os.path.join(ROOT, arg('out', f'captures/raw/shot_{SHOT_ARG}' if NAMED else 'captures/raw/film_previs'))
# the plane's waves, simulated for this shot by tools/blender/wake_sim.py (if there is a simulation)
WAKE_DIR = arg('wake', os.path.join('assets-src/sim', str(SHOT_ARG)) if NAMED else None)
WAKE_DIR = os.path.join(ROOT, WAKE_DIR) if WAKE_DIR else None
if WAKE_DIR and not os.path.exists(os.path.join(WAKE_DIR, 'domain.json')):
    print('[film] no wake simulation in', WAKE_DIR)
    WAKE_DIR = None
WAKE_INFO = None
if WAKE_DIR:
    with open(os.path.join(WAKE_DIR, 'domain.json')) as fh:
        WAKE_INFO = json.load(fh)
# the waves far behind the plane, simulated on a larger, coarser domain (the hero's loop: they must not vanish
# right behind it), blended with the fine domain around the plane
WAKE_FAR = arg('wake-far')
WAKE_FAR = os.path.join(ROOT, WAKE_FAR) if WAKE_FAR else None
WAKE_FAR_INFO = None
if WAKE_FAR and os.path.exists(os.path.join(WAKE_FAR, 'domain.json')):
    with open(os.path.join(WAKE_FAR, 'domain.json')) as fh:
        WAKE_FAR_INFO = json.load(fh)
# the hero's loop (FILM_FLIGHT=loop): everything comes back as it was after LOOP_T s; the camera has moved
# LOOP_DX metres along +X, so whatever is fixed in the world (waves, gusts, mist) repeats every LOOP_DX metres
LOOP_T = getattr(FD, 'LOOP_T', 0.0)
LOOP_DX = FD.SPEED * LOOP_T


def lin(hexstr):
    h = hexstr.lstrip('#')
    out = []
    for i in (0, 2, 4):
        c = int(h[i:i + 2], 16) / 255
        out.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return (*out, 1.0)


def heading_frame(psi):
    """Forward, left and up of a heading (horizontal, not banked)."""
    return Vector((math.cos(psi), math.sin(psi), 0.0)), Vector((-math.sin(psi), math.cos(psi), 0.0)), Vector((0, 0, 1))


def plane_rotation(s):
    """The paper plane's attitude. Its nose is local -Y, its right wing local -X, its top local +Z."""
    return (Matrix.Rotation(s['heading'] + math.pi / 2, 4, 'Z') @ Matrix.Rotation(-s['pitch'], 4, 'X')
            @ Matrix.Rotation(-s['bank'], 4, 'Y'))


# ------------------------------------------------------------------ scene
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.fps = FPS
scene.frame_start, scene.frame_end = 1, N_FRAMES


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


def vertices(meshes):
    import numpy as np
    out = []
    for o in meshes:
        n = len(o.data.vertices)
        co = np.empty(n * 3)
        o.data.vertices.foreach_get('co', co)
        co = co.reshape(-1, 3)
        m = np.array(o.matrix_world)
        out.append(co @ m[:3, :3].T + m[:3, 3])
    return np.concatenate(out)


# the origami plane (SH3D | KUB, CC BY 4.0), prepared by tools/blender/prepare_origami_plane.py
paper_rig, paper_meshes = import_glb(os.path.join(ROOT, LOOK['paper_model']), 'PaperPlane')
for o in paper_meshes:
    with bpy.context.temp_override(object=o, active_object=o, selected_objects=[o], selected_editable_objects=[o]):
        bpy.ops.mesh.customdata_custom_splitnormals_clear()
    o.data.shade_smooth()
    o.data.set_sharp_from_angle(angle=math.radians(30))
jet_rig, jet_meshes = import_glb(os.path.join(ROOT, 'public/models/jet.glb'), 'JetReflection')
bpy.context.view_layer.update()
lo_j, hi_j = world_bbox(jet_meshes)
for o in jet_rig.children:
    o.location -= (lo_j + hi_j) / 2
bpy.context.view_layer.update()
lo, hi = world_bbox(paper_meshes)
PAPER_LEN, PAPER_SPAN = hi.y - lo.y, hi.x - lo.x
lo_j, hi_j = world_bbox(jet_meshes)
JET_LEN = hi_j.y - lo_j.y
K0 = PAPER_LEN * LOOK['jet_scale'] / JET_LEN
V_PAPER, V_JET = vertices(paper_meshes), vertices(jet_meshes)
print(f'[film] paper {PAPER_LEN:.3f} x {PAPER_SPAN:.3f} m (keel {lo.z * 100:.1f} cm), jet length {JET_LEN:.2f} m, '
      f'reflection scale {K0:.4f}')


# ------------------------------------------------------------------ materials
def principled(name, **inputs):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    for k, v in inputs.items():
        b.inputs[k].default_value = v
    return m, b


paper_mat, paper_bsdf = principled('Paper', **{'Base Color': lin(LOOK['paper_color']), 'Roughness': 0.72})
nt = paper_mat.node_tree
out = next(n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL')
transl = nt.nodes.new('ShaderNodeBsdfTranslucent')
transl.inputs['Color'].default_value = lin(LOOK['paper_through'])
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
if LOOK['paper_relief'] > 0 or LOOK['paper_mottle'] > 0:
    pco = nt.nodes.new('ShaderNodeTexCoord')
    pmap = nt.nodes.new('ShaderNodeMapping')          # generated coordinates, in plane lengths: the grain is not stretched
    pmap.inputs['Scale'].default_value = [v / PAPER_LEN for v in (hi - lo)]
    nt.links.new(pco.outputs['Generated'], pmap.inputs['Vector'])

    def paper_noise(scale, detail):
        n = nt.nodes.new('ShaderNodeTexNoise')
        nt.links.new(pmap.outputs['Vector'], n.inputs['Vector'])
        n.inputs['Scale'].default_value, n.inputs['Detail'].default_value = scale, detail
        return n
    last = bump
    for scale, detail, dist in ((9.0, 3.0, 0.0022), (110.0, 5.0, 0.00022)):       # soft creases, then the grain
        b2 = nt.nodes.new('ShaderNodeBump')
        b2.inputs['Strength'].default_value = min(1.0, LOOK['paper_relief'])
        b2.inputs['Distance'].default_value = dist * max(1.0, LOOK['paper_relief'])
        nt.links.new(paper_noise(scale, detail).outputs['Fac'], b2.inputs['Height'])
        nt.links.new(last.outputs['Normal'], b2.inputs['Normal'])
        last = b2
    nt.links.new(last.outputs['Normal'], paper_bsdf.inputs['Normal'])
    nt.links.new(last.outputs['Normal'], transl.inputs['Normal'])
    ramp_p = nt.nodes.new('ShaderNodeMapRange')
    ramp_p.inputs['From Min'].default_value, ramp_p.inputs['From Max'].default_value = 0.3, 0.7
    ramp_p.inputs['To Min'].default_value, ramp_p.inputs['To Max'].default_value = 1.0 - LOOK['paper_mottle'], 1.0
    nt.links.new(paper_noise(60.0, 6.0).outputs['Fac'], ramp_p.inputs['Value'])
    for sock, col in ((paper_bsdf.inputs['Base Color'], LOOK['paper_color']), (transl.inputs['Color'], LOOK['paper_through'])):
        vm = nt.nodes.new('ShaderNodeVectorMath'); vm.operation = 'SCALE'
        vm.inputs[0].default_value = lin(col)[:3]
        nt.links.new(ramp_p.outputs['Result'], vm.inputs['Scale'])
        nt.links.new(vm.outputs['Vector'], sock)
for o in paper_meshes:
    o.data.materials.clear()
    o.data.materials.append(paper_mat)
    o.visible_glossy = False          # the water must not reflect the paper plane

jet_skin, _ = principled('JetBlackGloss', **{'Base Color': lin(LOOK['jet_color']), 'Roughness': LOOK['jet_rough'], 'Coat Weight': 1.0, 'Coat Roughness': 0.04})
jet_glass, _ = principled('JetCanopy', **{'Base Color': lin('#1b1712'), 'Roughness': 0.05, 'Coat Weight': 1.0, 'Coat Roughness': 0.02})
jet_dark, _ = principled('JetCockpit', **{'Base Color': lin('#101112'), 'Roughness': 0.5})
for o in jet_meshes:
    n = o.name.lower()
    m = jet_glass if 'canopy' in n else jet_dark if 'cockpit' in n else jet_skin
    o.data.materials.clear()
    o.data.materials.append(m)
    o.visible_camera = o.visible_diffuse = o.visible_shadow = o.visible_transmission = o.visible_volume_scatter = False

# speed streaks behind the engines, also only in the reflection
body = max(jet_meshes, key=lambda o: len(o.data.vertices))
verts = [body.matrix_world @ v.co for v in body.data.vertices]
core = [v for v in verts if abs(v.x) < 1.5]
rear = max(v.y for v in core)
near = [v for v in core if v.y > rear - 0.3]
nozzles = []
for side in (-1, 1):
    pts = [v for v in near if v.x * side > 0]
    if pts:
        nozzles.append(sum(pts, Vector()) / len(pts))
streak_mat = bpy.data.materials.new('Streak')
streak_mat.use_nodes = True
snt = streak_mat.node_tree
snt.nodes.clear()
so = snt.nodes.new('ShaderNodeOutputMaterial')
uv = snt.nodes.new('ShaderNodeTexCoord')
sep = snt.nodes.new('ShaderNodeSeparateXYZ')
snt.links.new(uv.outputs['UV'], sep.inputs['Vector'])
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
    for axis in ('x', 'z'):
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

    def smoothstep(self, e0, e1, x):
        n = self.nt.nodes.new('ShaderNodeMapRange')
        n.interpolation_type = 'SMOOTHSTEP'
        n.clamp = True
        self.put(n.inputs['Value'], x)
        n.inputs['From Min'].default_value, n.inputs['From Max'].default_value = e0, e1
        return n.outputs['Result']

    def time(self):
        n = self.nt.nodes.new('ShaderNodeValue')
        fc = n.outputs[0].driver_add('default_value')
        fc.driver.type = 'SCRIPTED'
        fc.driver.expression = f'(frame - 1) / {FPS}'
        return n.outputs[0]


def loop_noise(E, nt, pos, size_x, size_y, size_z, seed=0.0):
    """Coordinates for a 4D noise that repeats every LOOP_DX metres along X (the loop's travel): X goes round
    a circle (two dimensions), Y and Z are the other two (no time: the pattern stays put in the world).
    Returns (vector, w) for a 4D noise of scale 1."""
    sep = nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(pos, sep.inputs['Vector'])
    R = LOOP_DX / (2 * math.pi * size_x)
    ang = E.mul(sep.outputs['X'], 2 * math.pi / LOOP_DX)
    vec = nt.nodes.new('ShaderNodeCombineXYZ')
    E.put(vec.inputs['X'], E.m('MULTIPLY_ADD', E.m('COSINE', ang), R, 17.0 * seed))
    E.put(vec.inputs['Y'], E.m('MULTIPLY_ADD', E.m('SINE', ang), R, -9.0 * seed))
    E.put(vec.inputs['Z'], E.m('MULTIPLY_ADD', sep.outputs['Y'], 1.0 / size_y, 5.0 * seed))
    return vec.outputs['Vector'], E.m('MULTIPLY_ADD', sep.outputs['Z'], 1.0 / size_z, 3.0 * seed)


# a marker on the water under the plane, heading along its path (local +Y behind the plane)
wake_origin = bpy.data.objects.new('WakeOrigin', None)
scene.collection.objects.link(wake_origin)
wake_origin.rotation_mode = 'QUATERNION'

# ------------------------------------------------------------------ water (as shot 1; the plane's own waves will come from a simulation)
def graded(a, b, fine, far=4000.0, grow=1.4):
    """Coordinates from -far to far: steps of `fine` between a and b, growing outward beyond."""
    n = max(1, int(math.ceil((b - a) / fine)))
    mid = [a + (b - a) * i / n for i in range(n + 1)]
    lo, hi, st = [], [], fine
    x = a
    while x > -far:
        st *= grow
        x = max(-far, x - st)
        lo.append(x)
    x, st = b, fine
    while x < far:
        st *= grow
        x = min(far, x + st)
        hi.append(x)
    return lo[::-1] + mid + hi


if WAKE_INFO and LOOK['wake_disp']:
    import bmesh
    boxes = []
    for info in (WAKE_INFO, WAKE_FAR_INFO):
        if info:
            lx, ly = info['size']
            cs = list(info['frames'].values())
            boxes.append((min(c[0] for c in cs) - lx / 2 - 0.5, max(c[0] for c in cs) + lx / 2 + 0.5,
                          min(c[1] for c in cs) - ly / 2 - 0.5, max(c[1] for c in cs) + ly / 2 + 0.5))
    xs_ = graded(min(b[0] for b in boxes), max(b[1] for b in boxes), 0.2)
    ys_ = graded(min(b[2] for b in boxes), max(b[3] for b in boxes), 0.2)
    bm = bmesh.new()
    vg = [[bm.verts.new((x, y, 0.0)) for x in xs_] for y in ys_]
    for j in range(len(ys_) - 1):
        for i in range(len(xs_) - 1):
            bm.faces.new((vg[j][i], vg[j][i + 1], vg[j + 1][i + 1], vg[j + 1][i]))
    # only the surface: the dark water swallows every ray within a few metres, no ray ever reaches a bottom
    # (and a bottom kilometres wide would be diced into billions of facets)
    for fc in bm.faces:
        fc.smooth = True
    me = bpy.data.meshes.new('Water')
    bm.to_mesh(me)
    bm.free()
    water = bpy.data.objects.new('Water', me)
    scene.collection.objects.link(water)
    # diced at render time, about LOOK['dicing'] pixels per facet where the camera sees it
    scene.cycles.feature_set = 'EXPERIMENTAL'
    sub = water.modifiers.new('Dice', 'SUBSURF')
    sub.subdivision_type = 'SIMPLE'
    water.cycles.use_adaptive_subdivision = True
    scene.cycles.dicing_rate = LOOK['dicing']
    # off screen, the water is diced coarser: the dicing estimate there grows with the lens (squared), so a long
    # lens would dice the water around the camera into hundreds of millions of facets (180 mm: Blender died)
    lens_max = max(sh['cam']['lens'] for sh in BUILD)
    scene.cycles.offscreen_dicing_scale = 6.0 * max(1.0, lens_max / 26.4) ** 2
    scene.cycles.max_subdivisions = LOOK['max_subdiv'] or (10 if lens_max < 60 else 8)
    print(f'[film] water: {len(me.polygons)} faces, fine (20 cm) over x {xs_[0]:.0f}..{xs_[-1]:.0f}, diced at {LOOK["dicing"]} px')
    # a dark floor, a separate (undiced) object: a ray refracted into the water ends its way through the water's
    # volume there (without it the ray would never leave the volume and the water would show the sky)
    fme = bpy.data.meshes.new('WaterFloor')
    d_ = LOOK['water_depth']
    fme.from_pydata([(-4000, -4000, -d_), (4000, -4000, -d_), (4000, 4000, -d_), (-4000, 4000, -d_)], [], [(0, 1, 2, 3)])
    floor = bpy.data.objects.new('WaterFloor', fme)
    scene.collection.objects.link(floor)
    fmat = bpy.data.materials.new('WaterFloor')
    fmat.use_nodes = True
    fb = next(n for n in fmat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    fb.inputs['Base Color'].default_value = (0, 0, 0, 1)
    fb.inputs['Specular IOR Level'].default_value = 0.0
    fme.materials.append(fmat)
else:
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, -LOOK['water_depth'] / 2))
    water = bpy.context.active_object
    water.name = 'Water'
    water.scale = (4000, 4000, LOOK['water_depth'])
wmat, wbsdf = principled('Water', **{'Base Color': (1, 1, 1, 1), 'Roughness': LOOK['water_roughness'], 'IOR': 1.333,
                                         'Specular IOR Level': LOOK['water_specular'], 'Transmission Weight': 1.0})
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
wa = math.radians(LOOK['wind_az'])
wind = Vector((math.cos(wa), math.sin(wa), 0.0))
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
if LOOP_T:
    gv, gw = loop_noise(X, wnt, geo.outputs['Position'], LOOK['gust_scale'], LOOK['gust_scale'], 1.0, 1.0)
    wnt.links.new(gv, gnz.inputs['Vector'])
    X.put(gnz.inputs['W'], gw)
else:
    wnt.links.new(gmap.outputs['Vector'], gnz.inputs['Vector'])
    X.put(gnz.inputs['W'], X.mul(T, 0.05))
gust = X.add(LOOK['gust_calm'], X.mul(X.smoothstep(0.42, 0.62, gnz.outputs['Fac']), 1.0 - LOOK['gust_calm']))
rng = __import__('random').Random(7)
long_sum, short_sum = None, None
n_trains = 18
for i in range(n_trains):
    lam = 4.0 * (0.025 / 4.0) ** (i / (n_trains - 1))
    lam *= rng.uniform(0.9, 1.1)
    k = 2 * math.pi / lam
    w = math.sqrt(9.81 * k + 7.28e-5 * k ** 3)
    short = lam < LOOK['gust_below']
    steep = LOOK['wave_steep_short'] if short else LOOK['wave_steep_long']
    spread = math.radians(15 if lam > 1.0 else 35 if lam > 0.2 else 60)
    a_i = rng.uniform(-spread, spread)
    d = Vector((wind.x * math.cos(a_i) - wind.y * math.sin(a_i), wind.x * math.sin(a_i) + wind.y * math.cos(a_i)))
    if LOOP_T:
        # seen from the camera, which moves LOOP_DX along X per loop, the train's phase turns by (k d.x U - w) T:
        # its wavelength is nudged (a few per cent at most) so that this is a whole number of turns
        def turns(kk):
            return (kk * d.x * FD.SPEED - math.sqrt(9.81 * kk + 7.28e-5 * kk ** 3)) * LOOP_T / (2 * math.pi)
        best = None
        for span in (0.06, 0.15, 0.3):
            ks = [k * (1 - span + 2 * span * j / 4000) for j in range(4001)]
            g = [turns(kk) for kk in ks]
            for j in range(4000):
                lo_, hi_ = sorted((g[j], g[j + 1]))
                for n in range(math.ceil(lo_), math.floor(hi_) + 1):
                    kk = ks[j] + (ks[j + 1] - ks[j]) * (n - g[j]) / (g[j + 1] - g[j])
                    if best is None or abs(kk - k) < abs(best - k):
                        best = kk
            if best is not None:
                break
        assert best is not None, lam
        k = best
        lam = 2 * math.pi / k
        w = math.sqrt(9.81 * k + 7.28e-5 * k ** 3)
    amp = steep / k
    phase = X.m('MULTIPLY_ADD', T, -w, rng.uniform(0, 2 * math.pi))
    th = X.m('MULTIPLY_ADD', px, d.x * k, X.m('MULTIPLY_ADD', py, d.y * k, phase))
    wave = X.m('COSINE', th)
    if short:
        wave = X.m('MULTIPLY_ADD', X.m('COSINE', X.mul(th, 2.0)), 0.5 * steep, wave)
    wave = X.mul(wave, amp)
    d0 = 6.0 * math.sqrt(lam)
    wave = X.mul(wave, X.smoothstep(2 * d0, d0, vdist))
    if short:
        short_sum = wave if short_sum is None else X.add(short_sum, wave)
    else:
        long_sum = wave if long_sum is None else X.add(long_sum, wave)
wtc = wnt.nodes.new('ShaderNodeTexCoord')
wtc.object = wake_origin
wsep = wnt.nodes.new('ShaderNodeSeparateXYZ')
wnt.links.new(wtc.outputs['Object'], wsep.inputs['Vector'])
u, v = wsep.outputs['X'], wsep.outputs['Y']
calm_zone = X.smoothstep(LOOK['calm_radius'][0], LOOK['calm_radius'][1], X.m('SQRT', X.add(X.mul(u, u), X.mul(v, v))))
if BUILD[0]['cam'].get('intro'):
    # the hero's intro: the camera is further from the plane, so the calm water reaches out to it (a gust passing there
    # would chop up the jet's reflection); it shrinks back to the loop's as the plane comes into its place
    import loop_flight
    it_ = BUILD[0]['cam']['intro']
    cz_ = calm_zone.node
    for f_ in range(FD.frame_of(BUILD[0]['t0']) - 1, FD.frame_of(BUILD[0]['t1']) + 3):
        k_ = max(0.0, loop_flight.catch_up((f_ - 1) / FPS - (it_['t_end'] - it_['dur']), it_))
        for sock_, r_, grow_ in (('From Min', LOOK['calm_radius'][0], 2.4), ('From Max', LOOK['calm_radius'][1], 2.8)):
            cz_.inputs[sock_].default_value = r_ + grow_ * k_
            cz_.inputs[sock_].keyframe_insert('default_value', frame=f_)
wb = wnt.nodes.new('ShaderNodeBump')
wb.inputs['Strength'].default_value = 1.0
wb.inputs['Distance'].default_value = 1.0
wnt.links.new(X.add(long_sum, X.mul(short_sum, gust, calm_zone)), wb.inputs['Height'])
wake_spray = None
if WAKE_DIR:
    # an empty at the middle of the simulated domain, frame by frame (held still within a frame, so the waves
    # stay put in the world while the shutter is open)
    wake_dom = bpy.data.objects.new('WakeDomain', None)
    scene.collection.objects.link(wake_dom)
    for fk, (cx, cy) in WAKE_INFO['frames'].items():
        wake_dom.location = (cx, cy, 0.0)
        wake_dom.keyframe_insert('location', frame=int(fk))
    for fc in wake_dom.animation_data.action.fcurves:
        for kp in fc.keyframe_points:
            kp.interpolation = 'CONSTANT'
    first = min(int(fk) for fk in WAKE_INFO['frames'])

    def sim_texture(prefix, vec):
        im = bpy.data.images.load(os.path.join(WAKE_DIR, f'{prefix}_{first:04d}.exr'))
        im.source = 'SEQUENCE'
        im.colorspace_settings.name = 'Non-Color'
        im.alpha_mode = 'CHANNEL_PACKED'
        tx = wnt.nodes.new('ShaderNodeTexImage')
        tx.image = im
        tx.interpolation = 'Linear'
        tx.extension = 'CLIP'
        tx.image_user.frame_start = 1
        tx.image_user.frame_offset = 0
        tx.image_user.frame_duration = 100000
        tx.image_user.use_auto_refresh = True
        wnt.links.new(vec, tx.inputs['Vector'])
        sc = wnt.nodes.new('ShaderNodeSeparateColor')
        wnt.links.new(tx.outputs['Color'], sc.inputs['Color'])
        return tx, sc
    wtc2 = wnt.nodes.new('ShaderNodeTexCoord')
    wtc2.object = wake_dom
    wmap = wnt.nodes.new('ShaderNodeMapping')
    wmap.inputs['Scale'].default_value = (1 / WAKE_INFO['size'][0], 1 / WAKE_INFO['size'][1], 1.0)
    wmap.inputs['Location'].default_value = (0.5, 0.5, 0.0)
    wnt.links.new(wtc2.outputs['Object'], wmap.inputs['Vector'])
    wtex, wsc = sim_texture('wake', wmap.outputs['Vector'])
    if WAKE_FAR_INFO:
        far_dom = bpy.data.objects.new('WakeDomainFar', None)
        scene.collection.objects.link(far_dom)
        for fk, (cx, cy) in WAKE_FAR_INFO['frames'].items():
            far_dom.location = (cx, cy, 0.0)
            far_dom.keyframe_insert('location', frame=int(fk))
        for fc in far_dom.animation_data.action.fcurves:
            for kp in fc.keyframe_points:
                kp.interpolation = 'CONSTANT'
        ftc = wnt.nodes.new('ShaderNodeTexCoord')
        ftc.object = far_dom
        fmap_ = wnt.nodes.new('ShaderNodeMapping')
        fmap_.inputs['Scale'].default_value = (1 / WAKE_FAR_INFO['size'][0], 1 / WAKE_FAR_INFO['size'][1], 1.0)
        fmap_.inputs['Location'].default_value = (0.5, 0.5, 0.0)
        wnt.links.new(ftc.outputs['Object'], fmap_.inputs['Vector'])
        _wd, _first = WAKE_DIR, first
        WAKE_DIR, first = WAKE_FAR, min(int(fk) for fk in WAKE_FAR_INFO['frames'])
        fwtex, fwsc = sim_texture('wake', fmap_.outputs['Vector'])
        fctex, fcsc = sim_texture('chop', fmap_.outputs['Vector'])
        WAKE_DIR, first = _wd, _first
        # the fine domain counts fully in its middle, fading out before its absorbing band
        fsep = wnt.nodes.new('ShaderNodeSeparateXYZ')
        wnt.links.new(wtc2.outputs['Object'], fsep.inputs['Vector'])
        sp_ = WAKE_INFO['wake']['sponge']
        hx_, hy_ = WAKE_INFO['size'][0] / 2 - sp_, WAKE_INFO['size'][1] / 2 - sp_
        wfine = X.mul(X.smoothstep(hx_, hx_ - 1.2, X.m('ABSOLUTE', fsep.outputs['X'])),
                      X.smoothstep(hy_, hy_ - 0.8, X.m('ABSOLUTE', fsep.outputs['Y'])))
        wfar = X.m('SUBTRACT', 1.0, wfine)

        def blend(a, b):
            return X.add(X.mul(a, wfine), X.mul(b, wfar))
        print(f"[film] far waves: {WAKE_FAR_INFO['size'][0]} x {WAKE_FAR_INFO['size'][1]} m, blended outside the fine domain's middle")
    else:
        def blend(a, b):
            return a
        fwsc = fcsc = None
    if LOOK['wake_disp'] and os.path.exists(os.path.join(WAKE_DIR, f'chop_{first:04d}.exr')):
        # real relief: the water moves up and down and sideways (crests sharpen), as simulated
        ctex, csc = sim_texture('chop', wmap.outputs['Vector'])
        dv = wnt.nodes.new('ShaderNodeCombineXYZ')
        X.put(dv.inputs['X'], X.mul(blend(csc.outputs['Red'], fcsc.outputs['Red'] if fcsc else None), LOOK['wake_gain']))
        X.put(dv.inputs['Y'], X.mul(blend(csc.outputs['Green'], fcsc.outputs['Green'] if fcsc else None), LOOK['wake_gain']))
        X.put(dv.inputs['Z'], X.mul(blend(wsc.outputs['Red'], fwsc.outputs['Red'] if fwsc else None), LOOK['wake_gain']))
        vd = wnt.nodes.new('ShaderNodeVectorDisplacement')
        vd.space = 'WORLD'
        vd.inputs['Scale'].default_value = 1.0
        wnt.links.new(dv.outputs['Vector'], vd.inputs['Vector'])
        wnt.links.new(vd.outputs['Displacement'], wout.inputs['Displacement'])
        wmat.displacement_method = 'DISPLACEMENT'
        print('[film] the simulated waves displace the water')
    wn = wnt.nodes.new('ShaderNodeCombineXYZ')
    X.put(wn.inputs['X'], X.mul(blend(wsc.outputs['Green'], fwsc.outputs['Green'] if fwsc else None), -LOOK['wake_gain']))
    X.put(wn.inputs['Y'], X.mul(blend(wsc.outputs['Blue'], fwsc.outputs['Blue'] if fwsc else None), -LOOK['wake_gain']))
    wn.inputs['Z'].default_value = 1.0
    wnn = wnt.nodes.new('ShaderNodeVectorMath')
    wnn.operation = 'NORMALIZE'
    wnt.links.new(wn.outputs['Vector'], wnn.inputs[0])
    wnt.links.new(wnn.outputs['Vector'], wb.inputs['Normal'])
    wake_spray = wtex.outputs['Alpha']
    print(f"[film] wake simulation: {len(WAKE_INFO['frames'])} frames, domain {WAKE_INFO['size'][0]} x {WAKE_INFO['size'][1]} m")
wnt.links.new(wb.outputs['Normal'], wbsdf.inputs['Normal'])
rough = X.add(LOOK['water_roughness'], X.mul(X.smoothstep(1.5, 12.0, vdist), LOOK['water_rough_far']))
if wake_spray is not None and LOOK['wake_rough'] > 0:
    rough = X.add(rough, X.mul(X.m('MINIMUM', wake_spray, 1.0), LOOK['wake_rough']))     # the churned water is a little rougher
X.put(wbsdf.inputs['Roughness'], rough)
lp = wnt.nodes.new('ShaderNodeLightPath')
trw = wnt.nodes.new('ShaderNodeBsdfTransparent')
msh = wnt.nodes.new('ShaderNodeMixShader')
wnt.links.new(lp.outputs['Is Shadow Ray'], msh.inputs['Fac'])
wnt.links.new(wbsdf.outputs['BSDF'], msh.inputs[1]); wnt.links.new(trw.outputs['BSDF'], msh.inputs[2])
wnt.links.new(msh.outputs['Shader'], wout.inputs['Surface'])
wvol = wnt.nodes.new('ShaderNodeVolumePrincipled')
wvol.inputs['Color'].default_value = lin(LOOK['water_scatter_color'])
wvol.inputs['Density'].default_value = LOOK['water_density']
wvol.inputs['Anisotropy'].default_value = 0.5
wvol.inputs['Absorption Color'].default_value = lin(LOOK['water_absorb_color'])
wnt.links.new(wvol.outputs['Volume'], wout.inputs['Volume'])
water.data.materials.append(wmat)

# ------------------------------------------------------------------ the cameras' paths (used by the sun, then the cameras)
def smoothed(t, lag, key):
    """The plane's position (or heading) as a follower sees it: averaged over the last `lag` seconds."""
    if lag <= 0:
        return FD.state(t)[key]
    vals = [FD.state(t - lag * i / 7)[key] for i in range(8)]
    if key == 'heading':
        return sum(vals) / len(vals)
    return tuple(sum(c) / len(vals) for c in zip(*vals))


def shake(t, seed, amp):
    out = []
    for axis in range(3):
        r = __import__('random').Random(seed * 10 + axis)
        acc = 0.0
        for _ in range(3):
            a_, f_, ph_ = r.uniform(0.6, 1.0), r.uniform(1.5, 7.0), r.uniform(0, 6.3)
            if LOOP_T:
                f_ = round(f_ * LOOP_T) / LOOP_T         # whole cycles in a loop
            acc += a_ * math.sin(2 * math.pi * f_ * t + ph_)
        out.append(amp * acc / 3)
    return out


def look_at(eye, target, roll):
    zc = (eye - target).normalized()
    xc = Vector((0, 0, 1)).cross(zc)
    if xc.length < 1e-4:                   # looking straight down: keep the image's top toward +X
        xc = Vector((0, 1, 0)).cross(zc)
    xc = xc.normalized()
    yc = zc.cross(xc)
    m = Matrix.Identity(4)
    for i in range(3):
        m[i][0], m[i][1], m[i][2], m[i][3] = xc[i], yc[i], zc[i], eye[i]
    return m @ Matrix.Rotation(roll, 4, 'Z')


def move(c, shot, t):
    """How far along its move (off -> off_end, orbit) the camera is, 0..1. With cycle: the move takes `cycle`
    seconds, then plays back, and so on (eased at each end: it settles, then goes back)."""
    if c.get('wander'):
        # a slow, irregular drift along the move, as an operator easing the camera round (the user, 2026-12-26: a
        # back-and-forth every few seconds is too repetitive). Slow swings whose periods divide the film's length,
        # so the camera is back where it started when the film loops
        w = c['wander']
        x = w.get('mid', 0.5) + sum(a * math.sin(2 * math.pi * t / T + ph) for a, T, ph in w['waves'])
        return min(1.0, max(0.0, x))
    if c.get('cycle'):
        x = (t - c.get('cycle_t0', 0.0)) / c['cycle']
        k = math.floor(x)
        fr = x - k if k % 2 == 0 else 1 - (x - k)
        return fr * fr * (3 - 2 * fr)
    return FD.ease(t, shot['t0'], shot['t1'])


def camera_at(shot, t, idx):
    c = shot['cam']
    s = FD.state(t)
    p = Vector(s['pos'])
    if c['type'] == 'track':
        # it keeps pace along the path, but its heading and height follow late: it swings wide in turns
        F, L, U = heading_frame(smoothed(t, c.get('lag', 0.0), 'heading'))
        f, l, up = c['off']
        if c.get('off_end'):
            u_ = move(c, shot, t)
            f, l, up = (a + (b - a) * u_ for a, b in zip(c['off'], c['off_end']))
        if c.get('orbit'):
            # the offset turns around the plane through the shot (eased), as a camera circling it
            ang = math.radians(c['orbit']) * move(c, shot, t)
            f, l = f * math.cos(ang) - l * math.sin(ang), f * math.sin(ang) + l * math.cos(ang)
        k_in = 0.0
        if c.get('intro'):
            import loop_flight
            # the hero's intro: the camera starts further ahead (and aims ahead of the plane), the plane catches it up
            # and settles into its place in the frame; eased to a stop (position, speed and acceleration all meet the
            # loop's at t_end, where the loop takes over)
            it = c['intro']
            u_in = min(1.0, max(0.0, (t - (it['t_end'] - it['dur'])) / it['dur']))
            k_in = loop_flight.catch_up(t - (it['t_end'] - it['dur']), it) if it.get('over') else (1.0 - u_in) ** it.get('power', 3)
            f, l, up = f + k_in * it['off'][0], l + k_in * it['off'][1], up + k_in * it['off'][2]
        if c.get('float'):
            # a camera boat or a drone holding on the plane is never quite still: a slow float, a few centimetres,
            # on harmonics of the loop (it comes back where it was)
            af, al, au = c['float']
            Tl = LOOP_T or 10.0
            f += af * (0.7 * math.sin(2 * math.pi * t / Tl + 0.4) + 0.3 * math.sin(2 * math.pi * 3 * t / Tl + 2.1))
            l += al * (0.6 * math.sin(2 * math.pi * 2 * t / Tl + 1.3) + 0.4 * math.sin(2 * math.pi * 5 * t / Tl + 0.2))
            up += au * (0.6 * math.sin(2 * math.pi * 3 * t / Tl + 2.6) + 0.4 * math.sin(2 * math.pi * 7 * t / Tl + 1.0))
        eye = p + F * f + L * l + U * up
        eye.z += smoothed(t, c.get('lag', 0.0), 'pos')[2] - p.z
        if c.get('z') is not None:
            eye.z = c['z']
        Fn, Ln, Un = heading_frame(s['heading'])
        lf, ll, lu = c.get('look', (0, 0, 0))
        if k_in:
            lf, ll, lu = (a + k_in * b for a, b in zip((lf, ll, lu), c['intro'].get('look', (0, 0, 0))))
        target = p + Fn * lf + Ln * ll + Un * lu
        roll = c.get('roll', 0.0) * s['bank']
    else:
        sr = FD.state(c['tref'])
        F, L, U = heading_frame(sr['heading'])
        f, l = c['off']
        f += c.get('drift', 0.0) * (t - c['tref'])    # a camera boat running alongside, slower than the plane: less pan
        eye = Vector(sr['pos']) + F * f + L * l
        eye.z = c['z']
        target = Vector(smoothed(t, c.get('lag', 0.0), 'pos'))
        if c.get('lead'):                             # aim a little ahead: room in front of the plane, as framers leave
            target += heading_frame(s['heading'])[0] * c['lead']
        roll = 0.0
    eye.z = max(eye.z, c.get('zmin', 0.012))
    m = look_at(eye, target, -roll)
    amp = math.radians(c.get('shake', 0.0))
    if c.get('near'):
        amp *= 1 + 4 * math.exp(-(p - eye).length / c['near'])
    yaw, pitch, rl = shake(t, idx, amp)
    return m @ Matrix.Rotation(yaw, 4, 'Y') @ Matrix.Rotation(pitch, 4, 'X') @ Matrix.Rotation(rl, 4, 'Z')


# ------------------------------------------------------------------ the sun: low, straight ahead of the plane in the last shot
psi_sun = FD.state(FD.SUN_TIME)['heading'] + math.radians(LOOK['sun_az'])
el = math.radians(LOOK['sun_el'])
if NAMED and BUILD[0].get('sun_cam'):
    # a shot rendered on its own may place the sun where its camera looks (as cinematographers cheat it):
    # az degrees to the right of the camera's view, el above the horizon, at the middle of the shot
    sh = BUILD[0]
    az_c, el_c = sh['sun_cam']
    tm = 0.5 * (sh['t0'] + sh['t1'])
    view = -Vector(camera_at(sh, tm, 0).col[2][:3])      # the camera looks down its -Z
    psi_sun = math.atan2(view.y, view.x) - math.radians(az_c)
    el = math.radians(el_c)
    print(f'[film] sun placed for the shot: {az_c} deg right of the view, {el_c} deg high')
sun_b = Vector((math.cos(psi_sun) * math.cos(el), math.sin(psi_sun) * math.cos(el), math.sin(el))).normalized()


# ------------------------------------------------------------------ mist
def volume_material(name, color, density, anisotropy):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.remove(next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'))
    vol = nt.nodes.new('ShaderNodeVolumePrincipled')
    vol.inputs['Color'].default_value = lin(color)
    vol.inputs['Density'].default_value = density
    vol.inputs['Anisotropy'].default_value = anisotropy
    vol.inputs['Absorption Color'].default_value = (1, 1, 1, 1)
    nt.links.new(vol.outputs['Volume'], next(n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL').inputs['Volume'])
    return mat, vol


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
        if LOOP_T:
            fnz = fnt.nodes.new('ShaderNodeTexNoise')
            fnz.noise_dimensions = '4D'
            fnz.inputs['Scale'].default_value = 1.0; fnz.inputs['Detail'].default_value = 3.0; fnz.inputs['Roughness'].default_value = 0.55
            mv, mw = loop_noise(F, fnt, fgeo.outputs['Position'], sxy * 0.5, sxy * 0.6, sz, 2.0 + i)
            fnt.links.new(mv, fnz.inputs['Vector'])
            F.put(fnz.inputs['W'], mw)
            banks = F.smoothstep(0.3, 0.7, fnz.outputs['Fac'])
            F.put(fvol.inputs['Density'], F.mul(F.add(1.0 - amt, F.mul(banks, 2 * amt)), density))
            fmat.cycles.volume_step_rate = LOOK['fog_step'] / (0.1 * (2 * size + top + 0.5) / 3)
            fog.data.materials.append(fmat)
            fog.visible_shadow = False
            mist_objects.append(fog)
            continue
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
    fog.visible_shadow = False
    mist_objects.append(fog)

# ------------------------------------------------------------------ sky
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
dvec = nrm.outputs['Vector']
sx = gnt.nodes.new('ShaderNodeSeparateXYZ'); gnt.links.new(dvec, sx.inputs['Vector'])
dz = sx.outputs['Z']


def mix_rgb(a, b, fac):
    n = gnt.nodes.new('ShaderNodeMix'); n.data_type = 'RGBA'; n.clamp_factor = True
    for sock, val in ((n.inputs['A'], a), (n.inputs['B'], b)):
        if isinstance(val, str):
            sock.default_value = lin(val)
        else:
            gnt.links.new(val, sock)
    G.put(n.inputs['Factor'], fac)
    return n.outputs['Result']


ramp = gnt.nodes.new('ShaderNodeValToRGB')
els = ramp.color_ramp.elements
while len(els) < len(LOOK['sky_stops']):
    els.new(0.5)
for e, (pos, col) in zip(els, LOOK['sky_stops']):
    e.position = (pos + 1) / 2
    e.color = lin(col)
gnt.links.new(G.m('MULTIPLY_ADD', G.m('ARCSINE', dz), 1 / math.pi, 0.5), ramp.inputs['Fac'])
sd = gnt.nodes.new('ShaderNodeVectorMath'); sd.operation = 'DOT_PRODUCT'
gnt.links.new(dvec, sd.inputs[0]); sd.inputs[1].default_value = sun_b
sdot = sd.outputs['Value']
toward = G.m('POWER', G.m('MULTIPLY_ADD', sdot, 0.5, 0.5), LOOK['warm_spread'])
low = G.m('SUBTRACT', 1.0, G.smoothstep(0.0, LOOK['warm_height'], dz))
sky = mix_rgb(ramp.outputs['Color'], LOOK['warm_color'], G.mul(toward, low, LOOK['warm_amount']))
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


# ------------------------------------------------------------------ the sun lamps (key, glow in the mist, glints on the water)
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


sun = sun_lamp('Sun', LOOK['sun_strength'], LOOK['sun_angle_deg'])
sun.light_linking.receiver_collection = link_set('SunReceivers', [water] + mist_objects, 'EXCLUDE')
mist_sun = sun_lamp('SunInMist', LOOK['sun_strength'] * LOOK['mist_glow'], LOOK['sun_angle_deg'])
mist_sun.light_linking.receiver_collection = link_set('MistReceivers', mist_objects, 'INCLUDE')
if LOOK['glint'] > 0:
    glint = sun_lamp('SunGlints', LOOK['sun_strength'] * LOOK['glint'], LOOK['glint_angle_deg'])
    glint.light_linking.receiver_collection = link_set('GlintReceivers', [water], 'INCLUDE')
    glint.light_linking.blocker_collection = link_set('GlintBlockers', paper_meshes, 'EXCLUDE')
fill_receivers = link_set('FillReceivers', paper_meshes, 'INCLUDE')


def jet_lamp(name, strength, angle_deg, az, el_deg, color):
    """A light on the jet only; nothing but the jet itself shades it (the paper sits at the same place). az from the
    flight's heading, el above the horizon: where the light comes from."""
    ob = sun_lamp(name, strength, angle_deg)
    a_, e_ = FD.state(FD.SUN_TIME)['heading'] + math.radians(az), math.radians(el_deg)
    d = Vector((math.cos(a_) * math.cos(e_), math.sin(a_) * math.cos(e_), math.sin(e_)))
    ob.rotation_quaternion = (-d).to_track_quat('-Z', 'Y')
    ob.data.color = lin(color)[:3]
    ob.light_linking.receiver_collection = link_set(name + 'Receivers', jet_meshes, 'INCLUDE')
    ob.light_linking.blocker_collection = link_set(name + 'Blockers', jet_meshes, 'INCLUDE')
    return ob


if LOOK['jet_rim'] > 0:
    rim_ = jet_lamp('JetRim', LOOK['jet_rim'], 12.0, LOOK['jet_rim_az'], LOOK['jet_rim_el'], LOOK['sun_color'])
    if BUILD[0]['cam'].get('intro', {}).get('bank'):
        # leaning, the jet's belly turns to this light and would shine: it dims with the lean, so the jet stays dark
        import loop_flight
        it_ = BUILD[0]['cam']['intro']
        for f_ in range(FD.frame_of(BUILD[0]['t0']) - 1, FD.frame_of(BUILD[0]['t1']) + 3):
            b_ = abs(math.degrees(loop_flight.intro_bank((f_ - 1) / FPS - (it_['t_end'] - it_['dur']), it_)))
            rim_.data.energy = LOOK['jet_rim'] * max(0.0, 1.0 - b_ / 3.0) ** 2
            rim_.data.keyframe_insert('energy', frame=f_)
if LOOK['jet_edge'] > 0:
    jet_lamp('JetEdge', LOOK['jet_edge'], 25.0, LOOK['jet_edge_az'], LOOK['jet_edge_el'], '#a9c8e6')
if LOOK['jet_bounce'] > 0:
    jet_lamp('JetBounce', LOOK['jet_bounce'], 50.0, LOOK['jet_bounce_az'], LOOK['jet_bounce_el'], '#f0c794')

# ------------------------------------------------------------------ the jet's effects (in its reflection only)

def jet_fx_object(name, verts, faces):
    """A mesh in the jet's own frame (its model's units), seen only in the reflection."""
    import bmesh
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.validate()
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)          # outward: a volume needs to know its inside
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    scene.collection.objects.link(ob)
    ob.parent = jet_rig
    ob.visible_camera = ob.visible_diffuse = ob.visible_shadow = ob.visible_volume_scatter = False
    ob.visible_transmission = False
    return ob


def tube(name, a, b, r0, r1, n_len=24, n_rad=16, sx=1.0, sz=1.0):
    """A closed tube along +Y from point a (radius r0) to b (radius r1), elliptic (sx, sz)."""
    verts, faces = [], []
    for i in range(n_len + 1):
        u = i / n_len
        c = a.lerp(b, u)
        r = r0 + (r1 - r0) * u
        for j in range(n_rad):
            th = 2 * math.pi * j / n_rad
            verts.append((c.x + r * sx * math.cos(th), c.y, c.z + r * sz * math.sin(th)))
    for i in range(n_len):
        for j in range(n_rad):
            q = i * n_rad
            faces.append((q + j, q + (j + 1) % n_rad, q + n_rad + (j + 1) % n_rad, q + n_rad + j))
    verts += [tuple(a), tuple(b)]
    ia, ib = len(verts) - 2, len(verts) - 1
    last = n_len * n_rad
    for j in range(n_rad):
        faces.append((ia, (j + 1) % n_rad, j))
        faces.append((ib, last + j, last + (j + 1) % n_rad))
    return jet_fx_object(name, verts, faces)


def periodic_noise(E, nt, along, period, speed, other_a, other_b, scale, detail, seed):
    """A 4D noise scrolling along one axis at `speed` (units/s) and repeating every `period` units along it,
    the scroll a whole number of periods per loop (or simply still without a loop)."""
    if LOOP_T:
        speed = round(speed * LOOP_T / period) * period / LOOP_T
    ang = E.mul(E.m('MULTIPLY_ADD', E.time(), speed, along), 2 * math.pi / period)
    R = period / (2 * math.pi * scale)
    vec = nt.nodes.new('ShaderNodeCombineXYZ')
    E.put(vec.inputs['X'], E.m('MULTIPLY_ADD', E.m('COSINE', ang), R, 11.0 * seed))
    E.put(vec.inputs['Y'], E.m('MULTIPLY_ADD', E.m('SINE', ang), R, -7.0 * seed))
    E.put(vec.inputs['Z'], E.m('MULTIPLY_ADD', other_a, 1.0 / scale, 3.0 * seed))
    nz = nt.nodes.new('ShaderNodeTexNoise')
    nz.noise_dimensions = '4D'
    nz.inputs['Scale'].default_value = 1.0
    nz.inputs['Detail'].default_value = detail
    nz.inputs['Roughness'].default_value = 0.55
    nt.links.new(vec.outputs['Vector'], nz.inputs['Vector'])
    E.put(nz.inputs['W'], E.m('MULTIPLY_ADD', other_b, 1.0 / scale, 5.0 * seed))
    return nz.outputs['Fac']


def flicker(E, terms):
    """1 + a sum of sines, each frequency a whole number of cycles per loop."""
    acc = 1.0
    for a, f, ph in terms:
        if LOOP_T:
            f = round(f * LOOP_T) / LOOP_T
        acc = E.add(acc, E.mul(E.m('SINE', E.m('MULTIPLY_ADD', E.time(), 2 * math.pi * f, ph)), a))
    return acc


if LOOK['jet_fx'] > 0 and len(nozzles) == 2:
    fx = LOOK['jet_fx']
    # --- the afterburner: a flame from each nozzle, hot and orange at the lip, shock diamonds along it, fading
    # blue at its tail; it flickers. An emitting volume (in the model's metres: some 7 m long)
    Lp = LOOK['ab_length']
    for k, nz_ in enumerate(nozzles if 'a' in LOOK['jet_fx_parts'] else ()):
        a = Vector((nz_.x, nz_.y - 0.1, nz_.z))
        ob = tube(f'Afterburner{k}', a, a + Vector((0, Lp, 0)), 0.42, 0.22, sx=1.25, sz=0.75)
        m = bpy.data.materials.new(f'Afterburner{k}')
        m.use_nodes = True
        nt = m.node_tree
        nt.nodes.remove(next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'))
        E = Expr(nt)
        tc = nt.nodes.new('ShaderNodeTexCoord')
        sp_ = nt.nodes.new('ShaderNodeSeparateXYZ')
        nt.links.new(tc.outputs['Object'], sp_.inputs['Vector'])
        sv = E.mul(E.add(sp_.outputs['Y'], -a.y), 1.0 / Lp)                       # 0 at the lip, 1 at the tail
        rx = E.mul(E.add(sp_.outputs['X'], -a.x), 1 / 1.25)
        rz = E.mul(E.add(sp_.outputs['Z'], -a.z), 1 / 0.75)
        rad = E.m('SQRT', E.add(E.mul(rx, rx), E.mul(rz, rz)))
        width = E.m('MULTIPLY_ADD', sv, -0.2, 0.42)                              # the flame narrows
        core = E.m('EXPONENT', E.mul(E.m('DIVIDE', E.mul(rad, rad), E.mul(width, width, 0.35)), -1.0))
        decay = E.m('EXPONENT', E.mul(sv, -3.2))
        diamonds = E.add(0.55, E.mul(E.m('POWER', E.m('MAXIMUM', E.m('COSINE', E.mul(sv, 2 * math.pi * Lp / 1.15)), 0.0), 6.0),
                                     E.m('EXPONENT', E.mul(sv, -1.6)), 1.4))
        flick = flicker(E, [(0.07, 7.3, 0.3 + k), (0.05, 11.9, 1.7 * k), (0.04, 23.1, 0.9)])
        lip = E.smoothstep(0.0, 0.04, sv)
        strength = E.mul(core, decay, diamonds, flick, lip, LOOK['ab_strength'] * fx)
        # the colour: orange at the lip, peach in the diamonds, blue at the tail
        ramp = nt.nodes.new('ShaderNodeValToRGB')
        els = ramp.color_ramp.elements
        els[0].position, els[0].color = 0.0, lin('#ff8a3c')
        els[1].position, els[1].color = 1.0, lin('#6f7dff')
        e_ = els.new(0.35)
        e_.color = lin('#ffd2a6')
        E.put(ramp.inputs['Fac'], sv)
        em = nt.nodes.new('ShaderNodeEmission')
        nt.links.new(ramp.outputs['Color'], em.inputs['Color'])
        E.put(em.inputs['Strength'], strength)
        nt.links.new(em.outputs['Emission'], next(n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL').inputs['Volume'])
        m.cycles.volume_step_rate = 0.25
        ob.data.materials.append(m)
    # its glow on the jet's tail (as seen in the reflection)
    gl = bpy.data.lights.new('AfterburnerGlow', 'POINT')
    gl.color = lin('#ff9d55')[:3]
    gl.shadow_soft_size = 0.006
    glo = bpy.data.objects.new('AfterburnerGlow', gl)
    scene.collection.objects.link(glo)
    glo.parent = jet_rig
    glo.location = ((nozzles[0].x + nozzles[1].x) / 2, nozzles[0].y + 1.2, nozzles[0].z)
    glo.visible_camera = glo.visible_glossy = False
    # (a lamp's power does not follow its parent's scale: watts for the reflection's real size, a few cm away)
    gl.energy = LOOK['ab_glow'] * fx
    glo.light_linking.receiver_collection = link_set('GlowReceivers', jet_meshes, 'INCLUDE')

    # --- the hot air: a shimmer behind the nozzles (a refracting shell with a turbulent surface that runs back)
    a = Vector(((nozzles[0].x + nozzles[1].x) / 2, nozzles[0].y + 0.2, nozzles[0].z))
    hob = None if 'h' not in LOOK['jet_fx_parts'] else tube('HeatHaze', a, a + Vector((0, 15.0, 0)), 1.5, 3.2, n_len=30, n_rad=24, sx=1.3, sz=0.8)
    if hob:
        hob.visible_transmission = True
    hm = bpy.data.materials.new('HeatHaze')
    hm.use_nodes = True
    nt = hm.node_tree
    nt.nodes.remove(next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'))
    E = Expr(nt)
    tc = nt.nodes.new('ShaderNodeTexCoord')
    sp_ = nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(tc.outputs['Object'], sp_.inputs['Vector'])
    turb = periodic_noise(E, nt, sp_.outputs['Y'], 6.0, -60.0, sp_.outputs['X'], sp_.outputs['Z'], 0.55, 4.0, 3.0)
    bmp = nt.nodes.new('ShaderNodeBump')
    bmp.inputs['Distance'].default_value = 0.2
    E.put(bmp.inputs['Height'], turb)
    sv = E.mul(E.add(sp_.outputs['Y'], -a.y), 1 / 15.0)
    lw = nt.nodes.new('ShaderNodeLayerWeight')
    lw.inputs['Blend'].default_value = 0.5
    facing = E.m('SUBTRACT', 1.0, lw.outputs['Facing'])
    fade = E.mul(E.m('POWER', facing, 2.0), E.m('EXPONENT', E.mul(sv, -2.5)), E.smoothstep(0.0, 0.05, sv))
    E.put(bmp.inputs['Strength'], E.mul(fade, LOOK['haze_bump']))
    rf = nt.nodes.new('ShaderNodeBsdfRefraction')
    rf.inputs['IOR'].default_value = LOOK['haze_ior']
    rf.inputs['Roughness'].default_value = 0.0
    nt.links.new(bmp.outputs['Normal'], rf.inputs['Normal'])
    trn = nt.nodes.new('ShaderNodeBsdfTransparent')
    mx = nt.nodes.new('ShaderNodeMixShader')
    E.put(mx.inputs['Fac'], E.m('MINIMUM', E.mul(fade, 1.5), 1.0))
    nt.links.new(trn.outputs[0], mx.inputs[1])
    nt.links.new(rf.outputs[0], mx.inputs[2])
    nt.links.new(mx.outputs[0], next(n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL').inputs['Surface'])
    if hob:
        hob.data.materials.append(hm)

    # --- the vapour from the wingtips: the vortices condense the damp dawn air into two thin trails that widen
    # and fade behind; the vapour stays where it formed (its grain is fixed in the world, repeating per loop)
    jv = [o.matrix_world @ v.co for o in jet_meshes for v in o.data.vertices]
    for k, side in enumerate((-1, 1) if 't' in LOOK['jet_fx_parts'] else ()):
        tip = max(jv, key=lambda v: v.x * side)
        a = Vector((tip.x - side * 0.15, tip.y + 0.3, tip.z))
        Lt = LOOK['trail_length']
        tob = tube(f'Vapour{k}', a, a + Vector((side * 0.8, Lt, 0)), 0.18, 1.1, n_len=40, n_rad=12)
        tmat = bpy.data.materials.new(f'Vapour{k}')
        tmat.use_nodes = True
        nt = tmat.node_tree
        nt.nodes.remove(next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'))
        vol = nt.nodes.new('ShaderNodeVolumePrincipled')
        vol.inputs['Color'].default_value = lin('#f4f6f7')
        vol.inputs['Anisotropy'].default_value = 0.6
        E = Expr(nt)
        tc = nt.nodes.new('ShaderNodeTexCoord')
        sp_ = nt.nodes.new('ShaderNodeSeparateXYZ')
        nt.links.new(tc.outputs['Object'], sp_.inputs['Vector'])
        sv = E.mul(E.add(sp_.outputs['Y'], -a.y), 1.0 / Lt)
        cx = E.add(sp_.outputs['X'], -a.x, E.mul(sv, -side * 0.8))
        cz = E.add(sp_.outputs['Z'], -a.z)
        r = E.m('MULTIPLY_ADD', sv, 0.55, 0.08)                                   # the vortex's core widens
        rad2 = E.m('DIVIDE', E.add(E.mul(cx, cx), E.mul(cz, cz)), E.mul(r, r))
        prof = E.m('EXPONENT', E.mul(rad2, -1.0))
        wgeo = nt.nodes.new('ShaderNodeNewGeometry')
        if LOOP_T:
            gv, gw = loop_noise(E, nt, wgeo.outputs['Position'], 0.012, 0.012, 0.012, 4.0 + k)
            grain_n = nt.nodes.new('ShaderNodeTexNoise')
            grain_n.noise_dimensions = '4D'
            grain_n.inputs['Scale'].default_value = 1.0; grain_n.inputs['Detail'].default_value = 2.0
            nt.links.new(gv, grain_n.inputs['Vector'])
            E.put(grain_n.inputs['W'], gw)
        else:
            grain_n = nt.nodes.new('ShaderNodeTexNoise')
            grain_n.inputs['Scale'].default_value = 80.0; grain_n.inputs['Detail'].default_value = 4.0
            nt.links.new(wgeo.outputs['Position'], grain_n.inputs['Vector'])
        grain = E.smoothstep(0.32, 0.68, grain_n.outputs['Fac'])
        along = E.mul(E.smoothstep(0.0, 0.02, sv), E.m('EXPONENT', E.mul(sv, -3.0)))
        thin = E.m('DIVIDE', 0.08 * 0.08, E.mul(r, r))                               # the same vapour, spread wider
        dens = E.mul(prof, along, grain, E.m('MINIMUM', E.m('SQRT', thin), 1.0), LOOK['trail_density'] * fx)
        if LOOK['trail_mode'] == 'surface':
            # the same vapour, without marching through it: on the tube's front face, the depth of vapour a ray
            # crosses at that point (a gaussian core, seen across: the further from the axis, the less)
            lw = nt.nodes.new('ShaderNodeLayerWeight')
            lw.inputs['Blend'].default_value = 0.5
            f_ = E.m('SUBTRACT', 1.0, lw.outputs['Facing'])                          # |cos| of the view on the face
            R_ = E.m('MULTIPLY_ADD', sv, 1.1 - 0.18, 0.18)                            # the tube's radius here
            q_ = E.m('DIVIDE', R_, r)
            across = E.m('EXPONENT', E.mul(E.mul(q_, q_), E.m('SUBTRACT', E.mul(f_, f_), 1.0)))
            tau = E.mul(across, along, grain, E.m('DIVIDE', 0.08, r), LOOK['trail_tau'] * fx)
            alpha = E.m('SUBTRACT', 1.0, E.m('EXPONENT', E.mul(tau, -1.0)))
            cdot = nt.nodes.new('ShaderNodeVectorMath')
            cdot.operation = 'DOT_PRODUCT'
            nt.links.new(wgeo.outputs['Incoming'], cdot.inputs[0])
            cdot.inputs[1].default_value = -sun_b
            g = 0.6
            hg = E.m('DIVIDE', (1 - g * g) / (4 * math.pi), E.m('POWER', E.m('MULTIPLY_ADD', cdot.outputs['Value'], -2 * g, 1 + g * g), 1.5))
            em = nt.nodes.new('ShaderNodeEmission')
            em.inputs['Color'].default_value = lin(LOOK['sun_color'])
            E.put(em.inputs['Strength'], E.m('MULTIPLY_ADD', hg, LOOK['sun_strength'] * LOOK['trail_glow'], LOOK['trail_ambient']))
            trn = nt.nodes.new('ShaderNodeBsdfTransparent')
            mx = nt.nodes.new('ShaderNodeMixShader')
            E.put(mx.inputs['Fac'], E.mul(alpha, E.m('SUBTRACT', 1.0, wgeo.outputs['Backfacing'])))
            nt.links.new(trn.outputs[0], mx.inputs[1])
            nt.links.new(em.outputs[0], mx.inputs[2])
            nt.links.new(mx.outputs[0], next(n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL').inputs['Surface'])
            tob.data.materials.append(tmat)
            nt.nodes.remove(vol)
            continue
        E.put(vol.inputs['Density'], dens)
        # the low sun through it (as the spray: inside the mist, its light is added as an emission)
        cdot = nt.nodes.new('ShaderNodeVectorMath')
        cdot.operation = 'DOT_PRODUCT'
        nt.links.new(wgeo.outputs['Incoming'], cdot.inputs[0])
        cdot.inputs[1].default_value = -sun_b
        g = 0.6
        hg = E.m('DIVIDE', (1 - g * g) / (4 * math.pi), E.m('POWER', E.m('MULTIPLY_ADD', cdot.outputs['Value'], -2 * g, 1 + g * g), 1.5))
        E.put(vol.inputs['Emission Strength'], E.mul(dens, hg, LOOK['sun_strength'] * LOOK['trail_glow']))
        vol.inputs['Emission Color'].default_value = lin(LOOK['sun_color'])
        nt.links.new(vol.outputs['Volume'], next(n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL').inputs['Volume'])
        tmat.cycles.volume_step_rate = LOOK['trail_step']
        tob.data.materials.append(tmat)
    print(f"[film] jet effects: afterburner, hot air, wingtip vapour (x{fx})")

# ------------------------------------------------------------------ the spray, torn off by the blown air (from the simulation)
# Where the air blown down by the wings is fresh and strong it tears a fine spray off the water
# (tools/blender/wake_sim.py computes where and how much):
# - a veil of mist (a volume): as dense as the blown air under it is fresh, rising higher the older that air
#   (it was lifted earlier), with billows fixed in the world (the mist stays where it was lifted while the
#   plane flies on) drifting slowly with the breeze;
# - droplets, each lifted where and when the simulation tore it off, slowed by the air and falling back:
#   moved from the time alone, so any frame renders on its own, motion blur included.
spray_objects = []
if WAKE_DIR and LOOK['spray'] > 0 and os.path.exists(os.path.join(WAKE_DIR, f'chop_{first:04d}.exr')):
    import bmesh
    semi = 0.066
    spread = WAKE_INFO['wake'].get('spread', 0.0)
    U = FD.SPEED

    def sim_tex(nt, prefix):
        im = bpy.data.images.load(os.path.join(WAKE_DIR, f'{prefix}_{first:04d}.exr'), check_existing=True)
        im.source = 'SEQUENCE'
        im.colorspace_settings.name = 'Non-Color'
        im.alpha_mode = 'CHANNEL_PACKED'
        tc = nt.nodes.new('ShaderNodeTexCoord')
        tc.object = wake_dom
        mp = nt.nodes.new('ShaderNodeMapping')
        mp.inputs['Scale'].default_value = (1 / WAKE_INFO['size'][0], 1 / WAKE_INFO['size'][1], 1.0)
        mp.inputs['Location'].default_value = (0.5, 0.5, 0.0)
        nt.links.new(tc.outputs['Object'], mp.inputs['Vector'])
        tx = nt.nodes.new('ShaderNodeTexImage')
        tx.image = im
        tx.interpolation = 'Linear'
        tx.extension = 'CLIP'
        tx.image_user.frame_start = 1
        tx.image_user.frame_offset = 0
        tx.image_user.frame_duration = 100000
        tx.image_user.use_auto_refresh = True
        nt.links.new(mp.outputs['Vector'], tx.inputs['Vector'])
        return tx

    def plume_half_width(v):
        # (in a turn the trail curves away from the straight hull: widened by the arc's offset, both sides)
        return semi + 2.5 * math.sqrt(0.003 + 2 * spread * max(v, 0.0) / U) + 0.5 * LOOK['spray_curve'] * max(v, 0.0) ** 2

    def plume_height(v):
        return 0.015 + 4.0 * (LOOK['spray_base'] + LOOK['spray_rise'] * math.sqrt(max(v, 0.0) / U))

    # a hull that hugs where the mist can be (in the wake's frame: local +Y behind the plane)
    V0, V1 = -0.02, LOOK['spray_len']
    hm = bpy.data.meshes.new('Spray')
    bm = bmesh.new()
    rings = []
    for i in range(25):
        v = V0 + (V1 - V0) * (i / 24) ** 1.6
        w, hh = plume_half_width(v), plume_height(v)
        rings.append([bm.verts.new((x, v, z)) for x, z in ((-w, -0.004), (w, -0.004), (w, hh), (-w, hh))])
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
    pmat, pvol = volume_material('Spray', LOOK['spray_color'], 0.0, LOOK['spray_aniso'])
    pnt = pmat.node_tree
    P = Expr(pnt)
    ptex, ctex_ = sim_tex(pnt, 'wake'), sim_tex(pnt, 'chop')
    air = ptex.outputs['Alpha']
    age = ctex_.outputs['Alpha']
    pgeo = pnt.nodes.new('ShaderNodeNewGeometry')
    psep = pnt.nodes.new('ShaderNodeSeparateXYZ')
    pnt.links.new(pgeo.outputs['Position'], psep.inputs['Vector'])
    pz = psep.outputs['Z']
    # up: it rises with the air's age (sqrt: fast at first, then it hangs)
    H = P.add(LOOK['spray_base'], P.mul(P.m('SQRT', P.m('MAXIMUM', age, 0.0)), LOOK['spray_rise']))
    up = P.m('EXPONENT', P.mul(P.m('DIVIDE', P.m('MAXIMUM', pz, 0.0), H), -1.0))
    fresh = P.m('MAXIMUM', P.m('DIVIDE', P.add(air, -LOOK['spray_air_min']), 1.0 - LOOK['spray_air_min']), 0.0)

    def billows(size, detail, rate, lo, hi, seed):
        if LOOP_T:
            nz = pnt.nodes.new('ShaderNodeTexNoise')
            nz.noise_dimensions = '4D'
            nz.inputs['Scale'].default_value = 1.0
            nz.inputs['Detail'].default_value = detail
            nz.inputs['Roughness'].default_value = 0.6
            bv, bw = loop_noise(P, pnt, pgeo.outputs['Position'], size, size, size * 0.7, seed)
            pnt.links.new(bv, nz.inputs['Vector'])
            P.put(nz.inputs['W'], bw)
            return P.smoothstep(lo, hi, nz.outputs['Fac'])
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
    dens = P.mul(fresh, up, fine, P.add(0.35, P.mul(puffs, 0.65)), LOOK['spray_density'] * LOOK['spray'])
    P.put(pvol.inputs['Density'], dens)
    # the low sun on the spray (inside the mist the key sun never reaches a nested volume: its single
    # scattering is added as an emission, density x phase x the sun's strength; it glows against the sun)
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
    plume.visible_shadow = False
    spray_objects.append(plume)
    print(f'[film] spray veil: hull {dims[0]:.2f} x {dims[1]:.2f} x {dims[2]:.2f} m')

    dpath = os.path.join(WAKE_DIR, 'drops.npz')
    if LOOK['drops'] and os.path.exists(dpath):
        import numpy as np
        dz = np.load(dpath)
        keep = (dz['tb'] < max(sh['t1'] for sh in BUILD) + 0.1) & (dz['tb'] > min(sh['t0'] for sh in BUILD) - 1.6)
        d_ = {k: dz[k][keep] for k in dz.files}
        N = int(keep.sum())
        dme = bpy.data.meshes.new('Drops')
        dme.vertices.add(N)
        dme.vertices.foreach_set('co', np.column_stack([d_['x'], d_['y'], np.zeros(N)]).astype(np.float32).ravel())
        for name, arr in (('tb', d_['tb']), ('tau', d_['tau']), ('size', d_['size'])):
            dme.attributes.new(name, 'FLOAT', 'POINT').data.foreach_set('value', arr.astype(np.float32))
        dme.attributes.new('vel', 'FLOAT_VECTOR', 'POINT').data.foreach_set(
            'vector', np.column_stack([d_['vx'], d_['vy'], d_['vz']]).astype(np.float32).ravel())
        drops_ob = bpy.data.objects.new('Drops', dme)
        scene.collection.objects.link(drops_ob)
        ng = bpy.data.node_groups.new('Drops', 'GeometryNodeTree')
        ng.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
        ng.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
        gin = ng.nodes.new('NodeGroupInput')
        gout = ng.nodes.new('NodeGroupOutput')
        D = Expr(ng)

        def attr(name, kind='FLOAT'):
            n = ng.nodes.new('GeometryNodeInputNamedAttribute')
            n.data_type = kind
            n.inputs['Name'].default_value = name
            return n.outputs['Attribute']

        vsep = ng.nodes.new('ShaderNodeSeparateXYZ')
        ng.links.new(attr('vel', 'FLOAT_VECTOR'), vsep.inputs['Vector'])
        psep_ = ng.nodes.new('ShaderNodeSeparateXYZ')
        ng.links.new(ng.nodes.new('GeometryNodeInputPosition').outputs['Position'], psep_.inputs['Vector'])
        stime = ng.nodes.new('GeometryNodeInputSceneTime')
        t_now = D.mul(D.add(stime.outputs['Frame'], -1.0), 1.0 / FPS)   # follows subframes: motion blur is right
        a_raw = D.m('SUBTRACT', t_now, attr('tb'))
        age_ = D.m('MINIMUM', D.m('MAXIMUM', a_raw, 0.0), 1.5)
        tau = attr('tau')
        vt = (wind.x * 0.12, wind.y * 0.12, D.mul(tau, -9.81))        # where the air and gravity take it
        ease = D.mul(tau, D.m('SUBTRACT', 1.0, D.m('EXPONENT', D.m('DIVIDE', D.mul(age_, -1.0), tau))))
        comp = []
        for c0, v0, vtc in ((psep_.outputs['X'], vsep.outputs['X'], vt[0]), (psep_.outputs['Y'], vsep.outputs['Y'], vt[1]),
                            (psep_.outputs['Z'], vsep.outputs['Z'], vt[2])):
            comp.append(D.add(c0, D.mul(age_, vtc), D.mul(ease, D.m('SUBTRACT', v0, vtc))))
        cvec = ng.nodes.new('ShaderNodeCombineXYZ')
        for sock, v in zip(cvec.inputs, comp):
            D.put(sock, v)
        setp = ng.nodes.new('GeometryNodeSetPosition')
        ng.links.new(gin.outputs[0], setp.inputs['Geometry'])
        ng.links.new(cvec.outputs[0], setp.inputs['Position'])
        # shown once lifted and while above the water, fading as it ages
        alive = D.mul(D.smoothstep(0.0, 0.012, a_raw), D.smoothstep(0.0, 0.003, comp[2]), D.m('EXPONENT', D.mul(age_, -1.2)))
        radius = D.mul(D.add(0.00006, D.mul(attr('size'), 0.00028)), alive, LOOK['drop_size'])
        m2p = ng.nodes.new('GeometryNodeMeshToPoints')
        ng.links.new(setp.outputs['Geometry'], m2p.inputs['Mesh'])
        D.put(m2p.inputs['Radius'], radius)
        dmat, dbsdf = principled('Droplet', **{'Base Color': (1, 1, 1, 1), 'Transmission Weight': 1.0, 'IOR': 1.333,
                                               'Roughness': LOOK['drop_rough']})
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
        ng.links.new(m2p.outputs['Points'], smat_node.inputs['Geometry'])
        ng.links.new(smat_node.outputs['Geometry'], gout.inputs[0])
        mod = drops_ob.modifiers.new('Drops', 'NODES')
        mod.node_group = ng
        drops_ob.visible_shadow = False
        spray_objects.append(drops_ob)
        print(f'[film] spray droplets: {N}')

# ------------------------------------------------------------------ keyframes: the plane, its reflection, the wake marker
import numpy as np  # noqa: E402

frames = list(range(0, max(N_FRAMES, max(FD.frame_of(sh['t1']) for sh in BUILD)) + 3))
states = {f: FD.state((f - 1) / FPS) for f in frames}
if BUILD[0]['cam'].get('intro', {}).get('bank'):         # the hero's intro: the plane and the jet lean, then level out
    import loop_flight
    it_ = BUILD[0]['cam']['intro']
    for f in frames:
        b_ = loop_flight.intro_bank((f - 1) / FPS - (it_['t_end'] - it_['dur']), it_)
        states[f] = dict(states[f], bank=states[f]['bank'] + b_, bank_steady=states[f]['bank_steady'] + b_)


def jet_state(s):
    """The jet's attitude: the plane's steady one (turns and climbs), without the paper's flutter: a fighter
    is stable (at its real size its motions would also be some eight times slower). Same place: the
    reflection stays right under the plane."""
    k = LOOK['jet_flutter']
    return dict(s, bank=s['bank_steady'] + k * (s['bank'] - s['bank_steady']),
                pitch=s['pitch_steady'] + k * (s['pitch'] - s['pitch_steady']))



# the jet must never dip into the water: shrink it (smoothly) where its lowest point would come too close
k_allowed, paper_low = {}, []
for f in frames:
    s = states[f]
    R = np.array(plane_rotation(s).to_3x3())
    Rj = np.array(plane_rotation(jet_state(s)).to_3x3())
    depth = float((V_JET @ Rj[2]).min())                    # lowest point under the middle, at scale 1
    k_allowed[f] = min(K0, (s['pos'][2] - LOOK['jet_clearance']) / -depth) if depth < 0 else K0
    paper_low.append((s['pos'][2] + float((V_PAPER @ R[2]).min()), f))
W = max(1, int(0.3 * FPS))
k_min = {f: min(k_allowed[g] for g in frames[max(0, i - W):i + W + 1]) for i, f in enumerate(frames)}
k_smooth = {f: sum(k_min[g] for g in frames[max(0, i - W // 2):i + W // 2 + 1]) / len(frames[max(0, i - W // 2):i + W // 2 + 1])
            for i, f in enumerate(frames)}
shrunk = [(k_smooth[f] / K0, f) for f in frames if k_smooth[f] < K0 * 0.999]
if shrunk:
    worst = min(shrunk)
    print(f'[film] jet shrunk on {len(shrunk)} frames, down to {worst[0] * 100:.0f} % at frame {worst[1]}')
low = min(paper_low)
print(f'[film] paper plane lowest point {low[0] * 100:.1f} cm over the water (frame {low[1]})')

for f in frames:
    s = states[f]
    rot = plane_rotation(s)
    loc = Vector(s['pos'])
    rot_jet = plane_rotation(jet_state(s))
    for ob, m in ((paper_rig, Matrix.Translation(loc) @ rot), (jet_rig, Matrix.Translation(loc) @ rot_jet @ Matrix.Scale(k_smooth[f], 4)),
                  (wake_origin, Matrix.Translation((loc.x, loc.y, 0.0)) @ Matrix.Rotation(s['heading'] + math.pi / 2, 4, 'Z'))):
        l, q, sca = m.decompose()
        ob.location, ob.rotation_quaternion, ob.scale = l, q, sca
        ob.keyframe_insert('location', frame=f)
        ob.keyframe_insert('rotation_quaternion', frame=f)
        ob.keyframe_insert('scale', frame=f)


# ------------------------------------------------------------------ the cameras, one per shot (their paths: above)
shot_frames = []
for idx, shot in enumerate(BUILD):
    c = shot['cam']
    cd = bpy.data.cameras.new(f"Cam_{idx + 1:02d}_{shot['name']}")
    cd.sensor_fit = 'HORIZONTAL'
    cd.sensor_width = 36.0
    cd.lens = c['lens']
    cd.shift_x, cd.shift_y = c.get('shift', (0.0, 0.0))
    cd.clip_start, cd.clip_end = 0.005, 6000
    cd.dof.use_dof = True
    cd.dof.focus_object = paper_rig
    cd.dof.aperture_fstop = LOOK['fstop'] or c['fstop']
    cam = bpy.data.objects.new(cd.name, cd)
    scene.collection.objects.link(cam)
    cam.rotation_mode = 'QUATERNION'
    f0, f1 = FD.frame_of(shot['t0']), FD.frame_of(shot['t1']) - 1
    for f in range(f0 - 1, f1 + 4):          # (a little past the end: motion blur, the loop's check)
        l, q, _ = camera_at(shot, (f - 1) / FPS, idx).decompose()
        cam.location, cam.rotation_quaternion = l, q
        cam.keyframe_insert('location', frame=f)
        cam.keyframe_insert('rotation_quaternion', frame=f)
    mk = scene.timeline_markers.new(shot['name'], frame=f0)
    mk.camera = cam
    # its own soft fill on the paper (a bounce board beside the lens), lit only while its shot runs
    if LOOK['fill_power'] > 0:
        fdata = bpy.data.lights.new(f'Fill_{idx + 1:02d}', 'AREA')
        fdata.size = 1.2
        fdata.color = lin(LOOK['fill_color'])[:3]
        fill = bpy.data.objects.new(fdata.name, fdata)
        scene.collection.objects.link(fill)
        fill.parent = cam
        fill.location = (-0.4, 0.5, 0.3)
        aim = fill.constraints.new('TRACK_TO')
        aim.target = paper_rig
        aim.track_axis = 'TRACK_NEGATIVE_Z'
        aim.up_axis = 'UP_Y'
        fill.visible_camera = fill.visible_glossy = False
        fill.light_linking.receiver_collection = fill_receivers
        for f, e in ((f0 - 1, 0.0), (f0, LOOK['fill_power']), (f1, LOOK['fill_power']), (f1 + (3 if LOOP_T else 1), 0.0)):
            fdata.energy = e
            fdata.keyframe_insert('energy', frame=f)
        for fc in fdata.animation_data.action.fcurves:
            for kp in fc.keyframe_points:
                kp.interpolation = 'CONSTANT'
    # exposure per shot, as a grader would set it (the shots facing the sun are darker)
    scene.view_settings.exposure = LOOK['exposure'] + c.get('ev', 0.0)
    scene.view_settings.keyframe_insert('exposure', frame=f0)
    shot_frames.append({'name': shot['name'], 'label': shot['label'], 'f0': f0, 'f1': f1})
    s0 = FD.state(shot['t0'])
    print(f"[film] shot {idx + 1:2d} {shot['name']:16s} frames {f0:3d}-{f1:3d}")
scene.camera = bpy.data.objects[f"Cam_01_{BUILD[0]['name']}"]

# ------------------------------------------------------------------ render settings
scene.render.engine = 'CYCLES'
prefs = bpy.context.preferences.addons['cycles'].preferences
try:
    prefs.compute_device_type = 'METAL'
    prefs.get_devices()
    for dv in prefs.devices:
        dv.use = True
    scene.cycles.device = 'GPU'
except Exception as e:  # noqa: BLE001
    print('[film] GPU unavailable, CPU render:', e)
cy = scene.cycles
cy.samples = SAMPLES
cy.use_adaptive_sampling = True
cy.adaptive_threshold = 0.01 if QUALITY == 'final' else 0.05
cy.use_denoising = True
try:
    cy.denoiser = 'OPENIMAGEDENOISE'
    cy.denoising_use_gpu = True
except Exception:  # noqa: BLE001
    pass
cy.max_bounces = 8
cy.diffuse_bounces, cy.glossy_bounces, cy.transmission_bounces = 3, 4, 4
cy.volume_bounces = LOOK['volume_bounces'] if LOOK.get('volume_bounces') is not None else (2 if QUALITY == 'final' else 1)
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
vs.look = LOOK['look']
if scene.animation_data and scene.animation_data.action:
    for fc in scene.animation_data.action.fcurves:
        for kp in fc.keyframe_points:
            kp.interpolation = 'CONSTANT'
if LOOK['vignette'] > 0:
    scene.use_nodes = True
    ct = scene.node_tree
    ct.nodes.clear()
    rl = ct.nodes.new('CompositorNodeRLayers')
    comp = ct.nodes.new('CompositorNodeComposite')
    ell = ct.nodes.new('CompositorNodeEllipseMask')
    ell.inputs['Size'].default_value = (1.25, 1.4)
    vblur = ct.nodes.new('CompositorNodeBlur')
    vblur.filter_type = 'FAST_GAUSS'
    vblur.inputs['Size'].default_value = (0.3 * RES[0], 0.3 * RES[1])
    ct.links.new(ell.outputs['Mask'], vblur.inputs['Image'])
    vmap = ct.nodes.new('CompositorNodeMapRange')
    vmap.inputs['To Min'].default_value = 1.0 - LOOK['vignette']
    vmap.inputs['To Max'].default_value = 1.0
    ct.links.new(vblur.outputs['Image'], vmap.inputs['Value'])
    vmul = ct.nodes.new('CompositorNodeMixRGB')
    vmul.blend_type = 'MULTIPLY'
    vmul.inputs['Fac'].default_value = 1.0
    img = rl.outputs['Image']
    if LOOK['dispersion'] > 0:
        ld = ct.nodes.new('CompositorNodeLensdist')
        ct.links.new(img, ld.inputs['Image'])
        ld.inputs['Dispersion'].default_value = LOOK['dispersion']
        ld.inputs['Distortion'].default_value = 0.0
        img = ld.outputs['Image']
    if LOOK['bloom'] > 0:
        gn = ct.nodes.new('CompositorNodeGlare')
        try:
            gn.glare_type = 'BLOOM'
        except TypeError:
            gn.glare_type = 'FOG_GLOW'
        for name, val in (('Threshold', LOOK['bloom_threshold']), ('Strength', LOOK['bloom']), ('Size', LOOK['bloom_size'])):
            if name in gn.inputs:
                gn.inputs[name].default_value = val
        if 'Threshold' not in gn.inputs and hasattr(gn, 'threshold'):
            gn.threshold = LOOK['bloom_threshold']
            gn.mix = -1.0 + 2.0 * min(1.0, LOOK['bloom'])
        ct.links.new(img, gn.inputs['Image'])
        img = gn.outputs['Image']
    ct.links.new(img, vmul.inputs[1])
    ct.links.new(vmap.outputs['Value'], vmul.inputs[2])
    ct.links.new(vmul.outputs['Image'], comp.inputs['Image'])

# in the animatic, each frame carries its shot's name and number, to make comments easy
if QUALITY == 'previs' and not NAMED:
    r = scene.render
    r.use_stamp = True
    for prop in ('use_stamp_date', 'use_stamp_time', 'use_stamp_render_time', 'use_stamp_camera', 'use_stamp_lens',
                 'use_stamp_scene', 'use_stamp_filename', 'use_stamp_memory', 'use_stamp_hostname', 'use_stamp_sequencer_strip',
                 'use_stamp_frame_range', 'use_stamp_note'):
        if hasattr(r, prop):
            setattr(r, prop, False)
    r.use_stamp_marker = True
    r.use_stamp_frame = True
    r.stamp_font_size = 12
    r.stamp_background = (0, 0, 0, 0.35)
    for i, shot in enumerate(BUILD):
        mk = next(m for m in scene.timeline_markers if m.name == shot['name'])
        mk.name = f"{i + 1:02d} {shot['label']}"

if SAVE:
    path = os.path.join(ROOT, SAVE)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=path)
    print('[film] saved', path)

if arg('crop'):                           # part of the frame only, to work on a detail: left,right,bottom,top (0-1)
    r_ = scene.render
    r_.use_border = r_.use_crop_to_border = True
    r_.border_min_x, r_.border_max_x, r_.border_min_y, r_.border_max_y = (float(v) for v in str(arg('crop')).split(','))
if arg('list') and not arg('norender'):
    # chosen frames only (the stock's stills: start, middle and end of a shot)
    os.makedirs(OUT, exist_ok=True)
    scene.render.use_persistent_data = True
    t0 = time.time()
    fl = [int(x) for x in str(arg('list')).split(',')]
    for f in fl:
        scene.frame_set(f)
        scene.render.filepath = os.path.join(OUT, f'f{f:04d}.png')
        bpy.ops.render.render(write_still=True)
    print(f'[film] rendered {len(fl)} frames at {RES[0]}x{RES[1]}, {SAMPLES} samples in {time.time() - t0:.0f} s -> {OUT}')
elif arg('stills') and not arg('norender'):
    # the middle frame of each shot, to check the framing quickly
    os.makedirs(OUT, exist_ok=True)
    t0 = time.time()
    for i, sf in enumerate(shot_frames):
        f = (sf['f0'] + sf['f1']) // 2
        scene.frame_set(f)
        scene.camera = next(m.camera for m in scene.timeline_markers if m.frame == sf['f0'])
        scene.render.filepath = os.path.join(OUT, f"still_{i + 1:02d}_{sf['name']}.png")
        bpy.ops.render.render(write_still=True)
    print(f'[film] rendered {len(shot_frames)} stills in {time.time() - t0:.0f} s -> {OUT}')
elif not arg('norender'):
    if arg('frames'):
        f0, f1 = (int(x) for x in str(arg('frames')).split(','))
    elif NAMED:
        f0, f1 = min(sf['f0'] for sf in shot_frames), max(sf['f1'] for sf in shot_frames)
    elif arg('shot'):
        sf = shot_frames[int(arg('shot')) - 1]
        f0, f1 = sf['f0'], sf['f1']
    else:
        f0, f1 = 1, N_FRAMES
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, 'shots.json'), 'w') as fh:
        json.dump({'fps': FPS, 'shots': shot_frames}, fh, indent=1)
    scene.frame_start, scene.frame_end = f0, f1
    scene.frame_step = int(arg('step', 1))
    if arg('keep'):                      # a render taken up again: the frames already written are kept
        scene.render.use_overwrite = False
    scene.render.use_persistent_data = True
    scene.render.filepath = os.path.join(OUT, 'f####')
    t0 = time.time()
    bpy.ops.render.render(animation=True)
    n = len(range(f0, f1 + 1, scene.frame_step))
    print(f'[film] rendered frames {f0}-{f1} at {RES[0]}x{RES[1]}, {SAMPLES} samples in {time.time() - t0:.0f} s '
          f'({(time.time() - t0) / n:.1f} s per frame) -> {OUT}')
