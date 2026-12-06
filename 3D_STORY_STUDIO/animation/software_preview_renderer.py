"""Local 3D perspective software preview renderer (numpy + Pillow + FFmpeg).

Clearly tagged as `software_3d` preview fallback when Blender is not installed.
Never impersonates Blender output.
"""

from __future__ import annotations

import json
import math
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from PIL import Image, ImageDraw

from animation.animation_presets import evaluate_camera_transform, evaluate_character_pose
from studio_core.config_loader import get_studio_root


def _hex_rgb(hex_code: str) -> Tuple[int, int, int]:
    h = hex_code.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def _load_env_palette(env_name: str, root: Optional[Path]) -> Dict[str, Tuple[int, int, int]]:
    studio_root = root or get_studio_root()
    cat_path = studio_root / "assets" / "environments" / "environments_catalog.json"
    data = json.loads(cat_path.read_text(encoding="utf-8"))
    env = data.get("environments", {}).get(env_name) or data["environments"]["science_lab"]
    return {
        "sky_top": _hex_rgb(env["sky_top_hex"]),
        "sky_bottom": _hex_rgb(env["sky_bottom_hex"]),
        "floor": _hex_rgb(env["floor_hex"]),
        "accent": _hex_rgb(env["accent_hex"]),
    }


def _rotation_matrix_x(angle: float) -> np.ndarray:
    c, s = math.cos(angle), math.sin(angle)
    return np.array([[1, 0, 0], [0, c, -s], [0, s, c]], dtype=np.float64)


def _rotation_matrix_y(angle: float) -> np.ndarray:
    c, s = math.cos(angle), math.sin(angle)
    return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]], dtype=np.float64)


def _rotation_matrix_z(angle: float) -> np.ndarray:
    c, s = math.cos(angle), math.sin(angle)
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]], dtype=np.float64)


