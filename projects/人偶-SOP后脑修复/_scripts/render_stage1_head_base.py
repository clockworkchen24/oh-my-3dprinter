"""Stage 1 helper: isolate a clean Portrait Bust (head + full bob hair + purple hat + collar,
with chair automatically dropped via connected-component flood-fill above z=0.632) in memory
(read-only on source .blend), and render true horizontal orthographic 4-view turnaround baselines
with flat even studio lighting on a neutral light-grey background (#D9D9D9).
"""

from collections import deque
import math
from pathlib import Path
import sys

import bmesh
import bpy
from mathutils import Vector
import numpy as np


def isolate_bust_copy(src_obj: bpy.types.Object) -> bpy.types.Object:
    """Duplicate SM_TeaDollSmile in memory, bisect cleanly at z=0.632, cap bottom,
    and keep only the head+collar island (dropping the disconnected chair crest!).
    """
    depsgraph = bpy.context.evaluated_depsgraph_get()
    eval_obj = src_obj.evaluated_get(depsgraph)
    mesh_copy = bpy.data.meshes.new_from_object(eval_obj)
    head_obj = bpy.data.objects.new("HeadBust_Turnaround_Temp", mesh_copy)
    head_obj.matrix_world = src_obj.matrix_world.copy()
    bpy.context.scene.collection.objects.link(head_obj)
    src_obj.hide_render = True
    src_obj.hide_viewport = True

    bm = bmesh.new()
    bm.from_mesh(mesh_copy)

    # First sever the chair crest bridge behind the nape (xf < -0.168 and z < 0.660)
    PIVOT_XY = np.array([-0.047, -0.019], dtype=np.float32)
    FRONT_XY = np.array([0.99026807, 0.13917310], dtype=np.float32)
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    coords = np.array([v.co[:] for v in bm.verts], dtype=np.float32)
    xf = (coords[:, :2] - PIVOT_XY) @ FRONT_XY
    chair_bridge = (xf < -0.168) & (coords[:, 2] < 0.660)
    del_faces = [f for f in bm.faces if any(chair_bridge[v.index] for v in f.verts)]
    if del_faces:
        bmesh.ops.delete(bm, geom=del_faces, context="FACES")

    # Clean horizontal bisect at z = 0.605 so full swallowtail purple ribbon tips & collar stay intact!
    geom_all = list(bm.verts) + list(bm.edges) + list(bm.faces)
    bmesh.ops.bisect_plane(
        bm,
        geom=geom_all,
        dist=1e-5,
        plane_co=Vector((0.0, 0.0, 0.605)),
        plane_no=Vector((0.0, 0.0, 1.0)),
        clear_inner=True,   # remove z < 0.605
        clear_outer=False,
    )

    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    # Flood-fill from crown of head (z > 0.90) -> automatically drops disconnected chair crest & arm/cup if separated!
    seed_faces = [f for f in bm.faces if all(v.co.z > 0.90 for v in f.verts)]
    visited = set(seed_faces)
    queue = deque(seed_faces)
    while queue:
        f = queue.popleft()
        for e in f.edges:
            for nf in e.link_faces:
                if nf not in visited:
                    visited.add(nf)
                    queue.append(nf)

    scrap_faces = [f for f in bm.faces if f not in visited]
    if scrap_faces:
        bmesh.ops.delete(bm, geom=scrap_faces, context="FACES")

    loose_verts = [v for v in bm.verts if not v.link_faces]
    if loose_verts:
        bmesh.ops.delete(bm, geom=loose_verts, context="VERTS")

    bm.to_mesh(mesh_copy)
    bm.free()
    mesh_copy.update()
    return head_obj


