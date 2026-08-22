from __future__ import annotations

import numpy as np
import pandas as pd

from topic_miner.advanced_methods import (
    JOINT_STATE_ORDER,
    block_bootstrap_membership,
    classify_log_change,
    fit_segmented_trajectory,
    fit_trajectory_mixture,
    kaya_lmdi_per_capita,
)


def test_near_stable_band_is_symmetric() -> None:
    assert classify_log_change(np.log(1.04)) == "stable"
    assert classify_log_change(np.log(0.96)) == "stable"
    assert classify_log_change(np.log(1.08)) == "rise"
    assert classify_log_change(np.log(0.90)) == "decline"


def test_segmented_fit_recovers_reversal() -> None:
    years = np.arange(1990, 2024)
    breakpoint = 2006
    before = -0.035 * (np.minimum(years, breakpoint) - 1990)
    after = 0.055 * np.maximum(years - breakpoint, 0)
    values = np.exp(4.0 + before + after)
    fitted = fit_segmented_trajectory(years, values)
    assert fitted.model == "segmented"
    assert abs(fitted.breakpoint_year - breakpoint) <= 1
    assert fitted.shape == "fall_then_rise"
    assert fitted.pre_slope < 0 < fitted.post_slope


def test_linear_fit_preserves_monotonic_direction() -> None:
    years = np.arange(1990, 2024)
    values = np.exp(1.0 + 0.03 * (years - 1990))
    fitted = fit_segmented_trajectory(years, values)
    assert fitted.model == "linear"
    assert fitted.state == "rise"
    assert fitted.magnitude == "large"


def test_paired_block_bootstrap_probabilities_sum_to_one() -> None:
    years = np.arange(1990, 2024)
    carbon = np.exp(2.0 - 0.025 * (years - 1990))
    energy = np.exp(5.0 + 0.018 * (years - 1990))
    result = block_bootstrap_membership(
        years,
        carbon,
        energy,
        replicates=40,
        random_state=9,
    )
    probabilities = [
        value for key, value in result.items() if key.startswith("prob_")
    ]
    assert len(probabilities) == len(JOINT_STATE_ORDER)
    assert np.isclose(sum(probabilities), 1.0)
    assert result["bootstrap_top_joint_state"] == "CO2 decline | energy rise"


def test_kaya_lmdi_closes_exactly() -> None:
    result = kaya_lmdi_per_capita(
        carbon_first=2.0,
        carbon_last=3.2,
        energy_first=1000.0,
        energy_last=1300.0,
        gdp_first=9000.0,
        gdp_last=15000.0,
    )
    assert abs(result["closure_error"]) < 1e-10
    assert np.isclose(
        result["reconstructed_change"], result["observed_co2_pc_change"]
    )


def test_trajectory_mixture_returns_probabilities() -> None:
    years = list(range(1990, 2002))
    codes = [f"C{index:02d}" for index in range(16)]
    carbon_rows = []
    energy_rows = []
    for index, _ in enumerate(codes):
        direction = -1 if index < 8 else 1
        time = np.arange(len(years))
        variation = 0.001 * (index + 1) * np.sin(time / 2)
        carbon_rows.append(np.exp(direction * 0.04 * time + variation))
        energy_rows.append(np.exp(direction * 0.03 * time - variation / 2))
    carbon = pd.DataFrame(carbon_rows, index=codes, columns=years)
    energy = pd.DataFrame(energy_rows, index=codes, columns=years)
    assignments, selection, metadata = fit_trajectory_mixture(
        carbon,
        energy,
        min_classes=2,
        max_classes=3,
        min_class_size=3,
        random_state=4,
    )
    assert len(assignments) == len(codes)
    assert metadata["selected_classes"] in {2, 3}
    assert selection["eligible"].any()
    probability_columns = [
        column for column in assignments if column.startswith("mixture_probability_class_")
    ]
    assert np.allclose(assignments[probability_columns].sum(axis=1), 1.0)
