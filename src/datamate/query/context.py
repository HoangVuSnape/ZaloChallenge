"""Context builder (answer-path ticket 10): one question -> a prompt within a token budget and its JSON schema.

Deterministic. The prompt holds, in order: the task, ``as_of_date``, the available catalog (Vietnamese
YAML: description, aliases, the entity candidates of each dimension), the SME profile, the rulebook rows
of the candidate measures, the concepts the shop lacks, few-shot train questions with their metric
query, the feedback of an earlier try (context-gap loop, ticket 25), then the question. It never holds
sample rows or raw tables.

The schema's enums come from the same available catalog and the same (capped) candidates, so a measure
or a value the prompt does not show cannot be decoded either.

When the prompt is over budget, optional sections give way in ``TRUNCATION_ORDER``: few-shot examples
(least similar first), rulebook rows (least relevant first), then the profile. The task, catalog,
candidates, feedback and question are never cut; the context reports ``over_budget`` if they alone exceed it.
"""

from __future__ import annotations

import datetime as dt
import json
import math
import re
from collections import Counter
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from datamate.core.text import fold
from datamate.linking import EntityCandidate
from datamate.query.compiler import time_dimension
from datamate.query.execute import SmeGold
from datamate.query.metric_query import GROUP_TIME_GRAINS, QUERY_KEYS, UNANSWERABLE, answer_schema
from datamate.semantic.metadata import MetricCatalog, RuleRef

TRUNCATION_ORDER = ("few_shot", "rulebook", "profile")
FEW_SHOT_METHODS = ("lexical",)


def approx_tokens(text: str) -> int:
    """Conservative stand-in for a tokenizer (about 3 characters per token for Vietnamese text).

    Runtime (ticket 11) passes the chosen model's own tokenizer through ``ContextParams.count_tokens``.
    """
    return math.ceil(len(text) / 3)


@dataclass(frozen=True, slots=True)
class ContextParams:
    """Context knobs; defaults are placeholders until measured (ticket 11/12), set in ``predict.sh``."""

    token_budget: int = 4000
    reasoning_max_chars: int = 600       # cap of the ``reasoning`` field the schema puts before the query
    few_shot_k: int = 4
    few_shot_method: str = "lexical"
    max_candidates: int = 20             # entity candidates shown and allowed in the schema, best first
    count_tokens: Callable[[str], int] = approx_tokens

    def __post_init__(self) -> None:
        if self.few_shot_method not in FEW_SHOT_METHODS:
            raise ValueError(f"few_shot_method must be one of {FEW_SHOT_METHODS}, got {self.few_shot_method!r}")
        if self.token_budget <= 0 or self.few_shot_k < 0 or self.max_candidates < 0 or self.reasoning_max_chars <= 0:
            raise ValueError("token_budget and reasoning_max_chars must be positive; counts non-negative")


# ---------------------------------------------------------------------------------------------
# Few-shot pool (labels of answer-path ticket 09, train only)
# ---------------------------------------------------------------------------------------------

@dataclass(frozen=True, slots=True)
class FewShotExample:
    id: str
    business_id: str
    question: str
    query: Mapping[str, Any]     # a metric query or an absence claim that reproduced the train answer
    holdout: bool = False


def _terms(text: str) -> list[str]:
    tokens = fold(text).split()
    return tokens + [f"{a}_{b}" for a, b in zip(tokens, tokens[1:], strict=False)]


