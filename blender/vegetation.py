"""Procedural instanced jungle trees & rooftop vegetation for THE LOST CIVILIZATION 2099."""

from __future__ import annotations

import math
import random
from typing import Any

import bmesh
import bpy


def _create_tree_materials() -> tuple[bpy.types.Material, bpy.types.Material]:
    m_bark = bpy.data.materials.new(name="Mat_TreeBark")
    m_bark.use_nodes = True
    bsdf = m_bark.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (0.11, 0.08, 0.05, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.92

    m_leaf = bpy.data.materials.new(name="Mat_JungleFoliage")
    m_leaf.use_nodes = True
    nt = m_leaf.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 5.0
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (0.04, 0.14, 0.04, 1.0)
    ramp.color_ramp.elements[1].color = (0.13, 0.27, 0.08, 1.0)
    nt.links.new(tc.outputs["Object"], noise.inputs["Vector"])
    nt.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.65
    return m_bark, m_leaf


def _create_tree_archetype(
    name: str,
    seed: int,
    m_bark: bpy.types.Material,
    m_leaf: bpy.types.Material,
) -> bpy.types.Mesh:
    """Build one lightweight multi-lobe tree mesh to be instanced across rooftops & streets."""
    rng = random.Random(seed)
    bm = bmesh.new()

    # Tapered trunk
    trunk_h = rng.uniform(5.0, 7.5)
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=7,
        radius1=0.42,
        radius2=0.14,
        depth=trunk_h,
    )
    bmesh.ops.translate(bm, vec=(0.0, 0.0, trunk_h * 0.5), verts=bm.verts)

    # 4-5 overlapping organic foliage lobes
    lobe_count = 5
    for i in range(lobe_count):
        ang = (2.0 * math.pi * i) / lobe_count + rng.uniform(-0.3, 0.3)
        rad = rng.uniform(1.8, 2.8)
        off_r = rng.uniform(0.6, 1.6) if i < 4 else 0.0
        off_z = trunk_h * rng.uniform(0.75, 1.08)
        res = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=rad)
        lv = res["verts"]
        bmesh.ops.scale(bm, vec=(1.15, 1.15, 0.72), verts=lv)
        bmesh.ops.translate(
            bm,
            vec=(math.cos(ang) * off_r, math.sin(ang) * off_r, off_z),
            verts=lv,
        )

    bm.faces.ensure_lookup_table()
    for f in bm.faces:
        # Lower trunk faces -> bark (0), canopy -> foliage (1)
        f.material_index = 0 if f.calc_center_median().z < trunk_h * 0.58 else 1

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
    """Instance rooftop trees and ground-level jungle clusters."""
    rng = random.Random(int(scene_cfg["seed"]) + 101)
    veg_cfg = scene_cfg["vegetation"]
    m_bark, m_leaf = _create_tree_materials()

    archetypes = [
        _create_tree_archetype(f"TreeArchetype_{i}", int(scene_cfg["seed"]) + i * 17, m_bark, m_leaf)
        for i in range(3)
    ]

    tree_objects: list[bpy.types.Object] = []

    # 1. Rooftop trees on skyscrapers
    t_min = int(veg_cfg["rooftop_trees_min"])
    t_max = int(veg_cfg["rooftop_trees_max"])
    for t in towers:
        count = rng.randint(t_min, t_max)
        for k in range(count):
            mesh = archetypes[(len(tree_objects) + k) % len(archetypes)]
            ox = t["x"] + rng.uniform(-t["width"] * 0.26, t["width"] * 0.26)
            oy = t["y"] + rng.uniform(-t["depth"] * 0.26, t["depth"] * 0.26)
            obj = bpy.data.objects.new(f"RoofTree_{t['id']}_{k}", mesh)
            obj.location = (ox, oy, t["rooftop_z"] - 0.3)
            s = rng.uniform(0.75, 1.35)
            obj.scale = (s, s, s * rng.uniform(0.9, 1.2))
            obj.rotation_euler = (0.0, 0.0, rng.uniform(0.0, math.tau))
            collection.objects.link(obj)
            tree_objects.append(obj)

    # 2. Ground jungle clusters along avenue & ruined streets
    clusters = int(veg_cfg["ground_jungle_clusters"])
    for c in range(clusters):
        gx = rng.uniform(-110.0, 110.0)
        gy = rng.uniform(-125.0, 125.0)
        mesh = archetypes[c % len(archetypes)]
        obj = bpy.data.objects.new(f"JungleTree_{c}", mesh)
        obj.location = (gx, gy, 0.0)
        s = rng.uniform(1.1, 2.2)
        obj.scale = (s, s, s * rng.uniform(0.95, 1.35))
        obj.rotation_euler = (0.0, 0.0, rng.uniform(0.0, math.tau))
        collection.objects.link(obj)
        tree_objects.append(obj)

    return tree_objects
