import math
from pathlib import Path
import sys

import bpy
from mathutils import Vector


def render(scene, shading, output, center, yaw, pitch, frame, resolution, clay=False):
    yaw, pitch = map(math.radians, (yaw, pitch))
    eye = Vector((math.sin(yaw) * math.cos(pitch), -math.cos(yaw) * math.cos(pitch), math.sin(pitch)))
    scene.camera.location = Vector(center) + eye * 2
    scene.camera.rotation_euler = (-eye).to_track_quat("-Z", "Y").to_euler()
    scene.camera.data.ortho_scale = frame
    scene.render.resolution_x, scene.render.resolution_y = resolution
    scene.render.filepath = str(output)
    shading.light = "STUDIO" if clay else "FLAT"
    shading.color_type = "SINGLE" if clay else "TEXTURE"
    print("VIEW", output.name, center, frame, flush=True)
    assert bpy.ops.render.render(write_still=True) == {"FINISHED"}


def setup(source):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    assert bpy.ops.import_scene.gltf(filepath=str(source)) == {"FINISHED"}
    scene = bpy.context.scene
    obj, = [item for item in scene.objects if item.type == "MESH"]
    material, = obj.data.materials
    texture, = [node for node in material.node_tree.nodes if node.type == "TEX_IMAGE"]
    assert texture.image.packed_file
    material.node_tree.nodes.active = texture
    print("MESH", len(obj.data.vertices), len(obj.data.polygons), tuple(obj.dimensions), tuple(texture.image.size), flush=True)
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
    shading.single_color = (0.70, 0.66, 0.62)
    shading.show_shadows = False
    shading.show_cavity = False
    shading.show_specular_highlight = False
    shading.show_object_outline = False
    shading.background_type = "WORLD"
    scene.world = bpy.data.worlds.new("ReviewBackground")
    scene.world.color = (0.13, 0.13, 0.13)
    return scene, shading


def main():
    args = sys.argv[sys.argv.index("--") + 1 :]
    source, folder = map(Path, args[:2])
    prefix = args[2]
    scene, shading = setup(source)
    center = (0.115, -0.036, 0.72)

    def view(label, target, angle, tilt, scale, size, clay=False):
        render(scene, shading, folder / f"{prefix}-{label}.png", target, angle, tilt, scale, size, clay=clay)

    view("face", center, 98, 5, 0.28, (900, 900))
    view("near", center, 119, 7, 0.28, (760, 760))
    view("opposite", center, 77, 13, 0.29, (760, 760))
    view("clay", center, 108, 5, 0.23, (760, 760), clay=True)
    view("full", (0, 0, 0.49), 98, 2, 1.09, (624, 780))


if __name__ == "__main__":
    main()
