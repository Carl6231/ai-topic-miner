from __future__ import annotations

import math
from collections.abc import Sequence
from typing import Any

import numpy as np
import pandas as pd


MISMATCH_LABELS = {
    "mortality_lag_mismatch",
    "service_gain_lag_mismatch",
    "double_gap_high_burden",
}


def _strict_row_composite(frame: pd.DataFrame, columns: Sequence[str], mode: str) -> pd.Series:
    values = frame[list(columns)].apply(pd.to_numeric, errors="coerce")
    complete = values.notna().all(axis=1)
    if mode == "arithmetic":
        result = values.mean(axis=1)
    elif mode == "geometric":
        result = np.exp(np.log(values.clip(lower=1e-9)).mean(axis=1))
    elif mode == "bottleneck":
        result = values.min(axis=1)
    else:
        raise ValueError(f"Unknown composite mode: {mode}")
    return result.where(complete)


def add_service_composites(
    panel: pd.DataFrame,
    wash_columns: Sequence[str],
    energy_columns: Sequence[str],
    mode: str,
) -> pd.DataFrame:
    """Create strict two-component WASH and energy measures for one specification."""
    out = panel.copy()
    out["wash_access_spec"] = _strict_row_composite(out, wash_columns, mode)
    out["household_energy_access_spec"] = _strict_row_composite(out, energy_columns, mode)
    return out


def detect_takeoff_year(
    series: pd.Series,
    gain_threshold: float = 10.0,
    rolling_years: int = 5,
    sustain_fraction: float = 0.8,
) -> int | None:
    """Return the first endpoint of a sustained rolling service gain."""
    observed = pd.to_numeric(series, errors="coerce").dropna().sort_index()
    if observed.index.has_duplicates:
        observed = observed.groupby(level=0).mean()
    if len(observed) < rolling_years + 1:
        return None
    years = observed.index.to_numpy(dtype=int)
    values = observed.to_numpy(dtype=float)
    for end_idx in range(rolling_years - 1, len(values)):
        start_idx = end_idx - rolling_years + 1
        if years[end_idx] - years[start_idx] != rolling_years - 1:
            continue
        gain = values[end_idx] - values[start_idx]
        if gain < gain_threshold:
            continue
        future = values[end_idx:]
        if len(future) < 2:
            continue
        sustained_level = values[start_idx] + gain_threshold * sustain_fraction
        if np.nanmedian(future) >= sustained_level and values[-1] >= sustained_level:
            return int(years[end_idx])
    return None


def classify_sequence(
    wash_takeoff_year: int | None,
    energy_takeoff_year: int | None,
    wash_start: float | None,
    energy_start: float | None,
    synchrony_years: int = 3,
    already_high_threshold: float = 90.0,
) -> str:
    if (
        wash_takeoff_year is None
        and energy_takeoff_year is None
        and wash_start is not None
        and energy_start is not None
        and wash_start >= already_high_threshold
        and energy_start >= already_high_threshold
    ):
        return "ALREADY_HIGH_BOTH"
    if wash_takeoff_year is None and energy_takeoff_year is None:
        return "NO_DUAL_TAKEOFF"
    if wash_takeoff_year is None:
        return "ENERGY_ONLY"
    if energy_takeoff_year is None:
        return "WASH_ONLY"
    difference = int(wash_takeoff_year) - int(energy_takeoff_year)
    if abs(difference) <= synchrony_years:
        return "SYNCHRONOUS"
    return "WASH_FIRST" if difference < 0 else "ENERGY_FIRST"


def label_stability_consensus(
    specification_results: pd.DataFrame,
    structural_support_min: float = 0.75,
    strict_support_min: float = 0.80,
    primary_threshold: float = 0.5,
) -> pd.DataFrame:
    """Summarize whether a primary label survives measurement and threshold choices."""
    required = {"country_code", "cause_code", "label", "threshold", "is_primary_spec"}
    missing = required - set(specification_results.columns)
    if missing:
        raise ValueError(f"Missing stability columns: {sorted(missing)}")
    rows: list[dict[str, Any]] = []
    for (country_code, cause_code), group in specification_results.groupby(
        ["country_code", "cause_code"], dropna=False
    ):
        primary_rows = group[group["is_primary_spec"].fillna(False)]
        if primary_rows.empty:
            primary_rows = group[np.isclose(group["threshold"], primary_threshold)].head(1)
        primary_label = str(primary_rows.iloc[0]["label"]) if not primary_rows.empty else "missing"
        structural = group[np.isclose(group["threshold"], primary_threshold)]
        strict = group[group["threshold"] > primary_threshold]
        structural_support = float(structural["label"].eq(primary_label).mean()) if len(structural) else 0.0
        strict_support = float(strict["label"].eq(primary_label).mean()) if len(strict) else 0.0
        stable = (
            primary_label in MISMATCH_LABELS
            and structural_support >= structural_support_min
            and strict_support >= strict_support_min
        )
        if stable:
            status = "STABLE_MISMATCH_CORE"
        elif primary_label in MISMATCH_LABELS:
            status = "MEASUREMENT_OR_THRESHOLD_SENSITIVE"
        else:
            status = "NO_PRIMARY_MISMATCH"
        rows.append(
            {
                "country_code": country_code,
                "cause_code": cause_code,
                "primary_label": primary_label,
                "structural_support": structural_support,
                "strict_threshold_support": strict_support,
                "stable_core": stable,
                "stability_status": status,
                "specification_count": int(len(group)),
            }
        )
    return pd.DataFrame(rows)


def temporal_replication_status(discovery_label: str, validation_label: str) -> str:
    # Synchronized progress is informative but is not a mismatch to be replicated.
    discovery_signal = discovery_label in MISMATCH_LABELS
    validation_signal = validation_label in MISMATCH_LABELS
    if discovery_label == validation_label and discovery_signal:
        return "PERSISTENT"
    if discovery_signal and not validation_signal:
        return "RESOLVED_OR_NOT_REPLICATED"
    if not discovery_signal and validation_signal:
        return "EMERGENT_IN_VALIDATION"
    if discovery_signal and validation_signal:
        return "CHANGED_TYPE"
    return "NO_MISMATCH_IN_EITHER_PERIOD"


def robust_z(values: pd.Series) -> pd.Series:
    numeric = pd.to_numeric(values, errors="coerce")
    median = numeric.median()
    mad = (numeric - median).abs().median()
    if pd.notna(mad) and mad > 0:
        return 0.67448975 * (numeric - median) / mad
    std = numeric.std(ddof=0)
    if pd.notna(std) and std > 0:
        return (numeric - numeric.mean()) / std
    return pd.Series(0.0, index=numeric.index)


def endpoint_change(
    frame: pd.DataFrame,
    column: str,
    start_window: tuple[int, int],
    end_window: tuple[int, int],
    lower_is_better: bool = False,
) -> tuple[float, float, float] | None:
    observed = frame[["year", column]].dropna()
    start = observed.loc[observed["year"].between(*start_window), column]
    end = observed.loc[observed["year"].between(*end_window), column]
    if start.empty or end.empty:
        return None
    start_value = float(start.median())
    end_value = float(end.median())
    if lower_is_better:
        change = math.log1p(start_value) - math.log1p(end_value)
    else:
        change = end_value - start_value
    return start_value, end_value, change
