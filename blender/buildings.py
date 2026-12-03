"""Photorealistic modular skyscrapers (Bevel + PBR + AO dirt), wet asphalt road, debris, and distant skyline ring."""

from __future__ import annotations

import math
import random
from pathlib import Path
from typing import Any

import bmesh
import bpy


DL_DIR = Path("assets/downloaded")


def _find_tex(role: str, map_name: str) -> Path | None:
    role_dir = DL_DIR / role
    if not role_dir.exists():
        return None
    for ext in ("jpg", "png", "exr"):
        p = role_dir / f"{map_name}.{ext}"
        if p.exists():
            return p.resolve()
    return None


def _build_pbr_material(
    name: str,
    role: str,
    scale: float,
    fallback_rgb: tuple[float, float, float, float],
    roughness_default: float = 0.78,
    metallic: float = 0.0,
    ao_dirt: bool = True,
    wet_puddles: bool = False,
) -> bpy.types.Material:
    """Create a Box-projected PBR material from downloaded CC0 maps with AO dirt & puddle support."""
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Metallic"].default_value = metallic

    tc = nt.nodes.new("ShaderNodeTexCoord")
    mapping = nt.nodes.new("ShaderNodeMapping")
    mapping.inputs["Scale"].default_value = (scale, scale, scale)
    nt.links.new(tc.outputs["Object"], mapping.inputs["Vector"])

    col_path = _find_tex(role, "color")
    rough_path = _find_tex(role, "roughness")
    norm_path = _find_tex(role, "normal")

    # Base Color (CC0 Image + optional Ambient Occlusion grime multiply)
    if col_path:
        tex_c = nt.nodes.new("ShaderNodeTexImage")
        tex_c.image = bpy.data.images.load(str(col_path), check_existing=True)
        tex_c.projection = "BOX"
        tex_c.projection_blend = 0.25
        nt.links.new(mapping.outputs["Vector"], tex_c.inputs["Vector"])
        base_out = tex_c.outputs["Color"]
    else:
        noise = nt.nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = scale * 2.5
        noise.inputs["Detail"].default_value = 8.0
        ramp = nt.nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].color = (fallback_rgb[0] * 0.6, fallback_rgb[1] * 0.6, fallback_rgb[2] * 0.6, 1.0)
        ramp.color_ramp.elements[1].color = fallback_rgb
        nt.links.new(mapping.outputs["Vector"], noise.inputs["Vector"])
        nt.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
        base_out = ramp.outputs["Color"]

    if ao_dirt:
        ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
        ao.samples = 8
        ao.inputs["Distance"].default_value = 3.5
        nt.links.new(base_out, ao.inputs["Color"])
        mix_ao = nt.nodes.new("ShaderNodeMixRGB")
        mix_ao.blend_type = "MULTIPLY"
        mix_ao.inputs["Fac"].default_value = 0.65
        nt.links.new(base_out, mix_ao.inputs["Color1"])
        nt.links.new(ao.outputs["AO"], mix_ao.inputs["Color2"])
        nt.links.new(mix_ao.outputs["Color"], bsdf.inputs["Base Color"])
    else:
        nt.links.new(base_out, bsdf.inputs["Base Color"])

    # Roughness (with wet puddle patches for road)
    if wet_puddles:
        p_noise = nt.nodes.new("ShaderNodeTexNoise")
        p_noise.inputs["Scale"].default_value = 0.06
        p_noise.inputs["Detail"].default_value = 5.0
        p_ramp = nt.nodes.new("ShaderNodeValToRGB")
        p_ramp.color_ramp.elements[0].position = 0.42
        p_ramp.color_ramp.elements[0].color = (0.04, 0.04, 0.04, 1.0)  # Reflective rain puddle
        p_ramp.color_ramp.elements[1].position = 0.56
        p_ramp.color_ramp.elements[1].color = (0.78, 0.78, 0.78, 1.0)  # Damp asphalt
        nt.links.new(tc.outputs["Object"], p_noise.inputs["Vector"])
        nt.links.new(p_noise.outputs["Fac"], p_ramp.inputs["Fac"])
        nt.links.new(p_ramp.outputs["Color"], bsdf.inputs["Roughness"])
    elif rough_path:
        tex_r = nt.nodes.new("ShaderNodeTexImage")
        img_r = bpy.data.images.load(str(rough_path), check_existing=True)
        img_r.colorspace_settings.name = "Non-Color"
        tex_r.image = img_r
        tex_r.projection = "BOX"
        tex_r.projection_blend = 0.25
        nt.links.new(mapping.outputs["Vector"], tex_r.inputs["Vector"])
        nt.links.new(tex_r.outputs["Color"], bsdf.inputs["Roughness"])
    else:
        bsdf.inputs["Roughness"].default_value = roughness_default

    # Normal Map
    if norm_path:
        tex_n = nt.nodes.new("ShaderNodeTexImage")
        img_n = bpy.data.images.load(str(norm_path), check_existing=True)
        img_n.colorspace_settings.name = "Non-Color"
        tex_n.image = img_n
        tex_n.projection = "BOX"
        tex_n.projection_blend = 0.25
        nmap = nt.nodes.new("ShaderNodeNormalMap")
        nmap.inputs["Strength"].default_value = 0.85
        nt.links.new(mapping.outputs["Vector"], tex_n.inputs["Vector"])
        nt.links.new(tex_n.outputs["Color"], nmap.inputs["Color"])
        nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])

    return mat


