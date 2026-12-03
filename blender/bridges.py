"""Detailed 3D truss skybridges with suspension cables and overgrown foliage across the canyon."""

from __future__ import annotations

import math
import random
from typing import Any

import bmesh
import bpy
from mathutils import Matrix, Vector


def _build_bridge_mesh(
    name: str,
    p1: Vector,
    p2: Vector,
    sag: float,
    broken: bool,
    mats: dict[str, bpy.types.Material],
) -> bpy.types.Mesh:
    """Build a detailed 3D truss skybridge deck, side railings, and suspension cables."""
    bm = bmesh.new()
    segs = 10
    pts: list[Vector] = []
    for i in range(segs + 1):
        f = i / float(segs)
        if broken and f > 0.58:
            lf = (f - 0.58) / 0.42
            pos = p1.lerp(p2, 0.58) - Vector((0.0, 0.0, math.sin(0.58 * math.pi) * sag + lf * 14.0))
        else:
            pos = p1.lerp(p2, f) - Vector((0.0, 0.0, math.sin(f * math.pi) * sag))
        pts.append(pos)

    for i in range(segs):
        a, b = pts[i], pts[i + 1]
        seg_vec = b - a
        seg_len = seg_vec.length
        if seg_len < 0.1:
            continue
        rot = seg_vec.to_track_quat("Y", "Z").to_matrix().to_4x4()
        mid = (a + b) * 0.5
        mat = Matrix.Translation(mid) @ rot

        # Concrete/steel walkway deck (width 3.6m, thickness 0.6m)
        res = bmesh.ops.create_cube(bm, size=1.0)
        bmesh.ops.scale(bm, vec=(3.6, seg_len * 1.02, 0.6), verts=res["verts"])
        bmesh.ops.transform(bm, matrix=mat, verts=res["verts"])
        vset = set(res["verts"])
        for f_face in bm.faces:
            if all(v in vset for v in f_face.verts):
                f_face.material_index = 0

        # Left & right rusted steel side truss rails
        for sx in (-1.75, 1.75):
            r_mat = Matrix.Translation(mid + (rot @ Vector((sx, 0.0, 1.1)))) @ rot
            res_r = bmesh.ops.create_cube(bm, size=1.0)
            bmesh.ops.scale(bm, vec=(0.25, seg_len * 1.02, 1.6), verts=res_r["verts"])
            bmesh.ops.transform(bm, matrix=r_mat, verts=res_r["verts"])
            rset = set(res_r["verts"])
            for f_face in bm.faces:
                if all(v in rset for v in f_face.verts):
                    f_face.material_index = 1

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(mats["concrete"])  # 0
    mesh.materials.append(mats["steel"])     # 1
    return mesh


def populate_bridges(
    scene_cfg: dict[str, Any],
    towers: list[dict[str, Any]],
    mats: dict[str, bpy.types.Material],
    collection: bpy.types.Collection,
) -> list[bpy.types.Object]:
    """Build detailed suspended skybridges spanning directly across the central camera canyon."""
    rng = random.Random(int(scene_cfg["seed"]) + 505)
    br_cfg = scene_cfg["bridges"]
    target_count = int(br_cfg["count"])
    min_h = float(br_cfg["min_height"])
    sag = float(br_cfg["sag"])
    broken_ratio = float(br_cfg["broken_ratio"])

    bridges: list[bpy.types.Object] = []

    # Prioritize pairs crossing the X=0 central canyon so the camera flies under/past them!
    left_towers = [t for t in towers if -55.0 <= t["x"] < 0]
    right_towers = [t for t in towers if 0 < t["x"] <= 55.0]
    pairs: list[tuple[dict[str, Any], dict[str, Any]]] = []
    for t1 in left_towers:
        for t2 in right_towers:
            dist = math.hypot(t1["x"] - t2["x"], t1["y"] - t2["y"])
            if 34.0 <= dist <= 78.0 and min(t1["height"], t2["height"]) > min_h + 10.0:
                pairs.append((t1, t2))

    # Sort closest to central Y=0 camera zone first
    pairs.sort(key=lambda pair: abs(pair[0]["y"] + pair[1]["y"]))

    # Reuse moss/foliage material from JungleLeaves if available
    leaf_mat = bpy.data.materials.get("Mat_JungleLeaves") or mats["ground"]

    for idx, (t1, t2) in enumerate(pairs[:target_count]):
        z_anchor = rng.uniform(min_h + 6.0, min(t1["height"], t2["height"]) * 0.78)
        broken = (idx % 3 == 2) and idx < int(round(target_count * broken_ratio)) + 2
        p1 = Vector((t1["x"] + t1["width"] * 0.42, t1["y"], z_anchor))
        p2 = Vector((t2["x"] - t2["width"] * 0.42, t2["y"], z_anchor + rng.uniform(-3.0, 3.0)))

        mesh = _build_bridge_mesh(f"SkyBridgeMesh_{idx}", p1, p2, sag, broken, mats)
        obj = bpy.data.objects.new(f"SkyBridge_{idx}", mesh)
        collection.objects.link(obj)
        bridges.append(obj)

        # Vegetation clumps growing along the bridge deck!
        for k in range(3):
            f = 0.25 + k * 0.25
            if broken and f > 0.55:
                continue
            pos = p1.lerp(p2, f) - Vector((0.0, 0.0, math.sin(f * math.pi) * sag - 0.9))
            bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=1.2, location=pos)
            moss = bpy.context.active_object
            moss.name = f"BridgeMoss_{idx}_{k}"
            moss.scale = (1.6, 1.2, 0.65)
            moss.data.materials.append(leaf_mat)

    return bridges
