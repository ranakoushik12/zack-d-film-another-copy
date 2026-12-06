"""PBR and procedural Blender 4.2+ shader library for 3D_STORY_STUDIO."""

from __future__ import annotations

from typing import Any, Dict, Tuple


def hex_to_linear_rgba(hex_code: str) -> Tuple[float, float, float, float]:
    """Convert an sRGB hex color string to linear RGBA for Blender shaders."""
    h = hex_code.lstrip("#")
    r, g, b = (int(h[i : i + 2], 16) / 255.0 for i in (0, 2, 4))
    lin = tuple(
        (c / 12.92) if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
        for c in (r, g, b)
    )
    return (lin[0], lin[1], lin[2], 1.0)


def _set_bsdf_input(bsdf: Any, name: str, value: Any) -> None:
    if bsdf and name in bsdf.inputs:
        bsdf.inputs[name].default_value = value


def _add_noise_bump(
    nt: Any,
    bsdf: Any,
    scale: float = 45.0,
    detail: float = 4.0,
    strength: float = 0.08,
    rough_base: float = 0.5,
    rough_span: float = 0.08,
) -> None:
    """Attach procedural Noise -> Bump + Roughness micro-variation in Blender."""
    if not hasattr(nt, "nodes") or not hasattr(nt, "links"):
        return
    try:
        tex_coord = nt.nodes.new("ShaderNodeTexCoord")
        noise = nt.nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = scale
        noise.inputs["Detail"].default_value = detail
        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = strength
        bump.inputs["Distance"].default_value = 0.004

        nt.links.new(tex_coord.outputs["Object"], noise.inputs["Vector"])
        nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
        if "Normal" in bsdf.inputs:
            nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

        map_range = nt.nodes.new("ShaderNodeMapRange")
        map_range.inputs["From Min"].default_value = 0.0
        map_range.inputs["From Max"].default_value = 1.0
        map_range.inputs["To Min"].default_value = max(0.02, rough_base - rough_span)
        map_range.inputs["To Max"].default_value = min(0.98, rough_base + rough_span)
        nt.links.new(noise.outputs["Fac"], map_range.inputs["Value"])
        if "Roughness" in bsdf.inputs:
            nt.links.new(map_range.outputs["Result"], bsdf.inputs["Roughness"])
    except Exception:
        # Mock bpy test harness may not expose full node creation
        pass


def create_pbr_material(
    bpy: Any,
    name: str,
    hex_color: str,
    roughness: float = 0.5,
    metallic: float = 0.0,
    subsurface_weight: float = 0.0,
    specular_ior: float = 0.5,
    coat_weight: float = 0.0,
    emission_hex: str | None = None,
    emission_strength: float = 0.0,
    transmission: float = 0.0,
    ior: float = 1.45,
    micro_bump_scale: float = 0.0,
    micro_bump_strength: float = 0.05,
) -> Any:
    """Create or reuse a Blender 4.2+ Principled BSDF material with optional procedural micro-detail."""
    existing = getattr(bpy.data.materials, "get", lambda _: None)(name)
    if existing is not None:
        return existing

    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    if bsdf:
        _set_bsdf_input(bsdf, "Base Color", hex_to_linear_rgba(hex_color))
        _set_bsdf_input(bsdf, "Roughness", roughness)
        _set_bsdf_input(bsdf, "Metallic", metallic)
        _set_bsdf_input(bsdf, "Subsurface Weight", subsurface_weight)
        _set_bsdf_input(bsdf, "Subsurface Radius", (1.0, 0.35, 0.20))
        _set_bsdf_input(bsdf, "Specular IOR Level", specular_ior)
        _set_bsdf_input(bsdf, "Coat Weight", coat_weight)
        _set_bsdf_input(bsdf, "IOR", ior)
        _set_bsdf_input(bsdf, "Transmission Weight", transmission)
        if emission_hex and emission_strength > 0.0:
            _set_bsdf_input(bsdf, "Emission Color", hex_to_linear_rgba(emission_hex))
            _set_bsdf_input(bsdf, "Emission Strength", emission_strength)

    if micro_bump_scale > 0.0:
        _add_noise_bump(
            nt,
            bsdf,
            scale=micro_bump_scale,
            strength=micro_bump_strength,
            rough_base=roughness,
            rough_span=0.06,
        )
    return mat


