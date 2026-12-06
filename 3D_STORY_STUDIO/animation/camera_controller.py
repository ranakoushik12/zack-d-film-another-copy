"""9:16 vertical camera setup and animated camera presets for Blender."""

from __future__ import annotations

from typing import Any, Dict, List

from animation.animation_presets import evaluate_camera_transform


def setup_vertical_camera(
    bpy: Any,
    scene_spec: Dict[str, Any],
    lens_mm: float = 38.0,
) -> Any:
    """Create and animate a 9:16 camera tracking Kip Lumen and hero props."""
    cam_data = bpy.data.cameras.new(name="StoryCam")
    cam_data.lens = lens_mm
    cam_data.sensor_fit = "VERTICAL"

    cam_obj = bpy.data.objects.new("StoryCam", cam_data)
    bpy.context.scene.collection.objects.link(cam_obj)
    bpy.context.scene.camera = cam_obj

    target_empty = bpy.data.objects.new("CameraTarget", None)
    char_pos = scene_spec.get("character_position", [0.0, 0.0, 0.0])
    base_target = [float(char_pos[0]) + 0.15, float(char_pos[1]), 1.32]
    target_empty.location = tuple(base_target)
    bpy.context.scene.collection.objects.link(target_empty)

    constraint = cam_obj.constraints.new(type="TRACK_TO")
    constraint.target = target_empty
    constraint.track_axis = "TRACK_NEGATIVE_Z"
    constraint.up_axis = "UP_Y"

    base_pos: List[float] = list(scene_spec.get("camera_position", [0.0, -4.0, 1.5]))
    preset = scene_spec.get("camera_preset", "camera_zoom")
    frame_start = int(scene_spec.get("frame_start", 1))
    frame_end = int(scene_spec.get("frame_end", 90))
    span = max(1, frame_end - frame_start)

    for i in range(9):
        t = i / 8.0
        frame = int(round(frame_start + t * span))
        tr = evaluate_camera_transform(preset, base_pos, base_target, t)
        cam_obj.location = tuple(tr["position"])
        cam_obj.keyframe_insert(data_path="location", frame=frame)
        target_empty.location = tuple(tr["target"])
        target_empty.keyframe_insert(data_path="location", frame=frame)

    return cam_obj
