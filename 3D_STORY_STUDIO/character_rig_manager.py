"""Humanoid skeletal rig manager and facial expression controller for Blender."""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

HUMANOID_BONE_SPEC: List[Tuple[str, Tuple[float, float, float], Tuple[float, float, float], Optional[str]]] = [
    ("Hips", (0.0, 0.0, 0.88), (0.0, 0.0, 0.98), None),
    ("Spine", (0.0, 0.0, 0.98), (0.0, 0.0, 1.18), "Hips"),
    ("Chest", (0.0, 0.0, 1.18), (0.0, 0.0, 1.38), "Spine"),
    ("Neck", (0.0, 0.0, 1.38), (0.0, 0.0, 1.48), "Chest"),
    ("Head", (0.0, 0.0, 1.48), (0.0, 0.0, 1.72), "Neck"),
    ("Shoulder_L", (-0.06, 0.0, 1.34), (-0.22, 0.0, 1.34), "Chest"),
    ("UpperArm_L", (-0.24, 0.0, 1.34), (-0.24, 0.0, 1.07), "Shoulder_L"),
    ("Forearm_L", (-0.24, 0.0, 1.07), (-0.24, 0.0, 0.82), "UpperArm_L"),
    ("Hand_L", (-0.24, 0.0, 0.82), (-0.24, 0.0, 0.72), "Forearm_L"),
    ("Shoulder_R", (0.06, 0.0, 1.34), (0.22, 0.0, 1.34), "Chest"),
    ("UpperArm_R", (0.24, 0.0, 1.34), (0.24, 0.0, 1.07), "Shoulder_R"),
    ("Forearm_R", (0.24, 0.0, 1.07), (0.24, 0.0, 0.82), "UpperArm_R"),
    ("Hand_R", (0.24, 0.0, 0.82), (0.24, 0.0, 0.72), "Forearm_R"),
    ("Thigh_L", (-0.105, 0.0, 0.84), (-0.105, 0.0, 0.44), "Hips"),
    ("Shin_L", (-0.105, 0.0, 0.44), (-0.105, 0.0, 0.08), "Thigh_L"),
    ("Foot_L", (-0.105, 0.0, 0.08), (-0.105, -0.14, 0.02), "Shin_L"),
    ("Thigh_R", (0.105, 0.0, 0.84), (0.105, 0.0, 0.44), "Hips"),
    ("Shin_R", (0.105, 0.0, 0.44), (0.105, 0.0, 0.08), "Thigh_R"),
    ("Foot_R", (0.105, 0.0, 0.08), (0.105, -0.14, 0.02), "Shin_R"),
]

# Explicit mapping from mesh part prefixes to dominant armature bone for rock-solid headless skinning
PART_BONE_MAP: Dict[str, str] = {
    "Kip_Head_Mesh": "Head",
    "Kip_Neck": "Neck",
    "Kip_Turtleneck_Collar": "Neck",
    "Kip_Shirt_Torso": "Chest",
    "Kip_Terracotta_Vest": "Chest",
    "Kip_UpperArm_L": "UpperArm_L",
    "Kip_Forearm_L": "Forearm_L",
    "Kip_Hand_L": "Hand_L",
    "Kip_UpperArm_R": "UpperArm_R",
    "Kip_Forearm_R": "Forearm_R",
    "Kip_Hand_R": "Hand_R",
    "Kip_Pelvis_Trousers": "Hips",
    "Kip_Thigh_L": "Thigh_L",
    "Kip_Shin_L": "Shin_L",
    "Kip_Boot_L": "Foot_L",
    "Kip_Thigh_R": "Thigh_R",
    "Kip_Shin_R": "Shin_R",
    "Kip_Boot_R": "Foot_R",
}