def _make_box_mesh(
    center: Tuple[float, float, float],
    half_extents: Tuple[float, float, float],
    color: Tuple[int, int, int],
    rot_xyz: Tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> List[Tuple[np.ndarray, Tuple[int, int, int]]]:
    hx, hy, hz = half_extents
    verts = np.array(
        [
            [-hx, -hy, -hz],
            [hx, -hy, -hz],
            [hx, hy, -hz],
            [-hx, hy, -hz],
            [-hx, -hy, hz],
            [hx, -hy, hz],
            [hx, hy, hz],
            [-hx, hy, hz],
        ],
        dtype=np.float64,
    )
    rot = _rotation_matrix_z(rot_xyz[2]) @ _rotation_matrix_y(rot_xyz[1]) @ _rotation_matrix_x(rot_xyz[0])
    verts = (verts @ rot.T) + np.array(center, dtype=np.float64)
    face_indices = [
        (0, 1, 2, 3),  # bottom
        (4, 5, 6, 7),  # top
        (0, 1, 5, 4),  # front (-Y)
        (2, 3, 7, 6),  # back (+Y)
        (1, 2, 6, 5),  # right (+X)
        (3, 0, 4, 7),  # left (-X)
    ]
    return [(verts[list(idx)], color) for idx in face_indices]


def _build_camera_basis(cam_pos: np.ndarray, target: np.ndarray) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    forward = target - cam_pos
    norm = np.linalg.norm(forward)
    forward = forward / (norm if norm > 1e-6 else 1.0)
    world_up = np.array([0.0, 0.0, 1.0], dtype=np.float64)
    right = np.cross(forward, world_up)
    r_norm = np.linalg.norm(right)
    right = right / (r_norm if r_norm > 1e-6 else 1.0)
    up = np.cross(right, forward)
    return right, up, forward


def _project_points(
    pts: np.ndarray,
    cam_pos: np.ndarray,
    basis: Tuple[np.ndarray, np.ndarray, np.ndarray],
    width: int,
    height: int,
    focal_px: float,
) -> Tuple[np.ndarray, np.ndarray]:
    right, up, forward = basis
    rel = pts - cam_pos
    cx = rel @ right
    cy = rel @ up
    cz = rel @ forward
    safe_z = np.maximum(cz, 0.15)
    sx = width * 0.5 + (cx / safe_z) * focal_px
    sy = height * 0.5 - (cy / safe_z) * focal_px
    return np.stack([sx, sy], axis=-1), cz


def _create_gradient_bg(width: int, height: int, top: Tuple[int, int, int], bottom: Tuple[int, int, int]) -> Image.Image:
    y = np.linspace(0.0, 1.0, height, dtype=np.float32)[:, None, None]
    t = np.array(top, dtype=np.float32)[None, None, :]
    b = np.array(bottom, dtype=np.float32)[None, None, :]
    arr = np.clip(t * (1.0 - y) + b * y, 0, 255).astype(np.uint8)
    arr = np.broadcast_to(arr, (height, width, 3)).copy()
    return Image.fromarray(arr, mode="RGB")


def render_scene_software_3d(
    scene_spec: Dict[str, Any],
    output_video_path: Path,
    width: int = 540,
    height: int = 960,
    fps: int = 24,
    root: Optional[Path] = None,
) -> Dict[str, Any]:
    """Render a 3D animated scene using numpy perspective projection + Pillow + FFmpeg."""
    studio_root = root or get_studio_root()
    duration = float(scene_spec.get("duration", 4.0))
    frame_count = max(12, int(round(duration * fps)))
    env_name = scene_spec.get("environment", "science_lab")
    env_pal = _load_env_palette(env_name, studio_root)

    # Canonical Kip Lumen RGB colors
    skin = (210, 155, 118)
    vest = (201, 91, 52)
    shirt = (33, 78, 89)
    pants = (39, 44, 51)
    boots = (62, 39, 30)
    brass = (199, 154, 59)
    hair = (59, 38, 28)
    iris = (201, 130, 43)

    char_base = np.array(scene_spec.get("character_position", [0.0, 0.0, 0.0]), dtype=np.float64)
    cam_base = list(scene_spec.get("camera_position", [0.0, -4.0, 1.5]))
    cam_preset = scene_spec.get("camera_preset", "camera_zoom")
    char_preset = scene_spec.get("character_preset", "explaining")
    expr = scene_spec.get("character_expression", "curious")
    light_dir = np.array([0.45, -0.75, 0.65], dtype=np.float64)
    light_dir /= np.linalg.norm(light_dir)

    bg_template = _create_gradient_bg(width, height, env_pal["sky_top"], env_pal["sky_bottom"])
    focal_px = height * 0.95

    output_video_path.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        "ffmpeg",
        "-y",
        "-f",
        "rawvideo",
        "-vcodec",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        "-s",
        f"{width}x{height}",
        "-r",
        str(fps),
        "-i",
        "-",
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-pix_fmt",
        "yuv420p",
        "-crf",
        "20",
        str(output_video_path),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    assert proc.stdin is not None

    try:
        for f_idx in range(frame_count):
            t = f_idx / max(1, frame_count - 1)
            pose = evaluate_character_pose(char_preset, t)
            cam_tf = evaluate_camera_transform(
                cam_preset,
                cam_base,
                [float(char_base[0]) + 0.15, float(char_base[1]), 1.25],
                t,
            )
            cam_pos = np.array(cam_tf["position"], dtype=np.float64)
            cam_tgt = np.array(cam_tf["target"], dtype=np.float64)
            basis = _build_camera_basis(cam_pos, cam_tgt)

            img = bg_template.copy()
            draw = ImageDraw.Draw(img, "RGBA")

            # Draw 3D floor grid lines
            for gx in np.linspace(-2.5, 2.5, 11):
                pts = np.array([[gx, -2.5, 0.0], [gx, 2.5, 0.0]], dtype=np.float64)
                proj, zvals = _project_points(pts, cam_pos, basis, width, height, focal_px)
                if np.all(zvals > 0.2):
                    draw.line([tuple(proj[0]), tuple(proj[1])], fill=(*env_pal["accent"], 75), width=1)
            for gy in np.linspace(-2.5, 2.5, 11):
                pts = np.array([[-2.5, gy, 0.0], [2.5, gy, 0.0]], dtype=np.float64)
                proj, zvals = _project_points(pts, cam_pos, basis, width, height, focal_px)
                if np.all(zvals > 0.2):
                    draw.line([tuple(proj[0]), tuple(proj[1])], fill=(*env_pal["accent"], 75), width=1)

            # Assemble 3D meshes for Kip Lumen + props + Pip-Bot
            cx, cy, cz = char_base + np.array(pose["root_offset"], dtype=np.float64)
            faces: List[Tuple[np.ndarray, Tuple[int, int, int]]] = []

            # Boots & Legs
            faces += _make_box_mesh((cx - 0.11, cy - 0.02, cz + 0.09), (0.075, 0.11, 0.09), boots)
            faces += _make_box_mesh((cx + 0.11, cy - 0.02, cz + 0.09), (0.075, 0.11, 0.09), boots)
            faces += _make_box_mesh((cx - 0.11, cy, cz + 0.48), (0.075, 0.075, 0.34), pants, (pose["leg_l_pitch"], 0, 0))
            faces += _make_box_mesh((cx + 0.11, cy, cz + 0.48), (0.075, 0.075, 0.34), pants, (pose["leg_r_pitch"], 0, 0))

            # Torso (Terracotta vest + turtleneck + brass pocket magnifier)
            torso_tilt = pose["torso_tilt_x"]
            faces += _make_box_mesh((cx, cy, cz + 1.12), (0.20, 0.13, 0.27), vest, (torso_tilt, 0, 0))
            faces += _make_box_mesh((cx, cy, cz + 1.40), (0.075, 0.075, 0.06), shirt, (torso_tilt, 0, 0))
            faces += _make_box_mesh((cx - 0.11, cy - 0.145, cz + 1.24), (0.036, 0.015, 0.036), brass)

            # Arms & Hands
            faces += _make_box_mesh((cx - 0.27, cy, cz + 1.12), (0.055, 0.055, 0.24), shirt, (pose["arm_l_pitch"], 0, 0))
            faces += _make_box_mesh((cx + 0.27, cy, cz + 1.12), (0.055, 0.055, 0.24), shirt, (pose["arm_r_pitch"], 0, 0))
            faces += _make_box_mesh((cx - 0.27, cy - 0.06 * math.sin(pose["arm_l_pitch"]), cz + 0.85), (0.048, 0.048, 0.055), skin)
            faces += _make_box_mesh((cx + 0.27, cy - 0.06 * math.sin(pose["arm_r_pitch"]), cz + 0.85), (0.048, 0.048, 0.055), skin)

            # Head, Hair, Cowlick, Eyes
            hrot = (pose["head_pitch"], pose["head_roll"], pose["head_yaw"])
            faces += _make_box_mesh((cx, cy, cz + 1.58), (0.125, 0.125, 0.135), skin, hrot)
            faces += _make_box_mesh((cx, cy + 0.015, cz + 1.69), (0.132, 0.132, 0.055), hair, hrot)
            faces += _make_box_mesh((cx - 0.05, cy - 0.10, cz + 1.75), (0.04, 0.04, 0.03), hair, hrot)
            eye_h = 0.024 if expr == "surprised" else 0.019
            faces += _make_box_mesh((cx - 0.048, cy - 0.126, cz + 1.60), (0.020, 0.010, eye_h), iris, hrot)
            faces += _make_box_mesh((cx + 0.048, cy - 0.126, cz + 1.60), (0.020, 0.010, eye_h), iris, hrot)
            mouth_h = 0.012 + 0.018 * pose["jaw_open"]
            faces += _make_box_mesh((cx, cy - 0.127, cz + 1.51), (0.035, 0.010, mouth_h), (120, 48, 42), hrot)

            # Pedestal & Animated Hero Prop
            faces += _make_box_mesh((cx + 0.56, cy + 0.18, 0.48), (0.20, 0.20, 0.48), (43, 54, 72))
            prop_spin = t * 2.0 * math.pi
            prop_bob = 0.06 * math.sin(t * 2.0 * math.pi)
            faces += _make_box_mesh((cx + 0.56, cy + 0.18, 1.18 + prop_bob), (0.14, 0.14, 0.14), env_pal["accent"], (0.35, 0.25, prop_spin))

            # Optional Pip-Bot floating drone
            if "pip_bot" in scene_spec.get("characters", []):
                bx = cx - 0.52
                bz = 1.65 + 0.08 * math.cos(t * 3.0 * math.pi)
                faces += _make_box_mesh((bx, cy + 0.10, bz), (0.09, 0.09, 0.09), (231, 236, 239), (0, 0, prop_spin * 0.5))
                faces += _make_box_mesh((bx, cy + 0.01, bz), (0.04, 0.02, 0.04), (51, 195, 223))

            # Painter's sort and directional shading
            render_queue = []
            for poly3d, base_color in faces:
                v0, v1, v2 = poly3d[0], poly3d[1], poly3d[2]
                normal = np.cross(v1 - v0, v2 - v0)
                n_len = np.linalg.norm(normal)
                if n_len > 1e-6:
                    normal /= n_len
                else:
                    normal = np.array([0.0, -1.0, 0.0])
                proj, zvals = _project_points(poly3d, cam_pos, basis, width, height, focal_px)
                if np.any(zvals <= 0.18):
                    continue
                depth = float(np.mean(zvals))
                shade = 0.42 + 0.58 * max(0.0, abs(float(np.dot(normal, light_dir))))
                shaded = tuple(max(0, min(255, int(c * shade))) for c in base_color)
                pts_2d = [(float(p[0]), float(p[1])) for p in proj]
                render_queue.append((depth, pts_2d, shaded))

            render_queue.sort(key=lambda item: item[0], reverse=True)
            for _, pts_2d, shaded in render_queue:
                draw.polygon(pts_2d, fill=shaded, outline=(18, 22, 28))

            # Subtle HUD scene badge (preview indicator)
            beat = scene_spec.get("beat", "")
            draw.rectangle([24, 28, 210, 66], fill=(12, 16, 24, 175))
            draw.text((38, 40), f"SCENE {scene_spec['scene_number']} | {beat}", fill=(230, 240, 255, 230))

            proc.stdin.write(img.tobytes())
        proc.stdin.close()
    except Exception:
        proc.kill()
        proc.wait()
        raise

    stderr_bytes = proc.stderr.read() if proc.stderr else b""
    if proc.stderr:
        proc.stderr.close()
    ret = proc.wait()
    if ret != 0 or not output_video_path.exists():
        raise RuntimeError(f"FFmpeg software_3d encode failed: {stderr_bytes.decode('utf-8', errors='replace')[-400:]}")

    return {
        "success": True,
        "backend": "software_3d",
        "is_blender_render": False,
        "note": "Rendered via local 3D perspective software preview renderer (Blender not invoked).",
        "scene_number": scene_spec["scene_number"],
        "frame_count": frame_count,
        "resolution": [width, height],
        "fps": fps,
        "output_path": str(output_video_path),
    }
