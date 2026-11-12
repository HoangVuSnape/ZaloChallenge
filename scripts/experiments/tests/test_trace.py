"""Per-question traces (scripts/experiments/answer_path/trace.py)."""

import json
import tempfile
import unittest
from pathlib import Path

from scripts.experiments.answer_path.eval_train import score
from scripts.experiments.answer_path.remote_model import RemoteJsonModel, RemoteSettings
from scripts.experiments.answer_path.trace import RecordingModel, Tracer, failed_at
from scripts.experiments.tests.fake_openai_server import FakeServer


class Echo:
    def generate(self, prompt, schema):
        return '{"x": 1}'


class Broken:
    def generate(self, prompt, schema):
        raise RuntimeError("down")


class TestFailedAt(unittest.TestCase):
    def test_correct_wrong_and_abstain_stages(self):
        self.assertEqual(failed_at({"type": "number"}, {"stage": "ok"}, 1), "ok")
        self.assertEqual(failed_at({"type": "number"}, {"stage": "ok"}, -1), "wrong_answer")
        self.assertEqual(failed_at({"type": "unanswerable"}, {"stage": "unanswerable"}, -1), "wrong_unanswerable")
        self.assertEqual(failed_at({"type": "abstain"}, {"stage": "linking"}, 0), "linking")


class TestRecordingModel(unittest.TestCase):
    def test_calls_are_kept_until_drained(self):
        rec = RecordingModel(Echo())
        _ = rec.generate("p1", {"s": 1})
        outs = rec.generate_many(["p2", "p3"], [{}, {}])
        self.assertEqual([o.text for o in outs], ['{"x": 1}', '{"x": 1}'])
        calls = rec.drain()
        self.assertEqual([c["prompt"] for c in calls], ["p1", "p2", "p3"])
        self.assertEqual(calls[0]["schema"], {"s": 1})
        self.assertEqual(rec.drain(), [])

    def test_a_failed_call_is_recorded_then_raised(self):
        rec = RecordingModel(Broken())
        with self.assertRaises(RuntimeError):
            _ = rec.generate("p", {})
        self.assertIn("RuntimeError: down", rec.drain()[0]["error"])

    def test_http_exchanges_of_a_hosted_model_are_attached(self):
        with FakeServer(fail_first=1, fail_status=503) as server:
            rec = RecordingModel(RemoteJsonModel(RemoteSettings(server.url, "m", retries=1)))
            _ = rec.generate("p", {})
        http = rec.drain()[0]["http"]
        self.assertEqual([t["status"] for t in http[0]["tries"]], [503, 200])
        self.assertIn("choices", http[0]["response"])


class TestTracer(unittest.TestCase):
    def test_one_json_per_question_and_a_report_by_step(self):
        with tempfile.TemporaryDirectory() as tmp:
            rec = RecordingModel(Echo())
            _ = rec.generate("prompt of q1", {})
            refs = {"q1": {"type": "number", "answer": 5}, "q2": {"type": "number", "answer": 7}}
            tracer = Tracer(Path(tmp) / "traces", refs, score, rec)
            tracer({"id": "q1", "business_id": "b", "question": "?"}, {"type": "number", "answer": 5},
                   {"stage": "ok", "timings_ms": {"model": 12}, "elapsed_ms": 20, "code": "SELECT 5"})
            tracer({"id": "q2", "business_id": "b", "question": "?"}, {"type": "abstain"},
                   {"stage": "linking", "reason_kind": "ambiguous_entity", "elapsed_ms": 3})
            trace = json.loads((Path(tmp) / "traces" / "q1.json").read_text(encoding="utf-8"))
            report = tracer.report()
        self.assertEqual(trace["failed_at"], "ok")
        self.assertEqual(trace["steps"]["model"]["calls"][0]["prompt"], "prompt of q1")
        self.assertEqual(trace["steps"]["execute"]["sql"], "SELECT 5")
        self.assertEqual(report["failed_at"]["linking"], {"count": 1, "ids": ["q2"]})
        self.assertEqual(report["reason_kind"], {"ambiguous_entity": 1})
        self.assertEqual(report["mean_ms_per_step"]["model"], 12)


if __name__ == "__main__":
    unittest.main()
