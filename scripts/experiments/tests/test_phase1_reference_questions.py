"""Behavioral checks for question selection and raw-text offsets."""
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from typing import Any
from unittest.mock import patch

from scripts.experiments.question_preprocessing import normalize_questions as generator


class ReferenceQuestionsTests(unittest.TestCase):
    def test_every_train_business_is_selectable_in_file_order(self):
        with tempfile.TemporaryDirectory() as directory:
            train = Path(directory) / "questions.jsonl"
            rows = [{"id": f"q{i}", "business_id": f"biz_{b:03}", "question": "hello", "as_of_date": "2024-01-01"}
                    for i, b in enumerate((104, 101, 129))]
            train.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
            with patch.object(generator, "TRAIN", train), patch.object(
                    generator, "TRAIN_SHA256", hashlib.sha256(train.read_bytes()).hexdigest()):
                self.assertEqual([q["id"] for q in generator.load_questions(None, None)], ["q0", "q1", "q2"])
                self.assertEqual([q["id"] for q in generator.load_questions(["biz_129", "biz_104"], None)],
                                 ["q0", "q2"])

    def test_validate_proposal_checks_unresolved_reason(self):
        raw = "a\u00e0e\u0301"
        proposal = {"proposed_text": None, "alternatives": [], "unresolved": [{"start": 1, "end": 2, "reason": "uncertain"}]}
        self.assertEqual(generator.validate_proposal(proposal, raw), proposal)
        proposal_empty_reason = {"proposed_text": None, "alternatives": [], "unresolved": [{"start": 1, "end": 2, "reason": "   "}]}
        with self.assertRaisesRegex(ValueError, "reason cannot be empty"):
            generator.validate_proposal(proposal_empty_reason, raw)

    def test_endpoint_response_requires_completed_assistant_and_preserves_model(self):
        choice: dict[str, Any] = {"finish_reason": "stop", "message": {
            "role": "assistant",
            "content": '{"proposed_text":"Xin chào","alternatives":[],"unresolved":[]}',
        }}
        response: dict[str, Any] = {
            "model": "example/model:free",
            "choices": [choice],
        }
        raw = json.dumps(response, ensure_ascii=False).encode()
        text, model = generator.parse_response(raw)
        self.assertEqual(model, "example/model:free")
        self.assertEqual(json.loads(text)["proposed_text"], "Xin chào")
        choice["finish_reason"] = "length"
        with self.assertRaisesRegex(ValueError, "finish_reason"):
            generator.parse_response(json.dumps(response).encode())

    def test_endpoint_response_strips_markdown_fences(self):
        response = {"model": "example/model:free", "choices": [{
            "finish_reason": "stop", "message": {"role": "assistant", "content": '```json\n{"proposed_text":"A","alternatives":[],"unresolved":[]}\n```'},
        }]}
        text, _ = generator.parse_response(json.dumps(response).encode())
        self.assertEqual(json.loads(text)["proposed_text"], "A")

    def test_endpoint_rejects_duplicate_keys_and_reports_provider_errors(self):
        response = {"model": "example/model:free", "choices": [{
            "finish_reason": "stop", "message": {
                "role": "assistant",
                "content": '{"proposed_text":"A","proposed_text":"B","alternatives":[],"unresolved":[]}',
            },
        }]}
        text, _ = generator.parse_response(json.dumps(response).encode())
        with self.assertRaisesRegex(ValueError, "duplicate key"):
            json.loads(text, object_pairs_hook=generator.unique_object)
        with self.assertRaisesRegex(ValueError, "provider failure"):
            generator.parse_response(b'{"error":{"message":"provider failure"}}')


if __name__ == "__main__":
    unittest.main()
