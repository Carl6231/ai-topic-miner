from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy import stats


EVENT_TIMES = tuple(range(-5, 6))
REFERENCE_EVENT_TIME = -1


@dataclass(frozen=True)
class MatchResult:
    treated_code: str
    cohort: int
    control_codes: tuple[str, ...]
    distances: tuple[float, ...]


def linear_slope(years: np.ndarray, values: np.ndarray) -> float:
    valid = np.isfinite(years) & np.isfinite(values)
    if valid.sum() < 3:
        return np.nan
    return float(np.polyfit(years[valid], values[valid], 1)[0])


def build_pre_treatment_covariates(
    panel: pd.DataFrame,
    cohort: int,
    outcome: str,
) -> pd.DataFrame:
    pre = panel.loc[panel["year"].between(cohort - 5, cohort - 2)].copy()
    if pre.empty:
        return pd.DataFrame()
    rows: list[dict[str, float | str]] = []
    for code, group in pre.groupby("country_code", sort=True):
        group = group.sort_values("year")
        row: dict[str, float | str] = {
            "country_code": str(code),
            "outcome_level": float(group[outcome].mean()),
            "outcome_slope": linear_slope(
                group["year"].to_numpy(float), group[outcome].to_numpy(float)
            ),
        }
        for column in ["log_energy_pc", "log_gdp_pc", "fertility", "log_under5"]:
            row[column] = float(group[column].mean())
        rows.append(row)
    return pd.DataFrame(rows).set_index("country_code")


def match_nearest_controls(
    covariates: pd.DataFrame,
    treated_codes: list[str],
    control_codes: list[str],
    regions: pd.Series,
    matches_per_treated: int = 5,
) -> list[MatchResult]:
    columns = [
        "outcome_level",
        "outcome_slope",
        "log_energy_pc",
        "log_gdp_pc",
        "fertility",
        "log_under5",
    ]
    available = covariates.dropna(subset=columns)
    results: list[MatchResult] = []
    for treated in treated_codes:
        if treated not in available.index:
            continue
        same_region = [
            code
            for code in control_codes
            if code in available.index and regions.get(code) == regions.get(treated)
        ]
        candidate_codes = same_region if len(same_region) >= matches_per_treated else [
            code for code in control_codes if code in available.index
        ]
        if len(candidate_codes) < matches_per_treated:
            continue
        comparison_codes = [treated, *candidate_codes]
        matrix = available.loc[comparison_codes, columns].to_numpy(float)
        scale = matrix.std(axis=0, ddof=0)
        scale[scale < 1e-10] = 1.0
        standardized = (matrix - matrix.mean(axis=0)) / scale
        distances = np.sqrt(((standardized[1:] - standardized[0]) ** 2).sum(axis=1))
        order = np.argsort(distances, kind="stable")[:matches_per_treated]
        selected = tuple(candidate_codes[index] for index in order)
        selected_distances = tuple(float(distances[index]) for index in order)
        results.append(
            MatchResult(
                treated_code=treated,
                cohort=-1,
                control_codes=selected,
                distances=selected_distances,
            )
        )
    return results


def unit_event_effects(
    panel: pd.DataFrame,
    outcome: str,
    match: MatchResult,
) -> pd.DataFrame:
    indexed = panel.set_index(["country_code", "year"])[outcome]
    baseline_year = match.cohort + REFERENCE_EVENT_TIME
    treated_baseline = float(indexed.loc[(match.treated_code, baseline_year)])
    control_baseline = indexed.loc[
        [(code, baseline_year) for code in match.control_codes]
    ].to_numpy(float)
    rows: list[dict[str, float | int | str]] = []
    for event_time in EVENT_TIMES:
        year = match.cohort + event_time
        treated_change = float(indexed.loc[(match.treated_code, year)]) - treated_baseline
        control_change = (
            indexed.loc[[(code, year) for code in match.control_codes]].to_numpy(float)
            - control_baseline
        )
        rows.append(
            {
                "treated_code": match.treated_code,
                "cohort": match.cohort,
                "event_time": event_time,
                "effect": float(treated_change - control_change.mean()),
                "treated_change": treated_change,
                "control_change": float(control_change.mean()),
            }
        )
    return pd.DataFrame(rows)


def bootstrap_event_study(
    unit_effects: pd.DataFrame,
    replicates: int = 1999,
    random_state: int = 20260718,
) -> tuple[pd.DataFrame, np.ndarray]:
    matrix = unit_effects.pivot(
        index="treated_code", columns="event_time", values="effect"
    ).loc[:, list(EVENT_TIMES)]
    values = matrix.to_numpy(float)
    point = values.mean(axis=0)
    rng = np.random.default_rng(random_state)
    bootstrap = np.empty((replicates, len(EVENT_TIMES)), dtype=float)
    for replicate in range(replicates):
        sample = rng.integers(0, len(values), size=len(values))
        bootstrap[replicate] = values[sample].mean(axis=0)
    rows = []
    for index, event_time in enumerate(EVENT_TIMES):
        distribution = bootstrap[:, index]
        lower_tail = ((distribution <= 0).sum() + 1) / (len(distribution) + 1)
        upper_tail = ((distribution >= 0).sum() + 1) / (len(distribution) + 1)
        rows.append(
            {
                "event_time": event_time,
                "estimate": float(point[index]),
                "ci_low": float(np.quantile(distribution, 0.025)),
                "ci_high": float(np.quantile(distribution, 0.975)),
                "bootstrap_standard_error": float(distribution.std(ddof=1)),
                "two_sided_p_value": float(min(1.0, 2 * min(lower_tail, upper_tail))),
                "n_treated_countries": int(len(values)),
            }
        )
    return pd.DataFrame(rows), bootstrap


def joint_pretrend_test(
    event_study: pd.DataFrame,
    bootstrap: np.ndarray,
) -> dict[str, float | int]:
    pre_times = [-5, -4, -3, -2]
    indices = [EVENT_TIMES.index(value) for value in pre_times]
    estimates = event_study.set_index("event_time").loc[pre_times, "estimate"].to_numpy(float)
    covariance = np.cov(bootstrap[:, indices], rowvar=False, ddof=1)
    statistic = float(estimates @ np.linalg.pinv(covariance) @ estimates)
    degrees_freedom = int(np.linalg.matrix_rank(covariance))
    if degrees_freedom == 0:
        p_value = 1.0 if np.allclose(estimates, 0.0) else 0.0
    else:
        p_value = float(stats.chi2.sf(statistic, degrees_freedom))
    return {
        "statistic": statistic,
        "degrees_freedom": degrees_freedom,
        "p_value": p_value,
    }


def standardized_balance(
    covariate_rows: list[dict[str, float | str]],
) -> pd.DataFrame:
    frame = pd.DataFrame(covariate_rows)
    rows = []
    for covariate, group in frame.groupby("covariate", sort=True):
        treated = group.loc[group["group"] == "treated", "value"].to_numpy(float)
        controls = group.loc[group["group"] == "matched_control", "value"].to_numpy(float)
        pooled = np.sqrt((np.var(treated, ddof=1) + np.var(controls, ddof=1)) / 2)
        smd = (treated.mean() - controls.mean()) / pooled if pooled > 0 else 0.0
        rows.append(
            {
                "covariate": covariate,
                "treated_mean": float(treated.mean()),
                "matched_control_mean": float(controls.mean()),
                "standardized_mean_difference": float(smd),
                "absolute_standardized_mean_difference": float(abs(smd)),
            }
        )
    return pd.DataFrame(rows)
