"""Behavioral checks for reference isolation and raw-text offsets."""
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts.experiments import phase1_reference_questions as generator


class ReferenceQuestionsTests(unittest.TestCase):
    def test_reserved_business_is_rejected_before_generation(self):
        with tempfile.TemporaryDirectory() as directory:
            manifest = Path(directory) / "holdout.md"
            manifest.write_text(
                'status: "reserved"\n## Purpose and selection\n'
                + ''.join(f'| `biz_{i:03}` |\n' for i in range(1, 7))
                + '## Question sampling protocol\n', encoding="utf-8"
            )
            train = Path(directory) / "questions.jsonl"
            train.write_text(json.dumps({"id": "q1", "business_id": "biz_001", "question": "hello"}), encoding="utf-8")
            with patch.object(generator, "MANIFEST", manifest), patch.object(generator, "TRAIN", train), patch.object(generator, "TRAIN_SHA256", hashlib.sha256(train.read_bytes()).hexdigest()):
                with self.assertRaisesRegex(ValueError, "reserved business"):
                    generator.load_questions(["biz_001"], None)

    def test_unresolved_offsets_index_unicode_code_points(self):
        raw = "a😀e\u0301"
        proposal = {"proposed_text": None, "alternatives": [], "unresolved": [{"start": 1, "end": 2, "reason": "uncertain"}]}
        self.assertEqual(generator.validate_proposal(proposal, raw), proposal)
        proposal = {"proposed_text": None, "alternatives": [], "unresolved": [{"start": 1, "end": 5, "reason": "uncertain"}]}
        with self.assertRaisesRegex(ValueError, "code points"):
            generator.validate_proposal(proposal, raw)


if __name__ == "__main__":
    unittest.main()
