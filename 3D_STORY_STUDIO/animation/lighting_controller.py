"""Cinematic 3-point and mood lighting presets for Blender scenes."""

from __future__ import annotations

from typing import Any, Dict, Tuple

LIGHTING_PRESETS: Dict[str, Dict[str, Any]] = {
    "studio_three_point": {
        "key_energy": 220.0,
        "key_color": (1.0, 0.96, 0.90),
        "fill_energy": 95.0,
        "fill_color": (0.72, 0.85, 1.0),
        "rim_energy": 180.0,
        "rim_color": (0.35, 0.85, 1.0),
    },
    "dramatic_rim": {
        "key_energy": 160.0,
        "key_color": (1.0, 0.90, 0.80),
        "fill_energy": 45.0,
        "fill_color": (0.45, 0.65, 1.0),
        "rim_energy": 280.0,
        "rim_color": (0.20, 0.88, 1.0),
    },
    "high_contrast_lab": {
        "key_energy": 240.0,
        "key_color": (0.95, 0.98, 1.0),
        "fill_energy": 65.0,
        "fill_color": (0.55, 0.78, 1.0),
        "rim_energy": 210.0,
        "rim_color": (1.0, 0.65, 0.25),
    },
    "dramatic_amber": {
        "key_energy": 200.0,
        "key_color": (1.0, 0.72, 0.35),
        "fill_energy": 55.0,
        "fill_color": (0.35, 0.50, 0.85),
        "rim_energy": 250.0,
        "rim_color": (1.0, 0.45, 0.18),
    },
    "warm_reveal": {
        "key_energy": 240.0,
        "key_color": (1.0, 0.93, 0.82),
        "fill_energy": 115.0,
        "fill_color": (0.85, 0.92, 1.0),
        "rim_energy": 170.0,
        "rim_color": (1.0, 0.82, 0.42),
    },
}


def setup_scene_lighting(bpy: Any, preset_name: str = "studio_three_point") -> Dict[str, Any]:
    """Build key, fill, and rim area lights in Blender."""
    cfg = LIGHTING_PRESETS.get(preset_name, LIGHTING_PRESETS["studio_three_point"])

    def add_area_light(name: str, loc: Tuple[float, float, float], energy: float, color: Tuple[float, float, float], size: float) -> Any:
        ldata = bpy.data.lights.new(name=name, type="AREA")
        ldata.energy = energy
        ldata.color = color
        ldata.size = size
        lobj = bpy.data.objects.new(name=name, object_data=ldata)
        lobj.location = loc
        bpy.context.scene.collection.objects.link(lobj)
        return lobj

    return {
        "key": add_area_light("KeyLight", (2.4, -2.8, 2.9), cfg["key_energy"], cfg["key_color"], 1.8),
        "fill": add_area_light("FillLight", (-2.6, -2.5, 2.1), cfg["fill_energy"], cfg["fill_color"], 2.5),
        "rim": add_area_light("RimLight", (-0.8, 2.4, 2.7), cfg["rim_energy"], cfg["rim_color"], 1.4),
    }
