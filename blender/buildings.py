"""Detailed futuristic skyscrapers with 3D window bays, broken edges, exposed steel, and PBR weathering."""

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
    """Create multi-layered PBR materials with bump/roughness maps and moss weathering."""
    mats: dict[str, bpy.types.Material] = {}

    # 1. Weathered futuristic concrete + procedural moss staining + bump relief
    m_conc = bpy.data.materials.new(name="Mat_WeatheredConcrete")
    m_conc.use_nodes = True
    nt = m_conc.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 0.18
    noise.inputs["Detail"].default_value = 8.0
    noise.inputs["Roughness"].default_value = 0.65

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.30
    ramp.color_ramp.elements[0].color = (0.14, 0.17, 0.14, 1.0)  # Moss-stained dark concrete
    e_mid = ramp.color_ramp.elements.new(0.55)
    e_mid.color = (0.28, 0.30, 0.29, 1.0)  # Weathered titanium concrete
    ramp.color_ramp.elements[2].position = 0.82
    ramp.color_ramp.elements[2].color = (0.42, 0.43, 0.41, 1.0)  # Sunlit bleached slab

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.35
    bump.inputs["Distance"].default_value = 0.2

    nt.links.new(tc.outputs["Object"], noise.inputs["Vector"])
    nt.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    bsdf.inputs["Roughness"].default_value = 0.82
    mats["concrete"] = m_conc

    # 2. Reflective futuristic curtain-wall glass (intact)
    m_glass = bpy.data.materials.new(name="Mat_ReflectiveGlass")
    m_glass.use_nodes = True
    nt = m_glass.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 0.45
    noise.inputs["Detail"].default_value = 5.0
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (0.04, 0.11, 0.14, 1.0)
    ramp.color_ramp.elements[1].color = (0.12, 0.24, 0.28, 1.0)
    nt.links.new(tc.outputs["Object"], noise.inputs["Vector"])
    nt.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Metallic"].default_value = 0.85
    bsdf.inputs["Roughness"].default_value = 0.12
    mats["glass"] = m_glass

    # 3. Dark shattered interior cavity
    m_dark = bpy.data.materials.new(name="Mat_BrokenInterior")
    m_dark.use_nodes = True
    bsdf = m_dark.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (0.02, 0.025, 0.025, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.95
    mats["interior"] = m_dark

    # 4. Rusted structural steel / I-beams / spires / bridges
    m_steel = bpy.data.materials.new(name="Mat_RustedSteel")
    m_steel.use_nodes = True
    nt = m_steel.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 0.6
    noise.inputs["Detail"].default_value = 6.0
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (0.16, 0.09, 0.06, 1.0)
    ramp.color_ramp.elements[1].color = (0.28, 0.18, 0.13, 1.0)
    nt.links.new(tc.outputs["Object"], noise.inputs["Vector"])
    nt.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Metallic"].default_value = 0.78
    bsdf.inputs["Roughness"].default_value = 0.62
    mats["steel"] = m_steel

    # 5. Mossy overgrown jungle ground
    m_ground = bpy.data.materials.new(name="Mat_OvergrownGround")
    m_ground.use_nodes = True
    nt = m_ground.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 0.12
    noise.inputs["Detail"].default_value = 8.0
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (0.05, 0.10, 0.04, 1.0)
    ramp.color_ramp.elements[1].color = (0.14, 0.22, 0.09, 1.0)
    nt.links.new(tc.outputs["Object"], noise.inputs["Vector"])
    nt.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.90
    mats["ground"] = m_ground

    # 6. Relic cyan beacon
    m_beacon = bpy.data.materials.new(name="Mat_RelicBeacon")
    m_beacon.use_nodes = True
    bsdf = m_beacon.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (0.2, 0.8, 0.9, 1.0)
    _set_bsdf_emission(bsdf, (0.25, 0.85, 0.95, 1.0), 6.0)
    mats["beacon"] = m_beacon

    return mats


def _add_box(bm: bmesh.types.BMesh, center: tuple[float, float, float], size: tuple[float, float, float], mat_idx: int) -> list[bmesh.types.BMVert]:
    res = bmesh.ops.create_cube(bm, size=1.0)
    verts = res["verts"]
    bmesh.ops.scale(bm, vec=size, verts=verts)
    bmesh.ops.translate(bm, vec=center, verts=verts)
    vert_set = set(verts)
    for f in bm.faces:
        if all(v in vert_set for v in f.verts):
            f.material_index = mat_idx
    return verts


def _build_detailed_skyscraper(
    name: str,
    style: int,
    width: float,
    depth: float,
    height: float,
    ruined: bool,
    rng: random.Random,
    mats: dict[str, bpy.types.Material],
) -> tuple[bpy.types.Mesh, list[tuple[float, float, float, float, float]]]:
    """Build a multi-tier futuristic skyscraper with 3D recessed windows, broken bays, and exposed steel."""
    bm = bmesh.new()
    broken_bays: list[tuple[float, float, float, float, float]] = []  # (local_x, local_y, local_z, nx, ny)

    floor_h = 4.2
    floors = max(8, int(height / floor_h))
    actual_h = floors * floor_h

    # Core dark interior shaft (shows inside broken windows!)
    _add_box(bm, (0.0, 0.0, actual_h * 0.48), (width * 0.84, depth * 0.84, actual_h * 0.96), 2)

    # Architectural variation across 4 distinct futuristic tower silhouettes
    for fl in range(floors):
        z0 = fl * floor_h
        frac = fl / float(floors)

        if style == 0:
            # Tapered Setback Megatower
            shrink = 1.0 if frac < 0.45 else (0.86 if frac < 0.78 else 0.70)
        elif style == 1:
            # Cantilevered Terraced Tower
            shrink = 1.0 - 0.25 * math.floor(frac * 3.0) / 3.0
        elif style == 2:
            # Chamfered / Ribbed Spire
            shrink = 1.0 - 0.32 * (frac ** 1.3)
        else:
            # Twin-Tier Offset Tower
            shrink = 0.95 if frac < 0.6 else 0.72

        fw = width * shrink
        fd = depth * shrink

        # Skip upper corner bays on ruined towers to create jagged damaged silhouettes
        damaged_floor = ruined and frac > 0.62 and rng.random() < 0.42

        # Concrete floor slab ledge (creates crisp 3D horizontal shadow lines!)
        _add_box(bm, (0.0, 0.0, z0 + 0.35), (fw + 0.8, fd + 0.8, 0.7), 0)

        # Corner structural concrete piers
        for sx in (-1, 1):
            for sy in (-1, 1):
                if damaged_floor and sx > 0 and sy > 0:
                    # Exposed rusted steel rebar instead of concrete corner!
                    _add_box(
                        bm,
                        (sx * fw * 0.45, sy * fd * 0.45, z0 + floor_h * 0.5),
                        (0.45, 0.45, floor_h * 1.15),
                        3,
                    )
                else:
                    _add_box(
                        bm,
                        (sx * fw * 0.45, sy * fd * 0.45, z0 + floor_h * 0.5),
                        (fw * 0.14, fd * 0.14, floor_h),
                        0,
                    )

        # Recessed glass window bays + vertical steel mullions on all 4 facades
        bays = 4
        for side_idx, (nx, ny) in enumerate(((1, 0), (-1, 0), (0, 1), (0, -1))):
            for b in range(bays):
                u = ((b + 0.5) / bays - 0.5) * 0.74
                if nx != 0:
                    bx = nx * (fw * 0.46)
                    by = u * fd
                    bsx, bsy = 0.35, (fd * 0.72) / bays * 0.82
                else:
                    bx = u * fw
                    by = ny * (fd * 0.46)
                    bsx, bsy = (fw * 0.72) / bays * 0.82, 0.35

                is_broken = (ruined and rng.random() < 0.36) or (not ruined and rng.random() < 0.12)
                if is_broken:
                    # Record broken bay for greenery/vines to sprout out of!
                    if fl >= 2 and len(broken_bays) < 28:
                        broken_bays.append((bx, by, z0 + floor_h * 0.4, float(nx), float(ny)))
                    # Add jagged broken mullion frame
                    _add_box(bm, (bx, by, z0 + floor_h * 0.82), (bsx, bsy, 0.35), 3)
                else:
                    # Intact reflective glass panel + slim vertical mullion
                    _add_box(bm, (bx, by, z0 + floor_h * 0.52), (bsx, bsy, floor_h * 0.78), 1)
                    _add_box(bm, (bx + nx * 0.22, by + ny * 0.22, z0 + floor_h * 0.52), (0.28, 0.28, floor_h * 0.84), 3)

    # Rooftop mechanical penthouse / communications mast / rusted crane frame
    top_w = width * 0.55
    top_d = depth * 0.55
    if not ruined:
        _add_box(bm, (0.0, 0.0, actual_h + 2.2), (top_w * 0.55, top_d * 0.55, 4.4), 0)
        _add_box(bm, (top_w * 0.18, -top_d * 0.15, actual_h + 8.0), (0.5, 0.5, 11.0), 3)
    else:
        # Exposed rooftop steel truss lattice
        for rx in (-top_w * 0.28, top_w * 0.28):
            _add_box(bm, (rx, 0.0, actual_h + 3.0), (0.6, top_d * 0.7, 0.6), 3)
        _add_box(bm, (-top_w * 0.15, 0.0, actual_h + 5.5), (0.55, 0.55, 9.0), 3)

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()

    mesh.materials.append(mats["concrete"])   # 0
    mesh.materials.append(mats["glass"])      # 1
    mesh.materials.append(mats["interior"])   # 2
    mesh.materials.append(mats["steel"])      # 3
    return mesh, broken_bays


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

    # Undulating mossy city ground
    ground_mesh = bpy.data.meshes.new("CityGroundMesh")
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=32, y_segments=32, size=340.0)
    for v in bm.verts:
        if abs(v.co.x) > avenue_hw:
            v.co.z += math.sin(v.co.x * 0.06) * math.cos(v.co.y * 0.06) * 1.6
    bm.to_mesh(ground_mesh)
    bm.free()
    ground_mesh.materials.append(mats["ground"])
    ground_obj = bpy.data.objects.new("City_Ground", ground_mesh)
    collection.objects.link(ground_obj)

    # Build 8 detailed reusable architectural archetypes (instanced across the grid)
    archetypes = []
    for k in range(8):
        ruined = k < max(3, int(round(8 * ruin_ratio)))
        w = rng.uniform(block_size * 0.72, block_size * 0.96)
        d = rng.uniform(block_size * 0.72, block_size * 0.96)
        h = rng.uniform(min_h, max_h)
        mesh, broken_bays = _build_detailed_skyscraper(
            f"TowerArchetype_{k}", k % 4, w, d, h, ruined, rng, mats
        )
        archetypes.append((mesh, w, d, h, ruined, broken_bays))

    towers: list[dict[str, Any]] = []
    half_x = (grid_x - 1) * 0.5
    half_y = (grid_y - 1) * 0.5

    for gx in range(grid_x):
        for gy in range(grid_y):
            wx = (gx - half_x) * step
            wy = (gy - half_y) * step
            if abs(wx) < avenue_hw:
                continue

            mesh, w, d, h, ruined, broken_bays = archetypes[(gx * 5 + gy * 3) % len(archetypes)]
            scale_z = rng.uniform(0.88, 1.15)
            rot_z = rng.choice([0.0, math.pi * 0.5, math.pi, -math.pi * 0.5])
            obj = bpy.data.objects.new(f"Tower_{gx}_{gy}", mesh)
            obj.location = (wx, wy, 0.0)
            obj.scale = (1.0, 1.0, scale_z)
            obj.rotation_euler = (0.0, 0.0, rot_z)
            collection.objects.link(obj)

            # Transform broken window bay coordinates to world space for vegetation/vines
            cos_r, sin_r = math.cos(rot_z), math.sin(rot_z)
            world_bays = []
            for lx, ly, lz, nx, ny in broken_bays:
                gx_w = wx + (lx * cos_r - ly * sin_r)
                gy_w = wy + (lx * sin_r + ly * cos_r)
                wnx = nx * cos_r - ny * sin_r
                wny = nx * sin_r + ny * cos_r
                world_bays.append((gx_w, gy_w, lz * scale_z, wnx, wny))

            actual_h = h * scale_z
            towers.append(
                {
                    "id": obj.name,
                    "x": wx,
                    "y": wy,
                    "width": w,
                    "depth": d,
                    "height": actual_h,
                    "rooftop_z": actual_h * 0.96,
                    "ruined": ruined,
                    "object": obj,
                    "broken_bays": world_bays,
                }
            )

            # Relic cyan beacon on taller intact towers
            if not ruined and actual_h > (min_h + max_h) * 0.58:
                bpy.ops.mesh.primitive_uv_sphere_add(radius=0.6, location=(wx, wy, actual_h + 13.8))
                beacon = bpy.context.active_object
                beacon.name = f"Beacon_{gx}_{gy}"
                beacon.data.materials.append(mats["beacon"])

    # Damaged elevated highway viaduct + rubble along the central canyon
    for idx, hy in enumerate(range(-130, 135, 22)):
        if idx % 4 == 2:
            continue
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(-6.0, float(hy), 11.0))
        deck = bpy.context.active_object
        deck.name = f"HighwayDeck_{idx}"
        deck.scale = (10.5, 20.0, 1.5)
        if idx % 4 == 1:
            deck.rotation_euler = (0.16, -0.08, 0.0)
            deck.location.z = 8.2
        deck.data.materials.append(mats["concrete"])

        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(-6.0, float(hy), 5.2))
        pillar = bpy.context.active_object
        pillar.name = f"HighwayPillar_{idx}"
        pillar.scale = (2.6, 2.6, 10.4)
        pillar.data.materials.append(mats["concrete"])

    return {"towers": towers, "materials": mats}
