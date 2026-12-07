"""Character asset manager: external GLB/FBX/OBJ loader + smooth sculpted anatomical Blender character."""

from __future__ import annotations

import json
import math
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from characters.character_consistency import check_character_consistency, load_canonical_character
from material_manager import build_kip_lumen_materials
from studio_core.config_loader import get_studio_root

# Verified CC0 (Public Domain) external character references investigated for future/optional asset import.
CC0_EXTERNAL_CHARACTER_CATALOG: Dict[str, Dict[str, str]] = {
    "quaternius_universal_base": {
        "license": "CC0-1.0 (Public Domain)",
        "source": "https://quaternius.com / https://quaternius.itch.io/universal-base-characters",
        "format": "glb",
        "notes": "Rigged humanoid male/female base meshes in GLB/FBX/BLEND under CC0.",
    }
}


def _apply_smooth_and_subsurf(bpy: Any, obj: Any, levels: int = 2) -> None:
    """Enable smooth polygon shading and Subdivision Surface on a Blender mesh."""
    if hasattr(obj, "data") and hasattr(obj.data, "polygons"):
        for poly in obj.data.polygons:
            poly.use_smooth = True
    if hasattr(obj, "modifiers"):
        try:
            mod = obj.modifiers.new(name="Subsurf", type="SUBSURF")
            mod.levels = levels
            mod.render_levels = levels
        except Exception:
            pass


def _link_to_collection(obj: Any, collection: Any) -> None:
    for col in list(getattr(obj, "users_collection", [])):
        col.objects.unlink(obj)
    collection.objects.link(obj)


def _create_bmesh_object(
    bpy: Any,
    name: str,
    collection: Any,
    material: Any,
    parent: Any,
    builder_fn: Any,
) -> Any:
    """Create a sculpted bmesh object when running inside Blender, or a mock mesh during unit tests."""
    try:
        import bmesh  # type: ignore
    except ImportError:
        bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=16, location=(0.0, 0.0, 0.0))
        obj = bpy.context.active_object
        obj.name = name
        if hasattr(obj.data, "materials"):
            obj.data.materials.append(material)
        _link_to_collection(obj, collection)
        obj.parent = parent
        return obj

    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    builder_fn(bm)
    bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    obj.data.materials.append(material)
    collection.objects.link(obj)
    obj.parent = parent
    return obj


def _deform_head_topology(bm: Any) -> None:
    """Sculpt a UV sphere into an anatomical head with cranium, brow, cheekbones, jaw, nose, and eye sockets."""
    import bmesh  # type: ignore

    bmesh.ops.create_uvsphere(bm, u_segments=32, v_segments=20, radius=0.118)
    for v in bm.verts:
        x, y, z = v.co.x, v.co.y, v.co.z
        # Elongate vertically for human cranial height (~24cm)
        z *= 1.18
        # Narrower jaw at bottom, fuller cranium at top
        if z < -0.02:
            taper = max(0.58, 1.0 + z * 2.2)
            x *= taper
            y *= 0.90 if y < 0 else 0.78
        # Flatten back slightly and round cranium
        if z > 0.02:
            x *= 1.04
            y *= 1.06
        # Eye sockets (slight concave recess at z ~ 0.025, y < -0.05)
        if y < -0.04 and 0.005 < z < 0.050 and 0.022 < abs(x) < 0.068:
            y += 0.016 * math.exp(-((abs(x) - 0.045) ** 2) / 0.0004 - ((z - 0.026) ** 2) / 0.0003)
        # Brow ridge
        if y < -0.05 and 0.045 < z < 0.070 and abs(x) < 0.075:
            y -= 0.010 * math.cos((abs(x) / 0.075) * math.pi * 0.5)
        # Sculpted nose bridge & tip
        if y < -0.06 and -0.028 < z < 0.040 and abs(x) < 0.022:
            nose_profile = math.exp(-((x / 0.014) ** 2)) * max(0.0, 1.0 - abs(z + 0.005) / 0.045)
            y -= 0.026 * nose_profile
        # Cheekbone fullness
        if y < -0.02 and -0.015 < z < 0.020 and 0.045 < abs(x) < 0.095:
            y -= 0.008
        # Chin protrusion
        if y < -0.04 and -0.115 < z < -0.065 and abs(x) < 0.036:
            y -= 0.011 * math.exp(-((x / 0.025) ** 2))
        v.co.x, v.co.y, v.co.z = x, y, z


