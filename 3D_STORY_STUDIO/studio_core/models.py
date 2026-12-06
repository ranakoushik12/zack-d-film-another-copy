"""Typed data models for 3D_STORY_STUDIO."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List


@dataclass
class IdeaScoreBreakdown:
    curiosity: float
    emotional_engagement: float
    visual_potential: float
    simplicity: float
    retention_potential: float
    topic_originality: float
    total_score: float
    formula: str


@dataclass
class VideoIdea:
    id: str
    rank: int
    category: str
    content_type: str  # "factual_educational" or "hypothetical_entertainment"
    title: str
    curiosity_question: str
    first_second_hook: str
    why_watch: str
    visual_storytelling_opportunity: str
    potential_audience: str
    suggested_duration_sec: int
    research_sources: List[str]
    originality_assessment: str
    score: IdeaScoreBreakdown

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class ScriptScene:
    scene_number: int
    beat: str  # HOOK, CONTEXT, ESCALATION, PAYOFF
    duration_sec: float
    narration: str
    on_screen_text: str
    visual_description: str
    camera_direction: str
    character_action: str
    sound_effects: List[str]
    transition: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class VideoScript:
    idea_id: str
    title: str
    category: str
    content_type: str
    target_duration_sec: float
    estimated_duration_sec: float
    word_count: int
    voiceover_script: str
    research_sources: List[str]
    scenes: List[ScriptScene] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class StoryboardScene:
    scene_number: int
    beat: str
    duration: float
    narration: str
    on_screen_text: str
    environment: str
    characters: List[str]
    character_position: List[float]
    character_expression: str
    character_movement: str
    camera_position: List[float]
    camera_movement: str
    lighting: str
    props: List[str]
    background_elements: List[str]
    sound_effects: List[str]
    transition: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class QualityReport:
    project_name: str
    passed: bool
    checks: Dict[str, Dict[str, Any]]
    warnings: List[str]
    errors: List[str]
    generated_at: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)
