"""RAVEN-7F spring-piston launcher mechanism — parametric printable parts.

Toy-grade: 26 mm cylinder, 40 mm stroke, ~0.62 J at the muzzle, foam darts only.
Units are millimetres (scene unit scale is set to 0.001).

Run headless:
    blender --background --factory-startup --python mechanism.py

Or inside Blender, exec() this file. Everything lands in collection
RAVEN7F_Mechanism, parented to RV7F_ROOT, plus a preview render.
"""

import math
import os

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

COLL_NAME = "RAVEN7F_Mechanism"
ROOT_NAME = "RV7F_ROOT"
HERE = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else ""
DEG = math.radians

# ---- tuning knobs --------------------------------------------------------- #
CYL_BORE_R = 13.0          # 26.0 inner diameter
CYL_WALL = 3.5
CYL_LEN = 160.0
CYL_BASE = 8.0
PISTON_GAP = 0.15          # radial clearance piston/cylinder
PISTON_LEN = 40.0
ROD_R = 4.0
BARREL_ID = 13.2
BARREL_LEN = 240.0
STROKE = 40.0
AXIS_Z = 30.0              # bore centreline height
COCKED = True              # build in the cocked state so the sear engages

PISTON_FRONT = 155.0 - (STROKE if COCKED else 0.0)
ROD_LEN = 130.0
ROD_X0 = PISTON_FRONT - PISTON_LEN - ROD_LEN


# --------------------------------------------------------------------------- #
# materials
# --------------------------------------------------------------------------- #

def _set(bsdf, names, value):
    for name in names:
        sock = bsdf.inputs.get(name)
        if sock is not None:
            sock.default_value = value
            return


def material(name, color, metallic, roughness, emission=None, strength=0.0):
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf is None:
        return mat
    _set(bsdf, ["Base Color"], (*color, 1.0))
    _set(bsdf, ["Metallic"], metallic)
    _set(bsdf, ["Roughness"], roughness)
    if emission:
        _set(bsdf, ["Emission Color", "Emission"], (*emission, 1.0))
        _set(bsdf, ["Emission Strength"], strength)
    return mat


def build_materials():
    return {
        "graphite": material("RV7F_Graphite", (0.032, 0.034, 0.038), 0.80, 0.45),
        "olive": material("RV7F_Olive", (0.115, 0.140, 0.080), 0.15, 0.66),
        "steel": material("RV7F_Steel", (0.520, 0.545, 0.580), 0.55, 0.32),
        "rubber": material("RV7F_Rubber", (0.020, 0.020, 0.022), 0.00, 0.92),
        "amber": material("RV7F_Amber", (0.900, 0.360, 0.040), 0.00, 0.30,
                          emission=(1.0, 0.42, 0.06), strength=4.0),
    }


# --------------------------------------------------------------------------- #
# geometry helpers
# --------------------------------------------------------------------------- #

def _orient(bm):
    """Flip the whole shell if its signed volume came out negative."""
    volume = 0.0
    for face in bm.faces:
        verts = face.verts
        for i in range(1, len(verts) - 1):
            volume += verts[0].co.dot(verts[i].co.cross(verts[i + 1].co))
    if volume < 0.0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces)


def _finish(bm, name, mat, coll, bevel=0.0, smooth=False):
    _orient(bm)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    if smooth:
        for poly in mesh.polygons:
            poly.use_smooth = True
    obj = bpy.data.objects.new(name, mesh)
    coll.objects.link(obj)
    if mat:
        mesh.materials.append(mat)
    if bevel > 0:
        mod = obj.modifiers.new("Bevel", "BEVEL")
        mod.width = bevel
        mod.segments = 2
        mod.limit_method = "ANGLE"
        mod.angle_limit = DEG(40)
        mod.use_clamp_overlap = True
    return obj


