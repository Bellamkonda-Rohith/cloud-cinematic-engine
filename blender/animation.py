"""Animated fog drift, wind-swaying trees & vines, and flying birds."""

from __future__ import annotations

import math
import random
from typing import Any

import bpy


def _create_bird_flock(
    scene_cfg: dict[str, Any],
    fps: int,
    total_frames: int,
    collection: bpy.types.Collection,
) -> list[bpy.types.Object]:
    """Create procedural flapping birds flying through the skyscraper canyon."""
    bird_cfg = scene_cfg["birds"]
    count = int(bird_cfg["count"])
    speed = float(bird_cfg["flock_speed"])
    flap_hz = float(bird_cfg["flap_hz"])
    rng = random.Random(int(scene_cfg["seed"]) + 909)

    mat = bpy.data.materials.new(name="Mat_Bird")
    mat.use_nodes = True
    mat.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.04, 0.04, 0.05, 1.0)

    birds: list[bpy.types.Object] = []
    dur_sec = total_frames / float(max(1, fps))

    for i in range(count):
        # Simple 2-wing V-mesh bird
        bpy.ops.mesh.primitive_plane_add(size=1.2, location=(0.0, 0.0, 0.0))
        bird = bpy.context.active_object
        bird.name = f"Bird_{i}"
        bird.scale = (1.6, 0.45, 1.0)
        bird.data.materials.append(mat)
        if bird.name not in collection.objects:
            for col in list(bird.users_collection):
                col.objects.unlink(bird)
            collection.objects.link(bird)

        start_x = rng.uniform(-22.0, 22.0)
        start_y = rng.uniform(-90.0, -10.0)
        base_z = rng.uniform(55.0, 105.0)
        phase = rng.uniform(0.0, math.tau)

        step = max(1, int(round(fps / 6)))
        for f in range(1, total_frames + 1, step):
            t = (f - 1) / float(max(1, fps))
            bird.location = (
                start_x + math.sin(t * 0.6 + phase) * 8.0,
                start_y + speed * t,
                base_z + math.sin(t * flap_hz * math.tau + phase) * 0.65,
            )
            bird.rotation_euler = (
                math.sin(t * flap_hz * math.tau + phase) * 0.28,
                math.cos(t * flap_hz * math.tau + phase) * 0.18,
                0.0,
            )
            bird.keyframe_insert(data_path="location", frame=f)
            bird.keyframe_insert(data_path="rotation_euler", frame=f)

        # Ensure final frame keyframe
        if total_frames % step != 1:
            t = dur_sec
            bird.location = (
                start_x + math.sin(t * 0.6 + phase) * 8.0,
                start_y + speed * t,
                base_z + math.sin(t * flap_hz * math.tau + phase) * 0.65,
            )
            bird.keyframe_insert(data_path="location", frame=total_frames)
        birds.append(bird)

    return birds


def setup_animations(
    scene_cfg: dict[str, Any],
    atmo_data: dict[str, Any],
    tree_objects: list[bpy.types.Object],
    vine_objects: list[bpy.types.Object],
    fps: int,
    total_frames: int,
    collection: bpy.types.Collection,
) -> dict[str, Any]:
    """Animate volumetric fog drift, wind sway on trees/vines, and flying birds."""
    dur_sec = total_frames / float(max(1, fps))

    # 1. Animate volumetric fog drift across the city
    fmap = atmo_data.get("fog_mapping")
    if fmap is not None:
        drift = float(scene_cfg["atmosphere"]["fog_drift_speed"])
        fmap.inputs["Location"].default_value = (0.0, 0.0, 0.0)
        fmap.inputs["Location"].keyframe_insert(data_path="default_value", frame=1)
        fmap.inputs["Location"].default_value = (drift * dur_sec * 0.4, drift * dur_sec * 0.8, 0.0)
        fmap.inputs["Location"].keyframe_insert(data_path="default_value", frame=total_frames)

    # 2. Animate wind sway on a subset of visible trees & vines (keeps keyframe count fast)
    wind = float(scene_cfg["vegetation"]["wind_strength"])
    step = max(1, int(round(fps / 4)))
    for idx, obj in enumerate(tree_objects[:90]):
        base_rz = obj.rotation_euler.z
        phase = idx * 0.7
        for f in range(1, total_frames + 1, step):
            t = (f - 1) / float(max(1, fps))
            sway_x = math.sin(t * 1.9 + phase) * 0.035 * wind
            sway_y = math.cos(t * 1.4 + phase) * 0.025 * wind
            obj.rotation_euler = (sway_x, sway_y, base_rz)
            obj.keyframe_insert(data_path="rotation_euler", frame=f)

    amp = float(scene_cfg["vines"]["sway_amplitude"])
    for idx, vobj in enumerate(vine_objects[:60]):
        phase = idx * 0.55
        for f in range(1, total_frames + 1, step):
            t = (f - 1) / float(max(1, fps))
            vobj.rotation_euler = (
                math.sin(t * 1.6 + phase) * 0.022 * amp,
                math.cos(t * 1.3 + phase) * 0.018 * amp,
                0.0,
            )
            vobj.keyframe_insert(data_path="rotation_euler", frame=f)

    # 3. Animate birds flying across the canyon
    birds = _create_bird_flock(scene_cfg, fps, total_frames, collection)
    return {"birds": birds}
