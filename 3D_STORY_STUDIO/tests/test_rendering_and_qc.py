import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from render_blender import run_acceptance_test
from rendering.blender_renderer import find_blender_binary, render_single_scene, resolve_backend
from rendering.render_manager import detect_missing_assets, render_project
from rendering.render_queue import RenderQueue
from studio_core.approval import ApprovalRequiredError, require_user_approval
from studio_core.config_loader import load_render_config


class TestRenderingAndQC(unittest.TestCase):
    def test_missing_asset_detection(self) -> None:
        sb = {
            "scenes": [
                {
                    "scene_number": 1,
                    "environment": "nonexistent_mars_base",
                    "characters": ["kip_lumen", "unknown_alien"],
                    "props": ["demo_pedestal", "missing_laser_sword"],
                }
            ]
        }
        missing = detect_missing_assets(sb)
        self.assertEqual(len(missing), 3)

    def test_external_gpu_adapter_fails_honestly_when_unconfigured(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            spec = {
                "scene_number": 1,
                "duration": 2.0,
                "fps": 24,
                "resolution": [1080, 1920],
                "frame_start": 1,
                "frame_end": 48,
                "props": [],
            }
            res = render_single_scene(
                spec,
                p / "scene.py",
                p / "scene.mp4",
                backend="external_gpu",
            )
            self.assertFalse(res["success"])
            self.assertIn("not configured", res["error"].lower())

    def test_blender_local_fails_honestly_when_blender_missing(self) -> None:
        if find_blender_binary():
            self.skipTest("Blender is installed in this environment.")
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            spec = {
                "scene_number": 1,
                "duration": 2.0,
                "fps": 24,
                "resolution": [1080, 1920],
                "frame_start": 1,
                "frame_end": 48,
                "props": [],
            }
            res = render_single_scene(
                spec,
                p / "scene.py",
                p / "scene.mp4",
                backend="blender_local",
            )
            self.assertFalse(res["success"])
            self.assertIn("not found", res["error"].lower())

    def test_approval_gate_blocks_without_flag(self) -> None:
        with patch("sys.stdin.isatty", return_value=False):
            with self.assertRaises(ApprovalRequiredError):
                require_user_approval("Production render", approved_flag=False)
        with patch("sys.stdin.isatty", return_value=True), patch("builtins.input", return_value="n"):
            with self.assertRaises(ApprovalRequiredError):
                require_user_approval("Production render", approved_flag=False)
        require_user_approval("Production render", approved_flag=True)

    def test_render_queue_persistence(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            q_path = Path(tmp) / "render_queue.json"
            q = RenderQueue(q_path)
            q.initialize_from_scenes([{"scene_number": 1}, {"scene_number": 2}])
            q.update_item(1, "completed", 1, output_path="/tmp/s1.mp4", backend_used="software_3d")
            reloaded = RenderQueue(q_path)
            self.assertEqual(reloaded.items[0]["status"], "completed")
            self.assertEqual(reloaded.items[1]["status"], "pending")

    def test_production_backend_never_defaults_to_software_3d(self) -> None:
        cfg = load_render_config()
        resolved = resolve_backend("auto", cfg)
        self.assertIn(resolved, ("blender_local", "github_actions_cpu"))
        self.assertNotEqual(resolved, "software_3d")

        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            with self.assertRaises(ValueError):
                render_project(p, backend="software_3d", quality="production", approved=True)

    def test_acceptance_test_honestly_reports_when_blender_absent(self) -> None:
        if find_blender_binary():
            self.skipTest("Blender is installed in this environment.")
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "acc"
            res = run_acceptance_test(out_dir)
            self.assertFalse(res["success"])
            self.assertFalse(res["render_executed"])
            self.assertTrue((out_dir / "acceptance_test_scene.py").exists())
            self.assertTrue((out_dir / "acceptance_technical_report.json").exists())


if __name__ == "__main__":
    unittest.main()
