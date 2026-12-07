"""Detailed architectural and scientific 3D environments for Blender."""

from __future__ import annotations

import math
from typing import Any, Dict, List, Tuple

from material_manager import build_studio_materials, create_pbr_material, hex_to_linear_rgba


def _add_mesh(
    bpy: Any,
    prim: str,
    name: str,
    loc: Tuple[float, float, float],
    scale: Tuple[float, float, float],
    mat: Any,
    collection: Any,
    rot: Tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> Any:
    if prim == "cube":
        bpy.ops.mesh.primitive_cube_add(location=loc)
    elif prim == "cylinder":
        bpy.ops.mesh.primitive_cylinder_add(vertices=28, location=loc)
    elif prim == "plane":
        bpy.ops.mesh.primitive_plane_add(size=1.0, location=loc)
    elif prim == "torus":
        if hasattr(bpy.ops.mesh, "primitive_torus_add"):
            bpy.ops.mesh.primitive_torus_add(location=loc)
        else:
            bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=16, location=loc)
    else:
        bpy.ops.mesh.primitive_uv_sphere_add(segments=28, ring_count=18, location=loc)

    obj = bpy.context.active_object
    obj.name = name
    obj.scale = scale
    obj.rotation_euler = rot
    if hasattr(obj.data, "polygons"):
        for poly in obj.data.polygons:
            poly.use_smooth = prim != "cube"
    if hasattr(obj.data, "materials"):
        obj.data.materials.append(mat)
    for col in list(getattr(obj, "users_collection", [])):
        col.objects.unlink(obj)
    collection.objects.link(obj)
    return obj


def _setup_world_environment(bpy: Any, sky_hex: str = "#0B1220", strength: float = 0.65) -> None:
    scene = bpy.context.scene
    world = getattr(scene, "world", None)
    if world is None and hasattr(bpy.data, "worlds"):
        world = bpy.data.worlds.new("StudioWorld")
        scene.world = world
    if world and hasattr(world, "use_nodes"):
        world.use_nodes = True
        bg = world.node_tree.nodes.get("Background")
        if bg:
            bg.inputs["Color"].default_value = hex_to_linear_rgba(sky_hex)
            bg.inputs["Strength"].default_value = strength


