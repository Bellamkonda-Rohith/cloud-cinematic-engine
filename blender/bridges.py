"""Procedural suspended skybridges connecting futuristic towers."""

from __future__ import annotations

import math
import random
from typing import Any

import bpy


def populate_bridges(
    scene_cfg: dict[str, Any],
    towers: list[dict[str, Any]],
    mats: dict[str, bpy.types.Material],
    collection: bpy.types.Collection,
) -> list[bpy.types.Object]:
    """Build suspended catenary walkways between neighboring towers."""
    rng = random.Random(int(scene_cfg["seed"]) + 505)
    br_cfg = scene_cfg["bridges"]
    target_count = int(br_cfg["count"])
    min_h = float(br_cfg["min_height"])
    sag = float(br_cfg["sag"])
    broken_ratio = float(br_cfg["broken_ratio"])

    bridges: list[bpy.types.Object] = []

    # Pair towers across the central canyon or adjacent blocks
    pairs: list[tuple[dict[str, Any], dict[str, Any]]] = []
    for i, t1 in enumerate(towers):
        for t2 in towers[i + 1 :]:
            dist = math.hypot(t1["x"] - t2["x"], t1["y"] - t2["y"])
            if 28.0 <= dist <= 72.0 and min(t1["height"], t2["height"]) > min_h + 6.0:
                pairs.append((t1, t2))

    rng.shuffle(pairs)
    for idx, (t1, t2) in enumerate(pairs[:target_count]):
        z_anchor = rng.uniform(min_h, min(t1["height"], t2["height"]) * 0.78)
        broken = idx < int(round(target_count * broken_ratio))

        curve_data = bpy.data.curves.new(name=f"BridgeCurve_{idx}", type="CURVE")
        curve_data.dimensions = "3D"
        curve_data.extrude = 1.6
        curve_data.bevel_depth = 0.28
        curve_data.materials.append(mats["steel"])

        spline = curve_data.splines.new("POLY")
        segs = 9
        spline.points.add(segs - 1)
        for s_idx in range(segs):
            frac = s_idx / (segs - 1)
            # If broken, drop one side sharply after 55% span
            if broken and frac > 0.55:
                local_f = (frac - 0.55) / 0.45
                px = t1["x"] + (t2["x"] - t1["x"]) * 0.55
                py = t1["y"] + (t2["y"] - t1["y"]) * 0.55
                pz = z_anchor - sag - local_f * 14.0
            else:
                px = t1["x"] + (t2["x"] - t1["x"]) * frac
                py = t1["y"] + (t2["y"] - t1["y"]) * frac
                pz = z_anchor - math.sin(frac * math.pi) * sag
            spline.points[s_idx].co = (px, py, pz, 1.0)

        obj = bpy.data.objects.new(f"SkyBridge_{idx}", curve_data)
        collection.objects.link(obj)
        bridges.append(obj)

    return bridges
