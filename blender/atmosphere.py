"""Overcast HDRI lighting sky, bounded 0.0018 Principled Volume haze, and Blender Compositor."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import bpy


DL_DIR = Path("assets/downloaded")


def _setup_compositor() -> None:
    """Add Glare (FOG_GLOW), Color Balance, and subtle Lens Distortion in Blender Compositor."""
    scene = bpy.context.scene
    scene.use_nodes = True
    nt = scene.node_tree
    nt.nodes.clear()

    rl = nt.nodes.new("CompositorNodeRLayers")
    glare = nt.nodes.new("CompositorNodeGlare")
    glare.glare_type = "FOG_GLOW"
    glare.quality = "MEDIUM"
    glare.threshold = 1.2
    glare.mix = -0.65
    glare.size = 7

    cb = nt.nodes.new("CompositorNodeColorBalance")
    cb.correction_method = "LIFT_GAMMA_GAIN"
    cb.lift = (0.96, 0.99, 1.03)   # Cool atmospheric shadows
    cb.gamma = (1.0, 1.0, 1.0)
    cb.gain = (1.03, 1.01, 0.97)   # Neutral-warm sunlit highlights

    lens = nt.nodes.new("CompositorNodeLensdist")
    if "Distortion" in lens.inputs:
        lens.inputs["Distortion"].default_value = -0.008
    elif "Distort" in lens.inputs:
        lens.inputs["Distort"].default_value = -0.008
    if "Dispersion" in lens.inputs:
        lens.inputs["Dispersion"].default_value = 0.004

    comp = nt.nodes.new("CompositorNodeComposite")

    nt.links.new(rl.outputs["Image"], glare.inputs["Image"])
    nt.links.new(glare.outputs["Image"], cb.inputs["Image"])
    nt.links.new(cb.outputs["Image"], lens.inputs["Image"])
    nt.links.new(lens.outputs["Image"], comp.inputs["Image"])


def setup_atmosphere(scene_cfg: dict[str, Any], collection: bpy.types.Collection) -> dict[str, Any]:
    """Configure CC0 overcast HDRI sky, low-density 0.0018 volume haze, and compositor."""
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

    # Bounded atmospheric volume box (density 0.0018, Anisotropy 0.65, cool-blue tint)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 0.0, 100.0))
    fog_box = bpy.context.active_object
    fog_box.name = "City_AtmosphericVolume"
    fog_box.scale = (1100.0, 1100.0, 220.0)
    if fog_box.name not in collection.objects:
        for col in list(fog_box.users_collection):
            col.objects.unlink(fog_box)
        collection.objects.link(fog_box)

    m_fog = bpy.data.materials.new(name="Mat_AtmosphericVolume")
    m_fog.use_nodes = True
    fnt = m_fog.node_tree
    fnt.nodes.clear()

    f_out = fnt.nodes.new("ShaderNodeOutputMaterial")
    pvol = fnt.nodes.new("ShaderNodeVolumePrincipled")
    pvol.inputs["Color"].default_value = (0.76, 0.84, 0.92, 1.0)
    pvol.inputs["Density"].default_value = 0.0018
    pvol.inputs["Anisotropy"].default_value = 0.65
    fnt.links.new(pvol.outputs["Volume"], f_out.inputs["Volume"])
    fog_box.data.materials.append(m_fog)

    _setup_compositor()
    return {"fog_box": fog_box, "fog_mapping": None}
