from __future__ import annotations

import math
from typing import Any

import numpy as np
import pandas as pd


CORE_METRICS = (
    "under5_death_rate_per_100k",
    "wash_access",
    "household_energy_access",
)
SCREEN_SIGNALS = (
    "synchronized_progress",
    "mortality_lag_mismatch",
    "service_gain_lag_mismatch",
    "double_gap_high_burden",
)


def build_country_year_panel(
    outcomes: pd.DataFrame,
    wdi: pd.DataFrame,
    config: dict[str, Any],
) -> pd.DataFrame:
    if outcomes.empty:
        return pd.DataFrame()

    start_year = int(config["analysis"]["start_year"])
    end_year = int(config["analysis"]["end_year"])
    indicator_specs = config["worldbank"]["indicators"]
    key_by_id = {str(spec["id"]): str(spec["key"]) for spec in indicator_specs}
    screen_causes = {
        str(spec["code"])
        for spec in config["who_ghe"]["causes"]
        if spec.get("screen_enabled", True)
    }
    name_by_code = {
        str(spec["code"]): str(spec.get("slug") or spec["code"])
        for spec in config["who_ghe"]["causes"]
    }

    education_lag = int(config["analysis"].get("female_education_lag_years", 5))
    wdi_frame = wdi[
        wdi["indicator_id"].isin(key_by_id)
        & wdi["year"].between(start_year - education_lag, end_year)
    ].copy()
    wdi_frame["metric"] = wdi_frame["indicator_id"].map(key_by_id)
    country_names = (
        wdi_frame[["country_code", "country_name"]]
        .dropna()
        .drop_duplicates("country_code")
    )
    wide = wdi_frame.pivot_table(
        index=["country_code", "year"],
        columns="metric",
        values="value",
        aggfunc="mean",
    ).reset_index()
    if "female_secondary_enrollment" in wide:
        lagged_education = wide[
            ["country_code", "year", "female_secondary_enrollment"]
        ].copy()
        lagged_education["year"] = lagged_education["year"] + education_lag
        lagged_education = lagged_education.rename(
            columns={
                "female_secondary_enrollment": "female_secondary_enrollment_lagged"
            }
        )
        wide = wide.drop(columns=["female_secondary_enrollment"]).merge(
            lagged_education, on=["country_code", "year"], how="left"
        )
    wide = wide[wide["year"].between(start_year, end_year)]

    groups = config["indicator_groups"]
    for composite_name, component_keys in groups.items():
        missing = set(component_keys) - set(wide.columns)
        if missing:
            wide[composite_name] = np.nan
            continue
        # Both components are required; a one-component mean is not the named composite.
        wide[composite_name] = wide[component_keys].mean(axis=1, skipna=False)

    outcome_frame = outcomes[
        outcomes["year"].between(start_year, end_year)
        & outcomes["complete_under5_age_coverage"].fillna(False).astype(bool)
        & outcomes["cause_code"].astype(str).isin(screen_causes)
    ].copy()
    outcome_frame["cause_slug"] = outcome_frame["cause_code"].astype(str).map(name_by_code)
    panel = outcome_frame.merge(wide, on=["country_code", "year"], how="left")
    panel = panel.merge(country_names, on="country_code", how="left")
    panel["country_name"] = panel["country_name"].fillna(panel["country_code"])
    return panel.sort_values(["cause_code", "country_code", "year"]).reset_index(drop=True)


def _endpoint_trajectory(
    frame: pd.DataFrame,
    metric: str,
    start_window: tuple[int, int],
    end_window: tuple[int, int],
    kind: str,
) -> dict[str, Any]:
    observed = frame[["year", metric]].dropna().sort_values("year")
    start = observed[observed["year"].between(*start_window)]
    end = observed[observed["year"].between(*end_window)]
    result: dict[str, Any] = {
        f"{metric}_n_years": int(observed["year"].nunique()),
        f"{metric}_year_min": int(observed["year"].min()) if not observed.empty else pd.NA,
        f"{metric}_year_max": int(observed["year"].max()) if not observed.empty else pd.NA,
        f"{metric}_start": np.nan,
        f"{metric}_end": np.nan,
        f"{metric}_start_year": pd.NA,
        f"{metric}_end_year": pd.NA,
        f"{metric}_annual_change": np.nan,
    }
    if start.empty or end.empty:
        return result

    start_value = float(start[metric].median())
    end_value = float(end[metric].median())
    start_year = float(start["year"].median())
    end_year = float(end["year"].median())
    span = end_year - start_year
    if not math.isfinite(span) or span <= 0:
        return result

    if kind == "lower_log_better":
        annual_change = (math.log1p(start_value) - math.log1p(end_value)) / span
    elif kind == "higher_log_better":
        annual_change = (math.log1p(end_value) - math.log1p(start_value)) / span
    elif kind == "lower_better":
        annual_change = (start_value - end_value) / span
    else:
        annual_change = (end_value - start_value) / span

    result.update(
        {
            f"{metric}_start": start_value,
            f"{metric}_end": end_value,
            f"{metric}_start_year": start_year,
            f"{metric}_end_year": end_year,
            f"{metric}_annual_change": annual_change,
        }
    )
    return result


