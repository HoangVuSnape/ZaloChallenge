"""Semantic Cube Layer for DataMate.

Provides automated multi-sheet temporal concatenation, table business role classification,
standardized Dynamic Views (cube_sales, cube_products, cube_customers), and capability cataloging.
"""

from datamate.semantic.cube_config import (
    CANONICAL_SYNONYMS,
    ColumnMapping,
    CubeMetadata,
    SemanticRole,
    TableClassification,
)
from datamate.semantic.temporal_unifier import TemporalUnifier
from datamate.semantic.table_classifier import TableClassifier
from datamate.semantic.cube_builder import CubeBuilder
from datamate.semantic.cube_catalog import CubeCatalog
from datamate.semantic.binding import GoldBinding, bind_sme, load_silver
from datamate.semantic.gold import GoldSpec, load_gold
from datamate.semantic.gold_builder import build_gold
from datamate.semantic.gold_cubes import build_cube_sales

__all__ = [
    "GoldBinding",
    "GoldSpec",
    "bind_sme",
    "build_gold",
    "build_cube_sales",
    "load_gold",
    "load_silver",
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
