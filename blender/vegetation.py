"""Realistic branching trees, leaf-cluster sprays, rooftop forests, and window-sprouting greenery."""

from __future__ import annotations

import math
import random
from typing import Any

import bmesh
import bpy
from mathutils import Matrix, Vector


def _create_tree_materials() -> tuple[bpy.types.Material, bpy.types.Material]:
    m_bark = bpy.data.materials.new(name="Mat_TreeBark")
    m_bark.use_nodes = True
    nt = m_bark.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 6.0
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (0.09, 0.06, 0.04, 1.0)
    ramp.color_ramp.elements[1].color = (0.18, 0.14, 0.10, 1.0)
    nt.links.new(tc.outputs["Object"], noise.inputs["Vector"])
    nt.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.90

    m_leaf = bpy.data.materials.new(name="Mat_JungleLeaves")
    m_leaf.use_nodes = True
    nt = m_leaf.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 4.5
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (0.04, 0.15, 0.04, 1.0)
    e_mid = ramp.color_ramp.elements.new(0.5)
    e_mid.color = (0.10, 0.28, 0.07, 1.0)
    ramp.color_ramp.elements[2].color = (0.19, 0.36, 0.10, 1.0)
    nt.links.new(tc.outputs["Object"], noise.inputs["Vector"])
    nt.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.52
    return m_bark, m_leaf


def _add_branch_segment(
    bm: bmesh.types.BMesh,
    p0: Vector,
    p1: Vector,
    r0: float,
    r1: float,
    segs: int = 6,
) -> None:
    vec = p1 - p0
    length = vec.length
    if length < 0.05:
        return
    rot = vec.to_track_quat("Z", "Y").to_matrix().to_4x4()
    mid = (p0 + p1) * 0.5
    mat = Matrix.Translation(mid) @ rot
    res = bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=segs,
        radius1=r0,
        radius2=r1,
        depth=length,
        matrix=mat,
    )
    vert_set = set(res["verts"])
    for f in bm.faces:
        if all(v in vert_set for v in f.verts):
            f.material_index = 0


def _add_leaf_spray(bm: bmesh.types.BMesh, center: Vector, radius: float, rng: random.Random) -> None:
    """Create organic pointed diamond leaf blades in natural clusters (no squares or spheres)."""
    for _ in range(11):
        ang_z = rng.uniform(0.0, math.tau)
        ang_x = rng.uniform(-0.95, 0.95)
        rot = Matrix.Rotation(ang_z, 4, "Z") @ Matrix.Rotation(ang_x, 4, "X")
        off = Vector((
            rng.uniform(-radius * 0.5, radius * 0.5),
            rng.uniform(-radius * 0.5, radius * 0.5),
            rng.uniform(-radius * 0.3, radius * 0.4),
        ))
        mat = Matrix.Translation(center + off) @ rot
        lw = radius * rng.uniform(0.24, 0.38)
        ll = radius * rng.uniform(0.45, 0.70)
        v0 = bm.verts.new(mat @ Vector((0.0, -ll, 0.0)))
        v1 = bm.verts.new(mat @ Vector((lw, 0.0, 0.04)))
        v2 = bm.verts.new(mat @ Vector((0.0, ll, -0.05)))
        v3 = bm.verts.new(mat @ Vector((-lw, 0.0, 0.04)))
        f = bm.faces.new((v0, v1, v2, v3))
        f.material_index = 1