class FewShotPool:
    """Labelled train questions, ranked by lexical (TF-IDF cosine on folded words and bigrams) similarity.

    Holdout examples are dropped on construction: they must never be shown to the model.
    """

    def __init__(self, examples: Iterable[FewShotExample]) -> None:
        self.examples = sorted((e for e in examples if not e.holdout), key=lambda e: e.id)
        terms = [_terms(e.question) for e in self.examples]
        df: Counter[str] = Counter()
        for t in terms:
            df.update(set(t))
        n = len(self.examples)
        self._idf = {t: math.log((n + 1) / (c + 1)) + 1 for t, c in df.items()}
        self._unseen_idf = math.log(n + 1) + 1
        self._vectors = [self._vector(t) for t in terms]

    def _vector(self, terms: Sequence[str]) -> dict[str, float]:
        weights = {t: c * self._idf.get(t, self._unseen_idf) for t, c in Counter(terms).items()}
        norm = math.sqrt(sum(w * w for w in weights.values())) or 1.0
        return {t: w / norm for t, w in weights.items()}

    @classmethod
    def load(cls, path: Path) -> FewShotPool:
        """JSONL of ``{id, business_id, question, query, holdout?}`` (written by a dev export script)."""
        examples: list[FewShotExample] = []
        with path.open(encoding="utf-8") as f:
            for n, line in enumerate(f, 1):
                if not line.strip():
                    continue
                raw = json.loads(line)
                if not isinstance(raw, dict) or not {"id", "business_id", "question", "query"} <= set(raw):  # pyright: ignore[reportUnknownArgumentType]
                    raise ValueError(f"{path.name}:{n}: expected id, business_id, question, query")
                row: dict[str, Any] = raw  # pyright: ignore[reportUnknownVariableType]
                examples.append(FewShotExample(str(row["id"]), str(row["business_id"]), str(row["question"]),
                                               row["query"], bool(row.get("holdout", False))))
        return cls(examples)

    def select(self, question: str, k: int, *, exclude_business: str | None = None,
               accept: Callable[[FewShotExample], bool] | None = None) -> list[tuple[FewShotExample, float]]:
        """The ``k`` most similar examples (score > 0), best first, ties by id; never of ``exclude_business``."""
        if k <= 0:
            return []
        q = self._vector(_terms(question))
        scored: list[tuple[FewShotExample, float]] = []
        for example, vec in zip(self.examples, self._vectors, strict=True):
            if exclude_business is not None and example.business_id == exclude_business:
                continue
            if accept is not None and not accept(example):
                continue
            score = sum(w * vec.get(t, 0.0) for t, w in q.items())
            if score > 0:
                scored.append((example, round(score, 6)))
        scored.sort(key=lambda p: (-p[1], p[0].id))
        return scored[:k]


# ---------------------------------------------------------------------------------------------
# Sections
# ---------------------------------------------------------------------------------------------

_SECTION = re.compile(r"^#+\s*(\d+)[.)]?\s")


def rulebook_row_texts(rulebook: str) -> dict[str, str]:
    """Folded first cell -> the row as written (``§N <cell>: <rest>``), first occurrence wins."""
    rows: dict[str, str] = {}
    section = ""
    for line in rulebook.splitlines():
        if m := _SECTION.match(line):
            section = m.group(1)
            continue
        if not line.startswith("|") or set(line) <= {"|", "-", " ", ":"}:
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if cells and cells[0]:
            prefix = f"§{section} " if section else ""
            rows.setdefault(fold(cells[0]), f"{prefix}{cells[0]}: {' | '.join(c for c in cells[1:] if c)}")
    return rows


def _mentions(folded_question: str, phrases: Iterable[str]) -> bool:
    padded = f" {folded_question} "
    return any((p := fold(phrase)) and f" {p} " in padded for phrase in phrases)


def _measure_rule_refs(metrics: MetricCatalog, name: str) -> list[RuleRef]:
    m = metrics.measures[name]
    preds = [*m.filters, *(m.numerator.filters if m.numerator else ()), *(m.denominator.filters if m.denominator else ())]
    refs = [m.rule] + [metrics.predicates[p].rule for p in dict.fromkeys(preds)]
    return [r for r in refs if r is not None]


def _example_fits(example: FewShotExample, available: set[str], dims: set[str], absent: set[str]) -> bool:
    """Show only examples this SME's schema could reproduce (its measure and dimensions are served here)."""
    q = example.query
    if q.get("output") == UNANSWERABLE:
        needs = q.get("needs")
        return isinstance(needs, list) and bool(needs) and set(map(str, needs)) <= absent  # pyright: ignore[reportUnknownArgumentType]
    if q.get("measure") not in available:
        return False
    used: set[str] = set()
    for f in q.get("filters") or []:
        if isinstance(f, Mapping):
            used.add(str(f.get("dimension")))  # pyright: ignore[reportUnknownMemberType, reportUnknownArgumentType]
    group = q.get("group_by")
    if isinstance(group, Mapping) and "dimension" in group:
        used.add(str(group["dimension"]))  # pyright: ignore[reportUnknownArgumentType]
    return used <= dims


def _example_text(example: FewShotExample, reasoning_max_chars: int) -> str:
    # Pools labelled before QUERY_KEYS moved ``output`` keep the old key order; show the schema's order.
    query = {k: example.query[k] for k in QUERY_KEYS if k in example.query}
    query |= {k: v for k, v in example.query.items() if k not in query}
    if isinstance(query.get("reasoning"), str):
        query["reasoning"] = query["reasoning"][:reasoning_max_chars]
    if query.get("output") != UNANSWERABLE:
        query.setdefault("unmapped", [])          # pool examples predate the field (answer-path 42)
    return f"Câu hỏi: {example.question}\nJSON: {json.dumps(query, ensure_ascii=False, separators=(',', ':'))}"


