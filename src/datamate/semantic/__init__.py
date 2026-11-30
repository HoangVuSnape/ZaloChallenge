"""Semantic layer for DataMate: silver -> binding -> gold tables, and cubes built on gold.

See ADR 0003 and ``docs/01_architecture/cube_specs/08_gold_layer_spec.md``.
"""

from datamate.semantic.binding import GoldBinding, bind_sme, load_silver
from datamate.semantic.gold import GoldSpec, load_gold
from datamate.semantic.gold_builder import build_gold
from datamate.semantic.gold_cubes import build_cube_sales, build_master_cubes
from datamate.semantic.temporal_unifier import TemporalUnifier

__all__ = [
    "GoldBinding",
    "GoldSpec",
    "TemporalUnifier",
    "bind_sme",
    "build_cube_sales",
    "build_master_cubes",
    "build_gold",
    "load_gold",
    "load_silver",
]
