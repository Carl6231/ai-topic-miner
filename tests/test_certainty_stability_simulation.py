import numpy as np

from topic_miner.certainty_stability_simulation import (
    paired_ar1_noise,
    piecewise_signal,
    simulate_pair,
)


def test_piecewise_signal_has_two_seventeen_year_periods():
    signal = piecewise_signal(0.2, -0.2)
    assert len(signal) == 34
    assert signal[0] == 0
    assert signal[16] == signal[17]
    np.testing.assert_allclose(np.expm1(signal[16]), 0.2, rtol=1e-12)


def test_stable_family_has_identical_true_states():
    simulated = simulate_pair(
        "STABLE_FAR_FROM_BOUNDARY", 0.025, np.random.default_rng(1)
    )
    assert simulated.true_early_state == simulated.true_late_state
    assert simulated.true_regime_shift is False


def test_boundary_family_reuses_exact_latent_changes():
    simulated = simulate_pair(
        "BOUNDARY_SENSITIVE_NO_REGIME_SHIFT", 0.055, np.random.default_rng(2)
    )
    assert simulated.early_changes == simulated.late_changes
    assert simulated.true_regime_shift is False
    assert all(0.03 <= abs(value) <= 0.07 for value in simulated.early_changes)


def test_regime_family_has_different_true_states():
    simulated = simulate_pair(
        "GENUINE_REGIME_SHIFT", 0.09, np.random.default_rng(3)
    )
    assert simulated.true_early_state != simulated.true_late_state
    assert simulated.true_regime_shift is True


def test_ar1_noise_is_reproducible():
    first = paired_ar1_noise(34, 0.055, 0.55, 0.35, np.random.default_rng(4))
    second = paired_ar1_noise(34, 0.055, 0.55, 0.35, np.random.default_rng(4))
    np.testing.assert_allclose(first, second)
