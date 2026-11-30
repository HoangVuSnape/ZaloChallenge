"""Packaged calibrator (answer-path tickets 32, 38): loads, keeps confident answers, abstains on weak ones.

Refitted on the full train run only (``refit_calibrator.py``), validated leave-one-business-out, threshold
chosen by a fixed rule (best 25th percentile of per-shop PA, ties to the higher threshold). The signals below
are typical of that run (median ``mean_logprob`` about -0.01, median ``few_shot_top`` about 0.48).
"""

import unittest
from pathlib import Path

import datamate
from datamate.runtime import Calibrator

PACKAGED = Path(datamate.__file__).parent / "resources" / "answer_path" / "calibrator.json"
SIGNALS = {"k": 1, "variants": 1, "agreement": 1.0, "link_score": 1.0, "mean_logprob": -0.01,
           "regex_agrees": True, "regex_disagrees": False, "few_shot_top": 0.48}


class TestPackagedCalibrator(unittest.TestCase):
    cal: Calibrator = Calibrator.load(PACKAGED)

    def test_fitted_on_train_only_by_shop(self):
        meta = dict(self.cal.meta or {})
        self.assertIn("train_shards", str(meta.get("eval_run")))
        self.assertEqual(meta.get("validation"), "leave-one-business-out")
        self.assertIn("threshold_rule", meta)
        self.assertGreaterEqual(self.cal.threshold, 0.5)

    def test_keeps_a_confident_number(self):
        keep, _ = self.cal.keeps(SIGNALS | {"answer_type": "number"})
        self.assertTrue(keep)

    def test_abstains_on_a_weak_unanswerable(self):
        weak = SIGNALS | {"answer_type": "unanswerable", "regex_agrees": False, "mean_logprob": -0.1,
                          "few_shot_top": 0.2}
        keep, p = self.cal.keeps(weak)
        self.assertFalse(keep, p)

    def test_unfamiliar_question_is_less_trusted(self):
        familiar = self.cal.probability(SIGNALS | {"answer_type": "number", "few_shot_top": 0.8})
        unfamiliar = self.cal.probability(SIGNALS | {"answer_type": "number", "few_shot_top": 0.05})
        self.assertLess(unfamiliar, familiar)

    def test_missing_logprob_is_not_read_as_most_confident(self):
        default = next(f.default for f in self.cal.features if f.name == "mean_logprob")
        self.assertLess(default, 0.0)


if __name__ == "__main__":
    unittest.main()
