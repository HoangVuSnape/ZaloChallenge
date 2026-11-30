"""Runtime loop (answer-path ticket 11) and self-consistency / soft abstain (ticket 13), with fake models.

The shop gold is the synthetic gold of ``test_query_metric_path`` (March 2025 revenue 1001, 2 orders);
``build_sme_gold`` is replaced so no raw shop files are needed. biz_a builds, biz_b fails to build.
"""

from __future__ import annotations

import datetime as dt
import json
import tempfile
import types
import unittest
from pathlib import Path
from typing import Any
from unittest import mock

from datamate.query import FewShotExample, FewShotPool, answer_question
from datamate.runtime import Calibrator, RunSettings, run
from datamate.runtime.loop import LOG_FILE, RUN_FILE, SUBMISSION
from tests.query_helpers import RULEBOOK, query
from tests.test_query_metric_path import AS_OF, MARCH, gold

REVENUE = json.dumps(query("doanh_thu", MARCH), ensure_ascii=False)
ORDERS = json.dumps(query("so_don", MARCH), ensure_ascii=False)
LOG_KEYS = {"id", "answer", "elapsed_ms", "thinking", "code", "output"}


class SequenceModel:
    """Answers with ``outputs`` in call order; an ``Exception`` instance is raised instead of returned."""

    def __init__(self, outputs: list[str | Exception], on_call=None) -> None:
        self.outputs = list(outputs)
        self.calls = 0
        self.on_call = on_call

    def generate(self, prompt: str, schema: Any) -> str:
        out = self.outputs[min(self.calls, len(self.outputs) - 1)]
        self.calls += 1
        if self.on_call is not None:
            self.on_call()
        if isinstance(out, Exception):
            raise out
        return out


def _question(qid: str, biz: str) -> dict[str, str]:
    return {"id": qid, "business_id": biz, "question": "Doanh thu tháng 3 năm 2025 là bao nhiêu?",
            "as_of_date": AS_OF.isoformat()}


def _fake_build(folder: Path, catalogs: Any):
    if folder.name == "biz_b":
        raise ValueError("unreadable workbook")
    return gold()


