"""Answer-path 19: deterministic query repair and one model repair round on invalid queries.

Synthetic gold of ``test_query_metric_path`` (March 2025 revenue 1001: HD1 300 on 01/03, HD3 701 on 31/03).
"""

import json
import unittest
from collections.abc import Mapping
from typing import Any

from datamate.query import answer_question
from datamate.query.metric_query import repair_query
from tests.query_helpers import RULEBOOK
from tests.test_query_metric_path import AS_OF, MARCH, gold


def mq(**fields: Any) -> dict[str, Any]:
    base: dict[str, Any] = {"reasoning": "r", "output": "value", "measure": "doanh_thu", "filters": [],
                            "value_filters": [], "time": MARCH, "group_by": None, "k": None, "compare": None,
                            "having": None, "trend": None}
    return {**base, **fields}


class SequenceModel:
    """Returns the given outputs in turn (the last one repeats) and records the prompts."""

    def __init__(self, *outputs: Mapping[str, Any] | str) -> None:
        self.outputs = list(outputs)
        self.prompts: list[str] = []

    def generate(self, prompt: str, schema: Mapping[str, Any]) -> str:
        self.prompts.append(prompt)
        out = self.outputs[min(len(self.prompts), len(self.outputs)) - 1]
        return out if isinstance(out, str) else json.dumps(out, ensure_ascii=False)


class TestRepairQuery(unittest.TestCase):
    def test_stray_k_is_left_to_the_model_round(self):
        # on train logs a stray k came with a wrong group-by as often as not: dropping it alone answers wrong
        raw = mq(output="argmax", group_by={"dimension": "khach_hang"}, k=1)
        fixed, notes = repair_query(raw)
        self.assertEqual(fixed, raw)
        self.assertEqual(notes, ())

    def test_drops_group_by_on_a_filtered_dimension(self):
        raw = mq(filters=[{"dimension": "mat_hang", "value": "Cà phê"}], group_by={"dimension": "mat_hang"})
        fixed, notes = repair_query(raw)
        self.assertIsNone(fixed["group_by"])
        self.assertEqual(notes, ("drop_group_by",))

    def test_keeps_group_by_without_a_filter_on_it(self):
        # "doanh thu ca sáng" grouped by shift but not filtered: dropping it would answer the whole month
        raw = mq(group_by={"dimension": "ca_ban_hang"})
        fixed, notes = repair_query(raw)
        self.assertEqual(fixed["group_by"], {"dimension": "ca_ban_hang"})
        self.assertEqual(notes, ())

    def test_value_filter_on_own_measure_becomes_having_for_days(self):
        raw = mq(output="having_count", group_by={"time_grain": "day"},
                 value_filters=[{"measure": "doanh_thu", "op": ">=", "value": 150}])
        fixed, notes = repair_query(raw)
        self.assertEqual(fixed["having"], {"op": ">=", "threshold": 150, "as_share": False})
        self.assertEqual(fixed["value_filters"], [])
        self.assertEqual(notes, ("value_filter_to_having",))

    def test_value_filter_is_not_moved_when_grouping_by_a_dimension(self):
        # "bao nhiêu đơn có tiền hàng >= X" grouped by customer counts customers, not orders
        raw = mq(output="having_count", group_by={"dimension": "khach_hang"},
                 value_filters=[{"measure": "doanh_thu", "op": ">=", "value": 150}])
        fixed, notes = repair_query(raw)
        self.assertIsNone(fixed["having"])
        self.assertEqual(notes, ())

    def test_valid_query_and_other_shapes_are_untouched(self):
        for raw in (mq(), "not a query", [1], {"reasoning": "r", "output": "unanswerable", "needs": ["x"]}):
            with self.subTest(raw=raw):
                fixed, notes = repair_query(raw)
                self.assertEqual(fixed, raw)
                self.assertEqual(notes, ())


class TestRepairInAnswerPath(unittest.TestCase):
    def test_deterministic_repair_answers_without_a_second_call(self):
        model = SequenceModel(mq(output="having_count", group_by={"time_grain": "day"},
                                 value_filters=[{"measure": "doanh_thu", "op": ">=", "value": 150}]))
        result = answer_question("q", "tháng 3/2025 có mấy ngày doanh thu từ 150 trở lên", AS_OF, gold(),
                                 RULEBOOK, None, model, repair_rounds=1)
        self.assertEqual(result.answer.submission("q"), {"id": "q", "type": "number", "answer": 2})
        self.assertEqual(len(model.prompts), 1)
        self.assertEqual(result.log["signals"]["repaired"], ["value_filter_to_having"])
        self.assertEqual(result.log["signals"]["repair_rounds_used"], 0)

    def test_invalid_query_gets_one_model_round_with_the_reason(self):
        bad = mq(output="series")                       # series needs group_by.time_grain
        model = SequenceModel(bad, mq())
        result = answer_question("q", "doanh thu tháng 3/2025", AS_OF, gold(), RULEBOOK, None, model,
                                 repair_rounds=1)
        self.assertEqual(result.answer.submission("q"), {"id": "q", "type": "number", "answer": 1001})
        self.assertEqual(len(model.prompts), 2)
        self.assertTrue(model.prompts[1].startswith(model.prompts[0]))
        self.assertIn("needs group_by", model.prompts[1])
        self.assertEqual(result.log["signals"]["repair_rounds_used"], 1)
        self.assertEqual(len(result.log["repairs"]), 1)
        self.assertIn("needs group_by", result.log["repairs"][0]["reason"])

    def test_repair_round_that_fails_again_still_abstains(self):
        model = SequenceModel(mq(output="series"))
        result = answer_question("q", "doanh thu tháng 3/2025", AS_OF, gold(), RULEBOOK, None, model,
                                 repair_rounds=1)
        self.assertEqual(result.answer.submission("q"), {"id": "q", "type": "abstain"})
        self.assertEqual(len(model.prompts), 2)
        self.assertEqual(result.log["stage"], "model_output")

    def test_no_round_by_default_and_none_for_other_failures(self):
        model = SequenceModel(mq(output="series"))
        _ = answer_question("q", "x", AS_OF, gold(), RULEBOOK, None, model)
        self.assertEqual(len(model.prompts), 1)
        # an execution failure (no data in the period) is not a model-output error: no repair round
        model = SequenceModel(mq(time={"kind": "month", "month": 3, "year": 2030}))
        _ = answer_question("q", "x", AS_OF, gold(), RULEBOOK, None, model, repair_rounds=1)
        self.assertEqual(len(model.prompts), 1)


if __name__ == "__main__":
    unittest.main()
