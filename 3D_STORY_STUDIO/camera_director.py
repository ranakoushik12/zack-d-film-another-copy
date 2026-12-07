"""Multi-angle 9:16 camera director with tracking, push-ins, close-ups, and Depth of Field."""

from __future__ import annotations

import math
from typing import Any, Dict, List, Optional


def setup_camera_director(
    bpy: Any,
    shots: List[Dict[str, Any]],
    focus_target_loc: tuple[float, float, float] = (0.12, 0.0, 1.48),
    use_dof: bool = True,
    aperture_fstop: float = 2.8,
) -> Dict[str, Any]:
    """Create a 9:16 vertical camera with target tracking, Depth of Field, and multi-shot framing."""
    scene = bpy.context.scene
    cam_data = bpy.data.cameras.new(name="DirectorCam")
    cam_data.lens = 42.0
    cam_data.sensor_fit = "VERTICAL"
    cam_data.clip_start = 0.1
    cam_data.clip_end = 200.0

    target_empty = bpy.data.objects.new("CamFocusTarget", None)
    target_empty.location = focus_target_loc
    scene.collection.objects.link(target_empty)

    if use_dof and hasattr(cam_data, "dof"):
        cam_data.dof.use_dof = True
        cam_data.dof.focus_object = target_empty
        cam_data.dof.aperture_fstop = aperture_fstop

    cam_obj = bpy.data.objects.new("DirectorCam", cam_data)
    scene.collection.objects.link(cam_obj)
    scene.camera = cam_obj

    constraint = cam_obj.constraints.new(type="TRACK_TO")
    constraint.target = target_empty
    constraint.track_axis = "TRACK_NEGATIVE_Z"
    constraint.up_axis = "UP_Y"

    for shot in shots:
        shot_type = shot.get("shot_type", "medium_push_in")
        f_start = int(shot["frame_start"])
        f_end = int(shot["frame_end"])
        span = max(1, f_end - f_start)

        # Default start/end camera & target tuples per cinematic shot archetype
        if shot_type == "wide_establishing":
            c_start, c_end = (-0.55, -4.60, 1.55), (-0.15, -4.15, 1.52)
            t_start, t_end = (0.18, 0.10, 1.26), (0.12, 0.05, 1.32)
            lens = 35.0
        elif shot_type == "closeup_reaction":
            fx = float(focus_target_loc[0])
            c_start, c_end = (fx - 0.14, -1.78, 1.62), (fx + 0.05, -1.55, 1.60)
            t_start, t_end = (fx, 0.0, 1.56), (fx, 0.0, 1.58)
            lens = 55.0
        elif shot_type == "object_focus":
            c_start, c_end = (0.25, -2.30, 1.48), (0.48, -1.95, 1.38)
            t_start, t_end = (0.58, 0.18, 1.24), (0.52, 0.16, 1.26)
            lens = 50.0
        elif shot_type == "camera_orbit":
            c_start, c_end = (-1.15, -3.45, 1.58), (0.95, -3.35, 1.55)
            t_start, t_end = (0.15, 0.05, 1.36), (0.15, 0.05, 1.36)
            lens = 42.0
        elif shot_type == "camera_tracking":
            c_start, c_end = (-0.85, -3.75, 1.52), (0.55, -3.75, 1.52)
            t_start, t_end = (-0.25, 0.0, 1.35), (0.35, 0.0, 1.35)
            lens = 40.0
        else:  # medium_push_in
            c_start, c_end = (0.35, -3.45, 1.56), (0.12, -2.75, 1.52)
            t_start, t_end = (0.10, 0.02, 1.40), (0.05, 0.0, 1.46)
            lens = 45.0

        # Sample smooth cut/motion keyframes
        sample_ts = [0.0, 0.5, 1.0]
        for st in sample_ts:
            f = int(round(f_start + st * span))
            ease = 1.0 - (1.0 - st) ** 2
            cam_obj.location = tuple(c_start[i] + (c_end[i] - c_start[i]) * ease for i in range(3))
            cam_obj.keyframe_insert(data_path="location", frame=f)

            target_empty.location = tuple(t_start[i] + (t_end[i] - t_start[i]) * ease for i in range(3))
            target_empty.keyframe_insert(data_path="location", frame=f)

            cam_data.lens = lens
            if hasattr(cam_data, "keyframe_insert"):
                cam_data.keyframe_insert(data_path="lens", frame=f)

        # Ensure instant clean shot cut at boundary (prevents slow whip between separate shot angles)
        if f_end > f_start + 1:
            cam_obj.location = c_end
            cam_obj.keyframe_insert(data_path="location", frame=f_end)

    return {
        "camera": cam_obj,
        "target": target_empty,
        "shot_count": len(shots),
    }