def build_humanoid_armature(
    bpy: Any,
    character_parts: Dict[str, Any],
) -> Any:
    """Create a 19-bone humanoid Armature and bind character meshes cleanly."""
    if character_parts.get("armature") is not None:
        return character_parts["armature"]

    root_obj = character_parts["root"]
    collection = character_parts.get("collection", bpy.context.scene.collection)

    arm_data = bpy.data.armatures.new("KipLumen_Rig")
    arm_obj = bpy.data.objects.new("KipLumen_Armature", arm_data)
    arm_obj.location = root_obj.location
    collection.objects.link(arm_obj)
    arm_obj.parent = root_obj
    arm_obj.location = (0.0, 0.0, 0.0)

    # Inside real Blender, enter EDIT mode to construct bone hierarchy
    if hasattr(bpy.ops, "object") and hasattr(bpy.ops.object, "mode_set"):
        bpy.context.view_layer.objects.active = arm_obj
        bpy.ops.object.mode_set(mode="EDIT")
        edit_bones = arm_data.edit_bones
        created: Dict[str, Any] = {}
        for b_name, head_pt, tail_pt, parent_name in HUMANOID_BONE_SPEC:
            bone = edit_bones.new(b_name)
            bone.head = head_pt
            bone.tail = tail_pt
            if parent_name and parent_name in created:
                bone.parent = created[parent_name]
            created[b_name] = bone
        bpy.ops.object.mode_set(mode="OBJECT")

        for pb in arm_obj.pose.bones:
            pb.rotation_mode = "XYZ"

    # Bind meshes deterministically:
    # - Head mesh (and all its child eyes/eyelids/lips/ears/hair) bone-parented to 'Head'
    # - Magnifier / chest attachments bone-parented to 'Chest'
    # - Body & limb meshes bound via vertex groups + ARMATURE modifier
    for mesh_obj in character_parts.get("deform_meshes", []):
        bone_name = PART_BONE_MAP.get(mesh_obj.name, "Chest")
        if mesh_obj.name == "Kip_Head_Mesh":
            mesh_obj.parent = arm_obj
            mesh_obj.parent_type = "BONE"
            mesh_obj.parent_bone = "Head"
            # Head bone tail is at (0, 0, 1.72); head center is at (0, 0, 1.59)
            mesh_obj.location = (0.0, 0.0, -0.13)
            continue

        if hasattr(mesh_obj, "vertex_groups") and hasattr(mesh_obj.data, "vertices"):
            vg = mesh_obj.vertex_groups.new(name=bone_name)
            vert_indices = [v.index for v in mesh_obj.data.vertices]
            if vert_indices:
                vg.add(vert_indices, 1.0, "REPLACE")
            mod = mesh_obj.modifiers.new(name="ArmatureDeform", type="ARMATURE")
            mod.object = arm_obj
        mesh_obj.parent = arm_obj

    # Keep brass magnifier attached rigidly to Chest bone if present
    magnifier = next(
        (obj for obj in bpy.context.scene.objects if getattr(obj, "name", "") == "Kip_Brass_Magnifier"),
        None,
    )
    if magnifier is not None:
        magnifier.parent = arm_obj
        magnifier.parent_type = "BONE"
        magnifier.parent_bone = "Chest"
        # Chest bone tail is at (0, 0, 1.38); vest center (1.12) + local (0.12) = 1.24 -> -0.14
        magnifier.location = (-0.095, -0.138, -0.14)

    character_parts["armature"] = arm_obj
    return arm_obj


def set_facial_expression(
    character_parts: Dict[str, Any],
    expression: str,
    frame: int,
    jaw_open: float = 0.0,
    blink_amount: float = 0.0,
) -> None:
    """Keyframe facial expression shape keys and eyelid blink on Kip Lumen."""
    head = character_parts.get("head")
    if head and getattr(head.data, "shape_keys", None):
        kb = head.data.shape_keys.key_blocks
        weights = {
            "JawOpen": max(0.0, min(1.0, jaw_open)),
            "Smile": 0.75 if expression == "smiling" else (0.20 if expression == "curious" else 0.0),
            "Surprise": 0.85 if expression == "surprised" else 0.0,
            "Concerned": 0.80 if expression == "concerned" else 0.0,
        }
        for key_name, val in weights.items():
            if key_name in kb:
                kb[key_name].value = val
                kb[key_name].keyframe_insert(data_path="value", frame=frame)

    # Eyelid blink animation via eyelid vertical scale/location
    for side in ("l", "r"):
        lid = character_parts.get(f"eyelid_{side}")
        if lid:
            z_closed = 0.031 - 0.011 * blink_amount
            lid.location = (lid.location[0], lid.location[1], z_closed)
            lid.scale = (lid.scale[0], lid.scale[1], 0.55 + 0.55 * blink_amount)
            lid.keyframe_insert(data_path="location", frame=frame)
            lid.keyframe_insert(data_path="scale", frame=frame)
