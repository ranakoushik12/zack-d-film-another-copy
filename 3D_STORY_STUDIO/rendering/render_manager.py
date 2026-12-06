"""End-to-end rendering orchestration with missing-asset checks and retry logic."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from characters.character_consistency import check_character_consistency
from rendering.blender_renderer import render_single_scene, resolve_backend
from rendering.render_queue import RenderQueue
from scripts.scene_breakdown import build_scene_breakdown, save_scene_breakdown
from studio_core.approval import require_user_approval
from studio_core.config_loader import get_studio_root, load_render_config


def detect_missing_assets(
    storyboard: Dict[str, Any],
    root: Optional[Path] = None,
) -> List[str]:
    """Check that all referenced characters and props exist in the studio asset registry."""
    studio_root = root or get_studio_root()
    manifest_path = studio_root / "assets" / "models" / "asset_manifest.json"
    env_path = studio_root / "assets" / "environments" / "environments_catalog.json"

    known_props = set(json.loads(manifest_path.read_text(encoding="utf-8")).get("procedural_props", []))
    known_envs = set(json.loads(env_path.read_text(encoding="utf-8")).get("environments", {}).keys())
    known_chars = {"kip_lumen", "dr_mira_solis", "pip_bot"}

    missing: List[str] = []
    for sc in storyboard.get("scenes", []):
        env = sc.get("environment", "")
        if env not in known_envs:
            missing.append(f"Scene {sc.get('scene_number')}: missing environment '{env}'")
        for ch in sc.get("characters", []):
            if ch not in known_chars:
                missing.append(f"Scene {sc.get('scene_number')}: missing character '{ch}'")
        for prop in sc.get("props", []):
            if prop not in known_props:
                missing.append(f"Scene {sc.get('scene_number')}: missing prop '{prop}'")
    return missing


def render_project(
    project_dir: Path,
    backend: str = "auto",
    quality: str = "draft",
    approved: bool = False,
    root: Optional[Path] = None,
) -> Dict[str, Any]:
    """Render all scenes for a project workspace with retries and honest reporting."""
    studio_root = root or get_studio_root()
    render_cfg = load_render_config(studio_root)
    resolved_backend = resolve_backend(backend, render_cfg)

    if resolved_backend == "software_3d" and quality == "production":
        raise ValueError(
            "software_3d is a lightweight preview backend only and cannot be used for final production renders. "
            "Use --backend blender (locally or via kaggle_renderer.ipynb)."
        )

    if quality == "production" or resolved_backend == "external_gpu":
        require_user_approval(
            f"Run '{quality}' render on backend '{resolved_backend}' for project {project_dir.name}",
            approved_flag=approved,
        )

    sb_path = project_dir / "storyboard.json"
    if not sb_path.exists():
        raise FileNotFoundError(f"Storyboard not found in project: {sb_path}")
    storyboard = json.loads(sb_path.read_text(encoding="utf-8"))

    # Pre-render asset & character consistency validation
    missing_assets = detect_missing_assets(storyboard, studio_root)
    char_report = check_character_consistency(storyboard=storyboard, root=studio_root)
    if not char_report["passed"]:
        raise ValueError(f"Character consistency errors: {char_report['errors']}")

    breakdown = build_scene_breakdown(storyboard)
    scenes_dir = project_dir / "scenes"
    renders_dir = project_dir / "renders"
    scenes_dir.mkdir(parents=True, exist_ok=True)
    renders_dir.mkdir(parents=True, exist_ok=True)
    save_scene_breakdown(breakdown, output_dir=scenes_dir, root=studio_root)

    max_retries = int(render_cfg.get("render_device", {}).get("max_retries", 2))
    queue = RenderQueue(project_dir / "render_queue.json")
    scenes = breakdown.get("scenes", [])
    queue.initialize_from_scenes(scenes, max_retries=max_retries)

    results: List[Dict[str, Any]] = []
    all_succeeded = True
    for sc in scenes:
        sc_num = int(sc["scene_number"])
        script_file = scenes_dir / f"scene_{sc_num:02d}_blender.py"
        video_file = renders_dir / f"scene_{sc_num:02d}.mp4"

        attempt = 0
        last_res: Dict[str, Any] = {}
        while attempt <= max_retries:
            attempt += 1
            queue.update_item(sc_num, "running", attempt, backend_used=resolved_backend)
            last_res = render_single_scene(
                scene_spec=sc,
                scene_script_path=script_file,
                output_video_path=video_file,
                backend=resolved_backend,
                quality=quality,
                root=studio_root,
            )
            if last_res.get("success") and video_file.exists() and video_file.stat().st_size > 0:
                queue.update_item(
                    sc_num,
                    "completed",
                    attempt,
                    output_path=str(video_file),
                    backend_used=last_res.get("backend", resolved_backend),
                )
                break
            queue.update_item(
                sc_num,
                "failed" if attempt > max_retries else "retrying",
                attempt,
                output_path=str(video_file),
                backend_used=last_res.get("backend", resolved_backend),
                error=last_res.get("error", "Unknown render failure"),
            )

        if not last_res.get("success"):
            all_succeeded = False
        results.append(last_res)

    manifest = {
        "project_name": project_dir.name,
        "backend_requested": backend,
        "backend_used": resolved_backend,
        "quality": quality,
        "missing_assets": missing_assets,
        "all_scenes_rendered": all_succeeded and len(missing_assets) == 0,
        "scene_results": results,
    }
    (project_dir / "render_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest
