"""
Prepares the origami paper plane (variant with raised wingtips) for the film.

Source: "#Other - Origami Paper Plane" by SH3D | KUB (@itskub), Sketchfab, CC BY 4.0
(assets-src/sources/other-origami-paper-plane/source/Paper_Plane.fbx). The file holds four
variants; the one chosen by the user is "Plane003" (pointed nose, wingtips folded up).

- keeps Plane003 only, applies its transforms
- orients it like the other models: nose towards Blender -Y (glTF +Z), up +Z
- scales it to 0.28 m long, origin at the centre of its bounding box
- drops the file's custom normals (they fight the faces in a path tracer) and shades it
  smooth with sharp edges above 30 degrees: the folds are modelled, rounded, in the mesh
- exports public/models/paper_plane_origami.glb and saves assets-src/blender/paper_plane_origami.blend

Usage: Blender -b -Y --factory-startup --python tools/blender/prepare_origami_plane.py
"""
import bpy
import bmesh
import math
import os
from mathutils import Matrix, Vector

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
SRC = os.path.join(ROOT, 'assets-src/sources/other-origami-paper-plane/source/Paper_Plane.fbx')
LENGTH = 0.28

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=SRC)
keep = bpy.data.objects['Plane003']
for o in list(bpy.data.objects):
    if o is not keep:
        bpy.data.objects.remove(o, do_unlink=True)
o = keep
o.name = o.data.name = 'PaperPlane'

# bake the world matrix into the mesh
me = o.data
me.transform(o.matrix_world)
o.matrix_world = Matrix.Identity(4)

# nose: the narrow end of the long axis (here +X) -> -Y ; up stays +Z
vs = [v.co for v in me.vertices]
lo = Vector((min(v.x for v in vs), min(v.y for v in vs), min(v.z for v in vs)))
hi = Vector((max(v.x for v in vs), max(v.y for v in vs), max(v.z for v in vs)))
span = lambda sel: (lambda ys: max(ys) - min(ys))([v.y for v in vs if sel(v)])
nose_plus_x = span(lambda v: v.x > hi.x - 0.15 * (hi.x - lo.x)) < span(lambda v: v.x < lo.x + 0.15 * (hi.x - lo.x))
rot = Matrix.Rotation(math.radians(-90 if nose_plus_x else 90), 4, 'Z')
centre = (lo + hi) / 2
k = LENGTH / (hi.x - lo.x)
me.transform(Matrix.Scale(k, 4) @ rot @ Matrix.Translation(-centre))

# normals from the geometry
with bpy.context.temp_override(object=o, active_object=o, selected_objects=[o], selected_editable_objects=[o]):
    bpy.ops.mesh.customdata_custom_splitnormals_clear()
bm = bmesh.new()
bm.from_mesh(me)
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
bm.to_mesh(me)
bm.free()
me.shade_smooth()
me.set_sharp_from_angle(angle=math.radians(30))
me.materials.clear()

vs = [v.co for v in me.vertices]
dims = [max(v[i] for v in vs) - min(v[i] for v in vs) for i in range(3)]
nose_y = min(v.y for v in vs)
print(f'[origami] {len(me.polygons)} faces, size {dims[0]:.3f} x {dims[1]:.3f} x {dims[2]:.3f} m (span, length, height), nose at y {nose_y:.3f}')

out = os.path.join(ROOT, 'public/models/paper_plane_origami.glb')
bpy.ops.export_scene.gltf(filepath=out, export_format='GLB', export_normals=True, export_texcoords=True,
                          export_materials='NONE', export_apply=True)
blend = os.path.join(ROOT, 'assets-src/blender/paper_plane_origami.blend')
bpy.ops.wm.save_as_mainfile(filepath=blend)
print('[origami] exported', out, 'and saved', blend)