def _robust_z(values: pd.Series) -> pd.Series:
    numeric = pd.to_numeric(values, errors="coerce")
    median = numeric.median()
    mad = (numeric - median).abs().median()
    if pd.notna(mad) and mad > 0:
        return 0.67448975 * (numeric - median) / mad
    std = numeric.std(ddof=0)
    if pd.notna(std) and std > 0:
        return (numeric - numeric.mean()) / std
    return pd.Series(0.0, index=values.index)


def _apply_labels(frame: pd.DataFrame, threshold: float) -> pd.DataFrame:
    out = frame.copy()
    out["synchronized_progress"] = (
        out["z_mortality_improvement"].ge(threshold)
        & out["z_wash_gain"].ge(0)
        & out["z_energy_gain"].ge(0)
    )
    out["mortality_lag_mismatch"] = (
        out["z_mortality_improvement"].le(-threshold)
        & out["z_wash_gain"].ge(threshold)
        & out["z_energy_gain"].ge(threshold)
    )
    out["service_gain_lag_mismatch"] = (
        out["z_mortality_improvement"].ge(threshold)
        & out["z_wash_gain"].le(-threshold)
        & out["z_energy_gain"].le(-threshold)
    )
    out["double_gap_high_burden"] = (
        out["z_final_mortality"].ge(threshold)
        & out["z_final_wash"].le(-threshold)
        & out["z_final_energy"].le(-threshold)
    )

    labels = np.full(len(out), "mixed_or_no_clear_signal", dtype=object)
    labels[out["synchronized_progress"].to_numpy()] = "synchronized_progress"
    labels[out["service_gain_lag_mismatch"].to_numpy()] = "service_gain_lag_mismatch"
    labels[out["mortality_lag_mismatch"].to_numpy()] = "mortality_lag_mismatch"
    labels[out["double_gap_high_burden"].to_numpy()] = "double_gap_high_burden"
    out["screen_label"] = labels
    return out


def summarize_trajectories(panel: pd.DataFrame, config: dict[str, Any]) -> pd.DataFrame:
    if panel.empty:
        return pd.DataFrame()

    analysis = config["analysis"]
    start_window = tuple(map(int, analysis.get("start_window", [2000, 2004])))
    end_window = tuple(map(int, analysis.get("end_window", [2017, 2021])))
    min_years = int(analysis.get("min_years_per_core_metric", 10))
    min_span = int(analysis.get("min_endpoint_span_years", 15))
    threshold = float(analysis.get("robust_z_threshold", 0.5))
    z_clip = float(analysis.get("robust_z_clip", 5.0))
    metric_kinds = {
        "under5_death_rate_per_100k": "lower_log_better",
        "under5_deaths": "lower_log_better",
        "wash_access": "higher_better",
        "household_energy_access": "higher_better",
        "health_spending_gdp_percent": "higher_better",
        "health_spending_ppp_per_capita": "higher_log_better",
        "female_secondary_enrollment_lagged": "higher_better",
        "fertility_rate": "lower_log_better",
    }

    rows: list[dict[str, Any]] = []
    for (country_code, cause_code), frame in panel.groupby(["country_code", "cause_code"]):
        row: dict[str, Any] = {
            "country_code": country_code,
            "country_name": str(frame["country_name"].dropna().iloc[0]) if frame["country_name"].notna().any() else country_code,
            "cause_code": int(cause_code),
            "cause_name": str(frame["cause_name"].iloc[0]),
            "cause_slug": str(frame["cause_slug"].iloc[0]),
            "requested_start_year": int(analysis["start_year"]),
            "requested_end_year": int(analysis["end_year"]),
            "requested_start_window": f"{start_window[0]}-{start_window[1]}",
            "requested_end_window": f"{end_window[0]}-{end_window[1]}",
        }
        for metric, kind in metric_kinds.items():
            if metric in frame:
                row.update(_endpoint_trajectory(frame, metric, start_window, end_window, kind))
        rows.append(row)

    summary = pd.DataFrame(rows)
    if summary.empty:
        return summary

    eligibility_reasons: list[str] = []
    for _, row in summary.iterrows():
        reasons = []
        for metric in CORE_METRICS:
            if int(row.get(f"{metric}_n_years", 0) or 0) < min_years:
                reasons.append(f"{metric}:fewer_than_{min_years}_years")
                continue
            start_year = row.get(f"{metric}_start_year")
            end_year = row.get(f"{metric}_end_year")
            if pd.isna(start_year) or pd.isna(end_year):
                reasons.append(f"{metric}:missing_endpoint_window")
            elif float(end_year) - float(start_year) < min_span:
                reasons.append(f"{metric}:span_under_{min_span}_years")
        eligibility_reasons.append(";".join(reasons) if reasons else "none")
    summary["exclusion_reason"] = eligibility_reasons
    summary["screen_eligible"] = summary["exclusion_reason"].eq("none")

    eligible = summary[summary["screen_eligible"]].copy()
    scored_groups = []
    for _, cause_frame in eligible.groupby("cause_code"):
        cause_frame = cause_frame.copy()
        cause_frame["z_mortality_improvement"] = _robust_z(
            cause_frame["under5_death_rate_per_100k_annual_change"]
        ).clip(-z_clip, z_clip)
        cause_frame["z_wash_gain"] = _robust_z(cause_frame["wash_access_annual_change"]).clip(-z_clip, z_clip)
        cause_frame["z_energy_gain"] = _robust_z(cause_frame["household_energy_access_annual_change"]).clip(-z_clip, z_clip)
        cause_frame["z_final_mortality"] = _robust_z(
            cause_frame["under5_death_rate_per_100k_end"]
        ).clip(-z_clip, z_clip)
        cause_frame["z_final_wash"] = _robust_z(cause_frame["wash_access_end"]).clip(-z_clip, z_clip)
        cause_frame["z_final_energy"] = _robust_z(cause_frame["household_energy_access_end"]).clip(-z_clip, z_clip)
        cause_frame["service_gain_z"] = cause_frame[["z_wash_gain", "z_energy_gain"]].mean(axis=1)
        cause_frame["trajectory_mismatch_score"] = (
            cause_frame["z_mortality_improvement"] - cause_frame["service_gain_z"]
        )
        cause_frame["double_gap_score"] = cause_frame["z_final_mortality"] - cause_frame[
            ["z_final_wash", "z_final_energy"]
        ].mean(axis=1)
        scored_groups.append(_apply_labels(cause_frame, threshold))

    scored = pd.concat(scored_groups, ignore_index=True) if scored_groups else pd.DataFrame()
    if scored.empty:
        return summary
    unscored = summary[~summary["screen_eligible"]].copy()
    for column in scored.columns:
        if column not in unscored:
            unscored[column] = pd.NA
    unscored["screen_label"] = "excluded_insufficient_coverage"
    return pd.concat([scored, unscored[scored.columns]], ignore_index=True).sort_values(
        ["cause_code", "screen_eligible", "double_gap_score"],
        ascending=[True, False, False],
        na_position="last",
    ).reset_index(drop=True)


