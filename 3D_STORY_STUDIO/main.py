"""CLI entry point for 3D_STORY_STUDIO."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict

from characters.character_consistency import check_character_consistency
from editing.final_export import export_final_video
from rendering.blender_renderer import find_blender_binary
from rendering.render_manager import render_project
from scripts.idea_generator import generate_ideas, save_ideas_output
from scripts.metadata_generator import generate_metadata, save_metadata
from scripts.retention_analyzer import analyze_script_retention
from scripts.script_writer import generate_script, save_script
from scripts.storyboard_generator import generate_storyboard, save_storyboard
from studio_core.adapters import (
    ExternalAI3DAssetAdapter,
    ExternalGPURenderAdapter,
    ExternalLLMAdapter,
)
from studio_core.approval import ApprovalRequiredError
from studio_core.config_loader import get_studio_root, load_render_config
from studio_core.paths import create_project_workspace, ensure_studio_structure, resolve_project_path


def _cmd_ideas(args: argparse.Namespace) -> int:
    root = get_studio_root()
    payload = generate_ideas(
        count=args.count,
        category_filter=args.category,
        content_type_filter=args.content_type,
        root=root,
    )
    out = save_ideas_output(
        payload,
        output_path=Path(args.output) if args.output else None,
        root=root,
    )
    print(f"[IDEAS] Generated {payload['count']} ranked ideas across {len(payload['categories_covered'])} categories.")
    for item in payload["ideas"][:10]:
        print(
            f"  #{item['rank']:02d} [{item['score']['total_score']:.2f}/10] "
            f"({item['category']} | {item['content_type']}) {item['title']}"
        )
    if payload["count"] > 10:
        print(f"  ... ({payload['count'] - 10} more saved in {out})")
    print(f"[SAVED] {out}")
    return 0


def _cmd_script(args: argparse.Namespace) -> int:
    root = get_studio_root()
    script_obj = generate_script(args.idea, target_duration_sec=args.duration, root=root)
    saved_global = save_script(script_obj, root=root)
    retention = analyze_script_retention(script_obj.to_dict())

    proj_dirs = create_project_workspace(script_obj.title, root=root)
    proj_dir = proj_dirs["project"]
    (proj_dir / "script.json").write_text(json.dumps(script_obj.to_dict(), indent=2), encoding="utf-8")
    (proj_dir / "retention_analysis.json").write_text(json.dumps(retention, indent=2), encoding="utf-8")

    print(f"[SCRIPT] Title: {script_obj.title}")
    print(f"[SCRIPT] Type: {script_obj.content_type} | Est. Duration: {script_obj.estimated_duration_sec}s | Words: {script_obj.word_count}")
    print(f"[RETENTION] Score: {retention['retention_score']}/100 (Passed: {retention['passed']})")
    print(f"[SAVED] Script: {saved_global}")
    print(f"[PROJECT] Workspace initialized: {proj_dir}")
    return 0


def _cmd_analyze(args: argparse.Namespace) -> int:
    root = get_studio_root()
    sp = Path(args.script)
    if not sp.is_absolute():
        sp = (root / sp).resolve()
    data = json.loads(sp.read_text(encoding="utf-8"))
    report = analyze_script_retention(data)
    print(json.dumps(report, indent=2))
    return 0 if report["passed"] else 1


def _cmd_storyboard(args: argparse.Namespace) -> int:
    root = get_studio_root()
    sp = Path(args.script)
    if not sp.is_absolute():
        sp = (root / sp).resolve()
    if not sp.exists():
        raise FileNotFoundError(f"Script file not found: {sp}")
    script_data = json.loads(sp.read_text(encoding="utf-8"))

    storyboard = generate_storyboard(script_data, root=root)
    sb_global = save_storyboard(storyboard, root=root)

    if args.project:
        proj_dir = resolve_project_path(args.project, root=root)
    else:
        proj_dir = create_project_workspace(script_data.get("title", "story"), root=root)["project"]
        (proj_dir / "script.json").write_text(json.dumps(script_data, indent=2), encoding="utf-8")

    (proj_dir / "storyboard.json").write_text(json.dumps(storyboard, indent=2), encoding="utf-8")
    print(f"[STORYBOARD] Generated {storyboard['scene_count']} vertical 9:16 scenes ({storyboard['total_duration_sec']}s).")
    print(f"[SAVED] {sb_global}")
    print(f"[PROJECT] Updated: {proj_dir / 'storyboard.json'}")
    return 0


def _cmd_render(args: argparse.Namespace) -> int:
    root = get_studio_root()
    proj_dir = resolve_project_path(args.project, root=root)
    manifest = render_project(
        project_dir=proj_dir,
        backend=args.backend,
        quality=args.quality,
        approved=args.approve,
        root=root,
    )
    print(
        f"[RENDER] Project: {manifest['project_name']} | Backend: {manifest['backend_used']} | "
        f"All succeeded: {manifest['all_scenes_rendered']}"
    )
    if manifest["missing_assets"]:
        print(f"[WARN] Missing assets: {manifest['missing_assets']}")
    for res in manifest["scene_results"]:
        status = "OK" if res.get("success") else f"FAILED ({res.get('error', 'error')})"
        print(f"  Scene {res.get('scene_number')}: {status}")
    return 0 if manifest["all_scenes_rendered"] else 1


def _cmd_export(args: argparse.Namespace) -> int:
    root = get_studio_root()
    proj_dir = resolve_project_path(args.project, root=root)
    result = export_final_video(
        project_dir=proj_dir,
        tts_provider=args.tts,
        approved=args.approve,
        quality_gate=args.quality,
        root=root,
    )
    print(f"[EXPORT] Final MP4: {result['final_mp4']}")
    print(f"[EXPORT] Global Copy: {result['global_final_mp4']}")
    print(f"[EXPORT] Thumbnail: {result['thumbnail']}")
    print(f"[QC] Passed: {result['qc_passed']}")
    if not result["qc_passed"]:
        print(f"[QC ERRORS] {result['qc_report']['errors']}")
        return 1
    return 0


def _cmd_metadata(args: argparse.Namespace) -> int:
    root = get_studio_root()
    proj_dir = resolve_project_path(args.project, root=root)
    script_data = json.loads((proj_dir / "script.json").read_text(encoding="utf-8"))
    meta = generate_metadata(script_data)
    out = save_metadata(meta, proj_dir / "metadata.json")
    print(json.dumps(meta, indent=2))
    print(f"[SAVED] {out}")
    return 0


def _cmd_check_character(_: argparse.Namespace) -> int:
    report = check_character_consistency(root=get_studio_root())
    print(json.dumps(report, indent=2))
    return 0 if report["passed"] else 1


def _cmd_status(args: argparse.Namespace) -> int:
    root = get_studio_root()
    render_cfg = load_render_config(root)
    blender_bin = find_blender_binary(render_cfg)
    status: Dict[str, Any] = {
        "studio_root": str(root),
        "blender_binary": blender_bin or "NOT INSTALLED (software_3d preview & CI scripts available)",
        "adapters": {
            "llm": ExternalLLMAdapter().status().__dict__,
            "external_gpu": ExternalGPURenderAdapter().status().__dict__,
            "ai_3d": ExternalAI3DAssetAdapter().status().__dict__,
        },
    }
    try:
        proj_dir = resolve_project_path(args.project, root=root)
        status["active_project"] = {
            "path": str(proj_dir),
            "has_script": (proj_dir / "script.json").exists(),
            "has_storyboard": (proj_dir / "storyboard.json").exists(),
            "has_render_manifest": (proj_dir / "render_manifest.json").exists(),
            "has_final_mp4": (proj_dir / "export" / "final_short.mp4").exists(),
            "has_qc_report": (proj_dir / "quality_report.json").exists(),
        }
    except FileNotFoundError:
        status["active_project"] = None

    print(json.dumps(status, indent=2))
    return 0


def _cmd_demo(args: argparse.Namespace) -> int:
    root = get_studio_root()
    print("[DEMO] Step 1/5: Generating script...")
    script_obj = generate_script(args.idea, target_duration_sec=args.duration, root=root)
    save_script(script_obj, root=root)
    proj_dir = create_project_workspace(script_obj.title, root=root)["project"]
    (proj_dir / "script.json").write_text(json.dumps(script_obj.to_dict(), indent=2), encoding="utf-8")

    print("[DEMO] Step 2/5: Running retention analysis...")
    ret = analyze_script_retention(script_obj.to_dict())
    (proj_dir / "retention_analysis.json").write_text(json.dumps(ret, indent=2), encoding="utf-8")

    print("[DEMO] Step 3/5: Building 9:16 storyboard...")
    sb = generate_storyboard(script_obj.to_dict(), root=root)
    save_storyboard(sb, root=root)
    (proj_dir / "storyboard.json").write_text(json.dumps(sb, indent=2), encoding="utf-8")

    print(f"[DEMO] Step 4/5: Rendering scenes (backend={args.backend}, quality={args.quality})...")
    manifest = render_project(
        project_dir=proj_dir,
        backend=args.backend,
        quality=args.quality,
        approved=args.approve,
        root=root,
    )
    if not manifest["all_scenes_rendered"]:
        print("[DEMO] Render failed; aborting export.")
        return 1

    print("[DEMO] Step 5/5: Synthesizing audio, subtitles, exporting MP4, and running QC...")
    exp = export_final_video(
        project_dir=proj_dir,
        tts_provider=args.tts,
        approved=args.approve,
        quality_gate=args.quality,
        root=root,
    )
    print(f"[DEMO COMPLETE] Video: {exp['final_mp4']} | QC Passed: {exp['qc_passed']}")
    return 0 if exp["qc_passed"] else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="3d-story-studio",
        description="Modular AI-assisted 3D educational Shorts production studio.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_ideas = sub.add_parser("ideas", help="Generate ranked original Shorts ideas.")
    p_ideas.add_argument("--count", type=int, default=20)
    p_ideas.add_argument("--category", type=str, default=None)
    p_ideas.add_argument("--content-type", type=str, default=None)
    p_ideas.add_argument("--output", type=str, default=None)
    p_ideas.set_defaults(func=_cmd_ideas)

    p_script = sub.add_parser("script", help="Generate a HOOK->CONTEXT->ESCALATION->PAYOFF script.")
    p_script.add_argument("--idea", type=str, required=True)
    p_script.add_argument("--duration", type=int, default=45)
    p_script.set_defaults(func=_cmd_script)

    p_analyze = sub.add_parser("analyze", help="Analyze a script JSON for retention pacing.")
    p_analyze.add_argument("--script", type=str, default="output/scripts/latest.json")
    p_analyze.set_defaults(func=_cmd_analyze)

    p_sb = sub.add_parser("storyboard", help="Convert a script JSON into a 9:16 storyboard.")
    p_sb.add_argument("--script", type=str, default="output/scripts/latest.json")
    p_sb.add_argument("--project", type=str, default=None)
    p_sb.set_defaults(func=_cmd_storyboard)

    p_ren = sub.add_parser("render", help="Render scenes for a project workspace.")
    p_ren.add_argument("--project", type=str, default="output/projects/latest")
    p_ren.add_argument("--backend", type=str, default="auto")
    p_ren.add_argument("--quality", type=str, default="draft", choices=["draft", "preview", "production"])
    p_ren.add_argument("--approve", action="store_true")
    p_ren.set_defaults(func=_cmd_render)

    p_exp = sub.add_parser("export", help="Assemble audio, subtitles, thumbnail, and final MP4.")
    p_exp.add_argument("--project", type=str, default="output/projects/latest")
    p_exp.add_argument("--tts", type=str, default="local_synth")
    p_exp.add_argument("--quality", type=str, default="draft", choices=["draft", "preview", "production"])
    p_exp.add_argument("--approve", action="store_true")
    p_exp.set_defaults(func=_cmd_export)

    p_meta = sub.add_parser("metadata", help="Generate titles, thumbnails, description, and tags.")
    p_meta.add_argument("--project", type=str, default="output/projects/latest")
    p_meta.set_defaults(func=_cmd_metadata)

    p_char = sub.add_parser("check-character", help="Verify canonical character consistency.")
    p_char.set_defaults(func=_cmd_check_character)

    p_stat = sub.add_parser("status", help="Show studio environment, adapters, and active project.")
    p_stat.add_argument("--project", type=str, default="output/projects/latest")
    p_stat.set_defaults(func=_cmd_status)

    p_demo = sub.add_parser("demo", help="Run full end-to-end sample production pipeline.")
    p_demo.add_argument("--idea", type=str, default="Why Does Your Brain Erase What Happened Right Before Sleep?")
    p_demo.add_argument("--duration", type=int, default=35)
    p_demo.add_argument("--backend", type=str, default="auto")
    p_demo.add_argument("--quality", type=str, default="draft", choices=["draft", "preview", "production"])
    p_demo.add_argument("--tts", type=str, default="local_synth")
    p_demo.add_argument("--approve", action="store_true")
    p_demo.set_defaults(func=_cmd_demo)

    return parser


def main(argv: list[str] | None = None) -> int:
    ensure_studio_structure()
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args))
    except ApprovalRequiredError as exc:
        print(f"[APPROVAL BLOCKED] {exc}", file=sys.stderr)
        return 2
    except Exception as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
