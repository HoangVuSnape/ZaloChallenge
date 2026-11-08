"""Semantic Cube Layer for DataMate.

Provides automated multi-sheet temporal concatenation, table business role classification,
standardized Dynamic Views (cube_sales, cube_products, cube_customers), and capability cataloging.
"""

from zalochallenge.semantic.cube_config import (
    CANONICAL_SYNONYMS,
    ColumnMapping,
    CubeMetadata,
    SemanticRole,
    TableClassification,
)
from zalochallenge.semantic.temporal_unifier import TemporalUnifier
from zalochallenge.semantic.table_classifier import TableClassifier
from zalochallenge.semantic.cube_builder import CubeBuilder
from zalochallenge.semantic.cube_catalog import CubeCatalog

__all__ = [
    "CANONICAL_SYNONYMS",
    "ColumnMapping",
    "CubeMetadata",
    "SemanticRole",
    "TableClassification",
    "TemporalUnifier",
    "TableClassifier",
    "CubeBuilder",
    "CubeCatalog",
]
