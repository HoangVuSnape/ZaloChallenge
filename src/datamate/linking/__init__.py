"""Entity linking on gold values: shared matcher and per-SME index (ADR 0004)."""

from datamate.linking.entities import (
    EntityCandidate,
    EntityIndex,
    EntitySource,
    IndexedValue,
    LinkParams,
    ambiguity,
    match_score,
)

__all__ = ["EntityCandidate", "EntityIndex", "EntitySource", "IndexedValue", "LinkParams", "ambiguity",
           "match_score"]
