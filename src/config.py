"""Configuration loading and basic validation for the WFTS project."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml


PROJECT_ROOT = Path(__file__).resolve().parents[1]
CONFIG_DIR = PROJECT_ROOT / "config"


def load_yaml(path: str | Path) -> dict[str, Any]:
    """Load one YAML mapping and reject missing or non-mapping files."""
    resolved = Path(path)
    if not resolved.is_absolute():
        resolved = PROJECT_ROOT / resolved
    if not resolved.exists():
        raise FileNotFoundError(f"Configuration file not found: {resolved}")

    with resolved.open("r", encoding="utf-8") as stream:
        data = yaml.safe_load(stream)

    if not isinstance(data, dict):
        raise ValueError(f"Expected a YAML mapping in {resolved}")
    return data


def load_defaults() -> dict[str, Any]:
    """Return project defaults."""
    return load_yaml(CONFIG_DIR / "defaults.yaml")


def load_channel_map() -> dict[str, Any]:
    """Return campaign-dependent channel mappings."""
    return load_yaml(CONFIG_DIR / "channel_map.yaml")


def load_test_labels() -> dict[str, Any]:
    """Return confirmed and provisional test labels."""
    return load_yaml(CONFIG_DIR / "test_labels.yaml")

