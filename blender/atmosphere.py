"""Overcast cloudy sky and drifting volumetric fog for THE LOST CIVILIZATION 2099."""

from __future__ import annotations

from typing import Any

import bpy


def setup_atmosphere(scene_cfg: dict[str, Any], collection: bpy.types.Collection) -> dict[str, Any]:
    """Configure procedural overcast cloudy sky world and volumetric fog domain."""
    atmo_cfg = scene_cfg["atmosphere"]
    fog_density = float(atmo_cfg["fog_density"])
    fog_aniso = float(atmo_cfg["fog_anisotropy"])

    # 1. Procedural overcast cloudy World shader
    world = bpy.context.scene.world or bpy.data.worlds.new("OvercastWorld")
    bpy.context.scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 3.2
    noise.inputs["Detail"].default_value = 7.0
    noise.inputs["Roughness"].default_value = 0.65

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.25
    ramp.color_ramp.elements[0].color = (0.16, 0.21, 0.24, 1.0)
    ramp.color_ramp.elements[1].position = 0.78
    ramp.color_ramp.elements[1].color = (0.46, 0.52, 0.54, 1.0)

    bg.inputs["Strength"].default_value = 1.15
    nt.links.new(tc.outputs["Generated"], sep.inputs["Vector"])
    nt.links.new(tc.outputs["Generated"], noise.inputs["Vector"])
    nt.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bg.inputs["Color"])
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])

    # 2. Volumetric Fog Domain covering the city canyon & towers
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 0.0, 55.0))
    fog_box = bpy.context.active_object
    fog_box.name = "City_VolumetricFog"
    fog_box.scale = (340.0, 340.0, 125.0)
    if fog_box.name not in collection.objects:
        for col in list(fog_box.users_collection):
            col.objects.unlink(fog_box)
        collection.objects.link(fog_box)

    m_fog = bpy.data.materials.new(name="Mat_CityFog")
    m_fog.use_nodes = True
    fnt = m_fog.node_tree
    fnt.nodes.clear()

    f_out = fnt.nodes.new("ShaderNodeOutputMaterial")
    pvol = fnt.nodes.new("ShaderNodeVolumePrincipled")
    pvol.inputs["Color"].default_value = (0.62, 0.70, 0.72, 1.0)
    pvol.inputs["Anisotropy"].default_value = fog_aniso

    ftc = fnt.nodes.new("ShaderNodeTexCoord")
    fmap = fnt.nodes.new("ShaderNodeMapping")
    fnoise = fnt.nodes.new("ShaderNodeTexNoise")
    fnoise.inputs["Scale"].default_value = 0.025
    fnoise.inputs["Detail"].default_value = 3.0

    fmath = fnt.nodes.new("ShaderNodeMath")
    fmath.operation = "MULTIPLY"
    fmath.inputs[1].default_value = fog_density

    fnt.links.new(ftc.outputs["Object"], fmap.inputs["Vector"])
    fnt.links.new(fmap.outputs["Vector"], fnoise.inputs["Vector"])
    fnt.links.new(fnoise.outputs["Fac"], fmath.inputs[0])
    fnt.links.new(fmath.outputs["Value"], pvol.inputs["Density"])
    fnt.links.new(pvol.outputs["Volume"], f_out.inputs["Volume"])

    fog_box.data.materials.append(m_fog)

    return {"fog_box": fog_box, "fog_mapping": fmap}
