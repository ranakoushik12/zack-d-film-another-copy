"""Skeletal and facial animation manager synchronized with narration beats."""

from __future__ import annotations

import math
from typing import Any, Dict, List

from character_rig_manager import set_facial_expression

SUPPORTED_ANIMATIONS = (
    "idle",
    "walking",
    "running",
    "talking",
    "pointing",
    "looking_surprised",
    "looking_confused",
    "explaining",
    "object_interaction",
    "falling",
    "facial_reactions",
)


def _set_bone_rot(arm_obj: Any, bone_name: str, rot_xyz: tuple[float, float, float], frame: int) -> None:
    if not arm_obj or not hasattr(arm_obj, "pose"):
        return
    pb = arm_obj.pose.bones.get(bone_name)
    if pb is not None:
        pb.rotation_euler = rot_xyz
        pb.keyframe_insert(data_path="rotation_euler", frame=frame)


def _set_bone_loc(arm_obj: Any, bone_name: str, loc_xyz: tuple[float, float, float], frame: int) -> None:
    if not arm_obj or not hasattr(arm_obj, "pose"):
        return
    pb = arm_obj.pose.bones.get(bone_name)
    if pb is not None:
        pb.location = loc_xyz
        pb.keyframe_insert(data_path="location", frame=frame)


