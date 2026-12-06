import unittest

from scripts.idea_generator import compute_idea_score, generate_ideas
from scripts.trend_research import list_categories


class TestIdeaGenerator(unittest.TestCase):
    def test_generates_20_ideas_covering_all_13_categories(self) -> None:
        categories = list_categories()
        self.assertEqual(len(categories), 13)

        payload = generate_ideas(count=20)
        self.assertEqual(payload["count"], 20)
        self.assertEqual(set(payload["categories_covered"]), set(categories))

        required_fields = {
            "title",
            "curiosity_question",
            "first_second_hook",
            "why_watch",
            "visual_storytelling_opportunity",
            "potential_audience",
            "suggested_duration_sec",
            "research_sources",
            "originality_assessment",
            "content_type",
            "score",
        }
        ranks = []
        for idea in payload["ideas"]:
            self.assertTrue(required_fields.issubset(set(idea.keys())))
            self.assertIn(idea["content_type"], ("factual_educational", "hypothetical_entertainment"))
            self.assertGreater(len(idea["research_sources"]), 0)
            ranks.append(idea["rank"])
        self.assertEqual(ranks, list(range(1, 21)))

    def test_scoring_formula_is_transparent_and_exact(self) -> None:
        metrics = {
            "curiosity": 10.0,
            "emotional_engagement": 8.0,
            "visual_potential": 9.0,
            "simplicity": 8.0,
            "retention_potential": 9.0,
            "topic_originality": 7.0,
        }
        expected = round(10 * 0.25 + 8 * 0.15 + 9 * 0.20 + 8 * 0.15 + 9 * 0.15 + 7 * 0.10, 3)
        breakdown = compute_idea_score(metrics)
        self.assertEqual(breakdown.total_score, expected)
        self.assertIn("curiosity", breakdown.formula)


if __name__ == "__main__":
    unittest.main()
