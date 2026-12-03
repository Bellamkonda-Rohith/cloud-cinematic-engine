"""Thin tapered Bezier vines & tendrils with Geometry Nodes alpha-masked translucent leaf cards."""

from __future__ import annotations

import math
import random
from pathlib import Path
from typing import Any

import bmesh
import bpy


LEAF_TEX = Path("assets/downloaded/leaf_alpha.png")


def create_translucent_leaf_material(name: str = "Mat_AlphaLeafCard") -> bpy.types.Material:
    """Create alpha-masked foliage shader mixing Principled + Translucent BSDF with per-instance color variation."""
    existing = bpy.data.materials.get(name)
    if existing:
        return existing

    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    mix_alpha = nt.nodes.new("ShaderNodeMixShader")
    transp = nt.nodes.new("ShaderNodeBsdfTransparent")
    mix_transl = nt.nodes.new("ShaderNodeMixShader")
    mix_transl.inputs["Fac"].default_value = 0.28
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = 0.48
    transl = nt.nodes.new("ShaderNodeBsdfTranslucent")

    # Per-instance color tint (olive / forest / dead-yellow)
    obj_info = nt.nodes.new("ShaderNodeObjectInfo")
    tint_ramp = nt.nodes.new("ShaderNodeValToRGB")
    tint_ramp.color_ramp.elements[0].position = 0.0
    tint_ramp.color_ramp.elements[0].color = (0.14, 0.28, 0.08, 1.0)
    e_mid = tint_ramp.color_ramp.elements.new(0.55)
    e_mid.color = (0.24, 0.40, 0.11, 1.0)
    tint_ramp.color_ramp.elements[2].position = 0.92
    tint_ramp.color_ramp.elements[2].color = (0.38, 0.36, 0.14, 1.0)
    nt.links.new(obj_info.outputs["Random"], tint_ramp.inputs["Fac"])

    if LEAF_TEX.exists():
        tc = nt.nodes.new("ShaderNodeTexCoord")
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = bpy.data.images.load(str(LEAF_TEX.resolve()), check_existing=True)
        tex.extension = "CLIP"
        mix_col = nt.nodes.new("ShaderNodeMixRGB")
        mix_col.blend_type = "MULTIPLY"
        mix_col.inputs["Fac"].default_value = 0.55
        nt.links.new(tc.outputs["UV"], tex.inputs["Vector"])
        nt.links.new(tex.outputs["Color"], mix_col.inputs["Color1"])
        nt.links.new(tint_ramp.outputs["Color"], mix_col.inputs["Color2"])
        nt.links.new(mix_col.outputs["Color"], bsdf.inputs["Base Color"])
        nt.links.new(mix_col.outputs["Color"], transl.inputs["Color"])
        nt.links.new(tex.outputs["Alpha"], mix_alpha.inputs["Fac"])
    else:
        nt.links.new(tint_ramp.outputs["Color"], bsdf.inputs["Base Color"])
        nt.links.new(tint_ramp.outputs["Color"], transl.inputs["Color"])
        mix_alpha.inputs["Fac"].default_value = 1.0

    nt.links.new(bsdf.outputs["BSDF"], mix_transl.inputs[1])
    nt.links.new(transl.outputs["BSDF"], mix_transl.inputs[2])
    nt.links.new(transp.outputs["BSDF"], mix_alpha.inputs[1])
    nt.links.new(mix_transl.outputs["Shader"], mix_alpha.inputs[2])
    nt.links.new(mix_alpha.outputs["Shader"], out.inputs["Surface"])
    return mat


def get_or_create_leaf_card_object(collection: bpy.types.Collection) -> bpy.types.Object:
    """Create one reusable 2-quad crossed UV-mapped leaf card object for Geometry Nodes instancing."""
    existing = bpy.data.objects.get("Geo_LeafCardPrototype")
    if existing:
        return existing

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    for angle in (0.0, math.pi * 0.5):
        ca, sa = math.cos(angle), math.sin(angle)
        pts = [(-0.45, 0.0, -0.45), (0.45, 0.0, -0.45), (0.45, 0.0, 0.45), (-0.45, 0.0, 0.45)]
        uvs = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
        verts = [bm.verts.new((x * ca - y * sa, x * sa + y * ca, z)) for x, y, z in pts]
        face = bm.faces.new(verts)
        for loop, uv in zip(face.loops, uvs):
            loop[uv_layer].uv = uv

    mesh = bpy.data.meshes.new("Geo_LeafCardMesh")
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(create_translucent_leaf_material())

    obj = bpy.data.objects.new("Geo_LeafCardPrototype", mesh)
    obj.hide_render = True
    obj.hide_viewport = True
    collection.objects.link(obj)
    return obj


