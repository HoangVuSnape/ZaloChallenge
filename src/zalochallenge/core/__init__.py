"""Core types, configs, and registry for DataMate."""

from zalochallenge.core.types import (
    AnswerType,
    Question,
    QueryFrame,
    ExecutionResult,
    Prediction,
    CleanedTable,
    CleaningStats,
    RawFileInfo,
)
from zalochallenge.core.config import SystemConfig
from zalochallenge.core.registry import SMERegistry, SMEArchetype

__all__ = [
    "AnswerType",
    "Question",
    "QueryFrame",
    "ExecutionResult",
    "Prediction",
    "CleanedTable",
    "CleaningStats",
    "RawFileInfo",
    "SystemConfig",
    "SMERegistry",
    "SMEArchetype",
]
