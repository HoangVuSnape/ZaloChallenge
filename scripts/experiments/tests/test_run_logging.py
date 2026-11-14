"""Run logging of eval_train (scripts/experiments/answer_path/run_logging.py)."""

import io
import logging
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from datamate.runtime import run
from scripts.experiments.answer_path.run_logging import RunLogging
from tests.query_helpers import RULEBOOK
from tests.test_runtime_loop import REVENUE, SequenceModel, _fake_build, _question


class TestRunLogging(unittest.TestCase):
    def test_file_has_debug_terminal_has_info_and_a_stall_is_reported(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch("sys.stdout", new_callable=io.StringIO) as out:
            logs = RunLogging(Path(tmp), stall_s=0.3)
            logging.getLogger("datamate.query.answer").debug("prompt body")
            logging.getLogger("datamate.runtime.loop").info("question 1/1 q1")
            time.sleep(1.2)
            logs.close()
            text = (Path(tmp) / "run.log").read_text(encoding="utf-8")
            console = out.getvalue()
        self.assertIn("prompt body", text)
        self.assertIn("question 1/1 q1", text)
        self.assertIn("still waiting", text)
        self.assertIn("since: question 1/1 q1", text)
        self.assertIn("question 1/1 q1", console)
        self.assertNotIn("prompt body", console)
        # handlers are removed: later records go nowhere near the closed file
        self.assertEqual(logging.getLogger("datamate").handlers, [])

    def test_a_run_writes_every_step_of_each_question(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch("sys.stdout", new_callable=io.StringIO), \
                mock.patch("datamate.runtime.loop.build_sme_gold", _fake_build):
            data = Path(tmp) / "data"
            (data / "data").mkdir(parents=True)
            _ = (data / "rulebook.md").write_text(RULEBOOK, encoding="utf-8")
            import json
            _ = (data / "questions.jsonl").write_text(json.dumps(_question("q1", "biz_a"), ensure_ascii=False) + "\n",
                                                      encoding="utf-8")
            logs = RunLogging(Path(tmp), stall_s=60)
            _ = run(data, Path(tmp) / "result", SequenceModel([REVENUE]))
            logs.close()
            text = (Path(tmp) / "run.log").read_text(encoding="utf-8")
        for needle in ("shop 1/1 biz_a", "gold ok", "q1 step linking", "q1 step context", "q1 step model",
                       "q1 model answered", "q1 prompt 0", "q1 model output 0", "metric query", "SQL:",
                       "question 1/1 q1: 1001, stage ok"):
            self.assertIn(needle, text)


if __name__ == "__main__":
    unittest.main()
