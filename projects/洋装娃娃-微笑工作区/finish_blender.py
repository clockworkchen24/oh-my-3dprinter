import json
import math
from pathlib import Path
import sys

import bpy
from mathutils import Vector
import numpy as np


source, smile, output, qa_tools = map(Path, sys.argv[sys.argv.index("--") + 1 :])
sys.path.insert(0, str(qa_tools))
import qa_check


def import_model(path):
    scene = bpy.context.scene
    prior = set(scene.objects)
    assert bpy.ops.import_scene.gltf(filepath=str(path)) == {"FINISHED"}
    obj, = [item for item in scene.objects if item.type == "MESH" and item not in prior]
    print("Mesh", obj.name, len(obj.data.vertices), len(obj.data.polygons), tuple(obj.dimensions), flush=True)
    return obj


def vertex_coords(mesh):
    coords = np.empty(len(mesh.vertices) * 3, dtype=np.float32)
    mesh.vertices.foreach_get("co", coords)
    return coords


def audit(obj):
    return qa_check.run(objects=[obj.name], profile="render", no_modifiers=True, uv=False)


bpy.ops.wm.read_factory_settings(use_empty=True)
original = import_model(source)
reference = vertex_coords(original.data)
updated = import_model(smile)
changed = vertex_coords(updated.data)
different = np.any(reference.reshape(-1, 3) != changed.reshape(-1, 3), axis=1)
assert 1000 < different.sum() < 3000 and np.max(abs(reference - changed)) < 0.01
for obj in (original, updated):
    material, = obj.data.materials
    tex, = [node for node in material.node_tree.nodes if node.type == "TEX_IMAGE"]
    assert tex.image.packed_file and tuple(tex.image.size) == (4096, 4096)
    assert not any(is_error for is_error, _ in qa_check._material_issues(obj))

original.name = "DollOriginal"
updated.name = "DollSmile"
basis = updated.shape_key_add(name="Basis", from_mix=False)
key = updated.shape_key_add(name="Smile", from_mix=False)
basis.data.foreach_set("co", reference)
key.value = 1.0
updated.active_shape_key_index = 1
bpy.context.view_layer.update()
evaluated = updated.evaluated_get(bpy.context.evaluated_depsgraph_get())
evaluated_mesh = evaluated.to_mesh()
assert np.allclose(vertex_coords(evaluated_mesh), changed, rtol=0, atol=1e-7)
evaluated.to_mesh_clear()

scene = bpy.context.scene
backup = bpy.data.collections.new("SourceForAudit")
for collection in list(original.users_collection):
    collection.objects.unlink(original)
backup.objects.link(original)

bpy.context.view_layer.objects.active = updated
updated.select_set(True)
for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type == "VIEW_3D":
            space = area.spaces.active
            space.region_3d.view_location = (0, 0, 0.49)
            space.region_3d.view_distance = 1.55
            angle = math.radians(72)
            look = Vector((-math.sin(angle), math.cos(angle), -0.05))
            space.region_3d.view_rotation = look.to_track_quat("-Z", "Y")
            space.region_3d.view_perspective = "ORTHO"
            space.shading.type = "SOLID"
            space.shading.light = "FLAT"
            space.shading.color_type = "TEXTURE"
            space.overlay.show_floor = False
            space.overlay.show_axis_x = False
            space.overlay.show_axis_y = False

bpy.context.preferences.filepaths.save_version = 0
assert not output.exists()
assert bpy.ops.wm.save_as_mainfile(filepath=str(output), compress=True) == {"FINISHED"}

scene.collection.children.link(backup)
updated.shape_key_clear()
updated.data.vertices.foreach_set("co", changed)
updated.data.update()
for obj in (original, updated):
    print("Starting QA", obj.name, flush=True)
    print("QA " + obj.name + " " + json.dumps(audit(obj)), flush=True)
