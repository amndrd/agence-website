"""Prepare the F-22 from the Sketchfab "Free Fighter Jet Collection" for the web.

- keeps only the flight configuration (airframe, canopy, cockpit, gear doors closed)
- orients it: nose -> Blender -Y (glTF/three.js +Z), up -> +Z, origin at centre
- scales it to real size (18.9 m long, 1 unit = 1 m)
- makes a clean non-overlapping UV map and bakes ambient occlusion into it
- exports public/models/jet.glb + public/models/jet_ao.png
- saves assets-src/blender/jet_prepared.blend so it can be opened in Blender

Run from the project root:
  blender -b -Y --factory-startup assets-src/sources/free-fighter-jet-collection-low-poly/source/LowPoly1.blend \
          --python tools/blender/prepare_f22.py -- [ao_size] [ao_samples] [ao_distance_m]
"""
import bpy, bmesh, sys, os, math, json
from mathutils import Vector, Matrix

args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
AO_SIZE = int(args[0]) if len(args) > 0 else 2048
AO_SAMPLES = int(args[1]) if len(args) > 1 else 256
AO_DIST = float(args[2]) if len(args) > 2 else 1.2
ROOT = os.getcwd()
OUT_MODELS = os.path.join(ROOT, "public", "models")
OUT_BLEND = os.path.join(ROOT, "assets-src", "blender", "jet_prepared.blend")
os.makedirs(OUT_MODELS, exist_ok=True)
os.makedirs(os.path.dirname(OUT_BLEND), exist_ok=True)

PREFIX = "F-22"
PARTS = {"Airframe": "Body", "LandingOff": "Body", "Canopy": "Canopy", "Cockpit": "Cockpit"}
LENGTH_M = 18.9

scene = bpy.context.scene

# ---------------------------------------------------------------- keep parts
keep = []
for ob in list(scene.objects):
    part = ob.name[len(PREFIX):] if ob.name.startswith(PREFIX) else None
    if ob.type == "MESH" and part in PARTS:
        keep.append(ob)
    else:
        bpy.data.objects.remove(ob, do_unlink=True)

# bake each object's world matrix into its mesh
for ob in keep:
    ob.data.transform(ob.matrix_world)
    ob.matrix_world = Matrix.Identity(4)

airframe = next(o for o in keep if o.name.endswith("Airframe"))
canopy = next(o for o in keep if o.name.endswith("Canopy"))
co = [v.co.copy() for v in airframe.data.vertices]
lo = Vector((min(c.x for c in co), min(c.y for c in co), min(c.z for c in co)))
hi = Vector((max(c.x for c in co), max(c.y for c in co), max(c.z for c in co)))
dims = hi - lo
center = (lo + hi) / 2
axis = max(range(3), key=lambda i: dims[i])  # longitudinal axis

# nose = the end whose last 8 % of length is narrowest
def span_near(end_val, sign):
    lat = [i for i in range(3) if i != axis]
    sel = [c for c in co if (c[axis] - end_val) * sign >= 0]
    return max(max(c[lat[0]] for c in sel) - min(c[lat[0]] for c in sel),
               max(c[lat[1]] for c in sel) - min(c[lat[1]] for c in sel))
cut = dims[axis] * 0.08
span_hi = span_near(hi[axis] - cut, 1)
span_lo = span_near(lo[axis] + cut, -1)
nose_dir = Vector((0, 0, 0)); nose_dir[axis] = 1.0 if span_hi < span_lo else -1.0

# up = the side where the canopy sits
can_c = sum((v.co for v in canopy.data.vertices), Vector()) / len(canopy.data.vertices)
rel = can_c - center
up_axis = max((i for i in range(3) if i != axis), key=lambda i: abs(rel[i]))
up_dir = Vector((0, 0, 0)); up_dir[up_axis] = 1.0 if rel[up_axis] > 0 else -1.0
print("nose dir", tuple(nose_dir), "up dir", tuple(up_dir), "dims", tuple(round(d, 1) for d in dims))