def build_kip_lumen_materials(bpy: Any, spec: Dict[str, Any]) -> Dict[str, Any]:
    """Build the full canonical PBR material palette for Kip Lumen."""
    skin_cfg = spec.get("skin_material", {})
    cloth = spec.get("clothing", {})
    face = spec.get("face_structure", {})

    return {
        "skin": create_pbr_material(
            bpy,
            "Kip_Skin_PBR",
            skin_cfg.get("skin_tone_hex", "#D29B76"),
            roughness=float(skin_cfg.get("roughness", 0.46)),
            subsurface_weight=float(skin_cfg.get("subsurface_weight", 0.25)),
            specular_ior=float(skin_cfg.get("specular_ior_level", 0.42)),
            micro_bump_scale=180.0,
            micro_bump_strength=0.025,
        ),
        "lips": create_pbr_material(
            bpy,
            "Kip_Lips_PBR",
            "#B86D58",
            roughness=0.34,
            subsurface_weight=0.30,
            coat_weight=0.15,
        ),
        "sclera": create_pbr_material(
            bpy,
            "Kip_Eye_Sclera",
            "#F3F4F6",
            roughness=0.08,
            coat_weight=0.85,
        ),
        "iris": create_pbr_material(
            bpy,
            "Kip_Eye_Iris",
            face.get("iris_color_hex", "#C9822B"),
            roughness=0.12,
            coat_weight=0.90,
            micro_bump_scale=120.0,
            micro_bump_strength=0.04,
        ),
        "pupil": create_pbr_material(
            bpy,
            "Kip_Eye_Pupil",
            "#0A0C10",
            roughness=0.04,
        ),
        "hair": create_pbr_material(
            bpy,
            "Kip_Hair_PBR",
            face.get("hair_color_hex", "#3B261C"),
            roughness=0.45,
            specular_ior=0.55,
            micro_bump_scale=140.0,
            micro_bump_strength=0.08,
        ),
        "vest": create_pbr_material(
            bpy,
            "Kip_Vest_PBR",
            cloth.get("vest", {}).get("color_hex", "#C95B34"),
            roughness=0.66,
            micro_bump_scale=90.0,
            micro_bump_strength=0.06,
        ),
        "shirt": create_pbr_material(
            bpy,
            "Kip_Shirt_PBR",
            cloth.get("shirt", {}).get("color_hex", "#214E59"),
            roughness=0.78,
            micro_bump_scale=160.0,
            micro_bump_strength=0.07,
        ),
        "trousers": create_pbr_material(
            bpy,
            "Kip_Trousers_PBR",
            cloth.get("trousers", {}).get("color_hex", "#272C33"),
            roughness=0.72,
            micro_bump_scale=120.0,
            micro_bump_strength=0.05,
        ),
        "boots": create_pbr_material(
            bpy,
            "Kip_Boots_PBR",
            cloth.get("boots", {}).get("color_hex", "#3E271E"),
            roughness=0.44,
            coat_weight=0.15,
            micro_bump_scale=75.0,
            micro_bump_strength=0.04,
        ),
        "brass": create_pbr_material(
            bpy,
            "Kip_Brass_PBR",
            cloth.get("boots", {}).get("buckle_hex", "#C79A3B"),
            roughness=0.22,
            metallic=0.92,
        ),
    }


def build_studio_materials(bpy: Any) -> Dict[str, Any]:
    """Create shared architectural and demonstration PBR materials."""
    return {
        "floor_tile": create_pbr_material(
            bpy, "Lab_Floor_Tile", "#1A2230", roughness=0.28, metallic=0.08, coat_weight=0.25, micro_bump_scale=28.0, micro_bump_strength=0.03
        ),
        "wall_panel": create_pbr_material(
            bpy, "Lab_Wall_Panel", "#232E42", roughness=0.58, metallic=0.05, micro_bump_scale=40.0, micro_bump_strength=0.02
        ),
        "bench_dark": create_pbr_material(
            bpy, "Lab_Bench_Slate", "#141A24", roughness=0.32, metallic=0.15
        ),
        "steel": create_pbr_material(
            bpy, "Lab_Brushed_Steel", "#8D99AE", roughness=0.26, metallic=0.90, micro_bump_scale=140.0, micro_bump_strength=0.02
        ),
        "glass": create_pbr_material(
            bpy, "Lab_Clear_Glass", "#DDF4FF", roughness=0.05, transmission=0.88, ior=1.50
        ),
        "glow_cyan": create_pbr_material(
            bpy, "Lab_Glow_Cyan", "#33C3DF", roughness=0.2, emission_hex="#33C3DF", emission_strength=4.5
        ),
        "glow_amber": create_pbr_material(
            bpy, "Lab_Glow_Amber", "#F59E0B", roughness=0.2, emission_hex="#F59E0B", emission_strength=3.8
        ),
        "glow_neural": create_pbr_material(
            bpy, "Lab_Glow_Neural", "#EC4899", roughness=0.25, subsurface_weight=0.35, emission_hex="#F472B6", emission_strength=2.2
        ),
    }
