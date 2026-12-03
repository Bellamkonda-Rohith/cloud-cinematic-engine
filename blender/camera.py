"""35mm cinematic camera with f/4.0 Depth of Field & rule-of-thirds canyon fly-through."""

from __future__ import annotations

from typing import Any

import bpy
from mathutils import Vector


def setup_camera(
    scene_cfg: dict[str, Any],
    hero_tower: dict[str, Any],
    total_frames: int,
    collection: bpy.types.Collection,
) -> bpy.types.Object:
    """Create a 35mm f/4.0 DoF camera gliding off-center past vines & skybridge toward distant skyline."""
    cam_data = bpy.data.cameras.new(name="CinematicCamera")
    cam_data.lens = 35.0
    cam_data.clip_start = 0.2
    cam_data.clip_end = 1500.0

    cam_obj = bpy.data.objects.new(name="CinematicCamera", object_data=cam_data)
    collection.objects.link(cam_obj)
    bpy.context.scene.camera = cam_obj

    target_obj = bpy.data.objects.new(name="CameraTarget", object_data=None)
    target_obj.empty_display_type = "PLAIN_AXES"
    collection.objects.link(target_obj)

    cam_data.dof.use_dof = True
    cam_data.dof.focus_object = target_obj
    cam_data.dof.aperture_fstop = 4.0

    track = cam_obj.constraints.new(type="TRACK_TO")
    track.target = target_obj
    track.track_axis = "TRACK_NEGATIVE_Z"
    track.up_axis = "UP_Y"

    # Off-center (rule of thirds) glide inside clear canyon corridor [-12, +12], passing vines & bridge
    waypoints = [
        (0.00, Vector((-8.5, -138.0, 82.0)), Vector((2.0, -25.0, 44.0))),
        (0.30, Vector((-5.5, -86.0, 56.0)), Vector((1.5, -5.0, 44.0))),
        (0.60, Vector((3.5, -34.0, 42.0)), Vector((0.0, 35.0, 46.0))),
        (0.85, Vector((5.5, 18.0, 58.0)), Vector((-1.5, 120.0, 54.0))),
        (1.00, Vector((7.5, 76.0, 118.0)), Vector((0.0, 260.0, 62.0))),
    ]

    for frac, pos, tgt in waypoints:
        f = max(1, min(total_frames, int(round(1 + frac * (total_frames - 1)))))
        cam_obj.location = pos
        cam_obj.keyframe_insert(data_path="location", frame=f)
        target_obj.location = tgt
        target_obj.keyframe_insert(data_path="location", frame=f)

    for anim_obj in (cam_obj, target_obj):
        if anim_obj.animation_data and anim_obj.animation_data.action:
            for fc in anim_obj.animation_data.action.fcurves:
                for kp in fc.keyframe_points:
                    kp.interpolation = "BEZIER"
                    kp.handle_left_type = "AUTO_CLAMPED"
                    kp.handle_right_type = "AUTO_CLAMPED"

    return cam_obj
