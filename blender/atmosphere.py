"""Overcast HDRI sky, fast Cycles Mist-pass atmospheric haze, and Blender Compositor."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import bpy


DL_DIR = Path("assets/downloaded")


def _setup_compositor() -> None:
    """Use Cycles Mist pass for fast distance haze + Glare (FOG_GLOW) + Color Balance + Lens."""
    scene = bpy.context.scene
    scene.view_layers[0].use_pass_mist = True
    scene.world.mist_settings.use_mist = True
    scene.world.mist_settings.start = 45.0
    scene.world.mist_settings.depth = 420.0
    scene.world.mist_settings.falloff = "QUADRATIC"

    scene.use_nodes = True
    nt = scene.node_tree
    nt.nodes.clear()

    rl = nt.nodes.new("CompositorNodeRLayers")

    # Distance-based cool-blue atmospheric haze (zero volume raymarching overhead!)
    mist_mul = nt.nodes.new("CompositorNodeMath")
    mist_mul.operation = "MULTIPLY"
    mist_mul.inputs[1].default_value = 0.72
    mist_mix = nt.nodes.new("CompositorNodeMixRGB")
    mist_mix.blend_type = "MIX"
    mist_mix.inputs[2].default_value = (0.58, 0.67, 0.75, 1.0)
    nt.links.new(rl.outputs["Mist"], mist_mul.inputs[0])
    nt.links.new(mist_mul.outputs["Value"], mist_mix.inputs["Fac"])
    nt.links.new(rl.outputs["Image"], mist_mix.inputs[1])

    glare = nt.nodes.new("CompositorNodeGlare")
    glare.glare_type = "FOG_GLOW"
    glare.quality = "MEDIUM"
    glare.threshold = 1.2
    glare.mix = -0.65
    glare.size = 7

    cb = nt.nodes.new("CompositorNodeColorBalance")
    cb.correction_method = "LIFT_GAMMA_GAIN"
    cb.lift = (0.96, 0.99, 1.03)
    cb.gamma = (1.0, 1.0, 1.0)
    cb.gain = (1.03, 1.01, 0.97)

    lens = nt.nodes.new("CompositorNodeLensdist")
    if "Distortion" in lens.inputs:
        lens.inputs["Distortion"].default_value = -0.008
    elif "Distort" in lens.inputs:
        lens.inputs["Distort"].default_value = -0.008
    if "Dispersion" in lens.inputs:
        lens.inputs["Dispersion"].default_value = 0.004

    comp = nt.nodes.new("CompositorNodeComposite")

    nt.links.new(mist_mix.outputs["Image"], glare.inputs["Image"])
    nt.links.new(glare.outputs["Image"], cb.inputs["Image"])
    nt.links.new(cb.outputs["Image"], lens.inputs["Image"])
    nt.links.new(lens.outputs["Image"], comp.inputs["Image"])


def setup_atmosphere(scene_cfg: dict[str, Any], collection: bpy.types.Collection) -> dict[str, Any]:
    """Configure CC0 overcast HDRI sky, Mist-pass atmospheric depth, and compositor."""
    world = bpy.context.scene.world or bpy.data.worlds.new("OvercastWorld")
    bpy.context.scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")

    hdri_path = next((p for ext in ("hdr", "exr") if (p := DL_DIR / f"sky_overcast.{ext}").exists()), None)
    if hdri_path:
        env = nt.nodes.new("ShaderNodeTexEnvironment")
        env.image = bpy.data.images.load(str(hdri_path.resolve()), check_existing=True)
        bg.inputs["Strength"].default_value = 1.15
        nt.links.new(env.outputs["Color"], bg.inputs["Color"])
    else:
        tc = nt.nodes.new("ShaderNodeTexCoord")
        sep = nt.nodes.new("ShaderNodeSeparateXYZ")
        ramp = nt.nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].color = (0.36, 0.43, 0.46, 1.0)
        ramp.color_ramp.elements[1].color = (0.16, 0.24, 0.34, 1.0)
        bg.inputs["Strength"].default_value = 1.35
        nt.links.new(tc.outputs["Generated"], sep.inputs["Vector"])
        nt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])
        nt.links.new(ramp.outputs["Color"], bg.inputs["Color"])

    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])
    _setup_compositor()
    return {"fog_box": None, "fog_mapping": None}