def build_environment(
    bpy: Any,
    environment_name: str = "science_lab",
    hero_prop_name: str = "glowing_brain_model",
    frame_start: int = 1,
    frame_end: int = 300,
) -> Dict[str, Any]:
    """Construct a detailed scene-specific 3D environment with architecture, props, and focal exhibit."""
    collection = bpy.data.collections.new(f"Env_{environment_name}")
    bpy.context.scene.collection.children.link(collection)
    mats = build_studio_materials(bpy)

    env_themes = {
        "science_lab": ("#0D1524", mats["glow_cyan"]),
        "anatomy_stage": ("#150D22", mats["glow_neural"]),
        "space_void": ("#03060E", mats["glow_cyan"]),
        "city_street": ("#121D2E", mats["glow_amber"]),
        "workshop": ("#1C1510", mats["glow_amber"]),
        "deep_ocean": ("#021320", mats["glow_cyan"]),
        "desert_ruins": ("#241710", mats["glow_amber"]),
    }
    sky_hex, accent_mat = env_themes.get(environment_name, ("#0D1524", mats["glow_cyan"]))
    _setup_world_environment(bpy, sky_hex=sky_hex, strength=0.55)

    created_objs: List[Any] = []

    # 1. Architectural Room Shell: Glossy tiled floor, back wall, side wall, ceiling light rig
    created_objs.append(_add_mesh(bpy, "plane", "Env_StudioFloor", (0.0, 0.5, 0.0), (14.0, 14.0, 1.0), mats["floor_tile"], collection))
    created_objs.append(_add_mesh(bpy, "cube", "Env_BackWall", (0.0, 3.2, 2.5), (5.5, 0.15, 2.6), mats["wall_panel"], collection))
    created_objs.append(_add_mesh(bpy, "cube", "Env_LeftWall", (-3.8, 0.5, 2.5), (0.15, 4.0, 2.6), mats["wall_panel"], collection))
    created_objs.append(_add_mesh(bpy, "cube", "Env_RightWall", (3.8, 0.5, 2.5), (0.15, 4.0, 2.6), mats["wall_panel"], collection))

    # Architectural glowing wall ribs & ceiling light bars for rich background depth
    for idx, x_rib in enumerate((-2.2, -1.1, 0.0, 1.1, 2.2)):
        created_objs.append(_add_mesh(bpy, "cube", f"Env_WallPillar_{idx}", (x_rib, 3.02, 2.4), (0.07, 0.08, 2.4), mats["steel"], collection))
        if idx in (1, 3):
            created_objs.append(_add_mesh(bpy, "cube", f"Env_AccentStrip_{idx}", (x_rib, 2.94, 2.2), (0.018, 0.018, 1.8), accent_mat, collection))

    # 2. Lab Workbench & Shelving Background Props (out-of-focus depth interest)
    created_objs.append(_add_mesh(bpy, "cube", "Env_Workbench", (-1.15, 2.15, 0.45), (0.95, 0.42, 0.45), mats["bench_dark"], collection))
    created_objs.append(_add_mesh(bpy, "cube", "Env_MonitorStand", (-1.45, 2.20, 1.05), (0.04, 0.04, 0.16), mats["steel"], collection))
    created_objs.append(_add_mesh(bpy, "cube", "Env_MonitorScreen", (-1.45, 2.15, 1.24), (0.34, 0.02, 0.22), accent_mat, collection, rot=(0.0, 0.0, 0.25)))

    # Glass beakers on rear workbench
    for b_idx, bx in enumerate((-0.92, -0.74, -0.58)):
        created_objs.append(_add_mesh(bpy, "cylinder", f"Env_Beaker_{b_idx}", (bx, 2.08, 1.02), (0.055, 0.055, 0.12), mats["glass"], collection))
        created_objs.append(_add_mesh(bpy, "cylinder", f"Env_BeakerLiquid_{b_idx}", (bx, 2.08, 0.98), (0.045, 0.045, 0.06), accent_mat, collection))

    # Floating wall shelf & specimen canisters
    created_objs.append(_add_mesh(bpy, "cube", "Env_WallShelf", (1.25, 2.85, 1.85), (0.85, 0.22, 0.03), mats["steel"], collection))
    for j_idx, jx in enumerate((0.80, 1.25, 1.70)):
        created_objs.append(_add_mesh(bpy, "cylinder", f"Env_Jar_{j_idx}", (jx, 2.85, 2.02), (0.06, 0.06, 0.14), mats["glass"], collection))

    # 3. Foreground Demonstration Pedestal & Open-Frame Exhibit Showcase next to Kip Lumen
    pedestal_x, pedestal_y = 0.58, 0.18
    created_objs.append(_add_mesh(bpy, "cylinder", "Env_HeroPedestalBase", (pedestal_x, pedestal_y, 0.46), (0.23, 0.23, 0.46), mats["bench_dark"], collection))
    created_objs.append(_add_mesh(bpy, "cylinder", "Env_HeroPedestalTrim", (pedestal_x, pedestal_y, 0.93), (0.24, 0.24, 0.02), accent_mat, collection))
    created_objs.append(_add_mesh(bpy, "torus", "Env_HeroShowcaseTopRing", (pedestal_x, pedestal_y, 1.50), (0.22, 0.22, 0.06), mats["steel"], collection))
    for s_idx, ang in enumerate((0.0, 2.094, 4.188)):
        sx = pedestal_x + 0.21 * math.cos(ang)
        sy = pedestal_y + 0.21 * math.sin(ang)
        created_objs.append(_add_mesh(bpy, "cylinder", f"Env_HeroStrut_{s_idx}", (sx, sy, 1.22), (0.010, 0.010, 0.29), mats["steel"], collection))

    # Multi-part hero exhibit (glowing brain hemispheres + crisp thin orbital energy ring)
    hero_core = _add_mesh(bpy, "sphere", f"HeroProp_{hero_prop_name}_L", (pedestal_x - 0.045, pedestal_y, 1.24), (0.095, 0.135, 0.11), mats["glow_neural"], collection)
    hero_core_r = _add_mesh(bpy, "sphere", f"HeroProp_{hero_prop_name}_R", (pedestal_x + 0.045, pedestal_y, 1.24), (0.095, 0.135, 0.11), mats["glow_neural"], collection)
    hero_ring = _add_mesh(bpy, "torus", f"HeroProp_{hero_prop_name}_Ring", (pedestal_x, pedestal_y, 1.24), (0.18, 0.18, 0.045), accent_mat, collection, rot=(0.45, 0.25, 0.0))

    # Animate hero exhibit gentle hover & rotation across timeline
    for obj_item, spin_mult in ((hero_core, 1.0), (hero_core_r, 1.0), (hero_ring, -2.0)):
        obj_item.rotation_euler = (0.35 if obj_item == hero_ring else 0.0, 0.0, 0.0)
        obj_item.keyframe_insert(data_path="rotation_euler", frame=frame_start)
        obj_item.rotation_euler = (0.35 if obj_item == hero_ring else 0.0, 0.0, math.pi * spin_mult)
        obj_item.keyframe_insert(data_path="rotation_euler", frame=frame_end)
        created_objs.append(obj_item)

    return {
        "environment": environment_name,
        "collection": collection,
        "hero_focus": hero_core,
        "object_count": len(created_objs),
    }


