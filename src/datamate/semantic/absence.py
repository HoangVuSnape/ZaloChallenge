"""Data absence (rulebook §7, answer-path ticket 08): when a shop truly does not record a concept.

``unanswerable`` costs −1 when the data was there and our pipeline missed it, so absence is only
established when every trace of the concept is missing:

- no silver source binds it;
- no column was a candidate for it (rejected by the binding, or a header the vocabulary maps to it);
- the README never names it (column descriptions, column names, free text).

Anything less is an abstain. A binding or gold build error also blocks absence: the concept may be
missing because of us.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from datamate.core.text import fold
from datamate.ingestion.readme_parser import ReadmeDoc
from datamate.semantic.binding import GoldBinding
from datamate.semantic.metadata import Vocabulary


@dataclass(frozen=True, slots=True)
class DataEvidence:
    """What one shop's binding and README say about each vocabulary concept."""

    bound: frozenset[str]             # concepts some silver source binds
    candidates: frozenset[str]        # concepts some column was a candidate for (rejected or header match)
    mentioned: frozenset[str]         # concepts the README names
    build_errors: tuple[str, ...] = ()  # binding / gold failures reported by the caller

    def absence_failure(self, concepts: Iterable[str]) -> str | None:
        """``None`` when every concept is absent from the data; else why absence is not established."""
        if self.build_errors:
            return f"gold build reported errors: {list(self.build_errors)}"
        names = list(concepts)
        if not names:
            return "no concept named"
        for concept in names:
            if concept in self.bound:
                return f"{concept} is bound"
            if concept in self.candidates:
                return f"{concept} has a candidate column"
            if concept in self.mentioned:
                return f"{concept} is named in the README"
        return None


def _readme_texts(doc: ReadmeDoc) -> list[str]:
    texts = [doc.title, doc.full_text()]
    texts += [f.description or "" for f in doc.files]
    for section in doc.sections:
        texts += [c.description for c in section.columns]
    texts += [n.text for n in doc.column_notes]
    return [t for t in texts if t]


def _readme_columns(doc: ReadmeDoc) -> list[str]:
    return [c.name for s in doc.sections for c in s.columns] + [n.column for n in doc.column_notes]


def data_evidence(binding: GoldBinding, readme: ReadmeDoc | None, vocabulary: Vocabulary,
                  build_errors: Iterable[str] = ()) -> DataEvidence:
    """Collect the evidence ``DataEvidence.absence_failure`` decides on."""
    bound: set[str] = set()
    candidates: set[str] = set()
    for source in binding.sources.values():
        bound.update(source.concepts)
        candidates.update(r.concept for r in source.rejected)
        candidates.update(c for col in source.columns if (c := vocabulary.match_header(col)) is not None)
    mentioned: set[str] = set()
    if readme is not None:
        folded = [fold(t) for t in _readme_texts(readme)]
        for concept in vocabulary.concepts.values():
            if any(p.search(t) for p in concept.readme for t in folded):
                mentioned.add(concept.name)
        mentioned.update(c for col in _readme_columns(readme) if (c := vocabulary.match_header(col)) is not None)
    return DataEvidence(frozenset(bound), frozenset(candidates), frozenset(mentioned), tuple(build_errors))
