"""Run with python -B -m unittest test_analysis."""

import json
import unittest
from difflib import SequenceMatcher
from random import Random

from analysis import MAX_BODY, MAX_NOTES, MAX_TITLE, MAX_TOTAL_BODY, _substring_index, analyze


class AnalysisTests(unittest.TestCase):
    def test_empty(self):
        result = analyze([])
        self.assertEqual(result["count"], 0)
        for field in ("avg_length", "median_likes", "similarity", "closest_index", "style"):
            self.assertIsNone(result[field])
        for field in ("keywords", "ranking", "matches", "tips"):
            self.assertEqual(result[field], [])
        json.dumps(result, allow_nan=False)

    def test_missing_values_are_not_zero(self):
        notes = [
            {"title": "雨天怎么读书？", "body": "阅读\n习惯", "likes": 0},
            {"title": "阅读", "body": "阅读习惯", "likes": 6},
            {"likes": None, "comments": "", "body": ""},
        ]
        result = analyze(notes)
        self.assertEqual(result["median_likes"], 3)
        self.assertEqual(result["avg_length"], 4.5)
        self.assertEqual(result["stats"]["paragraph_count"]["median"], 1.5)
        self.assertEqual(result["stats"]["title_feature_ratios"]["question"], 0.5)
        self.assertIn("阅读", result["keywords"])
        ranking = result["ranking"]
        self.assertEqual([(r["index"], r["score"]) for r in ranking], [(1, 75), (0, 25), (2, None)])
        self.assertTrue(all(r["reason"] for r in ranking))
        self.assertNotIn("saves", notes[0])

    def test_ties_and_weights(self):
        rows = analyze([
            {"likes": 2, "saves": 4, "comments": 2},
            {"likes": 6, "saves": 4, "comments": 1},
        ])["ranking"]
        self.assertEqual(rows[0]["index"], 1)
        self.assertEqual(rows[0]["ranks"]["saves"], 50)
        self.assertEqual(rows[0]["score"], 55)
        tied = analyze([{"likes": 0}, {"likes": 0}])["ranking"]
        self.assertEqual([r["index"] for r in tied], [0, 1])
        self.assertEqual([r["score"] for r in tied], [50, 50])

    def test_similarity_requires_comparable_fields(self):
        self.assertIsNone(analyze([{"title": "春天"}], body="秋天")["similarity"])
        self.assertIsNone(analyze([{"body": "春天"}], body="！？")["similarity"])
        self.assertEqual(analyze([{"body": "春天"}], body="秋雨")["similarity"], 0)
        self.assertEqual(analyze([{"title": "春天"}], title="春天")["similarity"], 72)

    def test_closest_note_matches_ignoring_punctuation(self):
        notes = [{"body": "用纸船装满彩色星星"}, {"body": "雨停了，记得收起窗台的空花盆。"}]
        result = analyze(notes, body="雨停了 记得收起窗台的空花盆！")
        self.assertEqual(result["closest_index"], 1)
        self.assertEqual(result["similarity"], 100)
        self.assertEqual(result["risk"], "HIGH")
        self.assertIn("雨停了记得收起窗台的空花盆", result["matches"])
        self.assertTrue(any("重合" in tip for tip in result["tips"]))

    def test_style_heuristics(self):
        plain = analyze([], body="通勤出门带伞，下雨时不用等。预算只有十元，重量也要考虑。")
        repetitive = analyze([], body="首先，建议先看。其次，建议照做。最后，建议收藏起来。")
        self.assertGreater(plain["style"], repetitive["style"])
        self.assertTrue(repetitive["tips"])
        self.assertIsNone(plain["similarity"])

    def test_longest_match_against_reference_implementation(self):
        rng = Random(7)
        for _ in range(100):
            a, b = ("".join(rng.choices("甲乙丙丁", k=rng.randrange(40))) for _ in range(2))
            phrase = _substring_index(a)(b)
            self.assertIn(phrase, a)
            self.assertIn(phrase, b)
            actual = SequenceMatcher(None, a, b, autojunk=False).find_longest_match().size
            self.assertEqual(len(phrase), actual)

    def test_repeated_input_is_bounded(self):
        text = "青" * MAX_BODY
        result = analyze([{"body": text}], body=text)
        self.assertEqual(result["similarity"], 100)
        self.assertEqual(len(result["matches"][0]), 80)
        self.assertLessEqual(len(result["keywords"]), 20)

    def test_reject_invalid_or_oversized_inputs(self):
        for notes in (None, [5], [{}] * (MAX_NOTES + 1), [{"likes": -1}], [{"body": 1}],
                      [{"comments": True}], [{"saves": 0.5}], [{"likes": 2**53}],
                      [{"body": "山" * MAX_BODY}] * (1 + MAX_TOTAL_BODY // MAX_BODY)):
            with self.assertRaises(ValueError):
                analyze(notes)
        with self.assertRaises(ValueError):
            analyze([], title="风" * (MAX_TITLE + 1))
        with self.assertRaises(ValueError):
            analyze([], body="雪" * (MAX_BODY + 1))


if __name__ == "__main__":
    unittest.main()
