"""Abstain Decision Framework for Penalized Accuracy PA = (Correct - Wrong) / N."""

from dataclasses import dataclass
from enum import Enum
from typing import Any, Dict, Optional, Tuple


class ActionType(str, Enum):
    """Actions under the DataMate evaluation protocol."""
    ANSWER = "answer"
    UNANSWERABLE = "unanswerable"
    ABSTAIN = "abstain"


@dataclass
class DecisionResult:
    """Outcome of an abstention evaluation."""
    action: ActionType
    expected_payoff: float
    confidence_correct: float
    prob_unanswerable: float
    trigger_reason: str


class AbstainDecisionEngine:
    """Calibrated decision policy maximizing expected score under signed Penalized Accuracy."""

    @classmethod
    def evaluate_decision(
        cls,
        c: float,
        u: float = 0.0,
        hard_flag: Optional[str] = None,
    ) -> DecisionResult:
        """Evaluate optimal action: argmax(0, 2c - (1 - u), 2u - 1).

        Args:
            c: Probability that the generated answer is strictly correct (both type and value).
            u: Probability that the question is genuinely unanswerable given the data.
            hard_flag: Mandatory abstention trigger (e.g. data corruption, unresolved table conflict).

        Returns:
            DecisionResult with chosen action and expected payoff.
        """
        # 1. Hard Flag Override: immediately abstain with 0 payoff
        if hard_flag:
            return DecisionResult(
                action=ActionType.ABSTAIN,
                expected_payoff=0.0,
                confidence_correct=c,
                prob_unanswerable=u,
                trigger_reason=f"HARD_FLAG: {hard_flag}",
            )

        # 2. Expected payoffs under PA rules:
        # E[answer] = (+1)*c + (-1)*((1-u) - c) = 2c - (1 - u)
        # E[unanswerable] = (+1)*u + (-1)*(1 - u) = 2u - 1
        # E[abstain] = 0.0
        e_answer = 2.0 * c - (1.0 - u)
        e_unanswerable = 2.0 * u - 1.0
        e_abstain = 0.0

        best_action = ActionType.ABSTAIN
        best_payoff = e_abstain
        reason = "E[abstain] >= E[answer] and E[unanswerable]"

        if e_answer > best_payoff and e_answer >= e_unanswerable:
            best_action = ActionType.ANSWER
            best_payoff = e_answer
            reason = f"E[answer]={e_answer:.3f} > 0"
        elif e_unanswerable > best_payoff:
            best_action = ActionType.UNANSWERABLE
            best_payoff = e_unanswerable
            reason = f"E[unanswerable]={e_unanswerable:.3f} > 0"

        return DecisionResult(
            action=best_action,
            expected_payoff=best_payoff,
            confidence_correct=c,
            prob_unanswerable=u,
            trigger_reason=reason,
        )

    @classmethod
    def format_submission_line(
        cls,
        question_id: Any,
        decision: DecisionResult,
        answer_value: Any = None,
        answer_type: str = "number",
    ) -> Dict[str, Any]:
        """Format a single JSONL record for submission.jsonl."""
        if decision.action == ActionType.ABSTAIN:
            return {"id": question_id, "type": "abstain"}
        elif decision.action == ActionType.UNANSWERABLE:
            return {"id": question_id, "type": "unanswerable"}
        else:
            return {
                "id": question_id,
                "type": answer_type,
                "value": answer_value,
            }