def lathe_x(name, profile, x0, y, z, mat, coll, segments=64, smooth=True, bevel=0.0):
    """Revolve a closed (radius, axial) profile, ring by ring, around +X."""
    bm = bmesh.new()
    rings = []
    for r, t in profile:
        if r <= 1e-6:
            rings.append([bm.verts.new((t, 0.0, 0.0))] * segments)
        else:
            ring = []
            for i in range(segments):
                a = math.tau * i / segments
                ring.append(bm.verts.new((t, r * math.cos(a), r * math.sin(a))))
            rings.append(ring)
    count = len(rings)
    for k in range(count):
        ring_a = rings[k]
        ring_b = rings[(k + 1) % count]
        for i in range(segments):
            j = (i + 1) % segments
            corner = []
            for v in (ring_a[i], ring_a[j], ring_b[j], ring_b[i]):
                if v not in corner:
                    corner.append(v)
            if len(corner) >= 3:
                try:
                    bm.faces.new(corner)
                except ValueError:
                    pass
    matrix = Matrix.Translation(Vector((x0, y, z)))
    bmesh.ops.transform(bm, matrix=matrix, verts=bm.verts)
    return _finish(bm, name, mat, coll, bevel, smooth)


def _vert(bm, u, v, axis, w):
    if axis == "X":
        return bm.verts.new((w, u, v))
    if axis == "Y":
        return bm.verts.new((u, w, v))
    return bm.verts.new((u, v, w))


def prism(name, poly, axis, center, thickness, mat, coll, bevel=0.0):
    half = thickness * 0.5
    bm = bmesh.new()
    lo = [_vert(bm, u, v, axis, center - half) for u, v in poly]
    hi = [_vert(bm, u, v, axis, center + half) for u, v in poly]
    bm.faces.new(lo)
    bm.faces.new(list(reversed(hi)))
    count = len(poly)
    for i in range(count):
        j = (i + 1) % count
        bm.faces.new((lo[i], lo[j], hi[j], hi[i]))
    return _finish(bm, name, mat, coll, bevel, False)


def box(name, size, loc, rot, mat, coll, bevel=1.2):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=Vector(size), verts=bm.verts)
    matrix = Matrix.Translation(Vector(loc)) @ Euler(rot, "XYZ").to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=matrix, verts=bm.verts)
    return _finish(bm, name, mat, coll, bevel, False)


def arc_ring(name, inner, outer, start_deg, end_deg, width, x0, y, z,
             mat, coll, segments=64):
    """Band between two angles, axis along X, extruded over `width`."""
    a0 = DEG(start_deg)
    a1 = DEG(end_deg)
    outer_pts, inner_pts = [], []
    for i in range(segments + 1):
        a = a0 + (a1 - a0) * i / segments
        outer_pts.append((y + outer * math.cos(a), z + outer * math.sin(a)))
        inner_pts.append((y + inner * math.cos(a), z + inner * math.sin(a)))
    poly = outer_pts + list(reversed(inner_pts))
    return prism(name, poly, "X", x0 + width * 0.5, width, mat, coll, bevel=0.6)


def c_ring(name, inner, outer, gap_deg, width, x0, y, z, mat, coll, segments=64):
    """Cradle ring with an open gap of `gap_deg` centred on +Z."""
    return arc_ring(name, inner, outer, 90 + gap_deg * 0.5,
                    90 - gap_deg * 0.5 + 360, width, x0, y, z, mat, coll, segments)


# --------------------------------------------------------------------------- #
# parts
# --------------------------------------------------------------------------- #

def part_barrel(mat, coll):
    bore = BARREL_ID * 0.5
    profile = [
        (bore, 0), (12.5, 0), (12.5, 8), (10.5, 8), (10.5, 60),
        (11.4, 60), (11.4, 64), (10.5, 64), (10.5, 150),
        (11.4, 150), (11.4, 154), (10.5, 154), (10.5, BARREL_LEN),
        (bore, BARREL_LEN),
    ]
    return lathe_x("RV7F_Barrel", profile, 176, 0, AXIS_Z, mat["steel"], coll, segments=72)


