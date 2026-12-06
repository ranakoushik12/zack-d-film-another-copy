"""Reusable character and camera animation presets for Blender and preview rendering."""

from __future__ import annotations

import math
from typing import Any, Dict, List

CHARACTER_PRESETS = {
    "talking",
    "walking",
    "running",
    "pointing",
    "looking_surprised",
    "looking_confused",
    "explaining",
    "falling",
    "object_interaction",
}

CAMERA_PRESETS = {
    "camera_zoom",
    "camera_orbit",
    "camera_tracking",
}

ALL_PRESETS = CHARACTER_PRESETS | CAMERA_PRESETS


def evaluate_character_pose(preset: str, t: float) -> Dict[str, Any]:
    """Return deterministic 3D joint offsets/rotations (radians/meters) at normalized time t in [0, 1]."""
    t = max(0.0, min(1.0, float(t)))
    phase = t * 2.0 * math.pi
    pose = {
        "root_offset": [0.0, 0.0, 0.0],
        "torso_tilt_x": 0.0,
        "head_yaw": 0.0,
        "head_pitch": 0.0,
        "head_roll": 0.0,
        "arm_l_pitch": 0.0,
        "arm_r_pitch": 0.0,
        "leg_l_pitch": 0.0,
        "leg_r_pitch": 0.0,
        "jaw_open": 0.0,
    }

    if preset == "talking":
        pose["jaw_open"] = 0.2 + 0.25 * abs(math.sin(phase * 3.0))
        pose["head_pitch"] = 0.06 * math.sin(phase * 1.5)
        pose["arm_r_pitch"] = 0.35 + 0.18 * math.sin(phase * 2.0)
        pose["arm_l_pitch"] = 0.18 * math.cos(phase * 1.5)
    elif preset == "walking":
        pose["root_offset"][1] = -0.35 + 0.70 * t
        pose["root_offset"][2] = 0.03 * abs(math.sin(phase * 2.0))
        pose["leg_l_pitch"] = 0.55 * math.sin(phase * 2.0)
        pose["leg_r_pitch"] = -0.55 * math.sin(phase * 2.0)
        pose["arm_l_pitch"] = -0.40 * math.sin(phase * 2.0)
        pose["arm_r_pitch"] = 0.40 * math.sin(phase * 2.0)
    elif preset == "running":
        pose["root_offset"][1] = -0.60 + 1.20 * t
        pose["root_offset"][2] = 0.06 * abs(math.sin(phase * 3.5))
        pose["torso_tilt_x"] = 0.18
        pose["leg_l_pitch"] = 0.90 * math.sin(phase * 3.5)
        pose["leg_r_pitch"] = -0.90 * math.sin(phase * 3.5)
        pose["arm_l_pitch"] = -0.75 * math.sin(phase * 3.5)
        pose["arm_r_pitch"] = 0.75 * math.sin(phase * 3.5)
    elif preset == "pointing":
        pose["arm_r_pitch"] = 1.15 * min(1.0, t * 2.5)
        pose["head_yaw"] = -0.20 * min(1.0, t * 2.0)
        pose["jaw_open"] = 0.18 * abs(math.sin(phase * 2.5))
    elif preset == "looking_surprised":
        recoil = math.sin(min(1.0, t * 2.0) * math.pi * 0.5)
        pose["root_offset"][1] = 0.12 * recoil
        pose["torso_tilt_x"] = -0.10 * recoil
        pose["arm_l_pitch"] = 0.65 * recoil
        pose["arm_r_pitch"] = 0.65 * recoil
        pose["jaw_open"] = 0.55 * recoil
    elif preset == "looking_confused":
        pose["head_roll"] = 0.22 * math.sin(phase * 0.75)
        pose["arm_r_pitch"] = 0.85
        pose["head_yaw"] = 0.18 * math.sin(phase)
    elif preset == "explaining":
        pose["arm_l_pitch"] = 0.45 + 0.22 * math.sin(phase * 2.0)
        pose["arm_r_pitch"] = 0.45 + 0.22 * math.cos(phase * 2.0)
        pose["head_yaw"] = 0.14 * math.sin(phase)
        pose["jaw_open"] = 0.22 * abs(math.sin(phase * 3.0))
    elif preset == "falling":
        drop = t * t
        pose["root_offset"][2] = -0.75 * drop
        pose["torso_tilt_x"] = -0.85 * drop
        pose["arm_l_pitch"] = 1.35 * min(1.0, t * 1.5)
        pose["arm_r_pitch"] = 1.25 * min(1.0, t * 1.5)
    elif preset == "object_interaction":
        reach = math.sin(t * math.pi)
        pose["arm_r_pitch"] = 0.95 * reach
        pose["torso_tilt_x"] = 0.12 * reach
        pose["head_pitch"] = 0.15 * reach
    return pose


