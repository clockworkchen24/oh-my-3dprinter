import argparse
import hashlib
import json
from pathlib import Path
import struct

import numpy as np


def read_glb(path):
    with path.open("rb") as stream:
        magic, version, size = struct.unpack("<4sII", stream.read(12))
        length, kind = struct.unpack("<I4s", stream.read(8))
        assert (magic, version, size, kind) == (b"glTF", 2, path.stat().st_size, b"JSON")
        header = stream.read(length)
        doc = json.loads(header)
        length, kind = struct.unpack("<I4s", stream.read(8))
        assert kind == b"BIN\0"
        data = bytearray(stream.read(length))
        assert len(data) == length and not stream.read(1)
    return doc, header, data


def accessor_view(doc, data, index, component_type, item_type, dtype, columns):
    accessor = doc["accessors"][index]
    view = doc["bufferViews"][accessor["bufferView"]]
    assert (accessor["componentType"], accessor["type"]) == (component_type, item_type)
    assert view["buffer"] == 0 and "byteStride" not in view and "sparse" not in accessor
    offset = view.get("byteOffset", 0) + accessor.get("byteOffset", 0)
    count = accessor["count"] * (1 if item_type == "SCALAR" else columns)
    return np.frombuffer(data, dtype=dtype, count=count, offset=offset).reshape(-1, columns)


def mouth_frame():
    yaw, roll = np.deg2rad([63.0, 17.5])
    screen_right = np.array([np.cos(yaw), 0, -np.sin(yaw)])
    screen_up = np.array([0, 1, 0])
    forward = np.array([np.sin(yaw), 0, np.cos(yaw)])
    local_right = np.cos(roll) * screen_right - np.sin(roll) * screen_up
    local_up = np.sin(roll) * screen_right + np.cos(roll) * screen_up
    center = np.array([0.096, 0.773, 0.060])
    meters_per_pixel = 0.25 / 850
    origin = center + meters_per_pixel * ((423 - 425) * screen_right + (425 - 590) * screen_up)
    return origin, np.stack([local_right, local_up, forward])


def taper(value, inner, outer):
    ratio = np.clip((value - inner) / (outer - inner), 0.0, 1.0)
    return 1 - ratio**3 * (10 - 15 * ratio + 6 * ratio**2)


def cheek_depth(across, above):
    horizontal = across / 0.025
    vertical = above / 0.025
    return (
        0.00961 * vertical - 0.00077 * horizontal
        - 0.00759 * vertical**2 - 0.00499 * horizontal**2
        - 0.00147 * vertical**3 - 0.00045 * horizontal**2 * vertical
    )


def displacement(local, strength):
    across, above, depth = local.T
    corners = (across / 0.0168) ** 2
    corner_lift = corners * np.exp(0.65 * (1 - corners))
    center_press = np.exp(-((across / 0.0077) ** 2))
    mask = taper(abs(across), 0.018, 0.037) * taper(abs(above), 0.006, 0.027)
    mask *= strength * taper(-depth, 0.003, 0.024)
    lateral = mask * 0.24 * across
    lift = mask * (0.0061 * corner_lift - 0.0008 * center_press)
    follow_surface = cheek_depth(across + lateral, above + lift) - cheek_depth(across, above)
    return np.column_stack((lateral, lift, follow_surface))


def triangle_cross(positions, faces):
    corners = positions[faces].astype(np.float64)
    return np.cross(corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0])


def write_glb(path, header, data):
    with path.open("xb") as stream:
        stream.write(struct.pack("<4sIII4s", b"glTF", 2, 28 + len(header) + len(data), len(header), b"JSON"))
        stream.write(header)
        stream.write(struct.pack("<I4s", len(data), b"BIN\0"))
        stream.write(data)


