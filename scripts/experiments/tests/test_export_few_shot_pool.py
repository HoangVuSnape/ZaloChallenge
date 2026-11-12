"""Few-shot pool export (answer-path ticket 10): join labels with train questions, load as a pool."""

import json
import tempfile
import unittest
from pathlib import Path

from datamate.query import FewShotPool
from scripts.experiments.answer_path import export_few_shot_pool as tool

QUERY = {"reasoning": "r", "measure": "doanh_thu", "output": "value"}


class TestExportPool(unittest.TestCase):
    def test_rows_join_question_text_and_keep_first_label(self):
        labels = [{"id": "q2", "business_id": "shop_b", "holdout": True, "labels": [QUERY]},
                  {"id": "q1", "business_id": "shop_a", "holdout": False, "labels": [QUERY, {"x": 1}]},
                  {"id": "q3", "business_id": "shop_a", "holdout": False, "labels": []}]
        questions = [{"id": "q1", "question": "Doanh thu?"}, {"id": "q2", "question": "Dthu?"},
                     {"id": "q3", "question": "Số đơn?"}]
        rows = tool.pool_rows(labels, questions)
        self.assertEqual([r["id"] for r in rows], ["q1", "q2"])
        self.assertEqual(rows[0]["query"], QUERY)
        self.assertEqual(rows[0]["question"], "Doanh thu?")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / tool.POOL_FILE
            path.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows), encoding="utf-8")
            pool = FewShotPool.load(path)
        self.assertEqual([e.id for e in pool.examples], ["q1"])   # holdout dropped


if __name__ == "__main__":
    _ = unittest.main()
