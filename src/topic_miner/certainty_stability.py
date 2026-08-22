"""Certainty-stability estimators for the v14 country evidence states."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, replace
from math import floor
from typing import Mapping, Sequence

import numpy as np

from topic_miner.advanced_methods import (
    JOINT_STATE_ORDER,
    TrajectoryFit,
    fit_segmented_trajectory,
    joint_state,
)


@dataclass(frozen=True)
class WindowMembership:
    deterministic_state: str
    assigned_probability: float
    modal_state: str
    modal_probability: float
    normalized_entropy: float
    probabilities: Mapping[str, float]
    replicates: int
    block_length: int

    @property
    def modal_agreement(self) -> bool:
        return self.modal_state == self.deterministic_state


def classify_fractional_change(change: float, stable_fraction: float = 0.05) -> str:
    """Classify fitted fractional change with symmetric percentage bounds."""

    if not np.isfinite(change):
        raise ValueError("Fractional change must be finite")
    if stable_fraction < 0:
        raise ValueError("Stable fraction must be non-negative")
    if change < -stable_fraction:
        return "decline"
    if change > stable_fraction:
        return "rise"
    return "stable"


def minimum_segment_size(n_observations: int) -> int:
    if n_observations < 10:
        raise ValueError("At least ten observations are required")
    return max(5, floor(n_observations / 4))


def fit_window_trajectory(
    years: Sequence[int],
    values: Sequence[float],
    *,
    stable_fraction: float = 0.05,
    bic_improvement: float = 6.0,
) -> TrajectoryFit:
    """Fit the locked v14 trajectory and apply fractional-change states."""

    n_observations = int(
        np.sum(
            np.isfinite(np.asarray(years, dtype=float))
            & np.isfinite(np.asarray(values, dtype=float))
            & (np.asarray(values, dtype=float) > 0)
        )
    )
    fit = fit_segmented_trajectory(
        years,
        values,
        stable_fraction=stable_fraction,
        min_segment=minimum_segment_size(n_observations),
        bic_improvement=bic_improvement,
    )
    state = classify_fractional_change(fit.fitted_fraction_change, stable_fraction)
    return replace(fit, state=state)


def deterministic_seed(global_seed: int, country_code: str, window: str) -> int:
    text = f"{global_seed}|{country_code}|{window}".encode("utf-8")
    return int.from_bytes(hashlib.sha256(text).digest()[:8], "big") % (2**32 - 1)


def circular_block_indices(
    n: int, block_length: int, rng: np.random.Generator
) -> np.ndarray:
    if not 1 <= block_length <= n:
        raise ValueError("Block length must be between one and the series length")
    output: list[int] = []
    while len(output) < n:
        start = int(rng.integers(0, n))
        output.extend((start + offset) % n for offset in range(block_length))
    return np.asarray(output[:n], dtype=int)


def bootstrap_window_membership(
    years: Sequence[int],
    carbon_values: Sequence[float],
    energy_values: Sequence[float],
    *,
    replicates: int = 1000,
    block_length: int = 4,
    stable_fraction: float = 0.05,
    bic_improvement: float = 6.0,
    random_state: int = 20260718,
) -> tuple[TrajectoryFit, TrajectoryFit, WindowMembership]:
    """Estimate paired nine-state membership within one analysis window."""

    if replicates < 1:
        raise ValueError("Replicates must be positive")
    year_array = np.asarray(years, dtype=float)
    carbon_array = np.asarray(carbon_values, dtype=float)
    energy_array = np.asarray(energy_values, dtype=float)
    keep = (
        np.isfinite(year_array)
        & np.isfinite(carbon_array)
        & np.isfinite(energy_array)
        & (carbon_array > 0)
        & (energy_array > 0)
    )
    year_array = year_array[keep]
    carbon_array = carbon_array[keep]
    energy_array = energy_array[keep]
    order = np.argsort(year_array)
    year_array = year_array[order]
    carbon_array = carbon_array[order]
    energy_array = energy_array[order]
    if len(year_array) < 10 or len(np.unique(year_array)) != len(year_array):
        raise ValueError("At least ten unique paired annual observations are required")

    carbon_fit = fit_window_trajectory(
        year_array,
        carbon_array,
        stable_fraction=stable_fraction,
        bic_improvement=bic_improvement,
    )
    energy_fit = fit_window_trajectory(
        year_array,
        energy_array,
        stable_fraction=stable_fraction,
        bic_improvement=bic_improvement,
    )
    deterministic = joint_state(carbon_fit.state, energy_fit.state)
    residual_pairs = np.column_stack([carbon_fit.residuals, energy_fit.residuals])
    residual_pairs -= residual_pairs.mean(axis=0, keepdims=True)
    fitted_pairs = np.column_stack(
        [carbon_fit.fitted_log_values, energy_fit.fitted_log_values]
    )

    counts = {state: 0 for state in JOINT_STATE_ORDER}
    rng = np.random.default_rng(random_state)
    for _ in range(replicates):
        indices = circular_block_indices(len(year_array), block_length, rng)
        simulated = np.exp(fitted_pairs + residual_pairs[indices])
        carbon_boot = fit_window_trajectory(
            year_array,
            simulated[:, 0],
            stable_fraction=stable_fraction,
            bic_improvement=bic_improvement,
        )
        energy_boot = fit_window_trajectory(
            year_array,
            simulated[:, 1],
            stable_fraction=stable_fraction,
            bic_improvement=bic_improvement,
        )
        counts[joint_state(carbon_boot.state, energy_boot.state)] += 1

    probabilities = {state: counts[state] / replicates for state in JOINT_STATE_ORDER}
    modal_state = max(JOINT_STATE_ORDER, key=lambda state: probabilities[state])
    nonzero = np.asarray([value for value in probabilities.values() if value > 0])
    entropy = float(-(nonzero * np.log(nonzero)).sum() / np.log(len(JOINT_STATE_ORDER)))
    membership = WindowMembership(
        deterministic_state=deterministic,
        assigned_probability=probabilities[deterministic],
        modal_state=modal_state,
        modal_probability=probabilities[modal_state],
        normalized_entropy=entropy,
        probabilities=probabilities,
        replicates=replicates,
        block_length=block_length,
    )
    return carbon_fit, energy_fit, membership


def state_match_probability(
    early: Mapping[str, float], late: Mapping[str, float]
) -> float:
    if set(early) != set(JOINT_STATE_ORDER) or set(late) != set(JOINT_STATE_ORDER):
        raise ValueError("Both distributions must contain the locked nine states")
    if not np.isclose(sum(early.values()), 1.0) or not np.isclose(sum(late.values()), 1.0):
        raise ValueError("State probabilities must each sum to one")
    return float(sum(early[state] * late[state] for state in JOINT_STATE_ORDER))


def evidence_category(
    early: WindowMembership,
    late: WindowMembership,
    stability_probability: float,
    *,
    high_certainty: float = 0.8,
    low_stability: float = 0.2,
    high_stability: float = 0.8,
) -> str:
    windows_certain = (
        early.assigned_probability >= high_certainty
        and late.assigned_probability >= high_certainty
        and early.modal_agreement
        and late.modal_agreement
    )
    if not windows_certain:
        return "WITHIN_WINDOW_UNCERTAIN"
    if stability_probability <= low_stability:
        if early.deterministic_state == late.deterministic_state:
            raise ValueError("Low-stability integrity check failed for identical states")
        return "HIGH_CERTAINTY_LOW_STABILITY"
    if stability_probability >= high_stability:
        return "HIGH_CERTAINTY_HIGH_STABILITY"
    return "HIGH_CERTAINTY_INTERMEDIATE_STABILITY"


def wilson_interval(successes: int, total: int, z: float = 1.959963984540054) -> tuple[float, float]:
    if total <= 0 or not 0 <= successes <= total:
        return float("nan"), float("nan")
    proportion = successes / total
    denominator = 1 + z**2 / total
    center = (proportion + z**2 / (2 * total)) / denominator
    margin = z * np.sqrt(
        proportion * (1 - proportion) / total + z**2 / (4 * total**2)
    ) / denominator
    return float(center - margin), float(center + margin)


def empirical_claim_level(strict_count: int, high_certainty_total: int) -> str:
    if strict_count <= 0 or high_certainty_total <= 0:
        return "METHOD_ONLY"
    percent = strict_count / high_certainty_total * 100
    if strict_count >= 5 and percent >= 5:
        return "REPRODUCIBLE_SUBGROUP"
    return "DOCUMENTED_EXCEPTIONS"


__all__ = [
    "WindowMembership",
    "bootstrap_window_membership",
    "classify_fractional_change",
    "deterministic_seed",
    "empirical_claim_level",
    "evidence_category",
    "fit_window_trajectory",
    "minimum_segment_size",
    "state_match_probability",
    "wilson_interval",
]