def _yaml(data: Mapping[str, Any]) -> str:
    # Leaf lists inline ([a, b]) to save tokens; mappings stay block style.
    return yaml.safe_dump(dict(data), allow_unicode=True, sort_keys=False, width=10_000,
                          default_flow_style=None).rstrip()


def catalog_text(gold: SmeGold, available: Sequence[str], dims: Sequence[str],
                 candidates: Sequence[EntityCandidate]) -> str:
    metrics = gold.catalogs.metrics
    measures: dict[str, Any] = {}
    for name in available:
        m = metrics.measures[name]
        entry: dict[str, Any] = {"kiểu đáp án": m.answer.type}
        if m.description:
            entry["mô tả"] = m.description
        if m.synonyms:
            entry["cách gọi"] = list(m.synonyms)
        measures[name] = entry
    dimensions: dict[str, Any] = {}
    for name in dims:
        d = metrics.dimensions[name]
        entry = {}
        if d.description:
            entry["mô tả"] = d.description
        if d.synonyms:
            entry["cách gọi"] = list(d.synonyms)
        found = [f"{c.value} ({c.score})" for c in candidates if c.dimension == name]
        entry["giá trị filter tìm thấy trong câu hỏi"] = found or "không có (vẫn group_by được)"
        dimensions[name] = entry
    return _yaml({"measure": measures, "dimension": dimensions, "time_grain": list(GROUP_TIME_GRAINS)})


def profile_text(gold: SmeGold, dims: Sequence[str]) -> str:
    """Date range with data, usable gold tables, how many values each dimension has. No rows."""
    metrics = gold.catalogs.metrics
    views = gold.views()
    profile: dict[str, Any] = {}
    ranges: dict[str, str] = {}
    for cube in sorted({m.cube for m in metrics.measures.values()} & views):
        tdim = time_dimension(metrics, cube)
        if tdim is None:
            continue
        low, high = gold.con.execute(f"SELECT MIN(CAST({tdim.column} AS DATE)), MAX(CAST({tdim.column} AS DATE)) "
                                     f"FROM {cube}").fetchone() or (None, None)
        if isinstance(low, dt.date) and isinstance(high, dt.date):
            ranges[cube] = f"{low.isoformat()} .. {high.isoformat()}"
    if len(ranges) == 1:
        profile["khoảng ngày có dữ liệu"] = next(iter(ranges.values()))
    elif ranges:
        profile["khoảng ngày có dữ liệu"] = ranges
    profile["bảng dùng được"] = sorted(gold.availability.tables)
    index = gold.entity_index()
    profile["số giá trị mỗi dimension"] = {d: len(index.values(d)) for d in dims}
    return _yaml(profile)


# ---------------------------------------------------------------------------------------------
# Context
# ---------------------------------------------------------------------------------------------

