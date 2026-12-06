"""FFmpeg scene concatenation and 1080x1920 9:16 normalization."""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Dict, List


def assemble_scene_videos(
    scene_paths: List[Path],
    output_path: Path,
    width: int = 1080,
    height: int = 1920,
    fps: int = 30,
) -> Path:
    """Normalize scene clips to 1080x1920 @ 30fps and concatenate into one video track."""
    if not scene_paths:
        raise ValueError("No rendered scene videos provided for assembly.")

    for p in scene_paths:
        if not p.exists() or p.stat().st_size == 0:
            raise FileNotFoundError(f"Rendered scene clip missing or empty: {p}")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    normalized_clips: List[Path] = []
    norm_dir = output_path.parent / "normalized_scenes"
    norm_dir.mkdir(parents=True, exist_ok=True)

    vf = (
        f"scale={width}:{height}:force_original_aspect_ratio=decrease,"
        f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2:color=black,"
        f"fps={fps},format=yuv420p"
    )
    for idx, src in enumerate(scene_paths, start=1):
        norm_clip = norm_dir / f"norm_{idx:02d}.mp4"
        cmd = [
            "ffmpeg",
            "-y",
            "-i",
            str(src),
            "-vf",
            vf,
            "-an",
            "-c:v",
            "libx264",
            "-crf",
            "18",
            "-preset",
            "veryfast",
            str(norm_clip),
        ]
        proc = subprocess.run(cmd, capture_output=True, text=True)
        if proc.returncode != 0:
            raise RuntimeError(f"Failed normalizing scene {src.name}: {proc.stderr[-300:]}")
        normalized_clips.append(norm_clip)

    concat_list = norm_dir / "concat_list.txt"
    concat_lines = [f"file '{c.resolve().as_posix()}'" for c in normalized_clips]
    concat_list.write_text("\n".join(concat_lines) + "\n", encoding="utf-8")

    cmd_concat = [
        "ffmpeg",
        "-y",
        "-f",
        "concat",
        "-safe",
        "0",
        "-i",
        str(concat_list),
        "-c:v",
        "libx264",
        "-pix_fmt",
        "yuv420p",
        "-r",
        str(fps),
        "-crf",
        "19",
        str(output_path),
    ]
    proc = subprocess.run(cmd_concat, capture_output=True, text=True)
    if proc.returncode != 0 or not output_path.exists():
        raise RuntimeError(f"FFmpeg video assembly failed: {proc.stderr[-400:]}")
    return output_path
