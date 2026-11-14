"""Entity linking on gold distinct values (ADR 0004): question text -> scored entity candidates.

Deterministic and dictionary-free: the index holds the distinct values of the dimension columns of
one SME's cubes, each with its provenance (``cube.column``). Matching tries, in order of score:
exact text, exact after folding (NFC, lower case, no accents, ``đ`` -> ``d``), then a fuzzy window
match on folded tokens. Code columns (product codes...) match only verbatim, so ``"007"`` never
links to ``"7"``. ``match_score`` is the shared matcher other consumers (Phase 1 ticket 12) reuse.
"""

from __future__ import annotations

import difflib
import re
import unicodedata
from collections.abc import Iterable, Mapping
from dataclasses import dataclass

import duckdb

from datamate.core.text import fold

EXACT = 1.0           # value appears verbatim (case-insensitive) in the question
FOLDED = 0.97         # value appears after folding (typed without accents)
FUZZY_CAP = 0.95      # fuzzy matches score at most this, below any exact match


@dataclass(frozen=True, slots=True)
class LinkParams:
    """Thresholds; defaults are placeholders until fitted on train (never on test)."""

    min_score: float = 0.7
    margin: float = 0.05


@dataclass(frozen=True, slots=True)
class IndexedValue:
    dimension: str
    value: str
    provenance: str        # "<cube>.<column>"
    is_code: bool
    tokens: tuple[str, ...]
    member: str | None = None   # the dimension member this spelling belongs to (one product, one customer)
    text: str | None = None     # what the question is matched against when not ``value`` (a code's label)


@dataclass(frozen=True, slots=True)
class EntityCandidate:
    dimension: str
    value: str
    provenance: str
    score: float
    span: tuple[int, int]  # folded-token span [start, end) in the question

    def overlaps(self, other: EntityCandidate) -> bool:
        return self.span[0] < other.span[1] and other.span[0] < self.span[1]


def _nfc_lower(text: str) -> str:
    return unicodedata.normalize("NFC", text).casefold()


def _find(tokens: tuple[str, ...], needle: tuple[str, ...]) -> int | None:
    n = len(needle)
    for i in range(len(tokens) - n + 1):
        if tokens[i:i + n] == needle:
            return i
    return None


def match_score(question: str, value: str, *, is_code: bool = False,
                q_tokens: tuple[str, ...] | None = None) -> tuple[float, tuple[int, int]] | None:
    """Best (score, folded-token span) of ``value`` in ``question``, or None when it does not occur."""
    tokens = q_tokens if q_tokens is not None else tuple(fold(question).split())
    v_tokens = tuple(fold(value).split())
    if not v_tokens or not tokens:
        return None
    start = _find(tokens, v_tokens)
    verbatim = re.search(rf"(?<!\w){re.escape(_nfc_lower(value))}(?!\w)", _nfc_lower(question)) is not None
    if is_code:
        return (EXACT, (start, start + len(v_tokens))) if start is not None and verbatim else None
    if start is not None:
        return (EXACT if verbatim else FOLDED), (start, start + len(v_tokens))
    shared = set(v_tokens) & {t for t in tokens if len(t) > 1}
    # A value of three or more words needs two of them in the question: one shared word is too often a
    # common word that folds like a name ("tháng"/"Thắng", "tổng"/"Tống", "bao"/"Bảo"), not a mention.
    if not shared or (len(set(v_tokens)) >= 3 and len(shared) < 2):
        return None
    target = " ".join(v_tokens)
    best: tuple[float, tuple[int, int]] | None = None
    n = len(v_tokens)
    for width in {max(1, n - 1), n, n + 1}:
        for i in range(len(tokens) - width + 1):
            ratio = difflib.SequenceMatcher(None, " ".join(tokens[i:i + width]), target).ratio()
            if best is None or ratio * FUZZY_CAP > best[0]:
                best = (ratio * FUZZY_CAP, (i, i + width))
    return best


