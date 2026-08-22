"""Advanced, auditable methods for the child-survival pressure study.

The functions in this module are deliberately explicit. They support a
descriptive country-year screen and do not convert ecological associations
into causal effects.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from math import log
from typing import Iterable, Sequence

import numpy as np
import pandas as pd
from scipy import stats
from sklearn.decomposition import PCA
from sklearn.metrics import (
    adjusted_rand_score,
    cohen_kappa_score,
    f1_score,
    normalized_mutual_info_score,
    silhouette_score,
)
from sklearn.mixture import GaussianMixture
from sklearn.preprocessing import StandardScaler


DEFAULT_STABLE_FRACTION = 0.05
DEFAULT_STABLE_LOG_THRESHOLD = float(np.log1p(DEFAULT_STABLE_FRACTION))
DEFAULT_MIN_SEGMENT = 8
DEFAULT_BIC_IMPROVEMENT = 6.0

STATE_ORDER = ("decline", "stable", "rise")
JOINT_STATE_ORDER = tuple(
    f"CO2 {carbon} | energy {energy}"
    for carbon in STATE_ORDER
    for energy in STATE_ORDER
)


@dataclass(frozen=True)
class TrajectoryFit:
    """One transparent log-scale trajectory fit."""

    n_observations: int
    first_year: int
    last_year: int
    model: str
    breakpoint_year: int | None
    pre_slope: float
    post_slope: float
    fitted_log_change: float
    fitted_fraction_change: float
    state: str
    magnitude: str
    shape: str
    r_squared: float
    bic_linear: float
    bic_segmented: float | None
    fitted_log_values: np.ndarray
    residuals: np.ndarray

    def audit_fields(self, prefix: str) -> dict[str, float | int | str | None]:
        return {
            f"{prefix}_n_observations": self.n_observations,
            f"{prefix}_first_year": self.first_year,
            f"{prefix}_last_year": self.last_year,
            f"{prefix}_model": self.model,
            f"{prefix}_breakpoint_year": self.breakpoint_year,
            f"{prefix}_pre_slope_log_per_year": self.pre_slope,
            f"{prefix}_post_slope_log_per_year": self.post_slope,
            f"{prefix}_fitted_log_change": self.fitted_log_change,
            f"{prefix}_fitted_fraction_change": self.fitted_fraction_change,
            f"{prefix}_state": self.state,
            f"{prefix}_magnitude": self.magnitude,
            f"{prefix}_shape": self.shape,
            f"{prefix}_r_squared": self.r_squared,
            f"{prefix}_bic_linear": self.bic_linear,
            f"{prefix}_bic_segmented": self.bic_segmented,
        }


def _validate_series(years: Sequence[int], values: Sequence[float]) -> tuple[np.ndarray, np.ndarray]:
    year_array = np.asarray(years, dtype=float)
    value_array = np.asarray(values, dtype=float)
    keep = np.isfinite(year_array) & np.isfinite(value_array) & (value_array > 0)
    year_array = year_array[keep]
    value_array = value_array[keep]
    if year_array.size < 10:
        raise ValueError("At least 10 positive observations are required")
    order = np.argsort(year_array)
    year_array = year_array[order]
    value_array = value_array[order]
    if np.unique(year_array).size != year_array.size:
        raise ValueError("Years must be unique within a trajectory")
    return year_array, value_array


def _ols_fit(design: np.ndarray, outcome: np.ndarray) -> tuple[np.ndarray, np.ndarray, float]:
    coefficients, *_ = np.linalg.lstsq(design, outcome, rcond=None)
    fitted = design @ coefficients
    residuals = outcome - fitted
    sse = float(np.sum(residuals**2))
    return coefficients, fitted, max(sse, np.finfo(float).tiny)


def _bic(sse: float, n: int, parameters: int) -> float:
    return float(n * np.log(sse / n) + parameters * np.log(n))


def classify_log_change(
    log_change: float,
    stable_log_threshold: float = DEFAULT_STABLE_LOG_THRESHOLD,
) -> str:
    if abs(log_change) <= stable_log_threshold:
        return "stable"
    return "rise" if log_change > 0 else "decline"


def magnitude_from_log_change(
    log_change: float,
    stable_fraction: float = DEFAULT_STABLE_FRACTION,
) -> str:
    fraction = abs(float(np.expm1(log_change)))
    if fraction <= stable_fraction:
        return "stable"
    if fraction < 0.20:
        return "small"
    if fraction < 0.50:
        return "moderate"
    return "large"


def fit_segmented_trajectory(
    years: Sequence[int],
    values: Sequence[float],
    *,
    stable_fraction: float = DEFAULT_STABLE_FRACTION,
    min_segment: int = DEFAULT_MIN_SEGMENT,
    bic_improvement: float = DEFAULT_BIC_IMPROVEMENT,
) -> TrajectoryFit:
    """Fit a linear or one-break continuous segmented log trajectory.

    A breakpoint is retained only when it improves BIC by at least
    ``bic_improvement``. The main state is based on fitted start-to-end change;
    a five-percent band is treated as practically stable by default.
    """

    year_array, value_array = _validate_series(years, values)
    n = year_array.size
    time = year_array - year_array[0]
    log_values = np.log(value_array)

    linear_design = np.column_stack([np.ones(n), time])
    linear_coef, linear_fitted, linear_sse = _ols_fit(linear_design, log_values)
    linear_bic = _bic(linear_sse, n, 2)

    best: dict[str, object] | None = None
    if n >= 2 * min_segment:
        for position in range(min_segment, n - min_segment + 1):
            tau = float(time[position - 1])
            hinge = np.clip(time - tau, 0.0, None)
            design = np.column_stack([np.ones(n), time, hinge])
            coef, fitted, sse = _ols_fit(design, log_values)
            candidate = {
                "position": position,
                "tau": tau,
                "coef": coef,
                "fitted": fitted,
                "sse": sse,
                "bic": _bic(sse, n, 3),
            }
            if best is None or float(candidate["bic"]) < float(best["bic"]):
                best = candidate

    use_segmented = bool(
        best is not None
        and linear_sse > n * 1e-20
        and float(best["sse"]) < linear_sse * (1.0 - 1e-8)
        and linear_bic - float(best["bic"]) >= bic_improvement
    )
    if use_segmented:
        coefficients = np.asarray(best["coef"], dtype=float)
        fitted = np.asarray(best["fitted"], dtype=float)
        pre_slope = float(coefficients[1])
        post_slope = float(coefficients[1] + coefficients[2])
        breakpoint_year = int(round(year_array[0] + float(best["tau"])))
        model = "segmented"
        segmented_bic: float | None = float(best["bic"])
    else:
        fitted = linear_fitted
        pre_slope = post_slope = float(linear_coef[1])
        breakpoint_year = None
        model = "linear"
        segmented_bic = float(best["bic"]) if best is not None else None

    residuals = log_values - fitted
    total_sst = float(np.sum((log_values - log_values.mean()) ** 2))
    total_sse = float(np.sum(residuals**2))
    r_squared = 1.0 - total_sse / total_sst if total_sst > 0 else 1.0
    fitted_log_change = float(fitted[-1] - fitted[0])
    stable_log_threshold = float(np.log1p(stable_fraction))
    state = classify_log_change(fitted_log_change, stable_log_threshold)
    magnitude = magnitude_from_log_change(fitted_log_change, stable_fraction)

    shape = state
    if use_segmented and breakpoint_year is not None:
        first_duration = max(breakpoint_year - int(year_array[0]), 1)
        second_duration = max(int(year_array[-1]) - breakpoint_year, 1)
        first_change = pre_slope * first_duration
        second_change = post_slope * second_duration
        both_material = (
            abs(first_change) > stable_log_threshold
            and abs(second_change) > stable_log_threshold
        )
        if both_material and pre_slope > 0 > post_slope:
            shape = "rise_then_fall"
        elif both_material and pre_slope < 0 < post_slope:
            shape = "fall_then_rise"
        else:
            shape = f"segmented_{state}"

    return TrajectoryFit(
        n_observations=int(n),
        first_year=int(year_array[0]),
        last_year=int(year_array[-1]),
        model=model,
        breakpoint_year=breakpoint_year,
        pre_slope=pre_slope,
        post_slope=post_slope,
        fitted_log_change=fitted_log_change,
        fitted_fraction_change=float(np.expm1(fitted_log_change)),
        state=state,
        magnitude=magnitude,
        shape=shape,
        r_squared=float(r_squared),
        bic_linear=float(linear_bic),
        bic_segmented=segmented_bic,
        fitted_log_values=fitted,
        residuals=residuals,
    )


def joint_state(carbon_state: str, energy_state: str) -> str:
    if carbon_state not in STATE_ORDER or energy_state not in STATE_ORDER:
        raise ValueError("Joint state requires decline, stable, or rise for both dimensions")
    return f"CO2 {carbon_state} | energy {energy_state}"


def _circular_block_indices(n: int, block_length: int, rng: np.random.Generator) -> np.ndarray:
    if not 1 <= block_length <= n:
        raise ValueError("Block length must be between one and the series length")
    output: list[int] = []
    while len(output) < n:
        start = int(rng.integers(0, n))
        output.extend((start + offset) % n for offset in range(block_length))
    return np.asarray(output[:n], dtype=int)


def block_bootstrap_membership(
    years: Sequence[int],
    carbon_values: Sequence[float],
    energy_values: Sequence[float],
    *,
    replicates: int = 400,
    block_length: int = 4,
    stable_fraction: float = DEFAULT_STABLE_FRACTION,
    random_state: int = 20260717,
) -> dict[str, float | int | str]:
    """Estimate joint-class membership by paired residual block bootstrap."""

    year_array, carbon_array = _validate_series(years, carbon_values)
    energy_years, energy_array = _validate_series(years, energy_values)
    if not np.array_equal(year_array, energy_years):
        raise ValueError("Carbon and energy trajectories must use the same years")
    carbon_fit = fit_segmented_trajectory(
        year_array, carbon_array, stable_fraction=stable_fraction
    )
    energy_fit = fit_segmented_trajectory(
        year_array, energy_array, stable_fraction=stable_fraction
    )
    residual_pairs = np.column_stack([carbon_fit.residuals, energy_fit.residuals])
    residual_pairs -= residual_pairs.mean(axis=0, keepdims=True)
    fitted_pairs = np.column_stack(
        [carbon_fit.fitted_log_values, energy_fit.fitted_log_values]
    )

    rng = np.random.default_rng(random_state)
    counts: Counter[str] = Counter()
    for _ in range(replicates):
        indices = _circular_block_indices(len(year_array), block_length, rng)
        simulated = np.exp(fitted_pairs + residual_pairs[indices])
        carbon_boot = fit_segmented_trajectory(
            year_array, simulated[:, 0], stable_fraction=stable_fraction
        )
        energy_boot = fit_segmented_trajectory(
            year_array, simulated[:, 1], stable_fraction=stable_fraction
        )
        counts[joint_state(carbon_boot.state, energy_boot.state)] += 1

    probabilities = {
        label: counts.get(label, 0) / replicates for label in JOINT_STATE_ORDER
    }
    top_label = max(probabilities, key=probabilities.get)
    nonzero = np.asarray([value for value in probabilities.values() if value > 0])
    entropy = float(-(nonzero * np.log(nonzero)).sum() / np.log(len(JOINT_STATE_ORDER)))
    output: dict[str, float | int | str] = {
        "bootstrap_replicates": replicates,
        "block_length": block_length,
        "bootstrap_top_joint_state": top_label,
        "bootstrap_top_probability": probabilities[top_label],
        "bootstrap_normalized_entropy": entropy,
    }
    for label, probability in probabilities.items():
        key = "prob_" + label.lower().replace(" ", "_").replace("|", "and")
        output[key] = probability
    return output


def classify_benchmark(
    years: Sequence[int],
    values: Sequence[float],
    method: str,
    *,
    stable_fraction: float = DEFAULT_STABLE_FRACTION,
) -> str:
    year_array, value_array = _validate_series(years, values)
    stable_log_threshold = float(np.log1p(stable_fraction))
    if method == "segmented":
        return fit_segmented_trajectory(
            year_array, value_array, stable_fraction=stable_fraction
        ).state
    if method == "endpoint":
        change = float(np.log(value_array[-1] / value_array[0]))
    elif method == "five_year_mean":
        if len(value_array) < 10:
            raise ValueError("Five-year mean classification needs at least ten observations")
        change = float(np.log(value_array[-5:].mean() / value_array[:5].mean()))
    elif method == "theil_sen":
        slope = float(stats.theilslopes(np.log(value_array), year_array).slope)
        change = slope * float(year_array[-1] - year_array[0])
    else:
        raise ValueError(f"Unknown benchmark method: {method}")
    return classify_log_change(change, stable_log_threshold)


def benchmark_joint_methods(
    years: Sequence[int],
    carbon_values: Sequence[float],
    energy_values: Sequence[float],
    *,
    stable_fraction: float = DEFAULT_STABLE_FRACTION,
) -> dict[str, str]:
    methods = ("segmented", "endpoint", "five_year_mean", "theil_sen")
    output: dict[str, str] = {}
    for method in methods:
        carbon_state = classify_benchmark(
            years, carbon_values, method, stable_fraction=stable_fraction
        )
        energy_state = classify_benchmark(
            years, energy_values, method, stable_fraction=stable_fraction
        )
        output[method] = joint_state(carbon_state, energy_state)
    return output


def method_agreement_table(records: pd.DataFrame, reference: str = "segmented") -> pd.DataFrame:
    rows: list[dict[str, float | int | str]] = []
    reference_values = records[reference]
    for method in [column for column in records if column != reference]:
        compared = records[method]
        rows.append(
            {
                "reference_method": reference,
                "comparison_method": method,
                "n_countries": int(len(records)),
                "agreement_percent": float((reference_values == compared).mean() * 100),
                "cohen_kappa": float(cohen_kappa_score(reference_values, compared)),
            }
        )
    return pd.DataFrame(rows)


def log_mean(first: float, last: float) -> float:
    if first <= 0 or last <= 0:
        raise ValueError("Log-mean decomposition requires positive values")
    if np.isclose(first, last):
        return float(first)
    return float((last - first) / (np.log(last) - np.log(first)))


def kaya_lmdi_per_capita(
    carbon_first: float,
    carbon_last: float,
    energy_first: float,
    energy_last: float,
    gdp_first: float,
    gdp_last: float,
) -> dict[str, float]:
    """Exact additive LMDI decomposition of per-capita carbon change.

    C/P = (GDP/P) * (E/GDP) * (C/E). GDP is PPP GDP per capita here;
    the identity is arithmetic and does not imply a mechanism.
    """

    values = [
        carbon_first,
        carbon_last,
        energy_first,
        energy_last,
        gdp_first,
        gdp_last,
    ]
    if any(not np.isfinite(value) or value <= 0 for value in values):
        raise ValueError("Kaya inputs must all be finite and positive")
    weight = log_mean(carbon_first, carbon_last)
    affluence = weight * np.log(gdp_last / gdp_first)
    energy_intensity = weight * np.log(
        (energy_last / gdp_last) / (energy_first / gdp_first)
    )
    carbon_intensity = weight * np.log(
        (carbon_last / energy_last) / (carbon_first / energy_first)
    )
    observed_change = carbon_last - carbon_first
    reconstructed = affluence + energy_intensity + carbon_intensity
    return {
        "observed_co2_pc_change": float(observed_change),
        "affluence_contribution": float(affluence),
        "energy_intensity_contribution": float(energy_intensity),
        "carbon_intensity_contribution": float(carbon_intensity),
        "reconstructed_change": float(reconstructed),
        "closure_error": float(reconstructed - observed_change),
    }


def trajectory_feature_matrix(
    carbon_wide: pd.DataFrame,
    energy_wide: pd.DataFrame,
) -> tuple[np.ndarray, list[str], np.ndarray]:
    common = carbon_wide.index.intersection(energy_wide.index)
    carbon = carbon_wide.loc[common].to_numpy(dtype=float)
    energy = energy_wide.loc[common].to_numpy(dtype=float)
    if np.any(carbon <= 0) or np.any(energy <= 0):
        raise ValueError("Trajectory clustering requires positive values")
    carbon_log_ratio = np.log(carbon / carbon[:, [0]])
    energy_log_ratio = np.log(energy / energy[:, [0]])
    features = np.column_stack([carbon_log_ratio, energy_log_ratio])
    scaled = StandardScaler().fit_transform(features)
    full_pca = PCA().fit(scaled)
    cumulative = np.cumsum(full_pca.explained_variance_ratio_)
    n_components = int(min(10, np.searchsorted(cumulative, 0.95) + 1))
    scores = PCA(n_components=n_components, random_state=20260717).fit_transform(scaled)
    return scores, common.astype(str).tolist(), features


def fit_trajectory_mixture(
    carbon_wide: pd.DataFrame,
    energy_wide: pd.DataFrame,
    *,
    min_classes: int = 2,
    max_classes: int = 8,
    min_class_size: int = 5,
    random_state: int = 20260717,
) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, float | int]]:
    """Fit and select a probabilistic Gaussian trajectory mixture."""

    scores, country_codes, _ = trajectory_feature_matrix(carbon_wide, energy_wide)
    selection_rows: list[dict[str, float | int | bool]] = []
    fitted: dict[int, GaussianMixture] = {}
    for classes in range(min_classes, max_classes + 1):
        model = GaussianMixture(
            n_components=classes,
            covariance_type="diag",
            n_init=30,
            reg_covar=1e-5,
            random_state=random_state,
        ).fit(scores)
        labels = model.predict(scores)
        counts = np.bincount(labels, minlength=classes)
        eligible = bool(counts.min() >= min_class_size)
        selection_rows.append(
            {
                "n_classes": classes,
                "bic": float(model.bic(scores)),
                "aic": float(model.aic(scores)),
                "silhouette": float(silhouette_score(scores, labels)),
                "min_class_size": int(counts.min()),
                "eligible": eligible,
            }
        )
        fitted[classes] = model

    selection = pd.DataFrame(selection_rows)
    eligible = selection[selection["eligible"]]
    if eligible.empty:
        raise RuntimeError("No trajectory mixture met the minimum class-size rule")
    selected_classes = int(eligible.sort_values("bic").iloc[0]["n_classes"])
    selected = fitted[selected_classes]
    probabilities = selected.predict_proba(scores)
    labels = probabilities.argmax(axis=1)
    max_probability = probabilities.max(axis=1)
    entropy = -(probabilities * np.log(np.clip(probabilities, 1e-12, None))).sum(axis=1)
    entropy /= np.log(selected_classes)
    assignments = pd.DataFrame(
        {
            "country_code": country_codes,
            "mixture_class": labels + 1,
            "mixture_max_probability": max_probability,
            "mixture_normalized_entropy": entropy,
        }
    )
    for index in range(selected_classes):
        assignments[f"mixture_probability_class_{index + 1}"] = probabilities[:, index]
    metadata: dict[str, float | int] = {
        "selected_classes": selected_classes,
        "n_pca_components": int(scores.shape[1]),
        "selected_bic": float(selected.bic(scores)),
        "selected_aic": float(selected.aic(scores)),
        "selected_silhouette": float(silhouette_score(scores, labels)),
    }
    return assignments, selection, metadata


def compare_rule_and_mixture(rule_labels: Sequence[str], mixture_labels: Sequence[int]) -> dict[str, float]:
    return {
        "adjusted_rand_index": float(adjusted_rand_score(rule_labels, mixture_labels)),
        "normalized_mutual_information": float(
            normalized_mutual_info_score(rule_labels, mixture_labels)
        ),
    }


def recovery_metrics(truth: Sequence[str], predicted: Sequence[str]) -> dict[str, float]:
    return {
        "accuracy": float(np.mean(np.asarray(truth) == np.asarray(predicted))),
        "macro_f1": float(f1_score(truth, predicted, average="macro", zero_division=0)),
        "cohen_kappa": float(cohen_kappa_score(truth, predicted)),
    }


def two_way_demean(frame: pd.DataFrame, columns: Iterable[str]) -> pd.DataFrame:
    """Two-way demean columns by country and year for diagnostics."""

    output = pd.DataFrame(index=frame.index)
    for column in columns:
        values = frame[column]
        output[column] = (
            values
            - frame.groupby("country_code")[column].transform("mean")
            - frame.groupby("year")[column].transform("mean")
            + values.mean()
        )
    return output


def dominant_component(row: pd.Series, columns: Sequence[str]) -> str:
    values = {column: abs(float(row[column])) for column in columns}
    return max(values, key=values.get)


__all__ = [
    "DEFAULT_STABLE_FRACTION",
    "DEFAULT_STABLE_LOG_THRESHOLD",
    "JOINT_STATE_ORDER",
    "STATE_ORDER",
    "TrajectoryFit",
    "benchmark_joint_methods",
    "block_bootstrap_membership",
    "classify_benchmark",
    "classify_log_change",
    "compare_rule_and_mixture",
    "dominant_component",
    "fit_segmented_trajectory",
    "fit_trajectory_mixture",
    "joint_state",
    "kaya_lmdi_per_capita",
    "magnitude_from_log_change",
    "method_agreement_table",
    "recovery_metrics",
    "trajectory_feature_matrix",
    "two_way_demean",
]
