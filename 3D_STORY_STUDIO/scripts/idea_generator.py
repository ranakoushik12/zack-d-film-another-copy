"""Original 3D storytelling idea generation and transparent ranking engine."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from scripts.trend_research import load_topic_database, verify_topic_sources
from studio_core.config_loader import get_studio_root, load_studio_config
from studio_core.models import IdeaScoreBreakdown, VideoIdea

DEFAULT_WEIGHTS = {
    "curiosity": 0.25,
    "emotional_engagement": 0.15,
    "visual_potential": 0.20,
    "simplicity": 0.15,
    "retention_potential": 0.15,
    "topic_originality": 0.10,
}


def compute_idea_score(
    metrics: Dict[str, float], weights: Optional[Dict[str, float]] = None
) -> IdeaScoreBreakdown:
    """Calculate weighted idea score out of 10.0 using transparent formula."""
    w = weights or DEFAULT_WEIGHTS
    curiosity = float(metrics.get("curiosity", 8.0))
    emotional = float(metrics.get("emotional_engagement", 8.0))
    visual = float(metrics.get("visual_potential", 8.0))
    simplicity = float(metrics.get("simplicity", 8.0))
    retention = float(metrics.get("retention_potential", 8.0))
    originality = float(metrics.get("topic_originality", 8.0))

    total = round(
        curiosity * w["curiosity"]
        + emotional * w["emotional_engagement"]
        + visual * w["visual_potential"]
        + simplicity * w["simplicity"]
        + retention * w["retention_potential"]
        + originality * w["topic_originality"],
        3,
    )
    formula = (
        f"{w['curiosity']}*curiosity + {w['emotional_engagement']}*emotional_engagement + "
        f"{w['visual_potential']}*visual_potential + {w['simplicity']}*simplicity + "
        f"{w['retention_potential']}*retention_potential + {w['topic_originality']}*topic_originality"
    )
    return IdeaScoreBreakdown(
        curiosity=curiosity,
        emotional_engagement=emotional,
        visual_potential=visual,
        simplicity=simplicity,
        retention_potential=retention,
        topic_originality=originality,
        total_score=total,
        formula=formula,
    )


def generate_ideas(
    count: int = 20,
    category_filter: Optional[str] = None,
    content_type_filter: Optional[str] = None,
    root: Optional[Path] = None,
) -> Dict[str, Any]:
    """Generate and rank original Shorts ideas across curated categories."""
    studio_root = root or get_studio_root()
    cfg = load_studio_config(studio_root)
    weights = cfg.get("ideas", {}).get("scoring_weights", DEFAULT_WEIGHTS)
    db = load_topic_database(studio_root)
    raw_topics: List[Dict[str, Any]] = list(db.get("topics", []))

    if category_filter:
        cf = category_filter.lower()
        raw_topics = [t for t in raw_topics if cf in t.get("category", "").lower()]
    if content_type_filter:
        raw_topics = [
            t for t in raw_topics if t.get("content_type") == content_type_filter
        ]

    # Ensure broad category coverage when generating full 20-idea slate without filter
    scored_items: List[VideoIdea] = []
    if not category_filter and not content_type_filter and len(raw_topics) >= count:
        selected: List[Dict[str, Any]] = []
        seen_ids = set()
        for cat in db.get("categories", []):
            cat_matches = [t for t in raw_topics if t.get("category") == cat]
            if cat_matches:
                best = max(
                    cat_matches,
                    key=lambda t: compute_idea_score(t.get("metrics", {}), weights).total_score,
                )
                selected.append(best)
                seen_ids.add(best["id"])
        remaining = [t for t in raw_topics if t["id"] not in seen_ids]
        remaining.sort(
            key=lambda t: compute_idea_score(t.get("metrics", {}), weights).total_score,
            reverse=True,
        )
        selected.extend(remaining[: max(0, count - len(selected))])
        raw_topics = selected[:count]
    else:
        raw_topics = raw_topics[:count]

    for topic in raw_topics:
        verification = verify_topic_sources(topic)
        if not verification["valid"]:
            continue
        score = compute_idea_score(topic.get("metrics", {}), weights)
        scored_items.append(
            VideoIdea(
                id=topic["id"],
                rank=0,
                category=topic["category"],
                content_type=topic["content_type"],
                title=topic["title"],
                curiosity_question=topic["curiosity_question"],
                first_second_hook=topic["first_second_hook"],
                why_watch=topic["why_watch"],
                visual_storytelling_opportunity=topic["visual_storytelling_opportunity"],
                potential_audience=topic["potential_audience"],
                suggested_duration_sec=int(topic["suggested_duration_sec"]),
                research_sources=list(topic["research_sources"]),
                originality_assessment=topic["originality_assessment"],
                score=score,
            )
        )

    scored_items.sort(key=lambda item: item.score.total_score, reverse=True)
    for idx, item in enumerate(scored_items, start=1):
        item.rank = idx

    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "count": len(scored_items),
        "scoring_weights": weights,
        "categories_covered": sorted({i.category for i in scored_items}),
        "ideas": [item.to_dict() for item in scored_items],
    }


def save_ideas_output(
    ideas_payload: Dict[str, Any],
    output_path: Optional[Path] = None,
    root: Optional[Path] = None,
) -> Path:
    studio_root = root or get_studio_root()
    out = output_path or (studio_root / "output" / "scripts" / "ideas_latest.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(ideas_payload, indent=2), encoding="utf-8")
    return out
