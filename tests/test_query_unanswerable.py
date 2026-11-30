"""``unanswerable`` versus abstain (answer-path ticket 08), through ``answer_question`` on synthetic gold.

Shop: completed orders of 100 VND on 2025-03-01, 2025-03-02, 2025-04-01 (customer "An"), one cancelled
order on 2025-04-02. ``as_of_date`` 2025-04-10. Data covers 2025-03-01..2025-04-02.

- Rulebook §7: a period wholly outside the data is ``unanswerable`` (Feb 2025, or Mar vs Feb), not 0.
- A period inside the data with no matching order is a true 0 (revenue on 2025-03-15).
- The model may claim the shop does not record a concept; code accepts the claim only when the concept
  is unbound, no column was a candidate for it and the README never names it.
"""

import datetime as dt
import json
import unittest

from datamate.ingestion.readme_parser import parse_readme
from datamate.query import Calendar, SmeGold, answer_question, answer_schema
from datamate.semantic.absence import DataEvidence, data_evidence
from datamate.semantic.binding import ColumnBinding, GoldBinding, Rejected, SilverSource
from tests.query_helpers import CATALOGS, RULEBOOK, FakeModel, sme_gold

ORDERS = """
CREATE TABLE gold_order AS SELECT * FROM (VALUES
  ('A', DATE '2025-03-01', TIMESTAMP '2025-03-01 09:00:00', 'An', 'tien mat', 'Hoàn thành', 'hoan_thanh', 100),
  ('B', DATE '2025-03-02', TIMESTAMP '2025-03-02 09:00:00', 'An', 'tien mat', 'Hoàn thành', 'hoan_thanh', 100),
  ('C', DATE '2025-04-01', TIMESTAMP '2025-04-01 09:00:00', 'An', 'tien mat', 'Hoàn thành', 'hoan_thanh', 100),
  ('D', DATE '2025-04-02', TIMESTAMP '2025-04-02 09:00:00', 'An', 'tien mat', 'Huỷ',        'huy',        100)
) t(order_id, order_date, order_datetime, customer_name, payment_method, status_raw, status, order_goods_amount)
"""
AS_OF = dt.date(2025, 4, 10)
MAR, FEB = {"kind": "month", "month": 3, "year": 2025}, {"kind": "month", "month": 2, "year": 2025}
NOTHING = DataEvidence(frozenset(), frozenset(), frozenset())


def gold(evidence: DataEvidence | None = NOTHING) -> SmeGold:
    g = sme_gold([ORDERS], {"gold_order"})
    g.evidence = evidence
    return g


def mq(measure="doanh_thu", time=MAR, output="value", compare=None):
    return {"reasoning": "r", "measure": measure, "filters": [], "value_filters": [], "time": time,
            "group_by": None, "output": output, "k": None, "compare": compare, "having": None, "trend": None}


def claim(*needs):
    return {"reasoning": "shop không ghi", "output": "unanswerable", "needs": list(needs)}


def ask(output, g=None, rulebook=RULEBOOK):
    model = FakeModel(output)
    result = answer_question("q", "câu hỏi", AS_OF, g if g is not None else gold(), rulebook, Calendar([]), model)
    return result, model


class TestPeriodOutsideData(unittest.TestCase):
    def test_period_before_the_data_is_unanswerable_not_zero(self):
        result, _ = ask(mq(time=FEB))
        self.assertEqual(result.answer.submission("q")["type"], "unanswerable")
        self.assertTrue(result.log["reason"].startswith("out_of_data_range"))

    def test_compared_period_before_the_data_is_unanswerable(self):
        result, _ = ask(mq(time=MAR, output="compare", compare={"op": "pct_change", "against": FEB}))
        self.assertEqual(result.answer.type, "unanswerable")
        self.assertIn("compared period", result.log["reason"])

    def test_period_inside_the_data_with_no_order_is_zero_then_gated(self):
        # Not out of range (that would be unanswerable): the query executes and gives 0. The zero gate
        # (answer-path 41: 50 of 53 zero answers on train were wrong) then abstains instead of answering 0.
        for query in (mq(time={"kind": "day", "date": "2025-03-15"}), mq("so_don_huy", time=MAR)):
            result, _ = ask(query)
            self.assertEqual(result.answer.type, "abstain")
            self.assertTrue(result.log["reason"].startswith("gate_rejected: zero_total"))