INSTRUCTION = (
    "Chuyển câu hỏi về dữ liệu của một cửa hàng thành một metric query JSON đúng schema. Không tự tính số, "
    "không viết SQL: code sẽ tính.\n"
    "- reasoning: suy luận ngắn trước, rồi mới chọn các trường.\n"
    "- measure, dimension: chỉ dùng tên trong catalog bên dưới. Giá trị filter chỉ lấy nguyên văn từ "
    "\"giá trị filter tìm thấy trong câu hỏi\" (ví dụ few-shot là của shop khác).\n"
    "- output: value (một số), top_k/argmax/argmin (xếp hạng theo group_by; hỏi một đối tượng \"… nhất là "
    "gì / nào / ai\" → argmax, hỏi nhiều đối tượng hoặc \"top N\", \"liệt kê N\" → top_k), compare (hai kỳ hoặc hai thành "
    "viên: difference, pct_change, ratio, which_higher, is_higher), share_of_total (tỉ trọng của filter trên "
    "tổng: \"X chiếm bao nhiêu %\", \"tỉ trọng của X\", \"phần của X trong tổng\"; không phải tỉ lệ huỷ), having_count (đếm thành viên đạt ngưỡng; as_share cho tỉ lệ), unsold_count (đếm thành viên không phát sinh gì trong kỳ: \"mấy mặt hàng ế, không bán được cái nào\" → measure so_luong_ban, group_by {dimension mat_hang}), is_monotonic (tăng/giảm đều theo "
    "time_grain), series (giá trị từng kỳ, cũ trước mới sau: \"doanh thu từng tháng, tháng 2 đến tháng 4\" → "
    "group_by {time_grain month}, time phủ đủ các tháng).\n"
    "- group_by chỉ đi với top_k, argmax, argmin, having_count, unsold_count, is_monotonic, series; value, compare, "
    "share_of_total luôn có group_by null.\n"
    "- time: thời gian tương đối giữ ở dạng nhãn, không tự đổi ra ngày: hôm nay → today; hôm qua, bữa qua → "
    "yesterday; tuần này / tuần trước, tuần rồi → this_week / last_week; tháng này / tháng trước → this_month "
    "/ last_month (từ đầu tháng này đến nay, đến hết hôm nay → this_month); quý Q/Y → quarter {quarter Q, "
    "year Y} (quý không phải tháng); năm nay, từ đầu năm (đến nay) → "
    "year_to_date; N ngày gần nhất → last_n_days {n N}; N ngày kể từ ngày D → days_from {date D, n N}.\n"
    "- compare hai kỳ: time chỉ là kỳ được hỏi, compare.against là kỳ đem so; hai kỳ không chung ngày nào, "
    "không gộp cả hai kỳ vào time. Ví dụ: \"tháng 10/2025 so với tháng trước\" → time {kind month, month 10, "
    "year 2025}, against {kind month, month 9, year 2025}; \"từ đầu tháng này đến nay so với cùng kỳ tháng "
    "trước\" → time {kind this_month}, against {kind last_month}; \"N ngày từ ngày X so với N ngày ngay trước\" "
    "→ time {kind days_from, date X, n N}, against {kind preceding}; \"Tết năm nay so với Tết năm trước\" "
    "→ time {kind holiday, name Tết, year Y}, against {kind holiday, name Tết, year Y-1}.\n"
    "- số còn lại tại một ngày (còn nợ, số khách còn nợ, tuổi nợ \"đến hết ngày X\"): time {kind until, date X}; "
    "không nêu ngày thì time null (tính đến hôm nay). Nợ thêm, trả nợ, thu nợ trong tháng là số trong kỳ: "
    "time là kỳ đó.\n"
    "- unmapped: viết sau cùng. Đối chiếu lại câu hỏi với các trường đã điền, liệt kê nguyên văn cụm từ nào "
    "thu hẹp câu hỏi (thuộc tính khách như nam/nữ/địa chỉ, lý do huỷ, điều kiện, đối tượng) mà không trường "
    "nào thể hiện được. Mọi điều kiện đã nằm trong measure/filters/value_filters/time/group_by thì để []. "
    "Không liệt kê cụm chỉ chính cửa hàng (cửa hàng, nhà thuốc, quán, tiệm) hay mốc thời gian đã nằm trong time.\n"
    "Dạng JSON (metric query): {\"reasoning\":\"...\",\"output\":\"value\",\"measure\":\"doanh_thu\","
    "\"filters\":[],\"value_filters\":[],\"time\":{\"kind\":\"month\",\"month\":4,\"year\":2026},"
    "\"group_by\":null,\"k\":null,\"compare\":null,\"having\":null,\"trend\":null,\"unmapped\":[]}"
)


@dataclass(frozen=True, slots=True)
class QuestionContext:
    prompt: str
    schema: Mapping[str, Any]
    tokens: int
    budget: int
    over_budget: bool
    dropped: tuple[str, ...]                 # what was cut to fit, in cut order
    few_shot: tuple[tuple[str, float], ...]  # (example id, similarity) actually in the prompt
    available: tuple[str, ...]
    dimensions: tuple[str, ...]
    candidates: tuple[EntityCandidate, ...]  # the capped candidates the prompt shows and the schema allows
    allowed: Mapping[str, frozenset[str]]
    absent: tuple[str, ...]
    rulebook_rows: tuple[str, ...] = field(default=())
    feedback: tuple[str, ...] = field(default=())

    def log(self) -> dict[str, Any]:
        return {"tokens": self.tokens, "budget": self.budget, "over_budget": self.over_budget,
                "dropped": list(self.dropped), "few_shot": [{"id": i, "score": s} for i, s in self.few_shot],
                "rulebook_rows": len(self.rulebook_rows), "feedback": len(self.feedback)}


def _relevant_rows(gold: SmeGold, rulebook: str, folded: str, available: Sequence[str], dims: Sequence[str],
                   candidates: Sequence[EntityCandidate], example_measures: Sequence[str]) -> list[str]:
    """Rulebook rows of the candidate measures (named in the question, else used by the few-shot examples,
    else every available one), their predicates, then the dimensions the question touches."""
    metrics = gold.catalogs.metrics
    named = [n for n in available if _mentions(folded, metrics.measures[n].synonyms)]
    measures = named or [n for n in dict.fromkeys(example_measures) if n in available] or list(available)
    refs: list[RuleRef] = [r for n in measures for r in _measure_rule_refs(metrics, n)]
    linked = {c.dimension for c in candidates}
    for name in dims:
        d = metrics.dimensions[name]
        if d.rule is not None and (name in linked or _mentions(folded, d.synonyms)):
            refs.append(d.rule)
    rows = rulebook_row_texts(rulebook)
    out: list[str] = []
    for ref in refs:
        text = rows.get(fold(ref.anchor))
        if text is not None and text not in out:
            out.append(text)
    return out


