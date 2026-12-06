"""Automated pre-export and post-export quality control checker."""

from __future__ import annotations

import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from characters.character_consistency import check_character_consistency
from rendering.render_manager import detect_missing_assets
from studio_core.config_loader import get_studio_root
from studio_core.models import QualityReport


def probe_media(media_path: Path) -> Dict[str, Any]:
    """Run ffprobe on a video file to inspect resolution, fps, audio, and integrity."""
    if not media_path.exists() or media_path.stat().st_size == 0:
        return {"exists": False, "error": f"File missing or empty: {media_path}"}
    cmd = [
        "ffprobe",
        "-v",
        "error",
        "-show_entries",
        "stream=codec_type,codec_name,width,height,r_frame_rate,duration",
        "-show_entries",
        "format=duration,size",
        "-of",
        "json",
        str(media_path),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        return {"exists": True, "valid": False, "error": proc.stderr.strip()}
    info = json.loads(proc.stdout)
    streams = info.get("streams", [])
    v_stream = next((s for s in streams if s.get("codec_type") == "video"), None)
    a_stream = next((s for s in streams if s.get("codec_type") == "audio"), None)

    fps = 0.0
    if v_stream and "/" in str(v_stream.get("r_frame_rate", "")):
        num, den = v_stream["r_frame_rate"].split("/", 1)
        if float(den) > 0:
            fps = round(float(num) / float(den), 2)

    return {
        "exists": True,
        "valid": v_stream is not None,
        "width": int(v_stream["width"]) if v_stream else 0,
        "height": int(v_stream["height"]) if v_stream else 0,
        "fps": fps,
        "video_codec": v_stream.get("codec_name") if v_stream else None,
        "has_audio": a_stream is not None,
        "audio_codec": a_stream.get("codec_name") if a_stream else None,
        "duration_sec": round(float(info.get("format", {}).get("duration", 0.0)), 2),
        "size_bytes": int(info.get("format", {}).get("size", 0)),
    }


def run_quality_checks(
    project_dir: Path,
    final_video_path: Optional[Path] = None,
    root: Optional[Path] = None,
) -> QualityReport:
    """Run all Section 12 QC checks and write quality_report.json + quality_report.md."""
    studio_root = root or get_studio_root()
    checks: Dict[str, Dict[str, Any]] = {}
    warnings: List[str] = []
    errors: List[str] = []

    script_path = project_dir / "script.json"
    sb_path = project_dir / "storyboard.json"
    manifest_path = project_dir / "render_manifest.json"
    srt_path = project_dir / "audio" / "subtitles.srt"

    if not script_path.exists() or not sb_path.exists():
        errors.append("Project missing script.json or storyboard.json.")
        return QualityReport(
            project_name=project_dir.name,
            passed=False,
            checks=checks,
            warnings=warnings,
            errors=errors,
            generated_at=datetime.now(timezone.utc).isoformat(),
        )

    script_data = json.loads(script_path.read_text(encoding="utf-8"))
    sb_data = json.loads(sb_path.read_text(encoding="utf-8"))

    # 1. Script & Scene Durations
    script_dur = float(script_data.get("estimated_duration_sec", 0.0))
    sb_dur = float(sb_data.get("total_duration_sec", 0.0))
    dur_ok = 25.0 <= script_dur <= 65.0 and abs(script_dur - sb_dur) < 0.5
    checks["durations"] = {
        "passed": dur_ok,
        "script_duration_sec": script_dur,
        "storyboard_duration_sec": sb_dur,
    }
    if not dur_ok:
        errors.append(f"Duration mismatch or out of bounds: script={script_dur}s, storyboard={sb_dur}s.")

    # 2. Missing Assets & Character Consistency
    missing_assets = detect_missing_assets(sb_data, studio_root)
    checks["assets"] = {"passed": len(missing_assets) == 0, "missing": missing_assets}
    if missing_assets:
        errors.extend(missing_assets)

    char_check = check_character_consistency(storyboard=sb_data, root=studio_root)
    checks["character_consistency"] = char_check
    if not char_check["passed"]:
        errors.extend(char_check["errors"])
    warnings.extend(char_check.get("warnings", []))

    # 3. Missing or Failed Scene Renders
    renders_ok = True
    missing_scenes: List[int] = []
    if manifest_path.exists():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        if not manifest.get("all_scenes_rendered"):
            renders_ok = False
            errors.append("Render manifest indicates one or more scenes failed rendering.")
    for sc in sb_data.get("scenes", []):
        num = int(sc["scene_number"])
        sc_mp4 = project_dir / "renders" / f"scene_{num:02d}.mp4"
        if not sc_mp4.exists() or sc_mp4.stat().st_size == 0:
            missing_scenes.append(num)
            renders_ok = False
    checks["scene_renders"] = {"passed": renders_ok, "missing_scenes": missing_scenes}
    if missing_scenes:
        errors.append(f"Missing rendered scene files: {missing_scenes}")

    # 4. Subtitle Synchronization
    srt_ok = srt_path.exists() and srt_path.stat().st_size > 0 and "-->" in srt_path.read_text(encoding="utf-8")
    checks["subtitles"] = {"passed": srt_ok, "path": str(srt_path)}
    if not srt_ok:
        errors.append("Subtitles file missing or empty.")

    # 5. Final Video Integrity, 9:16 Aspect Ratio, 1080x1920, 30fps, Audio Presence
    video_target = final_video_path or (project_dir / "export" / "final_short.mp4")
    probe = probe_media(video_target)
    if probe.get("valid"):
        w, h = probe["width"], probe["height"]
        aspect_ok = h > 0 and abs((w / h) - (9.0 / 16.0)) < 0.02
        res_ok = (w, h) == (1080, 1920)
        fps_ok = abs(probe["fps"] - 30.0) <= 0.5
        audio_ok = bool(probe["has_audio"])
        video_ok = aspect_ok and res_ok and fps_ok and audio_ok
        checks["final_video"] = {
            "passed": video_ok,
            "resolution": [w, h],
            "aspect_9_16": aspect_ok,
            "fps": probe["fps"],
            "has_audio": audio_ok,
            "duration_sec": probe["duration_sec"],
            "size_bytes": probe["size_bytes"],
        }
        if not res_ok:
            errors.append(f"Expected 1080x1920 export, got {w}x{h}.")
        if not fps_ok:
            errors.append(f"Expected 30 FPS export, got {probe['fps']}.")
        if not audio_ok:
            errors.append("Final exported MP4 has no audio track.")
    else:
        checks["final_video"] = {"passed": False, "details": probe}
        errors.append(f"Final video missing or invalid: {video_target}")

    report = QualityReport(
        project_name=project_dir.name,
        passed=len(errors) == 0,
        checks=checks,
        warnings=warnings,
        errors=errors,
        generated_at=datetime.now(timezone.utc).isoformat(),
    )

    (project_dir / "quality_report.json").write_text(json.dumps(report.to_dict(), indent=2), encoding="utf-8")
    md_lines = [
        f"# Quality Report — {report.project_name}",
        f"- **Status**: {'PASSED' if report.passed else 'FAILED'}",
        f"- **Generated**: {report.generated_at}",
        "",
        "## Checks",
    ]
    for name, info in checks.items():
        md_lines.append(f"- **{name}**: {'PASS' if info.get('passed') else 'FAIL'}")
    if errors:
        md_lines.extend(["", "## Errors"] + [f"- {e}" for e in errors])
    if warnings:
        md_lines.extend(["", "## Warnings"] + [f"- {w}" for w in warnings])
    (project_dir / "quality_report.md").write_text("\n".join(md_lines) + "\n", encoding="utf-8")
    return report
