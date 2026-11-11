# -*- coding: utf-8 -*-
"""
src/inference/abstain.py
========================
Risk-aware Penalized Accuracy Decision Engine and Multi-Sample Consensus Evaluator.
Harvested from Vu's AbstainDecisionEngine and aligned with the official submission
contract ("answer" field instead of "value").
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Any, Dict, List, Optional

from src.inference.formatter import AnswerFormatter, compare_answers


class ActionType(str, Enum):
    ANSWER = "answer"
    UNANSWERABLE = "unanswerable"
    ABSTAIN = "abstain"


@dataclass
class DecisionResult:
    action: ActionType
    expected_payoff: float
    confidence_correct: float
    prob_unanswerable: float
    trigger_reason: str


class AbstainDecisionEngine:
    """Calibrated decision policy maximizing expected PA = (Correct - Wrong) / N."""

    @classmethod
    def evaluate_decision(
        cls,
        c: float,
        u: float = 0.0,
        hard_flag: Optional[str] = None,
    ) -> DecisionResult:
        """Evaluate optimal action: argmax(0, 2c - (1 - u), 2u - 1)."""
        if hard_flag:
            return DecisionResult(
                action=ActionType.ABSTAIN,
                expected_payoff=0.0,
                confidence_correct=c,
                prob_unanswerable=u,
                trigger_reason=f"HARD_FLAG: {hard_flag}",
            )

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
        reason: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Format a single JSONL record conforming to official DataMate submission spec."""
        if decision.action == ActionType.ABSTAIN:
            return {"id": question_id, "type": "abstain"}
        if decision.action == ActionType.UNANSWERABLE:
            rec: Dict[str, Any] = {"id": question_id, "type": "unanswerable"}
            if reason:
                rec["reason"] = reason
            return rec
        return {
            "id": question_id,
            "type": answer_type,
            "answer": answer_value,
        }


class ConsensusEvaluator:
    """Cluster K execution outputs semantically and choose ANSWER / UNANSWERABLE / ABSTAIN."""

    @classmethod
    def decide(
        cls,
        question_id: str,
        raw_candidates: List[Optional[Dict[str, Any]]],
        is_date_ambiguous: bool = False,
        formatter: Optional[AnswerFormatter] = None,
    ) -> Dict[str, Any]:
        fmt = formatter or AnswerFormatter()
        total_attempts = max(len(raw_candidates), 1)

        formatted_valid: List[Dict[str, Any]] = []
        for raw in raw_candidates:
            if not raw:
                continue
            rec = fmt.format(raw, question_id)
            if rec.get("type") != "abstain":
                formatted_valid.append(rec)

        if not formatted_valid:
            dec = AbstainDecisionEngine.evaluate_decision(0.0, 0.0, hard_flag="ALL_CANDIDATES_FAILED")
            return {
                "record": AbstainDecisionEngine.format_submission_line(question_id, dec),
                "decision": dec,
                "consensus_votes": 0,
            }

        # Cluster candidates by semantic equality via official compare_answers()
        clusters: List[List[Dict[str, Any]]] = []
        for cand in formatted_valid:
            placed = False
            for cluster in clusters:
                if compare_answers(cand, cluster[0]):
                    cluster.append(cand)
                    placed = True
                    break
            if not placed:
                clusters.append([cand])

        best_cluster = max(clusters, key=len)
        best_rep = best_cluster[0]
        votes = len(best_cluster)

        if total_attempts == 1:
            if best_rep["type"] == "unanswerable":
                c, u = 0.0, 0.75
            else:
                c, u = 0.75, 0.0
        else:
            unans_votes = sum(1 for r in formatted_valid if r.get("type") == "unanswerable")
            u = unans_votes / total_attempts
            if best_rep["type"] == "unanswerable":
                c = 0.0
            else:
                c = votes / total_attempts
                if is_date_ambiguous and votes < total_attempts:
                    c *= 0.85

        decision = AbstainDecisionEngine.evaluate_decision(c=c, u=u)
        record = AbstainDecisionEngine.format_submission_line(
            question_id=question_id,
            decision=decision,
            answer_value=best_rep.get("answer"),
            answer_type=best_rep.get("type", "number"),
            reason=best_rep.get("reason"),
        )
        return {
            "record": record,
            "decision": decision,
            "consensus_votes": votes,
        }
