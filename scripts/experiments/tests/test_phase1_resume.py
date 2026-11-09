"""CLI and durable artifact behavior using only synthetic train data."""
import hashlib
import http.client
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
import urllib.error
from contextlib import ExitStack, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from scripts.experiments.question_preprocessing import reference_questions as generator


FIRST = "example/first:free"
SECOND = "example/second:free"


class Response:
    def __init__(self, model, content=None):
        self.model = model
        self.content = content or '{"proposed_text":"Normalized","alternatives":[],"unresolved":[]}'

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self):
        return json.dumps({
            "model": self.model,
            "choices": [{"finish_reason": "stop", "message": {
                "role": "assistant", "content": self.content,
            }}],
        }).encode()


class FakeProvider:
    def __init__(self, failure=None):
        self.calls = []
        self.failure = failure

    def open(self, request, timeout):
        payload = json.loads(request.data)
        self.calls.append(payload)
        if self.failure:
            result = self.failure(len(self.calls), payload)
            if isinstance(result, BaseException):
                raise result
            if result is not None:
                return result
        return Response(payload["model"])


def rows(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


class Phase1ResumeTests(unittest.TestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        root = Path(self.stack.enter_context(tempfile.TemporaryDirectory()))
        self.data = root / "data"
        self.data.mkdir()
        self.output = self.data / "references"
        self.train = self.data / "train.jsonl"
        self.source = [
            {"id": "q-b", "business_id": "biz_011", "question": "Second business first", "as_of_date": "2024-01-02"},
            {"id": "holdout", "business_id": "biz_001", "question": "Reserved secret", "as_of_date": "2024-01-03"},
            {"id": "q-a", "business_id": "biz_010", "question": "First business second", "as_of_date": "2024-01-04"},
            {"id": "q-c", "business_id": "biz_011", "question": "Second business again", "as_of_date": "2024-01-05"},
        ]
        self.train.write_text("".join(json.dumps(r) + "\n" for r in self.source), encoding="utf-8")
        manifest = root / "holdout.md"
        manifest.write_text(
            'status: "reserved"\n## Purpose and selection\n'
            + "".join(f"| `biz_{n:03}` |\n" for n in range(1, 7))
            + "## Question sampling protocol\n", encoding="utf-8",
        )
        for name, value in {
            "ROOT": root, "TRAIN": self.train, "MANIFEST": manifest,
            "OUTPUT": self.output, "TRAIN_SHA256": hashlib.sha256(self.train.read_bytes()).hexdigest(),
        }.items():
            self.stack.enter_context(patch.object(generator, name, value))
        self.stack.enter_context(patch.dict(os.environ, {"OPENROUTER_API_KEY": "synthetic-key"}))
        self.provider = FakeProvider()
        self.stack.enter_context(patch.object(generator.urllib.request, "build_opener", return_value=self.provider))

    def cli(self, *args):
        with patch.object(sys, "argv", ["phase1_reference_questions", *map(str, args)]):
            return generator.main()

    def run_dir(self):
        runs = list(self.output.iterdir())
        self.assertEqual(len(runs), 1)
        return runs[0]

    def start(self, *args):
        return self.cli("--mode", "sequential", "--model", FIRST, *args)

    def test_batch_pauses_in_source_order_then_resume_continues(self):
        self.start("--batch", "2")
        run = self.run_dir()
        self.assertEqual([r["id"] for r in rows(run / "questions.jsonl")], ["q-b", "q-a"])
        self.assertEqual(json.loads((run / "run.json").read_text())["status"], "incomplete")
        self.assertEqual(len(self.provider.calls), 2)
        self.cli("--resume", run, "--batch", "1")
        self.assertEqual([r["id"] for r in rows(run / "questions.jsonl")], ["q-b", "q-a", "q-c"])
        self.assertEqual(json.loads((run / "run.json").read_text())["status"], "complete")
        self.assertEqual(len(self.provider.calls), 3)
        with self.assertRaises(SystemExit):
            self.cli("--status", run, "--batch", "1")

    def test_sequential_skips_reserved_and_retains_file_order_and_sources(self):
        self.start()
        run = self.run_dir()
        records = rows(run / "records.jsonl")
        comparisons = rows(run / "questions.jsonl")
        self.assertEqual([r["id"] for r in records], ["q-b", "q-a", "q-c"])
        self.assertEqual([r["id"] for r in comparisons], ["q-b", "q-a", "q-c"])
        self.assertEqual([r["question"] for r in comparisons], [
            "Second business first", "First business second", "Second business again",
        ])
        self.assertEqual([r["as_of_date"] for r in records], ["2024-01-02", "2024-01-04", "2024-01-05"])
        self.assertEqual([r["raw_text"] for r in records], [r["question"] for r in comparisons])
        self.assertEqual([r["business_id"] for r in records], ["biz_011", "biz_010", "biz_011"])
        self.assertEqual([r["proposed_text"] for r in records], ["Normalized"] * 3)
        self.assertEqual([r["normalized_question"] for r in comparisons], ["Normalized"] * 3)
        self.assertTrue(all(r["independent_review"] is None for r in records))
        for record in records:
            generation = record["generation"]
            self.assertTrue((run / generation["raw_response"]).is_file())
            self.assertTrue(all((run / name).is_file() for name in generation["instructions"]))
        self.assertTrue(all(r["review"]["status"] == "unreviewed" for r in records))
        self.assertTrue(all(r["generation"]["model"] == FIRST for r in records))
        self.assertEqual([p["model"] for p in self.provider.calls], [FIRST] * 3)
        self.assertNotIn("Reserved secret", json.dumps(self.provider.calls))
        self.assertEqual(json.loads((run / "run.json").read_text())["status"], "complete")

    def test_fixed_model_does_not_fallback_and_paid_model_is_rejected(self):
        self.provider.failure = lambda count, payload: urllib.error.HTTPError(
            "https://openrouter.ai/", 429, "rate limited", {}, io.BytesIO(b'{"error":"rate limit"}')
        )
        with self.assertRaises((ValueError, RuntimeError, SystemExit)):
            self.start("--limit", "1")
        self.assertEqual([p["model"] for p in self.provider.calls], [FIRST])
        with self.assertRaises((ValueError, RuntimeError, SystemExit)):
            self.cli("--mode", "sequential", "--model", "example/paid", "--limit", "1")
        self.assertEqual(len(self.provider.calls), 1)

    def test_business_selection_and_limit_preserve_original_order(self):
        self.cli("--mode", "business", "--businesses", "biz_011",
                 "--model", FIRST, "--limit", "2")
        run = self.run_dir()
        self.assertEqual([r["id"] for r in rows(run / "records.jsonl")], ["q-b", "q-c"])
        self.assertEqual([r["id"] for r in rows(run / "questions.jsonl")], ["q-b", "q-c"])
        self.assertEqual(len(self.provider.calls), 2)

    def test_business_list_order_does_not_reorder_questions(self):
        self.cli("--mode", "business", "--businesses", "biz_010", "biz_011",
                 "--model", FIRST, "--limit", "2")
        run = self.run_dir()
        self.assertEqual([r["id"] for r in rows(run / "records.jsonl")], ["q-b", "q-a"])
        self.assertEqual([r["id"] for r in rows(run / "questions.jsonl")], ["q-b", "q-a"])
        self.assertEqual(len(self.provider.calls), 2)

    def test_sample_is_reproducible_ordered_and_excludes_holdout(self):
        self.start("--sample", "2", "--seed", "42", "--output-file", "sample.jsonl")
        run = self.run_dir()
        sample = rows(run / "sample.jsonl")
        self.assertEqual([r["id"] for r in sample], ["q-a", "q-c"])
        self.assertFalse((run / "questions.jsonl").exists())
        self.assertNotIn("Reserved secret", json.dumps(self.provider.calls))
        self.provider.calls.clear()
        self.cli("--resume", run)
        self.assertEqual(rows(run / "sample.jsonl"), sample)
        self.assertEqual(self.provider.calls, [])
        with patch.dict(os.environ, {}, clear=True), redirect_stdout(io.StringIO()) as output:
            self.cli("--status", run)
        self.assertIn("complete 2/2", output.getvalue())

    def test_independent_samples_repeat_and_business_filter_applies_first(self):
        for seed, expected in (("0", ["q-b", "q-c"]), ("0", ["q-b", "q-c"]), ("42", ["q-a", "q-c"])):
            if self.output.exists():
                shutil.rmtree(self.output)
            self.start("--sample", "2", "--seed", seed)
            self.assertEqual([r["id"] for r in rows(self.run_dir() / "questions.jsonl")], expected)
        shutil.rmtree(self.output)
        self.cli("--mode", "business", "--businesses", "biz_011", "--model", FIRST,
                 "--sample", "1", "--seed", "42")
        self.assertEqual([r["id"] for r in rows(self.run_dir() / "questions.jsonl")], ["q-c"])

    def test_long_output_filename_is_usable(self):
        filename = "x" * 194 + ".jsonl"
        self.start("--limit", "1", "--output-file", filename)
        self.assertEqual([r["id"] for r in rows(self.run_dir() / filename)], ["q-b"])

    def test_sample_with_custom_output_recovers_after_interruption(self):
        self.provider.failure = lambda count, payload: KeyboardInterrupt() if count == 2 else None
        with self.assertRaises(KeyboardInterrupt):
            self.start("--sample", "2", "--seed", "42", "--output-file", "sample.jsonl")
        run = self.run_dir()
        self.assertEqual([r["id"] for r in rows(run / "sample.jsonl")], ["q-a"])
        (run / "sample.jsonl").write_text('{"id":', encoding="utf-8")
        self.provider.failure = None
        self.provider.calls.clear()
        self.cli("--resume", run)
        self.assertEqual([r["id"] for r in rows(run / "sample.jsonl")], ["q-a", "q-c"])
        self.assertEqual(len(self.provider.calls), 1)

    def test_invalid_sample_and_output_are_rejected_before_model_calls(self):
        for args in (("--sample", "4"), ("--sample", "0"), ("--seed", "4"),
                     ("--sample", "1", "--limit", "1"), ("--output-file", "../result.jsonl"),
                     ("--output-file", "records.jsonl"), ("--output-file", "RECORDS.JSONL"),
                     ("--output-file", "x" * 195 + ".jsonl")):
            with self.subTest(args=args), self.assertRaises((ValueError, SystemExit)):
                self.start(*args)
        self.assertEqual(self.provider.calls, [])

    def test_resume_repairs_torn_comparison_without_recalling_committed_record(self):
        def interrupt_second(count, payload):
            if count == 2:
                return KeyboardInterrupt()
            return None

        self.provider.failure = interrupt_second
        with self.assertRaises(KeyboardInterrupt):
            self.start()
        run = self.run_dir()
        self.assertEqual(json.loads((run / "run.json").read_text())["status"], "incomplete")
        self.assertEqual([r["id"] for r in rows(run / "records.jsonl")], ["q-b"])
        (run / "questions.jsonl").write_text('{"id":"q-b', encoding="utf-8")

        with patch.dict(os.environ, {}, clear=True), redirect_stdout(io.StringIO()) as output:
            self.cli("--status", run)
        self.assertIn("incomplete", output.getvalue().lower())
        self.assertEqual(len(self.provider.calls), 2)

        self.provider.failure = None
        self.provider.calls.clear()
        self.cli("--resume", run)
        records = rows(run / "records.jsonl")
        comparison = rows(run / "questions.jsonl")
        self.assertEqual([r["id"] for r in records], ["q-b", "q-a", "q-c"])
        self.assertEqual([r["id"] for r in comparison], ["q-b", "q-a", "q-c"])
        self.assertEqual([r["question"] for r in comparison], [r["raw_text"] for r in records])
        self.assertEqual(len(self.provider.calls), 2)
        self.assertNotIn("Second business first", json.dumps(self.provider.calls))
        self.assertEqual(json.loads((run / "run.json").read_text())["status"], "complete")

    def test_ordered_models_fallback_on_rate_limit_or_invalid_output(self):
        for failure in ("rate_limit", "unavailable", "invalid_output", "partial_response", "partial_error"):
            with self.subTest(failure=failure):
                # Separate runs share only the synthetic input, never output artifacts.
                if self.output.exists():
                    shutil.rmtree(self.output)
                self.provider.calls.clear()

                def fail_first(count, payload):
                    if count != 1:
                        return None
                    if failure == "rate_limit":
                        return urllib.error.HTTPError("https://openrouter.ai/", 429, "rate limited", {}, io.BytesIO(b'{"error":"rate limit"}'))
                    if failure == "unavailable":
                        return urllib.error.HTTPError("https://openrouter.ai/", 404, "model unavailable", {}, io.BytesIO(b'{}'))
                    if failure == "partial_response":
                        return http.client.IncompleteRead(b"partial", 4)
                    if failure == "partial_error":
                        class BrokenBody(io.BytesIO):
                            def read(self, *args):
                                raise http.client.IncompleteRead(b"partial", 4)
                        return urllib.error.HTTPError("https://openrouter.ai/", 429, "rate limited", {}, BrokenBody())
                    return Response(payload["model"], '{"proposed_text":')

                self.provider.failure = fail_first
                self.cli("--mode", "sequential", "--models", FIRST, SECOND, "--limit", "1")
                run = self.run_dir()
                self.assertEqual([p["model"] for p in self.provider.calls], [FIRST, SECOND])
                record = rows(run / "records.jsonl")[0]
                self.assertEqual(record["generation"]["model"], SECOND)
                self.assertEqual(record["generation"]["requested_model"], SECOND)
                attempts = [json.loads(p.read_text()) for p in run.glob("*.request.json")]
                self.assertEqual([a["model"] for a in attempts].count(FIRST), 1)
                self.assertEqual([a["model"] for a in attempts].count(SECOND), 1)
                self.assertEqual(len(list(run.glob("*.response.json"))), 2)
                log = [json.loads(p.read_text()) for p in sorted(run.glob("*.attempt-*.json")) if p.name.endswith(("0001.json", "0002.json"))]
                self.assertEqual([entry["status"] for entry in log], ["failed", "succeeded"])
                if failure in ("rate_limit", "unavailable"):
                    self.assertEqual(log[0]["http_status"], 429 if failure == "rate_limit" else 404)
                if failure in ("partial_response", "partial_error"):
                    self.assertEqual((run / "000000.attempt-0001.response.json").read_bytes(), b"partial")

    def test_status_reports_repair_when_final_comparison_is_missing(self):
        self.start("--limit", "1")
        run = self.run_dir()
        (run / "questions.jsonl").unlink()
        with patch.dict(os.environ, {}, clear=True), redirect_stdout(io.StringIO()) as output:
            self.cli("--status", run)
        self.assertIn("repair-needed 1/1", output.getvalue())
        self.provider.calls.clear()
        self.cli("--resume", run)
        self.assertEqual(len(self.provider.calls), 0)
        self.assertEqual([r["id"] for r in rows(run / "questions.jsonl")], ["q-b"])

    def test_resume_rejects_changed_input_and_outside_run_path(self):
        self.provider.failure = lambda count, payload: KeyboardInterrupt() if count == 2 else None
        with self.assertRaises(KeyboardInterrupt):
            self.start()
        run = self.run_dir()
        outside = self.data.parent / "copied-run"
        shutil.copytree(run, outside)
        before = len(self.provider.calls)
        with self.assertRaises((ValueError, RuntimeError, SystemExit)):
            self.cli("--resume", outside)
        self.train.write_text(self.train.read_text(encoding="utf-8") + "\n", encoding="utf-8")
        with self.assertRaises((ValueError, RuntimeError, SystemExit)):
            self.cli("--resume", run)
        self.assertEqual(len(self.provider.calls), before)


if __name__ == "__main__":
    unittest.main()
