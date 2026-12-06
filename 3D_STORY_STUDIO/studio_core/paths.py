"""Workspace path resolution and project directory management."""

from __future__ import annotations

import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict

from studio_core.config_loader import get_studio_root

REQUIRED_DIRS = [
    "characters/main_character",
    "characters/secondary_characters",
    "characters/character_reference",
    "scripts",
    "animation",
    "rendering",
    "editing",
    "assets/models",
    "assets/textures",
    "assets/environments",
    "assets/sound_effects",
    "assets/music",
    "assets/fonts",
    "research",
    "templates",
    "output/scripts",
    "output/storyboards",
    "output/scenes",
    "output/renders",
    "output/audio",
    "output/thumbnails",
    "output/projects",
    "output/final_videos",
    "output/logs",
    "docs",
]


def ensure_studio_structure(root: Path | None = None) -> Path:
    """Ensure all standard studio directories exist."""
    studio_root = root or get_studio_root()
    for rel in REQUIRED_DIRS:
        (studio_root / rel).mkdir(parents=True, exist_ok=True)
    return studio_root


def slugify(text: str, max_length: int = 48) -> str:
    """Create a filesystem-safe slug from a title."""
    cleaned = re.sub(r"[^a-zA-Z0-9]+", "_", text.lower()).strip("_")
    if not cleaned:
        cleaned = "untitled_story"
    return cleaned[:max_length].strip("_")


def create_project_workspace(title: str, root: Path | None = None) -> Dict[str, Path]:
    """Create an isolated project workspace under output/projects/ and mark as latest."""
    studio_root = ensure_studio_structure(root)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    slug = f"{stamp}_{slugify(title)}"
    project_dir = studio_root / "output" / "projects" / slug
    subdirs = {
        "project": project_dir,
        "scenes": project_dir / "scenes",
        "renders": project_dir / "renders",
        "audio": project_dir / "audio",
        "thumbnails": project_dir / "thumbnails",
        "export": project_dir / "export",
        "logs": project_dir / "logs",
    }
    for path in subdirs.values():
        path.mkdir(parents=True, exist_ok=True)
    set_latest_project(project_dir, studio_root)
    return subdirs


def set_latest_project(project_dir: Path, root: Path | None = None) -> None:
    """Store the latest project path in output/projects/latest.txt."""
    studio_root = root or get_studio_root()
    pointer = studio_root / "output" / "projects" / "latest.txt"
    pointer.parent.mkdir(parents=True, exist_ok=True)
    pointer.write_text(str(project_dir.resolve()), encoding="utf-8")


def resolve_project_path(project_arg: str | Path, root: Path | None = None) -> Path:
    """Resolve 'output/projects/latest', 'latest', or an explicit project directory."""
    studio_root = root or get_studio_root()
    arg_str = str(project_arg).strip().rstrip("/")
    if arg_str in ("latest", "output/projects/latest"):
        pointer = studio_root / "output" / "projects" / "latest.txt"
        if pointer.exists():
            resolved = Path(pointer.read_text(encoding="utf-8").strip())
            if resolved.exists():
                return resolved
        projects_dir = studio_root / "output" / "projects"
        candidates = sorted(
            [p for p in projects_dir.iterdir() if p.is_dir()],
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        )
        if not candidates:
            raise FileNotFoundError("No project workspaces found in output/projects.")
        return candidates[0]
    candidate = Path(arg_str)
    if not candidate.is_absolute():
        candidate = (studio_root / candidate).resolve()
    if not candidate.exists():
        raise FileNotFoundError(f"Project directory not found: {candidate}")
    return candidate
