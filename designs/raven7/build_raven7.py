"""RAVEN-7 "寒鸦" 磁轨长钉枪 — procedural hard-surface prop.

Builds the weapon into its own collection and parents every part to an empty
named RV7_ROOT, so the whole thing can be moved or scaled as one unit.

Run inside Blender 4.2+ / 5.x, either as a Text block or with:

    exec(open(r"G:/oh-my-3dprinter/designs/raven7/build_raven7.py",
              encoding="utf-8").read())

Axes: +X forward (muzzle), +Y right, +Z up. Real-world metres.
This is a fictional, non-functional prop model.
"""

import math

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

COLL_NAME = "RAVEN7_Weapon"
ROOT_NAME = "RV7_ROOT"
DEG = math.radians


# --------------------------------------------------------------------------- #
# materials
# --------------------------------------------------------------------------- #

def _set_input(bsdf, names, value):
    for name in names:
        socket = bsdf.inputs.get(name)
        if socket is not None:
            socket.default_value = value
            return True
    return False


def make_material(name, color, metallic, roughness,
                  emission=None, strength=0.0, transmission=0.0, ior=1.45):
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf is None:
        return mat
    _set_input(bsdf, ["Base Color"], (*color, 1.0))
    _set_input(bsdf, ["Metallic"], metallic)
    _set_input(bsdf, ["Roughness"], roughness)
    _set_input(bsdf, ["IOR"], ior)
    if transmission:
        _set_input(bsdf, ["Transmission Weight", "Transmission"], transmission)
    if emission:
        _set_input(bsdf, ["Emission Color", "Emission"], (*emission, 1.0))
        _set_input(bsdf, ["Emission Strength"], strength)
    return mat


def build_materials():
    return {
        "graphite": make_material("RV7_Graphite", (0.030, 0.032, 0.036), 0.85, 0.42),
        "olive": make_material("RV7_Olive", (0.110, 0.135, 0.075), 0.20, 0.62),
        "steel": make_material("RV7_Steel", (0.560, 0.580, 0.610), 1.00, 0.22),
        "rubber": make_material("RV7_Rubber", (0.018, 0.018, 0.020), 0.00, 0.90),
        "amber": make_material("RV7_Amber", (0.900, 0.360, 0.040), 0.00, 0.30,
                               emission=(1.0, 0.42, 0.06), strength=12.0),
        "glass": make_material("RV7_Glass", (0.020, 0.060, 0.090), 0.00, 0.06,
                               transmission=0.90, ior=1.52),
    }


# --------------------------------------------------------------------------- #
# mesh helpers
# --------------------------------------------------------------------------- #

def _uv_project(bm, tile=2.0):
    layer = bm.loops.layers.uv.get("UVMap") or bm.loops.layers.uv.new("UVMap")
    for face in bm.faces:
        normal = face.normal
        axis = max(range(3), key=lambda i: abs(normal[i]))
        for loop in face.loops:
            co = loop.vert.co
            if axis == 0:
                u, v = co.y, co.z
            elif axis == 1:
                u, v = co.x, co.z
            else:
                u, v = co.x, co.y
            loop[layer].uv = (u * tile, v * tile)


def _finish(bm, name, material, collection, bevel, segments, smooth):
    _uv_project(bm)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    if smooth:
        for poly in mesh.polygons:
            poly.use_smooth = True
    obj = bpy.data.objects.new(name, mesh)
    collection.objects.link(obj)
    if material is not None:
        mesh.materials.append(material)
    if bevel and bevel > 0.0:
        mod = obj.modifiers.new("Bevel", "BEVEL")
        mod.width = bevel
        mod.segments = segments
        mod.limit_method = "ANGLE"
        mod.angle_limit = DEG(38)
        mod.use_clamp_overlap = True
    return obj


def _place(bm, location, rotation):
    matrix = Matrix.Translation(Vector(location)) @ Euler(rotation, "XYZ").to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=matrix, verts=bm.verts)


def box(name, size, location, rotation=(0, 0, 0), material=None,
        collection=None, bevel=0.0012):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=Vector(size), verts=bm.verts)
    _place(bm, location, rotation)
    return _finish(bm, name, material, collection, bevel, 2, False)


