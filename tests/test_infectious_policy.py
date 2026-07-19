import numpy as np

from topic_miner.infectious_policy import (
    assess_policy_claim,
    fit_synthetic_control,
    project_simplex,
)


def test_project_simplex_is_nonnegative_and_sums_to_one():
    projected = project_simplex(np.array([-1.0, 0.2, 2.5]))
    assert np.all(projected >= 0)
    assert np.isclose(projected.sum(), 1.0)


def test_synthetic_control_recovers_convex_combination():
    donor_pre = np.array([[1.0, 2.0], [2.0, 0.0], [0.0, 1.0]])
    treated_pre = donor_pre @ np.array([0.25, 0.75])
    fit = fit_synthetic_control(treated_pre, donor_pre, ridge=1e-8)
    assert np.all(fit["weights"] >= 0)
    assert np.isclose(fit["weights"].sum(), 1.0)
    assert fit["pre_rmspe"] < 1e-4


def test_policy_claim_gate_blocks_bad_first_stage_or_prefit():
    assert assess_policy_claim(
        donor_count=20,
        pre_rmspe_ratio=0.1,
        exposure_first_stage_pp=1.0,
        placebo_p=0.01,
        post_gap=-0.2,
    ) == "BLOCKED_FIRST_STAGE"
    assert assess_policy_claim(
        donor_count=20,
        pre_rmspe_ratio=0.8,
        exposure_first_stage_pp=8.0,
        placebo_p=0.01,
        post_gap=-0.2,
    ) == "BLOCKED_PREFIT"
    assert assess_policy_claim(
        donor_count=20,
        pre_rmspe_ratio=0.1,
        exposure_first_stage_pp=8.0,
        placebo_p=0.04,
        post_gap=-0.2,
    ) == "SUPPORTED_ASSOCIATIONAL_EVENT_PATTERN"
    assert assess_policy_claim(
        donor_count=20,
        pre_rmspe_ratio=0.1,
        exposure_first_stage_pp=8.0,
        placebo_p=0.5,
        post_gap=-0.2,
    ) == "NO_EVENT_SIGNAL"
