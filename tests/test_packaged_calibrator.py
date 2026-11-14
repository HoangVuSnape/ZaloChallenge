"""Packaged calibrator (answer-path ticket 32): loads, and abstains on a weak ``unanswerable``.

Fitted on train only (``fit_calibrator.py``). The signals below are typical of the train run it was fitted
on: a confident number answer is kept; ``unanswerable`` (correct only 4/21 times on train) is not.
"""

import unittest
from pathlib import Path

import datamate
from datamate.runtime import Calibrator

PACKAGED = Path(datamate.__file__).parent / "resources" / "answer_path" / "calibrator.json"
SIGNALS = {"k": 1, "variants": 1, "agreement": 1.0, "link_score": 1.0, "mean_logprob": -0.1,
           "regex_agrees": True, "regex_disagrees": False}


class TestPackagedCalibrator(unittest.TestCase):
    cal: Calibrator = Calibrator.load(PACKAGED)

    def test_fitted_on_train_only(self):
        meta = dict(self.cal.meta or {})
        self.assertTrue(meta.get("holdout_excluded"))
        self.assertIn("answer_path_eval", str(meta.get("eval_run")))
        self.assertEqual(self.cal.threshold, 0.5)

    def test_keeps_a_confident_number(self):
        keep, _ = self.cal.keeps(SIGNALS | {"answer_type": "number"})
        self.assertTrue(keep)

    def test_abstains_on_unanswerable(self):
        keep, p = self.cal.keeps(SIGNALS | {"answer_type": "unanswerable", "regex_agrees": False})
        self.assertFalse(keep, p)


if __name__ == "__main__":
    unittest.main()
