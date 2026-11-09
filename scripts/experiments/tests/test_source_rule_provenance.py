import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from scripts.experiments.source_rule_model_probe import model_fingerprint, validate_inputs


class SourceRuleProvenanceTests(unittest.TestCase):
    def test_rejects_non_train_and_nonmatching_question(self):
        with self.assertRaises(ValueError):
            validate_inputs({'split': 'public_test', 'records': [{'id': 'x'}]})
        with self.assertRaises(ValueError):
            validate_inputs({'split': 'train', 'records': [{'id': 'x', 'business_id': 'x', 'raw': 'x'}]})

    def test_weight_fingerprint_rejects_unpinned_and_records_other_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            model = Path(tmp)
            (model / 'model.safetensors').write_bytes(b'known-weight')
            (model / 'tokenizer.json').write_text('{}')
            with self.assertRaises(ValueError):
                model_fingerprint(model, 'spell')
            from scripts.experiments.run_normalization_qa import sha
            with patch.dict('scripts.experiments.source_rule_model_probe.EXPECTED_WEIGHTS', {'spell': sha(model / 'model.safetensors')}):
                result = model_fingerprint(model, 'spell')
            self.assertEqual(result['candidate'], 'spell')
            self.assertEqual(result['other_model_file_sha256']['tokenizer.json'], sha(model / 'tokenizer.json'))


if __name__ == '__main__':
    unittest.main()
