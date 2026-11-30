"""Soft abstain (answer-path ticket 13): logistic calibrator over the answer's signals, P(correct) > 0.5.

Coefficients are fitted on train only (``scripts/experiments/answer_path/fit_calibrator.py``, validation
split by business) and packaged as a static JSON. Without that file the calibrator is off and every
answer the deterministic checks let through is kept: there are no made-up coefficients.

JSON: ``{"version": 1, "threshold": 0.5, "intercept": b, "features": [{"name", "weight", "default"}],
"fitted_on": {...}}``. A feature is a number from ``log["signals"]``, or ``type=<answer type>`` (1 when
the answer has that type), or ``has_logprob``.
"""

from __future__ import annotations

import json
import math
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True, slots=True)
class Feature:
    name: str
    weight: float
    default: float = 0.0


def feature_value(name: str, signals: Mapping[str, Any], default: float = 0.0) -> float:
    if name.startswith("type="):
        return 1.0 if signals.get("answer_type") == name.removeprefix("type=") else 0.0
    if name == "has_logprob":
        return 0.0 if signals.get("mean_logprob") is None else 1.0
    value = signals.get(name)
    if isinstance(value, bool):
        return float(value)
    return float(value) if isinstance(value, int | float) and math.isfinite(value) else default


@dataclass(frozen=True, slots=True)
class Calibrator:
    intercept: float
    features: tuple[Feature, ...]
    threshold: float = 0.5
    meta: Mapping[str, Any] | None = None

    def probability(self, signals: Mapping[str, Any]) -> float:
        z = self.intercept + sum(f.weight * feature_value(f.name, signals, f.default) for f in self.features)
        return 1.0 / (1.0 + math.exp(-max(-60.0, min(60.0, z))))

    def keeps(self, signals: Mapping[str, Any]) -> tuple[bool, float]:
        p = self.probability(signals)
        return p > self.threshold, p

    @classmethod
    def load(cls, path: Path) -> Calibrator:
        raw = json.loads(path.read_text(encoding="utf-8"))
        if raw.get("version") != 1:
            raise ValueError(f"{path.name}: unsupported calibrator version {raw.get('version')!r}")
        feats = tuple(Feature(str(f["name"]), float(f["weight"]), float(f.get("default", 0.0)))
                      for f in raw["features"])
        return cls(float(raw["intercept"]), feats, float(raw.get("threshold", 0.5)), raw.get("fitted_on"))

    def to_json(self) -> dict[str, Any]:
        return {"version": 1, "threshold": self.threshold, "intercept": self.intercept,
                "features": [{"name": f.name, "weight": f.weight, "default": f.default} for f in self.features],
                "fitted_on": dict(self.meta or {})}
