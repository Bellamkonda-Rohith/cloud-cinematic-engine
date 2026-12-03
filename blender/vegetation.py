"""3 branching tree prototypes with Bark PBR + Geometry Nodes alpha leaf-card canopies."""

from __future__ import annotations

import math
import random
from pathlib import Path
from typing import Any

import bmesh
import bpy
from mathutils import Matrix, Vector

from vines import get_or_create_leaf_card_object


DL_DIR = Path("assets/downloaded")


def _create_bark_material() -> bpy.types.Material:
    mat = bpy.data.materials.new(name="Mat_TreeBark")
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mapping = nt.nodes.new("ShaderNodeMapping")
    mapping.inputs["Scale"].default_value = (1.5, 1.5, 1.5)
    nt.links.new(tc.outputs["Object"], mapping.inputs["Vector"])

    col_path = next((p for ext in ("jpg", "png") if (p := DL_DIR / "bark" / f"color.{ext}").exists()), None)
    norm_path = next((p for ext in ("jpg", "png") if (p := DL_DIR / "bark" / f"normal.{ext}").exists()), None)

    if col_path:
        tex_c = nt.nodes.new("ShaderNodeTexImage")
        tex_c.image = bpy.data.images.load(str(col_path.resolve()), check_existing=True)
        tex_c.projection = "BOX"
        tex_c.projection_blend = 0.25
        nt.links.new(mapping.outputs["Vector"], tex_c.inputs["Vector"])
        nt.links.new(tex_c.outputs["Color"], bsdf.inputs["Base Color"])
    else:
        bsdf.inputs["Base Color"].default_value = (0.11, 0.08, 0.05, 1.0)

    if norm_path:
        tex_n = nt.nodes.new("ShaderNodeTexImage")
        img_n = bpy.data.images.load(str(norm_path.resolve()), check_existing=True)
        img_n.colorspace_settings.name = "Non-Color"
        tex_n.image = img_n
        tex_n.projection = "BOX"
        nmap = nt.nodes.new("ShaderNodeNormalMap")
        nt.links.new(mapping.outputs["Vector"], tex_n.inputs["Vector"])
        nt.links.new(tex_n.outputs["Color"], nmap.inputs["Color"])
        nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])

    bsdf.inputs["Roughness"].default_value = 0.90
    return mat


def _get_or_create_canopy_geo_group(leaf_proto: bpy.types.Object) -> bpy.types.NodeTree:
    """Geometry Nodes modifier scattering dense leaf cards on canopy emitter faces while keeping bark trunk."""
    existing = bpy.data.node_groups.get("GN_TreeCanopy")
    if existing:
        return existing

    ng = bpy.data.node_groups.new(name="GN_TreeCanopy", type="GeometryNodeTree")
    ng.interface.new_socket(name="Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket(name="Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")

    n_in = ng.nodes.new("NodeGroupInput")
    n_out = ng.nodes.new("NodeGroupOutput")
    join = ng.nodes.new("GeometryNodeJoinGeometry")

    # Separate trunk (mat_index == 0) from canopy emitter (mat_index == 1)
    mat_idx = ng.nodes.new("GeometryNodeInputMaterialIndex")
    eq_bark = ng.nodes.new("FunctionNodeCompare")
    eq_bark.data_type = "INT"
    eq_bark.operation = "EQUAL"
    eq_bark.inputs["B"].default_value = 0
    ng.links.new(mat_idx.outputs["Material Index"], eq_bark.inputs["A"])

    sep_bark = ng.nodes.new("GeometryNodeSeparateGeometry")
    sep_bark.domain = "FACE"
    ng.links.new(n_in.outputs["Geometry"], sep_bark.inputs["Geometry"])
    ng.links.new(eq_bark.outputs["Result"], sep_bark.inputs["Selection"])

    dist = ng.nodes.new("GeometryNodeDistributePointsOnFaces")
    dist.distribute_method = "POISSON"
    dist.inputs["Distance Min"].default_value = 0.55
    dist.inputs["Density Max"].default_value = 3.2
    ng.links.new(sep_bark.outputs["Inverted"], dist.inputs["Mesh"])

    obj_info = ng.nodes.new("GeometryNodeObjectInfo")
    obj_info.inputs["Object"].default_value = leaf_proto

    rand_rot = ng.nodes.new("FunctionNodeRandomValue")
    rand_rot.data_type = "FLOAT_VECTOR"
    rand_rot.inputs["Min"].default_value = (-1.1, -1.1, 0.0)
    rand_rot.inputs["Max"].default_value = (1.1, 1.1, 6.283)

    rand_scale = ng.nodes.new("FunctionNodeRandomValue")
    rand_scale.data_type = "FLOAT"
    rand_scale.inputs["Min"].default_value = 1.0
    rand_scale.inputs["Max"].default_value = 2.2

    inst = ng.nodes.new("GeometryNodeInstanceOnPoints")
    ng.links.new(dist.outputs["Points"], inst.inputs["Points"])
    ng.links.new(obj_info.outputs["Geometry"], inst.inputs["Instance"])
    ng.links.new(rand_rot.outputs["Value"], inst.inputs["Rotation"])
    ng.links.new(rand_scale.outputs["Value"], inst.inputs["Scale"])

    ng.links.new(sep_bark.outputs["Selection"], join.inputs["Geometry"])
    ng.links.new(inst.outputs["Instances"], join.inputs["Geometry"])
    ng.links.new(join.outputs["Geometry"], n_out.inputs["Geometry"])
    return ng


def _add_branch(bm: bmesh.types.BMesh, p0: Vector, p1: Vector, r0: float, r1: float, segs: int = 6) -> None:
    vec = p1 - p0
    if vec.length < 0.05:
        return
    rot = vec.to_track_quat("Z", "Y").to_matrix().to_4x4()
    mat = Matrix.Translation((p0 + p1) * 0.5) @ rot
    res = bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs, radius1=r0, radius2=r1, depth=vec.length, matrix=mat)
    vset = set(res["verts"])
    for f in bm.faces:
        if all(v in vset for v in f.verts):
            f.material_index = 0


