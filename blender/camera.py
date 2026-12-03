"""Multi-shot animated cinematic camera rig for THE LOST CIVILIZATION 2099."""

from __future__ import annotations

from typing import Any

import bpy
from mathutils import Vector


def _point_at(obj: bpy.types.Object, target_vec: Vector) -> None:
    direction = target_vec - obj.location
    rot_quat = direction.to_track_quat("-Z", "Y")
    obj.rotation_euler = rot_quat.to_euler()


def setup_camera(
    scene_cfg: dict[str, Any],
    hero_tower: dict[str, Any],
    total_frames: int,
    collection: bpy.types.Collection,
) -> bpy.types.Object:
    """Create and keyframe a 5-shot continuous cinematic camera sequence."""
    cam_data = bpy.data.cameras.new(name="CinematicCamera")
    cam_data.lens = 28.0
    cam_data.clip_start = 0.2
    cam_data.clip_end = 1200.0
    cam_data.dof.use_dof = False

    cam_obj = bpy.data.objects.new(name="CinematicCamera", object_data=cam_data)
    collection.objects.link(cam_obj)
    bpy.context.scene.camera = cam_obj

    # Compute keyframe boundaries from shot weights
    shots = scene_cfg["shots"]
    total_w = sum(float(s["weight"]) for s in shots) or 1.0
    hx = float(hero_tower["x"])
    hy = float(hero_tower["y"])
    hz = float(hero_tower["rooftop_z"])
    side_sign = -1.0 if hx > 0 else 1.0

    # Define (start_pos, start_target, end_pos, end_target, lens) per shot
    shot_poses = {
        "aerial_sweep": (
            Vector((-75.0, -145.0, 125.0)),
            Vector((0.0, 0.0, 48.0)),
            Vector((-20.0, -90.0, 92.0)),
            Vector((0.0, 15.0, 42.0)),
            26.0,
        ),
        "canyon_flythrough": (
            Vector((2.0, -110.0, 34.0)),
            Vector((0.0, 40.0, 44.0)),
            Vector((-3.0, 15.0, 42.0)),
            Vector((0.0, 120.0, 52.0)),
            24.0,
        ),
        "vine_closeup": (
            Vector((hx + side_sign * 22.0, hy - 14.0, hz * 0.45)),
            Vector((hx + side_sign * 6.0, hy, hz * 0.55)),
            Vector((hx + side_sign * 18.0, hy + 8.0, hz * 0.78)),
            Vector((hx + side_sign * 6.0, hy, hz * 0.80)),
            38.0,
        ),
        "rooftop_birds": (
            Vector((-32.0, -20.0, 96.0)),
            Vector((22.0, 35.0, 82.0)),
            Vector((-12.0, 30.0, 102.0)),
            Vector((26.0, 80.0, 78.0)),
            30.0,
        ),
        "final_panorama": (
            Vector((18.0, -65.0, 68.0)),
            Vector((0.0, 15.0, 45.0)),
            Vector((95.0, -165.0, 140.0)),
            Vector((0.0, 0.0, 46.0)),
            22.0,
        ),
    }

    cur_frame = 1
    for idx, s in enumerate(shots):
        frac = float(s["weight"]) / total_w
        span = max(2, int(round(frac * (total_frames - 1))))
        f_start = cur_frame
        f_end = total_frames if idx == len(shots) - 1 else min(total_frames, f_start + span)

        p0, t0, p1, t1, lens = shot_poses[s["name"]]

        # Start keyframe
        cam_obj.location = p0
        _point_at(cam_obj, t0)
        cam_data.lens = lens
        cam_obj.keyframe_insert(data_path="location", frame=f_start)
        cam_obj.keyframe_insert(data_path="rotation_euler", frame=f_start)
        cam_data.keyframe_insert(data_path="lens", frame=f_start)

        # End keyframe
        cam_obj.location = p1
        _point_at(cam_obj, t1)
        cam_obj.keyframe_insert(data_path="location", frame=f_end)
        cam_obj.keyframe_insert(data_path="rotation_euler", frame=f_end)
        cam_data.keyframe_insert(data_path="lens", frame=f_end)

        cur_frame = f_end + 1 if f_end < total_frames else total_frames

    # Set smooth Bezier interpolation on camera curves
    if cam_obj.animation_data and cam_obj.animation_data.action:
        for fc in cam_obj.animation_data.action.fcurves:
            for kp in fc.keyframe_points:
                kp.interpolation = "BEZIER"

    return cam_obj
