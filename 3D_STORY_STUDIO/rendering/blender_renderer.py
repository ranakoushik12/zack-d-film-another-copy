"""Render backends: local Blender, GitHub Actions CPU, external GPU adapter, software_3d preview."""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path
from typing import Any, Dict, Optional

from animation.blender_scene_generator import generate_blender_script_file
from animation.software_preview_renderer import render_scene_software_3d
from studio_core.adapters import AdapterNotConfiguredError, ExternalGPURenderAdapter
from studio_core.config_loader import get_studio_root, load_render_config


def find_blender_binary(render_cfg: Optional[Dict[str, Any]] = None) -> Optional[str]:
    """Detect installed Blender executable from env, render.yml, or PATH."""
    candidates = [
        os.environ.get("BLENDER_PATH", "").strip(),
        (render_cfg or {}).get("blender", {}).get("binary_path", "").strip(),
        shutil.which("blender") or "",
    ]
    for cand in candidates:
        if cand and Path(cand).exists():
            return str(Path(cand))
    return None


def resolve_backend(requested: str, render_cfg: Dict[str, Any]) -> str:
    """Resolve backend: Blender is always the default production backend; software_3d is preview-only."""
    req = (requested or "auto").strip().lower()
    if req in ("auto", "blender"):
        prod = render_cfg.get("render_device", {}).get("production_backend", "blender").lower()
        if prod == "blender":
            return "github_actions_cpu" if os.environ.get("GITHUB_ACTIONS") == "true" else "blender_local"
        return prod
    return req


def render_single_scene(
    scene_spec: Dict[str, Any],
    scene_script_path: Path,
    output_video_path: Path,
    backend: str = "auto",
    quality: str = "draft",
    root: Optional[Path] = None,
) -> Dict[str, Any]:
    """Generate Blender scene script and render using the selected backend."""
    studio_root = root or get_studio_root()
    render_cfg = load_render_config(studio_root)
    preset_cfg = render_cfg.get("quality_presets", {}).get(quality, render_cfg["quality_presets"]["draft"])
    effective_backend = resolve_backend(backend, render_cfg)

    engine = render_cfg.get("blender", {}).get("default_engine", "BLENDER_EEVEE_NEXT")
    if effective_backend == "github_actions_cpu":
        engine = "CYCLES"

    # Always generate valid Blender Python scene script so project is reproducible in Blender/CI
    generate_blender_script_file(
        scene_spec=scene_spec,
        script_out_path=scene_script_path,
        render_out_path=output_video_path,
        engine=engine,
        samples=int(preset_cfg.get("samples", 16)),
        resolution_scale=int(preset_cfg.get("resolution_scale", 50)),
        root=studio_root,
    )

    if effective_backend in ("blender_local", "github_actions_cpu"):
        blender_bin = find_blender_binary(render_cfg)
        if not blender_bin:
            return {
                "success": False,
                "backend": effective_backend,
                "is_blender_render": False,
                "scene_number": scene_spec["scene_number"],
                "output_path": str(output_video_path),
                "error": (
                    f"Backend '{effective_backend}' requested, but Blender executable was not found. "
                    "Install Blender and set BLENDER_PATH, or run with --backend software_3d for local preview."
                ),
            }
        threads = str(render_cfg.get("render_device", {}).get("cpu_threads", 4))
        cmd = [blender_bin, "--background", "--threads", threads, "--python", str(scene_script_path)]
        proc = subprocess.run(cmd, capture_output=True, text=True)
        if proc.returncode != 0 or not output_video_path.exists() or output_video_path.stat().st_size == 0:
            return {
                "success": False,
                "backend": effective_backend,
                "is_blender_render": True,
                "scene_number": scene_spec["scene_number"],
                "output_path": str(output_video_path),
                "error": f"Blender exited with code {proc.returncode}: {proc.stderr[-500:] or proc.stdout[-500:]}",
            }
        return {
            "success": True,
            "backend": effective_backend,
            "is_blender_render": True,
            "scene_number": scene_spec["scene_number"],
            "output_path": str(output_video_path),
            "script_path": str(scene_script_path),
        }

    if effective_backend == "external_gpu":
        adapter = ExternalGPURenderAdapter()
        try:
            return adapter.submit_render_job(str(scene_script_path), {"quality": quality, "preset": preset_cfg})
        except (AdapterNotConfiguredError, NotImplementedError) as exc:
            return {
                "success": False,
                "backend": "external_gpu",
                "is_blender_render": False,
                "scene_number": scene_spec["scene_number"],
                "output_path": str(output_video_path),
                "error": str(exc),
            }

    if effective_backend == "software_3d":
        sw_w = int(preset_cfg.get("software_3d_width", 540))
        sw_h = int(preset_cfg.get("software_3d_height", 960))
        sw_fps = int(preset_cfg.get("fps", 24))
        result = render_scene_software_3d(
            scene_spec=scene_spec,
            output_video_path=output_video_path,
            width=sw_w,
            height=sw_h,
            fps=sw_fps,
            root=studio_root,
        )
        result["script_path"] = str(scene_script_path)
        return result

    return {
        "success": False,
        "backend": effective_backend,
        "is_blender_render": False,
        "scene_number": scene_spec["scene_number"],
        "output_path": str(output_video_path),
        "error": f"Unknown rendering backend: '{effective_backend}'.",
    }
