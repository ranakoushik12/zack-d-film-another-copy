"""Topic research and source verification engine."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

from studio_core.config_loader import get_studio_root


def load_topic_database(root: Optional[Path] = None) -> Dict[str, Any]:
    studio_root = root or get_studio_root()
    path = studio_root / "research" / "topic_database.json"
    return json.loads(path.read_text(encoding="utf-8"))


def load_source_registry(root: Optional[Path] = None) -> Dict[str, Any]:
    studio_root = root or get_studio_root()
    path = studio_root / "research" / "source_registry.json"
    return json.loads(path.read_text(encoding="utf-8"))


def list_categories(root: Optional[Path] = None) -> List[str]:
    db = load_topic_database(root)
    return list(db.get("categories", []))


def find_matching_topic(query: str, root: Optional[Path] = None) -> Optional[Dict[str, Any]]:
    """Find the strongest verified topic matching a user prompt or title."""
    db = load_topic_database(root)
    topics = db.get("topics", [])
    q_lower = query.lower().strip()
    q_tokens = set(re.findall(r"[a-z0-9]+", q_lower))
    if not q_tokens:
        return None

    best_topic = None
    best_score = 0.0
    for topic in topics:
        haystack = " ".join(
            [
                topic.get("title", ""),
                topic.get("curiosity_question", ""),
                topic.get("category", ""),
                topic.get("id", ""),
            ]
        ).lower()
        if q_lower == topic.get("title", "").lower() or q_lower == topic.get("id", "").lower():
            return topic
        t_tokens = set(re.findall(r"[a-z0-9]+", haystack))
        overlap = len(q_tokens & t_tokens)
        if overlap > best_score and overlap >= max(2, len(q_tokens) // 3):
            best_score = float(overlap)
            best_topic = topic
    return best_topic


def verify_topic_sources(topic: Dict[str, Any]) -> Dict[str, Any]:
    """Validate factual vs hypothetical classification and source presence."""
    content_type = topic.get("content_type", "factual_educational")
    sources = topic.get("research_sources", [])
    is_hypothetical = content_type == "hypothetical_entertainment"
    has_sources = len(sources) > 0 and all(bool(str(s).strip()) for s in sources)
    return {
        "valid": has_sources,
        "content_type": content_type,
        "is_hypothetical": is_hypothetical,
        "source_count": len(sources),
        "sources": sources,
    }
