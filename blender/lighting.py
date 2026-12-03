"""Cinematic lighting with warm sunlight break, cool sky fill, and crisp shadow depth."""

from __future__ import annotations

import math
from typing import Any

import bpy


def setup_lighting(scene_cfg: dict[str, Any], collection: bpy.types.Collection) -> list[bpy.types.Object]:
    """Create directional warm sun break + cool canyon fill light."""
    atmo_cfg = scene_cfg["atmosphere"]
    elev = math.radians(float(atmo_cfg["sun_elevation_deg"]))
    azim = math.radians(float(atmo_cfg["sun_azimuth_deg"]))

    lights: list[bpy.types.Object] = []

    # 1. Warm sunlight breaking through overcast clouds (creates depth & volumetric rays)
    sun_data = bpy.data.lights.new(name="Sun_OvercastBreak", type="SUN")
    sun_data.energy = 5.8
    sun_data.color = (1.0, 0.93, 0.80)
    sun_data.angle = math.radians(6.0)
    sun_obj = bpy.data.objects.new(name="Sun_OvercastBreak", object_data=sun_data)
    sun_obj.rotation_euler = (math.pi * 0.5 - elev, 0.0, azim)
    collection.objects.link(sun_obj)
    lights.append(sun_obj)

    # 2. Cool atmospheric sky fill so shadowed facades & vines stay detailed
    rim_data = bpy.data.lights.new(name="Area_SkyFill", type="AREA")
    rim_data.energy = 14000.0
    rim_data.color = (0.58, 0.78, 0.94)
    rim_data.size = 200.0
    rim_obj = bpy.data.objects.new(name="Area_SkyFill", object_data=rim_data)
    rim_obj.location = (0.0, -30.0, 185.0)
    rim_obj.rotation_euler = (math.radians(10.0), 0.0, 0.0)
    collection.objects.link(rim_obj)
    lights.append(rim_obj)

    return lights
