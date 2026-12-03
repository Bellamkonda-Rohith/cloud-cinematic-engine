"""Procedural hanging vines draped down ruined skyscrapers."""

from __future__ import annotations

import math
import random
from typing import Any

import bpy


def _create_vine_material() -> bpy.types.Material:
    mat = bpy.data.materials.new(name="Mat_HangingVine")
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (0.05, 0.19, 0.05, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.72
    return mat


def populate_vines(
    scene_cfg: dict[str, Any],
    towers: list[dict[str, Any]],
    collection: bpy.types.Collection,
) -> dict[str, Any]:
    """Generate hanging curve vines on ruined skyscraper facades and return a hero vine tower."""
    rng = random.Random(int(scene_cfg["seed"]) + 303)
    vine_cfg = scene_cfg["vines"]
    strands_per_tower = int(vine_cfg["strands_per_ruined_tower"])
    min_len = float(vine_cfg["min_length"])
    max_len = float(vine_cfg["max_length"])

    mat = _create_vine_material()
    vine_objects: list[bpy.types.Object] = []

    # Pick a ruined tower near the central avenue as the hero close-up vine tower
    canyon_ruined = [t for t in towers if t["ruined"] and abs(t["x"]) < 42.0]
    hero_tower = canyon_ruined[0] if canyon_ruined else towers[0]

    for t in towers:
        if not t["ruined"] and t is not hero_tower:
            continue
        strand_count = strands_per_tower + (4 if t is hero_tower else 0)

        for k in range(strand_count):
            side = k % 4
            # Prefer avenue-facing side on hero tower for dramatic close-up
            if t is hero_tower and k < 6:
                side = 0 if t["x"] > 0 else 1

            hw = t["width"] * 0.48
            hd = t["depth"] * 0.48
            if side == 0:
                ax, ay = t["x"] - hw, t["y"] + rng.uniform(-hd * 0.8, hd * 0.8)
                nx, ny = -1.0, 0.0
            elif side == 1:
                ax, ay = t["x"] + hw, t["y"] + rng.uniform(-hd * 0.8, hd * 0.8)
                nx, ny = 1.0, 0.0
            elif side == 2:
                ax, ay = t["x"] + rng.uniform(-hw * 0.8, hw * 0.8), t["y"] - hd
                nx, ny = 0.0, -1.0
            else:
                ax, ay = t["x"] + rng.uniform(-hw * 0.8, hw * 0.8), t["y"] + hd
                nx, ny = 0.0, 1.0

            top_z = t["rooftop_z"] * rng.uniform(0.78, 0.98)
            length = min(top_z - 2.0, rng.uniform(min_len, max_len))
            if length < 6.0:
                continue

            curve_data = bpy.data.curves.new(name=f"VineCurve_{t['id']}_{k}", type="CURVE")
            curve_data.dimensions = "3D"
            curve_data.bevel_depth = rng.uniform(0.16, 0.34)
            curve_data.bevel_resolution = 2
            curve_data.materials.append(mat)

            spline = curve_data.splines.new("POLY")
            pts_count = 7
            spline.points.add(pts_count - 1)
            for p_idx in range(pts_count):
                frac = p_idx / (pts_count - 1)
                wave = math.sin(frac * math.pi * 2.5 + k) * 0.85
                px = ax + nx * (0.4 + frac * 1.4) + ny * wave
                py = ay + ny * (0.4 + frac * 1.4) + nx * wave
                pz = top_z - frac * length
                spline.points[p_idx].co = (px, py, pz, 1.0)

            obj = bpy.data.objects.new(f"Vine_{t['id']}_{k}", curve_data)
            collection.objects.link(obj)
            vine_objects.append(obj)

    return {"vine_objects": vine_objects, "hero_tower": hero_tower}