def part_cylinder(mat, coll):
    outer = CYL_BORE_R + CYL_WALL
    profile = [
        (0, 0), (outer, 0), (outer, CYL_LEN), (CYL_BORE_R, CYL_LEN),
        (CYL_BORE_R, CYL_BASE), (0, CYL_BASE),
    ]
    obj = lathe_x("RV7F_Cylinder", profile, 0, 0, AXIS_Z, mat["graphite"], coll, smooth=True)
    for i, t in enumerate((22, 128)):
        ring_profile = [(CYL_BORE_R, t), (outer + 1.2, t), (outer + 1.2, t + 4),
                        (CYL_BORE_R, t + 4)]
        lathe_x(f"RV7F_Cyl_Rib_{i}", ring_profile, 0, 0, AXIS_Z,
                mat["olive"], coll, smooth=True)
    return obj


def part_spring_boss(mat, coll):
    profile = [(0, 0), (10.0, 0), (10.0, 4), (5.9, 4), (5.9, 70), (0, 70)]
    return lathe_x("RV7F_Spring_Boss", profile, CYL_BASE, 0, AXIS_Z,
                   mat["olive"], coll, smooth=True)


def part_piston(mat, coll):
    outer = CYL_BORE_R - PISTON_GAP          # 12.85
    groove = outer - 0.90                    # O-ring 26x2.0 sits here
    profile = [
        (ROD_R + 0.1, 0), (outer, 0), (outer, 3), (groove, 3), (groove, 6),
        (outer, 6), (outer, PISTON_LEN), (11.0, PISTON_LEN), (11.0, 4),
        (ROD_R + 0.1, 4),
    ]
    return lathe_x("RV7F_Piston", profile, PISTON_FRONT - PISTON_LEN, 0, AXIS_Z,
                   mat["graphite"], coll, smooth=True)


def part_piston_rod(mat, coll):
    profile = [
        (0, 0), (ROD_R, 0), (ROD_R, 10), (2.6, 10), (2.6, 15),
        (ROD_R, 15), (ROD_R, ROD_LEN), (0, ROD_LEN),
    ]
    return lathe_x("RV7F_Piston_Rod", profile, ROD_X0, 0, AXIS_Z,
                   mat["steel"], coll, smooth=True)


def part_cocking_handle(mat, coll):
    return box("RV7F_Cocking_Handle", (10, 40, 9), (ROD_X0 + 5, -28, AXIS_Z), (0, 0, 0),
               mat["rubber"], coll, bevel=1.5)


def part_sear(mat, coll):
    pts = [
        (-16, -10), (-12, -10), (-12, -3.5), (-7.5, -3.5), (-7.5, -10),
        (6, -10), (10, -5), (10, 1), (2, 4), (2, 18), (-2, 18), (-2, 3),
        (-11, 1), (-16, -1),
    ]
    return prism("RV7F_Sear", pts, "Y", 0, 5.0, mat["steel"], coll, bevel=0.4)


def part_trigger(mat, coll):
    pts = [
        (-9, 0), (-2.2, 0), (-2.2, -3.5), (2.2, -3.5), (2.2, 0), (9, 0),
        (7, 7), (2, 18), (2, 32), (-4, 32), (-6, 18), (-9, 7),
    ]
    return prism("RV7F_Trigger", pts, "Y", 0, 6.0, mat["steel"], coll, bevel=0.4)


def part_breech(mat, coll):
    lower = arc_ring("RV7F_Breech_Lower", 6.7, 21.0, 165, 375, 16, 160, 0,
                     AXIS_Z, mat["graphite"], coll)
    upper = arc_ring("RV7F_Breech_Cover", 6.7, 21.0, 15, 165, 16, 160, 0,
                     AXIS_Z, mat["olive"], coll)
    return lower, upper