def _deform_hair_crown_topology(bm: Any) -> None:
    """Sculpt a hair cap covering top, back, and temples while keeping the front face unobstructed."""
    import bmesh  # type: ignore

    bmesh.ops.create_uvsphere(bm, u_segments=28, v_segments=18, radius=0.129)
    for v in bm.verts:
        x, y, z = v.co.x, v.co.y, v.co.z
        # Stretch vertically slightly for natural head crown
        z *= 1.08
        y *= 1.06
        # Carve out front face opening so forehead, brows, eyes, nose, and mouth stay fully visible
        if y < 0.01 and z < 0.072:
            # Pull front-lower hair vertices backward behind the face/ears
            pull = min(1.0, (0.072 - z) / 0.09)
            if abs(x) < 0.092:
                y = max(y, 0.025)
                z = max(z, 0.068 - 0.02 * pull)
            else:
                # Sideburns / temple taper
                x *= 0.96
                y = max(y, -0.025)
        v.co.x, v.co.y, v.co.z = x, y, z


def _deform_torso_topology(bm: Any, radial_scale: float = 1.0, is_vest: bool = False) -> None:
    """Create an anatomical torso/garment mesh from subdivided rings with chest, waist, and hip taper."""
    import bmesh  # type: ignore

    bmesh.ops.create_uvsphere(bm, u_segments=28, v_segments=20, radius=0.22 * radial_scale)
    for v in bm.verts:
        x, y, z = v.co.x, v.co.y, v.co.z
        # Stretch vertically across 0.54m torso height
        z *= 1.35
        # Flatten front-to-back depth for realistic ribcage/abdomen
        y *= 0.62
        # Waist pinch around z ~ -0.05, broader chest/shoulders near z ~ +0.16
        if z > 0.02:
            chest_expand = 1.0 + 0.22 * min(1.0, z / 0.20)
            x *= chest_expand
            if y < 0:
                y *= 1.12
        elif -0.14 < z <= 0.02:
            waist_taper = 0.84 + 0.14 * abs(z + 0.06) / 0.10
            x *= waist_taper
        else:
            x *= 0.96
        if is_vest:
            # Open slight V-collar front neckline on vest
            if y < -0.04 and z > 0.18 and abs(x) < 0.08:
                z -= 0.055 * (1.0 - abs(x) / 0.08)
        v.co.x, v.co.y, v.co.z = x, y, z


def _deform_limb_capsule(bm: Any, length: float, top_r: float, bot_r: float) -> None:
    """Create an organic tapered limb mesh oriented vertically along Z from -length/2 to +length/2."""
    import bmesh  # type: ignore

    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=20,
        radius1=bot_r,
        radius2=top_r,
        depth=length,
    )
    bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=2, use_grid_fill=True)