def cyl(name, radius, depth, location, axis="X", rotation=(0, 0, 0),
        material=None, collection=None, radius_end=None, segments=32,
        bevel=0.0008, smooth=True):
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=segments,
        radius1=radius,
        radius2=radius if radius_end is None else radius_end,
        depth=depth,
    )
    axis_rot = {"X": (0, DEG(90), 0), "Y": (DEG(90), 0, 0), "Z": (0, 0, 0)}[axis]
    _place(bm, (0, 0, 0), axis_rot)
    _place(bm, location, rotation)
    return _finish(bm, name, material, collection, bevel, 3, smooth)


# --------------------------------------------------------------------------- #
# build
# --------------------------------------------------------------------------- #

def build(mat, coll):
    parts = []

    def add(obj):
        parts.append(obj)
        return obj

    # -- receiver --------------------------------------------------------- #
    add(box("RV7_Receiver_Core", (0.380, 0.078, 0.100), (-0.120, 0, 0.030),
            material=mat["graphite"], collection=coll, bevel=0.0035))
    add(box("RV7_Receiver_Spine", (0.400, 0.034, 0.018), (-0.120, 0, 0.077),
            material=mat["graphite"], collection=coll))
    add(box("RV7_Top_Rail", (0.330, 0.030, 0.013), (-0.110, 0, 0.088),
            material=mat["graphite"], collection=coll, bevel=0.0008))

    # crow-wing armour plates, tilted 35 degrees outboard
    for sign, tag in ((1, "R"), (-1, "L")):
        add(box(f"RV7_Wing_Plate_{tag}", (0.290, 0.0075, 0.078),
                (-0.055, 0.052 * sign, 0.046),
                rotation=(DEG(-35) * sign, 0, 0),
                material=mat["olive"], collection=coll, bevel=0.0025))
        add(box(f"RV7_Wing_Rib_{tag}", (0.240, 0.010, 0.008),
                (-0.055, 0.058 * sign, 0.072),
                rotation=(DEG(-35) * sign, 0, 0),
                material=mat["graphite"], collection=coll, bevel=0.0006))
        add(box(f"RV7_Energy_Strip_{tag}", (0.230, 0.006, 0.007),
                (-0.100, 0.0405 * sign, 0.056),
                material=mat["amber"], collection=coll, bevel=0.0004))
        add(box(f"RV7_Eject_Port_{tag}", (0.090, 0.004, 0.026),
                (0.000, 0.0395 * sign, 0.030),
                material=mat["steel"], collection=coll, bevel=0.0006))

    # -- rails ------------------------------------------------------------ #
    for sign, tag in ((1, "R"), (-1, "L")):
        add(cyl(f"RV7_Rail_Rod_{tag}", 0.0105, 0.580, (0.335, 0.028 * sign, 0.052),
                axis="X", material=mat["steel"], collection=coll))
        add(box(f"RV7_Rail_Shroud_{tag}", (0.300, 0.013, 0.030),
                (0.150, 0.037 * sign, 0.052),
                material=mat["olive"], collection=coll, bevel=0.0022))

    # accel coil collars
    for index, x in enumerate((0.155, 0.255, 0.355)):
        add(cyl(f"RV7_Coil_Collar_{index}", 0.034, 0.018, (x, 0, 0.052),
                axis="X", material=mat["steel"], collection=coll, segments=40))
        add(cyl(f"RV7_Coil_Glow_{index}", 0.0355, 0.005, (x + 0.011, 0, 0.052),
                axis="X", material=mat["amber"], collection=coll, segments=40))

    # -- breech & muzzle -------------------------------------------------- #
    add(box("RV7_Breech_Block", (0.100, 0.086, 0.090), (0.050, 0, 0.045),
            material=mat["graphite"], collection=coll, bevel=0.0035))
    add(box("RV7_Breech_Cover", (0.070, 0.092, 0.030), (0.050, 0, 0.082),
            material=mat["olive"], collection=coll, bevel=0.002))
    add(box("RV7_Muzzle_Brake", (0.052, 0.054, 0.048), (0.648, 0, 0.052),
            material=mat["graphite"], collection=coll, bevel=0.003))
    for sign, tag in ((1, "R"), (-1, "L")):
        add(box(f"RV7_Muzzle_Vent_{tag}", (0.030, 0.006, 0.012),
                (0.648, 0.027 * sign, 0.058),
                material=mat["steel"], collection=coll, bevel=0.0005))

    # visible tungsten spike, the "proof of lethality"
    add(cyl("RV7_Spike_Tip", 0.0052, 0.050, (0.700, 0, 0.052), axis="X",
            radius_end=0.0006, material=mat["steel"], collection=coll, segments=20))
    add(cyl("RV7_Spike_Sleeve", 0.0090, 0.016, (0.681, 0, 0.052), axis="X",
            material=mat["graphite"], collection=coll, segments=24))

    # heat fins under the rails
    for index in range(6):
        add(box(f"RV7_Heat_Fin_{index}", (0.0045, 0.062, 0.050),
                (0.135 + index * 0.030, 0, 0.026),
                material=mat["steel"], collection=coll, bevel=0.0005))

    # -- stock & capacitor ------------------------------------------------ #
    add(box("RV7_Stock_Beam", (0.135, 0.046, 0.056), (-0.375, 0, 0.046),
            material=mat["graphite"], collection=coll, bevel=0.0028))
    add(box("RV7_Cheek_Riser", (0.105, 0.038, 0.016), (-0.370, 0, 0.084),
            material=mat["olive"], collection=coll, bevel=0.0015))
    add(box("RV7_Butt_Pad", (0.018, 0.054, 0.100), (-0.451, 0, 0.038),
            material=mat["rubber"], collection=coll, bevel=0.0022))
    add(cyl("RV7_Capacitor", 0.022, 0.120, (-0.360, 0, 0.012), axis="X",
            material=mat["steel"], collection=coll, segments=28))
    add(cyl("RV7_Cap_Charge_Ring", 0.0235, 0.009, (-0.303, 0, 0.012), axis="X",
            material=mat["amber"], collection=coll, segments=28))
    add(box("RV7_Sling_Loop_Rear", (0.020, 0.010, 0.030), (-0.404, 0.030, 0.012),
            material=mat["steel"], collection=coll, bevel=0.0006))
    add(box("RV7_Sling_Loop_Front", (0.020, 0.010, 0.030), (0.330, -0.052, 0.030),
            material=mat["steel"], collection=coll, bevel=0.0006))

    # -- grip & trigger --------------------------------------------------- #
    add(box("RV7_Grip", (0.038, 0.044, 0.128), (-0.192, 0, -0.072),
            rotation=(0, DEG(16), 0),
            material=mat["rubber"], collection=coll, bevel=0.004))
    for sign, tag in ((1, "R"), (-1, "L")):
        add(box(f"RV7_Grip_Panel_{tag}", (0.030, 0.004, 0.090),
                (-0.192, 0.023 * sign, -0.074),
                rotation=(0, DEG(16), 0),
                material=mat["olive"], collection=coll, bevel=0.0012))
    add(box("RV7_Grip_Heel", (0.040, 0.048, 0.014), (-0.210, 0, -0.140),
            rotation=(0, DEG(16), 0),
            material=mat["graphite"], collection=coll, bevel=0.002))
    add(box("RV7_Trigger_Guard_Front", (0.007, 0.030, 0.036), (-0.132, 0, -0.036),
            material=mat["graphite"], collection=coll, bevel=0.0008))
    add(box("RV7_Trigger_Guard_Bottom", (0.052, 0.028, 0.007), (-0.158, 0, -0.050),
            material=mat["graphite"], collection=coll, bevel=0.0008))
    add(box("RV7_Trigger", (0.008, 0.012, 0.024), (-0.156, 0, -0.034),
            rotation=(0, DEG(12), 0),
            material=mat["steel"], collection=coll, bevel=0.0006))

    # -- magazine --------------------------------------------------------- #
    add(box("RV7_Magazine", (0.058, 0.042, 0.150), (-0.048, 0, -0.112),
            rotation=(0, DEG(-7), 0),
            material=mat["graphite"], collection=coll, bevel=0.003))
    add(box("RV7_Mag_Window", (0.006, 0.034, 0.110), (-0.019, 0, -0.112),
            rotation=(0, DEG(-7), 0),
            material=mat["amber"], collection=coll, bevel=0.0005))
    add(box("RV7_Mag_Floor", (0.064, 0.048, 0.010), (-0.041, 0, -0.184),
            rotation=(0, DEG(-7), 0),
            material=mat["olive"], collection=coll, bevel=0.0015))

    # -- optic & rangefinder ---------------------------------------------- #
    add(cyl("RV7_Optic_Tube", 0.023, 0.150, (-0.115, 0, 0.130), axis="X",
            material=mat["graphite"], collection=coll, segments=32))
    add(cyl("RV7_Optic_Lens_Front", 0.0195, 0.008, (-0.042, 0, 0.130), axis="X",
            material=mat["glass"], collection=coll, segments=32))
    add(cyl("RV7_Optic_Lens_Rear", 0.0175, 0.008, (-0.188, 0, 0.130), axis="X",
            material=mat["glass"], collection=coll, segments=32))
    add(cyl("RV7_Optic_Glow", 0.0165, 0.003, (-0.048, 0, 0.130), axis="X",
            material=mat["amber"], collection=coll, segments=24))
    for index, x in enumerate((-0.172, -0.060)):
        add(box(f"RV7_Optic_Mount_{index}", (0.022, 0.026, 0.034), (x, 0, 0.106),
                material=mat["graphite"], collection=coll, bevel=0.0012))
    add(box("RV7_Rangefinder", (0.052, 0.020, 0.032), (-0.015, 0.056, 0.086),
            material=mat["graphite"], collection=coll, bevel=0.0018))
    add(cyl("RV7_Rangefinder_Lens", 0.009, 0.006, (0.012, 0.056, 0.086), axis="X",
            material=mat["amber"], collection=coll, segments=20))

    # -- charging handle -------------------------------------------------- #
    add(box("RV7_Charging_Handle", (0.058, 0.012, 0.010), (-0.160, -0.048, 0.062),
            material=mat["steel"], collection=coll, bevel=0.0006))
    add(cyl("RV7_Charging_Knob", 0.008, 0.016, (-0.190, -0.052, 0.062), axis="Y",
            material=mat["rubber"], collection=coll, segments=16))

    return parts