def setup_cinematic_lighting(bpy: Any, mood: str = "studio_three_point") -> Dict[str, Any]:
    """Build 3-point key, fill, rim, and practical overhead area lighting with soft shadows."""
    collection = bpy.data.collections.new("CinematicLighting")
    bpy.context.scene.collection.children.link(collection)

    presets = {
        "studio_three_point": ((260.0, (1.0, 0.95, 0.88)), (95.0, (0.68, 0.84, 1.0)), (240.0, (0.28, 0.86, 1.0))),
        "dramatic_rim": ((190.0, (1.0, 0.90, 0.82)), (55.0, (0.48, 0.68, 1.0)), (320.0, (0.25, 0.88, 1.0))),
        "warm_reveal": ((280.0, (1.0, 0.92, 0.80)), (120.0, (0.82, 0.90, 1.0)), (210.0, (1.0, 0.78, 0.42))),
    }
    (key_e, key_c), (fill_e, fill_c), (rim_e, rim_c) = presets.get(mood, presets["studio_three_point"])

    def add_light(name: str, loc: Tuple[float, float, float], rot: Tuple[float, float, float], energy: float, color: Tuple[float, float, float], size: float) -> Any:
        ldata = bpy.data.lights.new(name=name, type="AREA")
        ldata.energy = energy
        ldata.color = color
        ldata.size = size
        lobj = bpy.data.objects.new(name=name, object_data=ldata)
        lobj.location = loc
        lobj.rotation_euler = rot
        collection.objects.link(lobj)
        return lobj

    return {
        "key": add_light("KeyLight", (2.2, -2.5, 2.7), (0.95, 0.0, 0.68), key_e, key_c, 1.6),
        "fill": add_light("FillLight", (-2.4, -2.2, 2.0), (1.05, 0.0, -0.72), fill_e, fill_c, 2.6),
        "rim": add_light("RimLight", (-0.6, 2.2, 2.6), (-1.10, 0.0, 0.22), rim_e, rim_c, 1.2),
        "overhead": add_light("LabOverheadPanel", (0.0, 0.5, 3.8), (0.0, 0.0, 0.0), 140.0, (0.88, 0.95, 1.0), 2.8),
    }
