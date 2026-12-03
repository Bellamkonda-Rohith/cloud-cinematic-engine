"""Main Blender scene generator entrypoint for THE LOST CIVILIZATION — 2099."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import bpy

# Ensure blender/ directory is importable when invoked via `blender -b -P blender/generate_city.py`
SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from animation import setup_animations  # noqa: E402
from atmosphere import setup_atmosphere  # noqa: E402
from bridges import populate_bridges  # noqa: E402
from buildings import build_city  # noqa: E402
from camera import setup_camera  # noqa: E402
from lighting import setup_lighting  # noqa: E402
from vegetation import populate_vegetation  # noqa: E402
from vines import populate_vines  # noqa: E402


def _clear_scene() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)


def _select_render_engine(prefer_engine: str) -> str:
    """Pick Eevee when available, with safe fallback to Cycles CPU on headless runners."""
    scene = bpy.context.scene
    available_engines = {item.identifier for item in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items}

    if prefer_engine != "AUTO" and prefer_engine in available_engines:
        scene.render.engine = prefer_engine
        return prefer_engine

    # Prefer Eevee Next (4.2+) or Eevee (3.x/4.0), fallback to Cycles if specified
    for candidate in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE", "CYCLES"):
        if candidate in available_engines:
            scene.render.engine = candidate
            return candidate
    return scene.render.engine


def configure_render_settings(render_cfg: dict, profile_name: str, engine_override: str | None = None) -> None:
    prof = render_cfg["profiles"][profile_name]
    scene = bpy.context.scene
    fps = int(prof["fps"])
    dur = int(prof["duration_sec"])
    total_frames = max(1, fps * dur)

    scene.frame_start = 1
    scene.frame_end = total_frames
    scene.render.fps = fps
    scene.render.resolution_x = int(prof["width"])
    scene.render.resolution_y = int(prof["height"])
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"

    # Realistic AgX Color Management (fallback to Filmic if Blender < 4.0)
    try:
        scene.view_settings.view_transform = "AgX"
        scene.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        scene.view_settings.view_transform = "Filmic"
        try:
            scene.view_settings.look = "Medium High Contrast"
        except Exception:
            pass
    scene.view_settings.exposure = 0.0

    # Ensure Cycles addon is enabled so CYCLES engine & CUDA/OPTIX GPU settings are always configurable
    try:
        bpy.ops.preferences.addon_enable(module="cycles")
    except Exception:
        pass

    engine = _select_render_engine(engine_override or render_cfg.get("prefer_engine", "CYCLES"))
    samples = int(prof["samples"])

    if hasattr(scene, "cycles"):
        scene.cycles.samples = samples
        scene.cycles.use_adaptive_sampling = True
        scene.cycles.adaptive_threshold = 0.06
        scene.cycles.use_denoising = True
        scene.cycles.max_bounces = 6
        scene.cycles.diffuse_bounces = 2
        scene.cycles.glossy_bounces = 2
        scene.cycles.transmission_bounces = 4
        scene.cycles.transparent_max_bounces = 6
        scene.cycles.volume_bounces = 0
        # Detect OPTIX/CUDA GPU in Cycles if available, else CPU
        prefs = bpy.context.preferences.addons.get("cycles")
        use_gpu = False
        active_compute = "CPU"
        if prefs:
            cprefs = prefs.preferences
            for compute_type in ("OPTIX", "CUDA", "HIP"):
                try:
                    cprefs.compute_device_type = compute_type
                    cprefs.get_devices()
                    gpus = [d for d in cprefs.devices if d.type != "CPU"]
                    if gpus:
                        for d in cprefs.devices:
                            d.use = True
                        scene.cycles.device = "GPU"
                        use_gpu = True
                        active_compute = compute_type
                        break
                except Exception:
                    continue
        if not use_gpu:
            scene.cycles.device = "CPU"
        if hasattr(scene.cycles, "denoiser"):
            scene.cycles.denoiser = "OPTIX" if active_compute == "OPTIX" else "OPENIMAGEDENOISE"
        if hasattr(scene.cycles, "denoising_input_passes"):
            scene.cycles.denoising_input_passes = "RGB_ALBEDO_NORMAL"


def main() -> None:
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1 :]
    else:
        argv = []

    parser = argparse.ArgumentParser(description="Generate THE LOST CIVILIZATION 2099 .blend scene.")
    parser.add_argument("--scene", type=Path, default=Path("config/scene.json"))
    parser.add_argument("--render", type=Path, default=Path("config/render.json"))
    parser.add_argument("--profile", type=str, default="PREVIEW")
    parser.add_argument("--engine", type=str, default=None)
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args(argv)

    scene_cfg = json.loads(args.scene.read_text(encoding="utf-8"))
    render_cfg = json.loads(args.render.read_text(encoding="utf-8"))
    out_blend = args.out or Path(render_cfg["blend_file"])

    _clear_scene()
    configure_render_settings(render_cfg, args.profile, args.engine)
    total_frames = bpy.context.scene.frame_end
    fps = bpy.context.scene.render.fps

    col = bpy.data.collections.new("LostCivilization2099")
    bpy.context.scene.collection.children.link(col)

    city_data = build_city(scene_cfg, col)
    trees = populate_vegetation(scene_cfg, city_data["towers"], col)
    vine_data = populate_vines(scene_cfg, city_data["towers"], col)
    bridges = populate_bridges(scene_cfg, city_data["towers"], city_data["materials"], col)
    atmo_data = setup_atmosphere(scene_cfg, col)
    setup_lighting(scene_cfg, col)
    setup_camera(scene_cfg, vine_data["hero_tower"], total_frames, col)
    anim_data = setup_animations(
        scene_cfg,
        atmo_data,
        trees,
        vine_data["vine_objects"],
        fps,
        total_frames,
        col,
    )

    out_blend.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(out_blend.resolve()))
    print(
        f"Generated {out_blend} | towers={len(city_data['towers'])} | trees={len(trees)} | "
        f"vines={len(vine_data['vine_objects'])} | bridges={len(bridges)} | birds={len(anim_data['birds'])} | "
        f"frames=1..{total_frames} @ {fps}fps | engine={bpy.context.scene.render.engine}"
    )


if __name__ == "__main__":
    main()
