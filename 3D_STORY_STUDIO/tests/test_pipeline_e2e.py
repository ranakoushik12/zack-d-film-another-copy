import json
import tempfile
import unittest
from pathlib import Path

from editing.final_export import export_final_video
from rendering.quality_checker import probe_media
from rendering.render_manager import render_project
from scripts.script_writer import generate_script
from scripts.storyboard_generator import generate_storyboard


class TestPipelineEndToEnd(unittest.TestCase):
    def test_full_pipeline_produces_valid_1080x1920_mp4(self) -> None:
        # Build a compact 2-scene fast test project so E2E completes in seconds
        script_obj = generate_script("Why Does Your Brain Erase What Happened Right Before Sleep?", 32)
        sb = generate_storyboard(script_obj.to_dict())
        # Keep full duration metadata coherent across 2 scenes for fast test render
        sb["scenes"] = sb["scenes"][:2]
        sb["scenes"][0]["duration"] = 14.0
        sb["scenes"][1]["duration"] = 14.0
        sb["total_duration_sec"] = 28.0
        script_dict = script_obj.to_dict()
        script_dict["estimated_duration_sec"] = 28.0

        with tempfile.TemporaryDirectory() as tmp:
            proj_dir = Path(tmp) / "test_project"
            proj_dir.mkdir(parents=True, exist_ok=True)
            (proj_dir / "script.json").write_text(json.dumps(script_dict, indent=2), encoding="utf-8")
            (proj_dir / "storyboard.json").write_text(json.dumps(sb, indent=2), encoding="utf-8")

            manifest = render_project(proj_dir, backend="software_3d", quality="draft", approved=True)
            self.assertTrue(manifest["all_scenes_rendered"], f"Render failed: {manifest}")

            exp = export_final_video(proj_dir, tts_provider="local_synth", approved=True)
            self.assertTrue(exp["qc_passed"], f"QC failed: {exp['qc_report']}")

            probe = probe_media(Path(exp["final_mp4"]))
            self.assertTrue(probe["valid"])
            self.assertEqual((probe["width"], probe["height"]), (1080, 1920))
            self.assertTrue(probe["has_audio"])
            self.assertAlmostEqual(probe["fps"], 30.0, delta=0.5)

            for artifact in (exp.get("global_final_mp4"),):
                if artifact and Path(artifact).exists():
                    Path(artifact).unlink()
            thumb_global = Path("output/thumbnails/test_project_concept_1.png")
            if thumb_global.exists():
                thumb_global.unlink()


if __name__ == "__main__":
    unittest.main()