def edit(source, output, strength):
    doc, header, data = read_glb(source)
    original_data = bytes(data)
    assert len(doc["meshes"]) == 1 and len(doc["meshes"][0]["primitives"]) == 1
    primitive = doc["meshes"][0]["primitives"][0]
    assert primitive["mode"] == 4 and not primitive.get("targets")
    attrs = primitive["attributes"]
    positions = accessor_view(doc, data, attrs["POSITION"], 5126, "VEC3", "<f4", 3)
    normals = accessor_view(doc, data, attrs["NORMAL"], 5126, "VEC3", "<f4", 3)
    faces = accessor_view(doc, data, primitive["indices"], 5125, "SCALAR", "<u4", 3)

    origin, basis = mouth_frame()
    local = (positions - origin) @ basis.T
    candidates = np.flatnonzero(
        (abs(local[:, 0]) < 0.037) & (abs(local[:, 1]) < 0.027) & (local[:, 2] > -0.024)
    )
    near_mouth = local[candidates]
    delta_local = displacement(near_mouth, strength)
    assert np.max(near_mouth[:, 2]) < 0.027
    assert len(candidates) > 300
    new_points = (positions[candidates] + delta_local @ basis).astype(positions.dtype)

    epsilon = 0.000002
    difference = epsilon * np.eye(3)
    jacobian = np.eye(3) + np.stack(
        [
            (displacement(near_mouth + axis, strength) - displacement(near_mouth - axis, strength))
            / (2 * epsilon)
            for axis in difference
        ],
        axis=2,
    )
    min_determinant = np.linalg.det(jacobian).min()
    assert min_determinant > 0.20
    local_normals = normals[candidates] @ basis.T
    new_normals = np.linalg.solve(jacobian.swapaxes(1, 2), local_normals[..., None])[..., 0] @ basis
    new_normals /= np.linalg.norm(new_normals, axis=1, keepdims=True)
    assert np.isfinite(new_normals).all()

    moved = np.any(new_points != positions[candidates], axis=1)
    changed_mask = np.zeros(len(positions), dtype=bool)
    changed_mask[candidates[moved]] = True
    changed_faces = faces[changed_mask[faces].any(axis=1)]
    old_cross = triangle_cross(positions, changed_faces)
    original_bounds = np.stack([positions.min(axis=0), positions.max(axis=0)])
    positions[candidates] = new_points
    normals[candidates] = new_normals
    new_bounds = np.stack([positions.min(axis=0), positions.max(axis=0)])
    assert np.array_equal(original_bounds, new_bounds)

    new_cross = triangle_cross(positions, changed_faces)
    old_area = np.linalg.norm(old_cross, axis=1)
    new_area = np.linalg.norm(new_cross, axis=1)
    nondegenerate = old_area > 2e-11
    assert np.all(new_area[nondegenerate] > 2e-11)
    min_area_ratio = (new_area[nondegenerate] / old_area[nondegenerate]).min()
    assert min_area_ratio > 0.15
    cosines = np.einsum("ij,ij->i", old_cross[nondegenerate], new_cross[nondegenerate])
    assert np.all(cosines > 0)

    changed_views = {doc["accessors"][attrs[name]]["bufferView"] for name in ("POSITION", "NORMAL")}
    for index, view in enumerate(doc["bufferViews"]):
        if index not in changed_views:
            start = view.get("byteOffset", 0)
            stop = start + view["byteLength"]
            assert bytes(data[start:stop]) == original_data[start:stop]
    write_glb(output, header, data)
    out_doc, out_header, out_data = read_glb(output)
    assert out_doc == doc and out_header == header and out_data == data

    with output.open("rb") as stream:
        checksum = hashlib.file_digest(stream, "sha256").hexdigest()
    print(json.dumps({
        "vertices": len(positions),
        "triangles": len(faces),
        "moved_vertices": int(moved.sum()),
        "changed_triangles": len(changed_faces),
        "dimensions_xyz_m": (new_bounds[1] - new_bounds[0]).tolist(),
        "max_movement_m": float(np.linalg.norm(delta_local, axis=1).max()),
        "min_jacobian_determinant": float(min_determinant),
        "min_triangle_area_ratio": float(min_area_ratio),
        "new_flipped_or_collapsed_triangles": 0,
        "embedded_texture_and_uv_unchanged": True,
        "output_bytes": output.stat().st_size,
        "output_sha256": checksum,
    }, indent=2), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--strength", type=float, default=0.84)
    args = parser.parse_args()
    edit(args.source, args.output, args.strength)
