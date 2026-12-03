"""Layered atmospheric depth: bright overcast sky + height-falloff valley mist (never hides foreground)."""

from __future__ import annotations

from typing import Any

import bpy


def setup_atmosphere(scene_cfg: dict[str, Any], collection: bpy.types.Collection) -> dict[str, Any]:
    """Configure bright cloudy sky with warm horizon break and low-lying drifting valley mist."""
    atmo_cfg = scene_cfg["atmosphere"]
    fog_aniso = float(atmo_cfg["fog_anisotropy"])

    # 1. Natural cloudy sky with horizon gradient & soft sun glow
    world = bpy.context.scene.world or bpy.data.worlds.new("OvercastWorld")
    bpy.context.scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")

    # Sky vertical gradient (soft misty horizon -> moody overcast clouds above)
    sky_ramp = nt.nodes.new("ShaderNodeValToRGB")
    sky_ramp.color_ramp.elements[0].position = 0.0
    sky_ramp.color_ramp.elements[0].color = (0.36, 0.43, 0.44, 1.0)
    e_mid = sky_ramp.color_ramp.elements.new(0.28)
    e_mid.color = (0.24, 0.34, 0.42, 1.0)
    sky_ramp.color_ramp.elements[2].position = 0.72
    sky_ramp.color_ramp.elements[2].color = (0.12, 0.19, 0.28, 1.0)

    # Cloud breakup noise
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 3.6
    noise.inputs["Detail"].default_value = 7.0
    noise.inputs["Roughness"].default_value = 0.65

    mix = nt.nodes.new("ShaderNodeMixRGB")
    mix.blend_type = "SCREEN"
    mix.inputs["Fac"].default_value = 0.25
    mix.inputs["Color2"].default_value = (0.58, 0.64, 0.66, 1.0)

    bg.inputs["Strength"].default_value = 1.45
    nt.links.new(tc.outputs["Generated"], sep.inputs["Vector"])
    nt.links.new(sep.outputs["Z"], sky_ramp.inputs["Fac"])
    nt.links.new(tc.outputs["Generated"], noise.inputs["Vector"])
    nt.links.new(sky_ramp.outputs["Color"], mix.inputs["Color1"])
    nt.links.new(noise.outputs["Fac"], mix.inputs["Fac"])
    nt.links.new(mix.outputs["Color"], bg.inputs["Color"])
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])

    # 2. Low-lying height-falloff valley mist (z = 0..38m) so skyscrapers & bridges stay crisp!
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 0.0, 19.0))
    fog_box = bpy.context.active_object
    fog_box.name = "City_ValleyMist"
    fog_box.scale = (340.0, 340.0, 38.0)
    if fog_box.name not in collection.objects:
        for col in list(fog_box.users_collection):
            col.objects.unlink(fog_box)
        collection.objects.link(fog_box)

    m_fog = bpy.data.materials.new(name="Mat_ValleyMist")
    m_fog.use_nodes = True
    fnt = m_fog.node_tree
    fnt.nodes.clear()

    f_out = fnt.nodes.new("ShaderNodeOutputMaterial")
    pvol = fnt.nodes.new("ShaderNodeVolumePrincipled")
    pvol.inputs["Color"].default_value = (0.72, 0.80, 0.78, 1.0)
    pvol.inputs["Anisotropy"].default_value = fog_aniso

    ftc = fnt.nodes.new("ShaderNodeTexCoord")
    fmap = fnt.nodes.new("ShaderNodeMapping")
    fnoise = fnt.nodes.new("ShaderNodeTexNoise")
    fnoise.inputs["Scale"].default_value = 0.035
    fnoise.inputs["Detail"].default_value = 3.0

    # Height falloff from Z=0 (dense mist) to Z=+0.5 in local object space (top of box = 0 density)
    fsep = fnt.nodes.new("ShaderNodeSeparateXYZ")
    hmap = fnt.nodes.new("ShaderNodeMapRange")
    hmap.inputs["From Min"].default_value = -0.35
    hmap.inputs["From Max"].default_value = 0.45
    hmap.inputs["To Min"].default_value = 0.0045
    hmap.inputs["To Max"].default_value = 0.0

    fmul = fnt.nodes.new("ShaderNodeMath")
    fmul.operation = "MULTIPLY"

    fnt.links.new(ftc.outputs["Object"], fmap.inputs["Vector"])
    fnt.links.new(ftc.outputs["Object"], fsep.inputs["Vector"])
    fnt.links.new(fsep.outputs["Z"], hmap.inputs["Value"])
    fnt.links.new(fmap.outputs["Vector"], fnoise.inputs["Vector"])
    fnt.links.new(fnoise.outputs["Fac"], fmul.inputs[0])
    fnt.links.new(hmap.outputs["Result"], fmul.inputs[1])
    fnt.links.new(fmul.outputs["Value"], pvol.inputs["Density"])
    fnt.links.new(pvol.outputs["Volume"], f_out.inputs["Volume"])

    fog_box.data.materials.append(m_fog)

    return {"fog_box": fog_box, "fog_mapping": fmap}