def part_chassis(mat, coll):
    parts = []
    parts.append(box("RV7F_Chassis_Bottom", (536, 30, 22), (163, 0, -19),
                     (0, 0, 0), mat["graphite"], coll))
    for sign, tag in ((1, "R"), (-1, "L")):
        parts.append(box(f"RV7F_Receiver_Wall_{tag}", (250, 4, 32),
                         (105, 14 * sign, -2), (0, 0, 0), mat["graphite"], coll))
    parts.append(box("RV7F_Rear_Block", (36, 30, 56), (-77, 0, 6),
                     (0, 0, 0), mat["olive"], coll))
    parts.append(box("RV7F_Butt_Plate", (12, 36, 80), (-100, 0, 4),
                     (0, 0, 0), mat["rubber"], coll))
    parts.append(box("RV7F_Grip", (28, 30, 100), (-46, 0, -78),
                     (0, DEG(14), 0), mat["rubber"], coll, bevel=4.0))
    for sign, tag in ((1, "R"), (-1, "L")):
        parts.append(box(f"RV7F_FC_Plate_{tag}", (54, 4, 22), (-32, 13 * sign, -3),
                         (0, 0, 0), mat["olive"], coll))
    parts.append(box("RV7F_FC_Bottom", (54, 26, 6), (-32, 0, -14),
                     (0, 0, 0), mat["graphite"], coll))
    parts.append(box("RV7F_Guard_Front", (7, 26, 34), (-4, 0, -30),
                     (0, 0, 0), mat["graphite"], coll))
    parts.append(box("RV7F_Guard_Bottom", (46, 26, 7), (-26, 0, -44),
                     (0, 0, 0), mat["graphite"], coll))
    for i, x in enumerate((40.0, 122.0)):
        parts.append(c_ring(f"RV7F_Cradle_{i}", CYL_BORE_R + CYL_WALL, 24.0, 70,
                            12, x, 0, AXIS_Z, mat["olive"], coll))
        parts.append(box(f"RV7F_Cradle_Post_{i}", (18, 26, 22), (x + 6, 0, 2),
                         (0, 0, 0), mat["graphite"], coll, bevel=1.0))
    parts.append(c_ring("RV7F_Barrel_Collar", 9.6, 15.0, 60, 12, 172, 0,
                        AXIS_Z, mat["steel"], coll))
    parts.append(box("RV7F_Energy_Strip", (200, 5, 4), (250, 0, 45),
                     (0, 0, 0), mat["amber"], coll, bevel=0.4))
    for i, x in enumerate((165.0, 335.0)):
        parts.append(box(f"RV7F_Strip_Post_{i}", (16, 8, 9), (x, 0, 40),
                         (0, 0, 0), mat["graphite"], coll, bevel=0.6))
    return parts


# --------------------------------------------------------------------------- #
# assembly
# --------------------------------------------------------------------------- #

def reset(name):
    old = bpy.data.collections.get(name)
    if old is None:
        return
    for obj in list(old.objects):
        data = obj.data
        bpy.data.objects.remove(obj, do_unlink=True)
        if isinstance(data, bpy.types.Mesh) and data.users == 0:
            bpy.data.meshes.remove(data)
    bpy.data.collections.remove(old)


def setup_units():
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 0.001
    scene.unit_settings.length_unit = "MILLIMETERS"


def build():
    reset(COLL_NAME)
    coll = bpy.data.collections.new(COLL_NAME)
    bpy.context.scene.collection.children.link(coll)
    mats = build_materials()

    parts = []
    parts.append(part_barrel(mats, coll))
    parts.append(part_cylinder(mats, coll))
    parts.append(part_spring_boss(mats, coll))
    parts.append(part_piston(mats, coll))
    parts.append(part_piston_rod(mats, coll))
    parts.append(part_cocking_handle(mats, coll))

    sear = part_sear(mats, coll)
    sear.location = (-40, 0, 12)
    parts.append(sear)

    trigger = part_trigger(mats, coll)
    trigger.location = (-26, 0, 6)
    parts.append(trigger)

    parts.extend(part_breech(mats, coll))
    parts.extend(part_chassis(mats, coll))

    root = bpy.data.objects.new(ROOT_NAME, None)
    root.empty_display_size = 20
    coll.objects.link(root)
    for part in parts:
        if part.parent is None:
            part.parent = root
    return coll, parts