def _create_hand_mesh(bm: Any, side_sign: float) -> None:
    """Build an anatomical palm + thumb + 4 sculpted fingers."""
    import bmesh  # type: ignore
    from mathutils import Matrix  # type: ignore

    # Palm
    bmesh.ops.create_icosphere(bm, subdivisions=2, radius=0.042)
    for v in bm.verts:
        v.co.x *= 0.88
        v.co.y *= 0.48
        v.co.z *= 1.15

    # 4 fingers (index, middle, ring, pinky) extending downward (-Z)
    finger_specs = [
        (-0.024 * side_sign, 0.072, 0.0085),
        (-0.008 * side_sign, 0.078, 0.0090),
        (0.009 * side_sign, 0.072, 0.0085),
        (0.025 * side_sign, 0.060, 0.0075),
    ]
    for fx, flen, frad in finger_specs:
        ret = bmesh.ops.create_cone(
            bm, cap_ends=True, segments=12, radius1=frad * 0.72, radius2=frad, depth=flen
        )
        for v in ret["verts"]:
            v.co += Vector3_compat(fx, -0.008, -0.042 - flen * 0.45)

    # Thumb angled inward/forward
    thumb_ret = bmesh.ops.create_cone(
        bm, cap_ends=True, segments=12, radius1=0.008, radius2=0.011, depth=0.052
    )
    rot_m = Matrix.Rotation(0.55 * side_sign, 4, "Y")
    for v in thumb_ret["verts"]:
        v.co = (rot_m @ v.co) + Vector3_compat(-0.036 * side_sign, -0.018, -0.022)


def Vector3_compat(x: float, y: float, z: float) -> Any:
    try:
        from mathutils import Vector  # type: ignore

        return Vector((x, y, z))
    except ImportError:
        return (x, y, z)


def _add_head_facial_shape_keys(head_obj: Any) -> None:
    """Add facial expression shape keys (JawOpen, Smile, Surprise, Concerned) to head mesh."""
    if not hasattr(head_obj, "shape_key_add") or not hasattr(head_obj.data, "vertices"):
        return
    try:
        head_obj.shape_key_add(name="Basis", from_mix=False)
        jaw_sk = head_obj.shape_key_add(name="JawOpen", from_mix=False)
        smile_sk = head_obj.shape_key_add(name="Smile", from_mix=False)
        surp_sk = head_obj.shape_key_add(name="Surprise", from_mix=False)
        conc_sk = head_obj.shape_key_add(name="Concerned", from_mix=False)

        for idx, v in enumerate(head_obj.data.vertices):
            x, y, z = v.co.x, v.co.y, v.co.z
            # Jaw drop region
            if y < -0.02 and z < -0.035:
                weight = min(1.0, (-0.035 - z) / 0.06)
                jaw_sk.data[idx].co = (x, y + 0.008 * weight, z - 0.024 * weight)
            # Smile lip corners lift
            if y < -0.04 and -0.065 < z < -0.020 and 0.015 < abs(x) < 0.055:
                smile_sk.data[idx].co = (x * 1.06, y + 0.006, z + 0.011)
            # Surprise brow lift + jaw drop
            if y < -0.04 and 0.035 < z < 0.075 and abs(x) < 0.075:
                surp_sk.data[idx].co = (x, y, z + 0.014)
            elif y < -0.02 and z < -0.035:
                surp_sk.data[idx].co = (x, y + 0.006, z - 0.018)
            # Concerned inner brow furrow
            if y < -0.04 and 0.035 < z < 0.070 and abs(x) < 0.045:
                conc_sk.data[idx].co = (x * 0.90, y - 0.004, z - 0.009)
    except Exception:
        pass


