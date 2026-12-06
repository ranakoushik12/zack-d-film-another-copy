"""SRT and ASS subtitle generation synchronized to scene timings."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List


def _format_srt_time(seconds: float) -> str:
    ms_total = max(0, int(round(seconds * 1000)))
    hours = ms_total // 3600000
    minutes = (ms_total % 3600000) // 60000
    secs = (ms_total % 60000) // 1000
    ms = ms_total % 1000
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{ms:03d}"


def _format_ass_time(seconds: float) -> str:
    cs_total = max(0, int(round(seconds * 100)))
    hours = cs_total // 360000
    minutes = (cs_total % 360000) // 6000
    secs = (cs_total % 6000) // 100
    cs = cs_total % 100
    return f"{hours:d}:{minutes:02d}:{secs:02d}.{cs:02d}"


def _chunk_words(text: str, words_per_chunk: int = 4) -> List[str]:
    words = text.strip().split()
    if not words:
        return []
    return [
        " ".join(words[i : i + words_per_chunk])
        for i in range(0, len(words), words_per_chunk)
    ]


def generate_subtitles(
    scenes: List[Dict[str, Any]],
    output_dir: Path,
    scene_durations: List[float] | None = None,
) -> Dict[str, Path]:
    """Generate synchronized subtitles.srt and subtitles.ass from scene narration."""
    output_dir.mkdir(parents=True, exist_ok=True)
    srt_path = output_dir / "subtitles.srt"
    ass_path = output_dir / "subtitles.ass"

    srt_entries: List[str] = []
    ass_events: List[str] = []
    cue_idx = 1
    cursor = 0.0

    for idx, sc in enumerate(scenes):
        dur = float(
            scene_durations[idx]
            if scene_durations and idx < len(scene_durations)
            else sc.get("duration", sc.get("duration_sec", 4.0))
        )
        chunks = _chunk_words(sc.get("narration", ""), words_per_chunk=4)
        if not chunks:
            cursor += dur
            continue
        total_chars = sum(max(1, len(c)) for c in chunks)
        local_t = cursor
        for chunk in chunks:
            share = max(1, len(chunk)) / total_chars
            chunk_dur = max(0.35, dur * share)
            end_t = min(cursor + dur, local_t + chunk_dur)
            srt_entries.append(
                f"{cue_idx}\n{_format_srt_time(local_t)} --> {_format_srt_time(end_t)}\n{chunk}\n"
            )
            ass_events.append(
                f"Dialogue: 0,{_format_ass_time(local_t)},{_format_ass_time(end_t)},Default,,0,0,0,,{chunk}"
            )
            cue_idx += 1
            local_t = end_t
        cursor += dur

    srt_path.write_text("\n".join(srt_entries), encoding="utf-8")

    ass_header = """[Script Info]
Title: 3D Story Studio Subtitles
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 2

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,Arial,62,&H00FFFFFF,&H0000FFFF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,6,2,2,70,70,220,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    ass_path.write_text(ass_header + "\n".join(ass_events) + "\n", encoding="utf-8")
    return {"srt": srt_path, "ass": ass_path}
