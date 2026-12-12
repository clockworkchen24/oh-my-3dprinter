import argparse
import json
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "洋装娃娃-微笑工作区"))
from face_smile import accessor_view, read_glb, taper, triangle_cross, write_glb


def mouth_frame():
    yaw, roll = np.deg2rad([98.0, 11.5])
    screen_right = np.array([np.cos(yaw), 0.0, -np.sin(yaw)])
    screen_up = np.array([0.0, 1.0, 0.0])
    forward = np.array([np.sin(yaw), 0.0, np.cos(yaw)])
    right = np.cos(roll) * screen_right - np.sin(roll) * screen_up
    up = np.sin(roll) * screen_right + np.cos(roll) * screen_up
    center = np.array([0.125, 0.745, 0.036])
    origin = center + (0.30 / 850) * ((423 - 425) * screen_right + (425 - 661) * screen_up)
    return origin, np.stack([right, up, forward])


def cheek_surface(across, above):
    horizontal, vertical = across / 0.026, above / 0.026
    return (
        -0.04619 + 0.00937 * vertical + 0.00729 * horizontal
        - 0.00723 * vertical**2 + 0.00183 * horizontal * vertical - 0.00521 * horizontal**2
        - 0.00200 * vertical**3 - 0.00226 * horizontal * vertical**2
        + 0.00011 * horizontal**2 * vertical + 0.00066 * horizontal**3
    )


def displacement(local, strength):
    across, above, depth = local.T
    relative_depth = depth - cheek_surface(across, above)
    mask = taper(abs(across), 0.014, 0.037)
    lower_limit = 0.0085 + 0.013 * (1 - taper(across, 0.003, 0.016))
    mask *= taper(above, 0.006, 0.022) * taper(-above, 0.001, lower_limit)
    mask *= taper(abs(relative_depth), 0.010, 0.020) * taper(depth, -0.035, -0.028)
    amount = mask * strength
    corner = (across / 0.0133) ** 2
    corner_lift = corner * np.exp(0.65 * (1 - corner))
    center_press = np.exp(-((across / 0.0066) ** 2))
    lateral = amount * 0.19 * across
    lift = amount * (0.0055 * corner_lift - 0.0009 * center_press)
    follow_surface = cheek_surface(across + lateral, above + lift) - cheek_surface(across, above)
    return np.column_stack((lateral, lift, follow_surface))


def read_mesh(doc, data):
    mesh, = doc["meshes"]
    primitive, = mesh["primitives"]
    assert primitive["mode"] == 4 and not primitive.get("targets")
    attrs = primitive["attributes"]
    pos = accessor_view(doc, data, attrs["POSITION"], 5126, "VEC3", "<f4", 3)
    normals = accessor_view(doc, data, attrs["NORMAL"], 5126, "VEC3", "<f4", 3)
    faces = accessor_view(doc, data, primitive["indices"], 5125, "SCALAR", "<u4", 3)
    return pos, normals, faces


def edit(source, destination, strength):
    doc, header, data = read_glb(source)
    original_data = bytes(data)
    positions, normals, faces = read_mesh(doc, data)
    original_bounds = np.stack([positions.min(axis=0), positions.max(axis=0)])
    origin, basis = mouth_frame()
    local = (positions - origin) @ basis.T
    across, above, depth = local.T
    mask = (abs(across) < 0.037) & (above > -0.024) & (above < 0.022) & (depth < -0.028) & (depth > -0.11)
    indices = np.flatnonzero(mask)
    move = displacement(local[indices], strength)
    active = np.any(move != 0, axis=1)
    indices = indices[active]
    move = move[active]
    assert 500 < len(indices) < 5000
    nearby = local[indices]
    new_points = (positions[indices] + move @ basis).astype(positions.dtype)

    epsilon = 2e-6
    jacobian = np.eye(3) + np.stack(
        [(displacement(nearby + axis, strength) - displacement(nearby - axis, strength)) / (2 * epsilon)
         for axis in epsilon * np.eye(3)],
        axis=2,
    )
    min_det = float(np.linalg.det(jacobian).min())
    local_normals = normals[indices] @ basis.T
    changed_normals = np.linalg.solve(jacobian.swapaxes(1, 2), local_normals[..., None])[..., 0] @ basis
    changed_normals /= np.linalg.norm(changed_normals, axis=1, keepdims=True)
    assert np.isfinite(changed_normals).all()

    moved_mask = np.zeros(len(positions), dtype=bool)
    moved_mask[indices[np.any(new_points != positions[indices], axis=1)]] = True
    assert not np.any(moved_mask & (across <= 0.003) & (above <= -0.0085))
    affected = faces[moved_mask[faces].any(axis=1)]
    before = triangle_cross(positions, affected)
    positions[indices] = new_points
    normals[indices] = changed_normals
    after = triangle_cross(positions, affected)
    old_area = np.linalg.norm(before, axis=1)
    new_area = np.linalg.norm(after, axis=1)
    area_ok = old_area > 2e-10
    dot = np.einsum("ij,ij->i", before[area_ok], after[area_ok])
    ratio = new_area[area_ok] / old_area[area_ok]
    min_ratio = float(ratio.min())
    new_flips = int(np.count_nonzero(dot <= 0))
    new_slivers = int(np.count_nonzero((old_area > 2e-10) & (new_area <= 2e-10)))
    print(json.dumps({
        "moved_vertices": int(moved_mask.sum()),
        "affected_faces": len(affected),
        "min_jacobian": min_det,
        "min_area_ratio": min_ratio,
        "new_flips": new_flips,
        "new_slivers": new_slivers,
        "depth_m": nearby[:, 2].min().item(),
        "front_depth_m": nearby[:, 2].max().item(),
        "max_move_m": float(np.linalg.norm(move, axis=1).max()),
    }, indent=2), flush=True)
    assert min_det > 0.19 and min_ratio > 0.14 and new_flips == new_slivers == 0
    assert np.array_equal(original_bounds, np.stack([positions.min(axis=0), positions.max(axis=0)]))

    primitive = doc["meshes"][0]["primitives"][0]
    edited_views = {doc["accessors"][primitive["attributes"][name]]["bufferView"] for name in ("POSITION", "NORMAL")}
    for index, view in enumerate(doc["bufferViews"]):
        if index not in edited_views:
            start = view.get("byteOffset", 0)
            stop = start + view["byteLength"]
            assert data[start:stop] == original_data[start:stop]
    write_glb(destination, header, data)
    exported_doc, exported_header, exported_data = read_glb(destination)
    assert (exported_doc, exported_header, exported_data) == (doc, header, data)
    print("GLB_RECHECK", len(positions), len(faces), destination.stat().st_size, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--strength", type=float, default=0.92)
    args = parser.parse_args()
    edit(args.source, args.destination, args.strength)
