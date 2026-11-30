"""Answer-path 44: ``unsold_count``, members of a dimension with nothing sold in the period ("mặt hàng ế").

Synthetic gold of ``test_query_metric_path``: products Cà phê (SP1) and Trà (SP2). HD1 (01/03, completed)
sells both; HD2 (02/03) is cancelled, HD3 (31/03) has no lines, HD4 (01/04) is returned. Cancelled and
returned lines do not count as sold (the measure's rule), but the products are still known members.
"""

import datetime as dt
import unittest
from typing import Any

from datamate.query import Executed, Failure, execute_metric_query
from datamate.query.metric_query import repair_query
from tests.query_helpers import RULEBOOK
from tests.test_query_metric_path import AS_OF, MARCH, gold


def unsold(time: dict[str, Any] | None, group_by: dict[str, Any] | None = None, **extra: Any) -> dict[str, Any]:
    return {"reasoning": "r", "output": "unsold_count", "measure": "so_luong_ban", "filters": [],
            "value_filters": [], "time": time, "group_by": group_by or {"dimension": "mat_hang"}, "k": None,
            "compare": None, "having": None, "trend": None, **extra}


class TestUnsoldCount(unittest.TestCase):
    def run_query(self, q: dict[str, Any], as_of: dt.date = AS_OF) -> Executed | Failure:
        return execute_metric_query(q, gold(), as_of, RULEBOOK)

    def test_counts_known_items_without_a_counted_sale(self):
        cases = {
            "both sold on 01/03": (MARCH, 0),
            "only a cancelled sale": ({"kind": "range", "start": "2025-03-02", "end": "2025-03-31"}, 2),
            "only a returned sale": ({"kind": "month", "month": 4, "year": 2025}, 2),
        }
        for name, (time, expected) in cases.items():
            with self.subTest(name):
                result = self.run_query(unsold(time))
                self.assertIsInstance(result, Executed, result)
                assert isinstance(result, Executed)
                self.assertEqual((result.answer_type, result.value), ("number", expected))

    def test_zero_condition_is_repaired_to_unsold_count(self):
        # shapes Qwen3-14B wrote for "mấy mặt hàng ế" on train: all mean "members with nothing sold"
        zero_having = {"op": "=", "threshold": 0, "as_share": False}
        zero_filter = [{"measure": "so_luong_ban", "op": "=", "value": 0}]
        period = {"kind": "range", "start": "2025-03-02", "end": "2025-03-31"}
        for raw in (unsold(period, having=zero_having), unsold(period, value_filters=zero_filter),
                    unsold(period, output="having_count", having=zero_having)):
            with self.subTest(raw=raw):
                fixed, notes = repair_query(raw)
                self.assertEqual(notes, ("zero_to_unsold",))
                self.assertEqual((fixed["output"], fixed["having"], fixed["value_filters"]), ("unsold_count", None, []))
                result = self.run_query(fixed)
                assert isinstance(result, Executed)
                self.assertEqual(result.value, 2)

    def test_other_thresholds_are_not_touched(self):
        raw = unsold(MARCH, output="having_count", having={"op": ">", "threshold": 0, "as_share": False})
        self.assertEqual(repair_query(raw), (raw, ()))

    def test_rejects_shapes_it_does_not_define(self):
        for q in (unsold(MARCH, {"time_grain": "day"}), unsold(None),
                  unsold(MARCH, value_filters=[{"measure": "so_luong_ban", "op": "=", "value": 0}])):
            with self.subTest(q=q):
                result = self.run_query(q)
                self.assertIsInstance(result, Failure)
                assert isinstance(result, Failure)
                self.assertEqual(result.kind, "invalid_query")


if __name__ == "__main__":
    unittest.main()
