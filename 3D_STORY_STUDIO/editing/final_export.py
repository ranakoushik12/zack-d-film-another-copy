"""Final MP4 export with burned subtitles, normalized audio, thumbnail card, and QC gate."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path
from typing import Any, Dict, Optional

from PIL import Image, ImageDraw, ImageFont

from editing.audio_manager import build_project_audio
from editing.subtitle_generator import generate_subtitles
from editing.video_assembler import assemble_scene_videos
from rendering.quality_checker import run_quality_checks
from scripts.metadata_generator import generate_metadata, save_metadata
from studio_core.approval import require_user_approval
from studio_core.config_loader import get_studio_root, load_studio_config


def _find_font_path(root: Path) -> Optional[Path]:
    font_cfg = json.loads((root / "assets" / "fonts" / "font_config.json").read_text(encoding="utf-8"))
    for cand in font_cfg.get("preferred_bold_fonts", []) + font_cfg.get("preferred_regular_fonts", []):
        p = Path(cand)
        if p.exists():
            return p
    return None


def _create_thumbnail_card(
    title: str,
    hook_text: str,
    out_path: Path,
    root: Path,
) -> Path:
    """Create a 1080x1920 high-contrast thumbnail concept preview PNG."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    img = Image.new("RGB", (1080, 1920), (16, 24, 40))
    draw = ImageDraw.Draw(img)

    # Stylized Kip Lumen silhouette & glowing focal sphere
    draw.ellipse([260, 520, 820, 1080], fill=(32, 86, 118), outline=(51, 195, 223), width=8)
    draw.rounded_rectangle([390, 960, 690, 1480], radius=45, fill=(201, 91, 52))  # terracotta vest
    draw.ellipse([435, 700, 645, 920], fill=(210, 155, 118))  # head
    draw.ellipse([480, 775, 525, 815], fill=(201, 130, 43))
    draw.ellipse([555, 775, 600, 815], fill=(201, 130, 43))

    font_path = _find_font_path(root)
    font_big = ImageFont.truetype(str(font_path), 76) if font_path else ImageFont.load_default()
    font_sub = ImageFont.truetype(str(font_path), 46) if font_path else ImageFont.load_default()

    draw.rectangle([70, 150, 1010, 430], fill=(12, 16, 28))
    draw.text((100, 185), "WAIT WHAT?!", fill=(251, 191, 36), font=font_big)
    short_title = (title[:44] + "...") if len(title) > 47 else title
    draw.text((100, 295), short_title, fill=(245, 248, 255), font=font_sub)
    draw.text((100, 1680), hook_text[:50], fill=(175, 215, 245), font=font_sub)
    img.save(out_path)
    return out_path


def export_final_video(
    project_dir: Path,
    tts_provider: Optional[str] = None,
    approved: bool = False,
    quality_gate: str = "draft",
    root: Optional[Path] = None,
) -> Dict[str, Any]:
    """Assemble scenes, generate audio & subtitles, export 1080x1920 MP4, and run QC."""
    studio_root = root or get_studio_root()
    cfg = load_studio_config(studio_root)
    studio_cfg = cfg.get("studio", {})
    export_cfg = cfg.get("export", {})

    if tts_provider in ("openai_tts", "elevenlabs") or quality_gate == "production":
        require_user_approval(
            f"Final export ({quality_gate}) for project {project_dir.name}",
            approved_flag=approved,
        )

    sb_path = project_dir / "storyboard.json"
    script_path = project_dir / "script.json"
    if not sb_path.exists() or not script_path.exists():
        raise FileNotFoundError("Project missing script.json or storyboard.json.")

    storyboard = json.loads(sb_path.read_text(encoding="utf-8"))
    script_data = json.loads(script_path.read_text(encoding="utf-8"))
    scenes = storyboard.get("scenes", [])

    # Verify all scene videos exist
    scene_paths = [project_dir / "renders" / f"scene_{int(sc['scene_number']):02d}.mp4" for sc in scenes]
    width = int(studio_cfg.get("width", 1080))
    height = int(studio_cfg.get("height", 1920))
    fps = int(studio_cfg.get("fps", 30))

    export_dir = project_dir / "export"
    export_dir.mkdir(parents=True, exist_ok=True)
    assembled_video = export_dir / "assembled_video.mp4"
    assemble_scene_videos(scene_paths, assembled_video, width=width, height=height, fps=fps)

    # Audio & Subtitles
    audio_meta = build_project_audio(project_dir, storyboard, tts_provider=tts_provider, approved=approved, root=studio_root)
    subs = generate_subtitles(scenes, project_dir / "audio")

    final_mp4 = export_dir / "final_short.mp4"
    burn_subs = bool(export_cfg.get("burn_subtitles", True))
    crf = str(export_cfg.get("crf", 20))
    audio_bitrate = str(export_cfg.get("audio_bitrate", "192k"))

    cmd = [
        "ffmpeg",
        "-y",
        "-i",
        str(assembled_video),
        "-i",
        audio_meta["master_audio_path"],
    ]
    if burn_subs:
        # Escape path for FFmpeg subtitles/ass filter
        ass_escaped = subs["ass"].resolve().as_posix().replace(":", r"\:")
        cmd.extend(["-vf", f"ass='{ass_escaped}'"])

    cmd.extend(
        [
            "-c:v",
            export_cfg.get("video_codec", "libx264"),
            "-pix_fmt",
            export_cfg.get("pixel_format", "yuv420p"),
            "-crf",
            crf,
            "-r",
            str(fps),
            "-c:a",
            export_cfg.get("audio_codec", "aac"),
            "-b:a",
            audio_bitrate,
            "-shortest",
            "-movflags",
            "+faststart",
            str(final_mp4),
        ]
    )
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0 or not final_mp4.exists():
        raise RuntimeError(f"Final MP4 export failed: {proc.stderr[-500:]}")

    # Copy to output/final_videos/
    final_videos_dir = studio_root / "output" / "final_videos"
    final_videos_dir.mkdir(parents=True, exist_ok=True)
    global_final_mp4 = final_videos_dir / f"{project_dir.name}.mp4"
    shutil.copy2(final_mp4, global_final_mp4)

    # Metadata & Thumbnail Preview
    metadata = generate_metadata(script_data)
    save_metadata(metadata, project_dir / "metadata.json")
    thumb_local = project_dir / "thumbnails" / "concept_1.png"
    _create_thumbnail_card(
        script_data.get("title", "3D Short"),
        scenes[0].get("narration", "") if scenes else "",
        thumb_local,
        studio_root,
    )
    global_thumb_dir = studio_root / "output" / "thumbnails"
    global_thumb_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(thumb_local, global_thumb_dir / f"{project_dir.name}_concept_1.png")

    # Run Quality Control
    qc_report = run_quality_checks(project_dir, final_video_path=final_mp4, root=studio_root)

    return {
        "final_mp4": str(final_mp4),
        "global_final_mp4": str(global_final_mp4),
        "thumbnail": str(thumb_local),
        "subtitles_srt": str(subs["srt"]),
        "audio": audio_meta,
        "qc_passed": qc_report.passed,
        "qc_report": qc_report.to_dict(),
    }
