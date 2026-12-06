import unittest

from scripts.scene_breakdown import build_scene_breakdown
from scripts.script_writer import generate_script
from scripts.storyboard_generator import generate_storyboard


class TestStoryboardAndScenes(unittest.TestCase):
    def test_storyboard_has_all_required_9_16_fields(self) -> None:
        script = generate_script("Why Does Your Brain Erase What Happened Right Before Sleep?", 42).to_dict()
        sb = generate_storyboard(script)
        self.assertEqual(sb["composition"]["aspect_ratio"], "9:16")
        self.assertEqual(sb["composition"]["width"], 1080)
        self.assertEqual(sb["composition"]["height"], 1920)

        required = {
            "scene_number",
            "duration",
            "narration",
            "environment",
            "characters",
            "character_position",
            "character_expression",
            "character_movement",
            "camera_position",
            "camera_movement",
            "lighting",
            "props",
            "background_elements",
            "sound_effects",
            "transition",
        }
        for sc in sb["scenes"]:
            self.assertTrue(required.issubset(set(sc.keys())))

        breakdown = build_scene_breakdown(sb)
        self.assertEqual(len(breakdown["scenes"]), len(sb["scenes"]))
        self.assertGreater(breakdown["total_frames"], 0)


if __name__ == "__main__":
    unittest.main()