def build_context(question: str, as_of_date: dt.date, gold: SmeGold, rulebook: str,
                  candidates: Sequence[EntityCandidate], *, pool: FewShotPool | None = None,
                  business_id: str | None = None, params: ContextParams | None = None,
                  variant: int = 0, feedback: Sequence[str] = ()) -> QuestionContext:
    """Prompt and schema for one question; ``business_id`` keeps the asked shop's own questions out of few-shot.

    ``variant`` > 0 rotates the order of the few-shot examples (self-consistency, ticket 13): the same
    examples survive the budget, only the order the model reads them in changes. ``feedback`` holds what
    code found wrong in earlier tries of this question (``query.refine``); it sits just before the question.
    """
    params = params or ContextParams()
    available = tuple(gold.available_measures())
    dims = tuple(gold.available_dimensions())
    absent = tuple(gold.absent_concepts())
    shown = tuple(c for c in candidates if c.dimension in dims)[:params.max_candidates]
    allowed = {d: frozenset(c.value for c in shown if c.dimension == d) for d in dims}
    schema = answer_schema(available, allowed, absent, params.reasoning_max_chars)

    examples: list[tuple[FewShotExample, float]] = []
    if pool is not None:
        avail, dimset, absentset = set(available), set(dims), set(absent)
        examples = pool.select(question, params.few_shot_k, exclude_business=business_id,
                               accept=lambda e: _example_fits(e, avail, dimset, absentset))
    folded = fold(question)
    example_measures = [str(e.query.get("measure")) for e, _ in examples]
    rows = _relevant_rows(gold, rulebook, folded, available, dims, shown, example_measures)

    head = [INSTRUCTION,
            f"Hôm nay (as_of_date): {as_of_date.isoformat()}. Thời gian tương đối tính theo ngày này.",
            "Catalog của shop (chỉ những gì shop có dữ liệu):", catalog_text(gold, available, dims, shown)]
    tail: list[str] = []
    if absent:
        tail += ["Shop không ghi các khái niệm sau. Chỉ khi câu hỏi bắt buộc cần một khái niệm trong danh sách "
                 "này mới trả output \"unanswerable\" với needs là các khái niệm đó; câu hỏi tính được từ "
                 "catalog ở trên thì luôn trả metric query:", ", ".join(absent)]
    feedback_part: list[str] = []
    if feedback:
        feedback_part = ["Lần thử trước của chính câu hỏi này chưa dùng được (code đã kiểm):",
                 *(f"- {line}" for line in feedback)]
    question_part = f"Câu hỏi: {question}"
    profile: str | None = profile_text(gold, dims)

    def render(few: Sequence[tuple[FewShotExample, float]], rule_rows: Sequence[str], prof: str | None) -> str:
        parts = list(head)
        if prof:
            parts += ["Hồ sơ dữ liệu của shop:", prof]
        if rule_rows:
            parts += ["Luật nghiệp vụ liên quan (code đã áp, chỉ để hiểu nghĩa):", *(f"- {r}" for r in rule_rows)]
        parts += tail
        if few:
            shift = variant % len(few)
            ordered = [*few[shift:], *few[:shift]]
            parts += ["Ví dụ (câu hỏi của shop khác và JSON đúng):",
                      *(_example_text(e, params.reasoning_max_chars) for e, _ in ordered)]
        parts += feedback_part
        parts.append(question_part)
        return "\n".join(parts)

    dropped: list[str] = []
    prompt = render(examples, rows, profile)
    tokens = params.count_tokens(prompt)
    while tokens > params.token_budget:
        if examples:
            dropped.append(f"few_shot:{examples.pop()[0].id}")
        elif rows:
            rows.pop()
            dropped.append("rulebook_row")
        elif profile is not None:
            profile = None
            dropped.append("profile")
        else:
            break
        prompt = render(examples, rows, profile)
        tokens = params.count_tokens(prompt)

    return QuestionContext(prompt, schema, tokens, params.token_budget, tokens > params.token_budget,
                           tuple(dropped), tuple((e.id, s) for e, s in examples), available, dims, shown,
                           allowed, absent, tuple(rows), tuple(feedback))
