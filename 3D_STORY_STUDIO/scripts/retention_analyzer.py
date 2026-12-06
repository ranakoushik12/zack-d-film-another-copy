"""Retention and pacing analyzer for 3D Shorts scripts."""

from __future__ import annotations

import re
from typing import Any, Dict, List

FILLER_PHRASES = (
    "in today's video",
    "welcome back",
    "don't forget to subscribe",
    "before we begin",
    "let's dive right in",
    "guys",
    "basically",
    "actually guys",
)


def analyze_script_retention(script_data: Dict[str, Any]) -> Dict[str, Any]:
    """Evaluate a script for hook strength, pacing, filler, and visual escalation."""
    scenes: List[Dict[str, Any]] = script_data.get("scenes", [])
    voiceover = script_data.get("voiceover_script", "")
    est_dur = float(script_data.get("estimated_duration_sec", 0.0))

    issues: List[str] = []
    strengths: List[str] = []
    score = 100.0

    # 1. Check required framework beats
    beats = [s.get("beat", "") for s in scenes]
    for required in ("HOOK", "CONTEXT", "ESCALATION", "PAYOFF"):
        if required not in beats:
            issues.append(f"Missing storytelling beat: {required}.")
            score -= 15.0
    if not issues:
        strengths.append("Complete HOOK -> CONTEXT -> ESCALATION -> PAYOFF arc present.")

    # 2. Check hook timing and punchiness
    if scenes:
        hook_scene = scenes[0]
        hook_dur = float(hook_scene.get("duration_sec", 0.0))
        hook_words = len(re.findall(r"\b[\w'-]+\b", hook_scene.get("narration", "")))
        if hook_dur > 2.8:
            issues.append(
                f"Hook duration ({hook_dur:.1f}s) exceeds 2.8s; tighten opening line."
            )
            score -= 10.0
        else:
            strengths.append(f"Fast opening hook ({hook_dur:.2f}s, {hook_words} words).")
        if hook_words > 18:
            issues.append("Hook sentence is too wordy (>18 words); shorten for instant clarity.")
            score -= 6.0

    # 3. Check filler phrases
    lower_vo = voiceover.lower()
    found_fillers = [f for f in FILLER_PHRASES if f in lower_vo]
    if found_fillers:
        issues.append(f"Remove filler phrases: {', '.join(found_fillers)}.")
        score -= 8.0 * len(found_fillers)
    else:
        strengths.append("Zero intro filler detected.")

    # 4. Check duration range (30-60s ideal)
    if est_dur < 25.0 or est_dur > 62.0:
        issues.append(
            f"Estimated duration ({est_dur:.1f}s) is outside optimal 30-60s Shorts window."
        )
        score -= 12.0
    else:
        strengths.append(f"Target Shorts duration well-paced at {est_dur:.1f}s.")

    # 5. Check static/long scenes and visual progression
    long_scenes = [
        s.get("scene_number")
        for s in scenes
        if float(s.get("duration_sec", 0.0)) > 11.0
    ]
    if long_scenes:
        issues.append(
            f"Scene(s) {long_scenes} exceed 11s; split or add visual cutaways."
        )
        score -= 6.0 * len(long_scenes)

    # 6. Check research source grounding
    sources = script_data.get("research_sources", [])
    if not sources:
        issues.append("No research sources attached; add credible citations.")
        score -= 15.0

    final_score = max(0.0, round(score, 1))
    return {
        "retention_score": final_score,
        "passed": final_score >= 75.0 and len(sources) > 0,
        "estimated_duration_sec": est_dur,
        "scene_count": len(scenes),
        "strengths": strengths,
        "issues": issues,
        "recommendations": (
            ["Script is retention-ready for storyboarding."]
            if not issues
            else issues
        ),
    }