# build rotation: nose -> -Y, up -> +Z
side = nose_dir.cross(up_dir)
src = Matrix((nose_dir, up_dir, side)).transposed()            # columns = source basis
dst_nose, dst_up = Vector((0, -1, 0)), Vector((0, 0, 1))
dst = Matrix((dst_nose, dst_up, dst_nose.cross(dst_up))).transposed()
rot = (dst @ src.inverted()).to_4x4()
s = LENGTH_M / dims[axis]
T = Matrix.Diagonal((s, s, s, 1)) @ rot @ Matrix.Translation(-center)
for ob in keep:
    ob.data.transform(T)
    ob.data.update()

# the closed gear/bay doors sit exactly on the airframe skin: push them out by a few
# millimetres so they don't z-fight and don't bake as fully occluded (black)
for ob in keep:
    if ob.name.endswith("LandingOff"):
        bm = bmesh.new(); bm.from_mesh(ob.data)
        bm.normal_update()
        for v in bm.verts:
            v.co += v.normal * 0.006
        bm.to_mesh(ob.data); bm.free(); ob.data.update()

# ---------------------------------------------------------------- join into parts
def join(objs, name):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    if len(objs) > 1:
        bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active
    ob.name = name; ob.data.name = name
    return ob

groups = {}
for ob in keep:
    groups.setdefault(PARTS[ob.name[len(PREFIX):]], []).append(ob)
parts = {name: join(objs, name) for name, objs in groups.items()}
for ob in parts.values():
    for slot in ob.material_slots:
        slot.material = None
    ob.data.materials.clear()

# ---------------------------------------------------------------- remove hidden doubled skin
# Some panels of the source mesh are doubled by a second, coplanar surface a few mm
# above them. The hidden one bakes black and z-fights: delete faces covered that way.
from mathutils.bvhtree import BVHTree
body = parts["Body"]
bm = bmesh.new(); bm.from_mesh(body.data); bm.normal_update()
bm.faces.ensure_lookup_table()
bvh = BVHTree.FromBMesh(bm)
covered = []
for f in bm.faces:
    n = f.normal
    if n.length < 0.5:
        continue
    p = f.calc_center_median() + n * 0.0005
    loc, hit_n, idx, dist = bvh.ray_cast(p, n, 0.02)
    if loc is not None and idx != f.index and abs(hit_n.dot(n)) > 0.95:
        covered.append(f)
print("covered (hidden doubled) faces removed:", len(covered))
bmesh.ops.delete(bm, geom=covered, context="FACES")

# Some skin faces point inward: the renderer culls them and shows the dark inside of
# the hull instead. Flip every face whose front side is enclosed while its back side
# opens to the outside (tested with a few rays per side).
import random
random.seed(7)
bm.faces.ensure_lookup_table(); bm.normal_update()
bvh = BVHTree.FromBMesh(bm)
def escape(p, n, k=6):
    free = 0
    for i in range(k):
        d = n if i == 0 else (n + Vector((random.uniform(-1, 1), random.uniform(-1, 1), random.uniform(-1, 1))) * 0.6).normalized()
        if d.dot(n) <= 0.05:
            d = n
        if bvh.ray_cast(p + d * 0.002, d, 40.0)[0] is None:
            free += 1
    return free / k
flip = []
for f in bm.faces:
    n = f.normal
    if n.length < 0.5:
        continue
    c = f.calc_center_median()
    out_front = escape(c, n)
    if out_front >= 0.34:
        continue
    if escape(c, -n) >= 0.5:
        flip.append(f)
for f in flip:
    f.normal_flip()
print("inward-facing skin faces flipped:", len(flip))

# Interior faces (inside the hull, never visible) only waste texture space and bake
# black, which bleeds onto visible panels: delete every face that no ray from its
# front side can leave the aircraft.
bm.normal_update()
bvh = BVHTree.FromBMesh(bm)
def any_escape(p, n, k=28):
    for i in range(k):
        if i == 0:
            d = n
        else:
            r = Vector((random.gauss(0, 1), random.gauss(0, 1), random.gauss(0, 1))).normalized()
            d = (r if r.dot(n) > 0 else -r)
        if bvh.ray_cast(p + n * 0.002, d, 60.0)[0] is None:
            return True
    return False
hidden = [f for f in bm.faces if f.normal.length > 0.5 and not any_escape(f.calc_center_median(), f.normal)]
print("interior faces removed:", len(hidden))
bmesh.ops.delete(bm, geom=hidden, context="FACES")
loose = [v for v in bm.verts if not v.link_faces]
bmesh.ops.delete(bm, geom=loose, context="VERTS")
bm.to_mesh(body.data); bm.free(); body.data.update()

