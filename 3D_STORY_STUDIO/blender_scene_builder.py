"""Production Blender scene builder orchestrating geometry, rigs, environments, lighting, camera, and compositing."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, Optional

from animation_manager import apply_script_synchronized_animations
from camera_director import setup_camera_director
from character_asset_manager import load_production_character
from character_rig_manager import build_humanoid_armature
from environment_builder import build_environment, setup_cinematic_lighting
from studio_core.config_loader import get_studio_root, load_render_config


def configure_render_engine(
    bpy: Any,
    engine: str = "CYCLES",
    samples: int = 32,
    resolution_x: int = 1080,
    resolution_y: int = 1920,
    resolution_scale: int = 100,
    fps: int = 30,
    use_denoising: bool = True,
    prefer_gpu: bool = True,
    cpu_threads: int = 4,
    output_path: Optional[Path] = None,
    frames_dir: Optional[Path] = None,
) -> Dict[str, Any]:
    """Configure Blender Cycles/Eevee, GPU CUDA/OPTIX with CPU fallback, AgX color, and PNG/FFmpeg output."""
    scene = bpy.context.scene
    scene.render.resolution_x = resolution_x
    scene.render.resolution_y = resolution_y
    scene.render.resolution_percentage = resolution_scale
    scene.render.fps = fps

    chosen_engine = engine
    try:
        scene.render.engine = chosen_engine
    except Exception:
        chosen_engine = "CYCLES"
        scene.render.engine = chosen_engine

    device_used = "CPU"
    if chosen_engine == "CYCLES" and hasattr(scene, "cycles"):
        scene.cycles.samples = samples
        scene.cycles.use_denoising = use_denoising
        for attr, val in (
            ("denoiser", "OPENIMAGEDENOISE"),
            ("use_adaptive_sampling", True),
            ("adaptive_threshold", 0.03),
            ("max_bounces", 6),
            ("diffuse_bounces", 3),
            ("glossy_bounces", 3),
            ("transmission_bounces", 4),
        ):
            if hasattr(scene.cycles, attr):
                try:
                    setattr(scene.cycles, attr, val)
                except Exception:
                    pass

        if prefer_gpu and hasattr(bpy.context, "preferences"):
            try:
                prefs = bpy.context.preferences.addons["cycles"].preferences
                for compute_type in ("OPTIX", "CUDA", "HIP"):
                    prefs.compute_device_type = compute_type
                    prefs.get_devices()
                    gpu_devs = [d for d in prefs.devices if d.type == compute_type]
                    if gpu_devs:
                        for d in prefs.devices:
                            d.use = d.type == compute_type
                        scene.cycles.device = "GPU"
                        device_used = f"GPU:{compute_type}"
                        break
            except Exception:
                scene.cycles.device = "CPU"
                device_used = "CPU"
        if device_used == "CPU":
            scene.cycles.device = "CPU"
            if hasattr(scene.render, "threads_mode"):
                scene.render.threads_mode = "FIXED"
                scene.render.threads = cpu_threads
    elif hasattr(scene, "eevee"):
        scene.eevee.taa_render_samples = samples

    if hasattr(scene, "view_settings"):
        try:
            scene.view_settings.view_transform = "AgX"
            scene.view_settings.look = "Medium High Contrast"
            scene.view_settings.exposure = 0.15
        except Exception:
            pass

    if frames_dir is not None:
        frames_dir.mkdir(parents=True, exist_ok=True)
        scene.render.image_settings.file_format = "PNG"
        scene.render.filepath = str(frames_dir / "frame_")
    elif output_path is not None:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        scene.render.image_settings.file_format = "FFMPEG"
        scene.render.ffmpeg.format = "MPEG4"
        scene.render.ffmpeg.codec = "H264"
        scene.render.ffmpeg.constant_rate_factor = "HIGH"
        scene.render.filepath = str(output_path)

    return {"engine": chosen_engine, "device": device_used, "samples": samples, "fps": fps}


def setup_compositor(bpy: Any) -> None:
    """Add subtle cinematic bloom/glare and contrast polish in Blender Compositor."""
    scene = bpy.context.scene
    scene.use_nodes = True
    nt = getattr(scene, "node_tree", None)
    if nt is None or not hasattr(nt, "nodes"):
        return
    try:
        nt.nodes.clear()
        rl = nt.nodes.new("CompositorNodeRLayers")
        glare = nt.nodes.new("CompositorNodeGlare")
        glare.glare_type = "FOG_GLOW"
        glare.quality = "MEDIUM"
        glare.threshold = 1.15
        glare.mix = -0.65

        comp = nt.nodes.new("CompositorNodeComposite")
        nt.links.new(rl.outputs["Image"], glare.inputs["Image"])
        nt.links.new(glare.outputs["Image"], comp.inputs["Image"])
    except Exception:
        pass


def build_production_scene(
    bpy: Any,
    scene_spec: Dict[str, Any],
    output_video_path: Path,
    quality: str = "preview",
    external_character_path: Optional[Path] = None,
    frames_dir: Optional[Path] = None,
    root: Optional[Path] = None,
) -> Dict[str, Any]:
    """Build a complete production Blender scene from a storyboard scene specification."""
    studio_root = root or get_studio_root()
    render_cfg = load_render_config(studio_root)
    preset = render_cfg.get("quality_presets", {}).get(quality, render_cfg["quality_presets"]["preview"])
    blender_cfg = render_cfg.get("blender", {})
    device_cfg = render_cfg.get("render_device", {})

    scene = bpy.context.scene
    for obj in list(scene.objects):
        bpy.data.objects.remove(obj, do_unlink=True)

    fps = int(scene_spec.get("fps", preset.get("fps", 30)))
    f_start = int(scene_spec.get("frame_start", 1))
    f_end = int(scene_spec.get("frame_end", max(30, int(round(float(scene_spec.get("duration", 4.0)) * fps)))))
    scene.frame_start = f_start
    scene.frame_end = f_end

    res = scene_spec.get("resolution", [1080, 1920])
    render_info = configure_render_engine(
        bpy=bpy,
        engine=blender_cfg.get("default_engine", "CYCLES"),
        samples=int(preset.get("samples", 32)),
        resolution_x=int(res[0]),
        resolution_y=int(res[1]),
        resolution_scale=int(preset.get("resolution_scale", 75)),
        fps=fps,
        use_denoising=bool(preset.get("use_denoising", True)),
        prefer_gpu=bool(device_cfg.get("prefer_gpu", True)),
        cpu_threads=int(device_cfg.get("cpu_threads", 4)),
        output_path=output_video_path,
        frames_dir=frames_dir,
    )

    props_list = scene_spec.get("props", [])
    hero_prop = props_list[0]["name"] if props_list and isinstance(props_list[0], dict) else "glowing_brain_model"
    env_info = build_environment(
        bpy,
        environment_name=scene_spec.get("environment", "science_lab"),
        hero_prop_name=hero_prop,
        frame_start=f_start,
        frame_end=f_end,
    )
    lights = setup_cinematic_lighting(bpy, mood=scene_spec.get("lighting_preset", "studio_three_point"))

    char_loc = tuple(float(v) for v in scene_spec.get("character_position", [0.0, 0.0, 0.0]))
    char_parts = load_production_character(
        bpy,
        character_id=scene_spec.get("character_id", "kip_lumen"),
        location=char_loc,
        external_asset_path=external_character_path,
        root=studio_root,
    )
    build_humanoid_armature(bpy, char_parts)

    beats = scene_spec.get("animation_beats") or [
        {
            "animation": scene_spec.get("character_preset", "explaining"),
            "expression": scene_spec.get("character_expression", "curious"),
            "frame_start": f_start,
            "frame_end": f_end,
            "narration": scene_spec.get("narration", ""),
        }
    ]
    anim_summary = apply_script_synchronized_animations(char_parts, beats, fps=fps)

    shots = scene_spec.get("camera_shots") or [
        {
            "shot_type": scene_spec.get("camera_preset", "medium_push_in"),
            "frame_start": f_start,
            "frame_end": f_end,
        }
    ]
    cam_info = setup_camera_director(
        bpy,
        shots=shots,
        focus_target_loc=(char_loc[0] + 0.02, char_loc[1], 1.56),
        use_dof=bool(render_cfg.get("scene_settings", {}).get("use_depth_of_field", True)),
    )

    if render_cfg.get("scene_settings", {}).get("use_compositor", True):
        setup_compositor(bpy)

    return {
        "scene_number": scene_spec.get("scene_number", 1),
        "render": render_info,
        "environment": env_info["environment"],
        "environment_objects": env_info["object_count"],
        "lights": list(lights.keys()),
        "character_meshes": len(char_parts.get("deform_meshes", [])),
        "armature": getattr(char_parts.get("armature"), "name", None),
        "animation_beats": anim_summary,
        "camera_shots": cam_info["shot_count"],
        "output_path": str(output_video_path),
        "frames_dir": str(frames_dir) if frames_dir else None,
    }


def build_acceptance_test_scene(
    bpy: Any,
    output_video_path: Path,
    quality: str = "preview",
    external_character_path: Optional[Path] = None,
    frames_dir: Optional[Path] = None,
    root: Optional[Path] = None,
) -> Dict[str, Any]:
    """Build the 10-second (300 frames @ 30fps) First Acceptance Test scene with 3 camera angles."""
    acceptance_spec = {
        "scene_number": 1,
        "duration": 10.0,
        "fps": 30,
        "resolution": [1080, 1920],
        "frame_start": 1,
        "frame_end": 300,
        "environment": "science_lab",
        "lighting_preset": "studio_three_point",
        "character_id": "kip_lumen",
        "character_position": [-0.15, 0.0, 0.0],
        "props": [{"name": "glowing_brain_model"}],
        "animation_beats": [
            {
                "animation": "explaining",
                "expression": "curious",
                "frame_start": 1,
                "frame_end": 120,
                "narration": "Right before you fall asleep, your brain shuts a sensory gate.",
            },
            {
                "animation": "pointing",
                "expression": "focused",
                "frame_start": 121,
                "frame_end": 220,
                "narration": "Look closely at how this glowing neural core fades memories out.",
            },
            {
                "animation": "looking_surprised",
                "expression": "surprised",
                "frame_start": 221,
                "frame_end": 300,
                "narration": "That is why those last three minutes disappear.",
            },
        ],
        "camera_shots": [
            {"shot_type": "wide_establishing", "frame_start": 1, "frame_end": 100},
            {"shot_type": "object_focus", "frame_start": 101, "frame_end": 200},
            {"shot_type": "closeup_reaction", "frame_start": 201, "frame_end": 300},
        ],
    }
    return build_production_scene(
        bpy=bpy,
        scene_spec=acceptance_spec,
        output_video_path=output_video_path,
        quality=quality,
        external_character_path=external_character_path,
        frames_dir=frames_dir,
        root=root,
    )


def write_blender_runner_script(
    mode: str,
    script_out_path: Path,
    output_video_path: Path,
    quality: str = "preview",
    scene_spec: Optional[Dict[str, Any]] = None,
    external_character_path: Optional[Path] = None,
    root: Optional[Path] = None,
) -> Path:
    """Write a standalone Python script executed via `blender --background --python` with frame-level resume."""
    studio_root = (root or get_studio_root()).resolve()
    spec_json = json.dumps(scene_spec or {}, indent=2)
    ext_char = str(external_character_path.resolve()) if external_character_path else ""
    frames_dir = (output_video_path.parent / f"frames_{output_video_path.stem}").resolve()
    content = f'''"""Headless Blender production runner generated by blender_scene_builder.py."""
import json
import sys
from pathlib import Path
import bpy

STUDIO_ROOT = Path({repr(str(studio_root))})
if str(STUDIO_ROOT) not in sys.path:
    sys.path.insert(0, str(STUDIO_ROOT))

from blender_scene_builder import build_acceptance_test_scene, build_production_scene

OUTPUT_PATH = Path({repr(str(output_video_path.resolve()))})
FRAMES_DIR = Path({repr(str(frames_dir))})
FRAMES_DIR.mkdir(parents=True, exist_ok=True)
EXT_CHAR = Path({repr(ext_char)}) if {repr(ext_char)} else None
REPORT_PATH = OUTPUT_PATH.with_suffix(".build_report.json")

if {repr(mode)} == "acceptance_test":
    summary = build_acceptance_test_scene(
        bpy=bpy,
        output_video_path=OUTPUT_PATH,
        quality={repr(quality)},
        external_character_path=EXT_CHAR,
        frames_dir=FRAMES_DIR,
        root=STUDIO_ROOT,
    )
else:
    spec = json.loads({repr(spec_json)})
    summary = build_production_scene(
        bpy=bpy,
        scene_spec=spec,
        output_video_path=OUTPUT_PATH,
        quality={repr(quality)},
        external_character_path=EXT_CHAR,
        frames_dir=FRAMES_DIR,
        root=STUDIO_ROOT,
    )

REPORT_PATH.write_text(json.dumps(summary, indent=2), encoding="utf-8")

scene = bpy.context.scene
total_frames = (scene.frame_end - scene.frame_start) + 1
for frame_idx in range(scene.frame_start, scene.frame_end + 1):
    frame_file = FRAMES_DIR / f"frame_{{frame_idx:04d}}.png"
    if frame_file.exists() and frame_file.stat().st_size > 0:
        continue
    scene.frame_set(frame_idx)
    scene.render.filepath = str(frame_file)
    bpy.ops.render.render(write_still=True)
    if frame_idx == scene.frame_start or frame_idx % 15 == 0 or frame_idx == scene.frame_end:
        print(f"[BLENDER] Rendered frame {{frame_idx}}/{{scene.frame_end}} (total {{total_frames}})", flush=True)
'''
    script_out_path.parent.mkdir(parents=True, exist_ok=True)
    script_out_path.write_text(content, encoding="utf-8")
    return script_out_path