def _read(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


class RunCase(unittest.TestCase):
    data: Path = Path()      # set per test in setUp
    result: Path = Path()

    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.data, self.result = Path(tmp.name) / "data", Path(tmp.name) / "result"
        (self.data / "data").mkdir(parents=True)
        _ = (self.data / "rulebook.md").write_text(RULEBOOK, encoding="utf-8")
        patcher = mock.patch("datamate.runtime.loop.build_sme_gold", _fake_build)
        _ = patcher.start()
        self.addCleanup(patcher.stop)

    def write_questions(self, questions: list[dict[str, str]]) -> None:
        text = "".join(json.dumps(q, ensure_ascii=False) + "\n" for q in questions)
        _ = (self.data / "questions.jsonl").write_text(text, encoding="utf-8")

    def outputs(self) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        return _read(self.result / SUBMISSION), _read(self.result / "logs" / LOG_FILE)


class TestRunLoop(RunCase):
    def test_one_line_and_one_log_per_question_in_order_and_an_error_only_abstains_its_question(self):
        self.write_questions([_question("q1", "biz_a"), _question("q2", "biz_a"), _question("q3", "biz_a")])
        model = SequenceModel([REVENUE, RuntimeError("engine died"), REVENUE])
        summary = run(self.data, self.result, model)
        subs, logs = self.outputs()
        self.assertEqual([s["id"] for s in subs], ["q1", "q2", "q3"])
        self.assertEqual(subs[0], {"id": "q1", "type": "number", "answer": 1001})
        self.assertEqual(subs[1], {"id": "q2", "type": "abstain"})
        self.assertEqual(subs[2], {"id": "q3", "type": "number", "answer": 1001})
        self.assertIn("RuntimeError", logs[1]["reason"])
        self.assertEqual([log["stage"] for log in logs], ["ok", "model_call", "ok"])
        self.assertEqual(set(logs[0]["timings_ms"]), {"linking", "context", "model", "execute"})
        for sub, log in zip(subs, logs, strict=True):
            self.assertLessEqual(LOG_KEYS, set(log))
            self.assertEqual(log["answer"], sub)
            self.assertIs(type(log["elapsed_ms"]), int)
        self.assertIn("SELECT", logs[0]["code"])
        self.assertEqual(logs[0]["thinking"], "r")
        self.assertIn("shop_build_ms", logs[0])
        self.assertEqual(summary["answers"], {"number": 2, "abstain": 1})
        self.assertTrue((self.result / "logs" / RUN_FILE).exists())

    def test_a_shop_whose_gold_fails_abstains_all_its_questions_and_the_others_still_run(self):
        self.write_questions([_question("q1", "biz_b"), _question("q2", "biz_a"), _question("q3", "biz_b")])
        run(self.data, self.result, SequenceModel([REVENUE]))
        subs, logs = self.outputs()
        # grouped by shop in order of first appearance, file order inside a shop
        self.assertEqual([s["id"] for s in subs], ["q1", "q3", "q2"])
        self.assertEqual([s["type"] for s in subs], ["abstain", "abstain", "number"])
        self.assertTrue(logs[0]["reason"].startswith("gold_build_failed: ValueError"))
        self.assertEqual([log["stage"] for log in logs], ["gold_build", "gold_build", "ok"])

    def test_close_to_the_deadline_every_remaining_question_abstains(self):
        clock = [0.0]

        def tick() -> None:                 # each generation takes 100 s of wall clock
            clock[0] += 100.0

        fake_time = types.SimpleNamespace(monotonic=lambda: clock[0], perf_counter=lambda: clock[0])
        self.write_questions([_question(f"q{i}", "biz_a") for i in range(1, 5)])
        settings = RunSettings(deadline_s=250.0, reserve_s=60.0)
        with mock.patch("datamate.runtime.loop.time", fake_time):
            run(self.data, self.result, SequenceModel([REVENUE], on_call=tick), settings=settings, started=0.0)
        subs, logs = self.outputs()
        # q1 at t=0 and q2 at t=100 run; at t=200 only 50 s < 60 s remain
        self.assertEqual([s["type"] for s in subs], ["number", "number", "abstain", "abstain"])
        self.assertTrue(logs[2]["reason"].startswith("deadline"))

    def test_calibrator_turns_a_low_confidence_answer_into_abstain_and_keeps_it_in_the_log(self):
        self.write_questions([_question("q1", "biz_a")])
        run(self.data, self.result, SequenceModel([REVENUE]), calibrator=Calibrator(-3.0, ()))
        subs, logs = self.outputs()
        self.assertEqual(subs, [{"id": "q1", "type": "abstain"}])
        self.assertEqual(logs[0]["answer_raw"], {"id": "q1", "type": "number", "answer": 1001})
        self.assertLess(logs[0]["calibrated_p"], 0.5)
        self.assertTrue(logs[0]["reason"].startswith("low_confidence"))

    def test_calibrator_keeps_a_confident_answer(self):
        self.write_questions([_question("q1", "biz_a")])
        run(self.data, self.result, SequenceModel([REVENUE]), calibrator=Calibrator(3.0, ()))
        subs, _ = self.outputs()
        self.assertEqual(subs, [{"id": "q1", "type": "number", "answer": 1001}])


POOL = FewShotPool([
    FewShotExample(f"t{i}", "biz_x", f"Doanh thu tháng {i} là bao nhiêu?", query("doanh_thu", MARCH))
    for i in range(1, 4)])


class TestSelfConsistency(unittest.TestCase):
    def ask(self, model, *, k, pool=None, normalized=None):
        return answer_question("q", "Doanh thu tháng 3 năm 2025 là bao nhiêu?", AS_OF, gold(), RULEBOOK, None, model,
                               pool=pool, k=k, normalized_question=normalized)

    def test_k1_is_off(self):
        model = SequenceModel([REVENUE])
        result = self.ask(model, k=1, pool=POOL)
        self.assertEqual(model.calls, 1)
        self.assertEqual(result.log["signals"]["variants"], 1)
        self.assertEqual(result.log["thinking"], "r")
        # the wording asks for a number and the answer is one
        self.assertEqual((result.log["signals"]["regex_agrees"], result.log["signals"]["regex_disagrees"]),
                         (True, False))

    def test_identical_prompts_are_generated_once(self):
        model = SequenceModel([REVENUE])
        result = self.ask(model, k=3)                      # no pool, no normalised text: one distinct prompt
        self.assertEqual(model.calls, 1)
        self.assertEqual(result.log["signals"]["agreement"], 1.0)

    def test_votes_by_executed_answer(self):
        model = SequenceModel([ORDERS, REVENUE, REVENUE])
        result = self.ask(model, k=3, pool=POOL)
        self.assertEqual(model.calls, 3)
        self.assertEqual(result.answer.submission("q"), {"id": "q", "type": "number", "answer": 1001})
        signals = result.log["signals"]
        self.assertEqual((signals["variants"], signals["agreement"]), (3, 0.6667))
        self.assertEqual(len(result.log["thinking"]), 3)
        self.assertEqual([a["answer"]["answer"] for a in result.log["attempts"]], [2, 1001, 1001])

    def test_failed_generations_do_not_vote(self):
        model = SequenceModel(["not json", REVENUE, "not json"])
        result = self.ask(model, k=3, pool=POOL)
        self.assertEqual(result.answer.type, "number")
        self.assertEqual(result.log["signals"]["agreement"], 0.3333)

    def test_odd_variants_read_the_raw_question(self):
        model = SequenceModel([REVENUE])
        _ = self.ask(model, k=2, normalized="doanh thu thang 3 nam 2025")
        self.assertEqual(model.calls, 2)


if __name__ == "__main__":
    unittest.main()
