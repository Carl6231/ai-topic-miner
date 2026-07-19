from __future__ import annotations

from typing import Any

import numpy as np


def project_simplex(values: np.ndarray) -> np.ndarray:
    """Euclidean projection onto nonnegative weights summing to one."""
    vector = np.asarray(values, dtype=float)
    if vector.ndim != 1 or vector.size == 0:
        raise ValueError("Simplex projection requires a non-empty vector")
    ordered = np.sort(vector)[::-1]
    cumulative = np.cumsum(ordered) - 1.0
    indices = np.arange(1, vector.size + 1)
    valid = ordered - cumulative / indices > 0
    rho = int(indices[valid][-1])
    theta = cumulative[rho - 1] / rho
    return np.maximum(vector - theta, 0.0)


def fit_synthetic_control(
    treated_pre: np.ndarray,
    donor_pre: np.ndarray,
    ridge: float = 1e-6,
    max_iter: int = 20_000,
    tolerance: float = 1e-11,
) -> dict[str, Any]:
    """Fit convex donor weights by projected gradient descent."""
    target = np.asarray(treated_pre, dtype=float).reshape(-1)
    donors = np.asarray(donor_pre, dtype=float)
    if donors.ndim != 2 or donors.shape[0] != target.size:
        raise ValueError("donor_pre must be time/features by donors")
    if donors.shape[1] < 2 or not np.isfinite(donors).all() or not np.isfinite(target).all():
        raise ValueError("Synthetic control requires at least two complete donors")
    gram = donors.T @ donors + ridge * np.eye(donors.shape[1])
    lipschitz = 2.0 * float(np.linalg.eigvalsh(gram).max())
    step = 1.0 / max(lipschitz, 1e-12)
    weights = np.repeat(1.0 / donors.shape[1], donors.shape[1])
    for iteration in range(1, max_iter + 1):
        gradient = 2.0 * (donors.T @ (donors @ weights - target) + ridge * weights)
        updated = project_simplex(weights - step * gradient)
        if np.linalg.norm(updated - weights, ord=1) < tolerance:
            weights = updated
            break
        weights = updated
    fitted = donors @ weights
    rmspe = float(np.sqrt(np.mean(np.square(target - fitted))))
    return {
        "weights": weights,
        "fitted_pre": fitted,
        "pre_rmspe": rmspe,
        "iterations": iteration,
    }


def assess_policy_claim(
    donor_count: int,
    pre_rmspe_ratio: float,
    exposure_first_stage_pp: float,
    placebo_p: float,
    post_gap: float,
    min_donors: int = 10,
    max_pre_rmspe_ratio: float = 0.50,
    min_exposure_first_stage_pp: float = 3.0,
    placebo_p_threshold: float = 0.10,
) -> str:
    if donor_count < min_donors:
        return "BLOCKED_DONOR_COUNT"
    if not np.isfinite(exposure_first_stage_pp) or exposure_first_stage_pp < min_exposure_first_stage_pp:
        return "BLOCKED_FIRST_STAGE"
    if not np.isfinite(pre_rmspe_ratio) or pre_rmspe_ratio > max_pre_rmspe_ratio:
        return "BLOCKED_PREFIT"
    if not np.isfinite(post_gap) or not np.isfinite(placebo_p):
        return "BLOCKED_DATA"
    if post_gap < 0 and placebo_p <= placebo_p_threshold:
        return "SUPPORTED_ASSOCIATIONAL_EVENT_PATTERN"
    if post_gap < 0 and placebo_p <= 0.20:
        return "SUGGESTIVE_EVENT_PATTERN"
    return "NO_EVENT_SIGNAL"
