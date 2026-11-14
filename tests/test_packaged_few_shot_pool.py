"""Test packaged few-shot pool (answer-path ticket 34).

Verifies that the packaged ``few_shot_pool.jsonl`` loads correctly, excludes holdout shops,
and retrieves relevant few-shot examples for target query types.
"""

import unittest
from pathlib import Path

import datamate
from datamate.query.context import FewShotPool

PACKAGED = Path(datamate.__file__).parent / "resources" / "answer_path" / "few_shot_pool.jsonl"
HOLDOUT = {"biz_104", "biz_113", "biz_116", "biz_117", "biz_120", "biz_129"}


class TestPackagedFewShotPool(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pool = FewShotPool.load(PACKAGED)

    def test_file_exists_and_loads(self):
        self.assertTrue(PACKAGED.exists(), f"Packaged file not found: {PACKAGED}")
        self.assertGreater(len(self.pool.examples), 200, "Pool should have at least 200 examples")

    def test_excludes_holdout_businesses(self):
        for ex in self.pool.examples:
            self.assertNotIn(ex.business_id, HOLDOUT, f"Holdout business found in active pool: {ex.business_id}")
            self.assertFalse(ex.holdout, f"Holdout flag is True in active pool for {ex.id}")

    def test_retrieves_series_example(self):
        selected = self.pool.select("Doanh thu 3 tháng lần lượt là bao nhiêu?", 4)
        self.assertTrue(any(ex.query.get("output") == "series" for ex, _ in selected),
                        "Should retrieve at least one series output example")

    def test_retrieves_top_k_example(self):
        selected = self.pool.select("Top 3 mặt hàng bán chạy nhất tháng trước", 4)
        self.assertTrue(any(ex.query.get("output") in ("top_k", "argmax") for ex, _ in selected),
                        "Should retrieve top_k or argmax example")


if __name__ == "__main__":
    unittest.main()
