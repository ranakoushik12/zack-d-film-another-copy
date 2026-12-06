"""Converts an approved script into a complete 9:16 vertical storyboard."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from scripts.trend_research import find_matching_topic
from studio_core.config_loader import get_studio_root
from studio_core.models import StoryboardScene

BEAT_VISUAL_MAP = {
    "HOOK": {
        "expression": "surprised",
        "movement": "looking_surprised",
        "camera_pos": [0.0, -3.1, 1.48],
        "lighting": "dramatic_rim",
    },
    "CONTEXT": {
        "expression": "curious",
        "movement": "explaining",
        "camera_pos": [0.45, -4.4, 1.55],
        "lighting": "studio_three_point",
    },
    "ESCALATION": {
        "expression": "focused",
        "movement": "pointing",
        "camera_pos": [-0.65, -3.7, 1.62],
        "lighting": "high_contrast_lab",
    },
    "PAYOFF": {
        "expression": "smiling",
        "movement": "talking",
        "camera_pos": [0.0, -4.2, 1.52],
        "lighting": "warm_reveal",
    },
}


def generate_storyboard(
    script_data: Dict[str, Any],
    root: Optional[Path] = None,
) -> Dict[str, Any]:
    """Generate a 9:16 storyboard with all required scene attributes."""
    studio_root = root or get_studio_root()
    title = script_data.get("title", "")
    topic = find_matching_topic(title, studio_root)
    default_env = topic.get("environment", "science_lab") if topic else "science_lab"
    topic_props = topic.get("props", ["demo_pedestal", "energy_orb"]) if topic else ["demo_pedestal", "energy_orb"]

    scenes_out: List[Dict[str, Any]] = []
    for idx, sc in enumerate(script_data.get("scenes", [])):
        beat = sc.get("beat", "CONTEXT")
        defaults = BEAT_VISUAL_MAP.get(beat, BEAT_VISUAL_MAP["CONTEXT"])
        if idx == 3 and beat == "ESCALATION":
            defaults = {
                "expression": "concerned",
                "movement": "looking_confused",
                "camera_pos": [0.55, -3.3, 1.58],
                "lighting": "dramatic_amber",
            }
        char_x = -0.35 if beat in ("CONTEXT", "ESCALATION") else 0.0
        scene_props = [topic_props[idx % len(topic_props)], "kip_magnifier"]
        sb_scene = StoryboardScene(
            scene_number=int(sc["scene_number"]),
            beat=beat,
            duration=float(sc["duration_sec"]),
            narration=sc["narration"],
            on_screen_text=sc.get("on_screen_text", ""),
            environment=default_env,
            characters=["kip_lumen", "pip_bot"] if beat == "ESCALATION" else ["kip_lumen"],
            character_position=[char_x, 0.0, 0.0],
            character_expression=defaults["expression"],
            character_movement=sc.get("character_action", defaults["movement"]),
            camera_position=list(defaults["camera_pos"]),
            camera_movement=sc.get("camera_direction", "camera_zoom"),
            lighting=defaults["lighting"],
            props=scene_props,
            background_elements=[
                f"{default_env}_backdrop",
                "volumetric_depth_haze",
                "floating_scale_grid",
            ],
            sound_effects=list(sc.get("sound_effects", ["soft_pop"])),
            transition=sc.get("transition", "snap_cut"),
        )
        scenes_out.append(sb_scene.to_dict())

    return {
        "idea_id": script_data.get("idea_id", "story"),
        "title": title,
        "composition": {
            "aspect_ratio": "9:16",
            "width": 1080,
            "height": 1920,
            "fps": 30,
        },
        "total_duration_sec": round(sum(s["duration"] for s in scenes_out), 2),
        "scene_count": len(scenes_out),
        "scenes": scenes_out,
    }


def save_storyboard(
    storyboard: Dict[str, Any],
    output_path: Optional[Path] = None,
    root: Optional[Path] = None,
) -> Path:
    studio_root = root or get_studio_root()
    sb_dir = studio_root / "output" / "storyboards"
    sb_dir.mkdir(parents=True, exist_ok=True)
    target = output_path or (sb_dir / f"{storyboard.get('idea_id', 'story')}_storyboard.json")
    target.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(storyboard, indent=2)
    target.write_text(text, encoding="utf-8")
    (sb_dir / "latest.json").write_text(text, encoding="utf-8")
    return target