def _get_or_create_vine_geo_group(leaf_proto: bpy.types.Object) -> bpy.types.NodeTree:
    """Build reusable Geometry Nodes tree: Curve -> CurveToPoints + Mesh -> InstanceOnPoints leaf cards."""
    existing = bpy.data.node_groups.get("GN_VineFoliage")
    if existing:
        return existing

    ng = bpy.data.node_groups.new(name="GN_VineFoliage", type="GeometryNodeTree")
    ng.interface.new_socket(name="Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket(name="Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")

    n_in = ng.nodes.new("NodeGroupInput")
    n_out = ng.nodes.new("NodeGroupOutput")
    join = ng.nodes.new("GeometryNodeJoinGeometry")

    # Convert curve stem to thin tapered mesh tube
    c2m = ng.nodes.new("GeometryNodeCurveToMesh")
    prof = ng.nodes.new("GeometryNodeCurvePrimitiveCircle")
    prof.inputs["Resolution"].default_value = 5
    prof.inputs["Radius"].default_value = 0.045
    ng.links.new(n_in.outputs["Geometry"], c2m.inputs["Curve"])
    ng.links.new(prof.outputs["Curve"], c2m.inputs["Profile Curve"])

    # Scatter dense alpha leaf cards along vine curve points
    c2p = ng.nodes.new("GeometryNodeCurveToPoints")
    c2p.mode = "LENGTH"
    c2p.inputs["Length"].default_value = 0.55
    ng.links.new(n_in.outputs["Geometry"], c2p.inputs["Curve"])

    obj_info = ng.nodes.new("GeometryNodeObjectInfo")
    obj_info.inputs["Object"].default_value = leaf_proto

    rand_rot = ng.nodes.new("FunctionNodeRandomValue")
    rand_rot.data_type = "FLOAT_VECTOR"
    rand_rot.inputs["Min"].default_value = (-1.2, -1.2, 0.0)
    rand_rot.inputs["Max"].default_value = (1.2, 1.2, 6.283)

    rand_scale = ng.nodes.new("FunctionNodeRandomValue")
    rand_scale.data_type = "FLOAT"
    rand_scale.inputs["Min"].default_value = 0.65
    rand_scale.inputs["Max"].default_value = 1.65

    inst = ng.nodes.new("GeometryNodeInstanceOnPoints")
    ng.links.new(c2p.outputs["Points"], inst.inputs["Points"])
    ng.links.new(obj_info.outputs["Geometry"], inst.inputs["Instance"])
    ng.links.new(rand_rot.outputs["Value"], inst.inputs["Rotation"])
    ng.links.new(rand_scale.outputs["Value"], inst.inputs["Scale"])

    ng.links.new(c2m.outputs["Mesh"], join.inputs["Geometry"])
    ng.links.new(inst.outputs["Instances"], join.inputs["Geometry"])
    ng.links.new(join.outputs["Geometry"], n_out.inputs["Geometry"])
    return ng


def _create_vine_stem_material() -> bpy.types.Material:
    mat = bpy.data.materials.new(name="Mat_VineStem")
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (0.09, 0.11, 0.05, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.86
    return mat


def populate_vines(
    scene_cfg: dict[str, Any],
    towers: list[dict[str, Any]],
    collection: bpy.types.Collection,
) -> dict[str, Any]:
    """Create thin tapered Bezier vines & tendrils with Geometry Nodes leaf-card scattering."""
    rng = random.Random(int(scene_cfg["seed"]) + 303)
    vine_cfg = scene_cfg["vines"]
    strands_per_tower = int(vine_cfg["strands_per_ruined_tower"]) + 3
    min_len = float(vine_cfg["min_length"])
    max_len = float(vine_cfg["max_length"])

    stem_mat = _create_vine_stem_material()
    leaf_proto = get_or_create_leaf_card_object(collection)
    gn_group = _get_or_create_vine_geo_group(leaf_proto)
    vine_objects: list[bpy.types.Object] = []

    canyon_towers = sorted([t for t in towers if abs(t["x"]) < 48.0], key=lambda t: abs(t["y"]))
    hero_tower = canyon_towers[0] if canyon_towers else towers[0]

    # 1. Thin facade climbing vines & tendrils
    for t in towers:
        is_canyon = abs(t["x"]) < 48.0
        if not t["ruined"] and not is_canyon:
            continue
        strand_count = strands_per_tower + (6 if is_canyon else 0)

        for k in range(strand_count):
            side = (1 if t["x"] < 0 else 0) if (is_canyon and k < strand_count - 2) else (k % 4)
            hw, hd = t["width"] * 0.49, t["depth"] * 0.49
            if side == 0:
                ax, ay, nx, ny = t["x"] - hw, t["y"] + rng.uniform(-hd * 0.85, hd * 0.85), -1.0, 0.0
            elif side == 1:
                ax, ay, nx, ny = t["x"] + hw, t["y"] + rng.uniform(-hd * 0.85, hd * 0.85), 1.0, 0.0
            elif side == 2:
                ax, ay, nx, ny = t["x"] + rng.uniform(-hw * 0.85, hw * 0.85), t["y"] - hd, 0.0, -1.0
            else:
                ax, ay, nx, ny = t["x"] + rng.uniform(-hw * 0.85, hw * 0.85), t["y"] + hd, 0.0, 1.0

            top_z = t["rooftop_z"] * rng.uniform(0.70, 0.98)
            length = min(top_z - 1.5, rng.uniform(min_len, max_len))
            if length < 8.0:
                continue

            curve_data = bpy.data.curves.new(name=f"VineCurve_{t['id']}_{k}", type="CURVE")
            curve_data.dimensions = "3D"
            curve_data.materials.append(stem_mat)

            spline = curve_data.splines.new("BEZIER")
            pts_count = 6
            spline.bezier_points.add(pts_count - 1)
            for p_idx in range(pts_count):
                frac = p_idx / (pts_count - 1)
                wave = math.sin(frac * math.pi * 3.0 + k) * 0.9 + rng.uniform(-0.35, 0.35)
                px = ax + nx * (0.35 + frac * 1.1) + ny * wave
                py = ay + ny * (0.35 + frac * 1.1) + nx * wave
                pz = top_z - frac * length
                bp = spline.bezier_points[p_idx]
                bp.co = (px, py, pz)
                bp.handle_left_type = "AUTO"
                bp.handle_right_type = "AUTO"
                bp.radius = 1.4 - frac * 0.9  # Tapered 0.06m -> 0.02m

            obj = bpy.data.objects.new(f"Vine_{t['id']}_{k}", curve_data)
            mod = obj.modifiers.new(name="VineFoliage", type="NODES")
            mod.node_group = gn_group
            collection.objects.link(obj)
            vine_objects.append(obj)

    # 2. Catenary hanging vines spanning between canyon skyscrapers
    left_canyon = [t for t in canyon_towers if t["x"] < 0]
    right_canyon = [t for t in canyon_towers if t["x"] > 0]
    for idx, t1 in enumerate(left_canyon[:4]):
        for t2 in right_canyon[:4]:
            if abs(t1["y"] - t2["y"]) > 55.0:
                continue
            for strand in range(2):
                z1 = rng.uniform(24.0, min(t1["height"], t2["height"]) * 0.85)
                z2 = z1 + rng.uniform(-5.0, 5.0)
                sag = rng.uniform(6.0, 13.0)
                curve_data = bpy.data.curves.new(name=f"SpanVine_{idx}_{strand}", type="CURVE")
                curve_data.dimensions = "3D"
                curve_data.materials.append(stem_mat)

                spline = curve_data.splines.new("BEZIER")
                segs = 7
                spline.bezier_points.add(segs - 1)
                for s_idx in range(segs):
                    frac = s_idx / (segs - 1)
                    px = t1["x"] + t1["width"] * 0.45 + (t2["x"] - t2["width"] * 0.45 - (t1["x"] + t1["width"] * 0.45)) * frac
                    py = t1["y"] + (t2["y"] - t1["y"]) * frac + strand * 3.0
                    pz = (z1 + (z2 - z1) * frac) - math.sin(frac * math.pi) * sag
                    bp = spline.bezier_points[s_idx]
                    bp.co = (px, py, pz)
                    bp.handle_left_type = "AUTO"
                    bp.handle_right_type = "AUTO"
                    bp.radius = 1.2

                obj = bpy.data.objects.new(f"SpanVine_{idx}_{strand}", curve_data)
                mod = obj.modifiers.new(name="VineFoliage", type="NODES")
                mod.node_group = gn_group
                collection.objects.link(obj)
                vine_objects.append(obj)

    return {"vine_objects": vine_objects, "hero_tower": hero_tower}