class TestHardAbstain(unittest.TestCase):
    def test_pipeline_doubts_abstain_with_a_reason(self):
        changed = RULEBOOK.replace("không huỷ", "chưa huỷ")
        cases = {
            # a ratio over a period with no order has no value: not explainable as a 0
            "empty": (mq("ty_le_huy", time={"kind": "day", "date": "2025-03-15"}), RULEBOOK, "empty"),
            "rule changed": (mq(), changed, "rule_changed"),
            "compiler / validator": (mq(output="top_k"), RULEBOOK, "invalid_query"),
            "not JSON": ("{oops", RULEBOOK, "invalid_query"),
        }
        for name, (output, rulebook, kind) in cases.items():
            with self.subTest(case=name):
                result, _ = ask(output, rulebook=rulebook)
                self.assertEqual(result.answer.submission("q"), {"id": "q", "type": "abstain"})
                self.assertTrue(result.log["reason"].startswith(kind), result.log["reason"])


class TestAbsenceClaim(unittest.TestCase):
    def test_established_absence_is_unanswerable(self):
        result, model = ask(claim("address"))
        self.assertEqual(result.answer.submission("q"),
                         {"id": "q", "type": "unanswerable", "reason": result.answer.reason})
        self.assertTrue((result.answer.reason or "").startswith("data_absent"))
        self.assertEqual(result.log["metric_query"], claim("address"))
        self.assertEqual(result.log["thinking"], "shop không ghi")
        # the schema offers the claim over concepts this shop does not cover only
        claim_schema = model.schemas[0]["anyOf"][1]
        concepts = claim_schema["properties"]["needs"]["items"]["enum"]
        self.assertIn("address", concepts)
        self.assertNotIn("customer_name", concepts)
        self.assertNotIn("empty_column", concepts)

    def test_any_trace_of_the_concept_blocks_absence(self):
        cases = {
            # a bound concept is not even offered to the model
            "bound": (DataEvidence(frozenset({"address"}), frozenset(), frozenset()), "invalid_query"),
            "candidate column": (DataEvidence(frozenset(), frozenset({"address"}), frozenset()),
                                 "absence_not_established"),
            "README": (DataEvidence(frozenset(), frozenset(), frozenset({"address"})), "absence_not_established"),
            "build error": (DataEvidence(frozenset(), frozenset(), frozenset(), ("gold_order failed",)),
                            "absence_not_established"),
        }
        for name, (evidence, kind) in cases.items():
            with self.subTest(case=name):
                result, _ = ask(claim("address"), gold(evidence))
                self.assertEqual(result.answer.type, "abstain")
                self.assertTrue(result.log["reason"].startswith(kind), result.log["reason"])

    def test_claim_on_a_covered_concept_or_without_evidence_abstains(self):
        result, _ = ask(claim("customer_name"))
        self.assertEqual(result.answer.type, "abstain")
        self.assertTrue(result.log["reason"].startswith("invalid_query"))
        result, model = ask(claim("address"), gold(None))
        self.assertEqual(result.answer.type, "abstain")
        self.assertNotIn("anyOf", model.schemas[0])     # nothing to check a claim against: not offered


class TestDataEvidence(unittest.TestCase):
    README = """# Dữ liệu shop

## File
- `Ban_hang.xlsx` (xlsx)

## Cột trong `Ban_hang.xlsx`
- **Mã đơn**: mã đơn
- **Ngày**: ngày bán
- **Kênh**: kênh bán
"""

    def test_bound_rejected_and_readme_concepts(self):
        vocab = CATALOGS.vocabulary
        assert vocab is not None
        source = SilverSource("ban_hang", ("t",), ("Ban_hang.xlsx",), 10, ("Mã đơn", "Ngày", "Kênh", "SĐT"), True,
                              {"order_id": ColumnBinding("Mã đơn", "order_id", "readme", "mã đơn")},
                              [Rejected("Ngày", "order_date", "value check failed")])
        evidence = data_evidence(GoldBinding({"ban_hang": source}), parse_readme(self.README), vocab)
        self.assertIn("order_id", evidence.bound)
        self.assertIn("order_date", evidence.candidates)
        self.assertIn("sales_channel", evidence.mentioned)
        self.assertIsNone(evidence.absence_failure(["address"]))
        self.assertIsNotNone(evidence.absence_failure(["sales_channel"]))
        self.assertIsNotNone(evidence.absence_failure([]))


class TestSchema(unittest.TestCase):
    def test_claim_variant_only_with_absent_concepts(self):
        self.assertNotIn("anyOf", answer_schema(["doanh_thu"], {}, []))
        schema = answer_schema(["doanh_thu"], {}, ["address", "supplier"])
        self.assertEqual(schema["anyOf"][1]["properties"]["needs"]["items"]["enum"], ["address", "supplier"])
        json.dumps(schema)


if __name__ == "__main__":
    unittest.main()