def build_mismatch_candidates(
    summary: pd.DataFrame,
    claim_boundary: str = "Descriptive screening signal only; no causal or attributable-death interpretation.",
) -> pd.DataFrame:
    if summary.empty:
        return pd.DataFrame()
    eligible = summary[summary["screen_eligible"].fillna(False).astype(bool)].copy()
    frames = []
    for signal in SCREEN_SIGNALS:
        selected = eligible[eligible[signal].fillna(False).astype(bool)].copy()
        if selected.empty:
            continue
        selected["screen_label"] = signal
        if signal == "double_gap_high_burden":
            selected["priority_score"] = selected["double_gap_score"]
        elif signal == "synchronized_progress":
            selected["priority_score"] = selected[
                ["z_mortality_improvement", "z_wash_gain", "z_energy_gain"]
            ].mean(axis=1)
        else:
            selected["priority_score"] = selected["trajectory_mismatch_score"].abs()
        frames.append(selected)
    if not frames:
        return pd.DataFrame()
    candidates = pd.concat(frames, ignore_index=True)
    candidates["claim_boundary"] = claim_boundary
    return candidates.sort_values(
        ["screen_label", "priority_score"], ascending=[True, False]
    ).reset_index(drop=True)


def threshold_sensitivity(summary: pd.DataFrame, thresholds: list[float]) -> pd.DataFrame:
    eligible = summary[summary.get("screen_eligible", False)].copy()
    if eligible.empty:
        return pd.DataFrame()
    rows = []
    requested_start_year = int(eligible["requested_start_year"].iloc[0])
    requested_end_year = int(eligible["requested_end_year"].iloc[0])
    requested_start_window = str(eligible["requested_start_window"].iloc[0])
    requested_end_window = str(eligible["requested_end_window"].iloc[0])
    for threshold in thresholds:
        labelled = _apply_labels(eligible, float(threshold))
        counts = labelled.groupby(["cause_name", "screen_label"]).size()
        for (cause_name, label), count in counts.items():
            rows.append(
                {
                    "requested_start_year": requested_start_year,
                    "requested_end_year": requested_end_year,
                    "requested_start_window": requested_start_window,
                    "requested_end_window": requested_end_window,
                    "robust_z_threshold": float(threshold),
                    "cause_name": cause_name,
                    "screen_label": label,
                    "country_count": int(count),
                }
            )
    return pd.DataFrame(rows).sort_values(
        ["robust_z_threshold", "cause_name", "screen_label"]
    ).reset_index(drop=True)