def evaluate_camera_transform(
    preset: str,
    base_pos: List[float],
    target_pos: List[float],
    t: float,
) -> Dict[str, List[float]]:
    """Evaluate 3D camera position and look-at target at normalized time t in [0, 1]."""
    t = max(0.0, min(1.0, float(t)))
    bx, by, bz = float(base_pos[0]), float(base_pos[1]), float(base_pos[2])
    tx, ty, tz = float(target_pos[0]), float(target_pos[1]), float(target_pos[2])

    if preset == "camera_zoom":
        ease = 1.0 - (1.0 - t) ** 2
        pos = [
            bx + (tx - bx) * 0.25 * ease,
            by + 0.85 * ease,
            bz + (tz - bz) * 0.12 * ease,
        ]
        return {"position": pos, "target": [tx, ty, tz]}
    if preset == "camera_orbit":
        angle = (t - 0.5) * 0.48
        dx = bx - tx
        dy = by - ty
        rx = dx * math.cos(angle) - dy * math.sin(angle)
        ry = dx * math.sin(angle) + dy * math.cos(angle)
        return {"position": [tx + rx, ty + ry, bz + 0.12 * math.sin(t * math.pi)], "target": [tx, ty, tz]}
    if preset == "camera_tracking":
        pan = (t - 0.5) * 0.65
        return {"position": [bx + pan, by, bz], "target": [tx + pan * 0.6, ty, tz]}
    return {"position": [bx, by, bz], "target": [tx, ty, tz]}


def apply_blender_character_keyframes(
    rig_parts: Dict[str, Any],
    preset: str,
    frame_start: int,
    frame_end: int,
    samples: int = 9,
) -> None:
    """Write keyframes onto Blender rig objects for the specified preset."""
    root = rig_parts["root"]
    head = rig_parts["head"]
    torso = rig_parts["torso"]
    arm_l = rig_parts["arm_l"]
    arm_r = rig_parts["arm_r"]

    base_loc = tuple(root.location)
    span = max(1, frame_end - frame_start)
    for i in range(samples):
        t = i / max(1, samples - 1)
        frame = int(round(frame_start + t * span))
        pose = evaluate_character_pose(preset, t)

        root.location = (
            base_loc[0] + pose["root_offset"][0],
            base_loc[1] + pose["root_offset"][1],
            base_loc[2] + pose["root_offset"][2],
        )
        root.keyframe_insert(data_path="location", frame=frame)

        torso.rotation_euler = (pose["torso_tilt_x"], 0.0, 0.0)
        torso.keyframe_insert(data_path="rotation_euler", frame=frame)

        head.rotation_euler = (pose["head_pitch"], pose["head_roll"], pose["head_yaw"])
        head.keyframe_insert(data_path="rotation_euler", frame=frame)

        arm_l.rotation_euler = (pose["arm_l_pitch"], 0.0, 0.0)
        arm_l.keyframe_insert(data_path="rotation_euler", frame=frame)

        arm_r.rotation_euler = (pose["arm_r_pitch"], 0.0, 0.0)
        arm_r.keyframe_insert(data_path="rotation_euler", frame=frame)
