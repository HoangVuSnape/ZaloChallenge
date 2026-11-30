"""Context-gap loop (answer-path ticket 51), through ``answer_question`` on the synthetic shop of
``test_query_entities_ranking`` (March 2025: Bánh mì 50000; by customer Anh Tuấn 105000, Chị Lan 85000).

After the vote, code reads the failure the validator or the executor already produced, decides what
context the model lacked, adds it with an existing step (relaxed entity linking, or the validator's own
message as feedback) and asks once more. Doubts that more context cannot clear stay an abstain.
"""

import json
import unittest

from datamate.query import RefineParams, answer_question
from tests.query_helpers import RULEBOOK
from tests.test_query_entities_ranking import AS_OF, GOLD, MARCH, mq


class Script:
    """Answers with ``outputs`` in call order (the last one repeats); records every prompt."""

    def __init__(self, *outputs) -> None:
        self.outputs = [o if isinstance(o, (str, Exception)) else json.dumps(o, ensure_ascii=False) for o in outputs]
        self.prompts: list[str] = []

    def generate(self, prompt, schema):
        self.prompts.append(prompt)
        out = self.outputs[min(len(self.prompts) - 1, len(self.outputs) - 1)]
        if isinstance(out, Exception):
            raise out
        return out


BANH_MI = mq("doanh_thu", filters=[{"dimension": "mat_hang", "value": "Bánh mì"}])


def ask(question, model, **kw):
    kw.setdefault("refine", RefineParams())   # answer_question leaves the loop off unless asked
    return answer_question("q", question, AS_OF, GOLD, RULEBOOK, None, model, **kw)


class TestRelink(unittest.TestCase):
    def test_a_value_linking_missed_is_found_by_relaxed_linking_and_answered(self):
        # "banh" scores 0.69 for Bánh mì: below the 0.7 threshold, so the first prompt has no candidate
        model = Script(BANH_MI)
        result = ask("doanh thu banh tháng 3 2025", model)
        self.assertEqual((result.answer.type, result.answer.value), ("number", 50000))
        self.assertEqual(len(model.prompts), 2)
        self.assertNotIn("Bánh mì (", model.prompts[0])
        self.assertIn("Bánh mì (0.69", model.prompts[1])
        self.assertEqual([r["gap"] for r in result.log["refine"]], ["entity_not_linked"])
        self.assertEqual(result.log["signals"]["refine_rounds"], 1)
        self.assertLess(result.log["signals"]["link_score"], 0.7)

    def test_a_value_the_question_never_names_is_not_invented(self):
        model = Script(BANH_MI)
        result = ask("doanh thu tháng 3 2025", model)
        self.assertEqual(result.answer.type, "abstain")
        self.assertEqual(len(model.prompts), 1)
        self.assertEqual(result.log["refine"][0]["action"], "stop: no grounded candidate")
        self.assertEqual(result.log["stage"], "linking")

    def test_a_relaxed_value_with_a_rival_just_below_the_threshold_abstains(self):
        # "sting ... tháng 3": written when Sting dâu 330ml scored 0.61 and Sting dâu 500ml 0.54 (a rival
        # under the relaxed 0.55). Linking on feat scores "sting" lower, so relink now finds no candidate at
        # all; either way the loop must stop without picking one reading (answer-path 48: the close-rival
        # path needs a new fixture).
        model = Script(mq("doanh_thu", filters=[{"dimension": "mat_hang", "value": "Sting dâu 330ml"}]))
        result = ask("doanh thu sting tháng 3 2025", model)
        self.assertEqual(result.answer.type, "abstain")
        self.assertEqual(len(model.prompts), 1)
        self.assertRegex(result.log["refine"][0]["action"], r"^stop: (close rival|no grounded candidate)")


class TestFeedback(unittest.TestCase):
    BAD_TIME = mq("doanh_thu", time={"kind": "month", "month": 13, "year": 2025})

    def test_the_validator_message_is_shown_and_a_fixed_query_is_answered(self):
        model = Script(self.BAD_TIME, mq("so_don", time=MARCH))
        result = ask("tháng 3 2025 có bao nhiêu đơn", model)
        self.assertEqual((result.answer.type, result.answer.value), ("number", 4))
        self.assertIn("invalid_time_label", model.prompts[1])
        self.assertIn('"month": 13', model.prompts[1])
        self.assertTrue(model.prompts[1].rstrip().endswith("Câu hỏi: tháng 3 2025 có bao nhiêu đơn"))

    def test_the_same_gap_twice_ends_the_loop(self):
        model = Script(self.BAD_TIME)
        result = ask("tháng 3 2025 có bao nhiêu đơn", model, refine=RefineParams(max_rounds=5))
        self.assertEqual(result.answer.type, "abstain")
        self.assertEqual(len(model.prompts), 2)
        self.assertEqual(result.log["refine"][-1]["action"], "stop: same gap again")

    def test_rounds_are_bounded_and_zero_turns_the_loop_off(self):
        for rounds, calls in ((0, 1), (1, 2)):
            with self.subTest(rounds=rounds):
                model = Script(self.BAD_TIME, mq("doanh_thu", time={"kind": "nope"}), mq("so_don", time=MARCH))
                result = ask("tháng 3 2025 có bao nhiêu đơn", model, refine=RefineParams(max_rounds=rounds))
                self.assertEqual(result.answer.type, "abstain")
                self.assertEqual(len(model.prompts), calls)

    def test_failures_more_context_cannot_fix_are_not_retried(self):
        model = Script(RuntimeError("engine down"))
        result = ask("tháng 3 2025 có bao nhiêu đơn", model)
        self.assertEqual(result.log["reason_kind"], "model_error")
        self.assertEqual(len(model.prompts), 1)
        self.assertEqual(result.log["refine"], [])


class TestAnswerShape(unittest.TestCase):
    QUESTION = "khách hàng nào mua nhiều nhất tháng 3 2025"
    TOTAL = mq("doanh_thu")
    ARGMAX = mq("doanh_thu", group_by={"dimension": "khach_hang"}, output="argmax")

    def test_an_answer_of_the_wrong_shape_is_asked_again_and_replaced(self):
        model = Script(self.TOTAL, self.ARGMAX)
        result = ask(self.QUESTION, model)
        self.assertEqual((result.answer.type, result.answer.value), ("string", "Anh Tuấn"))
        self.assertIn("string", model.prompts[1])
        self.assertEqual(result.log["refine"][0]["gap"], "answer_shape")

    def test_a_retry_that_does_not_fix_the_shape_keeps_the_first_answer(self):
        model = Script(self.TOTAL, mq("so_don"))
        result = ask(self.QUESTION, model)
        # the loop keeps the first answer; the type gate (answer-path 45) then rejects a number for "khách
        # hàng nào", so the question abstains instead of scoring -1
        self.assertEqual(result.answer.type, "abstain")
        self.assertTrue(result.log["reason"].startswith("gate_rejected"))
        self.assertEqual(result.log["refine"][0]["action"], "kept the first answer")
        self.assertEqual(result.log["signals"]["refine_rounds"], 0)


if __name__ == "__main__":
    unittest.main()
