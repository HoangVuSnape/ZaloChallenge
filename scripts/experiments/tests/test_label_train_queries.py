"""Train labelling tool (answer-path ticket 09): matching rules, candidates, flags, provenance guard."""

import datetime as dt
import tempfile
import unittest
from pathlib import Path

from scripts.experiments.answer_path import label_train_queries as tool
from tests.query_helpers import RULEBOOK, sme_gold

ORDERS = """
CREATE TABLE gold_order AS SELECT * FROM (VALUES
  ('A', DATE '2025-03-01', TIMESTAMP '2025-03-01 09:00:00', 'An',   'tien mat', 'Hoàn thành', 'hoan_thanh', 300),
  ('B', DATE '2025-03-02', TIMESTAMP '2025-03-02 15:00:00', 'Bình', 'tien mat', 'Hoàn thành', 'hoan_thanh', 200)
) t(order_id, order_date, order_datetime, customer_name, payment_method, status_raw, status, order_goods_amount)
"""
AS_OF = dt.date(2025, 3, 10)
MAR = {"kind": "month", "month": 3, "year": 2025}


def mq(measure="doanh_thu", time=MAR, filters=()):
    return {"reasoning": "r", "measure": measure, "filters": list(filters), "value_filters": [], "time": time,
            "group_by": None, "output": "value", "k": None, "compare": None, "having": None, "trend": None}


class TestAnswerMatches(unittest.TestCase):
    def test_evaluation_rules(self):
        m = tool.answer_matches
        self.assertTrue(m({"type": "number", "answer": 500}, {"type": "number", "answer": 500.0}))
        self.assertFalse(m({"type": "number", "answer": 501}, {"type": "number", "answer": 500}))
        self.assertTrue(m({"type": "percent", "answer": -12.454}, {"type": "percent", "answer": -12.45}))
        self.assertFalse(m({"type": "percent", "answer": 12.45}, {"type": "number", "answer": 12.45}))
        # string: NFC, lowercase, punctuation to spaces; diacritics kept; aliases accepted
        self.assertTrue(m({"type": "string", "answer": "STING  dâu-330ml"}, {"type": "string", "answer": "Sting dâu 330ml"}))
        self.assertFalse(m({"type": "string", "answer": "Sting dau 330ml"}, {"type": "string", "answer": "Sting dâu 330ml"}))
        self.assertTrue(m({"type": "string", "answer": "SP0042"},
                          {"type": "string", "answer": "Sting dâu 330ml", "alias": ["sp0042"]}))
        self.assertTrue(m({"type": "date", "answer": "2025-09"}, {"type": "date", "answer": "2025-09"}))
        self.assertTrue(m({"type": "boolean", "answer": True}, {"type": "boolean", "answer": True}))
        self.assertFalse(m({"type": "boolean", "answer": 1}, {"type": "boolean", "answer": True}))
        self.assertTrue(m({"type": "list", "answer": ["a", "b"]}, {"type": "list", "answer": ["A", "b"]}))
        self.assertFalse(m({"type": "list", "answer": ["b", "a"]}, {"type": "list", "answer": ["a", "b"]}))
        table = {"type": "table", "answer": {"columns": ["Khách", "Nợ"], "rows": [["An", 5], ["Bình", 3]]}}
        swapped = {"type": "table", "answer": {"columns": ["nợ", "khách"], "rows": [[3, "Bình"], [5, "an"]]}}
        self.assertTrue(m(swapped, table))
        self.assertTrue(m({"type": "unanswerable"}, {"type": "unanswerable"}))
        self.assertFalse(m({"type": "abstain"}, {"type": "abstain"}))


class TestCandidates(unittest.TestCase):
    def test_parse_candidates(self):
        self.assertEqual(tool.parse_candidates('{"candidates": [1, 2, 3, 4]}', 3), [1, 2, 3])
        self.assertEqual(tool.parse_candidates('noise {"candidates": [5]} tail', 3), [5])
        self.assertEqual(tool.parse_candidates("[7, 8]", 3), [7, 8])
        self.assertEqual(tool.parse_candidates("not json", 3), [])


class TestLabelQuestion(unittest.TestCase):
    def setUp(self):
        self.gold = sme_gold([ORDERS], {"gold_order"})

    def label(self, reference, candidates, question_biz="biz_999"):
        q = {"id": "q1", "business_id": question_biz}
        return tool.label_question(
            q, reference, candidates, lambda c: tool.run_candidate(c, self.gold, AS_OF, RULEBOOK, None))

    def test_only_matching_candidates_become_labels(self):
        record = self.label({"type": "number", "answer": 500}, [mq("so_don"), mq()])
        self.assertEqual(record["labels"], [mq()])
        self.assertNotIn("flag", record)
        self.assertFalse(record["holdout"])
        self.assertTrue(self.label({"type": "number", "answer": 500}, [mq()], "biz_117")["holdout"])

    def test_flags(self):
        wrong_value = self.label({"type": "number", "answer": 999}, [mq()])
        self.assertEqual(wrong_value["flag"], tool.FLAG_GOLD)
        not_linked = self.label({"type": "number", "answer": 300},
                                [mq(filters=[{"dimension": "khach_hang", "value": "Chi"}])])
        self.assertEqual(not_linked["flag"], tool.FLAG_LINK)
        missing = self.label({"type": "number", "answer": 3}, [mq("so_luong_ton"), "garbage"])
        self.assertEqual(missing["flag"], tool.FLAG_CATALOG)
        self.assertEqual(self.label({"type": "number", "answer": 3}, [])["flag"], tool.FLAG_CATALOG)

    def test_out_of_data_period_matches_an_unanswerable_reference(self):
        feb = mq(time={"kind": "month", "month": 2, "year": 2025})
        self.assertEqual(self.label({"type": "unanswerable"}, [feb])["labels"], [feb])


class TestPromptAndGuards(unittest.TestCase):
    def test_prompt_holds_catalog_candidates_and_question(self):
        gold = sme_gold([ORDERS], {"gold_order"})
        prompt = tool.build_prompt("doanh thu của An tháng 3", AS_OF, gold, 3)
        self.assertIn("doanh_thu", prompt)
        self.assertIn("khach_hang: An", prompt)
        self.assertIn("tối đa 3 ứng viên", prompt)
        self.assertTrue(prompt.endswith("Câu hỏi: doanh thu của An tháng 3"))

    def test_only_a_split_with_answers_is_read(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / "questions.jsonl").write_text("", encoding="utf-8")
            with self.assertRaises(SystemExit):
                tool.split_dir(folder)
            (folder / "answers.jsonl").write_text("", encoding="utf-8")
            self.assertEqual(tool.split_dir(folder), folder)

    def test_summary_counts_by_business_and_type(self):
        records = [{"business_id": "b1", "answer_type": "number", "labels": [1]},
                   {"business_id": "b1", "answer_type": "string", "labels": [], "flag": tool.FLAG_LINK}]
        summary = tool.summarize(records)
        self.assertEqual((summary["questions"], summary["labelled"]), (2, 1))
        self.assertEqual(summary["flags"], {tool.FLAG_LINK: 1})
        self.assertEqual(summary["by_business"], {"b1": {"labelled": 1, "flagged": 1}})


if __name__ == "__main__":
    unittest.main()
