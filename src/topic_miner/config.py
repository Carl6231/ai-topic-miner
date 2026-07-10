from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml


def load_yaml(path: str | Path) -> dict[str, Any]:
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"Config file not found: {path}")
    with path.open("r", encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}
    if not isinstance(data, dict):
        raise ValueError(f"Config root must be a mapping: {path}")
    return data


def get_analysis_config(config: dict[str, Any]) -> dict[str, Any]:
    defaults = {
        "start_year": 1990,
        "end_year": 2023,
        "min_pair_obs": 120,
        "min_pair_countries": 25,
        "min_country_obs": 8,
        "top_n_candidates": 30,
        "countries_only": True,
        "allow_aggregates": False,
    }
    merged = defaults | (config.get("analysis") or {})
    return merged


def worldbank_specs(config: dict[str, Any]) -> list[dict[str, Any]]:
    wb = config.get("worldbank") or {}
    if not wb.get("enabled", False):
        return []
    specs: list[dict[str, Any]] = []
    for item in wb.get("indicators", []) or []:
        spec = dict(item)
        spec["source"] = "worldbank"
        spec["indicator_id"] = spec["id"]
        specs.append(spec)
    return specs


def owid_specs(config: dict[str, Any]) -> list[dict[str, Any]]:
    owid = config.get("owid") or {}
    if not owid.get("enabled", False):
        return []
    specs: list[dict[str, Any]] = []
    for item in owid.get("charts", []) or []:
        spec = dict(item)
        spec["source"] = "owid"
        spec["indicator_id"] = f"owid:{spec['slug']}"
        specs.append(spec)
    return specs


def all_specs(config: dict[str, Any]) -> list[dict[str, Any]]:
    return worldbank_specs(config) + owid_specs(config)


def spec_lookup(config: dict[str, Any]) -> dict[str, dict[str, Any]]:
    lookup: dict[str, dict[str, Any]] = {}
    for spec in all_specs(config):
        lookup[spec["indicator_id"]] = spec
    return lookup
