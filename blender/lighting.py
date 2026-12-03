"""Low-angle warm directional Sun lamp cutting diagonally across the street canyon."""

from __future__ import annotations

import math
from typing import Any

import bpy


def setup_lighting(scene_cfg: dict[str, Any], collection: bpy.types.Collection) -> list[bpy.types.Object]:
    """Create a low-angle warm Sun lamp (2.5 deg soft shadows) pairing with the overcast HDRI."""
    lights: list[bpy.types.Object] = []

    sun_data = bpy.data.lights.new(name="Sun_LowAngleBreak", type="SUN")
    sun_data.energy = 4.8
    sun_data.color = (1.0, 0.91, 0.78)
    sun_data.angle = math.radians(2.5)
    sun_obj = bpy.data.objects.new(name="Sun_LowAngleBreak", object_data=sun_data)
    # Low-angle 16 deg elevation cutting diagonally across the canyon
    sun_obj.rotation_euler = (math.radians(74.0), 0.0, math.radians(128.0))
    collection.objects.link(sun_obj)
    lights.append(sun_obj)

    return lights
