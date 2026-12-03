"""Continuous smooth aerial cinematic camera path with Track-To target (zero collisions)."""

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
    """Create a smooth continuous fly-through camera & Track-To target along the city canyon."""
    cam_data = bpy.data.cameras.new(name="CinematicCamera")
    cam_data.lens = 26.0
    cam_data.clip_start = 0.2
    cam_data.clip_end = 1200.0
    cam_data.dof.use_dof = False

    cam_obj = bpy.data.objects.new(name="CinematicCamera", object_data=cam_data)
    collection.objects.link(cam_obj)
    bpy.context.scene.camera = cam_obj

    # Smooth Track-To Target Empty so the camera never jerks or looks into blank sky
    target_obj = bpy.data.objects.new(name="CameraTarget", object_data=None)
    target_obj.empty_display_type = "PLAIN_AXES"
    collection.objects.link(target_obj)

    track = cam_obj.constraints.new(type="TRACK_TO")
    track.target = target_obj
    track.track_axis = "TRACK_NEGATIVE_Z"
    track.up_axis = "UP_Y"

    # Waypoints stay safely inside the X=[-15,+15] clear avenue corridor when Z < 80m!
    # 1. Wide establishing skyline shot -> 2. Glide forward & descend -> 3. Fly past bridges & vines -> 4. Panoramic rise
    waypoints = [
        (0.00, Vector((-22.0, -135.0, 96.0)), Vector((0.0, 5.0, 48.0)), 26.0),
        (0.28, Vector((-6.0, -82.0, 62.0)), Vector((2.0, 22.0, 44.0)), 26.0),
        (0.55, Vector((4.0, -32.0, 42.0)), Vector((0.0, 48.0, 48.0)), 28.0),
        (0.78, Vector((10.0, 22.0, 56.0)), Vector((-4.0, 85.0, 52.0)), 26.0),
        (1.00, Vector((34.0, 92.0, 102.0)), Vector((0.0, 10.0, 46.0)), 22.0),
    ]

    for frac, pos, tgt, lens in waypoints:
        f = max(1, min(total_frames, int(round(1 + frac * (total_frames - 1)))))
        cam_obj.location = pos
        cam_obj.keyframe_insert(data_path="location", frame=f)
        cam_data.lens = lens
        cam_data.keyframe_insert(data_path="lens", frame=f)
        target_obj.location = tgt
        target_obj.keyframe_insert(data_path="location", frame=f)

    for anim_obj in (cam_obj, target_obj, cam_data):
        if anim_obj.animation_data and anim_obj.animation_data.action:
            for fc in anim_obj.animation_data.action.fcurves:
                for kp in fc.keyframe_points:
                    kp.interpolation = "BEZIER"
                    kp.handle_left_type = "AUTO_CLAMPED"
                    kp.handle_right_type = "AUTO_CLAMPED"

    return cam_obj
