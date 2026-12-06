"""Procedural Blender (bpy) builder for original main character Kip Lumen."""

from __future__ import annotations

from typing import Any, Dict, Tuple


def hex_to_linear_rgba(hex_code: str) -> Tuple[float, float, float, float]:
    h = hex_code.lstrip("#")
    r, g, b = (int(h[i : i + 2], 16) / 255.0 for i in (0, 2, 4))
    # sRGB to linear approximation
    lin = tuple((c / 12.92) if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in (r, g, b))
    return (lin[0], lin[1], lin[2], 1.0)


def build_kip_lumen_in_blender(
    bpy: Any,
    spec: Dict[str, Any],
    location: Tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> Dict[str, Any]:
    """Create a procedural articulated Kip Lumen rig and mesh hierarchy inside Blender."""
    collection = bpy.data.collections.new("KipLumen")
    bpy.context.scene.collection.children.link(collection)

    def make_mat(name: str, hex_code: str, roughness: float = 0.55, metallic: float = 0.0, sss: float = 0.0) -> Any:
        mat = bpy.data.materials.new(name=name)
        mat.use_nodes = True
        bsdf = mat.node_tree.nodes.get("Principled BSDF")
        if bsdf:
            bsdf.inputs["Base Color"].default_value = hex_to_linear_rgba(hex_code)
            bsdf.inputs["Roughness"].default_value = roughness
            bsdf.inputs["Metallic"].default_value = metallic
            if "Subsurface Weight" in bsdf.inputs:
                bsdf.inputs["Subsurface Weight"].default_value = sss
        return mat

    skin_mat = make_mat("Kip_Skin", spec["skin_material"]["skin_tone_hex"], roughness=0.48, sss=0.22)
    vest_mat = make_mat("Kip_Vest", spec["clothing"]["vest"]["color_hex"], roughness=0.68)
    shirt_mat = make_mat("Kip_Shirt", spec["clothing"]["shirt"]["color_hex"], roughness=0.78)
    pants_mat = make_mat("Kip_Trousers", spec["clothing"]["trousers"]["color_hex"], roughness=0.74)
    boot_mat = make_mat("Kip_Boots", spec["clothing"]["boots"]["color_hex"], roughness=0.52)
    brass_mat = make_mat("Kip_Brass", spec["clothing"]["boots"]["buckle_hex"], roughness=0.25, metallic=0.88)
    hair_mat = make_mat("Kip_Hair", spec["face_structure"]["hair_color_hex"], roughness=0.65)
    iris_mat = make_mat("Kip_Iris", spec["face_structure"]["iris_color_hex"], roughness=0.12)

    # Create root empty controller
    root_obj = bpy.data.objects.new("KipLumen_Root", None)
    root_obj.empty_display_type = "PLAIN_AXES"
    root_obj.location = location
    collection.objects.link(root_obj)

    def add_part(prim: str, name: str, loc: Tuple[float, float, float], scale: Tuple[float, float, float], mat: Any, parent: Any = root_obj) -> Any:
        if prim == "cube":
            bpy.ops.mesh.primitive_cube_add(location=loc)
        elif prim == "cylinder":
            bpy.ops.mesh.primitive_cylinder_add(vertices=20, location=loc)
        else:
            bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=16, location=loc)
        obj = bpy.context.active_object
        obj.name = name
        obj.scale = scale
        obj.data.materials.append(mat)
        for c in list(obj.users_collection):
            c.objects.unlink(obj)
        collection.objects.link(obj)
        obj.parent = parent
        return obj

    # Legs & Boots
    add_part("cylinder", "Kip_Leg_L", (-0.11, 0.0, 0.48), (0.08, 0.08, 0.36), pants_mat)
    add_part("cylinder", "Kip_Leg_R", (0.11, 0.0, 0.48), (0.08, 0.08, 0.36), pants_mat)
    add_part("cube", "Kip_Boot_L", (-0.11, -0.03, 0.09), (0.075, 0.12, 0.09), boot_mat)
    add_part("cube", "Kip_Boot_R", (0.11, -0.03, 0.09), (0.075, 0.12, 0.09), boot_mat)

    # Torso & Terracotta Quilted Vest
    torso = add_part("cube", "Kip_Torso_Vest", (0.0, 0.0, 1.12), (0.20, 0.13, 0.27), vest_mat)
    add_part("cylinder", "Kip_Turtleneck", (0.0, 0.0, 1.38), (0.075, 0.075, 0.07), shirt_mat, parent=torso)
    # Brass pocket magnifier distinguishing feature
    add_part("cylinder", "Kip_Brass_Magnifier", (-0.11, -0.14, 1.24), (0.035, 0.012, 0.035), brass_mat, parent=torso)

    # Arms
    arm_l = add_part("cylinder", "Kip_Arm_L", (-0.26, 0.0, 1.14), (0.055, 0.055, 0.25), shirt_mat, parent=torso)
    arm_r = add_part("cylinder", "Kip_Arm_R", (0.26, 0.0, 1.14), (0.055, 0.055, 0.25), shirt_mat, parent=torso)
    add_part("sphere", "Kip_Hand_L", (-0.26, 0.0, 0.85), (0.048, 0.048, 0.06), skin_mat, parent=arm_l)
    add_part("sphere", "Kip_Hand_R", (0.26, 0.0, 0.85), (0.048, 0.048, 0.06), skin_mat, parent=arm_r)

    # Head, Eyes, Hair & Cowlick Tuft
    head = add_part("sphere", "Kip_Head", (0.0, 0.0, 1.56), (0.125, 0.13, 0.145), skin_mat, parent=torso)
    add_part("sphere", "Kip_Eye_L", (-0.048, -0.115, 1.58), (0.022, 0.016, 0.022), iris_mat, parent=head)
    add_part("sphere", "Kip_Eye_R", (0.048, -0.115, 1.58), (0.022, 0.016, 0.022), iris_mat, parent=head)
    add_part("sphere", "Kip_Hair_Cap", (0.0, 0.015, 1.61), (0.132, 0.138, 0.12), hair_mat, parent=head)
    add_part("sphere", "Kip_Cowlick_Tuft", (-0.045, -0.09, 1.71), (0.045, 0.055, 0.032), hair_mat, parent=head)

    return {
        "root": root_obj,
        "torso": torso,
        "head": head,
        "arm_l": arm_l,
        "arm_r": arm_r,
        "collection": collection,
    }
