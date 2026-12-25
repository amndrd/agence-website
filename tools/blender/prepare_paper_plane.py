"""Prepare the simple Sketchfab paper plane (Marcy_BeamNG_Lover, CC BY 4.0) for the web.

- orients it: nose -> Blender -Y (glTF/three.js +Z), wings up (+Z), origin at centre
- scales it to a real A4 dart (0.28 m long, 1 unit = 1 m)
- exports public/models/paper_plane.glb

Run from the project root:
  blender -b -Y --factory-startup --python tools/blender/prepare_paper_plane.py
"""
import bpy, bmesh, os
from mathutils import Vector, Matrix

ROOT = os.getcwd()
SRC = os.path.join(ROOT, "assets-src", "sources", "paper-plane", "source", "ImageToStl_com_paper_plane.glb")
OUT = os.path.join(ROOT, "public", "models", "paper_plane.glb")
LENGTH_M = 0.28

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=SRC)
meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
for o in meshes:
    o.data.transform(o.matrix_world)
for o in list(bpy.context.scene.objects):
    if o.type != "MESH":
        bpy.data.objects.remove(o, do_unlink=True)
for o in meshes:
    o.parent = None
    o.matrix_world = Matrix.Identity(4)
bpy.ops.object.select_all(action="DESELECT")
for o in meshes:
    o.select_set(True)
bpy.context.view_layer.objects.active = meshes[0]
if len(meshes) > 1:
    bpy.ops.object.join()
ob = bpy.context.view_layer.objects.active
ob.name = ob.data.name = "PaperPlane"

co = [v.co.copy() for v in ob.data.vertices]
lo = Vector(map(min, *co)); hi = Vector(map(max, *co))
dims = hi - lo; center = (lo + hi) / 2
axis = max(range(3), key=lambda i: dims[i])
others = [i for i in range(3) if i != axis]

def lateral_span(sel):
    return max(max(c[i] for c in sel) - min(c[i] for c in sel) for i in others) if sel else 0

cut = dims[axis] * 0.15
span_hi = lateral_span([c for c in co if c[axis] >= hi[axis] - cut])
span_lo = lateral_span([c for c in co if c[axis] <= lo[axis] + cut])
nose = Vector((0, 0, 0)); nose[axis] = 1.0 if span_hi < span_lo else -1.0

# up axis: of the two lateral axes, the shorter one is the height; wings are where the span is widest
h_axis = min(others, key=lambda i: dims[i])
s_axis = next(i for i in others if i != h_axis)
top = [c for c in co if c[h_axis] >= hi[h_axis] - dims[h_axis] * 0.25]
bot = [c for c in co if c[h_axis] <= lo[h_axis] + dims[h_axis] * 0.25]
span = lambda sel: max(c[s_axis] for c in sel) - min(c[s_axis] for c in sel)
up = Vector((0, 0, 0)); up[h_axis] = 1.0 if span(top) > span(bot) else -1.0
print("dims", tuple(round(d, 3) for d in dims), "nose", tuple(nose), "up", tuple(up))

src = Matrix((nose, up, nose.cross(up))).transposed()
dn, du = Vector((0, -1, 0)), Vector((0, 0, 1))
dst = Matrix((dn, du, dn.cross(du))).transposed()
s = LENGTH_M / dims[axis]
ob.data.transform(Matrix.Diagonal((s, s, s, 1)) @ (dst @ src.inverted()).to_4x4() @ Matrix.Translation(-center))

# crisp folds: merge duplicates, flat shading
bm = bmesh.new(); bm.from_mesh(ob.data)
bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
bm.to_mesh(ob.data); bm.free()
for p in ob.data.polygons:
    p.use_smooth = False
ob.data.materials.clear()
print("faces", len(ob.data.polygons), "verts", len(ob.data.vertices), "dims", tuple(round(d, 3) for d in ob.dimensions))

bpy.ops.object.select_all(action="DESELECT"); ob.select_set(True)
bpy.ops.export_scene.gltf(filepath=OUT, export_format="GLB", use_selection=True, export_apply=True,
                          export_normals=True, export_texcoords=False, export_materials="NONE", export_animations=False)
print("exported ->", OUT, os.path.getsize(OUT), "bytes")
