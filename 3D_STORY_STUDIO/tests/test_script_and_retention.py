import unittest

from scripts.retention_analyzer import analyze_script_retention
from scripts.script_writer import generate_script


class TestScriptAndRetention(unittest.TestCase):
    def test_script_framework_and_retention_pass(self) -> None:
        script = generate_script("What Happens If You Never Sleep?", target_duration_sec=45)
        data = script.to_dict()
        beats = [s["beat"] for s in data["scenes"]]
        self.assertEqual(beats[0], "HOOK")
        self.assertIn("CONTEXT", beats)
        self.assertIn("ESCALATION", beats)
        self.assertEqual(beats[-1], "PAYOFF")
        self.assertGreaterEqual(data["estimated_duration_sec"], 25.0)
        self.assertLessEqual(data["estimated_duration_sec"], 60.0)

        report = analyze_script_retention(data)
        self.assertTrue(report["passed"], f"Expected retention pass, got: {report}")
        self.assertGreaterEqual(report["retention_score"], 80.0)

    def test_retention_flags_filler_and_slow_hook(self) -> None:
        bad_script = {
            "estimated_duration_sec": 75.0,
            "voiceover_script": "Welcome back guys in today's video let's dive right in!",
            "research_sources": [],
            "scenes": [
                {"scene_number": 1, "beat": "HOOK", "duration_sec": 5.0, "narration": "Welcome back guys in today's video"},
                {"scene_number": 2, "beat": "CONTEXT", "duration_sec": 15.0, "narration": "Context here"},
            ],
        }
        report = analyze_script_retention(bad_script)
        self.assertFalse(report["passed"])
        self.assertGreaterEqual(len(report["issues"]), 4)


if __name__ == "__main__":
    unittest.main()
