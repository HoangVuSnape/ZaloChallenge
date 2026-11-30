"""Public test shards (answer-path ticket 31): split by business, resume by id, merge in source order."""

import json
import tempfile
import unittest
from pathlib import Path

from scripts.experiments.answer_path import public_shards as tool


def _write(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")


def _source(root: Path, counts: dict[str, int]) -> list[dict]:
    qs = []
    for shop, n in counts.items():
        for i in range(n):
            qs.append({"id": f"{shop}_q{i}", "business_id": shop, "question": "?", "as_of_date": "2026-01-01"})
        (root / "data" / shop).mkdir(parents=True)
        (root / "data" / shop / "orders.csv").write_text("a\n1\n", encoding="utf-8")
    qs.sort(key=lambda q: q["id"][::-1])            # source order differs from shop order
    _write(root / "questions.jsonl", qs)
    (root / "rulebook.md").write_text("# rules\n", encoding="utf-8")
    (root / "calendar.csv").write_text("date\n", encoding="utf-8")
    return qs


class TestAssign(unittest.TestCase):
    def test_balanced_and_deterministic(self):
        counts = {"a": 129, "b": 111, "c": 99, "d": 96, "e": 87, "f": 87, "g": 63, "h": 60, "i": 59,
                  "j": 57, "k": 50, "l": 41, "m": 40, "n": 21}
        shards = tool.assign_shops(counts, 2)
        loads = [sum(counts[s] for s in shard) for shard in shards]
        self.assertEqual(sum(loads), 1000)
        self.assertLessEqual(abs(loads[0] - loads[1]), 30)
        self.assertEqual(shards, tool.assign_shops(dict(reversed(list(counts.items()))), 2))
        self.assertEqual(sorted(s for shard in shards for s in shard), sorted(counts))


class TestSplitMerge(unittest.TestCase):
    def test_split_then_merge_keeps_source_order_and_later_attempt_wins(self):
        with tempfile.TemporaryDirectory() as tmp:
            src, out = Path(tmp) / "src", Path(tmp) / "out"
            qs = _source(src, {"s1": 5, "s2": 4, "s3": 2})
            plan = tool.split(src, out, 2)
            self.assertEqual(sum(s["questions"] for s in plan["shards"].values()), 11)
            for i in (1, 2):
                d = out / f"shard{i}"
                shops = set(plan["shards"][str(i)]["shops"])
                self.assertEqual({q["business_id"] for q in tool.read_jsonl(d / "questions.jsonl")}, shops)
                self.assertEqual({p.name for p in (d / "data").iterdir()}, shops)
                self.assertTrue((d / "rulebook.md").is_file() and (d / "calendar.csv").is_file())

            # shard 1 answered in two attempts (second re-answers one id), shard 2 leaves one id missing
            s1 = tool.read_jsonl(out / "shard1" / "questions.jsonl")
            s2 = tool.read_jsonl(out / "shard2" / "questions.jsonl")
            a1 = out / "shard1" / "result" / "attempt-20260101T000000Z"
            a2 = out / "shard1" / "result" / "attempt-20260101T010000Z"
            _write(a1 / "submission.jsonl", [{"id": q["id"], "type": "abstain"} for q in s1[:-1]])
            _write(a1 / "logs" / tool.LOG_FILE, [{"id": q["id"], "v": 1} for q in s1[:-1]])
            _write(a2 / "submission.jsonl", [{"id": s1[0]["id"], "type": "number", "answer": 1},
                                             {"id": s1[-1]["id"], "type": "number", "answer": 2}])
            b1 = out / "shard2" / "result" / "attempt-20260101T000000Z"
            _write(b1 / "submission.jsonl", [{"id": q["id"], "type": "unanswerable"} for q in s2[1:]])

            self.assertEqual(tool.answered_ids(out / "shard1" / "result"), {q["id"] for q in s1})
            report = tool.merge(out, src)
            merged = tool.read_jsonl(out / "merged" / "submission.jsonl")
            expected = [q["id"] for q in qs if q["id"] != s2[0]["id"]]
            self.assertEqual([r["id"] for r in merged], expected)
            self.assertEqual(report["missing"], [s2[0]["id"]])
            self.assertEqual(next(r for r in merged if r["id"] == s1[0]["id"])["answer"], 1)

    def test_split_refuses_to_overwrite_results_without_force(self):
        with tempfile.TemporaryDirectory() as tmp:
            src, out = Path(tmp) / "src", Path(tmp) / "out"
            _ = _source(src, {"s1": 2, "s2": 2})
            _ = tool.split(src, out, 2)
            (out / "shard1" / "result" / "attempt-x").mkdir(parents=True)
            with self.assertRaises(SystemExit):
                _ = tool.split(src, out, 2)
            _ = tool.split(src, out, 2, force=True)
            self.assertTrue((out / "shard1" / "result" / "attempt-x").is_dir())


    def test_gold_build_abstain_is_asked_again(self):
        with tempfile.TemporaryDirectory() as tmp:
            res = Path(tmp) / "attempt-20260101T000000Z"
            _write(res / "submission.jsonl", [{"id": "a", "type": "abstain"}, {"id": "b", "type": "abstain"},
                                              {"id": "c", "type": "number", "answer": 1}])
            _write(res / "logs" / tool.LOG_FILE, [{"id": "a", "stage": "gold_build"}, {"id": "b", "stage": "linking"},
                                                  {"id": "c", "stage": "ok"}])
            self.assertEqual(tool.answered_ids(Path(tmp)), {"b", "c"})

    def test_model_output_abstain_is_asked_again_only_when_asked(self):
        with tempfile.TemporaryDirectory() as tmp:
            res = Path(tmp) / "attempt-20260101T000000Z"
            _write(res / "submission.jsonl", [{"id": "a", "type": "abstain"}, {"id": "c", "type": "number", "answer": 1}])
            _write(res / "logs" / tool.LOG_FILE, [{"id": "a", "stage": "model_output"}, {"id": "c", "stage": "ok"}])
            self.assertEqual(tool.answered_ids(Path(tmp)), {"a", "c"})
            self.assertEqual(tool.answered_ids(Path(tmp), tool.RETRY_STAGES | {"model_output"}), {"c"})


class TestUnscoredTrace(unittest.TestCase):
    def test_tracer_without_scorer_marks_answered_and_abstain_stage(self):
        from scripts.experiments.answer_path.trace import Tracer
        with tempfile.TemporaryDirectory() as tmp:
            tracer = Tracer(Path(tmp) / "traces", {}, None, None)
            tracer({"id": "a"}, {"id": "a", "type": "number", "answer": 1}, {"code": "SELECT 1", "output": "1"})
            tracer({"id": "b"}, {"id": "b", "type": "abstain"}, {"stage": "linking"})
            trace = json.loads((Path(tmp) / "traces" / "a.json").read_text(encoding="utf-8"))
        self.assertIsNone(trace["points"])
        self.assertEqual(trace["steps"]["execute"]["sql"], "SELECT 1")
        self.assertEqual({k: v["ids"] for k, v in tracer.report()["failed_at"].items()},
                         {"answered": ["a"], "linking": ["b"]})

    def test_merge_reads_attempt_result_folder(self):
        with tempfile.TemporaryDirectory() as tmp:
            src, out = Path(tmp) / "src", Path(tmp) / "out"
            qs = _source(src, {"s1": 2})
            _ = tool.split(src, out, 1)
            res = out / "shard1" / "result" / "attempt-20260101T000000Z" / "result"
            _write(res / "submission.jsonl", [{"id": q["id"], "type": "abstain"} for q in qs])
            _write(res / "logs" / tool.LOG_FILE, [{"id": q["id"]} for q in qs])
            self.assertEqual(tool.answered_ids(out / "shard1" / "result"), {q["id"] for q in qs})
            report = tool.merge(out, src)
        self.assertEqual((report["submission_rows"], report["log_rows"], report["missing"]), (2, 2, []))


class TestCalibrate(unittest.TestCase):
    def test_low_confidence_answers_become_abstain(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            cal = out / "cal.json"
            cal.write_text(json.dumps({"version": 1, "intercept": 2.0, "features": [
                {"name": "type=unanswerable", "weight": -5.0}]}), encoding="utf-8")
            _write(out / "merged" / "submission.jsonl", [
                {"id": "a", "type": "number", "answer": 1}, {"id": "b", "type": "unanswerable"},
                {"id": "c", "type": "abstain"}])
            sig = {"link_score": 1.0}
            _write(out / "merged" / "logs" / tool.LOG_FILE, [
                {"id": "a", "signals": sig | {"answer_type": "number"}},
                {"id": "b", "signals": sig | {"answer_type": "unanswerable"}}, {"id": "c", "signals": None}])
            report = tool.calibrate(out, cal)
            rows = tool.read_jsonl(out / "merged_calibrated" / "submission.jsonl")
        self.assertEqual([r["type"] for r in rows], ["number", "abstain", "abstain"])
        self.assertEqual(report["dropped_by_type"], {"unanswerable": 1})


if __name__ == "__main__":
    unittest.main()
