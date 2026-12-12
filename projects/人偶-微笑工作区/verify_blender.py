import json
import math
from pathlib import Path
import sys

import bpy
from mathutils import Vector
import numpy as np


def import_mesh(path):
    previous = set(bpy.context.scene.objects)
    assert bpy.ops.import_scene.gltf(filepath=str(path)) == {"FINISHED"}
    obj, = [item for item in bpy.context.scene.objects if item not in previous and item.type == "MESH"]
    return obj


def coords(mesh):
    result = np.empty(len(mesh.vertices) * 3, dtype=np.float32)
    mesh.vertices.foreach_get("co", result)
    return result


def audit(qa, obj):
    report = qa.run(objects=[obj.name], profile="render", no_modifiers=True, uv=False)
    print("QA", obj.name, json.dumps(report), flush=True)
    assert report["pass"], report["errors"]
    return report["objects"][obj.name]


def main():
    source, final, output, qa_tools = map(Path, sys.argv[sys.argv.index("--") + 1 :])
    sys.path.insert(0, str(qa_tools))
    import qa_check

    bpy.ops.wm.read_factory_settings(use_empty=True)
    original = import_mesh(source)
    edited = import_mesh(final)
    before, after = map(coords, (original.data, edited.data))
    assert np.count_nonzero(np.any(before.reshape(-1, 3) != after.reshape(-1, 3), axis=1)) == 769
    assert len(edited.data.polygons) == 1885665 and original.dimensions == edited.dimensions
    for obj in (original, edited):
        material, = obj.data.materials
        color, = [node for node in material.node_tree.nodes if node.type == "TEX_IMAGE"]
        assert color.image.packed_file and tuple(color.image.size) == (4096, 4096)
        material.node_tree.nodes.active = color
    original.name = "TeaDollOriginal"
    edited.name = "TeaDollSmile"

    basis = edited.shape_key_add(name="Basis", from_mix=False)
    smile = edited.shape_key_add(name="Smile", from_mix=False)
    basis.data.foreach_set("co", before)
    edited.active_shape_key_index = 1
    for value, expected in ((0.0, before), (1.0, after)):
        smile.value = value
        bpy.context.view_layer.update()
        evaluated = edited.evaluated_get(bpy.context.evaluated_depsgraph_get())
        mesh = evaluated.to_mesh()
        assert np.allclose(coords(mesh), expected, rtol=0, atol=1e-7)
        evaluated.to_mesh_clear()

    for collection in list(original.users_collection):
        collection.objects.unlink(original)
    bpy.context.view_layer.objects.active = edited
    edited.select_set(True)
    yaw = math.radians(98)
    look = Vector((-math.sin(yaw), math.cos(yaw), -0.04))
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type == "VIEW_3D":
                space = area.spaces.active
                space.region_3d.view_location = (0, 0, 0.51)
                space.region_3d.view_distance = 1.44
                space.region_3d.view_rotation = look.to_track_quat("-Z", "Y")
                space.region_3d.view_perspective = "ORTHO"
                space.shading.type = "SOLID"
                space.shading.light = "FLAT"
                space.shading.color_type = "TEXTURE"
                space.overlay.show_overlays = False
    bpy.context.preferences.filepaths.save_version = 0
    assert not output.exists()
    assert bpy.ops.wm.save_as_mainfile(filepath=str(output), compress=True) == {"FINISHED"}

    bpy.context.scene.collection.objects.link(original)
    edited.shape_key_clear()
    edited.data.vertices.foreach_set("co", after)
    edited.data.update()
    original_metrics, edited_metrics = (audit(qa_check, item) for item in (original, edited))
    for check in ("nonmanifold_edges", "boundary_edges", "degenerate_faces", "zero_length_edges", "inside_out_islands", "inconsistent_normals_edges"):
        assert edited_metrics[check] <= original_metrics[check], check


if __name__ == "__main__":
    main()