def build_anatomical_kip_lumen(
    bpy: Any,
    spec: Dict[str, Any],
    location: Tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> Dict[str, Any]:
    """Build an anatomical, smooth-shaded, layered Kip Lumen character ready for skeletal rigging."""
    collection = bpy.data.collections.new("KipLumen_Character")
    bpy.context.scene.collection.children.link(collection)
    mats = build_kip_lumen_materials(bpy, spec)

    root_obj = bpy.data.objects.new("KipLumen_Root", None)
    root_obj.location = location
    collection.objects.link(root_obj)

    parts: Dict[str, Any] = {"root": root_obj, "collection": collection, "deform_meshes": [], "head_attachments": []}

    # 1. Head & Facial Shape Keys (centered at z=1.58 so chin overlaps smoothly into neck)
    def build_head(bm: Any) -> None:
        _deform_head_topology(bm)

    head = _create_bmesh_object(bpy, "Kip_Head_Mesh", collection, mats["skin"], root_obj, build_head)
    head.location = (0.0, 0.0, 1.58)
    _apply_smooth_and_subsurf(bpy, head, levels=2)
    _add_head_facial_shape_keys(head)
    parts["head"] = head
    parts["deform_meshes"].append(head)

    # 2. Eyes (Sclera, Amber Iris, Pupil) + Eyelids in root-aligned coordinates for clean ArmatureDeform
    for side_name, sx in (("L", -0.038), ("R", 0.038)):
        eye = _create_bmesh_object(
            bpy,
            f"Kip_Eyeball_{side_name}",
            collection,
            mats["sclera"],
            root_obj,
            lambda bm: __import__("bmesh").ops.create_uvsphere(bm, u_segments=20, v_segments=14, radius=0.017),
        )
        eye.location = (sx, -0.098, 1.605)
        _apply_smooth_and_subsurf(bpy, eye, levels=1)
        parts["head_attachments"].append(eye)

        iris = _create_bmesh_object(
            bpy,
            f"Kip_Iris_{side_name}",
            collection,
            mats["iris"],
            root_obj,
            lambda bm: __import__("bmesh").ops.create_uvsphere(bm, u_segments=18, v_segments=12, radius=0.0095),
        )
        iris.location = (sx, -0.110, 1.605)
        iris.scale = (1.0, 0.45, 1.0)
        _apply_smooth_and_subsurf(bpy, iris, levels=1)
        parts["head_attachments"].append(iris)

        pupil = _create_bmesh_object(
            bpy,
            f"Kip_Pupil_{side_name}",
            collection,
            mats["pupil"],
            root_obj,
            lambda bm: __import__("bmesh").ops.create_uvsphere(bm, u_segments=14, v_segments=10, radius=0.0048),
        )
        pupil.location = (sx, -0.114, 1.605)
        pupil.scale = (1.0, 0.45, 1.0)
        parts["head_attachments"].append(pupil)

        # Upper Eyelid cap for natural blinking
        eyelid = _create_bmesh_object(
            bpy,
            f"Kip_Eyelid_{side_name}",
            collection,
            mats["skin"],
            root_obj,
            lambda bm: __import__("bmesh").ops.create_uvsphere(bm, u_segments=18, v_segments=12, radius=0.0195),
        )
        eyelid.location = (sx, -0.097, 1.613)
        eyelid.scale = (1.08, 0.95, 0.50)
        _apply_smooth_and_subsurf(bpy, eyelid, levels=1)
        parts[f"eyelid_{side_name.lower()}"] = eyelid
        parts["head_attachments"].append(eyelid)

    # 3. Sculpted Lips & Ears
    lips = _create_bmesh_object(
        bpy,
        "Kip_Lips",
        collection,
        mats["lips"],
        root_obj,
        lambda bm: __import__("bmesh").ops.create_uvsphere(bm, u_segments=18, v_segments=10, radius=0.024),
    )
    lips.location = (0.0, -0.105, 1.534)
    lips.scale = (1.25, 0.45, 0.35)
    _apply_smooth_and_subsurf(bpy, lips, levels=1)
    parts["head_attachments"].append(lips)

    for side_name, sx in (("L", -0.116), ("R", 0.116)):
        ear = _create_bmesh_object(
            bpy,
            f"Kip_Ear_{side_name}",
            collection,
            mats["skin"],
            root_obj,
            lambda bm: __import__("bmesh").ops.create_uvsphere(bm, u_segments=16, v_segments=12, radius=0.025),
        )
        ear.location = (sx, 0.008, 1.590)
        ear.scale = (0.38, 0.72, 1.22)
        _apply_smooth_and_subsurf(bpy, ear, levels=1)
        parts["head_attachments"].append(ear)

    # 4. Sculpted Hair Crown (open front face) + Signature Front-Left Cowlick
    hair_crown = _create_bmesh_object(
        bpy,
        "Kip_Hair_Crown",
        collection,
        mats["hair"],
        root_obj,
        _deform_hair_crown_topology,
    )
    hair_crown.location = (0.0, 0.012, 1.608)
    _apply_smooth_and_subsurf(bpy, hair_crown, levels=2)
    parts["head_attachments"].append(hair_crown)

    cowlick = _create_bmesh_object(
        bpy,
        "Kip_Hair_Cowlick",
        collection,
        mats["hair"],
        root_obj,
        lambda bm: _deform_limb_capsule(bm, 0.095, 0.007, 0.022),
    )
    cowlick.location = (-0.038, -0.088, 1.718)
    cowlick.rotation_euler = (1.05, 0.25, -0.35)
    _apply_smooth_and_subsurf(bpy, cowlick, levels=2)
    parts["head_attachments"].append(cowlick)

    # 5. Neck, Ribbed Turtleneck, Quilted Terracotta Vest, Brass Magnifier
    neck = _create_bmesh_object(
        bpy,
        "Kip_Neck",
        collection,
        mats["skin"],
        root_obj,
        lambda bm: _deform_limb_capsule(bm, 0.16, 0.056, 0.064),
    )
    neck.location = (0.0, 0.0, 1.43)
    _apply_smooth_and_subsurf(bpy, neck, levels=1)
    parts["deform_meshes"].append(neck)

    collar = _create_bmesh_object(
        bpy,
        "Kip_Turtleneck_Collar",
        collection,
        mats["shirt"],
        root_obj,
        lambda bm: _deform_limb_capsule(bm, 0.09, 0.068, 0.075),
    )
    collar.location = (0.0, 0.0, 1.38)
    _apply_smooth_and_subsurf(bpy, collar, levels=2)
    parts["deform_meshes"].append(collar)

    shirt_torso = _create_bmesh_object(
        bpy,
        "Kip_Shirt_Torso",
        collection,
        mats["shirt"],
        root_obj,
        lambda bm: _deform_torso_topology(bm, radial_scale=0.96, is_vest=False),
    )
    shirt_torso.location = (0.0, 0.0, 1.12)
    _apply_smooth_and_subsurf(bpy, shirt_torso, levels=2)
    parts["deform_meshes"].append(shirt_torso)

    vest = _create_bmesh_object(
        bpy,
        "Kip_Terracotta_Vest",
        collection,
        mats["vest"],
        root_obj,
        lambda bm: _deform_torso_topology(bm, radial_scale=1.06, is_vest=True),
    )
    vest.location = (0.0, 0.0, 1.12)
    _apply_smooth_and_subsurf(bpy, vest, levels=2)
    parts["torso"] = vest
    parts["deform_meshes"].append(vest)

    # Brass Pocket Magnifier (distinguishing feature on left vest strap)
    magnifier = _create_bmesh_object(
        bpy,
        "Kip_Brass_Magnifier",
        collection,
        mats["brass"],
        root_obj,
        lambda bm: __import__("bmesh").ops.create_cone(bm, cap_ends=True, segments=24, radius1=0.032, radius2=0.032, depth=0.014),
    )
    magnifier.location = (-0.095, -0.145, 1.24)
    magnifier.rotation_euler = (math.pi * 0.5, 0.0, 0.0)
    _apply_smooth_and_subsurf(bpy, magnifier, levels=1)
    parts["deform_meshes"].append(magnifier)

    # 6. Anatomical Arms & 5-Finger Hands (tucked cleanly into vest shoulders)
    for side_name, sx in (("L", -1.0), ("R", 1.0)):
        uarm = _create_bmesh_object(
            bpy,
            f"Kip_UpperArm_{side_name}",
            collection,
            mats["shirt"],
            root_obj,
            lambda bm: _deform_limb_capsule(bm, 0.31, 0.062, 0.048),
        )
        uarm.location = (0.215 * sx, 0.0, 1.22)
        _apply_smooth_and_subsurf(bpy, uarm, levels=2)
        parts[f"arm_{side_name.lower()}"] = uarm
        parts["deform_meshes"].append(uarm)

        farm = _create_bmesh_object(
            bpy,
            f"Kip_Forearm_{side_name}",
            collection,
            mats["shirt"],
            root_obj,
            lambda bm: _deform_limb_capsule(bm, 0.27, 0.046, 0.036),
        )
        farm.location = (0.215 * sx, 0.0, 0.95)
        _apply_smooth_and_subsurf(bpy, farm, levels=2)
        parts["deform_meshes"].append(farm)

        hand = _create_bmesh_object(
            bpy,
            f"Kip_Hand_{side_name}",
            collection,
            mats["skin"],
            root_obj,
            lambda bm, s=sx: _create_hand_mesh(bm, s),
        )
        hand.location = (0.215 * sx, 0.0, 0.79)
        _apply_smooth_and_subsurf(bpy, hand, levels=1)
        parts["deform_meshes"].append(hand)

    # 7. Pelvis, Articulated Trousers (Thighs & Shins), Sculpted Boots & Brass Buckles
    pelvis = _create_bmesh_object(
        bpy,
        "Kip_Pelvis_Trousers",
        collection,
        mats["trousers"],
        root_obj,
        lambda bm: _deform_limb_capsule(bm, 0.18, 0.17, 0.16),
    )
    pelvis.location = (0.0, 0.0, 0.85)
    pelvis.scale = (1.08, 0.68, 1.0)
    _apply_smooth_and_subsurf(bpy, pelvis, levels=2)
    parts["deform_meshes"].append(pelvis)

    for side_name, sx in (("L", -0.105), ("R", 0.105)):
        thigh = _create_bmesh_object(
            bpy,
            f"Kip_Thigh_{side_name}",
            collection,
            mats["trousers"],
            root_obj,
            lambda bm: _deform_limb_capsule(bm, 0.41, 0.088, 0.068),
        )
        thigh.location = (sx, 0.0, 0.62)
        _apply_smooth_and_subsurf(bpy, thigh, levels=2)
        parts["deform_meshes"].append(thigh)

        shin = _create_bmesh_object(
            bpy,
            f"Kip_Shin_{side_name}",
            collection,
            mats["trousers"],
            root_obj,
            lambda bm: _deform_limb_capsule(bm, 0.39, 0.066, 0.052),
        )
        shin.location = (sx, 0.0, 0.25)
        _apply_smooth_and_subsurf(bpy, shin, levels=2)
        parts["deform_meshes"].append(shin)

        boot = _create_bmesh_object(
            bpy,
            f"Kip_Boot_{side_name}",
            collection,
            mats["boots"],
            root_obj,
            lambda bm: __import__("bmesh").ops.create_uvsphere(bm, u_segments=20, v_segments=14, radius=0.075),
        )
        boot.location = (sx, -0.04, 0.065)
        boot.scale = (0.85, 1.65, 0.78)
        _apply_smooth_and_subsurf(bpy, boot, levels=2)
        parts["deform_meshes"].append(boot)

    return parts


def import_external_character_asset(
    bpy: Any,
    asset_path: Path,
    target_height_m: float = 1.74,
    location: Tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> Dict[str, Any]:
    """Import an external FBX, GLB/GLTF, OBJ, or BLEND character asset into Blender and normalize scale."""
    if not asset_path.exists():
        raise FileNotFoundError(f"External character asset not found: {asset_path}")

    ext = asset_path.suffix.lower()
    before_objs = set(bpy.context.scene.objects)

    if ext in (".glb", ".gltf"):
        bpy.ops.import_scene.gltf(filepath=str(asset_path))
    elif ext == ".fbx":
        bpy.ops.import_scene.fbx(filepath=str(asset_path))
    elif ext == ".obj":
        if hasattr(bpy.ops, "wm") and hasattr(bpy.ops.wm, "obj_import"):
            bpy.ops.wm.obj_import(filepath=str(asset_path))
        else:
            bpy.ops.import_scene.obj(filepath=str(asset_path))
    elif ext == ".blend":
        with bpy.data.libraries.load(str(asset_path), link=False) as (data_from, data_to):
            data_to.objects = list(data_from.objects)
        for obj in data_to.objects:
            if obj is not None:
                bpy.context.scene.collection.objects.link(obj)
    else:
        raise ValueError(f"Unsupported character asset format '{ext}'. Expected .glb, .gltf, .fbx, .obj, or .blend.")

    imported = [obj for obj in bpy.context.scene.objects if obj not in before_objs]
    armatures = [obj for obj in imported if getattr(obj, "type", "") == "ARMATURE"]
    meshes = [obj for obj in imported if getattr(obj, "type", "") == "MESH"]

    for m in meshes:
        _apply_smooth_and_subsurf(bpy, m, levels=1)

    root_obj = armatures[0] if armatures else bpy.data.objects.new("ImportedChar_Root", None)
    if not armatures:
        bpy.context.scene.collection.objects.link(root_obj)
        for obj in imported:
            if getattr(obj, "parent", None) is None:
                obj.parent = root_obj

    # Normalize character height to target_height_m when bound_box is present
    if meshes and hasattr(meshes[0], "bound_box"):
        zs = [p[2] for m in meshes for p in m.bound_box]
        span = max(zs) - min(zs)
        if span > 0.05:
            scale_factor = target_height_m / span
            root_obj.scale = (scale_factor, scale_factor, scale_factor)

    root_obj.location = location
    return {
        "root": root_obj,
        "armature": armatures[0] if armatures else None,
        "deform_meshes": meshes,
        "imported_count": len(imported),
        "asset_path": str(asset_path),
    }


def download_cc0_character_if_configured(
    target_dir: Path,
    download_url: Optional[str] = None,
) -> Optional[Path]:
    """Download an explicit CC0 GLB/FBX character file when a direct URL is provided."""
    if not download_url:
        return None
    target_dir.mkdir(parents=True, exist_ok=True)
    filename = Path(download_url.split("?")[0]).name or "cc0_character.glb"
    dest = target_dir / filename
    if not dest.exists():
        urllib.request.urlretrieve(download_url, dest)
    return dest


def load_production_character(
    bpy: Any,
    character_id: str = "kip_lumen",
    location: Tuple[float, float, float] = (0.0, 0.0, 0.0),
    external_asset_path: Optional[Path] = None,
    root: Optional[Path] = None,
) -> Dict[str, Any]:
    """Load canonical Kip Lumen (external GLB/FBX/OBJ/BLEND if provided, else anatomical sculpted Blender mesh)."""
    studio_root = root or get_studio_root()
    spec = load_canonical_character(character_id, studio_root)
    report = check_character_consistency(spec, root=studio_root)
    if not report["passed"]:
        raise ValueError(f"Character consistency validation failed: {report['errors']}")

    if external_asset_path is not None and external_asset_path.exists():
        return import_external_character_asset(
            bpy,
            external_asset_path,
            target_height_m=float(spec["proportions"]["height_m"]),
            location=location,
        )

    # Check if a local external GLB/FBX override was placed in characters/main_character/
    char_dir = studio_root / "characters" / "main_character"
    for ext in (".glb", ".fbx", ".blend", ".obj"):
        candidate = char_dir / f"{character_id}{ext}"
        if candidate.exists():
            return import_external_character_asset(
                bpy,
                candidate,
                target_height_m=float(spec["proportions"]["height_m"]),
                location=location,
            )

    return build_anatomical_kip_lumen(bpy, spec, location=location)


def validate_character_assets(root: Optional[Path] = None) -> Dict[str, Any]:
    """Verify canonical character JSON, consistency rules, and registry metadata."""
    studio_root = root or get_studio_root()
    spec = load_canonical_character("kip_lumen", studio_root)
    consistency = check_character_consistency(spec, root=studio_root)
    return {
        "passed": consistency["passed"],
        "character_id": spec["character_id"],
        "cc0_catalog": CC0_EXTERNAL_CHARACTER_CATALOG,
        "consistency": consistency,
    }
