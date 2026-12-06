import copy
import unittest

from characters.character_consistency import check_character_consistency, load_canonical_character


class TestCharacterConsistency(unittest.TestCase):
    def test_canonical_kip_lumen_passes(self) -> None:
        report = check_character_consistency()
        self.assertTrue(report["passed"], f"Canonical check failed: {report}")

    def test_altered_skin_tone_or_clothing_fails(self) -> None:
        spec = copy.deepcopy(load_canonical_character("kip_lumen"))
        spec["skin_material"]["skin_tone_hex"] = "#112233"
        spec["clothing"]["vest"]["color_hex"] = "#000000"
        report = check_character_consistency(candidate_spec=spec)
        self.assertFalse(report["passed"])
        self.assertGreaterEqual(len(report["errors"]), 2)

    def test_unsupported_expression_in_storyboard_fails(self) -> None:
        bad_sb = {
            "scenes": [
                {
                    "scene_number": 1,
                    "characters": ["kip_lumen"],
                    "character_expression": "laser_eyes_rage",
                    "character_movement": "talking",
                }
            ]
        }
        report = check_character_consistency(storyboard=bad_sb)
        self.assertFalse(report["passed"])


if __name__ == "__main__":
    unittest.main()
