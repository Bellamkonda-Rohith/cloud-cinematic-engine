"""Thick roots, climbing facade vines with leaf clusters, and canyon-spanning hanging vines."""

from __future__ import annotations

import math
import random
from typing import Any

import bmesh
import bpy
from mathutils import Matrix, Vector


def _create_vine_materials() -> tuple[bpy.types.Material, bpy.types.Material]:
    m_vine = bpy.data.materials.new(name="Mat_WoodyVine")
    m_vine.use_nodes = True
    bsdf = m_vine.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (0.08, 0.18, 0.05, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.78

    m_leaf = bpy.data.materials.new(name="Mat_VineLeaves")
    m_leaf.use_nodes = True
    bsdf_l = m_leaf.node_tree.nodes.get("Principled BSDF")
    bsdf_l.inputs["Base Color"].default_value = (0.11, 0.32, 0.08, 1.0)
    bsdf_l.inputs["Roughness"].default_value = 0.50
    return m_vine, m_leaf


def _build_leaf_cluster_mesh(mat: bpy.types.Material) -> bpy.types.Mesh:
    bm = bmesh.new()
    rng = random.Random(77)
    for _ in range(8):
        rot = Matrix.Rotation(rng.uniform(0, math.tau), 4, "Z") @ Matrix.Rotation(rng.uniform(-0.9, 0.9), 4, "X")
        off = Vector((rng.uniform(-0.7, 0.7), rng.uniform(-0.7, 0.7), rng.uniform(-0.7, 0.7)))
        m = Matrix.Translation(off) @ rot
        v0 = bm.verts.new(m @ Vector((0.0, -0.85, 0.0)))
        v1 = bm.verts.new(m @ Vector((0.42, 0.0, 0.05)))
        v2 = bm.verts.new(m @ Vector((0.0, 0.85, -0.06)))
        v3 = bm.verts.new(m @ Vector((-0.42, 0.0, 0.05)))
        bm.faces.new((v0, v1, v2, v3))
    mesh = bpy.data.meshes.new("VineLeafClusterMesh")
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(mat)
    return mesh


def populate_vines(
    scene_cfg: dict[str, Any],
    towers: list[dict[str, Any]],
    collection: bpy.types.Collection,
) -> dict[str, Any]:
    """Generate thick roots, facade climbing vines, and long canyon-spanning vines with leaves."""
    rng = random.Random(int(scene_cfg["seed"]) + 303)
    vine_cfg = scene_cfg["vines"]
    strands_per_tower = int(vine_cfg["strands_per_ruined_tower"]) + 2
    min_len = float(vine_cfg["min_length"])
    max_len = float(vine_cfg["max_length"])

    m_vine, m_leaf = _create_vine_materials()
    leaf_cluster_mesh = _build_leaf_cluster_mesh(m_leaf)
    vine_objects: list[bpy.types.Object] = []

    canyon_towers = sorted([t for t in towers if abs(t["x"]) < 45.0], key=lambda t: abs(t["y"]))
    hero_tower = canyon_towers[0] if canyon_towers else towers[0]

    # 1. Vertical facade vines + thick roots on towers
    for t in towers:
        is_canyon = abs(t["x"]) < 48.0
        if not t["ruined"] and not is_canyon:
            continue
        strand_count = strands_per_tower + (6 if is_canyon else 0)

        for k in range(strand_count):
            # Bias vines onto the canyon-facing side so the camera sees them clearly!
            if is_canyon and k < strand_count - 2:
                side = 1 if t["x"] < 0 else 0
            else:
                side = k % 4

            hw = t["width"] * 0.49
            hd = t["depth"] * 0.49
            if side == 0:
                ax, ay, nx, ny = t["x"] - hw, t["y"] + rng.uniform(-hd * 0.85, hd * 0.85), -1.0, 0.0
            elif side == 1:
                ax, ay, nx, ny = t["x"] + hw, t["y"] + rng.uniform(-hd * 0.85, hd * 0.85), 1.0, 0.0
            elif side == 2:
                ax, ay, nx, ny = t["x"] + rng.uniform(-hw * 0.85, hw * 0.85), t["y"] - hd, 0.0, -1.0
            else:
                ax, ay, nx, ny = t["x"] + rng.uniform(-hw * 0.85, hw * 0.85), t["y"] + hd, 0.0, 1.0

            top_z = t["rooftop_z"] * rng.uniform(0.75, 0.98)
            length = min(top_z - 2.0, rng.uniform(min_len, max_len))
            if length < 8.0:
                continue

            curve_data = bpy.data.curves.new(name=f"VineCurve_{t['id']}_{k}", type="CURVE")
            curve_data.dimensions = "3D"
            # Thick woody roots on select strands
            curve_data.bevel_depth = rng.uniform(0.32, 0.65) if k % 3 == 0 else rng.uniform(0.18, 0.36)
            curve_data.bevel_resolution = 2
            curve_data.materials.append(m_vine)

            spline = curve_data.splines.new("POLY")
            pts_count = 8
            spline.points.add(pts_count - 1)
            for p_idx in range(pts_count):
                frac = p_idx / (pts_count - 1)
                wave = math.sin(frac * math.pi * 2.5 + k) * 1.2
                px = ax + nx * (0.5 + frac * 1.8) + ny * wave
                py = ay + ny * (0.5 + frac * 1.8) + nx * wave
                pz = top_z - frac * length
                spline.points[p_idx].co = (px, py, pz, 1.0)

                # Attach instanced leaf clusters along canyon-facing vines
                if is_canyon and p_idx in (2, 4, 6):
                    lobj = bpy.data.objects.new(f"VineLeaf_{t['id']}_{k}_{p_idx}", leaf_cluster_mesh)
                    lobj.location = (px, py, pz)
                    s = rng.uniform(0.8, 1.6)
                    lobj.scale = (s, s, s)
                    collection.objects.link(lobj)

            obj = bpy.data.objects.new(f"Vine_{t['id']}_{k}", curve_data)
            collection.objects.link(obj)
            vine_objects.append(obj)

    # 2. Dramatic catenary hanging vines spanning BETWEEN towers across the canyon!
    left_canyon = [t for t in canyon_towers if t["x"] < 0]
    right_canyon = [t for t in canyon_towers if t["x"] > 0]
    for idx, t1 in enumerate(left_canyon[:4]):
        for t2 in right_canyon[:4]:
            if abs(t1["y"] - t2["y"]) > 55.0:
                continue
            for strand in range(2):
                z1 = rng.uniform(28.0, min(t1["height"], t2["height"]) * 0.85)
                z2 = z1 + rng.uniform(-6.0, 6.0)
                sag = rng.uniform(7.0, 14.0)
                curve_data = bpy.data.curves.new(name=f"SpanVine_{idx}_{strand}", type="CURVE")
                curve_data.dimensions = "3D"
                curve_data.bevel_depth = rng.uniform(0.24, 0.42)
                curve_data.bevel_resolution = 2
                curve_data.materials.append(m_vine)

                spline = curve_data.splines.new("POLY")
                segs = 9
                spline.points.add(segs - 1)
                for s_idx in range(segs):
                    frac = s_idx / (segs - 1)
                    px = t1["x"] + t1["width"] * 0.45 + (t2["x"] - t2["width"] * 0.45 - (t1["x"] + t1["width"] * 0.45)) * frac
                    py = t1["y"] + (t2["y"] - t1["y"]) * frac + strand * 3.5
                    pz = (z1 + (z2 - z1) * frac) - math.sin(frac * math.pi) * sag
                    spline.points[s_idx].co = (px, py, pz, 1.0)
                    if s_idx in (2, 4, 6):
                        lobj = bpy.data.objects.new(f"SpanLeaf_{idx}_{strand}_{s_idx}", leaf_cluster_mesh)
                        lobj.location = (px, py, pz)
                        lobj.scale = (1.3, 1.3, 1.3)
                        collection.objects.link(lobj)

                obj = bpy.data.objects.new(f"SpanVine_{idx}_{strand}", curve_data)
                collection.objects.link(obj)
                vine_objects.append(obj)

    return {"vine_objects": vine_objects, "hero_tower": hero_tower}
