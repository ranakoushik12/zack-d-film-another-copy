"""Persistent JSON render queue with retry tracking and error logs."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List


class RenderQueue:
    """Manages per-scene render status, retries, and failure logs."""

    def __init__(self, queue_path: Path) -> None:
        self.queue_path = queue_path
        self.items: List[Dict[str, Any]] = []
        if queue_path.exists():
            data = json.loads(queue_path.read_text(encoding="utf-8"))
            self.items = list(data.get("items", []))

    def initialize_from_scenes(self, scenes: List[Dict[str, Any]], max_retries: int = 2) -> None:
        self.items = [
            {
                "scene_number": int(sc["scene_number"]),
                "status": "pending",
                "attempts": 0,
                "max_retries": max_retries,
                "output_path": "",
                "backend_used": "",
                "error": "",
                "updated_at": datetime.now(timezone.utc).isoformat(),
            }
            for sc in scenes
        ]
        self.save()

    def update_item(
        self,
        scene_number: int,
        status: str,
        attempts: int,
        output_path: str = "",
        backend_used: str = "",
        error: str = "",
    ) -> None:
        for item in self.items:
            if item["scene_number"] == scene_number:
                item["status"] = status
                item["attempts"] = attempts
                item["output_path"] = output_path
                item["backend_used"] = backend_used
                item["error"] = error
                item["updated_at"] = datetime.now(timezone.utc).isoformat()
                break
        self.save()

    def save(self) -> None:
        self.queue_path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "updated_at": datetime.now(timezone.utc).isoformat(),
            "total": len(self.items),
            "completed": sum(1 for i in self.items if i["status"] == "completed"),
            "failed": sum(1 for i in self.items if i["status"] == "failed"),
            "items": self.items,
        }
        self.queue_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