def reset_previous(collection_name):
    old = bpy.data.collections.get(collection_name)
    if old is None:
        return
    for obj in list(old.objects):
        data = obj.data
        bpy.data.objects.remove(obj, do_unlink=True)
        if data is not None and data.users == 0:
            if isinstance(data, bpy.types.Mesh):
                bpy.data.meshes.remove(data)
    bpy.data.collections.remove(old)


def main():
    reset_previous(COLL_NAME)

    coll = bpy.data.collections.get(COLL_NAME) or bpy.data.collections.new(COLL_NAME)
    if coll.name not in {c.name for c in bpy.context.scene.collection.children}:
        bpy.context.scene.collection.children.link(coll)

    mat = build_materials()
    parts = build(mat, coll)

    root = bpy.data.objects.new(ROOT_NAME, None)
    root.empty_display_type = "PLAIN_AXES"
    root.empty_display_size = 0.15
    coll.objects.link(root)
    for part in parts:
        part.parent = root

    lo = Vector((1e9, 1e9, 1e9))
    hi = Vector((-1e9, -1e9, -1e9))
    for part in parts:
        for corner in part.bound_box:
            world = part.matrix_world @ Vector(corner)
            lo = Vector(map(min, lo, world))
            hi = Vector(map(max, hi, world))
    size = hi - lo

    print(f"[RAVEN-7] parts: {len(parts)}  materials: {len(mat)}")
    print(f"[RAVEN-7] bbox length/width/height: "
          f"{size.x:.3f} / {size.y:.3f} / {size.z:.3f} m")
    print(f"[RAVEN-7] collection: {coll.name}  root: {root.name}")


if __name__ == "__main__":
    main()