# The imported custom normals no longer match the flipped faces: rebuild clean
# shading (smooth curves, crisp chines/edges above 35 degrees).
for ob in parts.values():
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    if ob.data.has_custom_normals:
        bpy.ops.mesh.customdata_custom_splitnormals_clear()
    ob.data.shade_smooth()
    ob.data.set_sharp_from_angle(angle=math.radians(35))

# ---------------------------------------------------------------- fresh UVs on the body
bpy.ops.object.select_all(action="DESELECT")
body.select_set(True)
bpy.context.view_layer.objects.active = body
while body.data.uv_layers:
    body.data.uv_layers.remove(body.data.uv_layers[0])
body.data.uv_layers.new(name="UVMap")
bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.mesh.select_all(action="SELECT")
bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.004, area_weight=0.0,
                         correct_aspect=True, scale_to_bounds=False)
bpy.ops.object.mode_set(mode="OBJECT")

# ---------------------------------------------------------------- bake AO (Cycles)
try:
    scene.render.engine = "CYCLES"
except TypeError as e:
    print("engine error", e)
try:
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "METAL"
    prefs.get_devices()
    for d in prefs.devices:
        d.use = True
    scene.cycles.device = "GPU"
except Exception as e:
    print("GPU setup failed, CPU bake:", e)
scene.cycles.samples = AO_SAMPLES
scene.world = scene.world or bpy.data.worlds.new("World")
scene.world.light_settings.distance = AO_DIST  # metres: local contact shadows only

img = bpy.data.images.new("jet_ao", AO_SIZE, AO_SIZE, alpha=False, float_buffer=False)
img.colorspace_settings.name = "Non-Color"
mat = bpy.data.materials.new("BakeBody")
mat.use_nodes = True
nt = mat.node_tree
tex = nt.nodes.new("ShaderNodeTexImage"); tex.image = img
nt.nodes.active = tex
body.data.materials.append(mat)
bpy.ops.object.select_all(action="DESELECT")
body.select_set(True)
bpy.context.view_layer.objects.active = body
scene.render.bake.margin = 16
scene.render.bake.use_clear = True
bpy.ops.object.bake(type="AO")
ao_png = os.path.join(OUT_MODELS, "jet_ao.png")
img.filepath_raw = ao_png
img.file_format = "PNG"
img.save()
print("baked AO ->", ao_png)

# ---------------------------------------------------------------- reference points for the web side
def extreme(ob, key):
    return max((v.co for v in ob.data.vertices), key=key).copy()
pts = {
    "length": LENGTH_M,
    "wingtipLeft": list(extreme(body, lambda c: -c.x)),
    "wingtipRight": list(extreme(body, lambda c: c.x)),
    "tail": list(extreme(body, lambda c: c.y)),
    "nose": list(extreme(body, lambda c: -c.y)),
}
# Blender (x, y, z) -> glTF (x, z, -y)
to_gltf = lambda v: [round(v[0], 4), round(v[2], 4), round(-v[1], 4)]
pts = {k: (to_gltf(v) if isinstance(v, list) else v) for k, v in pts.items()}
with open(os.path.join(OUT_MODELS, "jet_points.json"), "w") as f:
    json.dump(pts, f, indent=2)
print("points", pts)

# ---------------------------------------------------------------- export
body.data.materials.clear()
bpy.ops.object.select_all(action="DESELECT")
for ob in parts.values():
    ob.select_set(True)
    print(f"part {ob.name}: verts={len(ob.data.vertices)} faces={len(ob.data.polygons)} dims={tuple(round(d, 2) for d in ob.dimensions)}")
glb = os.path.join(OUT_MODELS, "jet.glb")
kw = dict(filepath=glb, export_format="GLB", use_selection=True, export_apply=True,
          export_texcoords=True, export_normals=True, export_yup=True, export_animations=False)
try:
    bpy.ops.export_scene.gltf(**kw, export_materials="NONE")
except TypeError:
    bpy.ops.export_scene.gltf(**kw)
print("exported ->", glb, os.path.getsize(glb), "bytes")

img.pack()
body.data.materials.append(mat)
bpy.ops.wm.save_as_mainfile(filepath=OUT_BLEND, compress=True)
print("saved ->", OUT_BLEND)
