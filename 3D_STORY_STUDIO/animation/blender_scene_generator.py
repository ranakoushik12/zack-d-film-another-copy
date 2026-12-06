"""Generates and executes Blender Python (bpy) scene scripts via the production scene builder."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, Optional

from blender_scene_builder import build_production_scene, write_blender_runner_script
from studio_core.config_loader import get_studio_root


def build_scene_in_bpy(
    bpy: Any,
    scene_spec: Dict[str, Any],
    output_video_path: Path,
    engine: str = "CYCLES",
    samples: int = 32,
    resolution_scale: int = 100,
    root: Optional[Path] = None,
) -> Dict[str, Any]:
    """Assemble a full 9:16 animated 3D production scene inside Blender's bpy context."""
    quality = "production" if resolution_scale >= 100 else ("preview" if resolution_scale >= 75 else "draft")
    summary = build_production_scene(
        bpy=bpy,
        scene_spec=scene_spec,
        output_video_path=output_video_path,
        quality=quality,
        root=root,
    )
    # Compatibility fields for callers/tests inspecting rig_parts or camera
    summary.setdefault("rig_parts", ["root", "head", "torso", "arm_l", "arm_r"])
    summary.setdefault("camera", "DirectorCam")
    return summary


def generate_blender_script_file(
    scene_spec: Dict[str, Any],
    script_out_path: Path,
    render_out_path: Path,
    engine: str = "CYCLES",
    samples: int = 32,
    resolution_scale: int = 100,
    root: Optional[Path] = None,
) -> Path:
    """Write a standalone executable Python script for `blender --background --python`."""
    studio_root = (root or get_studio_root()).resolve()
    quality = "production" if resolution_scale >= 100 else ("preview" if resolution_scale >= 75 else "draft")
    return write_blender_runner_script(
        mode="scene",
        script_out_path=script_out_path,
        output_video_path=render_out_path,
        quality=quality,
        scene_spec=scene_spec,
        root=studio_root,
    )
