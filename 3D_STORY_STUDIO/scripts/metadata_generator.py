"""Thumbnail concepts, title variations, descriptions, hashtags, and SEO keywords."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, List


def generate_metadata(script_data: Dict[str, Any]) -> Dict[str, Any]:
    """Generate 5 title variations, 3 thumbnail concepts, description, hashtags, keywords."""
    title = script_data.get("title", "Curious Science Phenomenon")
    category = script_data.get("category", "Science")
    content_type = script_data.get("content_type", "factual_educational")
    scenes = script_data.get("scenes", [])
    hook = scenes[0].get("narration", title) if scenes else title

    clean_core = re.sub(r"[?!.]+$", "", title).strip()
    title_variations: List[str] = [
        title,
        f"The Real Reason Behind: {clean_core}",
        f"What Actually Happens: {clean_core}",
        f"3D Breakdown: {clean_core}",
        f"Why Nobody Explains This About {clean_core.split()[-1].title()}",
    ]

    thumbnail_concepts = [
        {
            "concept_id": 1,
            "main_visual_subject": f"Close-up 3D render of Kip Lumen reacting to glowing hero prop from '{clean_core}'",
            "visual_contrast": "Warm terracotta vest and amber rim light against deep slate-navy studio backdrop",
            "emotional_expression": "Wide-eyed intense curiosity with raised brow",
            "minimal_text_overlay": "WAIT WHAT?!",
            "mobile_readability_notes": "Single foreground face + one oversized glowing object occupying 70% of 9:16 frame.",
        },
        {
            "concept_id": 2,
            "main_visual_subject": "High-contrast 3D cross-section cutaway showing internal mechanism with glowing force arrows",
            "visual_contrast": "Cyan-white cutaway core against dark matte shell and red danger highlight",
            "emotional_expression": "Kip pointing sharply from lower corner toward cutaway focal point",
            "minimal_text_overlay": "HERE'S WHY",
            "mobile_readability_notes": "Zero background clutter; bold 2-word sans-serif caption legible at 140px mobile thumbnail width.",
        },
        {
            "concept_id": 3,
            "main_visual_subject": "Before-vs-After split lighting 3D frame showing stable baseline vs tipping-point reaction",
            "visual_contrast": "Cool teal left half vs bright amber-orange right half",
            "emotional_expression": "Focused concentration holding brass magnifier",
            "minimal_text_overlay": "1 SECOND",
            "mobile_readability_notes": "Clear vertical split line and single focal silhouette readable without zooming.",
        },
    ]

    cat_tag = "#" + re.sub(r"[^a-zA-Z0-9]+", "", category.title())
    sources = script_data.get("research_sources", [])
    disclaimer = (
        "Note: This short explores a scientific hypothetical thought experiment using real physical laws."
        if content_type == "hypothetical_entertainment"
        else "Sources & References:\n" + "\n".join(f"- {s}" for s in sources)
    )

    description = (
        f"{hook}\n\n"
        f"In this 3D visual breakdown with Kip Lumen, we explore: {title}\n\n"
        f"{disclaimer}\n\n"
        "#Shorts #3DAnimation #ScienceExplained"
    )

    keywords = [
        clean_core.lower(),
        f"{category.lower()} explained",
        "3d educational animation",
        "curiosity science shorts",
        "visual explanation",
    ]
    hashtags = ["#Shorts", "#3DStorytelling", "#ScienceFacts", cat_tag, "#VisualLearning"]

    return {
        "title_variations": title_variations,
        "thumbnail_concepts": thumbnail_concepts,
        "description": description,
        "hashtags": hashtags,
        "search_keywords": keywords,
        "analytics_note": (
            "Title and thumbnail concepts follow mobile-first contrast and clarity principles; "
            "click-through rate (CTR) performance is never guaranteed."
        ),
    }


def save_metadata(metadata: Dict[str, Any], output_path: Path) -> Path:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    return output_path