def apply_skeletal_animation_segment(
    character_parts: Dict[str, Any],
    animation_name: str,
    expression: str,
    frame_start: int,
    frame_end: int,
    fps: int = 30,
    narration_text: str = "",
) -> Dict[str, Any]:
    """Keyframe natural skeletal + facial motion across [frame_start, frame_end]."""
    arm_obj = character_parts.get("armature")
    anim = animation_name if animation_name in SUPPORTED_ANIMATIONS else "explaining"
    span = max(1, frame_end - frame_start)
    # Sample every 4 frames for fluid natural arcs
    step = max(2, min(5, span // 8)) if span >= 8 else 1
    frames = list(range(frame_start, frame_end, step)) + [frame_end]

    word_count = max(1, len(narration_text.split()))
    speech_rate = max(2.0, min(4.2, word_count / max(1.0, span / float(fps))))

    for frame in frames:
        t = (frame - frame_start) / float(span)
        sec = (frame - frame_start) / float(fps)
        phase = t * 2.0 * math.pi

        # Subtle natural breathing & blink cadence
        breath = 0.018 * math.sin(sec * 1.8)
        blink_cycle = sec % 3.2
        blink = math.sin(((blink_cycle - 3.02) / 0.18) * math.pi) if blink_cycle >= 3.02 else 0.0

        hips_loc = (0.0, 0.0, 0.0)
        spine_rot = (breath, 0.0, 0.0)
        chest_rot = (breath * 0.8, 0.0, 0.0)
        head_rot = (0.04 * math.sin(sec * 1.4), 0.0, 0.0)
        uarm_l = (0.12, 0.0, -0.10)
        farm_l = (-0.28, 0.0, 0.0)
        uarm_r = (0.12, 0.0, 0.10)
        farm_r = (-0.28, 0.0, 0.0)
        thigh_l = (0.0, 0.0, 0.0)
        shin_l = (0.0, 0.0, 0.0)
        thigh_r = (0.0, 0.0, 0.0)
        shin_r = (0.0, 0.0, 0.0)
        jaw = 0.0

        if anim == "idle":
            chest_rot = (breath, 0.02 * math.sin(sec * 0.9), 0.03 * math.cos(sec * 0.7))
            head_rot = (0.03 * math.sin(sec * 1.1), 0.04 * math.sin(sec * 0.6), 0.06 * math.sin(sec * 0.8))
        elif anim == "walking":
            stride = math.sin(sec * 5.2)
            hips_loc = (0.0, -0.45 + 0.90 * t, 0.025 * abs(stride))
            spine_rot = (0.04, 0.0, -0.06 * stride)
            thigh_l = (0.48 * stride, 0.0, 0.0)
            shin_l = (max(0.0, -0.55 * stride), 0.0, 0.0)
            thigh_r = (-0.48 * stride, 0.0, 0.0)
            shin_r = (max(0.0, 0.55 * stride), 0.0, 0.0)
            uarm_l = (-0.34 * stride, 0.0, -0.10)
            uarm_r = (0.34 * stride, 0.0, 0.10)
        elif anim == "running":
            stride = math.sin(sec * 9.5)
            hips_loc = (0.0, -0.75 + 1.50 * t, 0.05 * abs(stride))
            spine_rot = (0.18, 0.0, -0.09 * stride)
            thigh_l = (0.85 * stride, 0.0, 0.0)
            shin_l = (max(0.0, -1.05 * stride), 0.0, 0.0)
            thigh_r = (-0.85 * stride, 0.0, 0.0)
            shin_r = (max(0.0, 1.05 * stride), 0.0, 0.0)
            uarm_l = (-0.70 * stride, 0.0, -0.14)
            farm_l = (-1.15, 0.0, 0.0)
            uarm_r = (0.70 * stride, 0.0, 0.14)
            farm_r = (-1.15, 0.0, 0.0)
        elif anim == "talking":
            jaw = 0.25 + 0.45 * abs(math.sin(sec * speech_rate * math.pi))
            head_rot = (0.05 * math.sin(sec * 2.1), 0.04 * math.sin(sec * 1.3), 0.08 * math.sin(sec * 1.1))
            uarm_r = (-0.38 - 0.16 * math.sin(sec * 2.6), 0.0, 0.18)
            farm_r = (-0.78 - 0.18 * math.cos(sec * 2.6), 0.0, 0.0)
            uarm_l = (-0.22 - 0.10 * math.cos(sec * 2.0), 0.0, -0.14)
            farm_l = (-0.52, 0.0, 0.0)
        elif anim == "explaining":
            jaw = 0.22 + 0.40 * abs(math.sin(sec * speech_rate * math.pi))
            chest_rot = (0.05, 0.0, 0.06 * math.sin(sec * 1.5))
            head_rot = (0.04 * math.sin(sec * 2.2), 0.05 * math.sin(sec * 1.2), -0.10 * math.sin(sec * 1.0))
            uarm_l = (-0.42 - 0.14 * math.sin(sec * 2.4), 0.0, -0.22)
            farm_l = (-0.82 + 0.15 * math.sin(sec * 2.4), 0.0, 0.0)
            uarm_r = (-0.45 - 0.16 * math.cos(sec * 2.4), 0.0, 0.24)
            farm_r = (-0.86 + 0.18 * math.cos(sec * 2.4), 0.0, 0.0)
        elif anim == "pointing":
            reach = min(1.0, t * 3.0)
            jaw = 0.20 + 0.35 * abs(math.sin(sec * speech_rate * math.pi))
            chest_rot = (0.04 * reach, 0.0, -0.18 * reach)
            head_rot = (0.04 * reach, 0.0, -0.22 * reach)
            uarm_r = (-0.95 * reach, 0.0, 0.42 * reach)
            farm_r = (-0.20 * reach, 0.0, 0.0)
            uarm_l = (-0.20, 0.0, -0.12)
            farm_l = (-0.45, 0.0, 0.0)
        elif anim == "looking_surprised":
            recoil = math.sin(min(1.0, t * 2.5) * math.pi * 0.5)
            hips_loc = (0.0, 0.10 * recoil, 0.0)
            spine_rot = (-0.10 * recoil, 0.0, 0.0)
            head_rot = (-0.08 * recoil, 0.0, 0.0)
            uarm_l = (-0.52 * recoil, 0.0, -0.28 * recoil)
            farm_l = (-0.95 * recoil, 0.0, 0.0)
            uarm_r = (-0.52 * recoil, 0.0, 0.28 * recoil)
            farm_r = (-0.95 * recoil, 0.0, 0.0)
            jaw = 0.65 * recoil
        elif anim == "looking_confused":
            head_rot = (0.06, 0.18 * math.sin(phase), 0.12 * math.cos(phase))
            uarm_r = (-0.75, 0.0, 0.20)
            farm_r = (-1.35, 0.0, 0.0)
            uarm_l = (-0.15, 0.0, -0.12)
        elif anim == "object_interaction":
            reach = math.sin(t * math.pi)
            spine_rot = (0.14 * reach, 0.0, -0.15 * reach)
            head_rot = (0.14 * reach, 0.0, -0.18 * reach)
            uarm_r = (-0.88 * reach, 0.0, 0.35 * reach)
            farm_r = (-0.40 * reach, 0.0, 0.0)
        elif anim == "falling":
            drop = t * t
            hips_loc = (0.0, 0.0, -0.72 * drop)
            spine_rot = (-0.75 * drop, 0.0, 0.0)
            uarm_l = (-1.25 * min(1.0, t * 1.8), 0.0, -0.4)
            uarm_r = (-1.20 * min(1.0, t * 1.8), 0.0, 0.4)
        elif anim == "facial_reactions":
            jaw = 0.35 * abs(math.sin(sec * 3.0))
            head_rot = (0.08 * math.sin(sec * 2.0), 0.08 * math.cos(sec * 1.5), 0.10 * math.sin(sec * 1.2))

        _set_bone_loc(arm_obj, "Hips", hips_loc, frame)
        _set_bone_rot(arm_obj, "Spine", spine_rot, frame)
        _set_bone_rot(arm_obj, "Chest", chest_rot, frame)
        _set_bone_rot(arm_obj, "Head", head_rot, frame)
        _set_bone_rot(arm_obj, "UpperArm_L", uarm_l, frame)
        _set_bone_rot(arm_obj, "Forearm_L", farm_l, frame)
        _set_bone_rot(arm_obj, "UpperArm_R", uarm_r, frame)
        _set_bone_rot(arm_obj, "Forearm_R", farm_r, frame)
        _set_bone_rot(arm_obj, "Thigh_L", thigh_l, frame)
        _set_bone_rot(arm_obj, "Shin_L", shin_l, frame)
        _set_bone_rot(arm_obj, "Thigh_R", thigh_r, frame)
        _set_bone_rot(arm_obj, "Shin_R", shin_r, frame)

        set_facial_expression(
            character_parts,
            expression=expression,
            frame=frame,
            jaw_open=jaw,
            blink_amount=blink,
        )

    return {
        "animation": anim,
        "expression": expression,
        "frame_start": frame_start,
        "frame_end": frame_end,
        "keyframe_count": len(frames),
    }


def apply_script_synchronized_animations(
    character_parts: Dict[str, Any],
    beats: List[Dict[str, Any]],
    fps: int = 30,
) -> List[Dict[str, Any]]:
    """Apply a sequence of narration-synchronized skeletal/facial animation beats."""
    summaries = []
    for beat in beats:
        summaries.append(
            apply_skeletal_animation_segment(
                character_parts=character_parts,
                animation_name=beat.get("animation", "explaining"),
                expression=beat.get("expression", "curious"),
                frame_start=int(beat["frame_start"]),
                frame_end=int(beat["frame_end"]),
                fps=fps,
                narration_text=beat.get("narration", ""),
            )
        )
    return summaries