def _build_branching_tree_mesh(
    name: str,
    species: int,
    seed: int,
    m_bark: bpy.types.Material,
    m_leaf: bpy.types.Material,
) -> bpy.types.Mesh:
    """Build a realistic branching tree archetype (trunk -> limbs -> twigs -> leaf sprays)."""
    rng = random.Random(seed)
    bm = bmesh.new()

    if species == 0:
        # Wide Tropical Banyan Canopy
        trunk_h = rng.uniform(4.2, 5.8)
        limb_count = 5
        spread = 3.8
    elif species == 1:
        # Tall Rainforest Emergent
        trunk_h = rng.uniform(6.5, 8.5)
        limb_count = 4
        spread = 2.8
    else:
        # Gnarled Rooftop Cypress / Scrub
        trunk_h = rng.uniform(3.2, 4.6)
        limb_count = 4
        spread = 2.4

    p_base = Vector((0.0, 0.0, 0.0))
    p_mid = Vector((rng.uniform(-0.4, 0.4), rng.uniform(-0.4, 0.4), trunk_h * 0.55))
    p_top = Vector((rng.uniform(-0.5, 0.5), rng.uniform(-0.5, 0.5), trunk_h))
    _add_branch_segment(bm, p_base, p_mid, 0.45, 0.30, segs=7)
    _add_branch_segment(bm, p_mid, p_top, 0.30, 0.18, segs=6)

    for i in range(limb_count):
        ang = (math.tau * i) / limb_count + rng.uniform(-0.35, 0.35)
        limb_dir = Vector((math.cos(ang) * spread, math.sin(ang) * spread, rng.uniform(1.8, 3.2)))
        p_limb = p_top + limb_dir * 0.65
        _add_branch_segment(bm, p_top, p_limb, 0.16, 0.08, segs=5)
        _add_leaf_spray(bm, p_limb, rng.uniform(1.6, 2.3), rng)

        # Secondary twigs + leaf clusters
        for sub in (-0.45, 0.45):
            sub_ang = ang + sub
            p_twig = p_limb + Vector((math.cos(sub_ang) * spread * 0.48, math.sin(sub_ang) * spread * 0.48, rng.uniform(0.7, 1.7)))
            _add_branch_segment(bm, p_limb, p_twig, 0.08, 0.03, segs=4)
            _add_leaf_spray(bm, p_twig, rng.uniform(1.4, 2.0), rng)

    # Crown leaf spray
    _add_leaf_spray(bm, p_top + Vector((0.0, 0.0, 1.5)), 2.2, rng)

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(m_bark)
    mesh.materials.append(m_leaf)
    return mesh


def populate_vegetation(
    scene_cfg: dict[str, Any],
    towers: list[dict[str, Any]],
    collection: bpy.types.Collection,
) -> list[bpy.types.Object]:
    """Instance realistic branching trees on rooftops, ground jungle, and broken window bays."""
    rng = random.Random(int(scene_cfg["seed"]) + 101)
    veg_cfg = scene_cfg["vegetation"]
    m_bark, m_leaf = _create_tree_materials()

    archetypes = [
        _build_branching_tree_mesh(f"BranchTree_{sp}_{i}", sp, int(scene_cfg["seed"]) + sp * 31 + i, m_bark, m_leaf)
        for sp in range(3)
        for i in range(2)
    ]

    tree_objects: list[bpy.types.Object] = []

    # 1. Dense Rooftop Forests
    t_min = int(veg_cfg["rooftop_trees_min"]) + 2
    t_max = int(veg_cfg["rooftop_trees_max"]) + 3
    for t in towers:
        count = rng.randint(t_min, t_max)
        for k in range(count):
            mesh = archetypes[(len(tree_objects) + k) % len(archetypes)]
            ox = t["x"] + rng.uniform(-t["width"] * 0.30, t["width"] * 0.30)
            oy = t["y"] + rng.uniform(-t["depth"] * 0.30, t["depth"] * 0.30)
            obj = bpy.data.objects.new(f"RoofTree_{t['id']}_{k}", mesh)
            obj.location = (ox, oy, t["rooftop_z"] - 0.3)
            s = rng.uniform(0.85, 1.45)
            obj.scale = (s, s, s * rng.uniform(0.9, 1.25))
            obj.rotation_euler = (0.0, 0.0, rng.uniform(0.0, math.tau))
            collection.objects.link(obj)
            tree_objects.append(obj)

    # 2. Vegetation growing directly out of broken skyscraper windows!
    for t in towers:
        bays = t.get("broken_bays", [])
        for b_idx, (bx, by, bz, nx, ny) in enumerate(bays[:8]):
            mesh = archetypes[(b_idx + 2) % len(archetypes)]
            obj = bpy.data.objects.new(f"WinBush_{t['id']}_{b_idx}", mesh)
            obj.location = (bx + nx * 0.8, by + ny * 0.8, bz)
            s = rng.uniform(0.42, 0.72)
            obj.scale = (s, s, s * 0.8)
            # Tilt outward from facade
            obj.rotation_euler = (-ny * 0.55, nx * 0.55, rng.uniform(0.0, math.tau))
            collection.objects.link(obj)
            tree_objects.append(obj)

    # 3. Ground Jungle Canopy along streets & canyon
    clusters = int(veg_cfg["ground_jungle_clusters"])
    for c in range(clusters):
        gx = rng.uniform(-115.0, 115.0)
        gy = rng.uniform(-130.0, 130.0)
        mesh = archetypes[c % len(archetypes)]
        obj = bpy.data.objects.new(f"JungleTree_{c}", mesh)
        obj.location = (gx, gy, 0.0)
        s = rng.uniform(1.2, 2.3)
        obj.scale = (s, s, s * rng.uniform(0.95, 1.3))
        obj.rotation_euler = (0.0, 0.0, rng.uniform(0.0, math.tau))
        collection.objects.link(obj)
        tree_objects.append(obj)

    return tree_objects
