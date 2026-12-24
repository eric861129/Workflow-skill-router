from __future__ import annotations

from collections import Counter
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import unittest


ROOT = Path(__file__).resolve().parents[1]
CORPUS = ROOT / "evaluation" / "v2" / "classifier"
SCRIPT = ROOT / "scripts" / "score-classifier.py"
SPEC = importlib.util.spec_from_file_location("score_classifier", SCRIPT)
SCORER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(SCORER)


class ClassifierCorpusTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        completed = subprocess.run(
            [sys.executable, str(SCRIPT), "--json"],
            cwd=ROOT, capture_output=True, text=True, encoding="utf-8", check=True,
        )
        cls.report = json.loads(completed.stdout)

    def test_corpus_rows_are_unique_and_complete(self) -> None:
        rows = SCORER.load_rows("tuning") + SCORER.load_rows("test")
        self.assertEqual(630, len(rows))
        self.assertEqual(630, len({row["id"] for row in rows}))
        self.assertEqual(630, len({row["objective"].casefold() for row in rows}))
        for row in rows:
            self.assertIn(row["expected"], SCORER.ENVELOPES)
            self.assertIn(row["second_label"], {None, row["expected"]})
        self.assertEqual(
            {"dev": 120, "dev2": 240, "holdout": 120, "holdout2": 150},
            Counter(row["set"] for row in rows),
        )

    def test_accuracy_does_not_regress(self) -> None:
        floors = {
            "tuning/dev": 120, "tuning/dev2": 229, "test/holdout": 106, "test/holdout2": 124,
        }
        self.assertEqual(floors.keys(), self.report.keys())
        for name, floor in floors.items():
            self.assertGreaterEqual(self.report[name]["correct"], floor, name)

    def test_smaller_work_is_never_promoted_to_a_managed_goal(self) -> None:
        # 誤升為長期工作對使用者干擾最大，因此單獨把關。
        for name, result in self.report.items():
            for expected in ("single", "phased"):
                self.assertEqual(0, result["confusion"][expected]["managed-goal"], name)

    def test_published_scores_match_the_corpus(self) -> None:
        document = (CORPUS / "README.md").read_text(encoding="utf-8")
        for name, result in self.report.items():
            self.assertRegex(document, rf"`{name}` \| {result['objectives']} \|.*{result['accuracy']:.1%}")


if __name__ == "__main__":
    unittest.main()
