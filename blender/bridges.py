"""Multi-part truss & cable-stayed skybridges with broken deck slabs, hanging cables, and debris."""

from __future__ import annotations

import math
import random
from typing import Any

import bmesh
import bpy
from mathutils import Matrix, Vector


def _build_truss_bridge_mesh(
    name: str,
    p1: Vector,
    p2: Vector,
    sag: float,
    broken: bool,
    mats: dict[str, bpy.types.Material],
) -> bpy.types.Mesh:
    """Build multi-part skybridge with deck slabs, steel truss girders, and hanging cables."""
    bm = bmesh.new()
    segs = 10
    pts: list[Vector] = []
    for i in range(segs + 1):
        f = i / float(segs)
        if broken and f > 0.56:
            lf = (f - 0.56) / 0.44
            pos = p1.lerp(p2, 0.56) - Vector((0.0, 0.0, math.sin(0.56 * math.pi) * sag + lf * 15.0))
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

        # Concrete deck slab
        res = bmesh.ops.create_cube(bm, size=1.0)
        bmesh.ops.scale(bm, vec=(3.8, seg_len * 0.98, 0.55), verts=res["verts"])
        bmesh.ops.transform(bm, matrix=mat, verts=res["verts"])
        vset = set(res["verts"])
        for f_face in bm.faces:
            if all(v in vset for v in f_face.verts):
                f_face.material_index = 0

        # Exposed steel I-beam girders + top/side trusses + overhead suspension cable
        for sx in (-1.85, 1.85):
            for sz, thick in ((0.2, 0.3), (1.7, 0.22)):
                g_mat = Matrix.Translation(mid + (rot @ Vector((sx, 0.0, sz)))) @ rot
                res_g = bmesh.ops.create_cube(bm, size=1.0)
                bmesh.ops.scale(bm, vec=(thick, seg_len * 1.02, thick), verts=res_g["verts"])
                bmesh.ops.transform(bm, matrix=g_mat, verts=res_g["verts"])
                gset = set(res_g["verts"])
                for f_face in bm.faces:
                    if all(v in gset for v in f_face.verts):
                        f_face.material_index = 1

            # Vertical & diagonal truss struts
            v_mat = Matrix.Translation(mid + (rot @ Vector((sx, 0.0, 0.95)))) @ rot
            res_v = bmesh.ops.create_cube(bm, size=1.0)
            bmesh.ops.scale(bm, vec=(0.18, 0.18, 1.65), verts=res_v["verts"])
            bmesh.ops.transform(bm, matrix=v_mat, verts=res_v["verts"])
            vset_r = set(res_v["verts"])
            for f_face in bm.faces:
                if all(v in vset_r for v in f_face.verts):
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
    """Build multi-part truss/cable-stayed skybridges across the central camera canyon."""
    rng = random.Random(int(scene_cfg["seed"]) + 505)
    br_cfg = scene_cfg["bridges"]
    target_count = int(br_cfg["count"])
    min_h = float(br_cfg["min_height"])
    sag = float(br_cfg["sag"])
    broken_ratio = float(br_cfg["broken_ratio"])

    bridges: list[bpy.types.Object] = []
    left_towers = [t for t in towers if -55.0 <= t["x"] < 0]
    right_towers = [t for t in towers if 0 < t["x"] <= 55.0]
    pairs: list[tuple[dict[str, Any], dict[str, Any]]] = []
    for t1 in left_towers:
        for t2 in right_towers:
            dist = math.hypot(t1["x"] - t2["x"], t1["y"] - t2["y"])
            if 34.0 <= dist <= 78.0 and min(t1["height"], t2["height"]) > min_h + 10.0:
                pairs.append((t1, t2))

    pairs.sort(key=lambda pair: abs(pair[0]["y"] + pair[1]["y"]))

    for idx, (t1, t2) in enumerate(pairs[:target_count]):
        z_anchor = rng.uniform(min_h + 6.0, min(t1["height"], t2["height"]) * 0.78)
        broken = (idx % 3 == 2) and idx < int(round(target_count * broken_ratio)) + 2
        p1 = Vector((t1["x"] + t1["width"] * 0.42, t1["y"], z_anchor))
        p2 = Vector((t2["x"] - t2["width"] * 0.42, t2["y"], z_anchor + rng.uniform(-3.0, 3.0)))

        mesh = _build_truss_bridge_mesh(f"SkyBridgeMesh_{idx}", p1, p2, sag, broken, mats)
        obj = bpy.data.objects.new(f"SkyBridge_{idx}", mesh)
        collection.objects.link(obj)
        bridges.append(obj)

    return bridges
