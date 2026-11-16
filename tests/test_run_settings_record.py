"""RunSettings.record() must not copy the model behind ``count_tokens``.

Regression (answer-path 17, first real-GPU run): ``asdict(self.context)`` deep-copied every field
before ``count_tokens`` was dropped, and ``count_tokens`` is a bound method of ``VllmJsonModel``, so
the copy reached the vLLM engine and failed with "cannot pickle 'msgspec.msgpack.Encoder' object"
before the first question was answered.
"""

from __future__ import annotations

import json
import threading
import unittest

from datamate.query import ContextParams
from datamate.runtime.loop import RunSettings


class _Unpicklable:
    def __init__(self) -> None:
        self._lock = threading.Lock()      # like the engine's encoder: deepcopy/pickle raise TypeError

    def count_tokens(self, text: str) -> int:
        return len(text)


class RunSettingsRecordTest(unittest.TestCase):
    def test_record_skips_count_tokens_without_copying_it(self) -> None:
        model = _Unpicklable()
        settings = RunSettings(context=ContextParams(token_budget=123, count_tokens=model.count_tokens))
        record = settings.record()
        self.assertNotIn("count_tokens", record["context"])
        self.assertEqual(record["context"]["token_budget"], 123)
        json.dumps(record)                 # run.json must stay serialisable


if __name__ == "__main__":
    unittest.main()
