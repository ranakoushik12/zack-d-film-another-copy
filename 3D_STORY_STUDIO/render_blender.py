"""Primary Blender & Kaggle headless production renderer for 3D_STORY_STUDIO."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from blender_scene_builder import write_blender_runner_script
from character_asset_manager import validate_character_assets
from editing.audio_manager import build_project_audio
from editing.subtitle_generator import generate_subtitles
from editing.video_assembler import assemble_scene_videos
from rendering.quality_checker import probe_media
from scripts.scene_breakdown import build_scene_breakdown
from scripts.script_writer import generate_script
from studio_core.config_loader import get_studio_root, load_render_config


def locate_blender(render_cfg: Dict[str, Any]) -> Optional[str]:
    """Locate Blender binary from env, render.yml, PATH, or standard Kaggle/Linux install dirs."""
    candidates = [
        os.environ.get("BLENDER_PATH", "").strip(),
        render_cfg.get("blender", {}).get("binary_path", "").strip(),
        shutil.which("blender") or "",
        "/usr/local/bin/blender",
        "/opt/blender/blender",
    ]
    for pattern_base in (Path("/tmp"), Path("/kaggle/working/tools")):
        if pattern_base.exists():
            for p in sorted(pattern_base.glob("blender-*/blender"), reverse=True):
                candidates.append(str(p))

    for cand in candidates:
        if cand and Path(cand).exists():
            return str(Path(cand))
    return None


def detect_gpu_support() -> Dict[str, Any]:
    """Check NVIDIA GPU availability (e.g. Kaggle T4/P100) for Cycles GPU vs CPU fallback."""
    nvidia_smi = shutil.which("nvidia-smi")
    if not nvidia_smi:
        return {"gpu_available": False, "device": "CPU", "details": "nvidia-smi not present; using CPU fallback."}
    proc = subprocess.run(
        [nvidia_smi, "--query-gpu=name,memory.total", "--format=csv,noheader"],
        capture_output=True,
        text=True,
    )
    if proc.returncode == 0 and proc.stdout.strip():
        return {"gpu_available": True, "device": "CUDA", "details": proc.stdout.strip()}
    return {"gpu_available": False, "device": "CPU", "details": "No active CUDA GPU detected; using CPU fallback."}


def default_output_root(studio_root: Path) -> Path:
    """Save to /kaggle/working/3d_story_studio_output on Kaggle, else local output/."""
    kaggle_working = Path("/kaggle/working")
    if kaggle_working.exists() and kaggle_working.is_dir():
        return kaggle_working / "3d_story_studio_output"
    return studio_root / "output"


def run_blender_script(
    blender_bin: str,
    py_script: Path,
    log_path: Path,
    cpu_threads: int = 4,
) -> Dict[str, Any]:
    """Execute a Blender headless Python render script, streaming progress live while logging."""
    log_path.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        blender_bin,
        "--background",
        "--factory-startup",
        "--threads",
        str(cpu_threads),
        "--python",
        str(py_script),
    ]
    lines: List[str] = []
    proc = subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
    )
    assert proc.stdout is not None
    with log_path.open("w", encoding="utf-8") as lf:
        for line in proc.stdout:
            lf.write(line)
            lines.append(line)
            if "[BLENDER]" in line or "Error" in line or "Saved:" in line:
                print(line.rstrip(), flush=True)
        proc.stdout.close()
    returncode = proc.wait()
    combined_log = "".join(lines)
    return {
        "returncode": returncode,
        "log_path": str(log_path),
        "tail": combined_log[-800:],
    }


def encode_frames_to_mp4(
    frames_dir: Path,
    output_mp4: Path,
    fps: int = 30,
    audio_path: Optional[Path] = None,
    ass_path: Optional[Path] = None,
) -> None:
    """Encode rendered PNG frame sequence into 1080x1920 H.264/AAC MP4 using FFmpeg."""
    if not frames_dir.exists() or not any(frames_dir.glob("frame_*.png")):
        raise FileNotFoundError(f"No rendered PNG frames found in {frames_dir}")
    output_mp4.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        "ffmpeg",
        "-y",
        "-framerate",
        str(fps),
        "-i",
        str(frames_dir / "frame_%04d.png"),
    ]
    if audio_path is not None and audio_path.exists():
        cmd.extend(["-i", str(audio_path)])

    vf_parts = ["scale=1080:1920:flags=lanczos"]
    if ass_path is not None and ass_path.exists():
        ass_escaped = ass_path.resolve().as_posix().replace(":", r"\:")
        vf_parts.append(f"ass='{ass_escaped}'")
    cmd.extend(["-vf", ",".join(vf_parts)])

    cmd.extend(
        [
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-crf",
            "18",
            "-r",
            str(fps),
            "-movflags",
            "+faststart",
        ]
    )
    if audio_path is not None and audio_path.exists():
        cmd.extend(["-c:a", "aac", "-b:a", "192k", "-shortest"])

    cmd.append(str(output_mp4))
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0 or not output_mp4.exists():
        raise RuntimeError(f"FFmpeg frame encoding failed: {proc.stderr[-400:]}")


def build_acceptance_voiceover_and_subtitles(
    output_dir: Path,
    tts_provider: str = "edge_tts",
    root: Optional[Path] = None,
) -> Dict[str, Any]:
    """Generate research-grounded script metadata + Python TTS voiceover + synced subtitles for the 10s test."""
    studio_root = root or get_studio_root()
    script_obj = generate_script(
        "Why Does Your Brain Erase What Happened Right Before Sleep?",
        target_duration_sec=35,
        root=studio_root,
    )
    (output_dir / "generated_script.json").write_text(
        json.dumps(script_obj.to_dict(), indent=2), encoding="utf-8"
    )

    acceptance_storyboard = {
        "idea_id": script_obj.idea_id,
        "title": script_obj.title,
        "total_duration_sec": 10.0,
        "scenes": [
            {
                "scene_number": 1,
                "duration": 4.0,
                "narration": "Right before you fall asleep, your brain shuts a sensory gate.",
                "sound_effects": ["whoosh_in", "attention_chime"],
            },
            {
                "scene_number": 2,
                "duration": 3.3,
                "narration": "Look closely at how this glowing neural core fades memories out.",
                "sound_effects": ["soft_pop", "tick_pulse"],
            },
            {
                "scene_number": 3,
                "duration": 2.7,
                "narration": "That is why those last three minutes disappear.",
                "sound_effects": ["reveal_chime"],
            },
        ],
    }
    audio_meta = build_project_audio(
        project_dir=output_dir,
        storyboard=acceptance_storyboard,
        tts_provider=tts_provider,
        approved=True,
        root=studio_root,
    )
    subs = generate_subtitles(acceptance_storyboard["scenes"], output_dir / "audio")
    return {
        "script_title": script_obj.title,
        "research_sources": script_obj.research_sources,
        "audio": audio_meta,
        "subtitles_ass": str(subs["ass"]),
        "subtitles_srt": str(subs["srt"]),
    }


def run_acceptance_test(
    output_dir: Path,
    quality: str = "preview",
    external_character: Optional[Path] = None,
    tts_provider: str = "edge_tts",
    root: Optional[Path] = None,
) -> Dict[str, Any]:
    """Execute the 10-second First Acceptance Test in Blender and generate technical report."""
    studio_root = root or get_studio_root()
    render_cfg = load_render_config(studio_root)
    asset_check = validate_character_assets(studio_root)
    gpu_info = detect_gpu_support()
    blender_bin = locate_blender(render_cfg)

    output_dir.mkdir(parents=True, exist_ok=True)
    script_path = output_dir / "acceptance_test_scene.py"
    raw_mp4 = output_dir / "acceptance_test_10s.mp4"
    log_path = output_dir / "blender_acceptance_test.log"
    report_json = output_dir / "acceptance_technical_report.json"
    report_md = output_dir / "acceptance_technical_report.md"

    write_blender_runner_script(
        mode="acceptance_test",
        script_out_path=script_path,
        output_video_path=raw_mp4,
        quality=quality,
        external_character_path=external_character,
        root=studio_root,
    )

    report: Dict[str, Any] = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "test_name": "First Acceptance Test (10s Blender 3D Scene)",
        "production_backend_configured": render_cfg.get("render_device", {}).get("production_backend"),
        "preview_backend_configured": render_cfg.get("render_device", {}).get("preview_backend"),
        "asset_validation": asset_check,
        "gpu_detection": gpu_info,
        "blender_binary": blender_bin,
        "blender_script": str(script_path),
        "output_mp4": str(raw_mp4),
        "render_executed": False,
        "success": False,
        "error": "",
    }

    if not blender_bin:
        report["error"] = (
            "Blender binary not found in this environment. "
            "Run this script inside Kaggle (kaggle_renderer.ipynb) or install Blender 4.2+."
        )
        report_json.write_text(json.dumps(report, indent=2), encoding="utf-8")
        report_md.write_text(
            f"# Acceptance Test Technical Report\n- **Status**: BLOCKED (Blender missing)\n- **Error**: {report['error']}\n",
            encoding="utf-8",
        )
        return report

    threads = int(render_cfg.get("render_device", {}).get("cpu_threads", 4))
    voiceover_info = build_acceptance_voiceover_and_subtitles(
        output_dir=output_dir,
        tts_provider=tts_provider,
        root=studio_root,
    )
    report["voiceover"] = voiceover_info

    exec_res = run_blender_script(blender_bin, script_path, log_path, cpu_threads=threads)
    report["render_executed"] = True
    report["blender_returncode"] = exec_res["returncode"]
    report["log_path"] = exec_res["log_path"]

    frames_dir = raw_mp4.parent / f"frames_{raw_mp4.stem}"
    if exec_res["returncode"] == 0 and frames_dir.exists() and any(frames_dir.glob("frame_*.png")):
        encode_frames_to_mp4(
            frames_dir,
            raw_mp4,
            fps=30,
            audio_path=Path(voiceover_info["audio"]["master_audio_path"]),
            ass_path=Path(voiceover_info["subtitles_ass"]),
        )

    probe = probe_media(raw_mp4)
    report["ffprobe"] = probe
    build_report_path = raw_mp4.with_suffix(".build_report.json")
    if build_report_path.exists():
        report["scene_build"] = json.loads(build_report_path.read_text(encoding="utf-8"))

    passed = (
        exec_res["returncode"] == 0
        and probe.get("valid", False)
        and probe.get("duration_sec", 0.0) >= 9.0
    )
    report["success"] = passed
    if not passed and not report["error"]:
        report["error"] = f"Blender render failed or produced invalid MP4. Tail:\n{exec_res['tail']}"

    report_json.write_text(json.dumps(report, indent=2), encoding="utf-8")
    report_md.write_text(
        "\n".join(
            [
                "# Acceptance Test Technical Report",
                f"- **Status**: {'PASSED' if passed else 'FAILED'}",
                f"- **Blender Binary**: {blender_bin}",
                f"- **GPU Detection**: {gpu_info['device']} ({gpu_info['details']})",
                f"- **Output MP4**: {raw_mp4}",
                f"- **Probe**: {json.dumps(probe)}",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    return report


def render_project_resumable(
    project_dir: Path,
    output_dir: Optional[Path] = None,
    quality: str = "preview",
    resume: bool = True,
    external_character: Optional[Path] = None,
    root: Optional[Path] = None,
) -> Dict[str, Any]:
    """Render all storyboard scenes in Blender with checkpointing for Kaggle time limits."""
    studio_root = root or get_studio_root()
    render_cfg = load_render_config(studio_root)
    blender_bin = locate_blender(render_cfg)
    if not blender_bin:
        raise FileNotFoundError(
            "Blender executable not found. Install Blender 4.2+ or run via kaggle_renderer.ipynb."
        )

    sb_path = project_dir / "storyboard.json"
    if not sb_path.exists():
        raise FileNotFoundError(f"Storyboard not found: {sb_path}")
    storyboard = json.loads(sb_path.read_text(encoding="utf-8"))
    breakdown = build_scene_breakdown(storyboard)

    out_base = output_dir or (default_output_root(studio_root) / project_dir.name)
    scenes_dir = out_base / "scenes"
    renders_dir = out_base / "renders"
    logs_dir = out_base / "logs"
    scenes_dir.mkdir(parents=True, exist_ok=True)
    renders_dir.mkdir(parents=True, exist_ok=True)
    logs_dir.mkdir(parents=True, exist_ok=True)

    checkpoint_path = out_base / "render_checkpoint.json"
    completed_scenes: Dict[str, str] = {}
    if resume and checkpoint_path.exists():
        completed_scenes = json.loads(checkpoint_path.read_text(encoding="utf-8")).get("completed", {})

    threads = int(render_cfg.get("render_device", {}).get("cpu_threads", 4))
    scene_outputs: List[Path] = []

    for sc in breakdown.get("scenes", []):
        num = int(sc["scene_number"])
        key = str(num)
        scene_mp4 = renders_dir / f"scene_{num:02d}.mp4"
        if resume and key in completed_scenes and scene_mp4.exists() and scene_mp4.stat().st_size > 0:
            print(f"[RESUME] Skipping already rendered scene {num:02d}: {scene_mp4}")
            scene_outputs.append(scene_mp4)
            continue

        py_script = scenes_dir / f"scene_{num:02d}_blender.py"
        write_blender_runner_script(
            mode="scene",
            script_out_path=py_script,
            output_video_path=scene_mp4,
            quality=quality,
            scene_spec=sc,
            external_character_path=external_character,
            root=studio_root,
        )
        res = run_blender_script(blender_bin, py_script, logs_dir / f"scene_{num:02d}.log", cpu_threads=threads)
        frames_dir = scene_mp4.parent / f"frames_{scene_mp4.stem}"
        if res["returncode"] == 0 and frames_dir.exists() and any(frames_dir.glob("frame_*.png")):
            encode_frames_to_mp4(frames_dir, scene_mp4, fps=30)
        if res["returncode"] != 0 or not scene_mp4.exists() or scene_mp4.stat().st_size == 0:
            raise RuntimeError(f"Scene {num:02d} failed in Blender:\n{res['tail']}")

        completed_scenes[key] = str(scene_mp4)
        checkpoint_path.write_text(json.dumps({"completed": completed_scenes}, indent=2), encoding="utf-8")
        scene_outputs.append(scene_mp4)

    assembled_mp4 = out_base / "assembled_blender_video.mp4"
    assemble_scene_videos(scene_outputs, assembled_mp4, width=1080, height=1920, fps=30)
    return {
        "success": True,
        "project": project_dir.name,
        "assembled_mp4": str(assembled_mp4),
        "scene_count": len(scene_outputs),
    }


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Headless Blender & Kaggle production runner.")
    parser.add_argument("--acceptance-test", action="store_true", help="Run 10-second First Acceptance Test.")
    parser.add_argument("--project", type=str, default=None, help="Project directory containing storyboard.json.")
    parser.add_argument("--output-dir", type=str, default=None, help="Output directory (defaults to /kaggle/working/... on Kaggle).")
    parser.add_argument("--quality", type=str, default="preview", choices=["draft", "preview", "production"])
    parser.add_argument("--external-character", type=str, default=None, help="Optional GLB/FBX/OBJ/BLEND character asset.")
    parser.add_argument("--tts", type=str, default="edge_tts", help="Python TTS provider (edge_tts or local_synth).")
    parser.add_argument("--no-resume", action="store_true", help="Disable scene checkpoint resume.")
    args = parser.parse_args(argv)

    root = get_studio_root()
    out_dir = Path(args.output_dir) if args.output_dir else (default_output_root(root) / "acceptance_test")
    ext_char = Path(args.external_character) if args.external_character else None

    if args.acceptance_test:
        res = run_acceptance_test(
            out_dir,
            quality=args.quality,
            external_character=ext_char,
            tts_provider=args.tts,
            root=root,
        )
        print(json.dumps(res, indent=2))
        return 0 if res.get("success") else 1

    if args.project:
        res = render_project_resumable(
            project_dir=Path(args.project),
            output_dir=Path(args.output_dir) if args.output_dir else None,
            quality=args.quality,
            resume=not args.no_resume,
            external_character=ext_char,
            root=root,
        )
        print(json.dumps(res, indent=2))
        return 0

    parser.print_help()
    return 1


if __name__ == "__main__":
    sys.exit(main())