def create_city_materials() -> dict[str, bpy.types.Material]:
    """Create PBR materials for weathered concrete, reflective glass, rusted steel, wet asphalt, and moss."""
    mats: dict[str, bpy.types.Material] = {}
    mats["concrete"] = _build_pbr_material("Mat_WeatheredConcrete", "concrete", 0.14, (0.30, 0.31, 0.29, 1.0), 0.84, 0.0, ao_dirt=True)
    mats["steel"] = _build_pbr_material("Mat_RustedSteel", "rust", 0.22, (0.24, 0.14, 0.10, 1.0), 0.58, 0.78, ao_dirt=True)
    mats["asphalt"] = _build_pbr_material("Mat_WetAsphalt", "asphalt", 0.18, (0.10, 0.11, 0.11, 1.0), 0.65, 0.0, ao_dirt=True, wet_puddles=True)

    # Reflective futuristic curtain-wall glass with subtle bump distortion
    m_glass = bpy.data.materials.new(name="Mat_ReflectiveGlass")
    m_glass.use_nodes = True
    nt = m_glass.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 0.4
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.06
    nt.links.new(tc.outputs["Object"], noise.inputs["Vector"])
    nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    bsdf.inputs["Base Color"].default_value = (0.04, 0.09, 0.11, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.88
    bsdf.inputs["Roughness"].default_value = 0.08
    mats["glass"] = m_glass

    # Dark interior slabs behind broken panes
    m_dark = bpy.data.materials.new(name="Mat_BrokenInterior")
    m_dark.use_nodes = True
    bsdf_d = m_dark.node_tree.nodes.get("Principled BSDF")
    bsdf_d.inputs["Base Color"].default_value = (0.015, 0.018, 0.02, 1.0)
    bsdf_d.inputs["Roughness"].default_value = 0.95
    mats["interior"] = m_dark

    # Distant silhouette tower material
    m_bg = bpy.data.materials.new(name="Mat_SkylineSilhouette")
    m_bg.use_nodes = True
    bsdf_b = m_bg.node_tree.nodes.get("Principled BSDF")
    bsdf_b.inputs["Base Color"].default_value = (0.14, 0.17, 0.19, 1.0)
    bsdf_b.inputs["Roughness"].default_value = 0.85
    mats["skyline"] = m_bg

    # Mossy verge ground
    m_moss = bpy.data.materials.new(name="Mat_OvergrownMoss")
    m_moss.use_nodes = True
    nt_m = m_moss.node_tree
    bsdf_m = nt_m.nodes.get("Principled BSDF")
    tc_m = nt_m.nodes.new("ShaderNodeTexCoord")
    n_m = nt_m.nodes.new("ShaderNodeTexNoise")
    n_m.inputs["Scale"].default_value = 0.15
    n_m.inputs["Detail"].default_value = 8.0
    r_m = nt_m.nodes.new("ShaderNodeValToRGB")
    r_m.color_ramp.elements[0].color = (0.04, 0.09, 0.03, 1.0)
    r_m.color_ramp.elements[1].color = (0.11, 0.18, 0.06, 1.0)
    nt_m.links.new(tc_m.outputs["Object"], n_m.inputs["Vector"])
    nt_m.links.new(n_m.outputs["Fac"], r_m.inputs["Fac"])
    nt_m.links.new(r_m.outputs["Color"], bsdf_m.inputs["Base Color"])
    bsdf_m.inputs["Roughness"].default_value = 0.88
    mats["ground"] = m_moss

    return mats


def _add_box(bm: bmesh.types.BMesh, center: tuple[float, float, float], size: tuple[float, float, float], mat_idx: int) -> None:
    res = bmesh.ops.create_cube(bm, size=1.0)
    verts = res["verts"]
    bmesh.ops.scale(bm, vec=size, verts=verts)
    bmesh.ops.translate(bm, vec=center, verts=verts)
    vset = set(verts)
    for f in bm.faces:
        if all(v in vset for v in f.verts):
            f.material_index = mat_idx


def _build_detailed_skyscraper(
    name: str,
    style: int,
    width: float,
    depth: float,
    height: float,
    ruined: bool,
    rng: random.Random,
    mats: dict[str, bpy.types.Material],
) -> tuple[bpy.types.Mesh, list[tuple[float, float, float, float, float]], list[tuple[float, float, float]]]:
    """Build modular futuristic skyscraper with recessed curtain-wall glass, broken panes, and rooftop props."""
    bm = bmesh.new()
    broken_bays: list[tuple[float, float, float, float, float]] = []
    ledge_anchors: list[tuple[float, float, float]] = []

    floor_h = 4.2
    floors = max(10, int(height / floor_h))
    actual_h = floors * floor_h

    # Dark interior core + floor slabs visible through broken glass
    _add_box(bm, (0.0, 0.0, actual_h * 0.48), (width * 0.82, depth * 0.82, actual_h * 0.96), 2)

    for fl in range(floors):
        z0 = fl * floor_h
        frac = fl / float(floors)

        if style == 0:
            shrink = 1.0 if frac < 0.42 else (0.84 if frac < 0.76 else 0.68)
        elif style == 1:
            shrink = 1.0 - 0.28 * math.floor(frac * 3.0) / 3.0
        elif style == 2:
            shrink = 1.0 - 0.34 * (frac ** 1.25)
        elif style == 3:
            shrink = 0.96 if frac < 0.55 else 0.70
        else:
            # Cantilevered mid-deck overhang
            shrink = 0.88 if 0.35 < frac < 0.52 else (1.0 if frac <= 0.35 else 0.76)

        fw = width * shrink
        fd = depth * shrink
        damaged_floor = ruined and frac > 0.62 and rng.random() < 0.40

        # Concrete floor slab ledge
        _add_box(bm, (0.0, 0.0, z0 + 0.35), (fw + 0.9, fd + 0.9, 0.72), 0)
        if fl % 4 == 2:
            ledge_anchors.append((fw * 0.5, rng.uniform(-fd * 0.3, fd * 0.3), z0 + 0.72))

        # Corner piers (or exposed rusted steel on damaged upper bays)
        for sx in (-1, 1):
            for sy in (-1, 1):
                if damaged_floor and sx > 0 and sy > 0:
                    _add_box(bm, (sx * fw * 0.45, sy * fd * 0.45, z0 + floor_h * 0.5), (0.45, 0.45, floor_h * 1.15), 3)
                else:
                    _add_box(bm, (sx * fw * 0.45, sy * fd * 0.45, z0 + floor_h * 0.5), (fw * 0.14, fd * 0.14, floor_h), 0)

        bays = 4
        for nx, ny in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            for b in range(bays):
                u = ((b + 0.5) / bays - 0.5) * 0.74
                if nx != 0:
                    bx, by = nx * (fw * 0.46), u * fd
                    bsx, bsy = 0.30, (fd * 0.72) / bays * 0.82
                else:
                    bx, by = u * fw, ny * (fd * 0.46)
                    bsx, bsy = (fw * 0.72) / bays * 0.82, 0.30

                is_broken = (ruined and rng.random() < 0.30) or (not ruined and rng.random() < 0.15)
                if is_broken:
                    if fl >= 2 and len(broken_bays) < 32:
                        broken_bays.append((bx, by, z0 + floor_h * 0.35, float(nx), float(ny)))
                    _add_box(bm, (bx, by, z0 + floor_h * 0.82), (bsx, bsy, 0.28), 3)
                else:
                    _add_box(bm, (bx, by, z0 + floor_h * 0.52), (bsx, bsy, floor_h * 0.78), 1)
                    _add_box(bm, (bx + nx * 0.22, by + ny * 0.22, z0 + floor_h * 0.52), (0.24, 0.24, floor_h * 0.84), 3)

    # Rooftop mechanical structures (HVAC units, water tanks, antennas, broken railings)
    top_w, top_d = width * 0.56, depth * 0.56
    _add_box(bm, (-top_w * 0.18, top_d * 0.15, actual_h + 1.4), (top_w * 0.34, top_d * 0.28, 2.8), 0)  # HVAC
    _add_box(bm, (top_w * 0.22, -top_d * 0.20, actual_h + 1.8), (2.2, 2.2, 3.6), 3)  # Water tank / tower
    _add_box(bm, (0.0, 0.0, actual_h + 6.5), (0.4, 0.4, 13.0), 3)  # Comms antenna

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()

    mesh.materials.append(mats["concrete"])  # 0
    mesh.materials.append(mats["glass"])     # 1
    mesh.materials.append(mats["interior"])  # 2
    mesh.materials.append(mats["steel"])     # 3
    return mesh, broken_bays, ledge_anchors


def _build_background_skyline_ring(mats: dict[str, bpy.types.Material], collection: bpy.types.Collection, seed: int) -> None:
    """Place tall varied silhouette towers at 300m-900m distance so the horizon is never empty."""
    rng = random.Random(seed + 777)
    bm = bmesh.new()
    for i in range(48):
        ang = (math.tau * i) / 48.0 + rng.uniform(-0.04, 0.04)
        dist = rng.uniform(300.0, 860.0)
        tx = math.cos(ang) * dist
        ty = math.sin(ang) * dist
        tw = rng.uniform(28.0, 58.0)
        td = rng.uniform(28.0, 58.0)
        th = rng.uniform(110.0, 290.0)
        _add_box(bm, (tx, ty, th * 0.5), (tw, td, th), 0)
        if i % 2 == 0:
            _add_box(bm, (tx, ty, th + 14.0), (tw * 0.55, td * 0.55, 28.0), 0)

    mesh = bpy.data.meshes.new("BackgroundSkylineRingMesh")
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(mats["skyline"])
    obj = bpy.data.objects.new("Background_SkylineRing", mesh)
    collection.objects.link(obj)


def build_city(scene_cfg: dict[str, Any], collection: bpy.types.Collection) -> dict[str, Any]:
    """Generate the photorealistic 2099 abandoned city, wet asphalt road, debris, and distant skyline."""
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

    # 1. Subdivided wet/cracked asphalt avenue road + overgrown mossy verges
    road_bm = bmesh.new()
    bmesh.ops.create_grid(road_bm, x_segments=16, y_segments=64, size=1.0)
    bmesh.ops.scale(road_bm, vec=(avenue_hw * 2.1, 460.0, 1.0), verts=road_bm.verts)
    for v in road_bm.verts:
        v.co.z = 0.08 + math.sin(v.co.x * 0.4) * math.cos(v.co.y * 0.15) * 0.18
    road_mesh = bpy.data.meshes.new("WetAsphaltRoadMesh")
    road_bm.to_mesh(road_mesh)
    road_bm.free()
    road_mesh.materials.append(mats["asphalt"])
    road_obj = bpy.data.objects.new("City_WetRoad", road_mesh)
    collection.objects.link(road_obj)

    ground_bm = bmesh.new()
    bmesh.ops.create_grid(ground_bm, x_segments=32, y_segments=32, size=950.0)
    for v in ground_bm.verts:
        if abs(v.co.x) > avenue_hw:
            v.co.z += math.sin(v.co.x * 0.04) * math.cos(v.co.y * 0.04) * 1.8
    ground_mesh = bpy.data.meshes.new("CityGroundMesh")
    ground_bm.to_mesh(ground_mesh)
    ground_bm.free()
    ground_mesh.materials.append(mats["ground"])
    ground_obj = bpy.data.objects.new("City_Ground", ground_mesh)
    collection.objects.link(ground_obj)

    # 2. Build 8 detailed reusable architectural archetypes with Bevel modifier
    archetypes = []
    for k in range(8):
        ruined = k < max(3, int(round(8 * ruin_ratio)))
        w = rng.uniform(block_size * 0.72, block_size * 0.96)
        d = rng.uniform(block_size * 0.72, block_size * 0.96)
        h = rng.uniform(min_h, max_h)
        mesh, broken_bays, ledges = _build_detailed_skyscraper(f"TowerArchetype_{k}", k % 5, w, d, h, ruined, rng, mats)
        archetypes.append((mesh, w, d, h, ruined, broken_bays, ledges))

    towers: list[dict[str, Any]] = []
    half_x = (grid_x - 1) * 0.5
    half_y = (grid_y - 1) * 0.5

    for gx in range(grid_x):
        for gy in range(grid_y):
            wx = (gx - half_x) * step
            wy = (gy - half_y) * step
            if abs(wx) < avenue_hw:
                continue

            mesh, w, d, h, ruined, broken_bays, ledges = archetypes[(gx * 5 + gy * 3) % len(archetypes)]
            scale_z = rng.uniform(0.88, 1.16)
            rot_z = rng.choice([0.0, math.pi * 0.5, math.pi, -math.pi * 0.5])
            obj = bpy.data.objects.new(f"Tower_{gx}_{gy}", mesh)
            obj.location = (wx, wy, 0.0)
            obj.scale = (1.0, 1.0, scale_z)
            obj.rotation_euler = (0.0, 0.0, rot_z)
            bev = obj.modifiers.new(name="EdgeBevel", type="BEVEL")
            bev.width = 0.16
            bev.segments = 2
            bev.limit_method = "ANGLE"
            collection.objects.link(obj)

            cos_r, sin_r = math.cos(rot_z), math.sin(rot_z)
            world_bays = [
                (wx + lx * cos_r - ly * sin_r, wy + lx * sin_r + ly * cos_r, lz * scale_z, nx * cos_r - ny * sin_r, nx * sin_r + ny * cos_r)
                for lx, ly, lz, nx, ny in broken_bays
            ]
            world_ledges = [
                (wx + lx * cos_r - ly * sin_r, wy + lx * sin_r + ly * cos_r, lz * scale_z)
                for lx, ly, lz in ledges
            ]

            towers.append(
                {
                    "id": obj.name,
                    "x": wx,
                    "y": wy,
                    "width": w,
                    "depth": d,
                    "height": h * scale_z,
                    "rooftop_z": h * scale_z * 0.96,
                    "ruined": ruined,
                    "object": obj,
                    "broken_bays": world_bays,
                    "ledges": world_ledges,
                }
            )

    # 3. Road debris: concrete rubble piles, damaged elevated viaduct & rusted vehicle/beam silhouettes
    debris_bm = bmesh.new()
    for idx in range(45):
        dx = rng.uniform(-avenue_hw * 0.8, avenue_hw * 0.8)
        dy = rng.uniform(-140.0, 140.0)
        _add_box(debris_bm, (dx, dy, 0.55), (rng.uniform(1.2, 3.8), rng.uniform(1.0, 3.2), rng.uniform(0.6, 1.6)), 0)
    for idx in range(12):
        vx = rng.uniform(-avenue_hw * 0.6, avenue_hw * 0.6)
        vy = rng.uniform(-110.0, 110.0)
        _add_box(debris_bm, (vx, vy, 0.75), (2.1, 4.4, 1.2), 1)
    debris_mesh = bpy.data.meshes.new("RoadDebrisMesh")
    debris_bm.to_mesh(debris_mesh)
    debris_bm.free()
    debris_mesh.materials.append(mats["concrete"])
    debris_mesh.materials.append(mats["steel"])
    debris_obj = bpy.data.objects.new("City_RoadDebris", debris_mesh)
    collection.objects.link(debris_obj)

    # 4. Distant 300m-900m Background Skyline Ring
    _build_background_skyline_ring(mats, collection, int(scene_cfg["seed"]))

    return {"towers": towers, "materials": mats}
