"""Character placement and animation controller enforcing character bible rules."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Optional

from animation.animation_presets import apply_blender_character_keyframes
from characters.character_consistency import check_character_consistency, load_canonical_character
from characters.main_character.kip_lumen_blender import build_kip_lumen_in_blender


def place_and_animate_character(
    bpy: Any,
    scene_spec: Dict[str, Any],
    root: Optional[Path] = None,
) -> Dict[str, Any]:
    """Load canonical Kip Lumen spec, verify consistency, build rig, and keyframe animation."""
    spec = load_canonical_character("kip_lumen", root)
    report = check_character_consistency(spec, root=root)
    if not report["passed"]:
        raise ValueError(f"Character consistency check failed: {report['errors']}")

    loc = tuple(float(v) for v in scene_spec.get("character_position", [0.0, 0.0, 0.0]))
    rig_parts = build_kip_lumen_in_blender(bpy, spec, location=loc)
    apply_blender_character_keyframes(
        rig_parts=rig_parts,
        preset=scene_spec.get("character_preset", "explaining"),
        frame_start=int(scene_spec.get("frame_start", 1)),
        frame_end=int(scene_spec.get("frame_end", 90)),
    )
    return rig_parts
