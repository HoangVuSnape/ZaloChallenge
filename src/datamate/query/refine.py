"""Context-gap loop (answer-path ticket 25): after the vote, decide what context the model lacked.

Code, not the model, names the gap, from what the answer path already produced: the failure kind of the
validator or the executor, and the question-shape regex for an executed answer. Nothing here re-checks a
query. Each gap adds context through an existing step:

- ``entity_not_linked``: the model filtered on a value linking did not offer. Linking runs again on the
  same question text with a relaxed threshold, for that dimension only; new candidates reach the catalog
  and the schema enums through ``build_context``. No new candidate -> stop: a value the question does not
  name is never invented. A relaxed candidate must also be uncontested: any other value of the dimension
  on an overlapping span, down to one ``margin`` below the relaxed threshold, stops the loop (a lower
  threshold can surface one reading while its rival sits just under it).
- ``invalid_query``, ``invalid_time_label``, ``measure_unavailable``, ``filter_unreachable``: the
  validator's or executor's own message and the rejected JSON go back as feedback.
- ``answer_shape``: an executed answer whose type is not what the wording asks for (``question_shape``).
  The retry replaces it only when its type agrees; otherwise the first answer stays.

Any other failure (ambiguity, a rulebook rule the code lacks, absence doubts, empty result, engine or SQL
error) and established data absence are not context gaps: the loop ends and the doubt stays an abstain.
"""

from __future__ import annotations

from dataclasses import dataclass

from datamate.linking import EntityCandidate, LinkParams
from datamate.query.execute import Executed, Failure, SmeGold
from datamate.query.question_shape import expected_answer_type

FEEDBACK_KINDS = frozenset({"invalid_query", "invalid_time_label", "measure_unavailable", "filter_unreachable"})
RAW_MAX_CHARS = 600          # how much of the rejected JSON the feedback repeats


@dataclass(frozen=True, slots=True)
class RefineParams:
    """Loop knobs; defaults are placeholders until measured on train (eval_train), set in ``predict.sh``."""

    max_rounds: int = 2                 # extra model calls per question at most; 0 turns the loop off
    relaxed_min_score: float = 0.55     # entity linking threshold for the dimension a filter missed
    max_candidates: int = 40            # candidate cap of a refined prompt (the first prompt keeps its own)

    def __post_init__(self) -> None:
        if self.max_rounds < 0 or not 0 < self.relaxed_min_score <= 1 or self.max_candidates < 0:
            raise ValueError("max_rounds >= 0, 0 < relaxed_min_score <= 1, max_candidates >= 0")


@dataclass(frozen=True, slots=True)
class ContextGap:
    kind: str                           # a failure kind, or "answer_shape"
    detail: str
    feedback: str                       # one line for the model, in the prompt's language
    relink_dimension: str | None = None
    expected_type: str | None = None    # answer_shape: the type the wording asks for

    @property
    def key(self) -> str:
        """Same key = no progress since the last round."""
        return f"{self.kind}: {self.detail}"


def _rejected(raw: str | None) -> str:
    text = (raw or "").strip()
    return text if len(text) <= RAW_MAX_CHARS else text[:RAW_MAX_CHARS] + "…"


def diagnose(question: str, result: Executed | Failure | None, raw: str | None) -> ContextGap | None:
    """The context gap behind ``result``, or ``None`` when more context cannot change it."""
    if isinstance(result, Executed):
        expected = expected_answer_type(question)
        if expected is None or expected == result.answer_type:
            return None
        return ContextGap("answer_shape", f"asked {expected}, got {result.answer_type}",
                          f"Câu hỏi cần đáp án kiểu {expected} nhưng JSON trước cho ra kiểu {result.answer_type}. "
                          f"JSON đó: {_rejected(raw)}. Chọn lại output (argmax/argmin cho một tên, top_k cho danh "
                          "sách, compare cho so sánh, share_of_total cho tỉ lệ) để ra đúng kiểu.",
                          expected_type=expected)
    if result is None or result.data_absence:
        return None
    if result.kind == "entity_not_linked" and result.dimension is not None:
        return ContextGap(result.kind, result.detail,
                          f"JSON trước lọc theo một giá trị chưa có trong catalog ({result.detail}). Catalog đã "
                          "thêm các giá trị gần đúng tìm thấy trong câu hỏi; chỉ dùng giá trị nguyên văn trong "
                          "\"giá trị filter tìm thấy trong câu hỏi\".",
                          relink_dimension=result.dimension)
    if result.kind in FEEDBACK_KINDS:
        return ContextGap(result.kind, result.detail,
                          f"Code từ chối JSON trước: {result.kind}: {result.detail}. JSON đó: {_rejected(raw)}. "
                          "Sửa đúng chỗ bị từ chối, giữ nguyên phần còn đúng.")
    return None


def relink(gold: SmeGold, text: str, dimension: str, have: list[EntityCandidate], link_params: LinkParams,
           params: RefineParams) -> tuple[list[EntityCandidate], str | None]:
    """Candidates of ``dimension`` the relaxed threshold adds for the same question text (none already in
    ``have``), or ``([], why)`` when there is none or one is contested."""
    threshold = min(params.relaxed_min_score, link_params.min_score)
    floor = LinkParams(min_score=max(threshold - link_params.margin, 0.0), margin=link_params.margin)
    pool = [c for c in gold.entity_index().candidates(text, floor) if c.dimension == dimension]
    known = {(c.dimension, c.value) for c in have}
    extra = [c for c in pool if c.score >= threshold and (c.dimension, c.value) not in known]
    if not extra:
        return [], "no grounded candidate"
    for c in extra:
        if rival := next((d for d in pool if d.value != c.value and d.overlaps(c)), None):
            return [], f"close rival: {c.value!r} ({c.score}) vs {rival.value!r} ({rival.score})"
    return extra, None


def accepts(gap: ContextGap, result: Executed | Failure | None) -> bool:
    """Whether the retry replaces the current answer: always after a failure; for a shape gap only when fixed."""
    if gap.kind != "answer_shape":
        return True
    return isinstance(result, Executed) and result.answer_type == gap.expected_type
