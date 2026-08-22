"""Locked data-generating processes for v14 certainty-stability validation."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from topic_miner.advanced_methods import JOINT_STATE_ORDER, joint_state
from topic_miner.certainty_stability import classify_fractional_change


@dataclass(frozen=True)
class SimulatedPair:
    carbon: np.ndarray
    energy: np.ndarray
    true_early_state: str
    true_late_state: str
    true_regime_shift: bool
    early_changes: tuple[float, float]
    late_changes: tuple[float, float]


def change_for_state(state: str, rng: np.random.Generator) -> float:
    if state == "stable":
        return float(rng.uniform(-0.02, 0.02))
    magnitude = float(rng.uniform(0.20, 0.60))
    return magnitude if state == "rise" else -magnitude


def piecewise_signal(early_change: float, late_change: float) -> np.ndarray:
    early_end = float(np.log1p(early_change))
    late_end = early_end + float(np.log1p(late_change))
    early = np.linspace(0.0, early_end, 17)
    late = np.linspace(early_end, late_end, 17)
    return np.concatenate([early, late])


def paired_ar1_noise(
    n: int,
    marginal_sd: float,
    rho: float,
    cross_correlation: float,
    rng: np.random.Generator,
) -> np.ndarray:
    correlation = np.array(
        [[1.0, cross_correlation], [cross_correlation, 1.0]], dtype=float
    )
    marginal_covariance = correlation * marginal_sd**2
    innovation_covariance = marginal_covariance * (1 - rho**2)
    output = np.empty((n, 2), dtype=float)
    output[0] = rng.multivariate_normal(np.zeros(2), marginal_covariance)
    innovations = rng.multivariate_normal(
        np.zeros(2), innovation_covariance, size=n - 1
    )
    for index in range(1, n):
        output[index] = rho * output[index - 1] + innovations[index - 1]
    return output


def states_from_changes(carbon_change: float, energy_change: float) -> str:
    return joint_state(
        classify_fractional_change(carbon_change),
        classify_fractional_change(energy_change),
    )


def simulate_pair(
    family: str,
    noise_sd: float,
    rng: np.random.Generator,
) -> SimulatedPair:
    if family == "STABLE_FAR_FROM_BOUNDARY":
        true_state = str(rng.choice(JOINT_STATE_ORDER))
        carbon_state, energy_state = (
            part.replace("CO2 ", "").replace("energy ", "")
            for part in true_state.split(" | ")
        )
        early_changes = (
            change_for_state(carbon_state, rng),
            change_for_state(energy_state, rng),
        )
        late_changes = (
            change_for_state(carbon_state, rng),
            change_for_state(energy_state, rng),
        )
        true_early = true_late = true_state
    elif family == "BOUNDARY_SENSITIVE_NO_REGIME_SHIFT":
        directions = rng.choice([-1.0, 1.0], size=2)
        magnitudes = rng.uniform(0.03, 0.07, size=2)
        changes = tuple(float(a * b) for a, b in zip(directions, magnitudes, strict=True))
        early_changes = changes
        late_changes = changes
        true_early = true_late = states_from_changes(*changes)
    elif family == "GENUINE_REGIME_SHIFT":
        early_index = int(rng.integers(0, len(JOINT_STATE_ORDER)))
        late_index = int(rng.integers(0, len(JOINT_STATE_ORDER) - 1))
        if late_index >= early_index:
            late_index += 1
        true_early = JOINT_STATE_ORDER[early_index]
        true_late = JOINT_STATE_ORDER[late_index]
        early_carbon, early_energy = (
            part.replace("CO2 ", "").replace("energy ", "")
            for part in true_early.split(" | ")
        )
        late_carbon, late_energy = (
            part.replace("CO2 ", "").replace("energy ", "")
            for part in true_late.split(" | ")
        )
        early_changes = (
            change_for_state(early_carbon, rng),
            change_for_state(early_energy, rng),
        )
        late_changes = (
            change_for_state(late_carbon, rng),
            change_for_state(late_energy, rng),
        )
    else:
        raise ValueError(f"Unknown simulation family: {family}")

    carbon_signal = piecewise_signal(early_changes[0], late_changes[0])
    energy_signal = piecewise_signal(early_changes[1], late_changes[1])
    noise = paired_ar1_noise(34, noise_sd, 0.55, 0.35, rng)
    carbon = np.exp(1.0 + carbon_signal + noise[:, 0])
    energy = np.exp(7.0 + energy_signal + noise[:, 1])
    return SimulatedPair(
        carbon=carbon,
        energy=energy,
        true_early_state=true_early,
        true_late_state=true_late,
        true_regime_shift=true_early != true_late,
        early_changes=early_changes,
        late_changes=late_changes,
    )


__all__ = [
    "SimulatedPair",
    "change_for_state",
    "paired_ar1_noise",
    "piecewise_signal",
    "simulate_pair",
    "states_from_changes",
]