def _build_tree_prototype(name: str, species: int, seed: int, m_bark: bpy.types.Material) -> bpy.types.Mesh:
    """Build gnarled branching trunk + canopy emitter volume (replaced with leaf cards by Geometry Nodes)."""
    rng = random.Random(seed)
    bm = bmesh.new()

    trunk_h = (4.2, 6.8, 3.4)[species % 3]
    limb_count = (5, 4, 4)[species % 3]
    spread = (3.8, 2.9, 2.5)[species % 3]

    p0 = Vector((0.0, 0.0, 0.0))
    p1 = Vector((rng.uniform(-0.4, 0.4), rng.uniform(-0.4, 0.4), trunk_h * 0.52))
    p2 = Vector((rng.uniform(-0.5, 0.5), rng.uniform(-0.5, 0.5), trunk_h))
    _add_branch(bm, p0, p1, 0.45, 0.28, 7)
    _add_branch(bm, p1, p2, 0.28, 0.16, 6)

    for i in range(limb_count):
        ang = (math.tau * i) / limb_count + rng.uniform(-0.35, 0.35)
        p_limb = p2 + Vector((math.cos(ang) * spread * 0.7, math.sin(ang) * spread * 0.7, rng.uniform(1.4, 2.6)))
        _add_branch(bm, p2, p_limb, 0.15, 0.07, 5)
        for sub in (-0.45, 0.45):
            p_twig = p_limb + Vector((math.cos(ang + sub) * spread * 0.45, math.sin(ang + sub) * spread * 0.45, rng.uniform(0.6, 1.4)))
            _add_branch(bm, p_limb, p_twig, 0.07, 0.03, 4)
            res = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=1.5, matrix=Matrix.Translation(p_twig))
            vset = set(res["verts"])
            for f in bm.faces:
                if all(v in vset for v in f.verts):
                    f.material_index = 1

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(m_bark)
    mesh.materials.append(m_bark)  # Slot 1 replaced by GN leaf instances
    return mesh


def populate_vegetation(
    scene_cfg: dict[str, Any],
    towers: list[dict[str, Any]],
    collection: bpy.types.Collection,
) -> list[bpy.types.Object]:
    """Instance 3 branching tree species on rooftops, broken windows, and road medians."""
    rng = random.Random(int(scene_cfg["seed"]) + 101)
    veg_cfg = scene_cfg["vegetation"]
    m_bark = _create_bark_material()
    leaf_proto = get_or_create_leaf_card_object(collection)
    gn_canopy = _get_or_create_canopy_geo_group(leaf_proto)

    archetypes = [
        _build_tree_prototype(f"TreeProto_{sp}", sp, int(scene_cfg["seed"]) + sp * 37, m_bark)
        for sp in range(3)
    ]

    tree_objects: list[bpy.types.Object] = []

    def spawn_tree(name: str, mesh: bpy.types.Mesh, loc: tuple[float, float, float], scale: tuple[float, float, float], rot: tuple[float, float, float]) -> None:
        obj = bpy.data.objects.new(name, mesh)
        obj.location = loc
        obj.scale = scale
        obj.rotation_euler = rot
        mod = obj.modifiers.new(name="CanopyLeaves", type="NODES")
        mod.node_group = gn_canopy
        collection.objects.link(obj)
        tree_objects.append(obj)

    # 1. Rooftop Forests (dense on canyon-facing towers, lighter on outer ring for fast GPU sync)
    for t in towers:
        is_canyon = abs(t["x"]) < 55.0
        count = rng.randint(2, 4) if is_canyon else rng.randint(1, 2)
        for k in range(count):
            s = rng.uniform(0.85, 1.45)
            spawn_tree(
                f"RoofTree_{t['id']}_{k}",
                archetypes[(len(tree_objects) + k) % 3],
                (t["x"] + rng.uniform(-t["width"] * 0.28, t["width"] * 0.28), t["y"] + rng.uniform(-t["depth"] * 0.28, t["depth"] * 0.28), t["rooftop_z"] - 0.3),
                (s, s, s * rng.uniform(0.9, 1.2)),
                (0.0, 0.0, rng.uniform(0.0, math.tau)),
            )

    # 2. Bushes & saplings sprouting through broken windows on canyon towers
    for t in towers:
        if abs(t["x"]) >= 55.0:
            continue
        for b_idx, (bx, by, bz, nx, ny) in enumerate(t.get("broken_bays", [])[:5]):
            s = rng.uniform(0.45, 0.72)
            spawn_tree(
                f"WinBush_{t['id']}_{b_idx}",
                archetypes[(b_idx + 1) % 3],
                (bx + nx * 0.7, by + ny * 0.7, bz),
                (s, s, s * 0.8),
                (-ny * 0.5, nx * 0.5, rng.uniform(0.0, math.tau)),
            )

    # 3. Ground & Median Jungle Trees
    for c in range(min(36, int(veg_cfg["ground_jungle_clusters"]))):
        s = rng.uniform(1.15, 2.2)
        spawn_tree(
            f"JungleTree_{c}",
            archetypes[c % 3],
            (rng.uniform(-65.0, 65.0), rng.uniform(-130.0, 130.0), 0.0),
            (s, s, s * rng.uniform(0.95, 1.3)),
            (0.0, 0.0, rng.uniform(0.0, math.tau)),
        )

    return tree_objects