@dataclass(frozen=True, slots=True)
class EntitySource:
    """One indexed column: the dimension it serves and where its values live."""

    dimension: str
    cube: str
    column: str
    is_code: bool = False
    member: str | None = None   # column identifying the member a value belongs to, if not the value itself
    where: str | None = None    # SQL over the cube: rows that are not members of the dimension (its ``exclude``)
    labels: Mapping[str, str] | None = None   # stored code -> how people say it ("phone" -> "Điện thoại")


class EntityIndex:
    """Distinct values of one SME's dimension columns, with provenance."""

    def __init__(self, values: Iterable[IndexedValue]) -> None:
        self.entries = list(values)

    @classmethod
    def build(cls, con: duckdb.DuckDBPyConnection, sources: Iterable[EntitySource]) -> EntityIndex:
        entries: list[IndexedValue] = []
        for s in sources:
            member = f"CAST({s.member} AS VARCHAR)" if s.member else "NULL"
            where = f" AND {s.where}" if s.where else ""
            rows = con.execute(f"SELECT DISTINCT CAST({s.column} AS VARCHAR), {member} FROM {s.cube} "
                               f"WHERE {s.column} IS NOT NULL{where} ORDER BY 1, 2").fetchall()
            for value, key in rows:
                text = str(value).strip()
                if text:
                    member = None if key is None else str(key)
                    entries.append(IndexedValue(s.dimension, text, f"{s.cube}.{s.column}", s.is_code,
                                                tuple(fold(text).split()), member))
                    label = (s.labels or {}).get(text)
                    if label:   # the label also links, to the stored code (a filter compares codes)
                        entries.append(IndexedValue(s.dimension, text, f"{s.cube}.{s.column}", False,
                                                    tuple(fold(label).split()), member, label))
        return cls(entries)

    def values(self, dimension: str) -> set[str]:
        return {e.value for e in self.entries if e.dimension == dimension}

    def candidates(self, question: str, params: LinkParams = LinkParams()) -> list[EntityCandidate]:
        """Candidates scoring at least ``min_score``, best first; a value inside a longer, at least as
        good match of the same dimension is dropped ("Cà phê" inside "Cà phê sữa")."""
        q_tokens = tuple(fold(question).split())
        found: list[EntityCandidate] = []
        members: dict[tuple[str, str], str | None] = {}
        for e in self.entries:
            hit = match_score(question, e.text or e.value, is_code=e.is_code, q_tokens=q_tokens)
            if hit is not None and hit[0] >= params.min_score:
                found.append(EntityCandidate(e.dimension, e.value, e.provenance, round(hit[0], 4), hit[1]))
                # a spelling shared by two members has no single member: it stays its own candidate
                key = (e.dimension, e.value)
                members[key] = e.member if members.get(key, e.member) == e.member else None
        kept = [c for c in found if not any(
            d.dimension == c.dimension and d.value != c.value and d.score >= c.score
            and d.span[0] <= c.span[0] and c.span[1] <= d.span[1] and d.span != c.span for d in found)]
        # One candidate per (dimension, value): the best-scoring occurrence.
        best: dict[tuple[str, str], EntityCandidate] = {}
        for c in kept:
            key = (c.dimension, c.value)
            if key not in best or c.score > best[key].score:
                best[key] = c
        # One candidate per member: spellings of one product / customer are not rivals, and a filter on any
        # of them reaches every spelling (compiler, ``Dimension.member``). Best score, then smallest text.
        per_member: dict[tuple[str, str], EntityCandidate] = {}
        for c in sorted(best.values(), key=lambda c: (-c.score, c.value)):
            member = members.get((c.dimension, c.value))
            key = (c.dimension, f"m:{member}" if member is not None else f"v:{c.value}")
            if key not in per_member:
                per_member[key] = c
        return sorted(per_member.values(), key=lambda c: (-c.score, c.dimension, c.value))


def ambiguity(chosen: EntityCandidate, candidates: Iterable[EntityCandidate], params: LinkParams = LinkParams()
              ) -> EntityCandidate | None:
    """A rival of the same dimension on an overlapping span within ``margin`` of the chosen one, if any."""
    for c in candidates:
        if (c.dimension == chosen.dimension and c.value != chosen.value and c.overlaps(chosen)
                and c.score > chosen.score - params.margin):
            return c
    return None
