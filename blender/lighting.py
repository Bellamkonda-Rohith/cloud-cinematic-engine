"""Cinematic overcast environmental lighting for THE LOST CIVILIZATION 2099."""

from __future__ import annotations

import math
from typing import Any

import bpy


def setup_lighting(scene_cfg: dict[str, Any], collection: bpy.types.Collection) -> list[bpy.types.Object]:
    """Create directional overcast sunlight + soft atmospheric sky fill."""
    atmo_cfg = scene_cfg["atmosphere"]
    elev = math.radians(float(atmo_cfg["sun_elevation_deg"]))
    azim = math.radians(float(atmo_cfg["sun_azimuth_deg"]))

    lights: list[bpy.types.Object] = []

    # 1. Diffused overcast Sun light breaking through clouds
    sun_data = bpy.data.lights.new(name="Sun_Overcast", type="SUN")
    sun_data.energy = 3.2
    sun_data.color = (0.86, 0.92, 0.96)
    sun_data.angle = math.radians(14.0)
    sun_obj = bpy.data.objects.new(name="Sun_Overcast", object_data=sun_data)
    sun_obj.rotation_euler = (math.pi * 0.5 - elev, 0.0, azim)
    collection.objects.link(sun_obj)
    lights.append(sun_obj)

    # 2. Cool canyon bounce / sky rim area light
    rim_data = bpy.data.lights.new(name="Area_CanyonFill", type="AREA")
    rim_data.energy = 8500.0
    rim_data.color = (0.55, 0.72, 0.80)
    rim_data.size = 160.0
    rim_obj = bpy.data.objects.new(name="Area_CanyonFill", object_data=rim_data)
    rim_obj.location = (0.0, -40.0, 175.0)
    rim_obj.rotation_euler = (math.radians(12.0), 0.0, 0.0)
    collection.objects.link(rim_obj)
    lights.append(rim_obj)

    return lights
