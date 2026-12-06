"""Character consistency validator ensuring Kip Lumen never drifts across scenes."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from studio_core.config_loader import get_studio_root

LOCKED_FIELDS = {
    "proportions": ["height_m", "head_to_body_ratio"],
    "face_structure": ["head_shape", "eye_shape", "iris_color_hex", "hair_color_hex"],
    "skin_material": ["skin_tone_hex"],
    "clothing": ["vest", "shirt", "trousers", "boots"],
}


def load_canonical_character(
    character_id: str = "kip_lumen",
    root: Optional[Path] = None,
) -> Dict[str, Any]:
    studio_root = root or get_studio_root()
    path = studio_root / "characters" / "main_character" / f"{character_id}.json"
    if not path.exists():
        raise FileNotFoundError(f"Canonical character spec not found: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def check_character_consistency(
    candidate_spec: Optional[Dict[str, Any]] = None,
    storyboard: Optional[Dict[str, Any]] = None,
    root: Optional[Path] = None,
) -> Dict[str, Any]:
    """Validate character spec and storyboard references against the canonical character bible."""
    canonical = load_canonical_character("kip_lumen", root)
    errors: List[str] = []
    warnings: List[str] = []

    spec = candidate_spec or canonical
    if spec.get("character_id") != canonical["character_id"]:
        errors.append(
            f"Character ID mismatch: expected '{canonical['character_id']}', got '{spec.get('character_id')}'."
        )

    for section, keys in LOCKED_FIELDS.items():
        canon_sec = canonical.get(section, {})
        cand_sec = spec.get(section, {})
        for key in keys:
            if cand_sec.get(key) != canon_sec.get(key):
                errors.append(
                    f"Locked attribute '{section}.{key}' altered: expected {canon_sec.get(key)}, got {cand_sec.get(key)}."
                )

    if set(spec.get("distinguishing_features", [])) != set(canonical["distinguishing_features"]):
        errors.append("Distinguishing features changed from canonical character bible.")

    if storyboard:
        allowed_expressions = set(canonical.get("supported_expressions", []))
        allowed_anims = set(canonical.get("supported_animations", []))
        for sc in storyboard.get("scenes", []):
            sc_num = sc.get("scene_number")
            chars = sc.get("characters", [])
            if "kip_lumen" not in chars:
                warnings.append(f"Scene {sc_num}: main character 'kip_lumen' absent from scene.")
            expr = sc.get("character_expression")
            if expr and expr not in allowed_expressions:
                errors.append(
                    f"Scene {sc_num}: unsupported expression '{expr}'. Allowed: {sorted(allowed_expressions)}."
                )
            move = sc.get("character_movement")
            if move and move not in allowed_anims:
                errors.append(
                    f"Scene {sc_num}: unsupported character animation '{move}'."
                )

    return {
        "passed": len(errors) == 0,
        "character_id": canonical["character_id"],
        "errors": errors,
        "warnings": warnings,
    }
