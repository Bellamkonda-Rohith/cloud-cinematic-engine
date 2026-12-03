"""Procedural futuristic skyscrapers, recessed windows, and abandoned infrastructure."""

from __future__ import annotations

import math
import random
from typing import Any

import bmesh
import bpy


def _set_bsdf_emission(bsdf, color: tuple[float, float, float, float], strength: float) -> None:
    if "Emission Color" in bsdf.inputs:
        bsdf.inputs["Emission Color"].default_value = color
    elif "Emission" in bsdf.inputs:
        bsdf.inputs["Emission"].default_value = color
    if "Emission Strength" in bsdf.inputs:
        bsdf.inputs["Emission Strength"].default_value = strength


def create_city_materials() -> dict[str, bpy.types.Material]:
    """Create shared procedural PBR materials for weathered concrete, glass, steel, and ground."""
    mats: dict[str, bpy.types.Material] = {}

    # 1. Weathered futuristic concrete / composite
    m_conc = bpy.data.materials.new(name="Mat_WeatheredConcrete")
    m_conc.use_nodes = True
    nt = m_conc.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    tex_coord = nt.nodes.new("ShaderNodeTexCoord")
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 3.5
    noise.inputs["Detail"].default_value = 6.0
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.25
    ramp.color_ramp.elements[0].color = (0.09, 0.11, 0.10, 1.0)
    ramp.color_ramp.elements[1].position = 0.78
    ramp.color_ramp.elements[1].color = (0.24, 0.26, 0.25, 1.0)
    nt.links.new(tex_coord.outputs["Object"], noise.inputs["Vector"])
    nt.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.86
    mats["concrete"] = m_conc

    # 2. Procedural skyscraper window facade shader (hundreds of lit/dark broken windows)
    m_win = bpy.data.materials.new(name="Mat_ProceduralWindows")
    m_win.use_nodes = True
    nt = m_win.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    brick = nt.nodes.new("ShaderNodeTexBrick")
    brick.offset = 0.0
    brick.inputs["Scale"].default_value = 18.0
    brick.inputs["Mortar Size"].default_value = 0.16
    brick.inputs["Mortar Smooth"].default_value = 0.02
    brick.inputs["Color1"].default_value = (0.03, 0.06, 0.08, 1.0)
    brick.inputs["Color2"].default_value = (0.06, 0.10, 0.12, 1.0)
    brick.inputs["Mortar"].default_value = (0.14, 0.15, 0.15, 1.0)
    nt.links.new(tc.outputs["Object"], brick.inputs["Vector"])
    nt.links.new(brick.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.18
    bsdf.inputs["Metallic"].default_value = 0.55
    mats["windows"] = m_win

    # 3. Rusted steel frame / spires / bridges
    m_steel = bpy.data.materials.new(name="Mat_RustedSteel")
    m_steel.use_nodes = True
    bsdf = m_steel.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (0.16, 0.12, 0.10, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.72
    bsdf.inputs["Roughness"].default_value = 0.68
    mats["steel"] = m_steel

    # 4. Overgrown mossy ground
    m_ground = bpy.data.materials.new(name="Mat_OvergrownGround")
    m_ground.use_nodes = True
    nt = m_ground.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 6.0
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (0.05, 0.08, 0.04, 1.0)
    ramp.color_ramp.elements[1].color = (0.12, 0.16, 0.09, 1.0)
    nt.links.new(tc.outputs["Object"], noise.inputs["Vector"])
    nt.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.92
    mats["ground"] = m_ground

    # 5. Subtle relic beacon material for futuristic ruins
    m_beacon = bpy.data.materials.new(name="Mat_RelicBeacon")
    m_beacon.use_nodes = True
    bsdf = m_beacon.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (0.1, 0.6, 0.7, 1.0)
    _set_bsdf_emission(bsdf, (0.2, 0.85, 0.9, 1.0), 4.0)
    mats["beacon"] = m_beacon

    return mats


def _build_skyscraper_mesh(
    name: str,
    width: float,
    depth: float,
    height: float,
    ruined: bool,
    rng: random.Random,
    mats: dict[str, bpy.types.Material],
) -> bpy.types.Mesh:
    """Create a multi-tiered futuristic skyscraper mesh with procedural window faces and setbacks."""
    bm = bmesh.new()

    # Lower podium (40% height)
    h1 = height * 0.42
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(width, depth, h1), verts=bm.verts)
    bmesh.ops.translate(bm, vec=(0.0, 0.0, h1 * 0.5), verts=bm.verts)

    # Mid tower shaft (recessed slightly, assigned window material)
    h2 = height * (0.36 if ruined else 0.44)
    res2 = bmesh.ops.create_cube(bm, size=1.0)
    v2 = res2["verts"]
    bmesh.ops.scale(bm, vec=(width * 0.86, depth * 0.86, h2), verts=v2)
    bmesh.ops.translate(bm, vec=(0.0, 0.0, h1 + h2 * 0.5), verts=v2)

    # Upper crown / slanted or broken top
    h3 = height * (0.14 if ruined else 0.14)
    res3 = bmesh.ops.create_cube(bm, size=1.0)
    v3 = res3["verts"]
    bmesh.ops.scale(bm, vec=(width * 0.66, depth * 0.66, h3), verts=v3)
    bmesh.ops.translate(bm, vec=(0.0, 0.0, h1 + h2 + h3 * 0.5), verts=v3)

    if ruined:
        # Shear top vertices asymmetrically to look collapsed/weathered
        shear_z = rng.uniform(-height * 0.08, -height * 0.02)
        for v in v3:
            if v.co.z > h1 + h2 + h3 * 0.5 and v.co.x > 0:
                v.co.z += shear_z

    # Vertical exterior structural fins (4 corners)
    for sx in (-1, 1):
        for sy in (-1, 1):
            fin = bmesh.ops.create_cube(bm, size=1.0)
            fv = fin["verts"]
            fin_h = height * (0.82 if ruined else 0.95)
            bmesh.ops.scale(bm, vec=(width * 0.09, depth * 0.09, fin_h), verts=fv)
            bmesh.ops.translate(bm, vec=(sx * width * 0.46, sy * depth * 0.46, fin_h * 0.5), verts=fv)

    bm.faces.ensure_lookup_table()
    for f in bm.faces:
        # Side faces on mid/upper tiers use procedural window material; top/bottom/fins use concrete
        if abs(f.normal.z) < 0.4 and f.calc_center_median().z > h1 * 0.25:
            f.material_index = 1
        else:
            f.material_index = 0

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()

    mesh.materials.append(mats["concrete"])
    mesh.materials.append(mats["windows"])
    return mesh


def build_city(scene_cfg: dict[str, Any], collection: bpy.types.Collection) -> dict[str, Any]:
    """Generate the abandoned 2099 futuristic city grid, ground, and broken infrastructure."""
    rng = random.Random(int(scene_cfg["seed"]))
    city_cfg = scene_cfg["city"]
    mats = create_city_materials()

    grid_x = int(city_cfg["grid_x"])
    grid_y = int(city_cfg["grid_y"])
    block_size = float(city_cfg["block_size"])
    street_w = float(city_cfg["street_width"])
    step = block_size + street_w
    avenue_hw = float(city_cfg["avenue_half_width"])
    min_h = float(city_cfg["min_height"])
    max_h = float(city_cfg["max_height"])
    ruin_ratio = float(city_cfg["ruin_ratio"])

    # Ground plane
    ground_mesh = bpy.data.meshes.new("CityGroundMesh")
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=24, y_segments=24, size=320.0)
    for v in bm.verts:
        # Subtle terrain undulation outside central avenue
        if abs(v.co.x) > avenue_hw:
            v.co.z += math.sin(v.co.x * 0.05) * math.cos(v.co.y * 0.05) * 1.4
    bm.to_mesh(ground_mesh)
    bm.free()
    ground_mesh.materials.append(mats["ground"])
    ground_obj = bpy.data.objects.new("City_Ground", ground_mesh)
    collection.objects.link(ground_obj)

    # Create 6 reusable skyscraper mesh archetypes and instance them across the grid
    archetypes: list[tuple[bpy.types.Mesh, float, float, float, bool]] = []
    for k in range(6):
        ruined = k < max(2, int(round(6 * ruin_ratio)))
        w = rng.uniform(block_size * 0.68, block_size * 0.94)
        d = rng.uniform(block_size * 0.68, block_size * 0.94)
        h = rng.uniform(min_h, max_h)
        mesh = _build_skyscraper_mesh(f"TowerArchetype_{k}", w, d, h, ruined, rng, mats)
        archetypes.append((mesh, w, d, h, ruined))

    towers: list[dict[str, Any]] = []
    half_x = (grid_x - 1) * 0.5
    half_y = (grid_y - 1) * 0.5

    for gx in range(grid_x):
        for gy in range(grid_y):
            wx = (gx - half_x) * step
            wy = (gy - half_y) * step
            # Keep central X=0 avenue clear for dramatic canyon fly-through
            if abs(wx) < avenue_hw:
                continue

            mesh, w, d, h, ruined = archetypes[(gx * 7 + gy * 3) % len(archetypes)]
            scale_z = rng.uniform(0.85, 1.18)
            obj = bpy.data.objects.new(f"Tower_{gx}_{gy}", mesh)
            obj.location = (wx, wy, 0.0)
            obj.scale = (1.0, 1.0, scale_z)
            obj.rotation_euler = (0.0, 0.0, rng.choice([0.0, math.pi * 0.5, math.pi, -math.pi * 0.5]))
            collection.objects.link(obj)

            actual_h = h * scale_z
            towers.append(
                {
                    "id": obj.name,
                    "x": wx,
                    "y": wy,
                    "width": w,
                    "depth": d,
                    "height": actual_h,
                    "rooftop_z": actual_h * (0.90 if ruined else 0.98),
                    "ruined": ruined,
                    "object": obj,
                }
            )

            # Add spire or relic beacon on taller intact towers
            if not ruined and actual_h > (min_h + max_h) * 0.55:
                bpy.ops.mesh.primitive_cylinder_add(radius=0.35, depth=14.0, location=(wx, wy, actual_h + 6.5))
                spire = bpy.context.active_object
                spire.name = f"Spire_{gx}_{gy}"
                spire.data.materials.append(mats["steel"])

                bpy.ops.mesh.primitive_uv_sphere_add(radius=0.65, location=(wx, wy, actual_h + 13.8))
                beacon = bpy.context.active_object
                beacon.name = f"Beacon_{gx}_{gy}"
                beacon.data.materials.append(mats["beacon"])

    # Abandoned elevated highway viaduct down the canyon edge
    for idx, hy in enumerate(range(-120, 125, 22)):
        if idx % 5 == 3:
            # Collapsed gap in highway
            continue
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(-6.5, float(hy), 9.5))
        deck = bpy.context.active_object
        deck.name = f"HighwayDeck_{idx}"
        deck.scale = (9.0, 19.5, 1.4)
        if idx % 5 == 2:
            deck.rotation_euler = (0.14, -0.06, 0.0)
            deck.location.z = 7.4
        deck.data.materials.append(mats["concrete"])

        # Support pillar
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(-6.5, float(hy), 4.5))
        pillar = bpy.context.active_object
        pillar.name = f"HighwayPillar_{idx}"
        pillar.scale = (2.4, 2.4, 9.0)
        pillar.data.materials.append(mats["concrete"])

    return {"towers": towers, "materials": mats}
