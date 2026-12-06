"""Scene breakdown engine converting storyboard scenes into 3D animation specs."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from studio_core.config_loader import get_studio_root


def build_scene_breakdown(
    storyboard: Dict[str, Any],
    fps: int = 30,
) -> Dict[str, Any]:
    """Produce frame-accurate 3D scene specifications from a storyboard."""
    comp = storyboard.get("composition", {})
    width = int(comp.get("width", 1080))
    height = int(comp.get("height", 1920))
    effective_fps = int(comp.get("fps", fps))

    scene_instructions: List[Dict[str, Any]] = []
    global_frame = 1

    for sc in storyboard.get("scenes", []):
        duration = float(sc["duration"])
        frame_count = max(12, int(round(duration * effective_fps)))
        frame_start = 1
        frame_end = frame_count

        props_layout = []
        for p_idx, prop_name in enumerate(sc.get("props", [])):
            props_layout.append(
                {
                    "name": prop_name,
                    "position": [0.48 + p_idx * 0.32, 0.25, 1.05],
                    "scale": [0.35, 0.35, 0.35],
                    "animated": True,
                }
            )

        instruction = {
            "scene_number": int(sc["scene_number"]),
            "beat": sc.get("beat", "CONTEXT"),
            "duration": duration,
            "fps": effective_fps,
            "resolution": [width, height],
            "frame_start": frame_start,
            "frame_end": frame_end,
            "global_frame_start": global_frame,
            "global_frame_end": global_frame + frame_count - 1,
            "narration": sc.get("narration", ""),
            "on_screen_text": sc.get("on_screen_text", ""),
            "environment": sc.get("environment", "science_lab"),
            "characters": list(sc.get("characters", ["kip_lumen"])),
            "character_id": "kip_lumen",
            "character_position": list(sc.get("character_position", [0.0, 0.0, 0.0])),
            "character_expression": sc.get("character_expression", "curious"),
            "character_preset": sc.get("character_movement", "explaining"),
            "camera_position": list(sc.get("camera_position", [0.0, -4.0, 1.5])),
            "camera_preset": sc.get("camera_movement", "camera_zoom"),
            "lighting_preset": sc.get("lighting", "studio_three_point"),
            "props": props_layout,
            "background_elements": list(sc.get("background_elements", [])),
            "sound_effects": list(sc.get("sound_effects", [])),
            "transition": sc.get("transition", "snap_cut"),
            "keyframes": {
                "character_action": sc.get("character_movement", "explaining"),
                "camera_action": sc.get("camera_movement", "camera_zoom"),
                "start_frame": frame_start,
                "mid_frame": max(2, frame_count // 2),
                "end_frame": frame_end,
            },
        }
        scene_instructions.append(instruction)
        global_frame += frame_count

    return {
        "idea_id": storyboard.get("idea_id", "story"),
        "title": storyboard.get("title", ""),
        "fps": effective_fps,
        "resolution": [width, height],
        "total_frames": global_frame - 1,
        "total_duration_sec": storyboard.get("total_duration_sec", 0.0),
        "scenes": scene_instructions,
    }


def save_scene_breakdown(
    breakdown: Dict[str, Any],
    output_dir: Optional[Path] = None,
    root: Optional[Path] = None,
) -> List[Path]:
    studio_root = root or get_studio_root()
    scenes_dir = output_dir or (studio_root / "output" / "scenes")
    scenes_dir.mkdir(parents=True, exist_ok=True)
    summary_path = scenes_dir / "scene_breakdown.json"
    summary_path.write_text(json.dumps(breakdown, indent=2), encoding="utf-8")

    saved_paths = [summary_path]
    for sc in breakdown.get("scenes", []):
        sc_path = scenes_dir / f"scene_{int(sc['scene_number']):02d}_spec.json"
        sc_path.write_text(json.dumps(sc, indent=2), encoding="utf-8")
        saved_paths.append(sc_path)
    return saved_paths
