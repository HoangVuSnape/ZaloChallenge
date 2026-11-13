"""Fixed question sets, raw vs normalised question text, and run comparison (answer_path dev tools)."""

import tempfile
import unittest
from collections import Counter
from pathlib import Path

from scripts.experiments.answer_path.compare_runs import compare
from scripts.experiments.answer_path.eval_train import read_ids, select_ids, with_normalized_text
from scripts.experiments.answer_path.pick_questions import pick

SPLIT = Path("split")
QUESTIONS = [{"id": f"q{i:02}", "business_id": f"b{i % 4}", "question": f"cau {i}"} for i in range(24)]
TYPES = {q["id"]: ("table" if i < 3 else "date" if i < 8 else "number") for i, q in enumerate(QUESTIONS)}


class TestIds(unittest.TestCase):
    def test_id_file_keeps_split_order_and_refuses_unknown_ids(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "ids.txt"
            _ = path.write_text("# header\nq05   # date\n\nq01\n", encoding="utf-8")
            ids = read_ids(path)
        self.assertEqual(ids, ["q05", "q01"])
        self.assertEqual([q["id"] for q in select_ids(QUESTIONS, ids, SPLIT)], ["q01", "q05"])
        with self.assertRaises(SystemExit):
            _ = select_ids(QUESTIONS, ["q01", "zzz"], SPLIT)

    def test_normalized_text_replaces_the_question_and_keeps_the_original(self):
        norm = [{"id": "q01", "normalized_question": "câu 1"}, {"id": "q02", "normalized_question": ""}]
        out = with_normalized_text(QUESTIONS[1:2], norm, SPLIT)
        self.assertEqual((out[0]["id"], out[0]["question"], out[0]["question_raw"]), ("q01", "câu 1", "cau 1"))
        with self.assertRaises(SystemExit):                       # empty normalized text
            _ = with_normalized_text(QUESTIONS[1:3], norm, SPLIT)


class TestPick(unittest.TestCase):
    def test_few_shops_mixed_types_differing_text_first_and_seed_fixed(self):
        differs = {q["id"]: q["id"] not in {"q00", "q04"} for q in QUESTIONS}
        ids = pick(QUESTIONS, TYPES, n=6, max_shops=2, seed=1, differs=differs)
        self.assertEqual(ids, pick(QUESTIONS, TYPES, n=6, max_shops=2, seed=1, differs=differs))
        self.assertEqual(len(ids), 6)
        shops = {next(q["business_id"] for q in QUESTIONS if q["id"] == i) for i in ids}
        self.assertLessEqual(len(shops), 2)
        self.assertEqual(set(Counter(TYPES[i] for i in ids)), {"table", "date", "number"})
        self.assertTrue(all(differs[i] for i in ids))


class TestMaterialise(unittest.TestCase):
    def test_raw_and_normalized_folders_hold_the_same_ids_and_answers(self):
        import json
        import os
        import stat

        from scripts.experiments.answer_path import make_splits as ms
        from scripts.experiments.answer_path.pick_questions import materialise

        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "split"
            (src / "data").mkdir(parents=True)
            for b in ("b0", "b1", "b2", "b3"):
                (src / "data" / b).mkdir()
            ms._write_jsonl(src / "questions.jsonl", QUESTIONS)
            ms._write_jsonl(src / "answers.jsonl", [{"id": q["id"], "type": TYPES[q["id"]]} for q in QUESTIONS])
            _ = (src / "rulebook.md").write_text("# r", encoding="utf-8")
            ids = ["q05", "q01"]
            raw = materialise(ids, src, Path(tmp) / "set" / "raw")
            norm = materialise(ids, src, Path(tmp) / "set" / "normalized", texts={"q01": "câu 1", "q05": "câu 5"})

            def read(folder, name):
                path = Path(tmp) / "set" / folder / name
                return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
            r, n = read("raw", "questions.jsonl"), read("normalized", "questions.jsonl")
            self.assertEqual([q["id"] for q in r], [q["id"] for q in n])
            self.assertEqual([q["question"] for q in r], ["cau 1", "cau 5"])
            self.assertEqual([q["question"] for q in n], ["câu 1", "câu 5"])
            self.assertEqual(read("raw", "answers.jsonl"), read("normalized", "answers.jsonl"))
            self.assertEqual((raw["question_text"], norm["question_text"]), ("question", "normalized_question"))
            self.assertEqual(sorted(p.name for p in (Path(tmp) / "set" / "raw" / "data").iterdir()), ["b1"])
            self.assertEqual(materialise(ids, src, Path(tmp) / "set" / "raw"), raw)          # rerun: checked
            with self.assertRaises(SystemExit):
                _ = materialise(["q01"], src, Path(tmp) / "set" / "x", texts={})
            for p in Path(tmp).rglob("*"):
                if p.is_file():
                    os.chmod(p, stat.S_IWRITE | stat.S_IREAD)


def _trace(qid, text, points, answer, failed_at="ok"):
    return {"id": qid, "business_id": "b", "question": text, "points": points, "failed_at": failed_at,
            "submitted": {"type": "number", "answer": answer}, "reference": {"type": "number", "answer": 1},
            "steps": {"metric_query": {"measure": "doanh_thu", "reasoning": text}}}


class TestCompare(unittest.TestCase):
    def test_winner_per_question_and_summary(self):
        a = {"q1": _trace("q1", "dthu", -1, 2, "wrong_answer"), "q2": _trace("q2", "x", 1, 1)}
        b = {"q1": _trace("q1", "doanh thu", 1, 1), "q2": _trace("q2", "x", 1, 1)}
        result = compare(a, b)
        s = result["summary"]
        self.assertEqual((s["A"]["score"], s["B"]["score"]), (0, 2))
        self.assertEqual(s["winner"], {"B": 1, "tie": 1})
        self.assertEqual((s["same_text"], s["same_query"]), (1, 2))      # reasoning is ignored
        self.assertEqual(result["rows"][0]["failed_at_a"], "wrong_answer")
        with self.assertRaises(SystemExit):
            _ = compare(a, {"q1": b["q1"]})


if __name__ == "__main__":
    unittest.main()