def report(parts):
    lo = Vector((1e9, 1e9, 1e9))
    hi = Vector((-1e9, -1e9, -1e9))
    for part in parts:
        for corner in part.bound_box:
            world = part.matrix_world @ Vector(corner)
            lo = Vector(map(min, lo, world))
            hi = Vector(map(max, hi, world))
    size = hi - lo
    print(f"[RV7F] parts: {len(parts)}")
    print(f"[RV7F] bbox L/W/H: {size.x:.1f} / {size.y:.1f} / {size.z:.1f} mm")
    print(f"[RV7F] energy estimate: 0.62 J, muzzle ~33 m/s")


# --------------------------------------------------------------------------- #
# preview render
# --------------------------------------------------------------------------- #

def preview(path):
    scene = bpy.context.scene
    scene.render.resolution_x = 1600
    scene.render.resolution_y = 900
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = False
    try:
        scene.render.engine = "CYCLES"
        scene.cycles.device = "CPU"
        scene.cycles.samples = 32
        scene.cycles.use_denoising = True
    except (TypeError, AttributeError):
        scene.render.engine = "BLENDER_EEVEE_NEXT"

    world = scene.world or bpy.data.worlds.new("World")
    scene.world = world
    world.use_nodes = True
    bg = next((n for n in world.node_tree.nodes if n.type == "BACKGROUND"), None)
    if bg:
        bg.inputs["Color"].default_value = (0.055, 0.060, 0.072, 1)
        bg.inputs["Strength"].default_value = 1.3

    cam_data = bpy.data.cameras.new("RV7F_Cam")
    cam_data.lens = 58
    cam_data.clip_start = 1.0
    cam_data.clip_end = 100000.0
    cam = bpy.data.objects.new("RV7F_Cam", cam_data)
    scene.collection.objects.link(cam)
    cam.location = Vector((60, -1250, 470))
    target = Vector((190, 0, 15))
    cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
    scene.camera = cam

    key = bpy.data.lights.new("RV7F_Key", "SUN")
    key.energy = 4.0
    key.angle = DEG(8)
    key_obj = bpy.data.objects.new("RV7F_Key", key)
    scene.collection.objects.link(key_obj)
    key_obj.location = (300, -700, 800)
    key_obj.rotation_euler = (Vector((200, 0, 20)) - key_obj.location).to_track_quat("-Z", "Y").to_euler()

    rim = bpy.data.lights.new("RV7F_Rim", "AREA")
    rim.energy = 2.5e6
    rim.size = 400
    rim_obj = bpy.data.objects.new("RV7F_Rim", rim)
    scene.collection.objects.link(rim_obj)
    rim_obj.location = (-300, 500, 500)
    rim_obj.rotation_euler = (Vector((150, 0, 20)) - rim_obj.location).to_track_quat("-Z", "Y").to_euler()

    floor = box("RV7F_Floor", (4000, 2400, 20), (150, 0, -125),
                (0, 0, 0), material("RV7F_Floor", (0.045, 0.047, 0.052), 0.1, 0.6),
                bpy.context.scene.collection, bevel=0.0)
    floor.hide_select = True

    scene.render.filepath = path
    scene.render.image_settings.file_format = "PNG"
    bpy.ops.render.render(write_still=True)
    print(f"[RV7F] preview -> {path}")


def main():
    setup_units()
    coll, parts = build()
    bpy.context.view_layer.update()
    report(parts)
    if HERE:
        preview(os.path.join(HERE, "preview_mechanism.png"))
    return coll


if __name__ == "__main__":
    main()
