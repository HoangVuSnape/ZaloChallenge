"""Answer-path 42: the model lists question constraints its query cannot express; any of them -> abstain.

"Đơn bị huỷ vì giao trễ" has no reason-of-cancellation field: a query counting every cancelled order answers a
wider question, so the model names "vì giao trễ" in ``unmapped`` and the answer path abstains (stage gate),
without a repair round.
"""

import unittest

from datamate.query import answer_question
from datamate.query.metric_query import QUERY_KEYS, metric_query_schema
from tests.query_helpers import RULEBOOK
from tests.test_query_metric_path import AS_OF, gold
from tests.test_query_repair import SequenceModel, mq


class TestUnmappedConstraint(unittest.TestCase):
    def test_a_dropped_constraint_abstains_without_repair(self):
        model = SequenceModel(mq(measure="so_don_huy", unmapped=["vì giao trễ"]))
        result = answer_question("q", "tháng 3/2025 có mấy đơn bị huỷ vì giao trễ", AS_OF, gold(), RULEBOOK,
                                 None, model, repair_rounds=1)
        self.assertEqual(result.answer.submission("q"), {"id": "q", "type": "abstain"})
        self.assertEqual(result.log["stage"], "gate")
        self.assertEqual(result.log["reason_kind"], "unmapped_constraint")
        self.assertEqual(result.log["metric_query"]["unmapped"], ["vì giao trễ"])
        self.assertEqual(len(model.prompts), 1)

    def test_empty_or_missing_unmapped_answers(self):
        for extra in ({"unmapped": []}, {"unmapped": ["  "]}, {}):
            with self.subTest(extra=extra):
                model = SequenceModel(mq(**extra))
                result = answer_question("q", "doanh thu tháng 3/2025", AS_OF, gold(), RULEBOOK, None, model)
                self.assertEqual(result.answer.submission("q"), {"id": "q", "type": "number", "answer": 1001})

    def test_schema_asks_for_it_last(self):
        schema = metric_query_schema(["doanh_thu"])
        self.assertEqual(QUERY_KEYS[-1], "unmapped")
        self.assertIn("unmapped", schema["required"])
        self.assertEqual(schema["properties"]["unmapped"]["type"], "array")


if __name__ == "__main__":
    unittest.main()
