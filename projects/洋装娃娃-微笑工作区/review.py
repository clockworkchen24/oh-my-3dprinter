import math
from pathlib import Path
import sys

import bpy
from mathutils import Vector


args = sys.argv[sys.argv.index("--") + 1 :]
source, folder = map(Path, args[:2])
prefix = args[2]
view_set = args[3]
front = float(args[4]) if len(args) > 4 else 0

bpy.ops.wm.read_factory_settings(use_empty=True)
assert bpy.ops.import_scene.gltf(filepath=str(source)) == {"FINISHED"}
scene = bpy.context.scene
mesh_objects = [obj for obj in scene.objects if obj.type == "MESH"]
for obj in mesh_objects:
    print("SCENE", obj.name, len(obj.data.vertices), len(obj.data.polygons), tuple(obj.dimensions), list(obj.data.materials), flush=True)
    for material in obj.data.materials:
        texture = next(node for node in material.node_tree.nodes if node.type == "TEX_IMAGE")
        material.node_tree.nodes.active = texture
        print("IMAGE", texture.image.size[:], texture.image.packed_file is not None, flush=True)

camera_data = bpy.data.cameras.new("ReviewCamera")
camera_data.type = "ORTHO"
camera_data.clip_end = 8
camera = bpy.data.objects.new("ReviewCamera", camera_data)
scene.collection.objects.link(camera)
scene.camera = camera
scene.render.engine = "BLENDER_WORKBENCH"
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "PNG"
scene.view_settings.view_transform = "Standard"
scene.view_settings.look = "None"
scene.display.render_aa = "16"
shading = scene.display.shading
shading.type = "SOLID"
shading.light = "FLAT"
shading.color_type = "TEXTURE"
shading.show_shadows = False
shading.show_cavity = False
shading.show_specular_highlight = False
shading.show_object_outline = False
shading.background_type = "WORLD"
scene.world = bpy.data.worlds.new("ReviewBackground")
scene.world.color = (0.13, 0.13, 0.13)


def render(suffix, center, angle, frame, resolution, elevation=0, clay=False):
    radians = math.radians(angle)
    direction = Vector((math.sin(radians), -math.cos(radians), math.tan(math.radians(elevation))))
    target = Vector(center)
    camera.location = target + direction.normalized() * 2
    camera.rotation_euler = (-direction).to_track_quat("-Z", "Y").to_euler()
    camera_data.ortho_scale = frame
    scene.render.resolution_x, scene.render.resolution_y = resolution
    shading.light = "STUDIO" if clay else "FLAT"
    shading.color_type = "SINGLE" if clay else "TEXTURE"
    shading.single_color = (0.70, 0.66, 0.62)
    out = folder / f"{prefix}-{suffix}.png"
    scene.render.filepath = str(out)
    print("RENDER", suffix, center, angle, frame, resolution, flush=True)
    assert bpy.ops.render.render(write_still=True) == {"FINISHED"}


if view_set == "inspect":
    for angle in (0, 90, 180, 270):
        render(f"orbit-{angle}", (0, 0, 0.49), angle, 1.07, (500, 660))
    render("head", (0, 0, 0.79), front, 0.40, (850, 850))
else:
    center = tuple(map(float, args[5:8]))
    frame = float(args[8])
    render("face", center, front, frame, (850, 850))
    if view_set in {"final", "before"}:
        render("three-quarter", center, front + 27, frame * 1.06, (720, 720))
        render("full", (0, 0, 0.49), front, 1.075, (520, 730))
    if view_set in {"final", "clay"}:
        render("clay", center, front - 24, frame, (720, 720), clay=True)
