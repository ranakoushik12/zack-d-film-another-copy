"""HOOK -> CONTEXT -> ESCALATION -> PAYOFF Shorts scriptwriting engine."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

from scripts.trend_research import find_matching_topic
from studio_core.config_loader import get_studio_root, load_studio_config
from studio_core.models import ScriptScene, VideoScript


def _count_words(text: str) -> int:
    return len(re.findall(r"\b[\w'-]+\b", text))


def _build_custom_topic_outline(idea_text: str) -> Dict[str, Any]:
    """Build a structured hypothetical/exploratory outline when no DB match exists."""
    cleaned = idea_text.strip().rstrip("?")
    is_hypothetical = any(
        kw in cleaned.lower()
        for kw in ("what if", "what would happen if", "imagine if", "never ")
    )
    content_type = (
        "hypothetical_entertainment" if is_hypothetical else "factual_educational"
    )
    hook = (
        f"Imagine this scenario: {cleaned}?"
        if is_hypothetical
        else f"Here is the real science behind a surprising question: {cleaned}?"
    )
    return {
        "id": re.sub(r"[^a-z0-9]+", "_", cleaned.lower()).strip("_")[:32] or "custom_idea",
        "title": idea_text.strip(),
        "category": "Unusual hypothetical situations" if is_hypothetical else "Science experiments",
        "content_type": content_type,
        "first_second_hook": hook,
        "suggested_duration_sec": 42,
        "research_sources": [
            "Pending manual source verification before final factual publication (add peer-reviewed citation to research/topic_database.json)."
            if not is_hypothetical
            else "Hypothetical thought experiment; physical principles require citation verification before release."
        ],
        "facts": {
            "context": f"To understand {cleaned.lower()}, look closely at the forces and scale involved right at the start.",
            "escalation_1": "In the first moments, hidden pressure and energy shifts build faster than human eyes can track.",
            "escalation_2": "As those physical limits collide, one tiny chain reaction changes the entire outcome.",
            "payoff": "That balance of forces reveals why everyday intuition gets this phenomenon completely backwards.",
        },
        "environment": "science_lab",
        "props": ["demo_pedestal", "measurement_gauge", "energy_orb"],
    }


def generate_script(
    idea: str,
    target_duration_sec: int = 45,
    root: Optional[Path] = None,
) -> VideoScript:
    """Generate a paced 30-60s Shorts script following HOOK -> CONTEXT -> ESCALATION -> PAYOFF."""
    studio_root = root or get_studio_root()
    cfg = load_studio_config(studio_root)
    script_cfg = cfg.get("script", {})
    wps = float(script_cfg.get("target_words_per_second", 2.5))
    min_dur = int(script_cfg.get("min_duration_sec", 30))
    max_dur = int(script_cfg.get("max_duration_sec", 60))
    clamped_duration = max(min_dur, min(max_dur, int(target_duration_sec)))

    topic = find_matching_topic(idea, studio_root)
    matched_verified = topic is not None
    if topic is None:
        topic = _build_custom_topic_outline(idea)

    facts = topic["facts"]
    props = topic.get("props", ["demo_pedestal", "measurement_gauge"])
    env = topic.get("environment", "science_lab")

    # 5 fast-paced scenes keep every scene <= 6-10s and preserve visual momentum
    scene_specs = [
        {
            "beat": "HOOK",
            "narration": topic["first_second_hook"],
            "on_screen_text": topic["first_second_hook"][:42].upper(),
            "visual": f"Tight hero close-up in {env}; Kip Lumen looks sharply at {props[0]} pulsing with energy.",
            "camera": "camera_zoom",
            "action": "looking_surprised",
            "sfx": ["whoosh_in", "attention_chime"],
            "transition": "snap_cut",
        },
        {
            "beat": "CONTEXT",
            "narration": facts["context"],
            "on_screen_text": "THE SETUP",
            "visual": f"Kip Lumen gestures beside 3D model of {props[0]} showing baseline state.",
            "camera": "camera_tracking",
            "action": "explaining",
            "sfx": ["soft_pop"],
            "transition": "whip_pan",
        },
        {
            "beat": "ESCALATION",
            "narration": facts["escalation_1"],
            "on_screen_text": "CRITICAL SHIFT",
            "visual": f"3D cutaway activates around {props[min(1, len(props)-1)]} as force indicators climb.",
            "camera": "camera_orbit",
            "action": "pointing",
            "sfx": ["rising_tension", "tick_pulse"],
            "transition": "match_cut",
        },
        {
            "beat": "ESCALATION",
            "narration": facts["escalation_2"],
            "on_screen_text": "THE TIPPING POINT",
            "visual": f"Dramatic lighting shifts; Kip reacts with focused curiosity while {props[-1]} reaches peak threshold.",
            "camera": "camera_zoom",
            "action": "looking_confused",
            "sfx": ["impact_sub"],
            "transition": "zoom_through",
        },
        {
            "beat": "PAYOFF",
            "narration": facts["payoff"],
            "on_screen_text": "THE REAL ANSWER",
            "visual": f"Clear 3D reveal resolution in {env}; Kip nods and points to final clean demonstration.",
            "camera": "camera_orbit",
            "action": "talking",
            "sfx": ["reveal_chime"],
            "transition": "clean_fade",
        },
    ]

    # Allocate scene durations proportional to spoken words, keeping hook <= 2.5s when possible
    word_counts = [max(4, _count_words(s["narration"])) for s in scene_specs]
    total_words = sum(word_counts)
    raw_est = total_words / wps
    # Scale durations toward clamped_duration while keeping natural spoken pace
    effective_total = max(float(min_dur), min(float(max_dur), max(raw_est, float(clamped_duration) * 0.78)))

    scenes: List[ScriptScene] = []
    for idx, (spec, wc) in enumerate(zip(scene_specs, word_counts), start=1):
        share = wc / total_words
        dur = round(max(2.2, effective_total * share), 2)
        if spec["beat"] == "HOOK":
            dur = round(min(2.5, max(2.0, wc / (wps * 1.35))), 2)
        scenes.append(
            ScriptScene(
                scene_number=idx,
                beat=spec["beat"],
                duration_sec=dur,
                narration=spec["narration"],
                on_screen_text=spec["on_screen_text"],
                visual_description=spec["visual"],
                camera_direction=spec["camera"],
                character_action=spec["action"],
                sound_effects=spec["sfx"],
                transition=spec["transition"],
            )
        )

    total_est = round(sum(s.duration_sec for s in scenes), 2)
    voiceover = " ".join(s.narration for s in scenes)
    sources = list(topic.get("research_sources", []))
    if not matched_verified and "UNVERIFIED_CUSTOM_TOPIC" not in sources[0]:
        sources.append("NOTE: Custom prompt outline; verify primary sources prior to publishing.")

    return VideoScript(
        idea_id=topic["id"],
        title=topic["title"],
        category=topic["category"],
        content_type=topic["content_type"],
        target_duration_sec=float(clamped_duration),
        estimated_duration_sec=total_est,
        word_count=_count_words(voiceover),
        voiceover_script=voiceover,
        research_sources=sources,
        scenes=scenes,
    )


def save_script(
    script: VideoScript,
    output_path: Optional[Path] = None,
    root: Optional[Path] = None,
) -> Path:
    studio_root = root or get_studio_root()
    payload = script.to_dict()
    scripts_dir = studio_root / "output" / "scripts"
    scripts_dir.mkdir(parents=True, exist_ok=True)
    target = output_path or (scripts_dir / f"{script.idea_id}.json")
    target.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(payload, indent=2)
    target.write_text(text, encoding="utf-8")
    (scripts_dir / "latest.json").write_text(text, encoding="utf-8")
    return target