def setup_flat_turnaround_studio(scene: bpy.types.Scene) -> bpy.types.Object:
    """Configure SOP Stage 1 flat diffuse turnaround lighting & #D9D9D9 solid background."""
    for obj in list(scene.objects):
        if obj.type == "LIGHT":
            obj.hide_render = True
            obj.hide_viewport = True

    for mat in bpy.data.materials:
        if not mat.node_tree:
            continue
        bsdf = next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if bsdf is not None:
            for sock_name, val in [
                ("Specular IOR Level", 0.15),
                ("Coat Weight", 0.0),
                ("Roughness", 0.72),
            ]:
                sock = bsdf.inputs.get(sock_name)
                if sock is not None and not sock.is_linked:
                    sock.default_value = val

    world = bpy.data.worlds.new("Stage1_FlatTurnaround_World")
    scene.world = world
    tree = world.node_tree
    bg_env = next(n for n in tree.nodes if n.type == "BACKGROUND")
    out_world = next(n for n in tree.nodes if n.type == "OUTPUT_WORLD")
    bg_env.inputs["Color"].default_value = (0.92, 0.92, 0.92, 1.0)
    bg_env.inputs["Strength"].default_value = 1.12

    bg_cam = tree.nodes.new("ShaderNodeBackground")
    bg_cam.inputs["Color"].default_value = (0.69, 0.69, 0.69, 1.0)
    bg_cam.inputs["Strength"].default_value = 1.0

    lp = tree.nodes.new("ShaderNodeLightPath")
    mix = tree.nodes.new("ShaderNodeMixShader")
    tree.links.new(lp.outputs["Is Camera Ray"], mix.inputs[0])
    tree.links.new(bg_env.outputs[0], mix.inputs[1])
    tree.links.new(bg_cam.outputs[0], mix.inputs[2])
    tree.links.new(mix.outputs[0], out_world.inputs["Surface"])

    cam_data = bpy.data.cameras.new("TurnaroundOrthoCam")
    cam_data.type = "ORTHO"
    cam_data.clip_start = 0.02
    cam_data.clip_end = 10.0
    cam_obj = bpy.data.objects.new("TurnaroundOrthoCam", cam_data)
    scene.collection.objects.link(cam_obj)
    scene.camera = cam_obj

    scene.render.engine = "CYCLES"
    scene.cycles.samples = 48
    scene.cycles.use_denoising = True
    scene.render.resolution_x = 1024
    scene.render.resolution_y = 1024
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.film_transparent = False

    prefs = bpy.context.preferences.addons["cycles"].preferences
    for backend in ("OPTIX", "CUDA"):
        try:
            prefs.compute_device_type = backend
            devs = prefs.get_devices_for_type(backend)
            if any(d.type == backend for d in devs):
                for d in devs:
                    d.use = d.type == backend
                scene.cycles.device = "GPU"
                break
        except Exception:
            continue

    return cam_obj


def orient_camera(cam_obj: bpy.types.Object, center: Vector, yaw_deg: float, ortho_scale: float) -> None:
    yaw = math.radians(yaw_deg)
    eye = Vector((math.sin(yaw), -math.cos(yaw), 0.0))
    cam_obj.location = center + eye * 2.0
    cam_obj.rotation_euler = (center - cam_obj.location).to_track_quat("-Z", "Y").to_euler()
    cam_obj.data.ortho_scale = ortho_scale


def main() -> None:
    out_dir = Path(sys.argv[sys.argv.index("--") + 1])
    out_dir.mkdir(parents=True, exist_ok=True)

    scene = bpy.context.scene
    src_obj = bpy.data.objects["SM_TeaDollSmile"]
    head_obj = isolate_bust_copy(src_obj)
    cam_obj = setup_flat_turnaround_studio(scene)

    verts = np.array([v.co[:] for v in head_obj.data.vertices], dtype=np.float32)
    vmin = verts.min(axis=0)
    vmax = verts.max(axis=0)
    center = Vector((float((vmin[0] + vmax[0]) * 0.5), float((vmin[1] + vmax[1]) * 0.5), float((vmin[2] + vmax[2]) * 0.5)))
    span = float(max(vmax[0] - vmin[0], vmax[1] - vmin[1], vmax[2] - vmin[2]))
    ortho_scale = span * 1.18

    print(
        f"ISOLATED_BUST verts={len(verts)} faces={len(head_obj.data.polygons)} "
        f"center={[round(c, 4) for c in center]} ortho_scale={ortho_scale:.4f}",
        flush=True,
    )

    views = [
        ("base_head_front", 98.0),
        ("base_head_left", 8.0),
        ("base_head_back_defect", 278.0),
        ("base_head_right", 188.0),
    ]
    for name, yaw in views:
        orient_camera(cam_obj, center, yaw, ortho_scale)
        out_path = out_dir / f"{name}.png"
        scene.render.filepath = str(out_path.resolve())
        res = bpy.ops.render.render(write_still=True)
        assert res == {"FINISHED"}
        print(f"RENDERED {out_path.name}", flush=True)


if __name__ == "__main__":
    main()
