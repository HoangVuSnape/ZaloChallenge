"""Shared configuration loader for models.yml across question preprocessing and review scripts."""

from __future__ import annotations

from pathlib import Path
from typing import Any
import yaml

MODELS_YAML_FILE = Path(__file__).with_name("models.yml")
DEFAULT_CONCURRENCY = 5
DEFAULT_TIMEOUT = 120
DEFAULT_RETRIES = 5


def load_models_config() -> dict[str, Any]:
    if not MODELS_YAML_FILE.is_file():
        return {}
    return yaml.safe_load(MODELS_YAML_FILE.read_text(encoding="utf-8")) or {}


def get_global_defaults() -> dict[str, Any]:
    config = load_models_config()
    defaults = config.get("defaults", {})
    return {
        "normalizer": defaults.get("normalizer", "gpt-6-luna"),
        "reviewer": defaults.get("reviewer", "gpt-6-luna"),
        "concurrency": defaults.get("concurrency", DEFAULT_CONCURRENCY),
        "timeout": defaults.get("timeout", DEFAULT_TIMEOUT),
        "retries": defaults.get("retries", DEFAULT_RETRIES),
        "fallback": defaults.get("fallback", ["gpt-6-luna"]),
    }


def resolve_model_id(model_name: str | None, default_role: str = "normalizer") -> str:
    config = load_models_config()
    models = config.get("models", {})
    defaults = get_global_defaults()

    target = model_name
    if not target or target.lower() == "default":
        target = defaults.get(default_role, "gpt-6-luna")

    if target in models:
        entry = models[target]
        if isinstance(entry, dict) and "id" in entry:
            return entry["id"]
        if isinstance(entry, str):
            return entry

    for key, val in models.items():
        if isinstance(val, dict) and val.get("id") == target:
            return val["id"]

    return target


def list_available_models() -> None:
    config = load_models_config()
    models = config.get("models", {})
    defaults = get_global_defaults()

    print("=" * 80)
    print(f"Configuration & Models from {MODELS_YAML_FILE.name}:")
    print(
        f"Global Defaults: concurrency={defaults['concurrency']} | "
        f"timeout={defaults['timeout']}s | "
        f"retries={defaults['retries']}"
    )
    print(f"Default Normalizer: {defaults['normalizer']}")
    print(f"Default Reviewer:   {defaults['reviewer']}")
    print("-" * 80)
    for alias, info in models.items():
        if isinstance(info, dict):
            mid = info.get("id", alias)
            desc = info.get("description", "")
            print(f"  * {alias:18} -> {mid:24}")
            if desc:
                print(f"    Desc: {desc}")
        else:
            print(f"  * {alias:18} -> {info}")
    print("=" * 80)
